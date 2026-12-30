# WebP images in Blood: `bbwebp`

28 December 2026. Blood v0.0.25, libwebp 1.6.0, ffmpeg 6.1.1 with libwebp 1.3.2 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/webp/` reads and writes WebP in plain Blood: lossy, lossless, with transparency, animated; one picture, many, or the frames of a video, on all cores. It is written from RFC 9649 and RFC 6386.

1. **All marks are met by the median. One clip of ten misses one of them.**
2. Lossless files of 1080p frames are written 4.95 times as fast as with the fastest setting of libwebp (3.9 to 5.4), and are 12 to 27 % smaller on nine clips of ten. The mark was 2.
3. Lossy files of the same likeness (SSIM) are written 2.4 times as fast (1.7 to 2.7), and are 1 to 26 % smaller. The mark was 2.
4. **The miss:** the test pattern with strong noise reaches 1.7 with lossy files. Its lossless files are 2 % larger.
5. `--level small` gives lossy files of the size of libwebp's `-m 4`, its default, in about a sixth of the time.
6. Reading is right: 548 files of libwebp and its test collection give the same samples as libwebp in all still pictures; animations differ by at most 1 from rounding.
7. Reading speed had no mark. Lossless files take about as long as with libwebp (0.93 to 1.15 times its speed); **lossy files are read more slowly**, at 0.60 to 0.85 times the speed of libwebp.
8. The files are the same, byte for byte, with 1, 2, 3 and 4 threads and through a pipe.
9. One hour of damaged input: 47.4 million damaged files and 1.7 million random pictures, no crash, no hang, no memory fault.
10. The [test material](#test-material) section distinguishes the original public test files from the later inputs.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Reading: the public WebP test files and 300 own files, against libwebp | equal in every sample (lossy: before colour conversion) | any left wrong | 131 public and 405 own still pictures equal, 12 own animations within 1 | pass |
| Lossless frames, 1080p, 4 cores, median, against the fastest setting whose files are at most 5 % smaller | 2 times faster | below 1.2 | 4.95 (3.95 to 5.40) | pass |
| Lossy frames at equal SSIM and files at most 10 % larger, the same | 2 times faster | below 1.2 | 2.37 (1.70 to 2.71); files 1 to 26 % smaller | pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal after repair | equal in 600 settings and all random pictures | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none, see [below](#damaged-and-hostile-input) | pass |

Six clips were used for tuning, four (`steel2`, `bunny2`, `sintel`, `desk`) only for the end result. The medians of the six are 4.57 and 2.42, of the four 5.20 and 2.37. The four had been timed in an [earlier round](#the-opponent) before the last change to `fast`; that change was decided on the six alone.

## Use

```
bbwebp encode --size WxH --format rgb24|rgba|yuv420p [--lossless | --quality Q] [--level fast|small] RAW|- -o DIR/%05d.webp
bbwebp encode --size WxH --format rgb24 --fps 25 [--loop N] RAW|- -o OUT.webp
bbwebp decode IN.webp ... [--format rgb24|rgba|yuv420p] -o DIR|OUT.pam|DIR/%05d.pam|-
```

`bbwebp` without arguments lists all options. A video goes in through ffmpeg:

```
ffmpeg -v error -i IN.mp4 -f rawvideo -pix_fmt rgb24 - | bbwebp encode --size 1920x1080 --format rgb24 --quality 75 - -o DIR/%05d.webp
```

- `--quality` was fitted so that a number gives about the likeness that it gives with libwebp.
- `yuv420p` has to be in ITU-R BT.601 with luma from 16 to 235, which is what a WebP file holds. HD video is mostly BT.709: ask ffmpeg for `rgb24`, or let it convert.
- With `--fps` the pictures become one animation. Only the smallest rectangle around what has changed is written, and a picture that is like the one before only makes that one last longer.
- `decode` writes PAM, with alpha only where something is transparent. Animations are put together on a clear canvas.

## Colour graphics in smear

The ffmpeg-compatible program uses `Level.Graphics` for one unscaled 8-bit RGB PNG at the default lossy quality. This does not change the `bbwebp` command's presets. A 4×4 sample grid in each full 16×16 block estimates whether the input is a graphic. At least 256 blocks are needed, half must be flat and at least 1 in 32 must show four distinct colours at two bits per channel. The rule can misclassify mixed content. With ffmpeg installed, the default delegates unmeasured inputs including ordinary photos and explicit `-q:v`. If the installed ffmpeg lacks the libwebp build flag, it also receives the graphics command. Without ffmpeg on PATH or a named replacement, smear uses its native encoders for supported inputs, including those outside the measured profile. `SMEAR_USE=ours` requests these encoders even with ffmpeg installed.

The profile uses one quantiser across edges and flat regions. It evaluates all four whole-block predictors for luma and chroma after quantisation unless a prediction was exact. At a detailed edge, 4×4 prediction can win instead. The encoder omits the segment map and counts tokens across all rows because sparse graphics can vary sharply from row to row.

On arm64 macOS with Blood v0.0.25 and ffmpeg 9.0.2 built with libwebp, case 43 used a generated 1280×720 `photo.png`. The name is historical. It is a synthetic graphic. Both outputs decoded to a single 1280×720 YUV 4:2:0 frame.

| Encoder | Median ms | Bytes | SSIM |
|---|---:|---:|---:|
| ffmpeg | 56.84 | 26,260 | 0.996997 |
| smear, installed ffmpeg available | 17.82 | 26,706 | 0.997673 |

This is 3.19× faster for 1.7% more bytes. PSNR improved by 1.42 dB in luma, 0.64 dB in YUV and 0.48 dB in RGB. With an empty PATH, smear produced identical bytes in 11.97 ms (six runs). The installed comparison used one warmup each and ten alternating timed runs per program. Decoding and comparisons against the PNG ran separately.

The ten generated graphics in `webp_quality.py` include resized and rotated patterns, grids, fractals and noise within flat frames. The installed comparison took four timed runs per program on each. Speedups ranged from 1.91× to 3.75×. Sizes ranged from 1.5% smaller to 8.4% larger. All ten improved in luma PSNR (0.46 to 2.00 dB), YUV PSNR (0.41 to 1.32 dB) and SSIM (0.00019 to 0.00234). RGB PSNR ranged from −0.02 to +1.07 dB. This is a regression set used during development. Other inputs can lose quality. Separate full-frame noise, gradient, bars, fractal and grid examples all took the fallback path.

```sh
python3 dropin/tools/webp_quality.py build/smear media/photo.png
python3 dropin/tools/compat_check.py build/smear media webp.json --cases 43 --installed --runs 10
```

## Writing

ms for each picture, median (lowest to highest) of ten runs of 60 pictures. The ratio is the median of the other side divided by that of `bbwebp`. In pairs, `bbwebp` comes first: processor time in ms for each picture, peak memory in MB, KB for each picture. **The memory counts the input file** (up to 373 MB), which both programs map; through a pipe `bbwebp` stays below 60 MB with 1080p and 4 threads.

### Lossless, 4 threads

| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |
|---|---|---|---|---|---|---|---|---|
| pattern | 2.30 (2.21 to 3.14) | 10.28 (10.01 to 13.68) | 4.46 | 8.1, 38.9 | 407, 468 | 222, 303 (-27 %) | exact | `lossless=1,m=0,q=0` |
| fractal | 5.82 (5.15 to 6.96) | 26.26 (23.82 to 29.13) | 4.51 | 21.9, 102.1 | 421, 480 | 968, 1102 (-12 %) | exact | `z=0` |
| noise | 7.98 (7.01 to 9.01) | 31.52 (29.52 to 37.39) | 3.95 | 29.9, 120.1 | 454, 525 | 4220, 4155 (+2 %) | exact | `z=0` |
| screen | 3.45 (3.16 to 3.84) | 16.01 (14.25 to 17.24) | 4.64 | 12.6, 61.6 | 412, 469 | 372, 425 (-12 %) | exact | `lossless=1,m=0,q=0,mt=1` |
| steel | 5.26 (4.66 to 6.27) | 27.20 (23.51 to 31.01) | 5.17 | 19.4, 103.9 | 305, 351 | 702, 890 (-21 %) | exact | `lossless=1,m=0,q=0` |
| bunny | 5.02 (4.85 to 6.28) | 25.74 (25.37 to 29.79) | 5.12 | 18.4, 99.4 | 391, 450 | 709, 917 (-23 %) | exact | `lossless=1,m=0,q=0` |
| steel2 | 4.40 (4.23 to 4.75) | 23.77 (22.62 to 24.68) | 5.40 | 16.5, 91.1 | 313, 366 | 735, 927 (-21 %) | exact | `lossless=1,m=0,q=0` |
| bunny2 | 5.17 (4.84 to 6.76) | 26.13 (25.65 to 28.32) | 5.06 | 19.2, 100.4 | 423, 484 | 957, 1212 (-21 %) | exact | `z=0` |
| sintel | 4.22 (4.04 to 5.08) | 22.55 (21.02 to 25.95) | 5.34 | 15.7, 84.0 | 325, 383 | 708, 826 (-14 %) | exact | `z=0` |
| desk | 3.16 (3.07 to 3.79) | 15.32 (14.76 to 16.82) | 4.85 | 11.5, 58.8 | 413, 485 | 506, 677 (-25 %) | exact | `z=0` |
| median | | | **4.95** | | | | | |

### Lossy, 4 threads, quality 75

| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |
|---|---|---|---|---|---|---|---|---|
| pattern | 1.97 (1.87 to 2.29) | 5.34 (5.09 to 5.58) | 2.71 | 7.1, 20.3 | 191, 182 | 52, 64 (-19 %) | 0.9975, 0.9976 | `m=0` q 75.22 |
| fractal | 3.12 (2.96 to 3.57) | 8.26 (7.75 to 8.87) | 2.65 | 11.7, 31.3 | 203, 183 | 117, 159 (-26 %) | 0.9902, 0.9903 | `m=0,f=0` q 81.44 |
| noise | 11.61 (10.17 to 13.02) | 19.70 (18.37 to 21.14) | 1.70 | 44.4, 75.6 | 267, 188 | 576, 582 (-1 %) | 0.9259, 0.9260 | `m=0,sns=0` q 56.64 |
| screen | 4.10 (3.79 to 4.51) | 9.60 (8.17 to 10.07) | 2.34 | 15.1, 36.7 | 200, 183 | 140, 142 (-1 %) | 0.9960, 0.9960 | `m=0` q 58.33 |
| steel | 2.37 (2.13 to 2.90) | 5.29 (4.90 to 6.66) | 2.23 | 8.7, 20.3 | 149, 132 | 69, 88 (-22 %) | 0.9793, 0.9796 | `m=0,segments=1` q 68.98 |
| bunny | 2.51 (2.36 to 2.70) | 6.26 (5.96 to 6.60) | 2.49 | 9.1, 23.9 | 187, 168 | 71, 92 (-23 %) | 0.9844, 0.9847 | `m=0` q 78.34 |
| steel2 | 2.12 (2.00 to 2.39) | 4.96 (4.60 to 5.53) | 2.34 | 7.9, 18.8 | 145, 136 | 64, 77 (-17 %) | 0.9800, 0.9797 | `m=0,segments=1` q 71.01 |
| bunny2 | 2.92 (2.88 to 3.15) | 7.02 (6.82 to 7.26) | 2.41 | 10.9, 26.7 | 201, 183 | 104, 139 (-26 %) | 0.9798, 0.9803 | `m=0,segments=1` q 67.06 |
| sintel | 1.69 (1.67 to 1.87) | 4.20 (4.11 to 5.31) | 2.48 | 6.2, 15.9 | 158, 138 | 40, 47 (-15 %) | 0.9814, 0.9815 | `m=0,partitions=3` q 75.7 |
| desk | 3.40 (3.28 to 3.45) | 7.87 (7.69 to 8.24) | 2.32 | 12.7, 29.8 | 202, 182 | 154, 172 (-11 %) | 0.9902, 0.9903 | `m=0` q 66.99 |
| median | | | **2.37** | | | | | |

### Lossy with `--level small`, 4 threads

| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |
|---|---|---|---|---|---|---|---|---|
| pattern | 2.57 (2.52 to 2.85) | 5.17 (4.98 to 5.44) | 2.01 | 9.5, 19.8 | 193, 182 | 49, 64 (-24 %) | 0.9976, 0.9976 | `m=0` q 75.38 |
| fractal | 4.98 (4.52 to 5.63) | 8.06 (7.56 to 9.92) | 1.62 | 17.9, 30.6 | 203, 183 | 110, 145 (-24 %) | 0.9903, 0.9904 | `m=0` q 77.54 |
| noise | 20.47 (18.71 to 22.36) | 20.64 (19.61 to 22.81) | 1.01 | 78.5, 79.2 | 267, 188 | 572, 590 (-3 %) | 0.9256, 0.9261 | `m=0` q 57.3 |
| screen | 6.32 (5.91 to 7.27) | 8.83 (8.22 to 9.96) | 1.40 | 24.2, 33.3 | 200, 183 | 115, 144 (-20 %) | 0.9965, 0.9966 | `m=0` q 61.22 |
| steel | 5.42 (5.17 to 5.96) | 5.62 (5.19 to 6.85) | 1.04 | 20.8, 21.5 | 141, 132 | 58, 87 (-33 %) | 0.9795, 0.9796 | `m=0` q 76.78 |
| bunny | 5.91 (5.42 to 6.64) | 6.85 (6.59 to 7.55) | 1.16 | 22.4, 26.1 | 178, 168 | 58, 103 (-43 %) | 0.9844, 0.9845 | `m=0,f=0` q 81.04 |
| steel2 | 4.97 (4.76 to 5.83) | 5.45 (5.29 to 6.81) | 1.10 | 18.1, 20.6 | 144, 136 | 51, 81 (-37 %) | 0.9802, 0.9806 | `m=0` q 78.06 |
| bunny2 | 6.83 (6.72 to 7.76) | 7.42 (7.14 to 8.19) | 1.09 | 26.0, 28.1 | 200, 183 | 89, 128 (-30 %) | 0.9798, 0.9800 | `m=0` q 75.48 |
| sintel | 3.37 (3.28 to 3.94) | 4.32 (4.16 to 5.17) | 1.28 | 12.5, 16.2 | 150, 139 | 34, 48 (-30 %) | 0.9815, 0.9815 | `m=0` q 76.76 |
| desk | 6.26 (6.09 to 7.08) | 8.04 (7.63 to 9.52) | 1.28 | 23.7, 30.4 | 200, 182 | 129, 177 (-27 %) | 0.9909, 0.9909 | `m=0` q 70.26 |
| median | | | **1.22** | | | | | |

The other side here is again the fastest setting that is allowed, which writes much larger files. Against settings that aim at small files (fewer runs: the best of two):

| Setting of libwebp | its time / that of `small` | size of `small` / its size |
|---|---|---|
| `-m 2` | 2.3 (1.8 to 3.4) | 0.90 (0.80 to 0.99) |
| `-m 4`, the default | 5.7 (3.6 to 9.0) | 0.98 (0.93 to 1.05) |

### One thread

| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |
|---|---|---|---|---|---|---|---|---|
| pattern | 7.40 (7.08 to 8.07) | 39.13 (37.89 to 40.97) | 5.29 | 7.4, 39.1 | 134, 150 | 219, 307 (-29 %) | exact | `lossless=1,m=0,q=0` |
| fractal | 18.19 (17.00 to 19.74) | 89.28 (86.15 to 92.97) | 4.91 | 18.2, 89.2 | 137, 154 | 825, 950 (-13 %) | exact | `z=0` |
| noise | 22.93 (22.46 to 24.96) | 105.48 (101.90 to 108.68) | 4.60 | 22.9, 105.4 | 145, 166 | 4228, 4163 (+2 %) | exact | `z=0` |
| screen | 10.50 (9.78 to 11.35) | 50.17 (48.86 to 52.56) | 4.78 | 10.5, 50.1 | 135, 150 | 379, 434 (-13 %) | exact | `lossless=1,m=0,q=0,mt=1` |
| steel | 15.52 (15.09 to 16.20) | 87.86 (85.78 to 92.72) | 5.66 | 15.5, 87.8 | 102, 118 | 702, 878 (-20 %) | exact | `lossless=1,m=0,q=0` |
| bunny | 18.10 (17.61 to 18.79) | 104.09 (100.60 to 108.49) | 5.75 | 18.1, 104.1 | 136, 152 | 674, 881 (-23 %) | exact | `lossless=1,m=0,q=0` |
| steel2 | 15.88 (15.38 to 16.59) | 89.85 (87.62 to 92.98) | 5.66 | 15.9, 89.8 | 102, 117 | 773, 957 (-19 %) | exact | `lossless=1,m=0,q=0` |
| bunny2 | 21.98 (20.97 to 24.30) | 120.65 (116.21 to 122.76) | 5.49 | 22.0, 120.5 | 138, 161 | 1407, 1775 (-21 %) | exact | `z=0` |
| sintel | 10.06 (9.93 to 10.87) | 56.56 (55.29 to 57.39) | 5.62 | 10.0, 56.5 | 105, 117 | 291, 348 (-16 %) | exact | `z=0` |
| desk | 11.25 (10.71 to 12.81) | 60.97 (58.37 to 63.64) | 5.42 | 11.2, 60.9 | 135, 154 | 643, 834 (-23 %) | exact | `z=0` |
| median | | | **5.46** | | | | | |

| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |
|---|---|---|---|---|---|---|---|---|
| pattern | 6.81 (6.54 to 8.64) | 19.32 (18.67 to 24.44) | 2.84 | 6.8, 19.3 | 64, 63 | 51, 63 (-20 %) | 0.9975, 0.9976 | `m=0` q 75.22 |
| fractal | 10.32 (9.98 to 10.88) | 29.50 (27.42 to 31.55) | 2.86 | 10.3, 29.5 | 67, 63 | 94, 131 (-28 %) | 0.9914, 0.9907 | `m=0,f=0` q 81.44 |
| noise | 38.46 (38.19 to 38.85) | 71.20 (70.59 to 74.23) | 1.85 | 38.4, 71.2 | 81, 64 | 575, 581 (-1 %) | 0.9262, 0.9261 | `m=0,sns=0` q 56.64 |
| screen | 11.80 (11.62 to 13.80) | 29.85 (28.47 to 31.10) | 2.53 | 11.8, 29.8 | 67, 63 | 144, 146 (-1 %) | 0.9961, 0.9957 | `m=0` q 58.33 |
| steel | 7.38 (7.20 to 7.86) | 18.69 (17.60 to 19.89) | 2.53 | 7.4, 18.7 | 51, 51 | 60, 74 (-19 %) | 0.9816, 0.9816 | `m=0,segments=1` q 68.98 |
| bunny | 8.79 (8.50 to 10.15) | 23.13 (22.40 to 27.55) | 2.63 | 8.8, 23.1 | 65, 63 | 62, 78 (-20 %) | 0.9867, 0.9860 | `m=0` q 78.34 |
| steel2 | 7.69 (7.57 to 8.49) | 19.98 (18.46 to 21.48) | 2.60 | 7.7, 20.0 | 51, 51 | 65, 79 (-18 %) | 0.9817, 0.9816 | `m=0,segments=1` q 71.01 |
| bunny2 | 14.80 (13.69 to 16.17) | 34.56 (33.24 to 36.43) | 2.34 | 14.8, 34.5 | 67, 63 | 152, 213 (-29 %) | 0.9704, 0.9725 | `m=0,segments=1` q 67.06 |
| sintel | 3.97 (3.80 to 4.70) | 12.83 (11.47 to 14.21) | 3.23 | 3.9, 12.8 | 51, 51 | 11, 13 (-19 %) | 0.9964, 0.9962 | `m=0,partitions=3` q 75.7 |
| desk | 13.58 (12.84 to 14.83) | 32.01 (31.37 to 32.59) | 2.36 | 13.6, 32.0 | 67, 63 | 172, 195 (-12 %) | 0.9869, 0.9874 | `m=0` q 66.99 |
| median | | | **2.56** | | | | | |

These have 20 pictures of each clip, and the qualities found for all of it, so the SSIM of both sides differs a little more.

### The opponent

`libs/webp/bench/opponent.c` is a small program around libwebp that is faster than any of its own tools for this job: one process, the raw pictures mapped into memory, and each of four threads takes the next picture. `ffmpeg -c:v libwebp` works with one thread; four of them side by side, each on a quarter of the clip, took 1.1 to 1.7 times as long for lossless and 1.2 to 1.8 times for lossy files.

For each clip all settings below were tried, two or three runs each, and the fastest that is allowed went into the tables. A setting is allowed if its files are not smaller than those of `bbwebp` by more than 5 % (lossless) or a factor of 1.1 (lossy). None was too small among the fastest.

- Lossless: `-m 0 -q 0`, `-z 0`, with `-mt`, `-m 0 -q 30`, `-m 1 -q 0`, `-z 1`, ffmpeg.
- Lossy: `-m 0`, and with it `-mt`, `-sns 0`, `-segments 1`, `-f 0`, `-nostrong`, eight partitions; `-m 1`, `-m 2`, ffmpeg.

The quality of each lossy setting was found by halving, so that ten pictures of the clip have the SSIM that `bbwebp` has at quality 75. SSIM is that of ffmpeg's filter over all planes. After the last change of `fast` this was repeated for all settings that had been within 25 % of the best. **Several forms of `-m 0` are nearly level, so which one is named best is partly chance.**

An earlier full round, with blocks of 4x4 tried in `fast` too, gave 4.95 for lossless and 2.05 for lossy files, with 1.43 for noise (`libs/webp/results/first.json`). Both numbers led to changes, so they are kept here.

**Anyone who stays with libwebp** should write many pictures from one process with one thread each, and not with `-mt`: that gained nothing at `-m 0`.

## Reading

There was no mark for the speed of reading. ms for each picture, median (lowest to highest) of ten runs over ten pictures that libwebp wrote (`-m 4` at quality 75, `-z 2`); above 1 `bbwebp` is faster. Both write what they have read, lossy pictures as YUV.

| clip | kind | threads | bbwebp | libwebp | libwebp's time / bbwebp's |
|---|---|---|---|---|---|
| steel | lossy | 1 | 19.57 (15.97 to 27.33) | 12.73 (10.15 to 15.12) | 0.65 |
| steel | lossy | 4 | 5.57 (5.01 to 5.85) | 4.13 (3.88 to 4.68) | 0.74 |
| steel | lossless | 1 | 33.98 (32.51 to 40.95) | 33.62 (32.29 to 38.62) | 0.99 |
| steel | lossless | 4 | 13.13 (12.34 to 14.55) | 14.58 (13.93 to 15.44) | 1.11 |
| bunny | lossy | 1 | 24.36 (21.47 to 30.31) | 14.58 (13.09 to 20.27) | 0.60 |
| bunny | lossy | 4 | 7.50 (6.55 to 8.67) | 5.54 (4.92 to 6.58) | 0.74 |
| bunny | lossless | 1 | 36.77 (34.19 to 41.25) | 40.56 (38.20 to 45.10) | 1.10 |
| bunny | lossless | 4 | 12.03 (11.37 to 13.11) | 13.79 (12.75 to 14.46) | 1.15 |
| screen | lossy | 1 | 23.32 (21.35 to 27.17) | 16.73 (14.18 to 17.56) | 0.72 |
| screen | lossy | 4 | 8.63 (7.39 to 9.46) | 6.29 (5.55 to 6.61) | 0.73 |
| screen | lossless | 1 | 23.96 (22.19 to 26.32) | 22.20 (20.43 to 24.51) | 0.93 |
| screen | lossless | 4 | 8.05 (7.50 to 9.74) | 8.60 (8.46 to 9.03) | 1.07 |
| sintel | lossy | 1 | 10.97 (9.70 to 12.65) | 7.62 (6.26 to 9.41) | 0.69 |
| sintel | lossy | 4 | 4.20 (3.93 to 4.54) | 3.56 (3.28 to 3.95) | 0.85 |
| sintel | lossless | 1 | 21.74 (20.06 to 23.36) | 21.28 (20.04 to 24.07) | 0.98 |
| sintel | lossless | 4 | 8.14 (7.80 to 8.44) | 8.46 (7.74 to 8.66) | 1.04 |

Lossy reading loses in the coefficients, bool by bool. A second look at it was not taken, because there is no mark for it.

What was compared, with `libs/webp/tools/compare.py`:

| Files | Compared | Equal |
|---|---|---|
| 88 public and 330 own lossy files | YUV and alpha before any conversion | all |
| 43 public and 75 own lossless files | RGBA | all |
| 330 own lossy files as RGB, against libwebp's default | RGB | 62; the others differ by at most 1, in 0.5 % of the bytes |
| 12 own animations with 5 pictures each | colours times alpha, against `anim_dump` | 2; the others differ by at most 1 |

The own files are made by `libs/webp/tools/make_files.py` with cwebp in 27 ways: all methods, filters and strengths, segments, near-lossless, all kinds of alpha.

## Damaged and hostile input

One hour, three processes at once, with `libs/webp/fuzz`:

| | Inputs | Read | Refused | Slowest | Peak memory |
|---|---|---|---|---|---|
| Damaged files, first process | 23,648,063 | 5,821,030 | 17,827,033 | 0.12 s | 35 MB |
| Damaged files, second process | 23,771,490 | 5,854,962 | 17,916,528 | 0.08 s | 35 MB |
| Random pictures, written with one thread and with three, and read back | 1,657,570 | all right | | 0.71 s | 399 MB |

The damaged files come from 192 own files below 12 KB; pictures above 4 million pixels were passed over there. The random pictures are up to 1500x1500 in all formats, qualities and levels; the program keeps the memory of the largest one.

- **Two faults were found this way and repaired.** A worker that wrote a picture with alpha after one of the same width without it had too little room; Blood's bounds check ended the program. And very short files that claim large pictures were not kept from being decoded at the same time, which took 560 MB for four pictures of 36 million pixels; now 147 MB.
- `libs/webp/tools/hostile.py` makes 36 checks with broken files and command lines (`libs/webp/results/hostile.txt`): each ends with a message and leaves no half file.
- 100 million pixels claimed by 28 bytes take 1.7 s and 388 MB. More is refused unless `--most-pixels` allows it; 268 million take 5 to 8 s and 1 GB then.
- 6,000 of the own still files, each with one or two bits changed, were read by libwebp too: 3,795 came out equal, 2,020 were refused by both, 170 were read by `bbwebp` only, 10 by libwebp only (their data ends a little early), and **5 differ**, mostly in four samples. In those the damage makes coefficients that do not fit into 16 bits, and the two programs wrap them in different ways. Files as writers make them have no such numbers.
- An input without end, stopped after 4 s, took at most 59 MB.
- Sizes and places are compared with the file before use, every loop over the data ends with the pixels or the file, and tables for codes have a limit of 256 MB. The hot functions calculate without overflow checks; the reason why their numbers are bounded stands beside them. Every access to memory is checked.

## How it works

**Lossless writing.** A picture is cut into parts of 64 rows.

1. Green is taken from red and blue. For squares of 16 pixels one of four predictions is chosen by the logarithm of what is left on four rows. The other nine gained nothing on six clips.
2. The squares are sorted into up to 12 groups by how much is left, each with its own codes. In a trial this step was worth under 1 % on noise and up to 26 % on the test pattern.
3. Runs of one pixel are found with vectors. There is no search for other repeats.
4. A cache of 64 entries holds differences, not colours. The most common one, zero, then costs one symbol and not three. This made film 17 to 23 % smaller.

**Lossy writing.**

1. Each macroblock gets one of four segments by the variance of its luma. The step grows with about the square root of that, as SSIM weighs errors.
2. Four blocks are predicted, transformed and rounded side by side. `small` also tries 4x4 blocks: all ten predictions at once, then the four best with their transforms in one go.
3. Levels become lists of tokens, written up to eight at a time from tables. When all are there, the best probabilities are worked out.
4. The file has four parts with coefficients. Two are written at once in one loop, because in one part every bool has to wait for the last.

**All cores.** With at least as many pictures as workers each worker makes its own. A single picture is shared: parts of 64 rows, or rows of macroblocks that hand their last lines to the next. A lossy picture of 24 million pixels then takes 0.15 s in place of 0.40 s, a lossless one 0.17 s in place of 0.34 s (few runs).

**What did not help:** masks in place of jumps for the cache, counting even and odd columns apart, rounding finer detail down harder, and builds with `--opt 3` or `--lto thin`.

## Taken from RFC 6386

The text of the RFC contains listings, and some functions follow them closely, because every rounding counts: `Bools.bit` and `BoolWriter` (7.3), `predict_small` (12.3), `walsh_back` and `cosine_back` (14.3, 14.4), the filters and limits in `edges.blood` (15.2 to 15.4). The tables are made from the text by `libs/webp/tools/tables.py`. Two rules are not in the text, which refers to the attached source code for them: how the steps of Y2 and chroma are scaled (`dixie.c`), and the order in which the filter level is adjusted (`dixie_loopfilter.c`). Those few lines were read there; nothing else of the attachment was. The notice of the RFC is in `libs/webp/LICENSE-RFC6386.txt`. No source of libwebp or FFmpeg was read, except the public headers of libwebp that `opponent.c` needs.

## What is refused

| | |
|---|---|
| Reading | files cut off anywhere; lossy pictures that are not key frames; a picture whose size differs from what the file says; more than `--most-pixels`; `--format yuv420p` for lossless files and animations |
| Writing | sides above 16383; `--lossless` from YUV; a lossy picture whose modes need more than 512 KB, or a part more than 16 MB, which is a limit of the format |

Colour profiles, Exif and XMP are skipped when reading and never written. The background colour of animations is ignored, as the RFC allows.

## Not known

- More than 4 processors, ARM, and other systems. Builds for Intel and AMD need AVX2.
- Photographs from cameras: the clips are films, generated pictures and screens.
- Drawings with few colours: there is no colour table and no search for repeats, so libwebp's slower settings will write smaller lossless files.
- Likeness was measured with SSIM only, and not judged by eye.
- How valid files from other writers than libwebp are read.

## Blood

- **`@inline(always)` is not always followed.** Small functions with it, of another package and of the same, were left as calls in one build and not in another, depending on how many places call the function around them. The writer of lossy files took 12.5 ms or 9.3 ms for a picture because of that. The hot shuffles are therefore written out, and `libs/webp/weave.blood` has copies of a few functions of `h264` and `frames`.
- No wrong result of compiled code was seen, and no memory fault in plain Blood code.

## Test material

- Generated: ffmpeg's test pattern, fractal and noise, a screen recording, a desktop with a film in it. From films: *Tears of Steel*, *Big Buck Bunny*, *Sintel*, (CC) Blender Foundation, CC BY 3.0. No media is in the repository; checksums are in `libs/webp/results/clips-sha256.txt`.
- libwebp 1.6.0 (BSD licence) as the programs offered for download.
- The first comparisons and some early damaged-input tests used 131 images from `libwebp-test-data`. We used our own files for the hour-long damaged-input run and [compare.txt](../libs/webp/results/compare.txt).

## Repeating it

```
blood build --release webp.main -o bbwebp
blood test --release libs/webp
gcc -O2 -I LIBWEBP/include libs/webp/bench/opponent.c LIBWEBP/lib/libwebp.a LIBWEBP/lib/libsharpyuv.a -lpthread -lm -o opponent
bash libs/frames/bench/media.sh MEDIA && bash libs/webp/bench/clips.sh MEDIA RAW
python3 -I libs/webp/bench/bench.py search ./bbwebp ./opponent RAW out.json CLIP...     # half an hour for ten clips
python3 -I libs/webp/bench/bench.py speed ./bbwebp ./opponent RAW out.json CLIP...      # ten minutes; speed1: one thread
python3 -I libs/webp/bench/bench.py report out.json
python3 -I libs/webp/bench/read.py ./bbwebp ./opponent RAW CLIP...
python3 -I libs/webp/tools/make_files.py LIBWEBP/bin FILES MEDIA/steel.mp4 MEDIA/bunny.mp4 MEDIA/screen.mp4
python3 -I libs/webp/tools/compare.py ./bbwebp ./opponent LIBWEBP/bin/anim_dump WORK FILES
python3 -I libs/webp/tools/check.py ./bbwebp ./opponent WORK
python3 -I libs/webp/tools/hostile.py ./bbwebp FILE.webp RAW/pattern.yuv WORK
blood build --release webp.fuzz.main -o fuzz && ./fuzz read SEEDS 0 1000000000 3600
```

**Timing.** The programs took turns, one round to warm up and ten that count; input and output in memory, old output removed before each run, nothing else running. The host is shared: the same work took up to 1.5 times as long at other hours, so ratios say more than times. The timed program is commit `669c662`. After it came the repair of the reader's memory limit and merges; it writes the same bytes with the same number of instructions.

Raw results are in `libs/webp/results/`: `bench.json` with every run and command, `first.json` of the earlier round, `tables.md`, `compare.txt`, `check.txt`, `hostile.txt`, `fuzz/`.
