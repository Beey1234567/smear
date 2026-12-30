// What the kernels ask the card for, for calls on the processor: which pixel this call is for, and 2^x.
// On a card these three are instructions, see tools/translate.py.
#include <math.h>
#include <stdint.h>

static _Thread_local uint32_t place_x, place_y;

void bbn_place(uint32_t x, uint32_t y) { place_x = x; place_y = y; }
uint32_t bbn_x(void) { return place_x; }
uint32_t bbn_y(void) { return place_y; }
float bbn_exp2(float x) { return exp2f(x); }
