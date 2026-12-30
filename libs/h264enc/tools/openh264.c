/* Decodes H.264 with start codes with the OpenH264 library, which shares no code with FFmpeg, and writes the pictures as planar 4:2:0.

       gcc -O2 -o openh264 openh264.c -lopenh264
       openh264 IN.h264 OUT.yuv

   Exits with 3 if the library reports any error. Errors are not concealed. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wels/codec_api.h>

static int pictures;

static void put(FILE *out, unsigned char *planes[3], SBufferInfo *b) {
    if (b->iBufferStatus != 1) return;
    for (int c = 0; c < 3; c++) {
        int stride = b->UsrData.sSystemBuffer.iStride[c ? 1 : 0];
        int width = b->UsrData.sSystemBuffer.iWidth / (c ? 2 : 1), height = b->UsrData.sSystemBuffer.iHeight / (c ? 2 : 1);
        for (int y = 0; y < height; y++) fwrite(planes[c] + y * stride, 1, width, out);
    }
    pictures++;
}

int main(int argc, char **argv) {
    FILE *in = argc == 3 ? fopen(argv[1], "rb") : 0, *out = in ? fopen(argv[2], "wb") : 0;
    if (!out) return 2;
    fseek(in, 0, SEEK_END);
    long size = ftell(in), at = 0;
    rewind(in);
    unsigned char *data = malloc(size + 4);
    if (!data || fread(data, 1, size, in) != (size_t)size) return 2;
    memcpy(data + size, "\0\0\0\1", 4);
    ISVCDecoder *d;
    SDecodingParam p;
    memset(&p, 0, sizeof p);
    p.sVideoProperty.eVideoBsType = VIDEO_BITSTREAM_AVC;
    p.eEcActiveIdc = ERROR_CON_DISABLE;
    if (WelsCreateDecoder(&d) || (*d)->Initialize(d, &p)) return 2;
    int level = WELS_LOG_ERROR, wrong = 0, left = 0;
    (*d)->SetOption(d, DECODER_OPTION_TRACE_LEVEL, &level);
    while (at < size) {
        long end = at + 4;
        while (end < size && memcmp(data + end, "\0\0\0\1", 4)) end++;
        unsigned char *planes[3] = {0};
        SBufferInfo b;
        memset(&b, 0, sizeof b);
        int state = (*d)->DecodeFrameNoDelay(d, data + at, end - at, planes, &b);
        if (state) {
            fprintf(stderr, "openh264: state %d at byte %ld\n", state, at);
            wrong = 1;
        }
        put(out, planes, &b);
        at = end;
    }
    (*d)->GetOption(d, DECODER_OPTION_NUM_OF_FRAMES_REMAINING_IN_BUFFER, &left);
    while (left-- > 0) {
        unsigned char *planes[3] = {0};
        SBufferInfo b;
        memset(&b, 0, sizeof b);
        (*d)->FlushFrame(d, planes, &b);
        put(out, planes, &b);
    }
    fclose(out);
    fprintf(stderr, "openh264: %d pictures\n", pictures);
    return wrong ? 3 : 0;
}
