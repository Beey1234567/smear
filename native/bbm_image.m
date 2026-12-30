// PNG and text, both drawn once into premultiplied sRGB RGBA pixels.
#import "bbm.h"
#import <CoreText/CoreText.h>
#import <ImageIO/ImageIO.h>

static CGContextRef canvas(int32_t w, int32_t h, uint8_t *rgba) {
    memset(rgba, 0, (size_t)w * (size_t)h * 4);
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef c = CGBitmapContextCreate(rgba, (size_t)w, (size_t)h, 8, (size_t)w * 4, space,
                                           (uint32_t)kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
    CGColorSpaceRelease(space);
    if (!c) bbm_set_error(@"no drawing context for %dx%d", w, h);
    return c;
}

int32_t bbm_png_load(const char *path, int32_t *size, uint8_t *rgba, size_t n) {
    @autoreleasepool {
        NSURL *url = [NSURL fileURLWithPath:[NSString stringWithUTF8String:path]];
        CGImageSourceRef src = CGImageSourceCreateWithURL((__bridge CFURLRef)url, NULL);
        CGImageRef img = src ? CGImageSourceCreateImageAtIndex(src, 0, NULL) : NULL;
        BOOL png = src && CGImageSourceGetType(src) && CFEqual(CGImageSourceGetType(src), CFSTR("public.png"));
        if (src) CFRelease(src);
        if (!img || !png) {
            CGImageRelease(img);
            return bbm_set_error(@"%s: not a readable PNG file", path), 0;
        }
        size[0] = (int32_t)CGImageGetWidth(img);
        size[1] = (int32_t)CGImageGetHeight(img);
        int32_t ok = 1;
        if (n) {
            CGContextRef c = n == (size_t)size[0] * (size_t)size[1] * 4 ? canvas(size[0], size[1], rgba) : NULL;
            if (c) CGContextDrawImage(c, CGRectMake(0, 0, size[0], size[1]), img);
            else ok = (bbm_set_error(@"%s: picture size changed", path), 0);
            CGContextRelease(c);
        }
        CGImageRelease(img);
        return ok;
    }
}

int32_t bbm_text_draw(const char *text, const char *font, double points, uint32_t rgb,
                      int32_t *size, uint8_t *rgba, size_t n) {
    @autoreleasepool {
        NSString *name = [NSString stringWithUTF8String:font];
        CTFontRef f = CTFontCreateWithName((__bridge CFStringRef)name, points, NULL);
        NSString *got = CFBridgingRelease(CTFontCopyPostScriptName(f));
        NSString *family = CFBridgingRelease(CTFontCopyFamilyName(f));
        if ([got caseInsensitiveCompare:name] != NSOrderedSame && [family caseInsensitiveCompare:name] != NSOrderedSame) {
            CFRelease(f); // CoreText would silently use another font
            return bbm_set_error(@"no font named %@", name), 0;
        }
        CGFloat comps[4] = {((rgb >> 16) & 255) / 255.0, ((rgb >> 8) & 255) / 255.0, (rgb & 255) / 255.0, 1};
        CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGColorRef color = CGColorCreate(space, comps);
        NSAttributedString *s = [[NSAttributedString alloc]
            initWithString:[NSString stringWithUTF8String:text]
                attributes:@{(id)kCTFontAttributeName : (__bridge id)f, (id)kCTForegroundColorAttributeName : (__bridge id)color}];
        CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)s);
        CGFloat ascent, descent, leading;
        double width = CTLineGetTypographicBounds(line, &ascent, &descent, &leading);
        size[0] = (int32_t)ceil(width) + 2;
        size[1] = (int32_t)(ceil(ascent) + ceil(descent)) + 2;
        int32_t ok = 1;
        if (n) {
            CGContextRef c = n == (size_t)size[0] * (size_t)size[1] * 4 ? canvas(size[0], size[1], rgba) : NULL;
            if (c) {
                CGContextSetTextPosition(c, 1, ceil(descent) + 1);
                CTLineDraw(line, c);
            } else ok = (bbm_set_error(@"text size changed"), 0);
            CGContextRelease(c);
        }
        CFRelease(line);
        CFRelease(f);
        CGColorRelease(color);
        CGColorSpaceRelease(space);
        return ok;
    }
}
