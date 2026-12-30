// Checks the claims of the npm package blood-use-gpu 0.3.0 on this machine.
// Its Metal file is linked as it is; its C fallback is compiled a second time with
// the prefix cpu_ (see use-gpu-bench.sh) and serves as reference and as CPU rival,
// on one thread and on all cores.
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

typedef uint64_t (*fn)(const uint8_t *, uint64_t);
#define DECL(n) uint64_t blood_gpu_##n(const uint8_t *, uint64_t); uint64_t cpu_gpu_##n(const uint8_t *, uint64_t);
DECL(json_count_objects) DECL(bjq_select_add) DECL(bawk_tsv_sum_cents) DECL(bgrep_count)
DECL(float_parse_xor) DECL(blake3_hash64) DECL(dma_load_file_bytes)
uint64_t blood_gpu_available(void);
uint64_t blood_gpu_soa_filter_count(const uint8_t *, uint64_t, uint64_t, uint64_t);
uint64_t cpu_gpu_soa_filter_count(const uint8_t *, uint64_t, uint64_t, uint64_t);
static uint64_t soa_gpu(const uint8_t *b, uint64_t n) { return blood_gpu_soa_filter_count(b, n, n / 4, 3); }
static uint64_t soa_cpu(const uint8_t *b, uint64_t n) { return cpu_gpu_soa_filter_count(b, n, n / 4, 3); }

static double now(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW) / 1e6; }
static uint64_t seed = 88172645463325252ull;
static uint64_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }

typedef struct { fn f; const uint8_t *b; uint64_t n, r; } part;
static void *work(void *p) { part *w = p; w->r = w->n ? w->f(w->b, w->n) : 0; return NULL; }

// cuts after the byte `cut`, or every 4 bytes when cut is 0
static uint64_t parallel(fn f, const uint8_t *b, uint64_t n, int cut, int xor) {
    int t = (int)sysconf(_SC_NPROCESSORS_ONLN);
    pthread_t th[64]; part w[64];
    uint64_t at = 0;
    for (int i = 0; i < t; i++) {
        uint64_t end = i == t - 1 ? n : n / (uint64_t)t * (uint64_t)(i + 1) / 4 * 4;
        if (cut) while (end > at && end < n && b[end - 1] != cut) end++;
        w[i] = (part){f, b + at, end - at, 0};
        at = end;
        pthread_create(&th[i], NULL, work, &w[i]);
    }
    uint64_t r = 0;
    for (int i = 0; i < t; i++) { pthread_join(th[i], NULL); r = xor ? r ^ w[i].r : r + w[i].r; }
    return r;
}

static int cmp(const void *a, const void *b) { double d = *(double *)a - *(double *)b; return d < 0 ? -1 : d > 0; }
#define MEDIAN(ms, res, call) do { double v[9]; for (int k = 0; k < 9; k++) { double t = now(); res = call; v[k] = now() - t; } qsort(v, 9, 8, cmp); ms = v[4]; } while (0)

static void row(const char *name, fn gpu, fn cpu, uint8_t *b, uint64_t n, int cut, int xor, int split) {
    uint64_t g0, g1, c1, cn = 0;
    double tg0, tg1, tc1, tcn = 0;
    uint8_t *odd = malloc(n + 64);          // like a Blood Vec: not page aligned, so Metal copies
    uint8_t *o = odd + 32;
    memcpy(o, b, n);
    MEDIAN(tg0, g0, gpu(o, n));
    uint64_t pages = n / 16384 * 16384;     // whole pages only: the zero-copy case
    MEDIAN(tg1, g1, gpu(b, pages));
    MEDIAN(tc1, c1, cpu(o, n));
    if (split) MEDIAN(tcn, cn, parallel(cpu, o, n, cut, xor));
    uint64_t want1 = cpu(b, pages);
    printf("%-8s %4llu MB | GPU copy %7.2f ms, no copy %7.2f ms | CPU 1 thread %7.2f ms, all cores %7.2f ms | equal: %s %s%s\n",
           name, n / 1000000, tg0, tg1, tc1, tcn, g0 == c1 ? "yes" : "NO", g1 == want1 ? "yes" : "NO",
           split && cn != c1 ? " (threads differ!)" : "");
    free(odd);
}

int main(int argc, char **argv) {
    double t = now();
    uint64_t ready = blood_gpu_available();
    printf("backend %llu, start-up %.1f ms\n", ready, now() - t);
    if (argc > 1) return 0;
    uint64_t cap = 520000000;
    uint8_t *b = mmap(NULL, cap, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
    char *p = (char *)b, *start = p;
    p += sprintf(p, "[");
    for (int i = 0; i < 1000000; i++)
        p += sprintf(p, "{\"id\":%d,\"name\":\"user%d\",\"active\":%s,\"score\":%d,\"tag\":\"t%d\"},", i, i, i % 5 ? "false" : "true", i % 10000, i % 100);
    p[-1] = ']';
    row("json", blood_gpu_json_count_objects, cpu_gpu_json_count_objects, b, (uint64_t)(p - start), '}', 0, 1);
    row("bjq", blood_gpu_bjq_select_add, cpu_gpu_bjq_select_add, b, (uint64_t)(p - start), '}', 0, 1);
    p = start;
    for (int i = 0; i < 5000000; i++) p += sprintf(p, "%d\tname%d\tx\t%d.%02d\tend\n", i, i, (int)(rnd() % 1000), (int)(rnd() % 100));
    row("bawk", blood_gpu_bawk_tsv_sum_cents, cpu_gpu_bawk_tsv_sum_cents, b, (uint64_t)(p - start), '\n', 0, 1);
    p = start;
    while (p - start < 500000000)
        p += sprintf(p, "2026-12-28T12:00:%02d %s service=%d path=/api/v1/item/%d %s\n", (int)(rnd() % 60), rnd() % 20 ? "INFO" : "ERROR", (int)(rnd() % 50), (int)(rnd() % 100000), rnd() % 4 ? "done" : "timeout_after_upstream");
    row("bgrep", blood_gpu_bgrep_count, cpu_gpu_bgrep_count, b, (uint64_t)(p - start), '\n', 0, 1);
    p = start;
    for (int i = 0; i < 20000000; i++) p += sprintf(p, "%s%d.%06d\n", rnd() % 2 ? "-" : "", (int)(rnd() % 1000), (int)(rnd() % 1000000));
    row("floats", blood_gpu_float_parse_xor, cpu_gpu_float_parse_xor, b, (uint64_t)(p - start), '\n', 1, 1);
    // same function, input its fixed nine-digit parser was not made for
    p = start;
    for (int i = 0; i < 1000000; i++) p += sprintf(p, "%d.%012llu\n", (int)(rnd() % 1000), rnd() % 1000000000000ull);
    row("floats12", blood_gpu_float_parse_xor, cpu_gpu_float_parse_xor, b, (uint64_t)(p - start), '\n', 1, 1);
    for (uint64_t i = 0; i < 40960000; i += 8) { uint64_t v = rnd(); memcpy(b + i, &v, 8); }
    row("blake3", blood_gpu_blake3_hash64, cpu_gpu_blake3_hash64, b, 40960000, 0, 0, 0);
    row("soa", soa_gpu, soa_cpu, b, 40960000, 0, 0, 1);

    const char *dir = getenv("BENCH_DIR");
    char file[4096];
    snprintf(file, sizeof file, "%s/dma.bin", dir ? dir : ".");
    FILE *f = fopen(file, "wb");
    fwrite(b, 1, 256000000, f);
    fclose(f);
    double tg, tc; uint64_t rg, rc;
    MEDIAN(tg, rg, blood_gpu_dma_load_file_bytes((const uint8_t *)file, strlen(file)));
    MEDIAN(tc, rc, cpu_gpu_dma_load_file_bytes((const uint8_t *)file, strlen(file)));
    printf("load     256 MB | MTLIO %.2f ms | fread %.2f ms (file cached by the system) | equal: %s\n", tg, tc, rg == rc ? "yes" : "NO");
    unlink(file);
    return 0;
}
