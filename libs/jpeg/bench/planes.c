/* The samples of every component of JPEG files as libjpeg-turbo decodes them with its accurate transform, before enlarging and colour
   conversion, cut to the size that each component has. This is what "bbjpeg decode --format planes" writes. With "compare" the second file of each
   pair is such a file, and the largest difference is printed. It uses the public interface, jpeglib.h, only.

   planes compare A.jpg A.yuv [B.jpg B.yuv ...]     prints: name, largest difference, samples that differ, warnings of libjpeg
   cc -O2 planes.c -I.../include -L.../lib64 -l:libjpeg.a -o planes */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <jpeglib.h>

struct errors { struct jpeg_error_mgr m; jmp_buf back; };
static void stop(j_common_ptr c) { (*c->err->output_message)(c); longjmp(((struct errors *)c->err)->back, 1); }
static void quiet(j_common_ptr c) { (void)c; }

static int one(const char *name, const char *mine)
{
    struct jpeg_decompress_struct c;
    struct errors e;
    FILE *f = fopen(name, "rb"), *g = fopen(mine, "rb");
    unsigned char *own = 0;
    long have = -1, differ = 0;
    int most = 0;
    if (!f) { perror(name); return 1; }
    if (g) { fseek(g, 0, SEEK_END); have = ftell(g); rewind(g); own = malloc((size_t)have + 1); if (fread(own, 1, (size_t)have, g) != (size_t)have) have = -1; fclose(g); }
    c.err = jpeg_std_error(&e.m);
    e.m.error_exit = stop;
    e.m.output_message = quiet;
    if (setjmp(e.back)) { printf("%s\tlibjpeg refuses\t%s\n", name, have >= 0 ? "read" : "refused"); jpeg_destroy_decompress(&c); fclose(f); free(own); return 0; }
    jpeg_create_decompress(&c);
    jpeg_stdio_src(&c, f);
    jpeg_read_header(&c, TRUE);
    c.raw_data_out = TRUE;
    c.dct_method = JDCT_ISLOW;
    c.do_block_smoothing = FALSE;
    c.out_color_space = c.jpeg_color_space;
    jpeg_start_decompress(&c);
    JSAMPARRAY rows[4];
    unsigned char *all[4], *base[4];
    long total = 0;
    int lines = c.max_v_samp_factor * DCTSIZE;
    for (int i = 0; i < c.num_components; i++) {
        jpeg_component_info *p = &c.comp_info[i];
        int stride = (int)p->width_in_blocks * DCTSIZE + 4 * DCTSIZE, h = p->v_samp_factor * DCTSIZE;
        all[i] = malloc((size_t)stride * h);
        rows[i] = malloc(sizeof(JSAMPROW) * (size_t)h);
        for (int y = 0; y < h; y++) rows[i][y] = all[i] + y * stride;
        base[i] = own + total;
        total += (long)p->downsampled_width * p->downsampled_height;
    }
    if (have >= 0 && have != total) { printf("%s\twrong size %ld instead of %ld\n", name, have, total); have = -1; }
    int row = 0;
    while (c.output_scanline < c.output_height) {
        jpeg_read_raw_data(&c, rows, (JDIMENSION)lines);
        for (int i = 0; have >= 0 && i < c.num_components; i++) {
            jpeg_component_info *p = &c.comp_info[i];
            int h = p->v_samp_factor * DCTSIZE, w = (int)p->downsampled_width;
            for (int y = 0; y < h && row * h + y < (int)p->downsampled_height; y++) {
                unsigned char *a = rows[i][y], *b = base[i] + (long)(row * h + y) * w;
                for (int x = 0; x < w; x++) { int d = abs(a[x] - b[x]); differ += d != 0; if (d > most) most = d; }
            }
        }
        row++;
    }
    long warnings = e.m.num_warnings;
    jpeg_finish_decompress(&c);
    if (have < 0) printf("%s\tnot read by the other side, libjpeg has %ld warnings\n", name, warnings);
    else printf("%s\t%d\t%.6f\t%ld\n", name, most, (double)differ / (double)total, warnings);
    for (int i = 0; i < c.num_components; i++) { free(all[i]); free(rows[i]); }
    jpeg_destroy_decompress(&c);
    fclose(f);
    free(own);
    return 0;
}

int main(int n, char **v)
{
    if (n < 4 || strcmp(v[1], "compare")) { fprintf(stderr, "planes compare A.jpg A.yuv ...\n"); return 2; }
    for (int i = 2; i + 1 < n; i += 2) one(v[i], v[i + 1]);
    return 0;
}
