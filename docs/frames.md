# Video frames as PNG files in Blood: `bbframes`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), six clips of 1080p size, two of them cut from films.

## Answer

1. **All marks are met as they were set, by the median. Not every clip reaches them.**
2. Making PNG files from raw pictures is 4.2 times faster than the fastest ffmpeg command found (median over six clips; 2.2 to 9.7). The mark was 4.
3. The whole job, from MP4 to PNG files, is 2.3 times faster (median; 1.4 to 2.8). The mark was 2.
4. **The misses:** the screen recording with text reaches only 2.2 and 1.4 times. *Big Buck Bunny* misses the first mark (3.8), the test pattern the second (1.8).
5. Against the command most people type, it is 8.5 and 4.4 times faster (median).
6. The files are 14 % smaller than with ffmpeg's default setting (sum over the clips); `--level small` makes them 21 % smaller.
7. **On the two films ffmpeg's fastest command makes smaller files:** those of `bbframes` are 13 and 11 % larger. `--level small` is smaller than both and still 1.4 times faster than that command.
8. Every PNG gives back exactly the pixels that ffmpeg decodes, read by ffmpeg and by libpng: 36 checks, no difference.
9. Broken, endless and random input for more than 10 minutes: no crash, no hang, at most 224 MiB for a whole 1080p job with ffmpeg included.
10. **ffmpeg was not faster on any of these six clips of 9 to 12 s, but on short, simple ones it can be.** In a separate test of 3 s in 1280x720 the whole job took 0.56 s against 0.51 s. A repair since then saves about 0.04 s per job; here ffmpeg is now level at 10 pictures and slower at 1 s and 3 s ([short clips](#short-clips)). On the long clips its decoding is what is left: a PNG maker that took no time at all would reach 2.5 to 4.2.

## Against the fixed numbers

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Every PNG equals the source in ffmpeg and in libpng; `pngcheck` finds nothing | all | any difference | no difference | pass |
| PNG making from raw pictures in memory, 4 processors, median | 4 times faster | below 2 | 4.22 | pass |
| Whole job, 4 processors, median | 2 times faster | below 1.4 | 2.31 | pass |
| Size with `--level fast` against ffmpeg's default, sum | at most 15 % larger | more than 30 % larger | 13.8 % smaller | pass |
| Strange sizes, short and endless input, 10 minutes of random input | no crash, no hang, at most 1 GB | a memory fault | none; 224 MiB | pass |

Each clip against the same numbers, though they were set for the median:

| Clip | raw pictures (mark 4) | whole job (mark 2) |
|---|---|---|
| Test pattern | 4.20 | **1.77, missed** |
| Fractal | 4.24 | 2.47 |
| Noise | 9.69 | 2.82 |
| Screen recording | **2.15, missed** | **1.42, missed**, just above the stop number |
| Tears of Steel | 5.12 | 2.53 |
| Big Buck Bunny | **3.84, missed** | 2.15 |

The screen recording is weak because ffmpeg is quick there too: flat areas and repeated text suit its match search, and `bbframes` has to use its own slower search on such blocks. Without it the files would be about 30 % larger.

## Results

Seconds, median (lowest to highest) of ten runs. The ratio is ffmpeg's median divided by that of `bbframes`.

### Raw pictures, 4 processors, files in memory

| clip | bbframes | ffmpeg, best | ratio | bbframes small | ffmpeg default | ratio |
|---|---|---|---|---|---|---|
| pattern | 0.21 (0.17 to 0.28) | 0.90 (0.79 to 0.96) | 4.20 | 0.28 (0.23 to 0.35) | 1.11 (0.98 to 1.27) | 5.15 |
| fractal | 0.29 (0.26 to 0.33) | 1.21 (1.13 to 1.32) | 4.24 | 0.64 (0.59 to 0.75) | 2.32 (2.21 to 2.56) | 8.13 |
| noise | 0.35 (0.31 to 0.44) | 3.43 (3.02 to 3.83) | 9.69 | 1.04 (0.97 to 1.18) | 8.80 (8.00 to 9.60) | 24.86 |
| screen | 0.33 (0.31 to 0.40) | 0.71 (0.68 to 0.87) | 2.15 | 0.37 (0.34 to 0.41) | 1.35 (1.31 to 1.49) | 4.09 |
| steel | 0.20 (0.18 to 0.25) | 1.03 (0.92 to 1.33) | 5.12 | 0.59 (0.53 to 0.66) | 2.49 (2.16 to 2.77) | 12.42 |
| bunny | 0.26 (0.25 to 0.30) | 1.01 (0.98 to 1.05) | 3.84 | 0.60 (0.58 to 0.62) | 2.31 (2.23 to 2.49) | 8.81 |
| median | | | **4.22** | | | 8.47 |

### Raw pictures, 1 processor, files in memory

| clip | bbframes | ffmpeg, best | ratio | bbframes small | ffmpeg default | ratio |
|---|---|---|---|---|---|---|
| pattern | 0.58 (0.51 to 0.73) | 2.69 (2.48 to 3.06) | 4.62 | 0.85 (0.78 to 0.98) | 3.40 (2.97 to 3.75) | 5.84 |
| fractal | 1.02 (0.91 to 1.23) | 4.54 (4.08 to 4.76) | 4.46 | 2.44 (2.19 to 2.60) | 9.03 (8.46 to 9.75) | 8.86 |
| noise | 1.14 (0.99 to 1.28) | 11.86 (11.38 to 12.63) | 10.37 | 3.71 (3.32 to 3.89) | 30.73 (29.51 to 32.59) | 26.88 |
| screen | 1.00 (0.95 to 1.15) | 2.19 (2.08 to 2.50) | 2.19 | 1.08 (1.05 to 1.38) | 4.46 (4.32 to 4.82) | 4.46 |
| steel | 0.69 (0.67 to 0.83) | 3.48 (3.36 to 3.81) | 5.03 | 2.06 (2.01 to 2.37) | 8.60 (8.35 to 9.23) | 12.45 |
| bunny | 0.94 (0.86 to 1.21) | 3.80 (3.44 to 4.24) | 4.05 | 2.22 (2.09 to 2.60) | 8.65 (8.30 to 10.15) | 9.22 |
| median | | | **4.54** | | | 9.04 |

### Raw pictures, 4 processors, files on the disk

| clip | bbframes | ffmpeg, best | ratio | bbframes small |
|---|---|---|---|---|
| pattern | 0.16 (0.14 to 0.18) | 0.73 (0.66 to 0.82) | 4.52 | 0.22 (0.21 to 0.23) |
| fractal | 0.32 (0.26 to 0.35) | 1.30 (1.10 to 1.37) | 3.99 | 0.69 (0.59 to 0.73) |
| noise | 0.48 (0.33 to 2.29) | 3.21 (3.00 to 3.48) | 6.66 | 0.93 (0.90 to 0.99) |
| screen | 0.26 (0.26 to 0.29) | 0.60 (0.58 to 0.64) | 2.28 | 0.29 (0.29 to 0.31) |
| steel | 0.22 (0.19 to 0.25) | 1.01 (0.97 to 1.10) | 4.69 | 0.58 (0.55 to 0.67) |
| bunny | 0.29 (0.25 to 0.36) | 1.09 (1.00 to 1.25) | 3.78 | 0.63 (0.58 to 0.90) |
| median | | | **4.26** | |

### Whole job, 4 processors, files in memory

| clip | bbframes | ffmpeg, best | ratio | bbframes small | ffmpeg default | ratio |
|---|---|---|---|---|---|---|
| pattern | 1.18 (1.00 to 1.25) | 2.10 (1.80 to 2.35) | 1.77 | 1.27 (1.06 to 1.39) | 2.61 (2.17 to 2.80) | 2.21 |
| fractal | 1.50 (1.34 to 1.81) | 3.71 (3.43 to 4.01) | 2.47 | 2.37 (2.23 to 2.44) | 6.35 (5.84 to 7.37) | 4.23 |
| noise | 3.62 (3.27 to 4.83) | 10.18 (9.27 to 12.78) | 2.82 | 5.08 (4.65 to 6.63) | 21.41 (20.29 to 26.98) | 5.92 |
| screen | 1.45 (1.17 to 1.86) | 2.07 (1.82 to 2.28) | 1.42 | 1.56 (1.28 to 2.00) | 3.75 (3.19 to 4.04) | 2.58 |
| steel | 1.26 (1.00 to 1.45) | 3.19 (2.73 to 3.65) | 2.53 | 2.29 (1.96 to 2.40) | 6.87 (5.97 to 7.48) | 5.45 |
| bunny | 1.51 (1.27 to 1.84) | 3.24 (2.97 to 3.68) | 2.15 | 2.38 (2.05 to 2.56) | 6.80 (6.10 to 7.24) | 4.51 |
| median | | | **2.31** | | | 4.37 |

### Whole job, 4 processors, files on the disk

| clip | bbframes | ffmpeg, best | ratio | bbframes small |
|---|---|---|---|---|
| pattern | 1.14 (1.03 to 1.41) | 2.14 (1.95 to 2.51) | 1.87 | 1.27 (1.13 to 1.58) |
| fractal | 1.43 (1.32 to 2.15) | 3.68 (3.40 to 4.33) | 2.58 | 2.28 (2.12 to 2.76) |
| noise | 3.73 (3.54 to 3.93) | 9.90 (9.38 to 10.41) | 2.66 | 5.21 (4.87 to 5.48) |
| screen | 1.19 (1.10 to 1.40) | 1.75 (1.62 to 1.83) | 1.47 | 1.28 (1.21 to 1.52) |
| steel | 0.97 (0.92 to 1.26) | 2.51 (2.46 to 2.61) | 2.59 | 1.76 (1.71 to 1.83) |
| bunny | 1.17 (1.11 to 1.41) | 2.66 (2.59 to 2.77) | 2.27 | 1.92 (1.85 to 2.01) |
| median | | | **2.43** | |

### Whole job, 1 processor, files in memory

| clip | bbframes | ffmpeg, best | ratio |
|---|---|---|---|
| pattern | 3.61 (3.10 to 3.97) | 8.29 (7.36 to 9.65) | 2.30 |
| fractal | 5.70 (4.70 to 6.91) | 15.97 (13.26 to 16.61) | 2.80 |
| noise | 13.25 (12.72 to 17.00) | 39.07 (37.78 to 43.14) | 2.95 |
| screen | 4.30 (4.00 to 5.43) | 6.34 (5.93 to 7.04) | 1.47 |
| steel | 5.02 (4.00 to 6.44) | 12.93 (12.00 to 14.64) | 2.57 |
| bunny | 5.01 (4.28 to 5.26) | 11.75 (10.56 to 13.06) | 2.35 |
| median | | | **2.46** |

ffmpeg's decoding alone, without PNG files, took 0.84 s (pattern), 1.02 s (fractal), 2.93 s (noise), 0.81 s (screen), 0.76 s (steel) and 0.87 s (bunny) of the whole job on 4 processors.

### Short clips

On a short simple clip (3 s of a slowly turning test pattern in 1280x720, 75 pictures, x264 crf 18, five runs) the whole job was not faster than ffmpeg: median 0.56 s against 0.51 s for ffmpeg with `-compression_level 1 -pred up`. That was a separate test of the version before the repair below.

**Why.** Before the first file, `bbframes` had to start two more programs, one after the other: ffmpeg for the first picture, which is compared, and ffprobe for the colours. Meanwhile the ffmpeg that decodes was already running but soon had to wait, because its pipe was full. Alone, the first took 0.05 s and the second 0.03 s, nearly all of it for starting: `ffmpeg -version` takes 0.03 s too. Decoding all 75 pictures takes only 0.11 s, so this start is a large part of the job. In a clip of 10 s it hardly shows.

**Repair.** ffprobe now runs beside the first picture and not after it. The check itself is unchanged. Making the first picture with one thread was tried and gained nothing clear.

A clip made to the same description, on the machine of the other tables, seconds, median (lowest to highest) of 20 runs, files in memory (`libs/frames/results/short.txt`):

| pictures | bbframes | before the repair | ffmpeg `-compression_level 1 -pred up` | ffmpeg default |
|---|---|---|---|---|
| 75 | 0.19 (0.17 to 0.21) | 0.23 (0.20 to 0.25) | 0.25 (0.24 to 0.28) | 0.38 (0.36 to 0.43) |
| 25 | 0.12 (0.10 to 0.14) | 0.16 (0.13 to 0.21) | 0.13 (0.11 to 0.17) | 0.17 (0.15 to 0.21) |
| 10 | 0.101 (0.084 to 0.164) | 0.140 (0.112 to 0.226) | **0.097** (0.080 to 0.128) | 0.119 (0.103 to 0.208) |

Everything ran about twice as fast here as in the separate test, and the old version did not lose at 75 pictures here, only at 25 and 10. The repaired version was not measured on the slower side. Where starting a program takes long, ffmpeg may still be level or ahead on clips of a few seconds.

### Sizes, whole clips, MB

| clip | pictures | fast | small | ffmpeg default | ffmpeg, best |
|---|---|---|---|---|---|
| pattern | 300 | 95 | 90 | 109 | 98 |
| fractal | 300 | 484 | 444 | 573 | 486 |
| noise | 300 | 1166 | 1160 | 1214 | 1280 |
| screen | 300 | 190 | 182 | 199 | 208 |
| steel | 289 | 459 | 373 | 570 | 407 |
| bunny | 273 | 455 | 368 | 641 | 410 |
| sum | | 2850 | 2618 | 3306 | 2890 |

fast against ffmpeg's default: -13.8 %, small: -20.8 %

## The opponent

For each clip: the fastest ffmpeg command that compresses and whose files are at most 10 % larger than those of `bbframes`.

1. All levels 1 to 9 with all six `-pred` settings, and the default: 55 commands, one run each on 60 raw pictures.
2. The three fastest that are allowed went on, with `-threads` 1, 2, 4, 8 and none, and with the clip cut into 2 or 4 parts run at once: three runs each on 120 raw pictures, and two runs each as whole jobs (there without `-threads` 1 and 8 for the uncut clip).
3. The fastest of those is the opponent in the tables. On one processor it is the fastest that is not cut into parts.

Everything tried is in `libs/frames/results/opponent.log` and `opponent.json`. The first round has only one run per setting, so a setting that lost by a hair there may in truth be a little faster. The search was made on another virtual machine of the same kind, with the program before its last correction; its files are the same, byte for byte.

| clip | raw pictures | whole job |
|---|---|---|
| pattern | -compression_level 4 -pred up, 2 parts at once | -compression_level 4 -pred up |
| fractal | -compression_level 1 -pred up, 2 parts at once | -compression_level 2 -pred up |
| noise | -compression_level 1 -pred none | -compression_level 1 -pred none -threads 4 |
| screen | -compression_level 2 -pred none, 2 parts at once | -compression_level 2 -pred none |
| steel | -compression_level 1 -pred up -threads 8 | -compression_level 1 -pred up, 2 parts at once |
| bunny | -compression_level 1 -pred up -threads 8 | -compression_level 1 -pred up -threads 4 |

Two examples, raw pictures and whole job:

```
ffmpeg -f rawvideo -pix_fmt rgb24 -s 1920x1080 -i clip.rgb -compression_level 1 -pred up -threads 8 out/%05d.png
bbframes png --size 1920x1080 clip.rgb -o out/%05d.png

ffmpeg -i clip.mp4 -map 0:v:0 -fps_mode passthrough -compression_level 1 -pred up -threads 4 out/%05d.png
bbframes png clip.mp4 -o out/%05d.png
```

`bbframes small` is `--level small`; "ffmpeg default" is the command without `-compression_level`, `-pred` and `-threads`. **Anyone who stays with ffmpeg should add `-compression_level 1 -pred up`:** on film and fractal that is about twice as fast as the default, with smaller files.

## Exactness

- **All six clips, both levels:** every file was read by ffmpeg and by `pngtopnm` (libpng) and compared with the RGB pictures that ffmpeg decodes from the video. No byte differs and `pngcheck` finds nothing (`libs/frames/results/check.txt`).
- **24 other videos** in the same way: other matrices and ranges, 10 bit, 4:2:2, 4:4:4, gray, Motion JPEG, transparent, rotated, odd sizes, one pixel high, `--fps`, `--start`, gray and RGBA output, and videos that change on the way.
- **The colour conversion** gives the same bytes as ffmpeg's for all 16,777,216 combinations of Y, U and V, in five colour spaces and two ranges, and for 234 sizes (`libs/frames/results/colours.txt`).
- "The source" is what ffmpeg's `rgb24` gives. Its conversion from YUV rounds; `bbframes` rounds in the same way.
- **A fault found late.** `bbframes` compared only the first picture with ffmpeg's. In a video whose colour space, range, pixel format or size changed on the way, all pictures after the change had wrong pixels, and nothing was said. Now ffmpeg reports the kind of every key frame, and after a change all files are made again with ffmpeg's own conversion. Four joined videos with a change and one without check this. The checks and the speed tables here were made after the correction.

### Unscaled RGB on AArch64

On 29 December 2026 the shared converter in `libs/frames/yuv.blood` was also checked against FFmpeg 9.0.2 on an Apple M4. For even-height 8-bit 4:2:0 input, FFmpeg's AArch64 path retains one fractional bit until it adds the luma and chroma terms when the width is divisible by 16. At other widths it expresses the chroma offsets in luma steps. The x86 path still truncates each product before adding them.

The [colour check](../libs/frames/bench/colours.py) covered all 16,777,216 combinations for each of five colour labels and both ranges at widths 4096 and 4098. It also checked 234 small and irregular sizes. [All comparisons matched](../libs/frames/results/colours-mac.txt). For odd widths only, the reference adds a partner for the last pixel and crops after conversion because the scalar FFmpeg routine can leave that pixel unwritten. The [wrapper benchmark](dropin.md#png-extraction-on-macos) uses even dimensions and compares the unmodified outputs.

## Hostile input

`libs/frames/results/hostile.txt` and `memory.txt`; all as wanted.

- 17 sizes from 1x1 to 8K (7680x4320), odd ones among them, in three formats, both levels, three kinds of content.
- No input, one byte, one byte too few, half a picture: exit code 1 and a message such as `the input ends in the middle of picture 4: 29999 of 30000 bytes are there`.
- A missing folder, a file in place of the folder, no right to write, a missing video, a file that is no video, no ffmpeg, an ffmpeg that dies half way, a full disk: exit code 1 with the reason. No incomplete file keeps its final name.
- Endless input, stopped after 20 s: at most 52 MB, and all files under their own names are whole.
- 10 minutes of random pictures, sizes, formats and options: 36,216 runs, 108,855 pictures, every one read back. After the last change of the program, which concerns videos only, all these checks were repeated with one minute of random pictures.
- Whole jobs from 1080p H.264: at most 224 MiB, `bbframes` and the programs it starts together. It was 195 MiB before ffprobe ran beside the first picture. `bbframes` itself takes at most 47 MiB.

## How it works

1. **Taking the video from ffmpeg.** Most videos are in YUV 4:2:0. `bbframes` takes them from the pipe in that form, half the bytes of RGB, and each worker converts its own picture with the matrix of the standard in whole numbers. In quick runs this raised the gain of the whole job from about 1.75 to about 2.5 times. The first picture is converted on both sides and compared; if a byte differs, the height is odd, or the video is in another format, ffmpeg does the conversion.
2. **Row filters.** None, Sub, Up and Paeth, 32 bytes at a time. Four short pieces of a row decide which filter it gets. The guess counts a repeated pixel as free, because it becomes part of a run. That matters for film: in 4:2:0 video two rows share their colour, so every second row is almost gray after Up and full of repeats. The usual rule (smallest sum) misses that and made film files about 10 % larger. The Average filter gained nothing and is left out.
3. **Runs instead of a match search.** Decoded video hardly ever repeats longer strings of bytes, except runs of one pixel. Vectors find the runs; everything else is written as single bytes. A search through tables was built first: files 5 to 20 % smaller, but two to three times the work on film and fractal. It is now `--level small`, and `fast` uses it only for blocks where it pays, such as text and drawings.
4. **Huffman tables** are made for every 256 KB from a count of a quarter of the rows, so that not every byte is touched twice.
5. **Checksums** (CRC-32, Adler-32) come from Blood's standard library, at more than 20 GB/s.
6. **All cores.** Each worker reads one picture while it holds the lock of the input, then makes and writes its file alone. At most one picture per worker is in memory, and the files are the same for any number of workers. One picture is not split.

Files get the ending `.part` until they are complete and are then renamed. Nothing was changed in `libs/gif/`; the idea of letting ffmpeg decode and send raw pictures comes from there, the code does not.

The original implementation used RFC 1950, RFC 1951, the W3C PNG specification and published colour matrices. Comparing outputs established the x86 rounding. The later AArch64 work also consulted FFmpeg 9.0.2's libswscale code to identify the rounding and width conditions.

## Blood's own PNG and deflate code

Read and measured first, on one core, 1080p RGBA pictures from the clips:

| | per picture |
|---|---|
| `image.png.encode`, test pattern | 11 to 12 ms |
| screen | 17 to 20 ms |
| fractal, both films | 27 to 34 ms |
| noise (it gives up and stores) | 7 ms, 4.0 MB |
| `deflate_zlib_level` 1 to 3 alone, on filtered rows | 1.5 to 2.4 ms (pattern), 3 to 6 (screen), 7 to 10 (fractal, films), 14 to 28 (noise) |
| the same at level 6 | 26 to 33 ms on fractal and films |

It was not used: it takes RGBA only, so the files would carry a transparency channel that the video does not have, and the goal left about 7 ms per picture and core for everything, writing included. Its checksums are used.

## Use

```
bbframes png IN.mp4 -o DIR/%05d.png
bbframes png IN.mp4 --fps 2 --format gray --start 0 -o DIR/%d.png
ffmpeg -i IN.mp4 -f rawvideo -pix_fmt rgb24 - | bbframes png --size 1920x1080 - -o DIR/%05d.png
```

`bbframes` without arguments lists all options. The folder must exist.

**Number of pictures.** Without `--fps` every picture of the video is saved exactly once. ffmpeg's plain `out/%05d.png` keeps a constant rate instead and may repeat or drop pictures: it wrote 290 and 275 files for the two films, which have 289 and 273 pictures. With `-fps_mode passthrough` it saves the same pictures as `bbframes`; all ffmpeg commands here use that.

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build frames.main --release -o bbframes
blood test libs/frames --release
```

Measuring needs ffmpeg, netpbm, pngcheck, Pillow and numpy, and 1.6 GB of memory for files:

```
bash libs/frames/bench/media.sh media                                          # clips; loads 860 MB
python3 libs/frames/bench/opponent.py ./bbframes media opponent.json           # the search for ffmpeg's best command
python3 libs/frames/bench/speed.py ./bbframes media opponent.json speed_raw.json disk raw    # half an hour
python3 libs/frames/bench/speed.py ./bbframes media opponent.json speed_job.json disk job    # one hour
python3 libs/frames/bench/report.py opponent.json speed_raw.json speed_job.json              # all tables
python3 libs/frames/bench/check.py ./bbframes media
python3 libs/frames/bench/colours.py ./bbframes
python3 libs/frames/bench/memory.py ./bbframes media
python3 libs/frames/bench/short.py 20 ./bbframes                               # short clips
python3 libs/frames/bench/hostile.py ./bbframes 10
```

**Timing.** The commands took turns: one warm-up round, then ten that count. The input lay in memory for both sides, old output was removed before each run, and nothing else ran. "Disk" is ext4 on the virtual disk, after a `sync`, without waiting for the data to reach the disk. On one processor everything was pinned to it with `taskset`. Raw tables use 120 pictures, whole jobs the whole clip. Every single run and every command is in `libs/frames/results/`.

**An earlier round** was timed on another virtual machine of the same kind, with the program before its last correction (`speed_earlier.json`). Its medians were 4.44 for raw pictures and 2.21 for whole jobs. The screen recording had 2.26 and 1.52 there. The correction costs time in whole jobs: 7 to 9 % on the test pattern and the screen recording, old and new taking turns (`same_speed.txt`). Where exactly it goes was not looked into.

**The last change** (ffprobe beside the first picture, see [short clips](#short-clips)) came after the first round of the tables above. It makes whole jobs on 4 processors 3 to 4 % faster, old and new taking turns, so those two tables were timed again, both sides; before it their medians were 2.23 in memory and 2.08 on the disk. Most of that difference is chance between rounds: ffmpeg's times moved by about as much as 20 %, up or down, as well. On one processor no change could be seen (`same_speed.txt`), and raw pictures do not take this path; those tables were kept.

**Clips.** Four are generated: ffmpeg's test pattern, its Mandelbrot fractal, the test pattern with noise, and a screen recording style clip with text that scrolls. Two are cut from open films without encoding again: *Tears of Steel* (live action with effects, 1920x800) and *Big Buck Bunny* (animation), both (CC) Blender Foundation, CC BY 3.0. All are H.264, 4:2:0, 273 to 300 pictures. They are not in the repository; their checksums are.

## Faults found in Blood

- No wrong result and no memory fault was traced to the compiler or the standard library.
- `std.sys.spawn_stdout_raw` wants `stdout: .Inherit` as a placeholder for the pipe that it makes itself and answers anything else with "Invalid argument". Its doc comment says so, but the message does not help.
- The vector functions have no high half of a 16-bit multiplication. The colour conversion had to be written so that the compiler finds it by itself.

## What is not known, and limits

- The `bbframes` timing tables cover x86-64 Linux virtual machines with four processors. The AArch64 check above covers the colour converter. The macOS timings measure the separate `dropin` wrapper.
- One picture is not split over the cores, so a single 8K picture uses one.
- A video that changes its kind on the way is worked on twice, up to the change. Files of the first try are written over.
- ffmpeg's reports are read from its messages. If another version writes them differently, `bbframes` finds none and makes all files again with ffmpeg's conversion: right, but slower. Only ffmpeg 6.1.1 was tried.
- If the video itself is cut off in the middle, ffmpeg shows a message but ends with exit code 0, and so does `bbframes`; the pictures up to there are saved.
- A run that is killed can leave `.part` files.
- Left out on purpose: JPEG, WebP, 16-bit, palette and animated PNG, reading PNG, scaling, and a GPU version.
