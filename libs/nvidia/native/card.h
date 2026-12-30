// The C interface between Blood and the driver of an NVIDIA card. See card.c.
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef struct BbnCard BbnCard;
typedef struct BbnLane BbnLane;

// What the video must look like, and what comes out.
typedef struct {
    int32_t codec;         // 4 H.264, 8 HEVC, as in NVIDIA's cudaVideoCodec
    int32_t deep;          // 0: 8 bits, 1: 10 bits
    int32_t width, height; // of the source, as shown
    int32_t out_width, out_height;
    int32_t rate, scale; // frames per second as a fraction
    int32_t preset;      // 1 to 7
    int32_t bitrate;     // bits per second
    int32_t gop, between; // frames from key frame to key frame, B-frames between two others
    int32_t sdr;          // 1: the picture is converted to BT.709; 0: its colours stay as they are
} BbnVideo;

// A decoded picture on the card, and the picture for the encoder that has to be made from it.
typedef struct {
    uint64_t from, to;
    int64_t stamp;
    uint32_t from_pitch, to_pitch;
    uint32_t from_lines, to_lines; // where the chroma plane starts, in lines
    int32_t slot;
    int32_t found; // 0: there is none
} BbnFrame;

typedef struct {
    int64_t stamp;
    uint64_t size;
    int32_t key;
    int32_t found;
} BbnPacket;

size_t bbn_error(char *text, size_t size);
BbnCard *bbn_card_open(int32_t device);
void bbn_card_close(BbnCard *c);
int32_t bbn_card_name(BbnCard *c, char *text, size_t size);
int32_t bbn_card_facts(BbnCard *c, int64_t *facts, size_t n);
int32_t bbn_card_video(BbnCard *c, int32_t which);
int32_t bbn_card_renew(BbnCard *c);
int32_t bbn_card_load(BbnCard *c, const uint8_t *text, size_t size);
uint64_t bbn_alloc(BbnCard *c, uint64_t size);
void bbn_free(BbnCard *c, uint64_t at);
int32_t bbn_put(BbnCard *c, uint64_t at, const uint8_t *bytes, size_t size);
int32_t bbn_put_shorts(BbnCard *c, uint64_t at, const uint16_t *numbers, size_t count);
int32_t bbn_put_words(BbnCard *c, uint64_t at, const uint32_t *numbers, size_t count);
int32_t bbn_put_reals(BbnCard *c, uint64_t at, const float *numbers, size_t count);
int32_t bbn_get(BbnCard *c, uint64_t at, uint8_t *bytes, size_t size);

BbnLane *bbn_lane_open(BbnCard *c);
void bbn_lane_close(BbnLane *l);
int32_t bbn_lane_run(BbnLane *l, const char *kernel, uint32_t across, uint32_t down, const uint64_t *values, size_t count);
int32_t bbn_lane_wait(BbnLane *l);
void bbn_lane_careful(BbnLane *l);
int32_t bbn_lane_put(BbnLane *l, uint64_t at, const uint8_t *bytes, size_t size);
int32_t bbn_lane_get(BbnLane *l, uint64_t at, uint8_t *bytes, size_t size);

int32_t bbn_video_open(BbnLane *l, const BbnVideo *v);
int32_t bbn_video_feed(BbnLane *l, const uint8_t *bytes, size_t size, int64_t stamp);
int32_t bbn_video_next(BbnLane *l, int64_t from, int64_t until, BbnFrame *f);
int32_t bbn_video_colour(BbnLane *l, int32_t *codes, size_t n);
int32_t bbn_video_encode(BbnLane *l, const BbnFrame *f);
int32_t bbn_video_end(BbnLane *l);
int32_t bbn_video_take(BbnLane *l, uint8_t *bytes, size_t size, BbnPacket *p);
int64_t bbn_video_sets(BbnLane *l, uint8_t *bytes, size_t size);
