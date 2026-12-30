// libwebp at its best for many pictures: every thread takes the next picture of a file of raw pictures, encodes it and
// writes its file. One process, no pipes, no other formats, the input mapped into memory.
//   gcc -O2 -I.../include opponent.c .../libwebp.a .../libsharpyuv.a -lpthread -lm -o opponent
//   opponent enc WxH rgb24|rgba|yuv420p THREADS KEY=VALUE,... IN.raw OUTDIR [COUNT]
//   opponent dec yuv|rgba|rgb THREADS OUT.raw|- IN.webp...     decodes; OUT.raw gets all pictures one after another
//   opponent list yuv|rgba OUTDIR < NAMES                      decodes each named file to OUTDIR/NAME.raw
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <webp/decode.h>
#include <webp/encode.h>

static int w, h, threads;
static size_t size;
static long count;
static const char *format, *out;
static uint8_t *in;
static atomic_long next, bytes;
static WebPConfig config;

static void die(const char *what) { fprintf(stderr, "opponent: %s\n", what); exit(1); }

static void *encode(void *unused) {
  (void)unused;
  for (;;) {
    long i = next++;
    if (i >= count) return NULL;
    uint8_t *px = in + (size_t)i * size;
    WebPPicture p;
    if (!WebPPictureInit(&p)) die("version");
    p.width = w;
    p.height = h;
    p.use_argb = config.lossless;
    if (!strcmp(format, "yuv420p")) {
      int cw = (w + 1) / 2, ch = (h + 1) / 2;
      p.y = px; p.u = px + (size_t)w * h; p.v = p.u + (size_t)cw * ch;
      p.y_stride = w; p.uv_stride = cw;
    } else if (!strcmp(format, "rgba") ? !WebPPictureImportRGBA(&p, px, w * 4) : !WebPPictureImportRGB(&p, px, w * 3)) die("import");
    WebPMemoryWriter m;
    WebPMemoryWriterInit(&m);
    p.writer = WebPMemoryWrite;
    p.custom_ptr = &m;
    if (!WebPEncode(&config, &p)) die("encode");
    char name[4096];
    snprintf(name, sizeof name, "%s/%05ld.webp", out, i + 1);
    int fd = open(name, O_CREAT | O_TRUNC | O_WRONLY, 0644);
    if (fd < 0 || write(fd, m.mem, m.size) != (ssize_t)m.size) die("write");
    close(fd);
    bytes += m.size;
    WebPMemoryWriterClear(&m);
    WebPPictureFree(&p);
  }
}

static uint8_t *map(const char *name, size_t *n) {
  int fd = open(name, O_RDONLY);
  struct stat s;
  if (fd < 0 || fstat(fd, &s)) die(name);
  *n = s.st_size;
  uint8_t *p = mmap(NULL, *n, PROT_READ, MAP_PRIVATE, fd, 0);
  if (p == MAP_FAILED) die("mmap");
  close(fd);
  return p;
}

static void set(char *s) {
  for (char *k = strtok(s, ","); k; k = strtok(NULL, ",")) {
    char *v = strchr(k, '=');
    if (!v) die("key=value");
    *v++ = 0;
    double x = atof(v);
#define K(name, field) else if (!strcmp(k, name)) config.field = x
    if (!strcmp(k, "z")) WebPConfigLosslessPreset(&config, (int)x);
    K("lossless", lossless); K("q", quality); K("m", method); K("segments", segments); K("sns", sns_strength); K("f", filter_strength);
    K("sharpness", filter_sharpness); K("strong", filter_type); K("mt", thread_level); K("partitions", partitions); K("pass", pass); K("exact", exact);
    else die(k);
  }
}

static char **names;
static const char *kind;
static int list;
static FILE *all;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static void *decode(void *unused) {
  (void)unused;
  for (;;) {
    long i = next++;
    if (i >= count) return NULL;
    size_t n;
    uint8_t *d = map(names[i], &n);
    WebPDecoderConfig c;
    if (!WebPInitDecoderConfig(&c)) die("version");
    if (WebPGetFeatures(d, n, &c.input) != VP8_STATUS_OK) { fprintf(stderr, "bad %s\n", names[i]); munmap(d, n); continue; }
    c.output.colorspace = !strcmp(kind, "yuv") ? (c.input.has_alpha ? MODE_YUVA : MODE_YUV) : !strcmp(kind, "rgb") ? MODE_RGB : MODE_RGBA;
    if (WebPDecode(d, n, &c) != VP8_STATUS_OK) { fprintf(stderr, "bad %s\n", names[i]); munmap(d, n); WebPFreeDecBuffer(&c.output); continue; }
    if (list || strcmp(out, "-")) {
      FILE *f = all;
      if (list) {
        char name[4096];
        const char *base = strrchr(names[i], '/');
        snprintf(name, sizeof name, "%s/%s.raw", out, base ? base + 1 : names[i]);
        f = fopen(name, "wb");
      } else pthread_mutex_lock(&lock);
      if (c.output.colorspace >= MODE_YUV) {
        WebPYUVABuffer *b = &c.output.u.YUVA;
        int cw = (c.output.width + 1) / 2, ch = (c.output.height + 1) / 2;
        for (int y = 0; y < c.output.height; y++) fwrite(b->y + (size_t)y * b->y_stride, 1, c.output.width, f);
        for (int y = 0; y < ch; y++) fwrite(b->u + (size_t)y * b->u_stride, 1, cw, f);
        for (int y = 0; y < ch; y++) fwrite(b->v + (size_t)y * b->v_stride, 1, cw, f);
        if (b->a) for (int y = 0; y < c.output.height; y++) fwrite(b->a + (size_t)y * b->a_stride, 1, c.output.width, f);
      } else {
        int px = c.output.colorspace == MODE_RGB ? 3 : 4;
        for (int y = 0; y < c.output.height; y++) fwrite(c.output.u.RGBA.rgba + (size_t)y * c.output.u.RGBA.stride, px, c.output.width, f);
      }
      if (list) fclose(f); else pthread_mutex_unlock(&lock);
    }
    WebPFreeDecBuffer(&c.output);
    munmap(d, n);
  }
}

static void run(void *(*f)(void *)) {
  pthread_t t[256];
  for (int i = 0; i < threads; i++) pthread_create(&t[i], NULL, f, NULL);
  for (int i = 0; i < threads; i++) pthread_join(t[i], NULL);
}

int main(int n, char **a) {
  if (n > 7 && !strcmp(a[1], "enc")) {
    if (sscanf(a[2], "%dx%d", &w, &h) != 2) die("size");
    format = a[3];
    threads = atoi(a[4]);
    if (!WebPConfigInit(&config)) die("version");
    set(a[5]);
    size_t total;
    in = map(a[6], &total);
    out = a[7];
    size = !strcmp(format, "yuv420p") ? (size_t)w * h + 2 * (size_t)((w + 1) / 2) * ((h + 1) / 2) : (size_t)w * h * (strcmp(format, "rgba") ? 3 : 4);
    count = total / size;
    if (n > 8 && atol(a[8]) < count) count = atol(a[8]);
    if (!WebPValidateConfig(&config)) die("config");
    run(encode);
    printf("%ld pictures %ld bytes\n", count, (long)bytes);
    return 0;
  }
  if (n > 5 && !strcmp(a[1], "dec")) {
    kind = a[2];
    threads = atoi(a[3]);
    out = a[4];
    names = a + 5;
    count = n - 5;
    if (strcmp(out, "-")) all = fopen(out, "wb");
    run(decode);
    if (all) fclose(all);
    return 0;
  }
  if (n == 4 && !strcmp(a[1], "list")) {
    kind = a[2];
    out = a[3];
    list = 1;
    threads = 4;
    static char line[4096];
    names = malloc(sizeof(char *) * 1000000);
    while (fgets(line, sizeof line, stdin) && count < 1000000) { line[strcspn(line, "\n")] = 0; names[count++] = strdup(line); }
    run(decode);
    return 0;
  }
  die("usage: see the source");
}
