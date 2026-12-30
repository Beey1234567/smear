/* The opponent at its best: libjpeg-turbo called through its public TurboJPEG interface, input mapped, one worker thread
   per processor, one handle and one buffer kept per worker. It uses the public interfaces, turbojpeg.h and jpeglib.h, only.

   turbo encode WIDTH HEIGHT yuv420p|rgb24 QUALITY SUBSAMPLING(420|422|444) THREADS OPTIMIZE(0|1) RAW OUTDIR
   turbo decode THREADS PIXELS(rgb|yuv|lines) FAST_UPSAMPLING(0|1) OUTDIR|- IN.jpg ...    ("-": decode, write nothing;
   lines: rows of RGB through the older interface, jpeglib.h, written 256 KB at a time, which is faster than whole pictures)

   cc -O3 -march=x86-64-v3 turbo.c -I.../include -L.../lib64 -l:libturbojpeg.a -lpthread -lm -o turbo */
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <turbojpeg.h>
#include <jpeglib.h>

static atomic_long next_job, failed;
static long jobs;
static const unsigned char *raw;
static size_t frame_bytes;
static int w, h, quality, samp, optimize, planar, fast, lines;
static char **files;
static const char *dir;

static void put(const char *name, const void *head, size_t hn, const void *p, size_t n)
{
    int fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0 || (hn && write(fd, head, hn) != (ssize_t)hn)) { perror(name); failed++; return; }
    while (n) {
        ssize_t k = write(fd, p, n);
        if (k <= 0) { perror(name); failed++; break; }
        p = (const char *)p + k; n -= (size_t)k;
    }
    close(fd);
}

static void *encoder(void *unused)
{
    tjhandle t = tj3Init(TJINIT_COMPRESS);
    size_t room = tj3JPEGBufSize(w, h, samp), n;
    unsigned char *out = tj3Alloc(room);
    char name[4096];
    long i;
    tj3Set(t, TJPARAM_QUALITY, quality); tj3Set(t, TJPARAM_SUBSAMP, samp);
    tj3Set(t, TJPARAM_OPTIMIZE, optimize); tj3Set(t, TJPARAM_NOREALLOC, 1);
    while ((i = next_job++) < jobs) {
        int r; n = room;
        if (planar) r = tj3CompressFromYUV8(t, raw + (size_t)i * frame_bytes, w, 1, h, &out, &n);
        else r = tj3Compress8(t, raw + (size_t)i * frame_bytes, w, 0, h, TJPF_RGB, &out, &n);
        if (r) { fprintf(stderr, "%s\n", tj3GetErrorStr(t)); failed++; continue; }
        snprintf(name, sizeof name, "%s/%05ld.jpg", dir, i + 1);
        put(name, 0, 0, out, n);
    }
    return unused;
}

static void *line_decoder(void *unused)
{
    enum { ROOM = 262144 };
    unsigned char *out = malloc(ROOM + 65536 * 3 * 16);
    char name[4096];
    long i;
    while ((i = next_job++) < jobs) {
        struct jpeg_decompress_struct c;
        struct jpeg_error_mgr e;
        struct stat s;
        int fd = open(files[i], O_RDONLY), to;
        if (fd < 0 || fstat(fd, &s)) { perror(files[i]); failed++; continue; }
        unsigned char *in = mmap(0, (size_t)s.st_size, PROT_READ, MAP_PRIVATE | MAP_POPULATE, fd, 0);
        close(fd);
        c.err = jpeg_std_error(&e);
        jpeg_create_decompress(&c);
        jpeg_mem_src(&c, in, (unsigned long)s.st_size);
        jpeg_read_header(&c, TRUE);
        c.out_color_space = JCS_RGB;
        c.do_fancy_upsampling = !fast;
        jpeg_start_decompress(&c);
        snprintf(name, sizeof name, "%s/%05ld.ppm", dir, i + 1);
        to = strcmp(dir, "-") ? open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644) : -1;
        size_t line = (size_t)c.output_width * 3, n = (size_t)sprintf((char *)out, "P6\n%u %u\n255\n", c.output_width, c.output_height);
        while (c.output_scanline < c.output_height) {
            JSAMPROW rows[16];
            for (int k = 0; k < 16; k++) rows[k] = out + n + (size_t)k * line;
            n += line * jpeg_read_scanlines(&c, rows, 16);
            if (n >= ROOM || c.output_scanline == c.output_height) { if (to >= 0 && write(to, out, n) != (ssize_t)n) { perror(name); failed++; } n = 0; }
        }
        jpeg_finish_decompress(&c);
        jpeg_destroy_decompress(&c);
        munmap(in, (size_t)s.st_size);
        if (to >= 0) close(to);
    }
    free(out);
    return unused;
}

static void *decoder(void *unused)
{
    tjhandle t = tj3Init(TJINIT_DECOMPRESS);
    unsigned char *out = 0;
    size_t room = 0;
    char name[4096], head[64];
    long i;
    tj3Set(t, TJPARAM_FASTUPSAMPLE, fast);
    while ((i = next_job++) < jobs) {
        int fd = open(files[i], O_RDONLY);
        struct stat s;
        if (fd < 0 || fstat(fd, &s)) { perror(files[i]); failed++; continue; }
        unsigned char *in = mmap(0, (size_t)s.st_size, PROT_READ, MAP_PRIVATE | MAP_POPULATE, fd, 0);
        close(fd);
        if (tj3DecompressHeader(t, in, (size_t)s.st_size)) { fprintf(stderr, "%s: %s\n", files[i], tj3GetErrorStr(t)); failed++; continue; }
        int pw = tj3Get(t, TJPARAM_JPEGWIDTH), ph = tj3Get(t, TJPARAM_JPEGHEIGHT);
        size_t n = planar ? tj3YUVBufSize(pw, 1, ph, tj3Get(t, TJPARAM_SUBSAMP)) : (size_t)pw * ph * 3;
        if (n > room) { free(out); out = malloc(room = n); }
        int r = planar ? tj3DecompressToYUV8(t, in, (size_t)s.st_size, out, 1) : tj3Decompress8(t, in, (size_t)s.st_size, out, 0, TJPF_RGB);
        if (r) fprintf(stderr, "%s: %s\n", files[i], tj3GetErrorStr(t));
        munmap(in, (size_t)s.st_size);
        if (strcmp(dir, "-")) {
            snprintf(name, sizeof name, "%s/%05ld.%s", dir, i + 1, planar ? "yuv" : "ppm");
            int hn = planar ? 0 : snprintf(head, sizeof head, "P6\n%d %d\n255\n", pw, ph);
            put(name, head, (size_t)hn, out, n);
        }
    }
    return unused;
}

int main(int c, char **v)
{
    pthread_t t[64];
    int n, enc = c > 1 && !strcmp(v[1], "encode");
    if (enc && c == 11) {
        w = atoi(v[2]); h = atoi(v[3]); planar = !strcmp(v[4], "yuv420p"); quality = atoi(v[5]);
        samp = !strcmp(v[6], "420") ? TJSAMP_420 : !strcmp(v[6], "422") ? TJSAMP_422 : TJSAMP_444;
        n = atoi(v[7]); optimize = atoi(v[8]); dir = v[10];
        int fd = open(v[9], O_RDONLY);
        struct stat s;
        if (fd < 0 || fstat(fd, &s)) { perror(v[9]); return 1; }
        raw = mmap(0, (size_t)s.st_size, PROT_READ, MAP_SHARED, fd, 0);
        frame_bytes = planar ? (size_t)w * h + 2 * (size_t)((w + 1) / 2) * ((h + 1) / 2) : (size_t)w * h * 3;
        jobs = (long)((size_t)s.st_size / frame_bytes);
    } else if (c > 6 && !strcmp(v[1], "decode")) {
        n = atoi(v[2]); planar = !strcmp(v[3], "yuv"); lines = !strcmp(v[3], "lines"); fast = atoi(v[4]); dir = v[5]; files = v + 6; jobs = c - 6;
    } else { fprintf(stderr, "see turbo.c\n"); return 2; }
    if (n > 64) n = 64;
    for (int i = 0; i < n; i++) pthread_create(&t[i], 0, enc ? encoder : lines ? line_decoder : decoder, 0);
    for (int i = 0; i < n; i++) pthread_join(t[i], 0);
    return failed != 0;
}
