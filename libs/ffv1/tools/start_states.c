/* Makes the table START of tables.blood: start_states FILE_BITS_FORMAT.yuv ... (1920x1080, for example ducks_8_420.yuv)

   Every frame is cut into 4x4 slices and modelled as the encoder does it, with all states starting at 128. The states
   that a slice ends with are averaged by the sum of the three levels of their context, over luma and chroma, first
   within a file and then over the files. States that were used less than 20 times in a slice do not count.
   Build: clang -O2 start_states.c -o start_states */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { W = 1920, H = 1080, GRID = 4, CONTEXTS = 666, TOP = 250 };
static const int STEPS[16] = {12, 12, 11, 10, 9, 8, 8, 7, 6, 5, 4, 4, 3, 2, 1, 1};
static uint8_t state[2][CONTEXTS][32], used[2][CONTEXTS][32];
static double sum[2][16][32], count[2][16][32];

static int level(int d) {
    int a = abs((int8_t)d), n = (a >= 1) + (a >= 2) + (a >= 5) + (a >= 12) + (a >= 35);
    return (int8_t)d < 0 ? -n : n;
}
static int up(int s) { int n = s + STEPS[s >> 4]; return n > TOP ? TOP : n; }
static int median(int a, int b, int c) {
    int lo = a < b ? a : b, hi = a < b ? b : a;
    return c < lo ? lo : c > hi ? hi : c;
}
static void bin(int p, int c, int k, int one) {
    uint8_t *s = &state[p][c][k];
    *s = one ? up(*s) : 256 - up(256 - *s);
    if (used[p][c][k] < 250) used[p][c][k]++;
}
static void sample(int p, int c, int v) {
    bin(p, c, 0, v == 0);
    if (!v) return;
    int a = abs(v), e = 31 - __builtin_clz(a);
    for (int i = 0; i < e; i++) bin(p, c, 1 + (i > 9 ? 9 : i), 1);
    bin(p, c, 1 + (e > 9 ? 9 : e), 0);
    for (int i = e - 1; i >= 0; i--) bin(p, c, 22 + (i > 9 ? 9 : i), a >> i & 1);
    bin(p, c, 11 + (e > 10 ? 10 : e), v < 0);
}
static void plane(const uint8_t *px, int p, int bits, int stride, int w, int h) {
    static int rows[2][W + 2];
    int *cur = rows[0], *top = rows[1];
    memset(rows, 0, sizeof rows);
    for (int y = 0; y < h; y++) {
        int *t = cur; cur = top; top = t;
        cur[0] = top[1];
        for (int x = 0; x < w; x++) cur[x + 1] = bits > 8 ? ((const uint16_t *)px)[y * stride + x] : px[y * stride + x];
        top[w + 1] = top[w];
        for (int x = 1; x <= w; x++) {
            int l = cur[x - 1], tl = top[x - 1], u = top[x], tr = top[x + 1];
            int c = level(l - tl) + 11 * (level(tl - u) + 11 * level(u - tr));
            int v = (int)((unsigned)(cur[x] - median(l, u, l + u - tl)) << (32 - bits)) >> (32 - bits);
            sample(p, abs(c), c < 0 ? -v : v);
        }
    }
}
int main(int argc, char **argv) {
    static int class[CONTEXTS];
    for (int a = -5; a <= 5; a++) for (int b = -5; b <= 5; b++) for (int c = -5; c <= 5; c++) class[abs(a + 11 * (b + 11 * c))] = abs(a) + abs(b) + abs(c);
    for (int f = 1; f < argc; f++) {
        static double s[2][16][32], n[2][16][32];
        int bits = strstr(argv[f], "_10_") ? 10 : 8, z = bits > 8 ? 2 : 1, sx = !strstr(argv[f], "_444"), sy = strstr(argv[f], "_420") != 0;
        int cw = W >> sx, ch = H >> sy;
        size_t size = (size_t)z * (W * H + 2 * cw * ch);
        uint8_t *px = malloc(size);
        FILE *in = fopen(argv[f], "rb");
        if (!in || !px) { perror(argv[f]); return 1; }
        memset(s, 0, sizeof s); memset(n, 0, sizeof n);
        while (fread(px, 1, size, in) == size)
            for (int i = 0; i < GRID * GRID; i++) {
                int x0 = i % GRID * W / GRID, x1 = (i % GRID + 1) * W / GRID, y0 = i / GRID * H / GRID, y1 = (i / GRID + 1) * H / GRID;
                memset(state, 128, sizeof state); memset(used, 0, sizeof used);
                plane(px + z * (y0 * W + x0), 0, bits, W, x1 - x0, y1 - y0);
                for (int p = 0; p < 2; p++) plane(px + z * ((size_t)W * H + p * cw * ch + (y0 >> sy) * cw + (x0 >> sx)), 1, bits, cw, (x1 >> sx) - (x0 >> sx), (y1 >> sy) - (y0 >> sy));
                for (int p = 0; p < 2; p++) for (int c = 0; c < CONTEXTS; c++) for (int k = 0; k < 32; k++) if (used[p][c][k] >= 20) {
                    s[p][class[c]][k] += state[p][c][k];
                    n[p][class[c]][k]++;
                }
            }
        fclose(in); free(px);
        for (int p = 0; p < 2; p++) for (int a = 0; a < 16; a++) for (int k = 0; k < 32; k++) {
            sum[p][a][k] += s[p][a][k] / (n[p][a][k] + 1);
            count[p][a][k] += n[p][a][k] / (n[p][a][k] + 1);
        }
    }
    for (int a = 0; a < 16; a++) {
        for (int k = 0; k < 32; k++) {
            double c = count[0][a][k] + count[1][a][k];
            int v = c > 0 ? (int)((sum[0][a][k] + sum[1][a][k]) / c + 0.5) : 128;
            printf("%d%s", v < 256 - TOP ? 256 - TOP : v > TOP ? TOP : v, k < 31 ? ", " : ",\n");
        }
    }
}
