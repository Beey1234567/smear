// Apple's noise filter over time (VTTemporalNoiseFilterConfiguration, macOS 26) on raw frames.
// Only for the measurement in docs/encoders-mac.md, not a part of smear.
//   clang -O2 -fobjc-arc -Wall scripts/apple-noise.m -o build/apple-noise -framework Foundation \
//     -framework CoreMedia -framework CoreVideo -framework VideoToolbox
//   apple-noise formats
//   apple-noise STRENGTH IN.nv12 OUT.nv12 [REPEAT]     1920x1080, 8 bit; STRENGTH 0 to 1
// All frames are read first and written last, so that the time printed is the filter alone.
// REPEAT runs the filter over the frames that many times for a longer measurement.
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>
#import <VideoToolbox/VideoToolbox.h>

enum { W = 1920, H = 1080, FRAME = W * H * 3 / 2 };

static void die(NSString *what, NSError *e) {
    fprintf(stderr, "apple-noise: %s %s\n", what.UTF8String, e ? e.description.UTF8String : "");
    exit(1);
}

static CVPixelBufferRef buffer(OSType format, NSDictionary *more) {
    NSMutableDictionary *a = [more mutableCopy] ?: [NSMutableDictionary new];
    a[(id)kCVPixelBufferIOSurfacePropertiesKey] = @{};
    a[(id)kCVPixelBufferPixelFormatTypeKey] = @(format);
    CVPixelBufferRef b = NULL;
    if (CVPixelBufferCreate(NULL, W, H, format, (__bridge CFDictionaryRef)a, &b)) die(@"no picture buffer", nil);
    return b;
}

static void copy(CVPixelBufferRef b, uint8_t *raw, BOOL in) {
    CVPixelBufferLockBaseAddress(b, 0);
    for (size_t p = 0; p < 2; p++) {
        uint8_t *base = CVPixelBufferGetBaseAddressOfPlane(b, p);
        size_t stride = CVPixelBufferGetBytesPerRowOfPlane(b, p);
        for (size_t y = 0; y < H / (p + 1); y++, raw += W)
            in ? memcpy(base + y * stride, raw, W) : memcpy(raw, base + y * stride, W);
    }
    CVPixelBufferUnlockBaseAddress(b, 0);
}

int main(int argc, char **argv) {
    @autoreleasepool {
        if (!VTTemporalNoiseFilterConfiguration.isSupported) die(@"not supported on this Mac", nil);
        // it takes only Apple's compressed layouts; this is the lossless one of 8 bit 4:2:0
        OSType plain = kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, format = kCVPixelFormatType_Lossless_420YpCbCr8BiPlanarVideoRange;
        VTTemporalNoiseFilterConfiguration *c =
            [[VTTemporalNoiseFilterConfiguration alloc] initWithFrameWidth:W frameHeight:H sourcePixelFormat:format];
        if (!c) die(@"1920x1080 in 8 bit 4:2:0 is refused", nil);
        if (argc == 2) {
            for (NSNumber *n in VTTemporalNoiseFilterConfiguration.supportedSourcePixelFormats) {
                uint32_t f = n.unsignedIntValue;
                printf("%c%c%c%c ", f >> 24, (f >> 16) & 255, (f >> 8) & 255, f & 255);
            }
            CMVideoDimensions a = VTTemporalNoiseFilterConfiguration.minimumDimensions, z = VTTemporalNoiseFilterConfiguration.maximumDimensions;
            printf("\n%dx%d to %dx%d, looks at %ld frames before and %ld after\n", a.width, a.height, z.width, z.height,
                   (long)c.previousFrameCount, (long)c.nextFrameCount);
            return 0;
        }
        if (argc < 4) die(@"usage: apple-noise formats | STRENGTH IN OUT [REPEAT]", nil);
        float strength = atof(argv[1]);
        int repeat = argc > 4 ? atoi(argv[4]) : 1;
        NSMutableData *raw = [NSMutableData dataWithContentsOfFile:@(argv[2])];
        long n = (long)raw.length / FRAME;
        if (n < 2) die(@"too few frames", nil);
        NSMutableArray<VTFrameProcessorFrame *> *in = [NSMutableArray new], *out = [NSMutableArray new];
        CVPixelBufferRef between = buffer(plain, nil);
        VTPixelTransferSessionRef layout = NULL;
        if (VTPixelTransferSessionCreate(NULL, &layout)) die(@"no pixel transfer", nil);
        for (long i = 0; i < 2 * n; i++) {
            CVPixelBufferRef b = buffer(format, i < n ? c.sourcePixelBufferAttributes : c.destinationPixelBufferAttributes);
            if (i < n) {
                copy(between, (uint8_t *)raw.mutableBytes + i * FRAME, YES);
                if (VTPixelTransferSessionTransferImage(layout, between, b)) die(@"pixel transfer", nil);
            }
            [i < n ? in : out addObject:[[VTFrameProcessorFrame alloc] initWithBuffer:b presentationTimeStamp:CMTimeMake(i % n, 60)]];
            CVPixelBufferRelease(b);
        }
        VTFrameProcessor *p = [VTFrameProcessor new];
        NSError *e = nil;
        if (![p startSessionWithConfiguration:c error:&e]) die(@"start", e);
        NSMutableArray<NSNumber *> *ms = [NSMutableArray new];
        CFAbsoluteTime all = 0;
        for (int k = 0; k < repeat; k++) {
            for (long i = 0; i < n; i++) {
                @autoreleasepool {
                    NSMutableArray *before = [NSMutableArray new], *after = [NSMutableArray new];
                    for (long j = MAX(0, i - c.previousFrameCount); j < i; j++) [before addObject:in[j]];
                    for (long j = i + 1; j < n && j <= i + c.nextFrameCount; j++) [after addObject:in[j]];
                    VTTemporalNoiseFilterParameters *q =
                        [[VTTemporalNoiseFilterParameters alloc] initWithSourceFrame:in[i] nextFrames:after previousFrames:before
                                                                    destinationFrame:out[i] filterStrength:strength hasDiscontinuity:i == 0];
                    if (!q) die(@"parameters refused", nil);
                    CFAbsoluteTime t = CFAbsoluteTimeGetCurrent();
                    if (![p processWithParameters:q error:&e]) die(@"filter", e);
                    t = CFAbsoluteTimeGetCurrent() - t;
                    all += t;
                    [ms addObject:@(t * 1000)];
                }
            }
        }
        [p endSession];
        for (long i = 0; i < n; i++) {
            if (VTPixelTransferSessionTransferImage(layout, out[i].buffer, between)) die(@"pixel transfer", nil);
            copy(between, (uint8_t *)raw.mutableBytes + i * FRAME, NO);
        }
        if (![raw writeToFile:@(argv[3]) atomically:NO]) die(@"cannot write", nil);
        [ms sortUsingSelector:@selector(compare:)];
        printf("%ld frames, %.2f ms per frame, median %.2f, 95 %% %.2f\n", (long)ms.count, all * 1000 / ms.count,
               ms[ms.count / 2].doubleValue, ms[ms.count * 95 / 100].doubleValue);
    }
    return 0;
}
