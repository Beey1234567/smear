// Metal side: pipelines, tables and textures are made once, frames only bind them.
#import "bbm.h"
#import <Metal/Metal.h>
#include <stdarg.h>

static const unsigned char kLibrary[] = {
#include "kernels_metallib.inc"
};

static NSString *gError;
static NSLock *gErrorLock;

__attribute__((constructor)) static void init_error(void) { gErrorLock = [NSLock new]; }

void bbm_set_error(NSString *format, ...) {
    va_list args;
    va_start(args, format);
    NSString *s = [[NSString alloc] initWithFormat:format arguments:args];
    va_end(args);
    [gErrorLock lock];
    gError = s;
    [gErrorLock unlock];
}

size_t bbm_last_error(uint8_t *buf, size_t len) {
    [gErrorLock lock];
    NSData *d = [(gError ?: @"unknown error") dataUsingEncoding:NSUTF8StringEncoding];
    [gErrorLock unlock];
    size_t n = MIN(len, d.length);
    memcpy(buf, d.bytes, n);
    return n;
}

@interface BbmGpuState : NSObject {
  @public
    BbmGpuConfig cfg;
    id<MTLDevice> dev;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> hY, hC, vY, vC;
    id<MTLBuffer> starts[4], weights[4];
    id<MTLTexture> midY, midC, full;
    id<MTLTexture> overY, overC;
    CVMetalTextureCacheRef cache;
}
@end
@implementation BbmGpuState
- (void)dealloc {
    if (cache) CFRelease(cache);
}
@end

static BbmGpuState *state(BbmGpu *g) { return (__bridge BbmGpuState *)(void *)g; }
static int taps_of(const BbmGpuConfig *c, int axis) {
    return axis == 0 ? c->taps_lh : axis == 1 ? c->taps_lv : axis == 2 ? c->taps_ch : c->taps_cv;
}
static int out_len(const BbmGpuConfig *c, int axis) {
    int n = axis % 2 ? c->dst_height : c->dst_width;
    return axis >= 2 && c->mode == 0 ? n / 2 : n;
}

static id<MTLComputePipelineState> pipeline(BbmGpuState *s, id<MTLLibrary> lib, NSString *name,
                                            int taps, int overlay, int mode) {
    MTLFunctionConstantValues *v = [MTLFunctionConstantValues new];
    bool o = overlay != 0;
    [v setConstantValue:&taps type:MTLDataTypeInt atIndex:0];
    [v setConstantValue:&o type:MTLDataTypeBool atIndex:1];
    [v setConstantValue:&mode type:MTLDataTypeInt atIndex:2];
    NSError *e = nil;
    id<MTLFunction> f = [lib newFunctionWithName:name constantValues:v error:&e];
    id<MTLComputePipelineState> p = f ? [s->dev newComputePipelineStateWithFunction:f error:&e] : nil;
    if (!p) bbm_set_error(@"Metal kernel %@: %@", name, e.localizedDescription);
    return p;
}

static id<MTLTexture> texture(BbmGpuState *s, MTLPixelFormat f, int w, int h, MTLStorageMode m) {
    MTLTextureDescriptor *d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:f
                                                                                 width:(NSUInteger)w
                                                                                height:(NSUInteger)h
                                                                             mipmapped:NO];
    d.storageMode = m;
    d.usage = MTLTextureUsageShaderRead | (m == MTLStorageModePrivate ? MTLTextureUsageShaderWrite : 0);
    return [s->dev newTextureWithDescriptor:d];
}

id<MTLLibrary> bbm_gpu_library(id<MTLDevice> device) {
    NSError *e = nil;
    dispatch_data_t data = dispatch_data_create(kLibrary, sizeof kLibrary, NULL, ^{});
    id<MTLLibrary> lib = [device newLibraryWithData:data error:&e];
    if (!lib) bbm_set_error(@"Metal library: %@", e.localizedDescription);
    return lib;
}

BbmGpu *bbm_gpu_new(const BbmGpuConfig *c) {
    @autoreleasepool {
        BbmGpuState *s = [BbmGpuState new];
        s->cfg = *c;
        s->dev = MTLCreateSystemDefaultDevice();
        if (!s->dev) return bbm_set_error(@"no Metal device"), NULL;
        s->queue = [s->dev newCommandQueue];
        id<MTLLibrary> lib = bbm_gpu_library(s->dev);
        if (!lib) return NULL;

        BOOL direct = c->mode == 0;
        if (!(s->hY = pipeline(s, lib, @"scale_h", c->taps_lh, 0, c->mode)) ||
            !(s->hC = pipeline(s, lib, @"scale_h", c->taps_ch, 0, c->mode)) ||
            !(s->vY = pipeline(s, lib, direct ? @"direct_y" : @"color_y", c->taps_lv, c->overlay, c->mode)) ||
            !(s->vC = pipeline(s, lib, direct ? @"direct_c" : @"color_c", c->taps_cv, c->overlay, c->mode)))
            return NULL;

        // The colour path needs float: near black the output gamma turns the rounding of
        // 16 bit samples into visible steps.
        s->midY = texture(s, direct ? MTLPixelFormatR16Unorm : MTLPixelFormatR32Float, c->dst_width,
                          c->src_height, MTLStorageModePrivate);
        s->midC = texture(s, direct ? MTLPixelFormatRG16Unorm : MTLPixelFormatRG32Float, out_len(c, 2),
                          c->src_height / 2, MTLStorageModePrivate);
        if (!direct)
            s->full = texture(s, MTLPixelFormatRG16Unorm, c->dst_width, c->dst_height, MTLStorageModePrivate);
        if (!s->midY || !s->midC || (!direct && !s->full))
            return bbm_set_error(@"out of GPU memory for %dx%d", c->dst_width, c->src_height), NULL;
        CVReturn r = CVMetalTextureCacheCreate(NULL, NULL, s->dev, NULL, &s->cache);
        if (r) return bbm_set_error(@"CVMetalTextureCacheCreate: %d", r), NULL;
        return (BbmGpu *)CFBridgingRetain(s);
    }
}

void bbm_gpu_free(BbmGpu *gpu) { if (gpu) CFRelease(gpu); }

int32_t bbm_gpu_set_axis(BbmGpu *gpu, int32_t axis, const int32_t *starts, size_t ns,
                         const float *weights, size_t nw) {
    BbmGpuState *s = state(gpu);
    if (axis < 0 || axis > 3) return bbm_set_error(@"no axis %d", axis), 0;
    int n = out_len(&s->cfg, axis), taps = taps_of(&s->cfg, axis);
    if (ns != (size_t)n || nw != (size_t)n * (size_t)taps)
        return bbm_set_error(@"axis %d wants %d starts and %d weights, got %zu and %zu", axis, n,
                             n * taps, ns, nw), 0;
    s->starts[axis] = [s->dev newBufferWithBytes:starts length:ns * 4 options:MTLResourceStorageModeShared];
    s->weights[axis] = [s->dev newBufferWithBytes:weights length:nw * 4 options:MTLResourceStorageModeShared];
    if (!s->starts[axis] || !s->weights[axis]) return bbm_set_error(@"out of GPU memory"), 0;
    return 1;
}

int32_t bbm_gpu_set_overlay(BbmGpu *gpu, const uint16_t *luma, size_t nl, const uint16_t *chroma, size_t nc) {
    BbmGpuState *s = state(gpu);
    int w = s->cfg.dst_width, h = s->cfg.dst_height;
    if (nl != (size_t)w * (size_t)h * 2 || nc != (size_t)w * (size_t)h)
        return bbm_set_error(@"overlay planes have the wrong size"), 0;
    s->overY = texture(s, MTLPixelFormatRG16Unorm, w, h, MTLStorageModeShared);
    s->overC = texture(s, MTLPixelFormatRGBA16Unorm, w / 2, h / 2, MTLStorageModeShared);
    if (!s->overY || !s->overC) return bbm_set_error(@"out of GPU memory"), 0;
    [s->overY replaceRegion:MTLRegionMake2D(0, 0, (NSUInteger)w, (NSUInteger)h) mipmapLevel:0
                  withBytes:luma bytesPerRow:(NSUInteger)w * 4];
    [s->overC replaceRegion:MTLRegionMake2D(0, 0, (NSUInteger)w / 2, (NSUInteger)h / 2) mipmapLevel:0
                  withBytes:chroma bytesPerRow:(NSUInteger)w * 4];
    return 1;
}

static CVMetalTextureRef plane(BbmGpuState *s, CVPixelBufferRef b, size_t i, MTLPixelFormat f, BOOL write) {
    CVMetalTextureRef t = NULL;
    NSDictionary *attrs = @{(id)kCVMetalTextureUsage :
                                @(write ? MTLTextureUsageShaderWrite : MTLTextureUsageShaderRead)};
    CVReturn r = CVMetalTextureCacheCreateTextureFromImage(
        NULL, s->cache, b, (__bridge CFDictionaryRef)attrs, f, CVPixelBufferGetWidthOfPlane(b, i),
        CVPixelBufferGetHeightOfPlane(b, i), i, &t);
    if (r || !t) return bbm_set_error(@"no Metal texture for plane %zu: %d", i, r), NULL;
    return t;
}

static void dispatch(id<MTLComputeCommandEncoder> e, id<MTLComputePipelineState> p, id<MTLTexture> size) {
    NSUInteger w = p.threadExecutionWidth, h = p.maxTotalThreadsPerThreadgroup / w;
    [e dispatchThreads:MTLSizeMake(size.width, size.height, 1)
        threadsPerThreadgroup:MTLSizeMake(w, MIN(h, 16), 1)];
}

static void encode_h(BbmGpuState *s, id<MTLComputeCommandEncoder> e, id<MTLTexture> y, id<MTLTexture> c) {
    [e setComputePipelineState:s->hY];
    [e setTexture:y atIndex:0];
    [e setTexture:s->midY atIndex:1];
    [e setBuffer:s->starts[0] offset:0 atIndex:0];
    [e setBuffer:s->weights[0] offset:0 atIndex:1];
    dispatch(e, s->hY, s->midY);
    [e setComputePipelineState:s->hC];
    [e setTexture:c atIndex:0];
    [e setTexture:s->midC atIndex:1];
    [e setBuffer:s->starts[2] offset:0 atIndex:0];
    [e setBuffer:s->weights[2] offset:0 atIndex:1];
    dispatch(e, s->hC, s->midC);
}

static void encode_v(BbmGpuState *s, id<MTLComputeCommandEncoder> e, id<MTLTexture> y) {
    [e setComputePipelineState:s->vY];
    [e setBuffer:s->starts[1] offset:0 atIndex:0];
    [e setBuffer:s->weights[1] offset:0 atIndex:1];
    if (s->cfg.mode == 0) {
        [e setTexture:s->midY atIndex:0];
        [e setTexture:y atIndex:1];
        if (s->overY) [e setTexture:s->overY atIndex:2];
        [e setBytes:&s->cfg.color length:sizeof(BbmColor) atIndex:2];
    } else {
        [e setTexture:s->midY atIndex:0];
        [e setTexture:s->midC atIndex:1];
        [e setTexture:y atIndex:2];
        [e setTexture:s->full atIndex:3];
        if (s->overY) [e setTexture:s->overY atIndex:4];
        [e setBuffer:s->starts[3] offset:0 atIndex:2];
        [e setBuffer:s->weights[3] offset:0 atIndex:3];
        [e setBytes:&s->cfg.taps_cv length:4 atIndex:4];
        [e setBytes:&s->cfg.color length:sizeof(BbmColor) atIndex:5];
    }
    dispatch(e, s->vY, y);
}

static void encode_c(BbmGpuState *s, id<MTLComputeCommandEncoder> e, id<MTLTexture> c) {
    [e setComputePipelineState:s->vC];
    [e setTexture:s->cfg.mode == 0 ? s->midC : s->full atIndex:0];
    [e setTexture:c atIndex:1];
    if (s->overC) [e setTexture:s->overC atIndex:2];
    if (s->cfg.mode == 0) {
        [e setBuffer:s->starts[3] offset:0 atIndex:0];
        [e setBuffer:s->weights[3] offset:0 atIndex:1];
        [e setBytes:&s->cfg.color length:sizeof(BbmColor) atIndex:2];
    }
    dispatch(e, s->vC, c);
}

// stages: bit 0 horizontal, bit 1 vertical, bit 2 chroma
static int submit(BbmGpuState *s, CVPixelBufferRef src, CVPixelBufferRef dst, int stages,
                  void (^done)(NSString *error, double ms)) {
    for (int i = 0; i < 4; i++)
        if (!s->starts[i]) return bbm_set_error(@"axis %d has no filter table", i), 0;
    if (s->cfg.overlay && !s->overY) return bbm_set_error(@"overlay planes are missing"), 0;
    if ((int)CVPixelBufferGetWidth(src) != s->cfg.src_width || (int)CVPixelBufferGetHeight(src) != s->cfg.src_height)
        return bbm_set_error(@"frame size changed to %zux%zu", CVPixelBufferGetWidth(src),
                             CVPixelBufferGetHeight(src)), 0;
    BOOL wide = s->cfg.src_depth > 8;
    struct { CVMetalTextureRef t[4]; } hold = {0}; // blocks cannot capture a bare array
    CVMetalTextureRef *t = hold.t;
    BOOL ok = (t[0] = plane(s, src, 0, wide ? MTLPixelFormatR16Unorm : MTLPixelFormatR8Unorm, NO)) &&
              (t[1] = plane(s, src, 1, wide ? MTLPixelFormatRG16Unorm : MTLPixelFormatRG8Unorm, NO)) &&
              (t[2] = plane(s, dst, 0, MTLPixelFormatR8Unorm, YES)) &&
              (t[3] = plane(s, dst, 1, MTLPixelFormatRG8Unorm, YES));
    void (^release)(void) = ^{ for (int i = 0; i < 4; i++) if (hold.t[i]) CFRelease(hold.t[i]); };
    if (!ok) return release(), 0;

    id<MTLCommandBuffer> cb = [s->queue commandBuffer];
    id<MTLComputeCommandEncoder> e = [cb computeCommandEncoderWithDispatchType:MTLDispatchTypeConcurrent];
    if (stages & 1) encode_h(s, e, CVMetalTextureGetTexture(t[0]), CVMetalTextureGetTexture(t[1]));
    if (stages & 1) [e memoryBarrierWithScope:MTLBarrierScopeTextures];
    if (stages & 2) encode_v(s, e, CVMetalTextureGetTexture(t[2]));
    if ((stages & 2) && s->cfg.mode) [e memoryBarrierWithScope:MTLBarrierScopeTextures];
    if (stages & 4) encode_c(s, e, CVMetalTextureGetTexture(t[3]));
    [e endEncoding];
    CVPixelBufferRetain(src);
    CVPixelBufferRetain(dst);
    [cb addCompletedHandler:^(id<MTLCommandBuffer> b) {
        NSString *err = b.status == MTLCommandBufferStatusCompleted
                            ? nil : [NSString stringWithFormat:@"GPU: %@", b.error.localizedDescription];
        done(err, (b.GPUEndTime - b.GPUStartTime) * 1000);
        release();
        CVPixelBufferRelease(src);
        CVPixelBufferRelease(dst);
    }];
    [cb commit];
    return 1;
}

int bbm_gpu_submit(BbmGpu *gpu, CVPixelBufferRef src, CVPixelBufferRef dst, void (^done)(NSString *)) {
    return submit(state(gpu), src, dst, 7, ^(NSString *err, double ms) { done(err); });
}

CVPixelBufferRef bbm_new_picture(int w, int h, OSType format) {
    CVPixelBufferRef b = NULL;
    NSDictionary *attrs = @{(id)kCVPixelBufferIOSurfacePropertiesKey : @{},
                            (id)kCVPixelBufferMetalCompatibilityKey : @YES};
    CVReturn r = CVPixelBufferCreate(NULL, (size_t)w, (size_t)h, format, (__bridge CFDictionaryRef)attrs, &b);
    if (r) bbm_set_error(@"CVPixelBufferCreate: %d", r);
    return b;
}

void bbm_copy_plane(CVPixelBufferRef b, size_t i, uint8_t *packed, size_t row, BOOL to_buffer) {
    uint8_t *p = CVPixelBufferGetBaseAddressOfPlane(b, i);
    size_t stride = CVPixelBufferGetBytesPerRowOfPlane(b, i), h = CVPixelBufferGetHeightOfPlane(b, i);
    for (size_t y = 0; y < h; y++)
        to_buffer ? memcpy(p + y * stride, packed + y * row, row) : memcpy(packed + y * row, p + y * stride, row);
}

static int make_pair(BbmGpuState *s, CVPixelBufferRef *src, CVPixelBufferRef *dst) {
    *src = bbm_new_picture(s->cfg.src_width, s->cfg.src_height, s->cfg.src_depth > 8
                      ? kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange
                      : kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange);
    *dst = bbm_new_picture(s->cfg.dst_width, s->cfg.dst_height, kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange);
    if (*src && *dst) return 1;
    CVPixelBufferRelease(*src);
    CVPixelBufferRelease(*dst);
    return 0;
}

int32_t bbm_gpu_run_raw(BbmGpu *gpu, const uint8_t *y, size_t ny, const uint8_t *uv, size_t nuv,
                        uint8_t *oy, size_t noy, uint8_t *ouv, size_t nouv) {
    @autoreleasepool {
        BbmGpuState *s = state(gpu);
        size_t row = (size_t)s->cfg.src_width * (s->cfg.src_depth > 8 ? 2 : 1), h = (size_t)s->cfg.src_height;
        size_t dw = (size_t)s->cfg.dst_width, dh = (size_t)s->cfg.dst_height;
        if (ny != row * h || nuv != row * h / 2 || noy != dw * dh || nouv != dw * dh / 2)
            return bbm_set_error(@"plane sizes do not fit the configuration"), 0;
        CVPixelBufferRef src, dst;
        if (!make_pair(s, &src, &dst)) return 0;
        CVPixelBufferLockBaseAddress(src, 0);
        bbm_copy_plane(src, 0, (uint8_t *)y, row, YES);
        bbm_copy_plane(src, 1, (uint8_t *)uv, row, YES);
        CVPixelBufferUnlockBaseAddress(src, 0);
        dispatch_semaphore_t sem = dispatch_semaphore_create(0);
        __block NSString *err = nil;
        int ok = submit(s, src, dst, 7, ^(NSString *e, double ms) { err = e; dispatch_semaphore_signal(sem); });
        if (ok) dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
        if (err) bbm_set_error(@"%@", err), ok = 0;
        if (ok) {
            CVPixelBufferLockBaseAddress(dst, kCVPixelBufferLock_ReadOnly);
            bbm_copy_plane(dst, 0, oy, dw, NO);
            bbm_copy_plane(dst, 1, ouv, dw, NO);
            CVPixelBufferUnlockBaseAddress(dst, kCVPixelBufferLock_ReadOnly);
        }
        CVPixelBufferRelease(src);
        CVPixelBufferRelease(dst);
        return ok;
    }
}

static int compare(const void *a, const void *b) {
    double d = *(const double *)a - *(const double *)b;
    return d < 0 ? -1 : d > 0;
}

int32_t bbm_gpu_time(BbmGpu *gpu, int32_t iterations, double *out, size_t n_out) {
    BbmGpuState *s = state(gpu);
    static const int stages[4] = {7, 1, 2, 4};
    if (iterations < 1 || n_out != 4) return bbm_set_error(@"bad timing request"), 0;
    CVPixelBufferRef src, dst;
    if (!make_pair(s, &src, &dst)) return 0;
    double *ms = calloc((size_t)iterations, sizeof(double));
    int ok = 1;
    for (int k = 0; k < 4 && ok; k++) {
        for (int i = 0; i < iterations && ok; i++) {
            @autoreleasepool {
                dispatch_semaphore_t sem = dispatch_semaphore_create(0);
                __block NSString *err = nil;
                __block double t = 0;
                ok = submit(s, src, dst, stages[k], ^(NSString *e, double m) {
                    err = e, t = m;
                    dispatch_semaphore_signal(sem);
                });
                if (ok) dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
                if (err) bbm_set_error(@"%@", err), ok = 0;
                ms[i] = t;
            }
        }
        qsort(ms, (size_t)iterations, sizeof(double), compare);
        out[k] = ms[iterations / 2];
    }
    free(ms);
    CVPixelBufferRelease(src);
    CVPixelBufferRelease(dst);
    return ok;
}
