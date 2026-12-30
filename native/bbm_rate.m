// More frames per second with Apple's frame rate converter (VTFrameRateConversion, macOS 15.4).
// Frames come in from one decoder and leave in order to one encoder. In between, pairs of
// neighbours go in small groups to several converter sessions that work at the same time: one
// session alone leaves the GPU idle most of the time. What a session makes depends only on the
// two frames it is given, so the output does not depend on how the pairs were dealt out.
#import "bbm.h"
#import <VideoToolbox/VideoToolbox.h>

static const OSType kPlain = kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange;

static VTFrameRateConversionConfiguration *configuration(int w, int h) API_AVAILABLE(macos(15.4)) {
    if (!VTFrameRateConversionConfiguration.isSupported) return nil;
    return [[VTFrameRateConversionConfiguration alloc]
        initWithFrameWidth:w frameHeight:h usePrecomputedFlow:NO
        qualityPrioritization:VTFrameRateConversionConfigurationQualityPrioritizationNormal
        revision:VTFrameRateConversionConfiguration.defaultRevision];
}

int32_t bbm_rate_supported(int32_t w, int32_t h) {
    @autoreleasepool {
        if (@available(macOS 15.4, *)) {
            if (!VTFrameRateConversionConfiguration.isSupported)
                return bbm_set_error(@"this Mac has no frame rate converter"), 0;
            VTFrameRateConversionConfiguration *c = configuration(w, h);
            if (!c) return bbm_set_error(@"the frame rate converter does not take %dx%d", w, h), 0;
            if (![c.frameSupportedPixelFormats containsObject:@(kCVPixelFormatType_64RGBAHalf)])
                return bbm_set_error(@"the frame rate converter of this macOS wants another pixel format"), 0;
            return 1;
        }
        return bbm_set_error(@"--fps and --slow need macOS 15.4 or later, which has Apple's frame rate converter"), 0;
    }
}

// Metal side of the conversion to and from half float.
@interface BbmConvert : NSObject {
  @public
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> toRgb, toY, toC;
    CVMetalTextureCacheRef cache;
}
@end
@implementation BbmConvert
- (void)dealloc {
    if (cache) CFRelease(cache);
}
- (instancetype)init {
    if (!(self = [super init])) return nil;
    id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
    if (!dev) return bbm_set_error(@"no Metal device"), nil;
    id<MTLLibrary> lib = bbm_gpu_library(dev);
    if (!lib) return nil;
    queue = [dev newCommandQueue];
    NSError *e = nil;
    toRgb = [dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"yuv_to_rgb"] error:&e];
    toY = [dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"rgb_to_y"] error:&e];
    toC = [dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"rgb_to_c"] error:&e];
    if (!queue || !toRgb || !toY || !toC) return bbm_set_error(@"Metal kernels: %@", e.localizedDescription), nil;
    CVReturn r = CVMetalTextureCacheCreate(NULL, NULL, dev, NULL, &cache);
    if (r) return bbm_set_error(@"CVMetalTextureCacheCreate: %d", r), nil;
    return self;
}

// The texture wrappers must live until the GPU is done: they go into `hold`.
- (id<MTLTexture>)texture:(CVPixelBufferRef)b plane:(size_t)i format:(MTLPixelFormat)f write:(BOOL)write
                     hold:(NSMutableArray *)hold {
    CVMetalTextureRef t = NULL;
    BOOL planar = CVPixelBufferIsPlanar(b);
    NSDictionary *a = @{(id)kCVMetalTextureUsage : @(write ? MTLTextureUsageShaderWrite : MTLTextureUsageShaderRead)};
    size_t w = planar ? CVPixelBufferGetWidthOfPlane(b, i) : CVPixelBufferGetWidth(b);
    size_t h = planar ? CVPixelBufferGetHeightOfPlane(b, i) : CVPixelBufferGetHeight(b);
    CVReturn r;
    @synchronized(self) { // all sessions share the cache
        r = CVMetalTextureCacheCreateTextureFromImage(NULL, cache, b, (__bridge CFDictionaryRef)a, f, w, h, i, &t);
    }
    if (r || !t) return bbm_set_error(@"no Metal texture for the converter: %d", r), nil;
    [hold addObject:(__bridge_transfer id)t];
    return CVMetalTextureGetTexture(t);
}

- (void)run:(id<MTLComputePipelineState>)p on:(id<MTLComputeCommandEncoder>)e textures:(NSArray<id<MTLTexture>> *)t {
    [e setComputePipelineState:p];
    for (NSUInteger i = 0; i < t.count; i++) [e setTexture:t[i] atIndex:i];
    [e dispatchThreads:MTLSizeMake(t.lastObject.width, t.lastObject.height, 1)
        threadsPerThreadgroup:MTLSizeMake(p.threadExecutionWidth, 8, 1)];
}

// 4:2:0 to half float, or back. done is called on a Metal thread, but not when 0 is returned.
- (int)convert:(CVPixelBufferRef)from to:(CVPixelBufferRef)to done:(void (^)(NSString *error))done {
    NSMutableArray *hold = [NSMutableArray new];
    BOOL in = CVPixelBufferIsPlanar(from);
    CVPixelBufferRef yuv = in ? from : to, rgb = in ? to : from;
    id<MTLTexture> y = [self texture:yuv plane:0 format:MTLPixelFormatR8Unorm write:!in hold:hold];
    id<MTLTexture> c = [self texture:yuv plane:1 format:MTLPixelFormatRG8Unorm write:!in hold:hold];
    id<MTLTexture> f = [self texture:rgb plane:0 format:MTLPixelFormatRGBA16Float write:in hold:hold];
    if (!y || !c || !f) return 0;
    id<MTLCommandBuffer> cb = [queue commandBuffer];
    id<MTLComputeCommandEncoder> e = [cb computeCommandEncoder];
    if (!e) return bbm_set_error(@"no Metal command encoder"), 0;
    if (in) [self run:toRgb on:e textures:@[ y, c, f ]];
    else [self run:toY on:e textures:@[ f, y ]], [self run:toC on:e textures:@[ f, c ]];
    [e endEncoding];
    id a = (__bridge id)from, b = (__bridge id)to; // kept until the end
    [cb addCompletedHandler:^(id<MTLCommandBuffer> x) {
        (void)a, (void)b, (void)hold;
        done(x.status == MTLCommandBufferStatusCompleted
                 ? nil : [NSString stringWithFormat:@"GPU: %@", x.error.localizedDescription]);
    }];
    [cb commit];
    return 1;
}

- (int)convertAndWait:(CVPixelBufferRef)from to:(CVPixelBufferRef)to {
    dispatch_semaphore_t s = dispatch_semaphore_create(0);
    __block NSString *error = nil;
    if (![self convert:from to:to done:^(NSString *e) { error = e; dispatch_semaphore_signal(s); }]) return 0;
    dispatch_semaphore_wait(s, DISPATCH_TIME_FOREVER);
    if (error) return bbm_set_error(@"%@", error), 0;
    return 1;
}
@end

// A frame at the output size. The scaler may still be at work on it.
@interface BbmFrame : NSObject {
  @public
    CVPixelBufferRef picture;
    dispatch_group_t ready;
    int64_t index;
}
@end
@implementation BbmFrame
- (void)dealloc { CVPixelBufferRelease(picture); }
@end

// One converter session. Everything but its creation runs on its own queue.
API_AVAILABLE(macos(15.4)) @interface BbmSession : NSObject {
  @public
    VTFrameProcessor *processor;
    dispatch_queue_t queue;
    CVPixelBufferPoolRef inPool, outPool;
    VTFrameProcessorFrame *second; // the later frame of the last pair, already converted
    int64_t secondIndex;
}
@end
@implementation BbmSession
- (void)dealloc {
    if (inPool) CFRelease(inPool);
    if (outPool) CFRelease(outPool);
}
@end

@interface BbmRateState : NSObject {
  @public
    BbmRateConfig cfg;
    BbmMedia *media;
    BbmGpu *gpu;
    BbmConvert *convert;
    NSArray *sessions; // of BbmSession
    NSMutableDictionary<NSNumber *, BbmFrame *> *frames;
    int64_t pushed;
    int32_t timescale;
    dispatch_semaphore_t slots;
    dispatch_queue_t encodeQueue;
}
@end
@implementation BbmRateState
@end

static BbmRateState *state(BbmRate *r) { return (__bridge BbmRateState *)(void *)r; }

static CVPixelBufferPoolRef pool(NSDictionary *wanted) {
    NSMutableDictionary *a = [wanted mutableCopy];
    a[(id)kCVPixelBufferPixelFormatTypeKey] = @(kCVPixelFormatType_64RGBAHalf);
    a[(id)kCVPixelBufferIOSurfacePropertiesKey] = @{};
    a[(id)kCVPixelBufferMetalCompatibilityKey] = @YES;
    CVPixelBufferPoolRef p = NULL;
    CVReturn r = CVPixelBufferPoolCreate(NULL, NULL, (__bridge CFDictionaryRef)a, &p);
    if (r) bbm_set_error(@"no picture buffers for the converter (%d)", r);
    return p;
}

static void tag(CVPixelBufferRef b, BOOL rgb) {
    CVBufferSetAttachment(b, kCVImageBufferColorPrimariesKey, kCVImageBufferColorPrimaries_ITU_R_709_2, kCVAttachmentMode_ShouldPropagate);
    CVBufferSetAttachment(b, kCVImageBufferTransferFunctionKey, kCVImageBufferTransferFunction_ITU_R_709_2, kCVAttachmentMode_ShouldPropagate);
    if (!rgb) CVBufferSetAttachment(b, kCVImageBufferYCbCrMatrixKey, kCVImageBufferYCbCrMatrix_ITU_R_709_2, kCVAttachmentMode_ShouldPropagate);
}

BbmRate *bbm_rate_open(const BbmRateConfig *c, BbmMedia *media, BbmGpu *gpu) {
    @autoreleasepool {
        BbmRateState *s = [BbmRateState new];
        s->cfg = *c;
        s->media = media;
        s->gpu = gpu;
        s->frames = [NSMutableDictionary new];
        s->timescale = bbm_media_timescale(media);
        s->slots = dispatch_semaphore_create(c->slots);
        s->encodeQueue = dispatch_queue_create("smear.order", DISPATCH_QUEUE_SERIAL);
        if (!c->direct && !gpu) return bbm_set_error(@"the frames need a scaler"), NULL;
        if (c->sessions > 0) {
            if (!bbm_rate_supported(c->width, c->height)) return NULL;
            if (!(s->convert = [BbmConvert new])) return NULL;
            if (@available(macOS 15.4, *)) {
                NSMutableArray *all = [NSMutableArray new];
                for (int i = 0; i < c->sessions; i++) {
                    BbmSession *w = [BbmSession new];
                    VTFrameRateConversionConfiguration *f = configuration(c->width, c->height);
                    NSError *e = nil;
                    w->processor = [VTFrameProcessor new];
                    if (!f || ![w->processor startSessionWithConfiguration:f error:&e])
                        return bbm_set_error(@"the frame rate converter does not start: %@", e.localizedDescription), NULL;
                    w->queue = dispatch_queue_create("smear.converter", DISPATCH_QUEUE_SERIAL);
                    w->secondIndex = -1;
                    if (!(w->inPool = pool(f.sourcePixelBufferAttributes)) || !(w->outPool = pool(f.destinationPixelBufferAttributes)))
                        return NULL;
                    [all addObject:w];
                }
                s->sessions = all;
            }
        }
        return (BbmRate *)CFBridgingRetain(s);
    }
}

// Means over areas of the luma, times 16, so that dark pictures keep their detail.
static void shrink(CVPixelBufferRef b, uint16_t *out, int w, int h) {
    CVPixelBufferLockBaseAddress(b, kCVPixelBufferLock_ReadOnly);
    const uint8_t *base = CVPixelBufferGetBaseAddressOfPlane(b, 0);
    size_t stride = CVPixelBufferGetBytesPerRowOfPlane(b, 0);
    int sw = (int)CVPixelBufferGetWidthOfPlane(b, 0), sh = (int)CVPixelBufferGetHeightOfPlane(b, 0);
    uint16_t line[8192];
    uint32_t sum[256];
    for (int y = 0; y < h; y++) {
        int y0 = y * sh / h, y1 = MAX(y0 + 1, (y + 1) * sh / h), rows = 0;
        int step = MAX(1, (y1 - y0) / 8); // at most 8 to 15 rows of each area are read
        memset(line, 0, (size_t)MIN(sw, 8192) * 2);
        for (int r = y0; r < y1; r += step, rows++) {
            const uint8_t *p = base + (size_t)r * stride;
            for (int x = 0; x < sw && x < 8192; x++) line[x] += p[x];
        }
        for (int x = 0; x < w; x++) {
            int x0 = x * sw / w, x1 = MAX(x0 + 1, (x + 1) * sw / w);
            sum[x] = 0;
            for (int k = x0; k < x1; k++) sum[x] += line[k];
            out[y * w + x] = (uint16_t)((sum[x] * 16 + (uint32_t)((x1 - x0) * rows) / 2) / (uint32_t)((x1 - x0) * rows));
        }
    }
    CVPixelBufferUnlockBaseAddress(b, kCVPixelBufferLock_ReadOnly);
}

int32_t bbm_rate_push(BbmRate *r, uint16_t *small, size_t n_small, double *times, size_t n_times) {
    @autoreleasepool {
        BbmRateState *s = state(r);
        CMSampleBufferRef held = bbm_media_held(s->media);
        CVPixelBufferRef src = held ? CMSampleBufferGetImageBuffer(held) : NULL;
        if (!src) return bbm_set_error(@"no frame to take"), -1;
        if (n_small != (size_t)s->cfg.small_width * (size_t)s->cfg.small_height || s->cfg.small_width > 256 || n_times != 2)
            return bbm_set_error(@"wrong size of the small picture"), -1;
        // the shrunk picture comes from the decoded frame: no need to wait for the scaler
        CVPixelBufferRef look = src;
        BOOL deep = CVPixelBufferGetPixelFormatType(src) != kPlain;
        BbmFrame *f = [BbmFrame new];
        f->index = s->pushed;
        f->ready = dispatch_group_create();
        if (s->cfg.direct) {
            if ((int)CVPixelBufferGetWidth(src) != s->cfg.width || (int)CVPixelBufferGetHeight(src) != s->cfg.height)
                return bbm_set_error(@"frame size changed to %zux%zu", CVPixelBufferGetWidth(src), CVPixelBufferGetHeight(src)), -1;
            f->picture = CVPixelBufferRetain(src);
        } else {
            f->picture = s->cfg.sessions ? bbm_media_new_picture(s->media) : bbm_new_picture(s->cfg.width, s->cfg.height, kPlain);
            if (!f->picture) return -1;
            dispatch_group_enter(f->ready);
            BbmMedia *m = s->media;
            if (!bbm_gpu_submit(s->gpu, src, f->picture, ^(NSString *error) {
                    if (error) bbm_media_fail(m, error);
                    dispatch_group_leave(f->ready);
                })) {
                dispatch_group_leave(f->ready);
                return -1;
            }
            if (deep) { // 10 bit: look at the 8 bit result
                dispatch_group_wait(f->ready, DISPATCH_TIME_FOREVER);
                look = f->picture;
            }
        }
        shrink(look, small, s->cfg.small_width, s->cfg.small_height);
        tag(f->picture, NO);
        CMTime t = CMSampleBufferGetPresentationTimeStamp(held), d = CMSampleBufferGetDuration(held);
        times[0] = CMTimeGetSeconds(t);
        times[1] = CMTIME_IS_NUMERIC(d) ? CMTimeGetSeconds(d) : 0;
        if (s->cfg.sessions) s->frames[@(s->pushed)] = f;
        s->pushed++;
        return 1;
    }
}

static VTFrameProcessorFrame *half_float(BbmRateState *s, BbmSession *w, BbmFrame *f, CMTime t) API_AVAILABLE(macos(15.4)) {
    CVPixelBufferRef b = NULL;
    dispatch_group_wait(f->ready, DISPATCH_TIME_FOREVER);
    if (CVPixelBufferPoolCreatePixelBuffer(NULL, w->inPool, &b)) return bbm_set_error(@"out of memory for the converter"), nil;
    tag(b, YES);
    VTFrameProcessorFrame *v = [s->convert convertAndWait:f->picture to:b]
                                   ? [[VTFrameProcessorFrame alloc] initWithBuffer:b presentationTimeStamp:t] : nil;
    CVPixelBufferRelease(b);
    return v;
}

// Now and then the first picture of a session is all plus or minus infinity, and the converter
// still reports success. A grid of points tells: real values stay near 0 to 1.
static BOOL is_sound(CVPixelBufferRef b) {
    if (CVPixelBufferLockBaseAddress(b, kCVPixelBufferLock_ReadOnly)) return NO;
    const uint8_t *base = CVPixelBufferGetBaseAddress(b);
    size_t stride = CVPixelBufferGetBytesPerRow(b), w = CVPixelBufferGetWidth(b), h = CVPixelBufferGetHeight(b);
    BOOL good = YES;
    for (size_t j = 0; good && j < 18; j++)
        for (size_t i = 0; i < 32; i++) {
            const uint16_t *p = (const uint16_t *)(base + j * h / 18 * stride) + i * w / 32 * 4;
            for (int c = 0; c < 3; c++) good = good && (p[c] & 0x7fff) < 0x4800; // below 8, and a number
        }
    CVPixelBufferUnlockBaseAddress(b, kCVPixelBufferLock_ReadOnly);
    return good;
}

// Makes the frames between a and b. Each target is ready when its group is left.
static BOOL make_frames(BbmRateState *s, BbmSession *w, BbmFrame *a, BbmFrame *b, NSArray<NSNumber *> *phases,
                        NSArray<BbmFrame *> *targets) API_AVAILABLE(macos(15.4)) {
    BOOL follows = w->secondIndex == a->index;
    // the times only have to rise: the converter goes by the phases
    CMTime ta = CMTimeMake(a->index * 1000, 1000), tb = CMTimeMake(b->index * 1000, 1000);
    VTFrameProcessorFrame *first = follows ? w->second : half_float(s, w, a, ta);
    VTFrameProcessorFrame *second = first ? half_float(s, w, b, tb) : nil;
    if (!second) return NO;
    NSMutableArray<VTFrameProcessorFrame *> *made = [NSMutableArray new];
    for (NSNumber *p in phases) {
        CVPixelBufferRef o = NULL;
        if (CVPixelBufferPoolCreatePixelBuffer(NULL, w->outPool, &o)) return bbm_set_error(@"out of memory for the converter"), NO;
        [made addObject:[[VTFrameProcessorFrame alloc] initWithBuffer:o presentationTimeStamp:CMTimeMake(a->index * 1000 + (int64_t)(p.doubleValue * 1000), 1000)]];
        CVPixelBufferRelease(o);
    }
    BOOL good = NO;
    for (int attempt = 0; !good && attempt < 3; attempt++) {
        BOOL next = follows && attempt == 0;
        VTFrameRateConversionParameters *q = [[VTFrameRateConversionParameters alloc]
            initWithSourceFrame:first nextFrame:second opticalFlow:nil interpolationPhase:phases
                 submissionMode:next ? VTFrameRateConversionParametersSubmissionModeSequential
                                     : VTFrameRateConversionParametersSubmissionModeRandom
              destinationFrames:made];
        if (!q) return bbm_set_error(@"the frame rate converter refuses the frames"), NO;
        NSError *e = nil;
        if (![w->processor processWithParameters:q error:&e])
            return bbm_set_error(@"frame rate converter: %@", e.localizedDescription), NO;
        good = YES;
        for (VTFrameProcessorFrame *v in made) good = good && is_sound(v.buffer);
    }
    if (!good) return bbm_set_error(@"frame rate converter: no valid picture after frame %lld", a->index), NO;
    w->second = second;
    w->secondIndex = b->index;
    BbmMedia *m = s->media;
    for (NSUInteger i = 0; i < made.count; i++) {
        BbmFrame *t = targets[i];
        dispatch_group_enter(t->ready);
        if (![s->convert convert:made[i].buffer to:t->picture done:^(NSString *error) {
                if (error) bbm_media_fail(m, error);
                dispatch_group_leave(t->ready);
            }]) {
            dispatch_group_leave(t->ready);
            return NO;
        }
    }
    return YES;
}

static NSString *last_error(void) {
    uint8_t text[1024];
    size_t n = bbm_last_error(text, sizeof text);
    return [[NSString alloc] initWithBytes:text length:n encoding:NSUTF8StringEncoding] ?: @"unknown error";
}

int32_t bbm_rate_make(BbmRate *r, int64_t index, const float *phases, size_t n, const int64_t *pts, size_t n_pts, int32_t done) {
    @autoreleasepool {
        BbmRateState *s = state(r);
        NSString *failed = bbm_media_failure(s->media);
        if (failed) return bbm_set_error(@"%@", failed), -1;
        BbmFrame *a = s->frames[@(index)], *b = s->frames[@(index + 1)];
        if (!a || n != n_pts || !s->cfg.sessions || (int)n > s->cfg.slots) return bbm_set_error(@"wrong request for frames"), -1;
        NSMutableArray<NSNumber *> *between = [NSMutableArray new];
        NSMutableArray<BbmFrame *> *targets = [NSMutableArray new];
        dispatch_group_t all = dispatch_group_create(); // left once the converter is done with this pair
        BbmMedia *m = s->media;
        for (size_t i = 0; i < n; i++) {
            if (phases[i] > 0 && !b) return bbm_set_error(@"there is no frame after %lld", index), -1;
            BbmFrame *out = phases[i] <= 0 ? a : phases[i] >= 1 ? b : nil;
            BOOL made = !out;
            dispatch_semaphore_wait(s->slots, DISPATCH_TIME_FOREVER);
            if (made) {
                out = [BbmFrame new];
                out->ready = dispatch_group_create();
                out->picture = bbm_media_new_picture(m);
                if (!out->picture) return dispatch_semaphore_signal(s->slots), -1;
                tag(out->picture, NO);
                [between addObject:@(phases[i])];
                [targets addObject:out];
                if (between.count == 1) dispatch_group_enter(all);
            }
            CMTime t = CMTimeMake(pts[i], s->timescale), d = CMTimeMake(s->cfg.ticks, s->timescale);
            dispatch_async(s->encodeQueue, ^{
                if (made) dispatch_group_wait(all, DISPATCH_TIME_FOREVER);
                dispatch_group_wait(out->ready, DISPATCH_TIME_FOREVER);
                if (!bbm_media_failure(m)) bbm_media_encode(m, out->picture, t, d);
                dispatch_semaphore_signal(s->slots);
            });
        }
        if (between.count) {
            if (@available(macOS 15.4, *)) {
                BbmSession *w = s->sessions[(NSUInteger)(index / s->cfg.group) % s->sessions.count];
                dispatch_async(w->queue, ^{
                    @autoreleasepool {
                        if (!bbm_media_failure(m) && !make_frames(s, w, a, b, between, targets)) bbm_media_fail(m, last_error());
                        dispatch_group_leave(all);
                    }
                });
            }
        }
        if (done) [s->frames removeObjectForKey:@(index)];
        return 1;
    }
}

int32_t bbm_rate_finish(BbmRate *r) {
    @autoreleasepool {
        BbmRateState *s = state(r);
        dispatch_sync(s->encodeQueue, ^{});
        NSString *failed = bbm_media_failure(s->media);
        if (failed) return bbm_set_error(@"%@", failed), -1;
        return 1;
    }
}

void bbm_rate_free(BbmRate *r) {
    if (!r) return;
    @autoreleasepool {
        BbmRateState *s = state(r);
        dispatch_sync(s->encodeQueue, ^{});
        if (@available(macOS 15.4, *))
            for (BbmSession *w in s->sessions) {
                dispatch_sync(w->queue, ^{});
                [w->processor endSession];
            }
        [s->frames removeAllObjects];
        CFRelease(r);
    }
}

int32_t bbm_rate_round_trip(int32_t w, int32_t h, const uint8_t *y, size_t ny, const uint8_t *uv, size_t nuv,
                            uint8_t *oy, size_t noy, uint8_t *ouv, size_t nouv) {
    @autoreleasepool {
        size_t row = (size_t)w, luma = row * (size_t)h;
        if (ny != luma || noy != luma || nuv != luma / 2 || nouv != luma / 2) return bbm_set_error(@"plane sizes do not fit"), 0;
        BbmConvert *c = [BbmConvert new];
        CVPixelBufferRef a = bbm_new_picture(w, h, kPlain), b = bbm_new_picture(w, h, kCVPixelFormatType_64RGBAHalf);
        int ok = c && a && b;
        if (ok) {
            CVPixelBufferLockBaseAddress(a, 0);
            bbm_copy_plane(a, 0, (uint8_t *)y, row, YES);
            bbm_copy_plane(a, 1, (uint8_t *)uv, row, YES);
            CVPixelBufferUnlockBaseAddress(a, 0);
            ok = [c convertAndWait:a to:b] && [c convertAndWait:b to:a];
        }
        if (ok) {
            CVPixelBufferLockBaseAddress(a, kCVPixelBufferLock_ReadOnly);
            bbm_copy_plane(a, 0, oy, row, NO);
            bbm_copy_plane(a, 1, ouv, row, NO);
            CVPixelBufferUnlockBaseAddress(a, kCVPixelBufferLock_ReadOnly);
        }
        CVPixelBufferRelease(a);
        CVPixelBufferRelease(b);
        return ok;
    }
}
