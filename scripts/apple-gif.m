// Reads a GIF with Apple's ImageIO: apple-gif IN.gif OUT.rgba
// Writes every frame as it is shown, 4 bytes per pixel, and prints the delay of each in hundredths of a second.
// clang -O2 -fobjc-arc scripts/apple-gif.m -framework Foundation -framework ImageIO -framework CoreGraphics -o apple-gif
#import <CoreGraphics/CoreGraphics.h>
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>

int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 3) return 2;
        NSURL *url = [NSURL fileURLWithPath:@(argv[1])];
        CGImageSourceRef src = CGImageSourceCreateWithURL((__bridge CFURLRef)url, NULL);
        FILE *out = fopen(argv[2], "wb");
        if (!src || !out) return 1;
        size_t n = CGImageSourceGetCount(src);
        for (size_t i = 0; i < n; i++) {
            @autoreleasepool {
                CGImageRef img = CGImageSourceCreateImageAtIndex(src, i, NULL);
                if (!img) return 1;
                size_t w = CGImageGetWidth(img), h = CGImageGetHeight(img);
                NSMutableData *d = [NSMutableData dataWithLength:w * h * 4];
                // the colour space of the image itself, so that nothing is converted
                CGColorSpaceRef cs = CGImageGetColorSpace(img);
                if (CGColorSpaceGetModel(cs) == kCGColorSpaceModelIndexed) cs = CGColorSpaceGetBaseColorSpace(cs);
                CGContextRef c = CGBitmapContextCreate(d.mutableBytes, w, h, 8, w * 4, cs, (CGBitmapInfo)kCGImageAlphaPremultipliedLast);
                if (!c) return 1;
                CGContextDrawImage(c, CGRectMake(0, 0, w, h), img);
                CGContextRelease(c);
                CGImageRelease(img);
                fwrite(d.bytes, 1, d.length, out);
                NSDictionary *p = CFBridgingRelease(CGImageSourceCopyPropertiesAtIndex(src, i, NULL));
                double t = [p[(id)kCGImagePropertyGIFDictionary][(id)kCGImagePropertyGIFUnclampedDelayTime] doubleValue];
                printf("%ld\n", lround(t * 100));
            }
        }
        fclose(out);
        CFRelease(src);
    }
    return 0;
}
