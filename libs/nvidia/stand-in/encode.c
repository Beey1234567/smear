// A stand-in for libnvidia-encode.so.1, for tests without a card: x264 encodes, through libavcodec.
//
// It checks what the interface asks for: versions, pictures and packets that are named before and not in use twice, and that a packet
// is only fetched once the encoder has said success for it or a later one.
#include <ffnvcodec/nvEncodeAPI.h>
#include <libavcodec/avcodec.h>
#include <libavutil/opt.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define API __attribute__((visibility("default")))
int cuStreamSynchronize(void *);

typedef struct { uint8_t *at; uint32_t pitch, width, height; int mapped, used; } Picture;
typedef struct { AVPacket *packet; int filled, locked; } Packet;
typedef struct {
    int open;
    AVCodecContext *codec;
    void **stream;
    Packet *waiting[64]; // packets in the order in which pictures came
    unsigned first, count;
    char why[200];
} Encoder;

#define REFUSE(x, code, ...) return snprintf((x)->why, sizeof(x)->why, __VA_ARGS__), code
#define VERSION(x, s, v) if ((s)->version != (v)) REFUSE(x, NV_ENC_ERR_INVALID_VERSION, "wrong version of a structure in %s", __func__)

static NVENCSTATUS open_session(NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS *p, void **out) {
    if (getenv("BBN_NO_ENCODER")) return NV_ENC_ERR_NO_ENCODE_DEVICE;
    if (p->version != NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER || p->apiVersion != NVENCAPI_VERSION || p->deviceType != NV_ENC_DEVICE_TYPE_CUDA || !p->device) return NV_ENC_ERR_INVALID_PARAM;
    return *out = calloc(1, sizeof(Encoder)), NV_ENC_SUCCESS;
}
static NVENCSTATUS caps(void *h, GUID g, NV_ENC_CAPS_PARAM *p, int *v) {
    Encoder *x = h;
    (void)g;
    VERSION(x, p, NV_ENC_CAPS_PARAM_VER);
    *v = p->capsToQuery == NV_ENC_CAPS_NUM_MAX_BFRAMES ? 4 : p->capsToQuery == NV_ENC_CAPS_NUM_ENCODER_ENGINES ? 2 : 0;
    return NV_ENC_SUCCESS;
}
static NVENCSTATUS preset(void *h, GUID g, GUID p, NV_ENC_TUNING_INFO t, NV_ENC_PRESET_CONFIG *c) {
    Encoder *x = h;
    (void)g, (void)p, (void)t;
    VERSION(x, c, NV_ENC_PRESET_CONFIG_VER);
    VERSION(x, &c->presetCfg, NV_ENC_CONFIG_VER);
    return NV_ENC_SUCCESS;
}
static NVENCSTATUS initialize(void *h, NV_ENC_INITIALIZE_PARAMS *p) {
    Encoder *x = h;
    VERSION(x, p, NV_ENC_INITIALIZE_PARAMS_VER);
    NV_ENC_CONFIG *c = p->encodeConfig;
    VERSION(x, c, NV_ENC_CONFIG_VER);
    if (x->open || !p->enablePTD || p->encodeWidth & 1 || !p->frameRateNum) REFUSE(x, NV_ENC_ERR_INVALID_PARAM, "settings");
    av_log_set_level(AV_LOG_ERROR);
    const AVCodec *codec = avcodec_find_encoder_by_name("libx264");
    AVCodecContext *a = x->codec = avcodec_alloc_context3(codec);
    a->width = p->encodeWidth;
    a->height = p->encodeHeight;
    a->pix_fmt = AV_PIX_FMT_NV12;
    a->time_base = (AVRational){1, 1000000};
    a->framerate = (AVRational){p->frameRateNum, p->frameRateDen};
    a->gop_size = c->gopLength;
    a->max_b_frames = c->frameIntervalP - 1;
    a->bit_rate = c->rcParams.averageBitRate;
    a->thread_count = 1;
    a->flags |= AV_CODEC_FLAG_GLOBAL_HEADER | AV_CODEC_FLAG_CLOSED_GOP;
    a->color_primaries = (int)c->encodeCodecConfig.h264Config.h264VUIParameters.colourPrimaries;
    a->color_trc = (int)c->encodeCodecConfig.h264Config.h264VUIParameters.transferCharacteristics;
    a->colorspace = (int)c->encodeCodecConfig.h264Config.h264VUIParameters.colourMatrix;
    av_opt_set(a->priv_data, "preset", "veryfast", 0);
    // A test may ask for a nearly lossless encoder, to compare pictures.
    if (getenv("BBN_LOSSLESS")) av_opt_set(a->priv_data, "crf", "1", 0), a->bit_rate = 0;
    av_opt_set(a->priv_data, "x264-params", "rc-lookahead=0:sync-lookahead=0:b-adapt=0:mbtree=0:scenecut=0:force-cfr=1", 0);
    if (avcodec_open2(a, codec, NULL) < 0) REFUSE(x, NV_ENC_ERR_GENERIC, "x264 does not open");
    return x->open = 1, NV_ENC_SUCCESS;
}
static NVENCSTATUS streams(void *h, NV_ENC_CUSTREAM_PTR in, NV_ENC_CUSTREAM_PTR out) { return ((Encoder *)h)->stream = in, out ? NV_ENC_SUCCESS : NV_ENC_ERR_INVALID_PTR; }
static NVENCSTATUS enroll(void *h, NV_ENC_REGISTER_RESOURCE *r) {
    Encoder *x = h;
    VERSION(x, r, NV_ENC_REGISTER_RESOURCE_VER);
    if (r->resourceType != NV_ENC_INPUT_RESOURCE_TYPE_CUDADEVICEPTR || r->bufferFormat != NV_ENC_BUFFER_FORMAT_NV12 || r->pitch < r->width) REFUSE(x, NV_ENC_ERR_INVALID_PARAM, "picture");
    Picture *p = calloc(1, sizeof *p);
    *p = (Picture){.at = r->resourceToRegister, .pitch = r->pitch, .width = r->width, .height = r->height};
    return r->registeredResource = p, NV_ENC_SUCCESS;
}
static NVENCSTATUS leave(void *h, NV_ENC_REGISTERED_PTR p) {
    if (((Picture *)p)->mapped) REFUSE((Encoder *)h, NV_ENC_ERR_RESOURCE_REGISTER_FAILED, "still mapped");
    return free(p), NV_ENC_SUCCESS;
}
static NVENCSTATUS map(void *h, NV_ENC_MAP_INPUT_RESOURCE *m) {
    Encoder *x = h;
    VERSION(x, m, NV_ENC_MAP_INPUT_RESOURCE_VER);
    Picture *p = m->registeredResource;
    if (p->mapped) REFUSE(x, NV_ENC_ERR_MAP_FAILED, "mapped twice");
    p->mapped = 1;
    return m->mappedResource = p, m->mappedBufferFmt = NV_ENC_BUFFER_FORMAT_NV12, NV_ENC_SUCCESS;
}
static NVENCSTATUS unmap(void *h, NV_ENC_INPUT_PTR q) {
    Picture *p = q;
    if (!p->mapped) REFUSE((Encoder *)h, NV_ENC_ERR_RESOURCE_NOT_MAPPED, "not mapped");
    return p->mapped = 0, NV_ENC_SUCCESS;
}
static NVENCSTATUS make_packet(void *h, NV_ENC_CREATE_BITSTREAM_BUFFER *b) {
    Encoder *x = h;
    VERSION(x, b, NV_ENC_CREATE_BITSTREAM_BUFFER_VER);
    Packet *p = calloc(1, sizeof *p);
    p->packet = av_packet_alloc();
    return b->bitstreamBuffer = p, NV_ENC_SUCCESS;
}
static NVENCSTATUS drop_packet(void *h, NV_ENC_OUTPUT_PTR q) {
    (void)h;
    Packet *p = q;
    return av_packet_free(&p->packet), free(p), NV_ENC_SUCCESS;
}
static void collect(Encoder *x, int *got) {
    while (x->count) {
        Packet *p = x->waiting[x->first % 64];
        if (avcodec_receive_packet(x->codec, p->packet) < 0) return;
        p->filled = 1;
        x->first++, x->count--, (*got)++;
    }
}
static NVENCSTATUS encode(void *h, NV_ENC_PIC_PARAMS *p) {
    Encoder *x = h;
    VERSION(x, p, NV_ENC_PIC_PARAMS_VER);
    int got = 0;
    if (p->encodePicFlags & NV_ENC_PIC_FLAG_EOS) {
        avcodec_send_frame(x->codec, NULL);
        collect(x, &got);
        if (x->count) REFUSE(x, NV_ENC_ERR_GENERIC, "x264 kept pictures");
        return NV_ENC_SUCCESS;
    }
    Picture *q = p->inputBuffer;
    Packet *k = p->outputBitstream;
    if (!q || !q->mapped || !k || k->filled || x->count == 64) REFUSE(x, NV_ENC_ERR_INVALID_PARAM, "a picture or packet is not free");
    for (unsigned i = 0; i < x->count; i++) if (x->waiting[(x->first + i) % 64] == k) REFUSE(x, NV_ENC_ERR_INVALID_PARAM, "a packet is used twice");
    if (p->inputWidth != q->width || p->inputPitch != q->pitch) REFUSE(x, NV_ENC_ERR_INVALID_PARAM, "another size than was named");
    if (x->stream) cuStreamSynchronize(*x->stream);
    AVFrame *f = av_frame_alloc();
    f->format = AV_PIX_FMT_NV12;
    f->width = q->width;
    f->height = q->height;
    f->data[0] = q->at;
    f->data[1] = q->at + (size_t)q->pitch * q->height;
    f->linesize[0] = f->linesize[1] = (int)q->pitch;
    f->pts = (int64_t)p->inputTimeStamp;
    int e = avcodec_send_frame(x->codec, f);
    av_frame_free(&f);
    if (e < 0) REFUSE(x, NV_ENC_ERR_GENERIC, "x264 refuses a picture");
    x->waiting[(x->first + x->count++) % 64] = k;
    collect(x, &got);
    return got ? NV_ENC_SUCCESS : NV_ENC_ERR_NEED_MORE_INPUT;
}
static NVENCSTATUS lock(void *h, NV_ENC_LOCK_BITSTREAM *b) {
    Encoder *x = h;
    VERSION(x, b, NV_ENC_LOCK_BITSTREAM_VER);
    Packet *p = b->outputBitstream;
    if (!p->filled || p->locked) REFUSE(x, NV_ENC_ERR_INVALID_CALL, "this packet is not ready");
    p->locked = 1;
    b->bitstreamBufferPtr = p->packet->data;
    b->bitstreamSizeInBytes = p->packet->size;
    b->outputTimeStamp = p->packet->pts;
    b->pictureType = p->packet->flags & AV_PKT_FLAG_KEY ? NV_ENC_PIC_TYPE_IDR : NV_ENC_PIC_TYPE_P;
    return NV_ENC_SUCCESS;
}
static NVENCSTATUS unlock(void *h, NV_ENC_OUTPUT_PTR q) {
    Packet *p = q;
    if (!p->locked) REFUSE((Encoder *)h, NV_ENC_ERR_INVALID_CALL, "not locked");
    av_packet_unref(p->packet);
    return p->locked = p->filled = 0, NV_ENC_SUCCESS;
}
static NVENCSTATUS sets(void *h, NV_ENC_SEQUENCE_PARAM_PAYLOAD *p) {
    Encoder *x = h;
    VERSION(x, p, NV_ENC_SEQUENCE_PARAM_PAYLOAD_VER);
    if ((int)p->inBufferSize < x->codec->extradata_size) REFUSE(x, NV_ENC_ERR_NOT_ENOUGH_BUFFER, "small");
    // x264 puts a comment (SEI) behind the sets; the real encoder does not.
    int n = x->codec->extradata_size;
    for (int i = 4; i + 4 < n; i++)
        if (!memcmp(x->codec->extradata + i, "\0\0\1\6", 4)) n = i;
    memcpy(p->spsppsBuffer, x->codec->extradata, n);
    return *p->outSPSPPSPayloadSize = n, NV_ENC_SUCCESS;
}
static const char *last_error(void *h) { return ((Encoder *)h)->why; }
static NVENCSTATUS destroy(void *h) {
    Encoder *x = h;
    if (x->codec) avcodec_free_context(&x->codec);
    return free(x), NV_ENC_SUCCESS;
}

API NVENCSTATUS NvEncodeAPIGetMaxSupportedVersion(uint32_t *v) { return *v = getenv("BBN_OLD_DRIVER") ? 11 << 4 : 13 << 4, NV_ENC_SUCCESS; }
API NVENCSTATUS NvEncodeAPICreateInstance(NV_ENCODE_API_FUNCTION_LIST *f) {
    if (f->version != NV_ENCODE_API_FUNCTION_LIST_VER) return NV_ENC_ERR_INVALID_VERSION;
    f->nvEncOpenEncodeSessionEx = open_session;
    f->nvEncGetEncodeCaps = caps;
    f->nvEncGetEncodePresetConfigEx = preset;
    f->nvEncInitializeEncoder = initialize;
    f->nvEncSetIOCudaStreams = streams;
    f->nvEncRegisterResource = enroll;
    f->nvEncUnregisterResource = leave;
    f->nvEncMapInputResource = map;
    f->nvEncUnmapInputResource = unmap;
    f->nvEncCreateBitstreamBuffer = make_packet;
    f->nvEncDestroyBitstreamBuffer = drop_packet;
    f->nvEncEncodePicture = encode;
    f->nvEncLockBitstream = lock;
    f->nvEncUnlockBitstream = unlock;
    f->nvEncGetSequenceParams = sets;
    f->nvEncGetLastErrorString = last_error;
    f->nvEncDestroyEncoder = destroy;
    return NV_ENC_SUCCESS;
}
