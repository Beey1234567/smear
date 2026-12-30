/* A beep of 1 kHz in the first 100 ms of every whole second of CLOCK_MONOTONIC, played to PulseAudio.
 *
 *     cc -O2 beep.c -o beep -lpulse-simple -lpulse -lm
 *     PULSE_SERVER=... ./beep SINK SECONDS
 *
 * The server says how long it takes until a sample is played. From that the program works out which sample sounds at a whole second, and
 * follows slowly if the clock of the device runs differently. A weak tone of 300 Hz sounds all the time, so that gaps can be heard.
 */
#include <math.h>
#include <pulse/simple.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    pa_sample_spec s = {PA_SAMPLE_S16LE, 48000, 2};
    pa_buffer_attr b = {(uint32_t)-1, 48000 * 4 / 10, (uint32_t)-1, (uint32_t)-1, (uint32_t)-1};
    int e;
    pa_simple *p = pa_simple_new(NULL, "beep", PA_STREAM_PLAYBACK, argv[1], "test", &s, NULL, &b, &e);
    if (!p) return 1;
    double end = now() + atof(argv[2]), offset = 0;
    uint64_t n = 0;
    int16_t x[480 * 2];
    int have = 0;
    while (now() < end) {
        /* When sample n sounds: now + everything in front of it. */
        pa_usec_t l = pa_simple_get_latency(p, &e);
        double plays = now() + l * 1e-6 - n / 48000.0;
        if (n > 24000) {
            offset = have ? offset + (plays - offset) * 0.02 : plays;
            have = 1;
        } else
            offset = plays;
        for (int i = 0; i < 480; i++, n++) {
            double t = offset + n / 48000.0, u = t - floor(t);
            double v = 0.02 * sin(2 * M_PI * 300 * (n % 160) / 48000.0) + (u < 0.1 && have ? 0.5 * sin(2 * M_PI * 1000 * u) : 0);
            x[2 * i] = x[2 * i + 1] = (int16_t)(v * 32767);
        }
        if (pa_simple_write(p, x, sizeof x, &e) < 0) return 1;
    }
    return 0;
}
