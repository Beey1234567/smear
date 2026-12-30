// Doubles the frame rate of a file with Apple's own frame processors in VideoToolbox.
// Only an opponent for the measurements in docs/frame-rate-mac.md, not a part of smear.
//   clang -O2 -fobjc-arc -Wall scripts/apple-fps.m -o build/apple-fps -framework Foundation \
//     -framework AVFoundation -framework CoreMedia -framework CoreVideo -framework VideoToolbox
//   apple-fps formats                                       what the processors accept at 1080p
//   apple-fps normal|quality|lowlatency IN OUT.mp4 [MBIT [FIRST COUNT]]
//                                                           30 to 60 frames/s, audio copied
// Every source frame is kept and one frame is made between two neighbours; the last frame is
// repeated. FIRST and COUNT select source frames, without audio: fps.py runs several such parts
// at once and joins them. Prints the time inside the frame processor on standard output.
#import <AVFoundation/AVFoundation.h>
#import <VideoToolbox/VideoToolbox.h>

static void die(NSString *what, NSError *e) {
    fprintf(stderr, "apple-fps: %s%s%s\n", what.UTF8String, e ? ": " : "", e ? e.description.UTF8String : "");
    exit(1);
}

static NSString *four(NSNumber *n) {
    uint32_t c = n.unsignedIntValue;
    return c < 256 ? n.stringValue : [NSString stringWithFormat:@"%c%c%c%c", c >> 24, (c >> 16) & 255, (c >> 8) & 255, c & 255];
}

static id<VTFrameProcessorConfiguration> configuration(NSString *mode, int w, int h) {
    if ([mode isEqual:@"lowlatency"])
        return VTLowLatencyFrameInterpolationConfiguration.isSupported
                   ? [[VTLowLatencyFrameInterpolationConfiguration alloc] initWithFrameWidth:w frameHeight:h numberOfInterpolatedFrames:1]
                   : nil;
    BOOL quality = [mode isEqual:@"quality"];
    return VTFrameRateConversionConfiguration.isSupported
               ? [[VTFrameRateConversionConfiguration alloc]
                     initWithFrameWidth:w frameHeight:h usePrecomputedFlow:NO
                     qualityPrioritization:quality ? VTFrameRateConversionConfigurationQualityPrioritizationQuality
                                                   : VTFrameRateConversionConfigurationQualityPrioritizationNormal
                     revision:VTFrameRateConversionConfiguration.defaultRevision]
               : nil;
}

static void formats(void) {
    for (NSString *mode in @[ @"normal", @"quality", @"lowlatency" ]) {
        id<VTFrameProcessorConfiguration> c = configuration(mode, 1920, 1080);
        if (!c) { printf("%s: not supported\n", mode.UTF8String); continue; }
        NSMutableArray *names = [NSMutableArray new];
        for (NSNumber *n in c.frameSupportedPixelFormats) [names addObject:four(n)];
        printf("%s: %s\n  source %s\n  destination %s\n", mode.UTF8String, [names componentsJoinedByString:@" "].UTF8String,
               c.sourcePixelBufferAttributes.description.UTF8String, c.destinationPixelBufferAttributes.description.UTF8String);
    }
}

static AVAssetTrack *track(AVAsset *asset, AVMediaType type) {
    __block AVAssetTrack *t = nil;
    dispatch_semaphore_t s = dispatch_semaphore_create(0);
    [asset loadTracksWithMediaType:type completionHandler:^(NSArray<AVAssetTrack *> *a, NSError *e) {
        t = a.firstObject;
        dispatch_semaphore_signal(s);
    }];
    dispatch_semaphore_wait(s, DISPATCH_TIME_FOREVER);
    return t;
}

int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc == 2 && !strcmp(argv[1], "formats")) return formats(), 0;
        if (argc < 4) die(@"usage: apple-fps formats | normal|quality|lowlatency IN OUT.mp4 [MBIT]", nil);
        NSString *mode = @(argv[1]);
        if (![@[ @"normal", @"quality", @"lowlatency" ] containsObject:mode]) die(@"unknown mode", nil);
        double mbit = argc > 4 ? atof(argv[4]) : 8;
        BOOL part = argc > 6;
        long first = part ? atol(argv[5]) : 0, count = part ? atol(argv[6]) : LONG_MAX;
        AVURLAsset *asset = [AVURLAsset assetWithURL:[NSURL fileURLWithPath:@(argv[2])]];
        AVAssetTrack *video = track(asset, AVMediaTypeVideo), *audio = part ? nil : track(asset, AVMediaTypeAudio);
        if (!video) die(@"no video track", nil);
        CMVideoDimensions d = CMVideoFormatDescriptionGetDimensions((__bridge CMFormatDescriptionRef)video.formatDescriptions.firstObject);
        id<VTFrameProcessorConfiguration> config = configuration(mode, d.width, d.height);
        if (!config) die([NSString stringWithFormat:@"%@ is not supported for %dx%d", mode, d.width, d.height], nil);

        // 8 bit video range where the processor takes it, so that nothing is converted twice
        NSNumber *want = @(kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange);
        NSNumber *format = [config.frameSupportedPixelFormats containsObject:want] ? want : config.frameSupportedPixelFormats.firstObject;
        NSMutableDictionary *in = [config.sourcePixelBufferAttributes mutableCopy], *out = [config.destinationPixelBufferAttributes mutableCopy];
        in[(id)kCVPixelBufferPixelFormatTypeKey] = out[(id)kCVPixelBufferPixelFormatTypeKey] = format;

        NSError *e = nil;
        AVAssetReader *reader = [AVAssetReader assetReaderWithAsset:asset error:&e];
        if (!reader) die(@"reader", e);
        AVAssetReaderTrackOutput *frames = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:video outputSettings:in];
        frames.alwaysCopiesSampleData = NO;
        [reader addOutput:frames];
        if (first) reader.timeRange = CMTimeRangeMake(CMTimeMakeWithSeconds((first - 0.5) / video.nominalFrameRate, 600000), kCMTimePositiveInfinity);

        NSURL *url = [NSURL fileURLWithPath:@(argv[3])];
        [NSFileManager.defaultManager removeItemAtURL:url error:nil];
        AVAssetWriter *writer = [AVAssetWriter assetWriterWithURL:url fileType:AVFileTypeMPEG4 error:&e];
        if (!writer) die(@"writer", e);
        NSDictionary *settings = @{
            AVVideoCodecKey : AVVideoCodecTypeH264, AVVideoWidthKey : @(d.width), AVVideoHeightKey : @(d.height),
            AVVideoColorPropertiesKey : @{AVVideoColorPrimariesKey : AVVideoColorPrimaries_ITU_R_709_2,
                                          AVVideoTransferFunctionKey : AVVideoTransferFunction_ITU_R_709_2,
                                          AVVideoYCbCrMatrixKey : AVVideoYCbCrMatrix_ITU_R_709_2},
            AVVideoCompressionPropertiesKey : @{AVVideoAverageBitRateKey : @(mbit * 1e6), AVVideoMaxKeyFrameIntervalKey : @60,
                                                AVVideoProfileLevelKey : AVVideoProfileLevelH264HighAutoLevel,
                                                AVVideoAllowFrameReorderingKey : @YES}};
        AVAssetWriterInput *vin = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeVideo outputSettings:settings];
        vin.expectsMediaDataInRealTime = NO;
        CMTimeScale scale = video.naturalTimeScale * 2;
        vin.mediaTimeScale = scale;
        [writer addInput:vin];
        AVAssetWriterInputPixelBufferAdaptor *sink =
            [AVAssetWriterInputPixelBufferAdaptor assetWriterInputPixelBufferAdaptorWithAssetWriterInput:vin sourcePixelBufferAttributes:out];

        AVAssetReader *areader = nil;
        AVAssetReaderTrackOutput *aout = nil;
        AVAssetWriterInput *ain = nil;
        if (audio) {
            areader = [AVAssetReader assetReaderWithAsset:asset error:&e];
            aout = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:audio outputSettings:nil];
            [areader addOutput:aout];
            ain = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeAudio outputSettings:nil
                                                   sourceFormatHint:(__bridge CMFormatDescriptionRef)audio.formatDescriptions.firstObject];
            [writer addInput:ain];
        }
        if (![writer startWriting]) die(@"writer", writer.error);
        [writer startSessionAtSourceTime:kCMTimeZero];
        if (![reader startReading]) die(@"reader", reader.error);
        dispatch_group_t audioDone = dispatch_group_create();
        if (audio) {
            if (![areader startReading]) die(@"audio reader", areader.error);
            dispatch_group_enter(audioDone);
            __block BOOL over = NO;
            [ain requestMediaDataWhenReadyOnQueue:dispatch_queue_create("audio", NULL) usingBlock:^{
                while (!over && ain.readyForMoreMediaData) {
                    CMSampleBufferRef s = [aout copyNextSampleBuffer];
                    BOOL ok = s && [ain appendSampleBuffer:s];
                    if (s) CFRelease(s);
                    if (ok) continue;
                    over = YES;
                    [ain markAsFinished];
                    dispatch_group_leave(audioDone);
                }
            }];
        }

        VTFrameProcessor *processor = [VTFrameProcessor new];
        CFAbsoluteTime t0 = CFAbsoluteTimeGetCurrent();
        if (![processor startSessionWithConfiguration:config error:&e]) die(@"frame processor", e);
        double startup = CFAbsoluteTimeGetCurrent() - t0;

        void (^put)(CVPixelBufferRef, CMTime) = ^(CVPixelBufferRef b, CMTime t) {
            while (!vin.readyForMoreMediaData) {
                if (writer.status != AVAssetWriterStatusWriting) die(@"writer", writer.error);
                usleep(200);
            }
            if (![sink appendPixelBuffer:b withPresentationTime:t]) die(@"writer", writer.error);
        };
        NSMutableArray<NSNumber *> *ms = [NSMutableArray new];
        CMSampleBufferRef a = [frames copyNextSampleBuffer];
        // a time range also delivers the frame that is on screen when it begins
        while (a && (!CMSampleBufferGetImageBuffer(a) ||
                     (first && CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(a)) * video.nominalFrameRate < first - 0.4))) {
            CFRelease(a);
            a = [frames copyNextSampleBuffer];
        }
        if (!a) die(@"no frames", reader.error);
        CMTime step = kCMTimeInvalid, end = kCMTimeZero;
        CMTime zero = part ? CMTimeConvertScale(CMSampleBufferGetPresentationTimeStamp(a), scale, kCMTimeRoundingMethod_RoundHalfAwayFromZero) : kCMTimeZero;
        long made = 0;
        while (a && made < count) {
            @autoreleasepool {
                CMSampleBufferRef b = [frames copyNextSampleBuffer];
                if (b && !CMSampleBufferGetImageBuffer(b)) { CFRelease(b); b = NULL; }
                CVPixelBufferRef pa = CMSampleBufferGetImageBuffer(a);
                CMTime ta = CMTimeSubtract(CMTimeConvertScale(CMSampleBufferGetPresentationTimeStamp(a), scale, kCMTimeRoundingMethod_RoundHalfAwayFromZero), zero);
                put(pa, ta);
                if (b) {
                    CVPixelBufferRef pb = CMSampleBufferGetImageBuffer(b), mid = NULL;
                    CMTime tb = CMTimeSubtract(CMTimeConvertScale(CMSampleBufferGetPresentationTimeStamp(b), scale, kCMTimeRoundingMethod_RoundHalfAwayFromZero), zero);
                    end = CMTimeAdd(tb, kCMTimeZero);
                    step = CMTimeSubtract(tb, ta);
                    step.value /= 2;
                    CMTime tm = CMTimeAdd(ta, step);
                    if (CVPixelBufferPoolCreatePixelBuffer(NULL, sink.pixelBufferPool, &mid)) die(@"no picture buffer", nil);
                    CVBufferPropagateAttachments(pa, mid);
                    VTFrameProcessorFrame *fa = [[VTFrameProcessorFrame alloc] initWithBuffer:pa presentationTimeStamp:ta];
                    VTFrameProcessorFrame *fb = [[VTFrameProcessorFrame alloc] initWithBuffer:pb presentationTimeStamp:tb];
                    VTFrameProcessorFrame *fm = [[VTFrameProcessorFrame alloc] initWithBuffer:mid presentationTimeStamp:tm];
                    id<VTFrameProcessorParameters> p =
                        [mode isEqual:@"lowlatency"]
                            ? (id)[[VTLowLatencyFrameInterpolationParameters alloc] initWithSourceFrame:fb previousFrame:fa
                                                                                     interpolationPhase:@[ @0.5 ] destinationFrames:@[ fm ]]
                            : (id)[[VTFrameRateConversionParameters alloc]
                                  initWithSourceFrame:fa nextFrame:fb opticalFlow:nil interpolationPhase:@[ @0.5 ]
                                       submissionMode:made ? VTFrameRateConversionParametersSubmissionModeSequential
                                                           : VTFrameRateConversionParametersSubmissionModeRandom
                                    destinationFrames:@[ fm ]];
                    if (!p) die(@"frame parameters refused", nil);
                    CFAbsoluteTime t = CFAbsoluteTimeGetCurrent();
                    if (![processor processWithParameters:p error:&e]) die(@"frame processor", e);
                    [ms addObject:@((CFAbsoluteTimeGetCurrent() - t) * 1000)];
                    put(mid, tm);
                    CVPixelBufferRelease(mid);
                } else if (CMTIME_IS_VALID(step)) {
                    put(pa, CMTimeAdd(ta, step));
                    end = CMTimeAdd(CMTimeAdd(ta, step), step);
                }
                CFRelease(a);
                a = b;
                made++;
            }
        }
        if (a) CFRelease(a);
        if (reader.status == AVAssetReaderStatusFailed) die(@"decoder", reader.error);
        if (part && made < count) die(@"the file has fewer frames than asked for", nil);
        [reader cancelReading];
        [processor endSession];
        [vin markAsFinished];
        if (!audio) [writer endSessionAtSourceTime:end];
        dispatch_group_wait(audioDone, DISPATCH_TIME_FOREVER);
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        [writer finishWritingWithCompletionHandler:^{ dispatch_semaphore_signal(done); }];
        dispatch_semaphore_wait(done, DISPATCH_TIME_FOREVER);
        if (writer.status != AVAssetWriterStatusCompleted) die(@"writer", writer.error);
        [ms sortUsingSelector:@selector(compare:)];
        printf("%s, format %s: %ld source frames, start %.0f ms, processor ms per frame median %.2f, 95 %% %.2f\n", mode.UTF8String,
               four(format).UTF8String, made, startup * 1000, ms.count ? ms[ms.count / 2].doubleValue : 0,
               ms.count ? ms[ms.count * 95 / 100].doubleValue : 0);
    }
    return 0;
}
