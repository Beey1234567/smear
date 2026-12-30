// A stand-in for libnvcuvid.so.1, for tests without a card: libavcodec decodes, on the processor.
//
// Like the real one it calls back in the order sequence, decode, display, hands out pictures in the order of display and maps only
// as many at once as were asked for. A picture that is not fetched before the next packet comes in is overwritten.
#include <ffnvcodec/dynlink_cuda.h>
#include <ffnvcodec/dynlink_cuviddec.h>
#include <ffnvcodec/dynlink_nvcuvid.h>
#include <libavcodec/avcodec.h>
#include <libavutil/pixdesc.h>
#include <stdlib.h>
#include <string.h>

#define API __attribute__((visibility("default")))
int cuMemAllocPitch_v2(unsigned long long *, size_t *, size_t, size_t, unsigned);
int cuMemFree_v2(unsigned long long);
int cuStreamSynchronize(void *);

#define PICTURES 64
typedef struct {
    CUVIDPARSERPARAMS p;
    AVCodecContext *codec;
    AVFrame *pictures[PICTURES];
    int next, surfaces, started;
} Parser;
typedef struct {
    CUVIDDECODECREATEINFO d;
    Parser *from;
    unsigned long long out[64];
    size_t pitch;
    int busy[64];
} Decoder;

static _Thread_local Parser *running;

API int cuvidGetDecoderCaps(CUVIDDECODECAPS *c) {
    int codec = c->eCodecType == cudaVideoCodec_H264 ? !c->nBitDepthMinus8 : c->eCodecType == cudaVideoCodec_HEVC && c->nBitDepthMinus8 <= 2;
    c->bIsSupported = codec && c->eChromaFormat == cudaVideoChromaFormat_420;
    c->nNumNVDECs = 2;
    c->nMaxWidth = c->nMaxHeight = c->eCodecType == cudaVideoCodec_HEVC ? 8192 : 4096;
    c->nMaxMBCount = 262144;
    c->nMinWidth = c->nMinHeight = 48;
    return 0;
}

API int cuvidCreateVideoParser(CUvideoparser *out, CUVIDPARSERPARAMS *p) {
    if (!p->pfnSequenceCallback || !p->pfnDecodePicture || !p->pfnDisplayPicture || !p->ulMaxNumDecodeSurfaces) return 1;
    Parser *x = calloc(1, sizeof *x);
    x->p = *p;
    const AVCodec *codec = avcodec_find_decoder(p->CodecType == cudaVideoCodec_HEVC ? AV_CODEC_ID_HEVC : AV_CODEC_ID_H264);
    x->codec = avcodec_alloc_context3(codec);
    x->codec->thread_count = 1;
    // Damaged pictures are filled in and given out, not left out: that is what a T4 did.
    x->codec->err_recognition = 0;
    if (avcodec_open2(x->codec, codec, NULL) < 0) return 1;
    *out = (CUvideoparser)x;
    return 0;
}

static int show(Parser *x, AVFrame *f) {
    int deep = f->format == AV_PIX_FMT_YUV420P10LE;
    if (!x->started) {
        CUVIDEOFORMAT s = {0};
        s.codec = x->p.CodecType;
        s.progressive_sequence = !(f->flags & AV_FRAME_FLAG_INTERLACED);
        s.bit_depth_luma_minus8 = s.bit_depth_chroma_minus8 = deep ? 2 : 0;
        s.min_num_decode_surfaces = 8;
        s.coded_width = (f->width + 15) & ~15;
        s.coded_height = (f->height + 15) & ~15;
        s.display_area.right = f->width;
        s.display_area.bottom = f->height;
        const AVPixFmtDescriptor *d = av_pix_fmt_desc_get(f->format);
        s.chroma_format = d->log2_chroma_h ? cudaVideoChromaFormat_420 : d->log2_chroma_w ? cudaVideoChromaFormat_422 : cudaVideoChromaFormat_444;
        s.video_signal_description.color_primaries = f->color_primaries;
        s.video_signal_description.transfer_characteristics = f->color_trc;
        s.video_signal_description.matrix_coefficients = f->colorspace;
        s.video_signal_description.video_full_range_flag = f->color_range == AVCOL_RANGE_JPEG;
        x->surfaces = x->p.pfnSequenceCallback(x->p.pUserData, &s);
        if (!x->surfaces) return 1;
        x->started = 1;
    }
    int at = x->next++ % (x->surfaces > PICTURES ? PICTURES : x->surfaces);
    CUVIDPICPARAMS p = {.CurrPicIdx = at};
    if (!x->p.pfnDecodePicture(x->p.pUserData, &p)) return 1;
    av_frame_free(&x->pictures[at]);
    x->pictures[at] = av_frame_clone(f);
    CUVIDPARSERDISPINFO s = {.picture_index = at, .progressive_frame = 1, .timestamp = f->pts};
    return !x->p.pfnDisplayPicture(x->p.pUserData, &s);
}

API int cuvidParseVideoData(CUvideoparser h, CUVIDSOURCEDATAPACKET *p) {
    Parser *x = (Parser *)h;
    AVPacket *k = av_packet_alloc();
    AVFrame *f = av_frame_alloc();
    int bad = 0;
    running = x;
    if (p->payload_size) {
        av_new_packet(k, (int)p->payload_size);
        memcpy(k->data, p->payload, p->payload_size);
        k->pts = p->timestamp;
    }
    // A damaged packet is passed over; the real parser hides such pictures or marks them.
    avcodec_send_packet(x->codec, p->flags & CUVID_PKT_ENDOFSTREAM ? NULL : k);
    while (!bad && avcodec_receive_frame(x->codec, f) >= 0) bad = show(x, f);
    av_packet_free(&k);
    av_frame_free(&f);
    return bad;
}

API int cuvidDestroyVideoParser(CUvideoparser h) {
    Parser *x = (Parser *)h;
    for (int i = 0; i < PICTURES; i++) av_frame_free(&x->pictures[i]);
    avcodec_free_context(&x->codec);
    free(x);
    return 0;
}

API int cuvidCreateDecoder(CUvideodecoder *out, CUVIDDECODECREATEINFO *d) {
    if (!d->ulNumOutputSurfaces || d->ulNumOutputSurfaces > 64 || !d->ulNumDecodeSurfaces || d->ulNumDecodeSurfaces > 32 || d->ulTargetWidth & 1 || d->ulTargetHeight & 1) return 1;
    if ((d->OutputFormat == cudaVideoSurfaceFormat_P016) != (d->bitDepthMinus8 > 0)) return 1;
    Decoder *x = calloc(1, sizeof *x);
    x->d = *d;
    x->from = running;
    int deep = d->OutputFormat == cudaVideoSurfaceFormat_P016;
    for (unsigned i = 0; i < d->ulNumOutputSurfaces; i++)
        if (cuMemAllocPitch_v2(&x->out[i], &x->pitch, d->ulTargetWidth << deep, d->ulTargetHeight * 3 / 2, 16)) return 2;
    *out = x;
    return 0;
}
API int cuvidDestroyDecoder(CUvideodecoder h) {
    Decoder *x = (Decoder *)h;
    for (unsigned i = 0; i < x->d.ulNumOutputSurfaces; i++) cuMemFree_v2(x->out[i]);
    free(x);
    return 0;
}
API int cuvidDecodePicture(CUvideodecoder h, CUVIDPICPARAMS *p) { return !h || p->CurrPicIdx < 0; }

API int cuvidMapVideoFrame64(CUvideodecoder h, int at, unsigned long long *out, unsigned *pitch, CUVIDPROCPARAMS *p) {
    Decoder *x = (Decoder *)h;
    AVFrame *f = at >= 0 && at < PICTURES ? x->from->pictures[at] : NULL;
    if (!f || !p) return 1;
    int n = 0;
    while (n < (int)x->d.ulNumOutputSurfaces && x->busy[n]) n++;
    if (n == (int)x->d.ulNumOutputSurfaces) return 205; // CUDA_ERROR_MAP_FAILED, as the real one: too many are mapped
    if (p->output_stream) cuStreamSynchronize(p->output_stream);
    int deep = x->d.OutputFormat == cudaVideoSurfaceFormat_P016;
    uint8_t *to = (uint8_t *)x->out[n];
    for (int y = 0; y < f->height; y++, to += x->pitch) {
        if (!deep) memcpy(to, f->data[0] + y * f->linesize[0], f->width);
        else for (int i = 0; i < f->width; i++) ((uint16_t *)to)[i] = ((uint16_t *)(f->data[0] + y * f->linesize[0]))[i] << 6;
    }
    to = (uint8_t *)x->out[n] + x->d.ulTargetHeight * x->pitch;
    for (int y = 0; y < (f->height + 1) / 2; y++, to += x->pitch)
        for (int i = 0; i < (f->width + 1) / 2; i++)
            for (int c = 0; c < 2; c++) {
                uint8_t *line = f->data[1 + c] + y * f->linesize[1 + c];
                if (deep) ((uint16_t *)to)[2 * i + c] = ((uint16_t *)line)[i] << 6;
                else to[2 * i + c] = line[i];
            }
    x->busy[n] = 1;
    *out = x->out[n];
    *pitch = (unsigned)x->pitch;
    return 0;
}
API int cuvidUnmapVideoFrame64(CUvideodecoder h, unsigned long long at) {
    Decoder *x = (Decoder *)h;
    for (unsigned i = 0; i < x->d.ulNumOutputSurfaces; i++)
        if (x->out[i] == at && x->busy[i]) {
            // Its memory may hold something else from now on.
            memset((void *)at, 0x5A, x->pitch * x->d.ulTargetHeight * 3 / 2);
            return x->busy[i] = 0;
        }
    return 1;
}
API int cuvidGetDecodeStatus(CUvideodecoder h, int at, CUVIDGETDECODESTATUS *s) {
    Decoder *x = (Decoder *)h;
    AVFrame *f = x->from->pictures[at];
    // libavcodec conceals errors in H.264, so that is what is reported, as the first card seems to have done.
    int bad = f && (f->decode_error_flags || f->flags & AV_FRAME_FLAG_CORRUPT);
    s->decodeStatus = !bad ? cuvidDecodeStatus_Success : x->d.CodecType == cudaVideoCodec_H264 ? cuvidDecodeStatus_Error_Concealed : cuvidDecodeStatus_Error;
    return 0;
}
