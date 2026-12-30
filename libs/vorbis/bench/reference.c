/* Decodes an Ogg Vorbis file with the public functions of the installed libvorbisfile to 32 bit floating point, channels in the
   order of the stream: reference IN.ogg OUT.f32
   cc -O2 -o reference reference.c -lvorbisfile -lvorbis -logg
   The file is read as from a pipe. When libvorbisfile can go back and forth, it leaves out a first stream with a single page of sound.
   Prints for each stream its channels, rate and samples, and how many holes the library reported. */
#include <stdio.h>
#include <vorbis/vorbisfile.h>

int main(int argc, char **argv) {
    OggVorbis_File f;
    if (argc < 3) return 2;
    FILE *in = fopen(argv[1], "rb");
    if (!in) return 2;
    ov_callbacks calls = {(size_t (*)(void *, size_t, size_t, void *))fread, NULL, (int (*)(void *))fclose, NULL};
    int e = ov_open_callbacks(in, &f, NULL, 0, calls);
    if (e) { printf("refused %d\n", e); return 1; }
    FILE *out = fopen(argv[2], "wb");
    int section = 0, last = -1, holes = 0;
    long total = 0;
    static float line[4096 * 256];
    for (;;) {
        float **pcm;
        long n = ov_read_float(&f, &pcm, 4096, &section);
        if (n == 0) break;
        if (n < 0) { if (++holes > 100000) break; continue; }
        vorbis_info *v = ov_info(&f, section);
        if (section != last) {
            if (last >= 0) printf("samples %ld\n", total);
            printf("stream %d channels %d rate %ld ", section, v->channels, v->rate);
            total = 0;
            last = section;
        }
        for (long i = 0; i < n; i++) for (int c = 0; c < v->channels; c++) line[i * v->channels + c] = pcm[c][i];
        fwrite(line, 4 * v->channels, n, out);
        total += n;
    }
    printf("samples %ld\nholes %d\n", total, holes);
    fclose(out);
    ov_clear(&f);
    return 0;
}
