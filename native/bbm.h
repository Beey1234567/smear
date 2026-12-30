// C interface between the Blood program and the Objective-C layer.
// Every function that can fail returns 0 (or a NULL handle) on failure and
// leaves a message for bbm_last_error. Struct layouts match src/native.blood.
#ifndef BBM_H
#define BBM_H
#include <stddef.h>
#include <stdint.h>

// Colour fields are ITU-T H.273 code points; 2 means "not specified".
typedef struct {
    int32_t width, height;
    int32_t bit_depth;
    int32_t matrix, transfer, primaries;
    int32_t full_range;
    int32_t chroma_x2, chroma_y2; // chroma sample offset in half luma pixels
    int32_t audio_tracks;
    double fps, duration;
    double max_cll, mastering_peak; // cd/m2, 0 when absent
} BbmSource;

// All members are 32 bits wide, so that the same layout holds in Metal.
typedef struct {
    // direct path: 8 bit code / 255 = sample * mul + add
    float y_mul, y_add, c_mul, c_add;
    // colour path: sample -> Y' in 0..1 and Cb, Cr in -0.5..0.5
    float in_y_mul, in_y_add, in_c_mul, in_c_add;
    float r_cr, g_cb, g_cr, b_cb;
    float gamut[9]; // linear source RGB -> linear BT.709 RGB, row by row
    float src_peak_pq, knee, target_pq, target_nits;
    float kr, kb;
} BbmColor;

typedef struct {
    int32_t src_width, src_height, src_depth;
    int32_t dst_width, dst_height;
    int32_t mode;    // 0 direct, 1 matrix only, 2 SDR with gamut change, 3 PQ to SDR
    int32_t overlay; // 1 when overlay planes will be set
    int32_t taps_lh, taps_lv, taps_ch, taps_cv;
    BbmColor color;
} BbmGpuConfig;

typedef struct {
    int32_t bitrate;
    int32_t gop;
    int32_t b_frames;
    int32_t in_flight;
    int32_t drop_audio;
    int32_t timescale; // time units per second in the output, 0: as in the source
} BbmEncodeConfig;

// Frame rate conversion, native/bbm_rate.m.
typedef struct {
    int32_t width, height; // of the output
    int32_t direct;        // 1 when decoded frames can be used as they are
    int32_t sessions;      // converters at work at the same time, 0: only look at the frames
    int32_t group;         // neighbouring frame pairs that go to the same converter
    int32_t slots;         // most output frames on their way to the encoder
    int32_t small_width, small_height;
    int32_t ticks;         // length of an output frame in units of the output's timescale
} BbmRateConfig;

typedef struct BbmGpu BbmGpu;
typedef struct BbmMedia BbmMedia;
typedef struct BbmRate BbmRate;

size_t bbm_last_error(uint8_t *buf, size_t len);

int32_t bbm_probe(const char *path, BbmSource *info);

BbmGpu *bbm_gpu_new(const BbmGpuConfig *config);
void bbm_gpu_free(BbmGpu *gpu);
// axis: 0 luma horizontal, 1 luma vertical, 2 chroma horizontal, 3 chroma vertical
int32_t bbm_gpu_set_axis(BbmGpu *gpu, int32_t axis, const int32_t *starts, size_t n_starts,
                         const float *weights, size_t n_weights);
// luma: 2 x uint16 per pixel (premultiplied Y, 1 - alpha); chroma: 4 x uint16
// per 4:2:0 sample (premultiplied Cb, premultiplied Cr, 1 - alpha, unused)
int32_t bbm_gpu_set_overlay(BbmGpu *gpu, const uint16_t *luma, size_t n_luma,
                            const uint16_t *chroma, size_t n_chroma);
// Runs the production path once on tightly packed planes (8 bit samples, or 16
// bit little endian with the 10 bit code in the high bits).
int32_t bbm_gpu_run_raw(BbmGpu *gpu, const uint8_t *y, size_t ny, const uint8_t *uv, size_t nuv,
                        uint8_t *out_y, size_t n_out_y, uint8_t *out_uv, size_t n_out_uv);
// GPU milliseconds for one frame per kernel, median of the iterations.
// out: whole chain, scale horizontal, scale vertical (+ colour + overlay), chroma
int32_t bbm_gpu_time(BbmGpu *gpu, int32_t iterations, double *out, size_t n_out);

// An empty output name opens the input alone, to look at its frames.
BbmMedia *bbm_media_open(const char *input, const char *output, const BbmGpuConfig *config,
                         const BbmEncodeConfig *encode, BbmGpu *gpu);
int32_t bbm_media_next(BbmMedia *media);    // 1 frame, 0 end, -1 error
int32_t bbm_media_process(BbmMedia *media); // 1 ok, -1 error
int32_t bbm_media_finish(BbmMedia *media);  // 1 ok, -1 error
void bbm_media_free(BbmMedia *media);

// 1 when this macOS has the converter and takes the size, 0 with a message otherwise.
int32_t bbm_rate_supported(int32_t width, int32_t height);
// gpu may be NULL when config->direct is set.
BbmRate *bbm_rate_open(const BbmRateConfig *config, BbmMedia *media, BbmGpu *gpu);
// Takes the frame that bbm_media_next has read. small: its luma as means over areas, times 16.
// times: presentation time and duration in seconds.
int32_t bbm_rate_push(BbmRate *rate, uint16_t *small, size_t n_small, double *times, size_t n_times);
// Sends output frames that lie between source frame `index` and the next one, in order of time.
// phase 0 is frame `index` itself, 1 the next one, anything between is made. done: the frame is
// not needed any more. Frames must be asked for in order.
int32_t bbm_rate_make(BbmRate *rate, int64_t index, const float *phases, size_t n_phases,
                      const int64_t *pts, size_t n_pts, int32_t done);
int32_t bbm_rate_finish(BbmRate *rate); // waits until every frame is with the encoder
void bbm_rate_free(BbmRate *rate);
// Converts one picture 8 bit 4:2:0 to the converter's format and back, for the tests.
int32_t bbm_rate_round_trip(int32_t width, int32_t height, const uint8_t *y, size_t ny, const uint8_t *uv,
                            size_t nuv, uint8_t *out_y, size_t n_out_y, uint8_t *out_uv, size_t n_out_uv);

// size: width, height. With an empty pixel buffer only the size is written.
int32_t bbm_png_load(const char *path, int32_t *size, uint8_t *rgba, size_t n);
int32_t bbm_text_draw(const char *text, const char *font, double points, uint32_t rgb,
                      int32_t *size, uint8_t *rgba, size_t n);

#ifdef __OBJC__
#import <CoreMedia/CoreMedia.h>
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
void bbm_set_error(NSString *format, ...) NS_FORMAT_FUNCTION(1, 2);
// Submits one frame. done runs on a Metal thread, in submission order.
int bbm_gpu_submit(BbmGpu *gpu, CVPixelBufferRef src, CVPixelBufferRef dst,
                   void (^done)(NSString *error));
id<MTLLibrary> bbm_gpu_library(id<MTLDevice> device);
CVPixelBufferRef bbm_new_picture(int width, int height, OSType format);
void bbm_copy_plane(CVPixelBufferRef b, size_t plane, uint8_t *packed, size_t row, BOOL to_buffer);

// For bbm_rate.m: the frame that was read, and the way to the encoder.
CMSampleBufferRef bbm_media_held(BbmMedia *media);
CVPixelBufferRef bbm_media_new_picture(BbmMedia *media);
void bbm_media_encode(BbmMedia *media, CVPixelBufferRef picture, CMTime pts, CMTime duration);
int32_t bbm_media_timescale(BbmMedia *media);
void bbm_media_fail(BbmMedia *media, NSString *message);
NSString *bbm_media_failure(BbmMedia *media);
#endif
#endif
