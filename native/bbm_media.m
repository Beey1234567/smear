// AVFoundation and VideoToolbox side: read and decode, encode, write.
#import "bbm.h"
#import <AVFoundation/AVFoundation.h>
#import <VideoToolbox/VideoToolbox.h>

static int code_of(CFStringRef value, CFStringRef const *names, const int *codes, int n) {
    for (int i = 0; value && i < n; i++)
        if (CFEqual(value, names[i])) return codes[i];
    return 2;
}

static void read_colour(CMFormatDescriptionRef f, BbmSource *out) {
    CFStringRef m = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_YCbCrMatrix);
    CFStringRef t = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_TransferFunction);
    CFStringRef p = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_ColorPrimaries);
    CFStringRef mn[] = {kCMFormatDescriptionYCbCrMatrix_ITU_R_709_2, kCMFormatDescriptionYCbCrMatrix_ITU_R_601_4,
                        kCMFormatDescriptionYCbCrMatrix_ITU_R_2020};
    CFStringRef tn[] = {kCMFormatDescriptionTransferFunction_ITU_R_709_2,
                        kCMFormatDescriptionTransferFunction_ITU_R_2020,
                        kCMFormatDescriptionTransferFunction_SMPTE_ST_2084_PQ,
                        kCMFormatDescriptionTransferFunction_ITU_R_2100_HLG,
                        kCMFormatDescriptionTransferFunction_sRGB};
    CFStringRef pn[] = {kCMFormatDescriptionColorPrimaries_ITU_R_709_2, kCMFormatDescriptionColorPrimaries_EBU_3213,
                        kCMFormatDescriptionColorPrimaries_SMPTE_C, kCMFormatDescriptionColorPrimaries_ITU_R_2020,
                        kCMFormatDescriptionColorPrimaries_P3_D65};
    out->matrix = code_of(m, mn, (int[]){1, 6, 9}, 3);
    out->transfer = code_of(t, tn, (int[]){1, 14, 16, 18, 13}, 5);
    out->primaries = code_of(p, pn, (int[]){1, 5, 6, 9, 12}, 5);
    out->full_range = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_FullRangeVideo) == kCFBooleanTrue;

    CFStringRef c = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_ChromaLocationTopField);
    BOOL top_left = c && CFEqual(c, kCMFormatDescriptionChromaLocation_TopLeft);
    BOOL top = c && CFEqual(c, kCMFormatDescriptionChromaLocation_Top);
    BOOL center = c && CFEqual(c, kCMFormatDescriptionChromaLocation_Center);
    out->chroma_x2 = top || center ? 1 : 0;
    out->chroma_y2 = top || top_left ? 0 : 1;

    CFDataRef cll = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_ContentLightLevelInfo);
    if (cll && CFDataGetLength(cll) >= 2) {
        const UInt8 *b = CFDataGetBytePtr(cll);
        out->max_cll = b[0] * 256 + b[1];
    }
    CFDataRef mdcv = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_MasteringDisplayColorVolume);
    if (mdcv && CFDataGetLength(mdcv) >= 20) {
        const UInt8 *b = CFDataGetBytePtr(mdcv) + 16;
        out->mastering_peak = (((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | b[3]) / 10000.0;
    }
    out->bit_depth = 8;
    CFNumberRef bits = CMFormatDescriptionGetExtension(f, kCMFormatDescriptionExtension_BitsPerComponent);
    if (bits) CFNumberGetValue(bits, kCFNumberSInt32Type, &out->bit_depth);
}

// The asset loaders are asynchronous only since macOS 15; block until they answer.
static NSArray<AVAssetTrack *> *load_tracks(AVURLAsset *asset, AVMediaType type) {
    __block NSArray *result = nil;
    dispatch_semaphore_t sem = dispatch_semaphore_create(0);
    [asset loadTracksWithMediaType:type completionHandler:^(NSArray<AVAssetTrack *> *t, NSError *e) {
        if (e) bbm_set_error(@"%@: %@", asset.URL.path, e.localizedDescription);
        result = t;
        dispatch_semaphore_signal(sem);
    }];
    dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
    return result;
}

static AVURLAsset *open_asset(const char *path) {
    NSString *p = [NSString stringWithUTF8String:path];
    if (![NSFileManager.defaultManager isReadableFileAtPath:p])
        return bbm_set_error(@"%@: no such file, or not readable", p), nil;
    return [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:p]
                               options:@{AVURLAssetPreferPreciseDurationAndTimingKey : @YES}];
}

int32_t bbm_probe(const char *path, BbmSource *out) {
    @autoreleasepool {
        memset(out, 0, sizeof *out);
        AVURLAsset *asset = open_asset(path);
        if (!asset) return 0;
        NSArray<AVAssetTrack *> *video = load_tracks(asset, AVMediaTypeVideo);
        if (!video) return 0;
        AVAssetTrack *t = video.firstObject;
        if (!t) return bbm_set_error(@"%s: no video track", path), 0;
        CMFormatDescriptionRef f = (__bridge CMFormatDescriptionRef)t.formatDescriptions.firstObject;
        if (!f) return bbm_set_error(@"%s: video track without a format", path), 0;
        FourCharCode codec = CMFormatDescriptionGetMediaSubType(f);
        if (codec != kCMVideoCodecType_H264 && codec != kCMVideoCodecType_HEVC && codec != 'hev1')
            return bbm_set_error(@"%s: only H.264 and HEVC video can be read", path), 0;
        CMVideoDimensions d = CMVideoFormatDescriptionGetDimensions(f);
        out->width = d.width;
        out->height = d.height;
        read_colour(f, out);
        out->audio_tracks = (int32_t)load_tracks(asset, AVMediaTypeAudio).count;
        out->fps = t.nominalFrameRate;
        out->duration = CMTimeGetSeconds(t.timeRange.duration);
        return 1;
    }
}

@interface BbmJob : NSObject {
  @public
    BbmGpuConfig cfg;
    BbmGpu *gpu;
    AVAssetReader *reader;
    AVAssetReaderTrackOutput *frames;
    AVAssetReader *audioReader;
    NSMutableArray<AVAssetReaderTrackOutput *> *audioOut;
    NSMutableArray<AVAssetWriterInput *> *audioIn;
    AVAssetWriter *writer;
    AVAssetWriterInput *videoIn;
    CMTimeScale timescale;
    VTCompressionSessionRef encoder;
    CMSampleBufferRef held;
    int inFlight;
    dispatch_semaphore_t slots;
    dispatch_queue_t encodeQueue, videoQueue;
    dispatch_group_t writing;
    NSCondition *lock;        // guards packets, encodeDone, failure, written
    NSMutableArray *packets;  // encoded sample buffers waiting for the writer
    BOOL encodeDone, started, finished;
    NSString *failure;
    int64_t submitted, written;
}
@end

@implementation BbmJob
- (void)fail:(NSString *)message {
    [lock lock];
    if (!failure) failure = message;
    [lock broadcast];
    [lock unlock];
}
- (NSString *)failure {
    [lock lock];
    NSString *s = failure;
    [lock unlock];
    return s;
}
- (void)dealloc {
    if (held) CFRelease(held);
    if (encoder) {
        VTCompressionSessionInvalidate(encoder);
        CFRelease(encoder);
    }
}

// Called with the first encoded packet, because the writer wants its format.
- (void)startWriter:(CMFormatDescriptionRef)format {
    videoIn = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeVideo outputSettings:nil
                                               sourceFormatHint:format];
    videoIn.expectsMediaDataInRealTime = NO;
    videoIn.mediaTimeScale = timescale;
    if (![writer canAddInput:videoIn]) return [self fail:@"the writer refuses the video track"];
    [writer addInput:videoIn];
    for (AVAssetReaderTrackOutput *o in audioOut) {
        CMFormatDescriptionRef f = (__bridge CMFormatDescriptionRef)o.track.formatDescriptions.firstObject;
        AVAssetWriterInput *in = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeAudio
                                                                    outputSettings:nil sourceFormatHint:f];
        in.expectsMediaDataInRealTime = NO;
        if (![writer canAddInput:in]) return [self fail:@"the output format cannot hold this audio track"];
        [writer addInput:in];
        [audioIn addObject:in];
    }
    if (![writer startWriting])
        return [self fail:[NSString stringWithFormat:@"writer: %@", writer.error.localizedDescription]];
    if (audioReader && ![audioReader startReading])
        return [self fail:[NSString stringWithFormat:@"audio: %@", audioReader.error.localizedDescription]];
    [writer startSessionAtSourceTime:kCMTimeZero];
    [self pumpVideo];
    for (NSUInteger i = 0; i < audioIn.count; i++) [self pumpAudio:audioIn[i] from:audioOut[i]];
}

- (void)pumpVideo {
    dispatch_group_enter(writing);
    __block BOOL over = NO;
    AVAssetWriterInput *in = videoIn;
    [in requestMediaDataWhenReadyOnQueue:videoQueue usingBlock:^{
        while (!over && in.readyForMoreMediaData) {
            [self->lock lock];
            while (!self->packets.count && !self->encodeDone && !self->failure) [self->lock wait];
            id sample = self->failure ? nil : self->packets.firstObject;
            if (sample) [self->packets removeObjectAtIndex:0];
            [self->lock unlock];
            if (sample && [in appendSampleBuffer:(__bridge CMSampleBufferRef)sample]) {
                self->written++;
                continue;
            }
            if (sample)
                [self fail:[NSString stringWithFormat:@"writer: %@", self->writer.error.localizedDescription]];
            over = YES;
            [in markAsFinished];
            dispatch_group_leave(self->writing);
        }
    }];
}

- (void)pumpAudio:(AVAssetWriterInput *)in from:(AVAssetReaderTrackOutput *)out {
    dispatch_group_enter(writing);
    __block BOOL over = NO;
    dispatch_queue_t q = dispatch_queue_create("smear.audio", DISPATCH_QUEUE_SERIAL);
    [in requestMediaDataWhenReadyOnQueue:q usingBlock:^{
        while (!over && in.readyForMoreMediaData) {
            CMSampleBufferRef s = [self failure] ? NULL : [out copyNextSampleBuffer];
            BOOL ok = s && [in appendSampleBuffer:s];
            if (s) CFRelease(s);
            if (ok) continue;
            if (s) [self fail:[NSString stringWithFormat:@"audio: %@", self->writer.error.localizedDescription]];
            else if (self->audioReader.status == AVAssetReaderStatusFailed)
                [self fail:[NSString stringWithFormat:@"audio: %@", self->audioReader.error.localizedDescription]];
            over = YES;
            [in markAsFinished];
            dispatch_group_leave(self->writing);
        }
    }];
}
@end

static BbmJob *job(BbmMedia *m) { return (__bridge BbmJob *)(void *)m; }

static void encoded(void *ref, void *frame, OSStatus status, VTEncodeInfoFlags flags, CMSampleBufferRef s) {
    BbmJob *j = (__bridge BbmJob *)ref;
    if (status || !s || (flags & kVTEncodeInfo_FrameDropped))
        return [j fail:[NSString stringWithFormat:@"encoder: frame failed (%d)", (int)status]];
    if (!j->started) {
        j->started = YES;
        [j startWriter:CMSampleBufferGetFormatDescription(s)];
    }
    [j->lock lock];
    [j->packets addObject:(__bridge id)s];
    [j->lock broadcast];
    [j->lock unlock];
}

static BOOL set(VTCompressionSessionRef s, CFStringRef key, id value) {
    OSStatus r = VTSessionSetProperty(s, key, (__bridge CFTypeRef)value);
    if (r) bbm_set_error(@"encoder does not take %@ (%d)", (__bridge NSString *)key, (int)r);
    return r == 0;
}

static BOOL open_encoder(BbmJob *j, const BbmEncodeConfig *e) {
    NSDictionary *spec = @{(id)kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder : @YES};
    NSDictionary *source = @{
        (id)kCVPixelBufferPixelFormatTypeKey : @(kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange),
        (id)kCVPixelBufferWidthKey : @(j->cfg.dst_width),
        (id)kCVPixelBufferHeightKey : @(j->cfg.dst_height),
        (id)kCVPixelBufferIOSurfacePropertiesKey : @{},
        (id)kCVPixelBufferMetalCompatibilityKey : @YES,
    };
    OSStatus r = VTCompressionSessionCreate(NULL, j->cfg.dst_width, j->cfg.dst_height, kCMVideoCodecType_H264,
                                            (__bridge CFDictionaryRef)spec, (__bridge CFDictionaryRef)source, NULL,
                                            encoded, (__bridge void *)j, &j->encoder);
    if (r) return bbm_set_error(@"no hardware H.264 encoder for %dx%d (%d)", j->cfg.dst_width,
                                j->cfg.dst_height, (int)r), NO;
    VTCompressionSessionRef s = j->encoder;
    return set(s, kVTCompressionPropertyKey_ProfileLevel, (__bridge id)kVTProfileLevel_H264_High_AutoLevel) &&
           set(s, kVTCompressionPropertyKey_AverageBitRate, @(e->bitrate)) &&
           set(s, kVTCompressionPropertyKey_MaxKeyFrameInterval, @(e->gop)) &&
           set(s, kVTCompressionPropertyKey_AllowFrameReordering, e->b_frames ? @YES : @NO) &&
           set(s, kVTCompressionPropertyKey_RealTime, @NO) &&
           set(s, kVTCompressionPropertyKey_ColorPrimaries, (__bridge id)kCVImageBufferColorPrimaries_ITU_R_709_2) &&
           set(s, kVTCompressionPropertyKey_TransferFunction, (__bridge id)kCVImageBufferTransferFunction_ITU_R_709_2) &&
           set(s, kVTCompressionPropertyKey_YCbCrMatrix, (__bridge id)kCVImageBufferYCbCrMatrix_ITU_R_709_2) &&
           VTCompressionSessionPrepareToEncodeFrames(s) == 0;
}

BbmMedia *bbm_media_open(const char *input, const char *output, const BbmGpuConfig *config,
                         const BbmEncodeConfig *e, BbmGpu *gpu) {
    @autoreleasepool {
        BbmJob *j = [BbmJob new];
        j->cfg = *config;
        j->gpu = gpu;
        j->lock = [NSCondition new];
        j->packets = [NSMutableArray new];
        j->audioOut = [NSMutableArray new];
        j->audioIn = [NSMutableArray new];
        j->inFlight = e->in_flight;
        j->slots = dispatch_semaphore_create(e->in_flight);
        j->writing = dispatch_group_create();
        j->encodeQueue = dispatch_queue_create("smear.encode", DISPATCH_QUEUE_SERIAL);
        j->videoQueue = dispatch_queue_create("smear.video", DISPATCH_QUEUE_SERIAL);

        AVURLAsset *asset = open_asset(input);
        AVAssetTrack *video = asset ? load_tracks(asset, AVMediaTypeVideo).firstObject : nil;
        if (!video) return NULL;
        j->timescale = e->timescale ? e->timescale : video.naturalTimeScale;
        NSError *err = nil;
        j->reader = [AVAssetReader assetReaderWithAsset:asset error:&err];
        if (!j->reader) return bbm_set_error(@"%s: %@", input, err.localizedDescription), NULL;
        OSType format = config->src_depth > 8 ? kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange
                                              : kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange;
        j->frames = [AVAssetReaderTrackOutput
            assetReaderTrackOutputWithTrack:video
                             outputSettings:@{(id)kCVPixelBufferPixelFormatTypeKey : @(format),
                                              (id)kCVPixelBufferIOSurfacePropertiesKey : @{},
                                              (id)kCVPixelBufferMetalCompatibilityKey : @YES}];
        j->frames.alwaysCopiesSampleData = NO;
        if (![j->reader canAddOutput:j->frames]) return bbm_set_error(@"%s: cannot decode the video", input), NULL;
        [j->reader addOutput:j->frames];
        // Before a video that starts late the reader would make up a black frame.
        AVAssetTrackSegment *lead = video.segments.firstObject;
        if (lead.empty && video.segments.count > 1)
            j->reader.timeRange = CMTimeRangeMake(CMTimeRangeGetEnd(lead.timeMapping.target), kCMTimePositiveInfinity);
        if (!output[0]) {
            if (![j->reader startReading])
                return bbm_set_error(@"%s: %@", input, j->reader.error.localizedDescription), NULL;
            return (BbmMedia *)CFBridgingRetain(j);
        }

        // Audio has its own reader, so that neither side has to wait for the other.
        NSArray<AVAssetTrack *> *audio = e->drop_audio ? nil : load_tracks(asset, AVMediaTypeAudio);
        if (audio.count) {
            j->audioReader = [AVAssetReader assetReaderWithAsset:asset error:&err];
            if (!j->audioReader) return bbm_set_error(@"%s: %@", input, err.localizedDescription), NULL;
            for (AVAssetTrack *t in audio) {
                AVAssetReaderTrackOutput *o = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:t
                                                                                         outputSettings:nil];
                o.alwaysCopiesSampleData = NO;
                [j->audioReader addOutput:o];
                [j->audioOut addObject:o];
            }
        }
        NSString *path = [NSString stringWithUTF8String:output];
        AVFileType type = [path.pathExtension.lowercaseString isEqual:@"mov"] ? AVFileTypeQuickTimeMovie : AVFileTypeMPEG4;
        j->writer = [AVAssetWriter assetWriterWithURL:[NSURL fileURLWithPath:path] fileType:type error:&err];
        if (!j->writer) return bbm_set_error(@"%s: %@", output, err.localizedDescription), NULL;
        if (!open_encoder(j, e)) return NULL;
        if (![j->reader startReading])
            return bbm_set_error(@"%s: %@", input, j->reader.error.localizedDescription), NULL;
        return (BbmMedia *)CFBridgingRetain(j);
    }
}

int32_t bbm_media_next(BbmMedia *m) {
    @autoreleasepool {
        BbmJob *j = job(m);
        NSString *f = [j failure];
        if (f) return bbm_set_error(@"%@", f), -1;
        for (;;) {
            if (j->held) CFRelease(j->held);
            j->held = [j->frames copyNextSampleBuffer];
            if (!j->held) {
                if (j->reader.status == AVAssetReaderStatusCompleted) return 0;
                return bbm_set_error(@"decoder: %@", j->reader.error.localizedDescription ?: @"stopped early"), -1;
            }
            if (CMSampleBufferGetImageBuffer(j->held)) return 1; // skips marker buffers without a picture
        }
    }
}

int32_t bbm_media_process(BbmMedia *m) {
    @autoreleasepool {
        BbmJob *j = job(m);
        if (!j->held) return bbm_set_error(@"no frame to process"), -1;
        dispatch_semaphore_wait(j->slots, DISPATCH_TIME_FOREVER);
        CVPixelBufferRef dst = bbm_media_new_picture(m);
        if (!dst) return dispatch_semaphore_signal(j->slots), -1;
        CMTime pts = CMSampleBufferGetPresentationTimeStamp(j->held), dur = CMSampleBufferGetDuration(j->held);
        int ok = bbm_gpu_submit(j->gpu, CMSampleBufferGetImageBuffer(j->held), dst, ^(NSString *error) {
            if (error) [j fail:error];
            // Off the Metal thread: the encoder call blocks while its queue is full.
            dispatch_async(j->encodeQueue, ^{
                if (!error) bbm_media_encode(m, dst, pts, dur);
                CVPixelBufferRelease(dst);
                dispatch_semaphore_signal(j->slots);
            });
        });
        if (!ok) {
            CVPixelBufferRelease(dst);
            dispatch_semaphore_signal(j->slots);
            return -1;
        }
        return 1;
    }
}

CMSampleBufferRef bbm_media_held(BbmMedia *m) { return job(m)->held; }
int32_t bbm_media_timescale(BbmMedia *m) { return job(m)->timescale; }
void bbm_media_fail(BbmMedia *m, NSString *message) { [job(m) fail:message]; }
NSString *bbm_media_failure(BbmMedia *m) { return [job(m) failure]; }

CVPixelBufferRef bbm_media_new_picture(BbmMedia *m) {
    CVPixelBufferRef b = NULL;
    CVPixelBufferPoolRef pool = VTCompressionSessionGetPixelBufferPool(job(m)->encoder);
    CVReturn r = pool ? CVPixelBufferPoolCreatePixelBuffer(NULL, pool, &b) : kCVReturnError;
    if (r) bbm_set_error(@"no output picture buffer (%d)", r);
    return b;
}

// One caller at a time, in order of time. Blocks while the encoder's queue is full.
void bbm_media_encode(BbmMedia *m, CVPixelBufferRef picture, CMTime pts, CMTime duration) {
    BbmJob *j = job(m);
    j->submitted++;
    OSStatus s = VTCompressionSessionEncodeFrame(j->encoder, picture, pts, duration, NULL, NULL, NULL);
    if (s) [j fail:[NSString stringWithFormat:@"encoder: %d", (int)s]];
}

int32_t bbm_media_finish(BbmMedia *m) {
    @autoreleasepool {
        BbmJob *j = job(m);
        for (int i = 0; i < j->inFlight; i++) dispatch_semaphore_wait(j->slots, DISPATCH_TIME_FOREVER);
        for (int i = 0; i < j->inFlight; i++) dispatch_semaphore_signal(j->slots);
        OSStatus r = VTCompressionSessionCompleteFrames(j->encoder, kCMTimeInvalid);
        if (r) [j fail:[NSString stringWithFormat:@"encoder: %d", (int)r]];
        [j->lock lock];
        j->encodeDone = YES;
        [j->lock broadcast];
        [j->lock unlock];
        dispatch_group_wait(j->writing, DISPATCH_TIME_FOREVER);
        if (![j failure] && j->written != j->submitted)
            [j fail:[NSString stringWithFormat:@"%lld frames read but %lld written", j->submitted, j->written]];
        NSString *f = [j failure];
        if (f) return bbm_set_error(@"%@", f), -1;
        dispatch_semaphore_t sem = dispatch_semaphore_create(0);
        [j->writer finishWritingWithCompletionHandler:^{ dispatch_semaphore_signal(sem); }];
        dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
        if (j->writer.status != AVAssetWriterStatusCompleted)
            return bbm_set_error(@"writer: %@", j->writer.error.localizedDescription), -1;
        j->finished = YES;
        return 1;
    }
}

void bbm_media_free(BbmMedia *m) {
    if (!m) return;
    @autoreleasepool {
        BbmJob *j = job(m);
        if (!j->finished) {
            [j fail:@"stopped"];
            for (int i = 0; i < j->inFlight; i++) dispatch_semaphore_wait(j->slots, DISPATCH_TIME_FOREVER);
            for (int i = 0; i < j->inFlight; i++) dispatch_semaphore_signal(j->slots);
            if (j->encoder) VTCompressionSessionCompleteFrames(j->encoder, kCMTimeInvalid);
            dispatch_group_wait(j->writing, DISPATCH_TIME_FOREVER);
            [j->reader cancelReading];
            [j->audioReader cancelReading];
            if (j->writer.status == AVAssetWriterStatusWriting) [j->writer cancelWriting];
        }
        CFRelease(m);
    }
}
