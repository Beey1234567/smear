// What the chip encodes and decodes in hardware, asked from VideoToolbox. For docs/encoders-mac.md.
//   clang -O2 -fobjc-arc -Wall scripts/hw-codecs.m -o build/hw-codecs -framework Foundation \
//     -framework CoreMedia -framework VideoToolbox
#import <Foundation/Foundation.h>
#import <VideoToolbox/VideoToolbox.h>

static void ignore(void *a, void *b, OSStatus c, VTEncodeInfoFlags d, CMSampleBufferRef e) {}

int main(void) {
    @autoreleasepool {
        struct { const char *name; CMVideoCodecType type; } codecs[] = {
            {"H.264", kCMVideoCodecType_H264}, {"HEVC", kCMVideoCodecType_HEVC}, {"AV1", kCMVideoCodecType_AV1},
            {"VP9", kCMVideoCodecType_VP9}, {"ProRes 422", kCMVideoCodecType_AppleProRes422}};
        // VP9 and AV1 decoders are listed only after a program has asked for them
        VTRegisterSupplementalVideoDecoderIfAvailable(kCMVideoCodecType_VP9);
        VTRegisterSupplementalVideoDecoderIfAvailable(kCMVideoCodecType_AV1);
        for (int i = 0; i < 5; i++) {
            NSDictionary *spec = @{(id)kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder : @YES};
            VTCompressionSessionRef s = NULL;
            OSStatus r = VTCompressionSessionCreate(NULL, 1920, 1080, codecs[i].type, (__bridge CFDictionaryRef)spec,
                                                    NULL, NULL, ignore, NULL, &s);
            CFBooleanRef hw = NULL;
            if (!r) VTSessionCopyProperty(s, kVTCompressionPropertyKey_UsingHardwareAcceleratedVideoEncoder, NULL, &hw);
            printf("%-10s decode in hardware: %-3s  encode in hardware: %s (status %d)\n", codecs[i].name,
                   VTIsHardwareDecodeSupported(codecs[i].type) ? "yes" : "no", hw == kCFBooleanTrue ? "yes" : "no", (int)r);
            if (s) { VTCompressionSessionInvalidate(s); CFRelease(s); }
        }
        CFArrayRef list = NULL;
        VTCopyVideoEncoderList(NULL, &list);
        for (NSDictionary *e in (__bridge_transfer NSArray *)list)
            printf("encoder %-32s %s\n", [e[(id)kVTVideoEncoderList_DisplayName] UTF8String],
                   [e[(id)kVTVideoEncoderList_IsHardwareAccelerated] boolValue] ? "hardware" : "software");
    }
    return 0;
}
