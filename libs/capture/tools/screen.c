/* A test picture that moves and carries a number, for counting lost and doubled pictures of a screen recorder.
 *
 *     cc -O2 screen.c -o screen -lX11 -lXext
 *     DISPLAY=:77 ./screen WIDTH HEIGHT RATE SECONDS [PICTURES.bgrx] > shown.txt
 *
 * Picture n is due at the start + n / RATE on CLOCK_MONOTONIC and is put on the screen with one request, so that it is there whole or not
 * at all. No number is left out: when the program is late, it catches up. The number stands at the top left and once more at the bottom
 * left, as 24 squares of 16x16 for the bits and 24 with the bits turned round; two different numbers in one recorded picture mean that it
 * was torn. The background comes from raw pictures of the same size, or is drawn here: slanted colours that move, and noise.
 *
 * In the first 100 ms of every whole second of CLOCK_MONOTONIC a square of 128x128 at the top right is white, otherwise black; beep.c
 * sounds at the same time. The output is one line: the start in ns, how many pictures were shown, and how many came more than 2, 4, 8 ms late.
 */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/XShm.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ipc.h>
#include <sys/shm.h>
#include <time.h>

#define CELL 16
static uint64_t now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000000000ull + t.tv_nsec;
}

static void box(uint32_t *p, int w, int x, int y, int bw, int bh, uint32_t c) {
    for (int j = y; j < y + bh; j++)
        for (int i = x; i < x + bw; i++) p[(size_t)j * w + i] = c;
}

static void number(uint32_t *p, int w, int y, uint32_t n) {
    for (int b = 0; b < 48; b++) {
        int bit = b < 24 ? (n >> b) & 1 : !((n >> (b - 24)) & 1);
        box(p, w, b * CELL, y, CELL, CELL, bit ? 0xFFFFFF : 0);
    }
}

int main(int argc, char **argv) {
    if (argc < 5) return 2;
    int w = atoi(argv[1]), h = atoi(argv[2]);
    double rate = atof(argv[3]), seconds = atof(argv[4]);
    Display *d = XOpenDisplay(NULL);
    if (!d || w < 48 * CELL + 128 || h < 4 * CELL) return 1;
    size_t size = (size_t)w * h * 4;
    XShmSegmentInfo s = {0};
    /* Every background lies in the shared segment, so that showing one is a single copy in the server. */
    FILE *f = argc > 5 ? fopen(argv[5], "rb") : NULL;
    int count = 60;
    if (f) {
        fseek(f, 0, SEEK_END);
        count = ftell(f) / size;
        rewind(f);
    }
    /* X11 has no images with more than 32767 rows. */
    if (count > 32000 / h) count = 32000 / h;
    if (count < 1) return 1;
    s.shmid = shmget(IPC_PRIVATE, size * count, IPC_CREAT | 0600);
    if (s.shmid < 0) return 1;
    s.shmaddr = shmat(s.shmid, 0, 0);
    s.readOnly = False;
    if (!XShmAttach(d, &s)) return 1;
    XSync(d, False);
    shmctl(s.shmid, IPC_RMID, 0);
    if (f) {
        if (fread(s.shmaddr, size, count, f) != (size_t)count) return 1;
        fclose(f);
    } else {
        uint32_t x = 1;
        for (int k = 0; k < count; k++) {
            uint32_t *p = (uint32_t *)(s.shmaddr + size * k);
            for (int j = 0; j < h; j++)
                for (int i = 0; i < w; i++) {
                    x = x * 1664525u + 1013904223u;
                    uint32_t v = ((i + j + k * 4) >> 2) & 127, n = x >> 29;
                    p[(size_t)j * w + i] = (v + n + 40) << 16 | ((255 - v) & 0xF8) << 8 | ((((i >> 3) ^ (j >> 3)) & 127) + 60);
                }
        }
    }
    Window win = XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, w, h, 0, 0, 0);
    XSetWindowAttributes a = {.override_redirect = True};
    XChangeWindowAttributes(d, win, CWOverrideRedirect, &a);
    XMapRaised(d, win);
    GC gc = XCreateGC(d, win, 0, NULL);
    XImage *im = XShmCreateImage(d, DefaultVisual(d, DefaultScreen(d)), DefaultDepth(d, DefaultScreen(d)), ZPixmap, s.shmaddr, &s, w, (unsigned)h * count);
    XSync(d, False);
    uint64_t total = (uint64_t)(rate * seconds), late2 = 0, late4 = 0, late8 = 0;
    uint64_t start = now() + 200000000ull;
    for (uint64_t n = 0; n < total; n++) {
        uint64_t due = start + (uint64_t)(n * 1e9 / rate);
        int k = n % (2 * count > 2 ? 2 * count - 2 : 1);
        if (k >= count) k = 2 * count - 2 - k;
        uint32_t *p = (uint32_t *)(s.shmaddr + size * k);
        number(p, w, 0, n);
        number(p, w, h - CELL, n);
        box(p, w, w - 128, 0, 128, 128, due % 1000000000ull < 100000000ull ? 0xFFFFFF : 0);
        struct timespec t = {due / 1000000000ull, due % 1000000000ull};
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
        XShmPutImage(d, win, gc, im, 0, h * k, 0, 0, w, h, False);
        XSync(d, False);
        uint64_t after = now() - due;
        late2 += after > 2000000;
        late4 += after > 4000000;
        late8 += after > 8000000;
    }
    printf("start %llu shown %llu late2 %llu late4 %llu late8 %llu\n", (unsigned long long)start, (unsigned long long)total,
           (unsigned long long)late2, (unsigned long long)late4, (unsigned long long)late8);
    return 0;
}
