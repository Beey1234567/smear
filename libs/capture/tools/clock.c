/* A clock given by hand for a whole program: CLOCK_MONOTONIC moves only in steps of 1 / (RATE * 8) s, each rounded to a ns and moved by SHIFT ns. Frames of a recording at
 * RATE pictures a second then begin exactly at a reading, or a ns beside it, which with the real clock happens once in tens of thousands of pictures.
 *
 *     cc -O2 -shared -fPIC clock.c -o clock.so -ldl
 *     LD_PRELOAD=./clock.so CLOCK_RATE=60 CLOCK_PER=1 CLOCK_SHIFT=0 bbcapture ...
 *
 * The shift is applied to every second step only. So wherever the start of the recording falls, there are frames that begin at a reading, one ns before one, and one ns
 * after one. clock.py goes through rates and shifts.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <time.h>

int clock_gettime(clockid_t id, struct timespec *t) {
    static int (*real)(clockid_t, struct timespec *);
    static __int128 rate, per, shift;
    if (!real) {
        rate = atoll(getenv("CLOCK_RATE") ? getenv("CLOCK_RATE") : "60") * 8;
        per = atoll(getenv("CLOCK_PER") ? getenv("CLOCK_PER") : "1");
        shift = atoll(getenv("CLOCK_SHIFT") ? getenv("CLOCK_SHIFT") : "0");
        real = (int (*)(clockid_t, struct timespec *))dlsym(RTLD_NEXT, "clock_gettime");
    }
    int r = real(id, t);
    if (r || id != CLOCK_MONOTONIC) return r;
    __int128 now = (__int128)t->tv_sec * 1000000000 + t->tv_nsec, second = 1000000000;
    __int128 n = now * rate / (second * per);
    /* Rounded up, as the first ns of a step. */
    now = (n * per * second + rate - 1) / rate + (n % 2 ? shift : 0);
    t->tv_sec = now / second;
    t->tv_nsec = now % second;
    return 0;
}
