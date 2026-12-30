// The way to an NVIDIA card: CUDA for memory and kernels, NVDEC for decoding, NVENC for encoding.
//
// Written from NVIDIA's public headers and the programming guides of the Video Codec SDK. The three libraries belong to the
// driver and are opened when the program runs, so it starts without a card too and can say what is missing. Those for decoding and
// encoding are opened when a video needs them: kernels alone need CUDA only.
//
// A card has one context. A lane is one thread's way through it: a stream of kernels, a decoder and an encoder. All
// functions of a lane must be called by one thread at a time; lanes do not share anything but the card.
//
// Every function that can fail returns 0 or NULL (bbn_video_sets: -1) and leaves a sentence for bbn_error, per thread.
#include "card.h"

#include <stdio.h>
#include <string.h>

static _Thread_local char message[1024];

size_t bbn_error(char *text, size_t size) {
    size_t n = strlen(message);
    if (n > size) n = size;
    memcpy(text, message, n);
    return n;
}

#define FAIL(...) (snprintf(message, sizeof message, __VA_ARGS__), 0)

// ---- The processor in place of a card, as number -1: memory and kernels only, for tests. The kernels are the same Blood functions,
// called for one place after the other. A program that does not name them (see nvidia.name_kernels) has none.
#include <stdlib.h>

#define WEAK __attribute__((weak))
typedef const void *Job;
WEAK void bbn_pad(const uint8_t *, size_t, uint32_t *, size_t, Job);
WEAK void bbn_denoise3(const uint32_t *, size_t, uint32_t *, size_t, Job);
WEAK void bbn_denoise5(const uint32_t *, size_t, uint32_t *, size_t, Job);
WEAK void bbn_denoise7(const uint32_t *, size_t, uint32_t *, size_t, Job);
WEAK void bbn_mix(const uint32_t *, size_t, const uint32_t *, size_t, uint32_t *, size_t, Job);
WEAK void bbn_across1(const uint16_t *, size_t, const uint32_t *, size_t, const float *, size_t, float *, size_t, Job);
WEAK void bbn_across2(const uint16_t *, size_t, const uint32_t *, size_t, const float *, size_t, float *, size_t, Job);
WEAK void bbn_tone(const float *, size_t, const float *, size_t, const uint32_t *, size_t, const float *, size_t, const uint32_t *, size_t, const float *, size_t, const float *, size_t,
                   uint8_t *, size_t, float *, size_t, Job);
WEAK void bbn_shrink(const float *, size_t, uint8_t *, size_t, Job);
void bbn_place(uint32_t x, uint32_t y);

// Memory in place of the card's. Around every piece lies a guard of known bytes, and every address that a kernel gets is looked up here:
// Blood checks each index against the length that comes with a buffer, and this checks that the length is true.
#include <pthread.h>

#define GUARD 65536
typedef struct Piece {
    struct Piece *next;
    uint8_t *at;
    uint64_t size;
} Piece;
static Piece *pieces;
static pthread_mutex_t pieces_lock = PTHREAD_MUTEX_INITIALIZER;

static uint64_t piece_make(uint64_t size) {
    Piece *p = size < (1ull << 40) ? malloc(sizeof *p) : NULL;
    void *all = NULL;
    // As on a card, a piece starts at a multiple of 256. Its content is noise, which a card does not clear either.
    if (!p || posix_memalign(&all, 256, size + 2 * GUARD)) return free(p), FAIL("out of memory");
    memset(all, 0xA5, size + 2 * GUARD);
    *p = (Piece){.at = (uint8_t *)all + GUARD, .size = size};
    pthread_mutex_lock(&pieces_lock);
    p->next = pieces, pieces = p;
    pthread_mutex_unlock(&pieces_lock);
    return (uint64_t)(uintptr_t)p->at;
}

static void piece_drop(uint64_t at) {
    pthread_mutex_lock(&pieces_lock);
    for (Piece **p = &pieces; *p; p = &(*p)->next)
        if ((uint64_t)(uintptr_t)(*p)->at == at) {
            Piece *gone = *p;
            *p = gone->next;
            free(gone->at - GUARD);
            free(gone);
            break;
        }
    pthread_mutex_unlock(&pieces_lock);
}

// Whether `size` bytes from `at` lie in one piece, `at` is a multiple of `unit`, and nothing was written into the guards.
static int piece_good(const char *kernel, int number, uint64_t at, uint64_t size, uint64_t unit) {
    if (at % unit) return FAIL("%s: value %d is an address that is no multiple of %d", kernel, number, (int)unit);
    int found = 0, clean = 1;
    pthread_mutex_lock(&pieces_lock);
    for (Piece *p = pieces; p && !found; p = p->next) {
        uint64_t from = (uint64_t)(uintptr_t)p->at;
        if (at < from || at - from > p->size || size > p->size - (at - from)) continue;
        found = 1;
        for (int i = 0; i < GUARD && clean; i++) clean = p->at[-1 - i] == 0xA5 && p->at[p->size + i] == 0xA5;
    }
    pthread_mutex_unlock(&pieces_lock);
    if (!found) return FAIL("%s: value %d and its length reach outside the memory", kernel, number);
    if (!clean) return FAIL("%s: something was written outside the memory of value %d", kernel, number);
    return 1;
}

// `shape` describes the values: a digit for a buffer of numbers of so many bytes with its length, a letter for a job of a, b, c ... = 1, 2, 3 ... words.
static int values_good(const char *kernel, const char *shape, const uint64_t *v) {
    for (int i = 0; *shape; shape++) {
        if (*shape >= 'a') {
            if (!piece_good(kernel, i, v[i], 4 * (*shape - 'a' + 1), 4)) return 0;
            i++;
        } else {
            uint64_t unit = *shape - '0';
            if (v[i + 1] > (1ull << 40) || !piece_good(kernel, i, v[i], v[i + 1] * unit, unit)) return 0;
            i += 2;
        }
    }
    return 1;
}

#define P(type, i) (type *)(uintptr_t)v[i], (size_t)v[(i) + 1]
#define J(i) (Job)(uintptr_t) v[i]
#define KERNEL(name, values, shape, ...)                                                                                       \
    if (!strcmp(kernel, #name)) {                                                                                              \
        if (!name || count != values) return FAIL("the program does not have the kernel " #name);                             \
        if (!values_good(kernel, shape, v)) return 0;                                                                          \
        for (uint32_t y = 0; y < down; y++)                                                                                    \
            for (uint32_t x = 0; x < across; x++) {                                                                            \
                bbn_place(x, y);                                                                                               \
                name(__VA_ARGS__);                                                                                             \
            }                                                                                                                  \
        return values_good(kernel, shape, v);                                                                                  \
    }

static int processor_run(const char *kernel, uint32_t across, uint32_t down, const uint64_t *v, size_t count) {
    // As on a card, more places than asked for: whole groups.
    across = (across + 31) / 32 * 32, down = (down + 3) / 4 * 4;
    KERNEL(bbn_pad, 5, "14f", P(const uint8_t, 0), P(uint32_t, 2), J(4))
    KERNEL(bbn_denoise3, 5, "44f", P(const uint32_t, 0), P(uint32_t, 2), J(4))
    KERNEL(bbn_denoise5, 5, "44f", P(const uint32_t, 0), P(uint32_t, 2), J(4))
    KERNEL(bbn_denoise7, 5, "44f", P(const uint32_t, 0), P(uint32_t, 2), J(4))
    KERNEL(bbn_mix, 7, "444d", P(const uint32_t, 0), P(const uint32_t, 2), P(uint32_t, 4), J(6))
    KERNEL(bbn_across1, 9, "2444d", P(const uint16_t, 0), P(const uint32_t, 2), P(const float, 4), P(float, 6), J(8))
    KERNEL(bbn_across2, 9, "2444d", P(const uint16_t, 0), P(const uint32_t, 2), P(const float, 4), P(float, 6), J(8))
    KERNEL(bbn_tone, 19, "444444414v", P(const float, 0), P(const float, 2), P(const uint32_t, 4), P(const float, 6), P(const uint32_t, 8), P(const float, 10), P(const float, 12), P(uint8_t, 14), P(float, 16), J(18))
    KERNEL(bbn_shrink, 5, "41c", P(const float, 0), P(uint8_t, 2), J(4))
    return FAIL("there is no kernel %s", kernel);
}

// The handles that stand for the processor.
static char processor;
#define IS_PROCESSOR(x) ((void *)(x) == (void *)&processor)

#if defined(__linux__) && __has_include(<ffnvcodec/nvEncodeAPI.h>)

#include <dlfcn.h>

#include <ffnvcodec/dynlink_cuda.h>
#include <ffnvcodec/dynlink_cuviddec.h>
#include <ffnvcodec/dynlink_nvcuvid.h>
#include <ffnvcodec/nvEncodeAPI.h>

#define CUDA(X)                                                                                                                \
    X(cuInit, int, (unsigned)) X(cuDriverGetVersion, int, (int *)) X(cuDeviceGetCount, int, (int *))                           \
    X(cuDeviceGet, int, (CUdevice *, int)) X(cuDeviceGetName, int, (char *, int, CUdevice))                                    \
    X(cuDeviceGetAttribute, int, (int *, int, CUdevice)) X(cuDeviceTotalMem_v2, int, (size_t *, CUdevice))                     \
    X(cuCtxCreate_v2, int, (CUcontext *, unsigned, CUdevice)) X(cuCtxSetCurrent, int, (CUcontext))                             \
    X(cuCtxDestroy_v2, int, (CUcontext)) X(cuModuleLoadDataEx, int, (CUmodule *, const void *, unsigned, int *, void **))      \
    X(cuModuleGetFunction, int, (CUfunction *, CUmodule, const char *)) X(cuMemAlloc_v2, int, (CUdeviceptr *, size_t))         \
    X(cuMemAllocPitch_v2, int, (CUdeviceptr *, size_t *, size_t, size_t, unsigned)) X(cuMemFree_v2, int, (CUdeviceptr))        \
    X(cuMemAllocHost_v2, int, (void **, size_t)) X(cuMemFreeHost, int, (void *))                                               \
    X(cuMemcpyHtoDAsync_v2, int, (CUdeviceptr, const void *, size_t, CUstream))                                                \
    X(cuMemcpyDtoHAsync_v2, int, (void *, CUdeviceptr, size_t, CUstream))                                                      \
    X(cuMemcpyHtoD_v2, int, (CUdeviceptr, const void *, size_t)) X(cuMemcpyDtoH_v2, int, (void *, CUdeviceptr, size_t))        \
    X(cuStreamCreate, int, (CUstream *, unsigned)) X(cuStreamSynchronize, int, (CUstream))                                     \
    X(cuStreamDestroy_v2, int, (CUstream)) X(cuEventCreate, int, (CUevent *, unsigned)) X(cuEventRecord, int, (CUevent, CUstream)) \
    X(cuEventSynchronize, int, (CUevent)) X(cuEventDestroy_v2, int, (CUevent)) X(cuGetErrorName, int, (int, const char **))    \
    X(cuLaunchKernel, int, (CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, CUstream, void **, void **))

#define CUVID(X)                                                                                                               \
    X(cuvidGetDecoderCaps, int, (CUVIDDECODECAPS *)) X(cuvidCreateVideoParser, int, (CUvideoparser *, CUVIDPARSERPARAMS *))     \
    X(cuvidParseVideoData, int, (CUvideoparser, CUVIDSOURCEDATAPACKET *)) X(cuvidDestroyVideoParser, int, (CUvideoparser))      \
    X(cuvidCreateDecoder, int, (CUvideodecoder *, CUVIDDECODECREATEINFO *)) X(cuvidDestroyDecoder, int, (CUvideodecoder))       \
    X(cuvidDecodePicture, int, (CUvideodecoder, CUVIDPICPARAMS *))                                                              \
    X(cuvidMapVideoFrame64, int, (CUvideodecoder, int, unsigned long long *, unsigned *, CUVIDPROCPARAMS *))                    \
    X(cuvidUnmapVideoFrame64, int, (CUvideodecoder, unsigned long long))                                                        \
    X(cuvidGetDecodeStatus, int, (CUvideodecoder, int, CUVIDGETDECODESTATUS *))

#define FIELD(name, result, parameters) result(*name) parameters;

struct BbnCard {
    void *cuda, *cuvid, *encode;
    CUDA(FIELD)
    CUVID(FIELD)
    NV_ENCODE_API_FUNCTION_LIST enc;
    CUdevice device;
    CUcontext context;
    CUmodule module;
    char *kernels; // their text, for a new context
    int driver;
    // Decoder and encoder are opened when a job first needs them; a machine for computing may not have their libraries.
    pthread_mutex_t lock;
    int has_decoder, has_encoder;
};

#define SLOTS 32  // pictures under way in a lane at most
#define SHOWN 64  // pictures that the parser has given out and nobody has fetched

typedef struct {
    int state; // 0 free, 1 mapped, 2 with the encoder
    unsigned long long mapped;
    CUdeviceptr input;
    size_t pitch;
    NV_ENC_REGISTERED_PTR registered;
    NV_ENC_INPUT_PTR picture;
    NV_ENC_OUTPUT_PTR packet;
    CUevent done;
} Slot;

struct BbnLane {
    BbnCard *card;
    CUstream stream;
    // Kernels that were started and not waited for yet, for a message if one stops.
    const char *started[16];
    int started_count;
    int careful; // wait after every kernel, so that the message names the right one
    void *staging[2]; // memory that the card can copy by itself: for pictures to it, and from it
    size_t staged[2];
    BbnVideo v;
    CUvideoparser parser;
    CUvideodecoder decoder;
    CUVIDEOFORMAT format;
    int broken; // a callback failed and has left a message
    CUVIDPARSERDISPINFO shown[SHOWN];
    unsigned shown_first, shown_count;
    void *encoder;
    NV_ENC_INITIALIZE_PARAMS init;
    NV_ENC_CONFIG config;
    Slot slots[SLOTS];
    int count;            // slots in use
    uint64_t sent, taken; // pictures given to the encoder, and packets fetched from it
    uint64_t ready;       // packets that the encoder has promised
    int ended;
};

static const char *cuda_name(BbnCard *c, int e) {
    const char *s = NULL;
    if (c->cuGetErrorName && c->cuGetErrorName(e, &s) == 0 && s) return s;
    return "unknown error";
}
#define TRY(c, what, call)                                                                                                     \
    do {                                                                                                                       \
        int e_ = (call);                                                                                                       \
        if (e_) return FAIL("%s: %s (%d)", what, cuda_name(c, e_), e_);                                                        \
    } while (0)

static int load_library(void **handle, const char *name, const char *what) {
    *handle = dlopen(name, RTLD_NOW | RTLD_LOCAL);
    if (*handle) return 1;
    return FAIL("%s is missing (%s): it comes with NVIDIA's driver", name, what);
}

void bbn_card_close(BbnCard *c) {
    if (IS_PROCESSOR(c)) return;
    if (!c) return;
    if (c->context) c->cuCtxDestroy_v2(c->context);
    free(c->kernels);
    if (c->encode) dlclose(c->encode);
    if (c->cuvid) dlclose(c->cuvid);
    if (c->cuda) dlclose(c->cuda);
    free(c);
}

static int card_open(BbnCard *c, int device) {
    if (!load_library(&c->cuda, "libcuda.so.1", "computing on the card")) return 0;
#define LOAD_CUDA(name, result, parameters)                                                                                    \
    if (!(*(void **)&c->name = dlsym(c->cuda, #name))) return FAIL("the driver is too old: it has no " #name);
#define LOAD_CUVID(name, result, parameters)                                                                                   \
    if (!(*(void **)&c->name = dlsym(c->cuvid, #name))) return FAIL("the driver is too old: it has no " #name);
    CUDA(LOAD_CUDA)
    int e = c->cuInit(0), n = 0;
    if (e) return FAIL("no NVIDIA card can be used: cuInit says %s (%d)", cuda_name(c, e), e);
    TRY(c, "counting cards", c->cuDeviceGetCount(&n));
    if (device < 0 || device >= n) return FAIL("there is no card number %d, only %d card(s)", device, n);
    TRY(c, "the driver's version", c->cuDriverGetVersion(&c->driver));
    TRY(c, "opening the card", c->cuDeviceGet(&c->device, device));
    // Threads that wait for the card sleep.
    TRY(c, "opening a context on the card", c->cuCtxCreate_v2(&c->context, 4 /* CU_CTX_SCHED_BLOCKING_SYNC */, c->device));

    return 1;
}

static int decoder_open(BbnCard *c) {
    if (c->has_decoder) return 1;
    if (!c->cuvid && !load_library(&c->cuvid, "libnvcuvid.so.1", "the video decoder")) return 0;
    CUVID(LOAD_CUVID)
    return c->has_decoder = 1;
}

static int encoder_open(BbnCard *c) {
    if (c->has_encoder) return 1;
    if (!c->encode && !load_library(&c->encode, "libnvidia-encode.so.1", "the video encoder")) return 0;
    NVENCSTATUS (*version)(uint32_t *) = (NVENCSTATUS(*)(uint32_t *))dlsym(c->encode, "NvEncodeAPIGetMaxSupportedVersion");
    NVENCSTATUS (*create)(NV_ENCODE_API_FUNCTION_LIST *) = (NVENCSTATUS(*)(NV_ENCODE_API_FUNCTION_LIST *))dlsym(c->encode, "NvEncodeAPICreateInstance");
    uint32_t most = 0;
    if (!version || !create || version(&most)) return FAIL("the encoder library of the driver does not answer");
    if (most < ((NVENCAPI_MAJOR_VERSION << 4) | NVENCAPI_MINOR_VERSION))
        return FAIL("the driver knows encoder interface %u.%u only, %d.%d is needed", most >> 4, most & 15, NVENCAPI_MAJOR_VERSION, NVENCAPI_MINOR_VERSION);
    c->enc.version = NV_ENCODE_API_FUNCTION_LIST_VER;
    if (create(&c->enc)) return FAIL("the encoder library of the driver does not start");
    return c->has_encoder = 1;
}

// Makes the decoder's (0) or the encoder's (1) library ready. Everything about video calls this first.
int32_t bbn_card_video(BbnCard *c, int32_t which) {
    if (IS_PROCESSOR(c)) return FAIL("the processor in place of a card has no video");
    pthread_mutex_lock(&c->lock);
    int good = which ? encoder_open(c) : decoder_open(c);
    pthread_mutex_unlock(&c->lock);
    return good;
}

BbnCard *bbn_card_open(int32_t device) {
    if (device == -1) return (BbnCard *)&processor;
    BbnCard *c = calloc(1, sizeof *c);
    if (!c) return FAIL("out of memory"), NULL;
    pthread_mutex_init(&c->lock, NULL);
    if (card_open(c, device)) return c;
    bbn_card_close(c);
    return NULL;
}

int32_t bbn_card_name(BbnCard *c, char *text, size_t size) {
    if (IS_PROCESSOR(c)) return size ? (text[0] = '-', 1) : 0;
    char name[256] = "";
    TRY(c, "the card's name", c->cuDeviceGetName(name, sizeof name - 1, c->device));
    size_t n = strlen(name);
    if (n > size) n = size;
    memcpy(text, name, n);
    return (int32_t)n;
}

static int open_encoder(BbnCard *c, void **encoder) {
    NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS p = {.version = NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER, .deviceType = NV_ENC_DEVICE_TYPE_CUDA, .device = c->context, .apiVersion = NVENCAPI_VERSION};
    NVENCSTATUS e = c->enc.nvEncOpenEncodeSessionEx(&p, encoder);
    if (e) {
        // The interface wants the session closed even so.
        if (*encoder) c->enc.nvEncDestroyEncoder(*encoder);
        *encoder = NULL;
        return FAIL("the card opens no encoder (NVENC status %d); some cards have none", e);
    }
    return 1;
}

static int encoder_can(BbnCard *c, void *encoder, NV_ENC_CAPS what) {
    NV_ENC_CAPS_PARAM p = {.version = NV_ENC_CAPS_PARAM_VER, .capsToQuery = what};
    int value = 0;
    return c->enc.nvEncGetEncodeCaps(encoder, NV_ENC_CODEC_H264_GUID, &p, &value) ? 0 : value;
}

// Facts: driver (CUDA version), memory in bytes, compute units, decoders for H.264 and for 10 bit HEVC, encoders. The last three are 0
// where the driver has no library for them, see bbn_card_video.
int32_t bbn_card_facts(BbnCard *c, int64_t *facts, size_t n) {
    if (IS_PROCESSOR(c)) return memset(facts, 0, n * sizeof *facts), 1;
    if (n < 6) return FAIL("room for six facts is needed");
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    size_t memory = 0;
    int units = 0;
    TRY(c, "the card's memory", c->cuDeviceTotalMem_v2(&memory, c->device));
    TRY(c, "the card's units", c->cuDeviceGetAttribute(&units, 16 /* MULTIPROCESSOR_COUNT */, c->device));
    facts[0] = c->driver;
    facts[1] = (int64_t)memory;
    facts[2] = units;
    for (int i = 0; i < 2; i++) {
        facts[3 + i] = 0;
        if (!bbn_card_video(c, 0)) continue;
        CUVIDDECODECAPS caps = {.eCodecType = i ? cudaVideoCodec_HEVC : cudaVideoCodec_H264, .eChromaFormat = cudaVideoChromaFormat_420, .nBitDepthMinus8 = i ? 2 : 0};
        TRY(c, "asking the decoder", c->cuvidGetDecoderCaps(&caps));
        // Drivers before 455 leave the number out.
        facts[3 + i] = !caps.bIsSupported ? 0 : caps.nNumNVDECs ? caps.nNumNVDECs : 1;
    }
    void *encoder = NULL;
    if (!bbn_card_video(c, 1) || !open_encoder(c, &encoder)) {
        facts[5] = 0;
        return 1;
    }
    int engines = encoder_can(c, encoder, NV_ENC_CAPS_NUM_ENCODER_ENGINES);
    facts[5] = engines > 0 ? engines : 1;
    c->enc.nvEncDestroyEncoder(encoder);
    return 1;
}

static int kernels_load(BbnCard *c);

int32_t bbn_card_load(BbnCard *c, const uint8_t *text, size_t size) {
    if (IS_PROCESSOR(c)) return 1;
    // The driver wants the text to end with a zero.
    char *copy = malloc(size + 1);
    if (!copy) return FAIL("out of memory");
    memcpy(copy, text, size);
    copy[size] = 0;
    free(c->kernels);
    c->kernels = copy;
    return kernels_load(c);
}

static int kernels_load(BbnCard *c) {
    char log[600] = "";
    int options[] = {5 /* CU_JIT_ERROR_LOG_BUFFER */, 6 /* its size */};
    void *values[] = {log, (void *)(uintptr_t)(sizeof log - 1)};
    int e = c->cuCtxSetCurrent(c->context);
    if (!e) e = c->cuModuleLoadDataEx(&c->module, c->kernels, 2, options, values);
    if (e) return FAIL("the driver refuses the kernels: %s (%d) %s", cuda_name(c, e), e, log);
    return 1;
}

// After a kernel has stopped, the context is lost with everything in it. This makes a new one with the same kernels. All lanes must be
// closed. NVIDIA's documentation says that some faults spoil the whole process; then this works and the next kernel fails again.
int32_t bbn_card_renew(BbnCard *c) {
    if (IS_PROCESSOR(c)) return 1;
    if (c->context) c->cuCtxDestroy_v2(c->context);
    c->context = NULL, c->module = NULL;
    TRY(c, "opening a new context on the card", c->cuCtxCreate_v2(&c->context, 4, c->device));
    return kernels_load(c);
}

uint64_t bbn_alloc(BbnCard *c, uint64_t size) {
    if (IS_PROCESSOR(c)) return piece_make(size);
    CUdeviceptr at = 0;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    int e = c->cuMemAlloc_v2(&at, size);
    if (e) return FAIL("the card has no room for %llu more bytes: %s (%d)", (unsigned long long)size, cuda_name(c, e), e);
    return (uint64_t)at;
}

void bbn_free(BbnCard *c, uint64_t at) {
    if (IS_PROCESSOR(c)) return piece_drop(at);
    if (at && c->cuCtxSetCurrent(c->context) == 0) c->cuMemFree_v2((CUdeviceptr)at);
}

static int put(BbnCard *c, uint64_t at, const void *bytes, size_t size) {
    if (IS_PROCESSOR(c)) return memcpy((void *)(uintptr_t)at, bytes, size), 1;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    TRY(c, "copying to the card", c->cuMemcpyHtoD_v2((CUdeviceptr)at, bytes, size));
    return 1;
}

int32_t bbn_put(BbnCard *c, uint64_t at, const uint8_t *bytes, size_t size) { return put(c, at, bytes, size); }
int32_t bbn_put_shorts(BbnCard *c, uint64_t at, const uint16_t *numbers, size_t count) { return put(c, at, numbers, 2 * count); }
int32_t bbn_put_words(BbnCard *c, uint64_t at, const uint32_t *numbers, size_t count) { return put(c, at, numbers, 4 * count); }
int32_t bbn_put_reals(BbnCard *c, uint64_t at, const float *numbers, size_t count) { return put(c, at, numbers, 4 * count); }

int32_t bbn_get(BbnCard *c, uint64_t at, uint8_t *bytes, size_t size) {
    if (IS_PROCESSOR(c)) return memcpy(bytes, (void *)(uintptr_t)at, size), 1;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    TRY(c, "copying from the card", c->cuMemcpyDtoH_v2(bytes, (CUdeviceptr)at, size));
    return 1;
}

// ---- Lanes

// The message for something that failed after kernels were started: it may be one of them that has failed.
static int stopped(BbnLane *l, const char *what, int e) {
    char names[400] = "";
    for (int i = 0; i < l->started_count; i++) {
        size_t n = strlen(names);
        snprintf(names + n, sizeof names - n, "%s%s", i ? ", " : "", l->started[i]);
    }
    if (l->careful && l->started_count == 1) return FAIL("the kernel %s stopped: %s (%d)", names, cuda_name(l->card, e), e);
    // A stop spoils the context of all lanes, and the first lane that hears of it need not be the one that caused it.
    if (l->started_count) return FAIL("a kernel stopped: %s (%d); this lane had started %s, others may have started more", cuda_name(l->card, e), e, names);
    return FAIL("%s: %s (%d)", what, cuda_name(l->card, e), e);
}

static int settled(BbnLane *l) {
    int e = l->card->cuStreamSynchronize(l->stream);
    if (e) return stopped(l, "waiting for the card", e);
    l->started_count = 0;
    return 1;
}

static void started(BbnLane *l, const char *kernel) {
    // The names are those that KERNEL above knows, so that they stay valid.
    static const char *const all[] = {"bbn_pad", "bbn_denoise3", "bbn_denoise5", "bbn_denoise7", "bbn_mix", "bbn_across1", "bbn_across2", "bbn_tone", "bbn_shrink"};
    for (int i = 0; i < l->started_count; i++)
        if (!strcmp(l->started[i], kernel)) return;
    for (size_t i = 0; i < sizeof all / sizeof *all; i++)
        if (!strcmp(all[i], kernel) && l->started_count < 16) l->started[l->started_count++] = all[i];
}

// Waits after every kernel from now on. Slower; for finding a fault.
void bbn_lane_careful(BbnLane *l) {
    if (!IS_PROCESSOR(l)) l->careful = 1;
}

BbnLane *bbn_lane_open(BbnCard *c) {
    if (IS_PROCESSOR(c)) return (BbnLane *)&processor;
    BbnLane *l = calloc(1, sizeof *l);
    if (!l) return FAIL("out of memory"), NULL;
    l->card = c;
    int e = c->cuCtxSetCurrent(c->context);
    if (!e) e = c->cuStreamCreate(&l->stream, 0);
    if (!e) return l;
    free(l);
    return FAIL("the card opens no stream: %s (%d)", cuda_name(c, e), e), NULL;
}

void bbn_lane_close(BbnLane *l) {
    if (IS_PROCESSOR(l)) return;
    if (!l) return;
    BbnCard *c = l->card;
    c->cuCtxSetCurrent(c->context);
    c->cuStreamSynchronize(l->stream);
    if (l->encoder && l->sent > l->taken && !l->ended) bbn_video_end(l);
    for (int i = 0; i < SLOTS; i++) {
        Slot *s = &l->slots[i];
        if (s->mapped) c->cuvidUnmapVideoFrame64(l->decoder, s->mapped);
        if (s->picture) c->enc.nvEncUnmapInputResource(l->encoder, s->picture);
        if (s->registered) c->enc.nvEncUnregisterResource(l->encoder, s->registered);
        if (s->packet) c->enc.nvEncDestroyBitstreamBuffer(l->encoder, s->packet);
        if (s->done) c->cuEventDestroy_v2(s->done);
    }
    if (l->encoder) c->enc.nvEncDestroyEncoder(l->encoder);
    for (int i = 0; i < SLOTS; i++)
        if (l->slots[i].input) c->cuMemFree_v2(l->slots[i].input);
    for (int i = 0; i < 2; i++)
        if (l->staging[i]) c->cuMemFreeHost(l->staging[i]);
    if (l->parser) c->cuvidDestroyVideoParser(l->parser);
    if (l->decoder) c->cuvidDestroyDecoder(l->decoder);
    c->cuStreamDestroy_v2(l->stream);
    free(l);
}

// Starts a kernel for all places of a grid. Every value is 64 bits: an address on the card or a length.
int32_t bbn_lane_run(BbnLane *l, const char *kernel, uint32_t across, uint32_t down, const uint64_t *values, size_t count) {
    if (IS_PROCESSOR(l)) return processor_run(kernel, across, down, values, count);
    BbnCard *c = l->card;
    CUfunction f;
    void *pointers[32];
    if (count > 32) return FAIL("too many values for a kernel");
    if (across == 0 || down == 0) return 1;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    int e = c->cuModuleGetFunction(&f, c->module, kernel);
    if (e) return FAIL("there is no kernel %s: %s (%d)", kernel, cuda_name(c, e), e);
    for (size_t i = 0; i < count; i++) pointers[i] = (void *)&values[i];
    // Groups of 32 x 4: one row of neighbours for each bundle of 32 threads. Places outside the picture return at once.
    e = c->cuLaunchKernel(f, (across + 31) / 32, (down + 3) / 4, 1, 32, 4, 1, 0, l->stream, pointers, NULL);
    // A kernel before this one may have stopped; the driver says so at the next call.
    if (e && l->started_count) return stopped(l, "", e);
    if (e) return FAIL("the kernel %s does not start: %s (%d)", kernel, cuda_name(c, e), e);
    started(l, kernel);
    return l->careful ? settled(l) : 1;
}

int32_t bbn_lane_wait(BbnLane *l) {
    if (IS_PROCESSOR(l)) return 1;
    BbnCard *c = l->card;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    return settled(l);
}

static int stage(BbnLane *l, int way, size_t size) {
    if (l->staged[way] >= size) return 1;
    BbnCard *c = l->card;
    if (!settled(l)) return 0;
    if (l->staging[way]) c->cuMemFreeHost(l->staging[way]);
    l->staging[way] = NULL, l->staged[way] = 0;
    TRY(c, "memory for copies", c->cuMemAllocHost_v2(&l->staging[way], size));
    l->staged[way] = size;
    return 1;
}

// Starts the copy of a picture to the card, before the kernels that are started after it. The picture before must be back.
int32_t bbn_lane_put(BbnLane *l, uint64_t at, const uint8_t *bytes, size_t size) {
    if (IS_PROCESSOR(l)) return memcpy((void *)(uintptr_t)at, bytes, size), 1;
    BbnCard *c = l->card;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    if (!stage(l, 0, size)) return 0;
    memcpy(l->staging[0], bytes, size);
    int e = c->cuMemcpyHtoDAsync_v2((CUdeviceptr)at, l->staging[0], size, l->stream);
    return e ? stopped(l, "copying to the card", e) : 1;
}

// Fetches a picture after all kernels that were started before.
int32_t bbn_lane_get(BbnLane *l, uint64_t at, uint8_t *bytes, size_t size) {
    if (IS_PROCESSOR(l)) return memcpy(bytes, (void *)(uintptr_t)at, size), 1;
    BbnCard *c = l->card;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    if (!stage(l, 1, size)) return 0;
    int e = c->cuMemcpyDtoHAsync_v2(l->staging[1], (CUdeviceptr)at, size, l->stream);
    if (e) return stopped(l, "copying from the card", e);
    if (!settled(l)) return 0;
    memcpy(bytes, l->staging[1], size);
    return 1;
}

// ---- Decoder. The parser calls these three while it reads, on the thread that feeds it.

static int CUDAAPI on_sequence(void *user, CUVIDEOFORMAT *f) {
    BbnLane *l = user;
    BbnCard *c = l->card;
    if (l->broken) return 0;
    l->broken = 1;
    int width = f->display_area.right - f->display_area.left, height = f->display_area.bottom - f->display_area.top;
    if (f->chroma_format != cudaVideoChromaFormat_420 || f->bit_depth_luma_minus8 != f->bit_depth_chroma_minus8 || f->bit_depth_luma_minus8 != (l->v.deep ? 2 : 0))
        return FAIL("the video is not 4:2:0 with %d bits", l->v.deep ? 10 : 8);
    if (!f->progressive_sequence) return FAIL("interlaced video is not supported");
    if (width != l->v.width || height != l->v.height) return FAIL("the video is %d x %d, but its file says %d x %d", width, height, l->v.width, l->v.height);
    int surfaces = f->min_num_decode_surfaces + 4;
    if (surfaces > 32) surfaces = 32;
    if (l->decoder) {
        // The same settings come again with every key frame.
        if (f->coded_width != l->format.coded_width || f->coded_height != l->format.coded_height || f->min_num_decode_surfaces > l->format.min_num_decode_surfaces)
            return FAIL("the video changes its format on the way");
        l->broken = 0;
        return surfaces;
    }
    CUVIDDECODECAPS caps = {.eCodecType = f->codec, .eChromaFormat = f->chroma_format, .nBitDepthMinus8 = f->bit_depth_luma_minus8};
    TRY(c, "asking the decoder", c->cuvidGetDecoderCaps(&caps));
    if (!caps.bIsSupported) return FAIL("the card does not decode this kind of video");
    if (f->coded_width > caps.nMaxWidth || f->coded_height > caps.nMaxHeight || f->coded_width < caps.nMinWidth || f->coded_height < caps.nMinHeight)
        return FAIL("the card does not decode %u x %u", f->coded_width, f->coded_height);
    CUVIDDECODECREATEINFO d = {0};
    d.CodecType = f->codec;
    d.ChromaFormat = f->chroma_format;
    d.OutputFormat = l->v.deep ? cudaVideoSurfaceFormat_P016 : cudaVideoSurfaceFormat_NV12;
    d.bitDepthMinus8 = f->bit_depth_luma_minus8;
    d.DeinterlaceMode = cudaVideoDeinterlaceMode_Weave;
    d.ulNumDecodeSurfaces = surfaces;
    d.ulNumOutputSurfaces = l->count;
    d.ulCreationFlags = cudaVideoCreate_PreferCUVID;
    d.ulWidth = d.ulMaxWidth = f->coded_width;
    d.ulHeight = d.ulMaxHeight = f->coded_height;
    d.display_area.left = f->display_area.left;
    d.display_area.top = f->display_area.top;
    d.display_area.right = f->display_area.right;
    d.display_area.bottom = f->display_area.bottom;
    d.ulTargetWidth = (width + 1) & ~1;
    d.ulTargetHeight = (height + 1) & ~1;
    TRY(c, "opening the decoder", c->cuvidCreateDecoder(&l->decoder, &d));
    l->format = *f;
    l->broken = 0;
    return surfaces;
}

static int CUDAAPI on_decode(void *user, CUVIDPICPARAMS *p) {
    BbnLane *l = user;
    if (l->broken || !l->decoder) return 0;
    int e = l->card->cuvidDecodePicture(l->decoder, p);
    if (!e) return 1;
    l->broken = 1;
    return FAIL("the decoder refuses a picture: %s (%d)", cuda_name(l->card, e), e);
}

static int CUDAAPI on_display(void *user, CUVIDPARSERDISPINFO *p) {
    BbnLane *l = user;
    if (!p) return 1;
    if (l->broken) return 0;
    if (l->shown_count == SHOWN) {
        l->broken = 1;
        return FAIL("the decoder gives out more pictures than can be held");
    }
    l->shown[(l->shown_first + l->shown_count++) % SHOWN] = *p;
    return 1;
}

static const GUID *preset_guid(int n) {
    static const GUID *const all[] = {&NV_ENC_PRESET_P1_GUID, &NV_ENC_PRESET_P2_GUID, &NV_ENC_PRESET_P3_GUID, &NV_ENC_PRESET_P4_GUID, &NV_ENC_PRESET_P5_GUID, &NV_ENC_PRESET_P6_GUID, &NV_ENC_PRESET_P7_GUID};
    return all[n - 1];
}

#define NVENC(l, what, call)                                                                                                   \
    do {                                                                                                                       \
        NVENCSTATUS e_ = (call);                                                                                               \
        if (e_) {                                                                                                              \
            const char *s_ = (l)->card->enc.nvEncGetLastErrorString ? (l)->card->enc.nvEncGetLastErrorString((l)->encoder) : ""; \
            return FAIL("%s: NVENC status %d %s", what, e_, s_ ? s_ : "");                                                     \
        }                                                                                                                      \
    } while (0)

// Opens the parser of the decoder. The decoder follows with the first packet, the encoder with the first picture.
int32_t bbn_video_open(BbnLane *l, const BbnVideo *settings) {
    if (IS_PROCESSOR(l)) return FAIL("the processor in place of a card has no video");
    BbnCard *c = l->card;
    BbnVideo v = *settings;
    if (l->parser) return FAIL("the lane has a video already");
    if (!bbn_card_video(c, 0) || !bbn_card_video(c, 1)) return 0;
    if ((v.codec != cudaVideoCodec_H264 && v.codec != cudaVideoCodec_HEVC) || v.preset < 1 || v.preset > 7 || v.between < 0 || v.between > 4 ||
        v.out_width < 146 || v.out_height < 50 || v.out_width > 4096 || v.out_height > 4096 || (v.out_width | v.out_height) & 1 || v.rate < 1 || v.scale < 1 || v.gop < 1 || v.bitrate < 1)
        return FAIL("the settings for the encoder are out of range");
    l->v = v;
    l->count = v.between + 8;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    CUVIDPARSERPARAMS p = {0};
    p.CodecType = v.codec;
    p.ulMaxNumDecodeSurfaces = 1; // the first call of on_sequence says how many
    p.ulMaxDisplayDelay = 4;
    p.ulErrorThreshold = 0;
    p.pUserData = l;
    p.pfnSequenceCallback = on_sequence;
    p.pfnDecodePicture = on_decode;
    p.pfnDisplayPicture = on_display;
    TRY(c, "opening the parser", c->cuvidCreateVideoParser(&l->parser, &p));
    return 1;
}

// Opens the encoder: H.264 High, 8 bits, variable bit rate, tuned for quality.
static int start_encoder(BbnLane *l) {
    BbnCard *c = l->card;
    BbnVideo v = l->v;
    if (!open_encoder(c, &l->encoder)) return 0;
    if (encoder_can(c, l->encoder, NV_ENC_CAPS_NUM_MAX_BFRAMES) < v.between) return FAIL("the card's encoder has no %d B-frames: use --between 0", v.between);
    NV_ENC_PRESET_CONFIG preset = {.version = NV_ENC_PRESET_CONFIG_VER, .presetCfg = {.version = NV_ENC_CONFIG_VER}};
    NVENC(l, "the encoder's preset", c->enc.nvEncGetEncodePresetConfigEx(l->encoder, NV_ENC_CODEC_H264_GUID, *preset_guid(v.preset), NV_ENC_TUNING_INFO_HIGH_QUALITY, &preset));
    l->config = preset.presetCfg;
    l->config.version = NV_ENC_CONFIG_VER;
    l->config.profileGUID = NV_ENC_H264_PROFILE_HIGH_GUID;
    l->config.gopLength = v.gop;
    l->config.frameIntervalP = v.between + 1;
    l->config.rcParams.rateControlMode = NV_ENC_PARAMS_RC_VBR;
    l->config.rcParams.averageBitRate = v.bitrate;
    l->config.rcParams.maxBitRate = v.bitrate <= INT32_MAX / 2 ? v.bitrate * 2 : INT32_MAX;
    l->config.rcParams.vbvBufferSize = l->config.rcParams.maxBitRate;
    l->config.rcParams.vbvInitialDelay = 0;
    NV_ENC_CONFIG_H264 *h = &l->config.encodeCodecConfig.h264Config;
    h->idrPeriod = v.gop;
    h->repeatSPSPPS = 0; // they go into the file's header
    h->disableSPSPPS = 1;
    h->outputAUD = 0;
    h->h264VUIParameters.videoSignalTypePresentFlag = 1;
    h->h264VUIParameters.videoFormat = NV_ENC_VUI_VIDEO_FORMAT_UNSPECIFIED;
    h->h264VUIParameters.videoFullRangeFlag = v.sdr ? 0 : l->format.video_signal_description.video_full_range_flag;
    h->h264VUIParameters.colourDescriptionPresentFlag = 1;
    // BT.709 after a conversion, else what the source says; the codes are those of ITU-T H.273 on both sides.
    h->h264VUIParameters.colourPrimaries = v.sdr ? 1 : l->format.video_signal_description.color_primaries;
    h->h264VUIParameters.transferCharacteristics = v.sdr ? 1 : l->format.video_signal_description.transfer_characteristics;
    h->h264VUIParameters.colourMatrix = v.sdr ? 1 : l->format.video_signal_description.matrix_coefficients;
    NV_ENC_INITIALIZE_PARAMS *i = &l->init;
    i->version = NV_ENC_INITIALIZE_PARAMS_VER;
    i->encodeGUID = NV_ENC_CODEC_H264_GUID;
    i->presetGUID = *preset_guid(v.preset);
    i->tuningInfo = NV_ENC_TUNING_INFO_HIGH_QUALITY;
    i->encodeWidth = i->darWidth = i->maxEncodeWidth = v.out_width;
    i->encodeHeight = i->darHeight = i->maxEncodeHeight = v.out_height;
    i->frameRateNum = v.rate;
    i->frameRateDen = v.scale;
    i->enablePTD = 1;
    i->encodeConfig = &l->config;
    NVENC(l, "opening the encoder", c->enc.nvEncInitializeEncoder(l->encoder, i));
    // From here on the encoder waits for the kernels of this lane by itself.
    if (!c->enc.nvEncSetIOCudaStreams) return FAIL("the driver's encoder does not know streams");
    NVENC(l, "joining stream and encoder", c->enc.nvEncSetIOCudaStreams(l->encoder, (NV_ENC_CUSTREAM_PTR)&l->stream, (NV_ENC_CUSTREAM_PTR)&l->stream));

    for (int n = 0; n < l->count; n++) {
        Slot *s = &l->slots[n];
        TRY(c, "room for pictures", c->cuMemAllocPitch_v2(&s->input, &s->pitch, v.out_width, v.out_height + v.out_height / 2, 16));
        TRY(c, "an event", c->cuEventCreate(&s->done, 1 /* BLOCKING_SYNC */));
        NV_ENC_REGISTER_RESOURCE r = {.version = NV_ENC_REGISTER_RESOURCE_VER, .resourceType = NV_ENC_INPUT_RESOURCE_TYPE_CUDADEVICEPTR, .width = v.out_width, .height = v.out_height, .pitch = (uint32_t)s->pitch,
                                      .resourceToRegister = (void *)(uintptr_t)s->input, .bufferFormat = NV_ENC_BUFFER_FORMAT_NV12, .bufferUsage = NV_ENC_INPUT_IMAGE};
        NVENC(l, "naming a picture to the encoder", c->enc.nvEncRegisterResource(l->encoder, &r));
        s->registered = r.registeredResource;
        NV_ENC_CREATE_BITSTREAM_BUFFER b = {.version = NV_ENC_CREATE_BITSTREAM_BUFFER_VER};
        NVENC(l, "room for packets", c->enc.nvEncCreateBitstreamBuffer(l->encoder, &b));
        s->packet = b.bitstreamBuffer;
    }
    return 1;
}

// Gives the parser one packet with start codes, or its end for size 0.
int32_t bbn_video_feed(BbnLane *l, const uint8_t *bytes, size_t size, int64_t stamp) {
    BbnCard *c = l->card;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    CUVIDSOURCEDATAPACKET p = {.flags = size ? CUVID_PKT_TIMESTAMP | CUVID_PKT_ENDOFPICTURE : CUVID_PKT_ENDOFSTREAM, .payload_size = size, .payload = size ? bytes : NULL, .timestamp = stamp};
    int e = c->cuvidParseVideoData(l->parser, &p);
    if (l->broken) return 0;
    if (e) return FAIL("the video cannot be read: %s (%d)", cuda_name(c, e), e);
    return 1;
}

// Fetches the next picture in the order of display whose time lies in from <= stamp < until; the others are dropped.
// All packets that the encoder has ready must have been taken before, see bbn_video_take.
int32_t bbn_video_next(BbnLane *l, int64_t from, int64_t until, BbnFrame *f) {
    BbnCard *c = l->card;
    memset(f, 0, sizeof *f);
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    while (l->shown_count) {
        CUVIDPARSERDISPINFO p = l->shown[l->shown_first];
        l->shown_first = (l->shown_first + 1) % SHOWN;
        l->shown_count--;
        if (p.timestamp < from || p.timestamp >= until) continue;
        if (!l->encoder && !start_encoder(l)) return 0;
        int n = (int)(l->sent % l->count);
        Slot *s = &l->slots[n];
        if (s->state != 0) return FAIL("the encoder still holds the picture that is needed next");
        CUVIDPROCPARAMS m = {.progressive_frame = p.progressive_frame, .top_field_first = p.top_field_first, .unpaired_field = p.repeat_first_field < 0, .output_stream = l->stream};
        unsigned pitch = 0;
        TRY(c, "fetching a picture", c->cuvidMapVideoFrame64(l->decoder, p.picture_index, &s->mapped, &pitch, &m));
        CUVIDGETDECODESTATUS status = {0};
        // The decoder may have made something up in place of what is damaged. Such a picture is not the one in the file either.
        if (c->cuvidGetDecodeStatus(l->decoder, p.picture_index, &status) == 0 && (status.decodeStatus == cuvidDecodeStatus_Error || status.decodeStatus == cuvidDecodeStatus_Error_Concealed)) return FAIL("the video is damaged at time %lld", (long long)p.timestamp);
        s->state = 1;
        f->from = s->mapped;
        f->from_pitch = pitch;
        f->from_lines = (l->v.height + 1) & ~1;
        f->to = (uint64_t)s->input;
        f->to_pitch = (uint32_t)s->pitch;
        f->to_lines = l->v.out_height;
        f->stamp = p.timestamp;
        f->slot = n;
        f->found = 1;
        return 1;
    }
    return 1;
}

// What the video says about its colours, in codes of ITU-T H.273: primaries, transfer, matrix, and 1 for full range. Known once
// there is a picture.
int32_t bbn_video_colour(BbnLane *l, int32_t *codes, size_t n) {
    if (!l->decoder || n < 4) return FAIL("there is no picture yet");
    codes[0] = l->format.video_signal_description.color_primaries;
    codes[1] = l->format.video_signal_description.transfer_characteristics;
    codes[2] = l->format.video_signal_description.matrix_coefficients;
    codes[3] = l->format.video_signal_description.video_full_range_flag;
    return 1;
}

// Hands the picture of a slot to the encoder, after all kernels that were started for it.
int32_t bbn_video_encode(BbnLane *l, const BbnFrame *f) {
    BbnCard *c = l->card;
    if (f->slot < 0 || f->slot >= l->count || l->slots[f->slot].state != 1) return FAIL("this slot has no picture");
    Slot *s = &l->slots[f->slot];
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    TRY(c, "marking the stream", c->cuEventRecord(s->done, l->stream));
    NV_ENC_MAP_INPUT_RESOURCE m = {.version = NV_ENC_MAP_INPUT_RESOURCE_VER, .registeredResource = s->registered};
    NVENC(l, "giving a picture to the encoder", c->enc.nvEncMapInputResource(l->encoder, &m));
    s->picture = m.mappedResource;
    NV_ENC_PIC_PARAMS p = {.version = NV_ENC_PIC_PARAMS_VER};
    p.inputWidth = l->v.out_width;
    p.inputHeight = l->v.out_height;
    p.inputPitch = (uint32_t)s->pitch;
    p.inputBuffer = s->picture;
    p.outputBitstream = s->packet;
    p.bufferFmt = NV_ENC_BUFFER_FORMAT_NV12;
    p.pictureStruct = NV_ENC_PIC_STRUCT_FRAME;
    p.inputTimeStamp = (uint64_t)f->stamp;
    p.frameIdx = (uint32_t)l->sent;
    NVENCSTATUS e = c->enc.nvEncEncodePicture(l->encoder, &p);
    if (e != NV_ENC_SUCCESS && e != NV_ENC_ERR_NEED_MORE_INPUT) NVENC(l, "encoding a picture", e);
    s->state = 2;
    l->sent++;
    // With B-frames the encoder may wait for later pictures. Once it says success, all packets so far are on their way.
    if (e == NV_ENC_SUCCESS) l->ready = l->sent;
    return 1;
}

// No more pictures: the encoder finishes those that it holds.
int32_t bbn_video_end(BbnLane *l) {
    BbnCard *c = l->card;
    if (l->ended || !l->encoder) return 1;
    l->ended = 1;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    NV_ENC_PIC_PARAMS p = {.version = NV_ENC_PIC_PARAMS_VER, .encodePicFlags = NV_ENC_PIC_FLAG_EOS};
    NVENC(l, "ending the video", c->enc.nvEncEncodePicture(l->encoder, &p));
    l->ready = l->sent;
    return 1;
}

// Fetches the next packet in the order of the file. Unless the video has ended, only as many are fetched as is needed to
// free the next slot, so that several pictures are always under way; found is 0 then.
int32_t bbn_video_take(BbnLane *l, uint8_t *bytes, size_t size, BbnPacket *out) {
    BbnCard *c = l->card;
    memset(out, 0, sizeof *out);
    if (l->taken == l->ready) {
        if (l->sent - l->taken >= (uint64_t)l->count) return FAIL("the encoder holds more pictures than it said");
        return 1;
    }
    if (!l->ended && l->sent - l->taken < (uint64_t)l->count) return 1;
    TRY(c, "the context", c->cuCtxSetCurrent(c->context));
    Slot *s = &l->slots[l->taken % l->count];
    NV_ENC_LOCK_BITSTREAM b = {.version = NV_ENC_LOCK_BITSTREAM_VER, .outputBitstream = s->packet};
    NVENC(l, "fetching a packet", c->enc.nvEncLockBitstream(l->encoder, &b));
    int fits = b.bitstreamSizeInBytes <= size;
    if (fits) memcpy(bytes, b.bitstreamBufferPtr, b.bitstreamSizeInBytes);
    out->size = b.bitstreamSizeInBytes;
    out->stamp = (int64_t)b.outputTimeStamp;
    out->key = b.pictureType == NV_ENC_PIC_TYPE_IDR;
    out->found = 1;
    NVENC(l, "giving back a packet", c->enc.nvEncUnlockBitstream(l->encoder, s->packet));
    if (!fits) return FAIL("a packet of %u bytes is larger than a raw picture", b.bitstreamSizeInBytes);
    l->taken++;
    // The packet of picture n lies in slot n, though it may hold another picture when there are B-frames. All that came in up to
    // here have been read by the kernels, and the encoder needs none that is `count` pictures old.
    NVENC(l, "taking back a picture", c->enc.nvEncUnmapInputResource(l->encoder, s->picture));
    s->picture = NULL;
    int stop = c->cuEventSynchronize(s->done);
    if (stop) return stopped(l, "waiting for the card", stop);
    TRY(c, "giving back a picture", c->cuvidUnmapVideoFrame64(l->decoder, s->mapped));
    s->mapped = 0;
    s->state = 0;
    return 1;
}

// The encoder's parameter sets, with start codes. Returns their size.
int64_t bbn_video_sets(BbnLane *l, uint8_t *bytes, size_t size) {
    uint32_t n = 0;
    if (!l->encoder) return FAIL("the encoder is not open"), -1;
    NV_ENC_SEQUENCE_PARAM_PAYLOAD p = {.version = NV_ENC_SEQUENCE_PARAM_PAYLOAD_VER, .inBufferSize = (uint32_t)(size > 65536 ? 65536 : size), .spsppsBuffer = bytes, .outSPSPPSPayloadSize = &n};
    NVENCSTATUS e = l->card->enc.nvEncGetSequenceParams(l->encoder, &p);
    if (e) return FAIL("the encoder's parameter sets: NVENC status %d", e), -1;
    return n;
}

#else

// Without NVIDIA's headers, or on another system, everything builds, and the program says why it cannot use a card.
static int absent(void) {
    return FAIL("this program was built without support for NVIDIA cards: it needs Linux and the package libffmpeg-nvenc-dev when it is built");
}
BbnCard *bbn_card_open(int32_t device) { return device == -1 ? (BbnCard *)&processor : (absent(), NULL); }
void bbn_card_close(BbnCard *c) { (void)c; }
int32_t bbn_card_name(BbnCard *c, char *text, size_t size) { return (void)c, size ? (text[0] = '-', 1) : 0; }
int32_t bbn_card_facts(BbnCard *c, int64_t *facts, size_t n) { return (void)c, memset(facts, 0, n * sizeof *facts), 1; }
int32_t bbn_card_load(BbnCard *c, const uint8_t *text, size_t size) { return (void)c, (void)text, (void)size, 1; }
uint64_t bbn_alloc(BbnCard *c, uint64_t size) { return (void)c, piece_make(size); }
void bbn_free(BbnCard *c, uint64_t at) { (void)c, piece_drop(at); }
int32_t bbn_put(BbnCard *c, uint64_t at, const uint8_t *bytes, size_t size) { return (void)c, memcpy((void *)(uintptr_t)at, bytes, size), 1; }
int32_t bbn_put_shorts(BbnCard *c, uint64_t at, const uint16_t *n, size_t count) { return (void)c, memcpy((void *)(uintptr_t)at, n, 2 * count), 1; }
int32_t bbn_put_words(BbnCard *c, uint64_t at, const uint32_t *n, size_t count) { return (void)c, memcpy((void *)(uintptr_t)at, n, 4 * count), 1; }
int32_t bbn_put_reals(BbnCard *c, uint64_t at, const float *n, size_t count) { return (void)c, memcpy((void *)(uintptr_t)at, n, 4 * count), 1; }
int32_t bbn_get(BbnCard *c, uint64_t at, uint8_t *bytes, size_t size) { return (void)c, memcpy(bytes, (void *)(uintptr_t)at, size), 1; }
BbnLane *bbn_lane_open(BbnCard *c) { return (void)c, (BbnLane *)&processor; }
void bbn_lane_close(BbnLane *l) { (void)l; }
int32_t bbn_lane_run(BbnLane *l, const char *k, uint32_t x, uint32_t y, const uint64_t *v, size_t n) { return IS_PROCESSOR(l) ? processor_run(k, x, y, v, n) : absent(); }
int32_t bbn_lane_wait(BbnLane *l) { return (void)l, 1; }
int32_t bbn_lane_put(BbnLane *l, uint64_t at, const uint8_t *bytes, size_t size) { return (void)l, memcpy((void *)(uintptr_t)at, bytes, size), 1; }
int32_t bbn_lane_get(BbnLane *l, uint64_t at, uint8_t *bytes, size_t size) { return (void)l, memcpy(bytes, (void *)(uintptr_t)at, size), 1; }
int32_t bbn_card_video(BbnCard *c, int32_t which) { return (void)c, (void)which, absent(); }
int32_t bbn_card_renew(BbnCard *c) { return (void)c, 1; }
void bbn_lane_careful(BbnLane *l) { (void)l; }
int32_t bbn_video_open(BbnLane *l, const BbnVideo *v) { return (void)l, (void)v, absent(); }
int32_t bbn_video_feed(BbnLane *l, const uint8_t *b, size_t n, int64_t t) { return (void)l, (void)b, (void)n, (void)t, absent(); }
int32_t bbn_video_next(BbnLane *l, int64_t a, int64_t b, BbnFrame *f) { return (void)l, (void)a, (void)b, (void)f, absent(); }
int32_t bbn_video_colour(BbnLane *l, int32_t *codes, size_t n) { return (void)l, (void)codes, (void)n, absent(); }
int32_t bbn_video_encode(BbnLane *l, const BbnFrame *f) { return (void)l, (void)f, absent(); }
int32_t bbn_video_end(BbnLane *l) { return (void)l, absent(); }
int32_t bbn_video_take(BbnLane *l, uint8_t *b, size_t n, BbnPacket *p) { return (void)l, (void)b, (void)n, (void)p, absent(); }
int64_t bbn_video_sets(BbnLane *l, uint8_t *b, size_t n) { return (void)l, (void)b, (void)n, absent(), -1; }

#endif
