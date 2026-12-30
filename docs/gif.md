# GIF making in Blood: `bbgif`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), five generated clips of 12 s.

## Answer

1. **Good, with one miss.** From the same raw frames `bbgif` is 10 to 16 times faster than ffmpeg (median over five clips), at least 3.3 times on every clip. The mark was 3.
2. On one processor it is still 3.5 to 5.2 times faster (median), at least 1.2 times on every clip.
3. **The miss:** the whole job from the 4K file is 1.9 times faster with error diffusion, but only 1.48 times without dithering and 1.49 times with ordered dithering. The mark was 1.5, the stop number 1.2.
4. There is almost nothing left to gain there: ffmpeg's decoding takes nearly all of the remaining time. A GIF maker that took no time at all would reach 1.50 without dithering and 1.63 with ordered dithering.
5. Against the command people usually copy, the whole job is 2.5 times faster (median; 1.3 to 6.1).
6. Pictures: 1.5 to 2.3 dB better PSNR (median). The screen recording is 1.5 dB **worse** without dithering and with diffusion, at about 50 dB; no difference was seen by eye.
7. Files: 14 to 23 % smaller (median). One case is 11 % larger: the gradient clip with diffusion.
8. All files read back the same in ffmpeg and in Pillow: same pixels, count and timing (385 checks, no failure).
9. Memory stays bounded for long clips; ffmpeg's command holds the whole clip.
10. Part of the PSNR lead comes from what each side aims at: ffmpeg chooses colours in OkLab, PSNR counts RGB. See "Two ways to measure colour".

## Against the fixed numbers

Same kind of dithering on both sides, median over the five clips.

| Check | Pass | Stop | none | ordered | diffusion |
|---|---|---|---|---|---|
| From raw frames, 4 processors | 3 times faster | below 1.5 | 12.1, pass | 10.4, pass | 15.5, pass |
| Whole job from 4K H.264, 4 processors | 1.5 times faster | below 1.2 | **1.48, missed** | **1.49, missed** | 1.88, pass |
| PSNR against the source | at most 0.3 dB below | more than 1 dB below | +2.3 dB, pass | +1.5 dB, pass | +1.5 dB, pass |
| File size | at most 5 % larger | more than 15 % larger | 23 % smaller, pass | 14 % smaller, pass | 20 % smaller, pass |
| Reading back in ffmpeg and Pillow | no difference | any difference | pass | pass | pass |

## The opponent

All main options of `palettegen` and `paletteuse` were tried on every clip (`libs/gif/results/opponent.json`, 21 combinations, one run each). The rule was: the fastest command whose PSNR is not below that of ffmpeg's default.

- **Overall that is `dither=none`.** It is the fastest on nearly every clip and has a higher PSNR than the default, because dithering costs PSNR. It also shows bands.
- Ordered: `bayer:bayer_scale=5`, the setting with the highest PSNR and among the fastest. On the screen recording it is 2.4 dB below the default, so there it does not meet the rule; it is kept for a comparison of like with like.
- Diffusion: `atkinson`, with a higher PSNR than the default on all clips. In the repeated runs it beats the default (`sierra2_4a`) on every clip but the screen recording; the tables give both. The single runs are too uneven to rank the other kinds closely, so another one may be a little faster on some clip.
- `stats_mode=diff` and `diff_mode=rectangle` gained nothing on these clips. One table per frame (`stats_mode=single`, `new=1`) was much slower.

From raw frames:

```
ffmpeg -f rawvideo -pix_fmt rgb24 -s 640x360 -r 12 -i clip.rgb \
  -filter_complex 'split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none' out.gif
bbgif make --size 640x360 --fps 12 --dither none --in clip.rgb -o out.gif
```

Whole job:

```
ffmpeg -i clip.mp4 -filter_complex \
  'fps=12,scale=640:360:flags=lanczos,format=rgb24,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none' out.gif
ffmpeg -i clip.mp4 -vf fps=12,scale=640:360:flags=lanczos -f rawvideo -pix_fmt rgb24 - \
  | bbgif make --size 640x360 --fps 12 --dither none -o out.gif
```

**`format=rgb24` matters.** Without it the scaler hands over another pixel format with about three times as many different colours, and the palette filters become much slower: 19.5 s against 7.0 s for the still clip (one run each). The usual command is the one above without `format=rgb24` and without `dither=`. Anyone who stays with ffmpeg should add `format=rgb24`.

## Results

Lowest and highest run are given because the machine was uneven: some ffmpeg runs took nearly three times the median. The `bbgif` runs were steadier.

### From raw frames, 4 processors: seconds, median (lowest to highest) of 10 runs

| none | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 7.48 (5.28 to 17.87) | 0.27 (0.22 to 0.31) | 28.01 |
| screen | 0.41 (0.36 to 0.52) | 0.11 (0.09 to 0.14) | 3.86 |
| gradient | 0.66 (0.59 to 0.88) | 0.18 (0.14 to 0.20) | 3.69 |
| still | 4.94 (4.11 to 13.93) | 0.20 (0.15 to 0.27) | 24.34 |
| fractal | 3.25 (2.46 to 6.24) | 0.27 (0.22 to 0.34) | 12.08 |
| median of the ratios | | | 12.08 |

| ordered | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 8.50 (6.14 to 14.46) | 0.33 (0.30 to 0.41) | 25.84 |
| screen | 0.48 (0.42 to 0.63) | 0.14 (0.11 to 0.20) | 3.43 |
| gradient | 0.83 (0.71 to 1.03) | 0.25 (0.22 to 0.30) | 3.29 |
| still | 5.26 (4.03 to 14.51) | 0.26 (0.21 to 0.37) | 19.88 |
| fractal | 3.26 (2.92 to 6.68) | 0.31 (0.29 to 0.40) | 10.42 |
| median of the ratios | | | 10.42 |

| diffusion | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 12.82 (10.45 to 24.38) | 0.37 (0.31 to 0.47) | 34.91 |
| screen | 1.05 (0.92 to 1.20) | 0.16 (0.15 to 0.18) | 6.51 |
| gradient | 1.63 (1.32 to 2.15) | 0.27 (0.25 to 0.33) | 6.10 |
| still | 10.87 (9.40 to 26.07) | 0.28 (0.24 to 0.33) | 38.60 |
| fractal | 5.26 (3.82 to 9.65) | 0.34 (0.30 to 0.51) | 15.54 |
| median of the ratios | | | 15.54 |

| ffmpeg default | seconds | against bbgif diffusion |
|---|---|---|
| camera | 14.58 (10.83 to 24.26) | 39.68 |
| screen | 0.87 (0.79 to 1.08) | 5.43 |
| gradient | 2.22 (1.65 to 3.14) | 8.34 |
| still | 11.48 (9.54 to 28.37) | 40.77 |
| fractal | 5.82 (4.55 to 11.39) | 17.20 |
| median | | 17.20 |

load before the runs: median 1.08, highest 1.55

### Whole job from the 4K file, 4 processors: seconds, median (lowest to highest) of 10 runs

| none | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 8.68 (7.56 to 15.97) | 4.47 (3.64 to 6.05) | 1.94 |
| screen | 2.07 (1.63 to 2.63) | 1.78 (1.47 to 2.40) | 1.16 |
| gradient | 2.77 (2.29 to 3.55) | 2.28 (1.87 to 3.02) | 1.21 |
| still | 6.41 (5.59 to 7.30) | 3.32 (3.04 to 3.75) | 1.93 |
| fractal | 6.22 (5.36 to 7.19) | 4.22 (3.54 to 4.92) | 1.48 |
| median of the ratios | | | 1.48 |

| ordered | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 9.18 (7.24 to 15.99) | 4.40 (3.74 to 5.02) | 2.09 |
| screen | 2.09 (1.75 to 2.44) | 1.79 (1.50 to 2.18) | 1.17 |
| gradient | 2.88 (2.48 to 3.43) | 2.36 (2.06 to 3.23) | 1.22 |
| still | 7.54 (6.12 to 11.22) | 3.45 (3.02 to 3.99) | 2.19 |
| fractal | 6.77 (5.60 to 7.68) | 4.54 (4.06 to 5.02) | 1.49 |
| median of the ratios | | | 1.49 |

| diffusion | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 14.75 (11.83 to 23.01) | 4.51 (3.87 to 5.69) | 3.27 |
| screen | 2.51 (2.30 to 3.11) | 1.84 (1.52 to 2.23) | 1.36 |
| gradient | 3.45 (3.02 to 4.58) | 2.39 (1.94 to 2.77) | 1.44 |
| still | 12.50 (9.47 to 16.45) | 3.18 (2.86 to 3.94) | 3.94 |
| fractal | 8.66 (7.57 to 13.26) | 4.61 (4.03 to 6.31) | 1.88 |
| median of the ratios | | | 1.88 |

| ffmpeg usual | seconds | against bbgif diffusion |
|---|---|---|
| camera | 25.94 (20.66 to 39.81) | 5.76 |
| screen | 2.35 (1.86 to 2.86) | 1.28 |
| gradient | 3.97 (3.23 to 4.41) | 1.66 |
| still | 19.48 (15.15 to 23.98) | 6.13 |
| fractal | 11.37 (8.75 to 16.25) | 2.47 |
| median | | 2.47 |

ffmpeg decoding and scaling alone: camera 4.32, screen 1.69, gradient 2.01, still 3.22, fractal 4.16

load before the runs: median 3.43, highest 5.30

### From raw frames, one processor (`taskset -c 0`): seconds, median (lowest to highest) of 10 runs

| none | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 6.81 (5.51 to 9.71) | 0.74 (0.65 to 0.77) | 9.23 |
| screen | 0.41 (0.38 to 0.47) | 0.23 (0.22 to 0.31) | 1.76 |
| gradient | 0.65 (0.54 to 0.84) | 0.44 (0.40 to 0.51) | 1.47 |
| still | 5.12 (3.50 to 6.16) | 0.44 (0.41 to 0.52) | 11.72 |
| fractal | 2.78 (2.25 to 4.60) | 0.61 (0.57 to 0.89) | 4.54 |
| median of the ratios | | | 4.54 |

| ordered | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 7.94 (5.90 to 11.67) | 0.94 (0.84 to 1.04) | 8.49 |
| screen | 0.50 (0.46 to 0.58) | 0.33 (0.30 to 0.39) | 1.53 |
| gradient | 0.80 (0.69 to 1.01) | 0.67 (0.59 to 0.87) | 1.20 |
| still | 4.95 (3.54 to 7.67) | 0.68 (0.64 to 0.79) | 7.31 |
| fractal | 2.98 (2.64 to 5.37) | 0.85 (0.77 to 0.99) | 3.52 |
| median of the ratios | | | 3.52 |

| diffusion | ffmpeg | bbgif | ratio |
|---|---|---|---|
| camera | 14.03 (11.71 to 24.28) | 1.09 (0.98 to 1.14) | 12.83 |
| screen | 1.05 (0.91 to 1.20) | 0.43 (0.40 to 0.53) | 2.42 |
| gradient | 1.56 (1.24 to 1.89) | 0.80 (0.77 to 0.92) | 1.96 |
| still | 11.30 (8.57 to 15.30) | 0.78 (0.73 to 0.83) | 14.46 |
| fractal | 4.72 (3.76 to 6.42) | 0.91 (0.86 to 0.98) | 5.17 |
| median of the ratios | | | 5.17 |

| ffmpeg default | seconds | against bbgif diffusion |
|---|---|---|
| camera | 13.19 (12.38 to 17.12) | 12.06 |
| screen | 0.86 (0.70 to 1.06) | 1.97 |
| gradient | 2.24 (1.57 to 2.48) | 2.80 |
| still | 11.39 (9.12 to 16.46) | 14.57 |
| fractal | 5.47 (4.64 to 7.64) | 5.99 |
| median | | 5.99 |

load before the runs: median 1.05, highest 1.25

### Quality, size and memory

Each cell is ffmpeg / `bbgif`.

#### none: ffmpeg / bbgif

| clip | PSNR dB | difference | MB | size | soft PSNR | OkLab error | after blur | flicker | peak MB |
|---|---|---|---|---|---|---|---|---|---|
| camera | 28.30 / 30.62 | +2.32 | 15.81 / 13.05 | -17 % | 31.2 / 35.1 | 4.12 / 4.54 | 1.501 / 1.500 | 1.43 / 0.57 | 234 / 153 |
| screen | 51.80 / 50.29 | -1.50 | 1.73 / 1.35 | -22 % | 60.0 / 60.0 | 0.04 / 0.09 | 0.006 / 0.008 | 0.01 / 0.01 | 183 / 148 |
| gradient | 41.01 / 42.56 | +1.55 | 8.59 / 6.66 | -23 % | 43.2 / 46.1 | 0.26 / 0.30 | 0.129 / 0.134 | 0.53 / 0.42 | 185 / 152 |
| still | 28.07 / 30.67 | +2.61 | 5.50 / 1.78 | -68 % | 30.5 / 34.6 | 4.11 / 4.52 | 1.760 / 1.756 | 0.88 / 0.15 | 221 / 148 |
| fractal | 30.87 / 35.74 | +4.88 | 10.79 / 7.53 | -30 % | 34.1 / 41.4 | 1.51 / 1.38 | 0.555 / 0.412 | 0.51 / 0.19 | 223 / 151 |
| median | | +2.32 | | -23 % | | | | | |

#### ordered: ffmpeg / bbgif

| clip | PSNR dB | difference | MB | size | soft PSNR | OkLab error | after blur | flicker | peak MB |
|---|---|---|---|---|---|---|---|---|---|
| camera | 28.28 / 29.78 | +1.50 | 15.91 / 15.29 | -4 % | 31.2 / 36.3 | 4.17 / 5.60 | 1.521 / 1.185 | 1.44 / 1.24 | 240 / 155 |
| screen | 48.49 / 49.66 | +1.17 | 1.80 / 1.47 | -18 % | 53.3 / 60.4 | 0.13 / 0.10 | 0.044 / 0.008 | 0.01 / 0.01 | 182 / 148 |
| gradient | 40.82 / 41.56 | +0.74 | 9.70 / 9.67 | -0 % | 43.3 / 48.2 | 0.28 / 0.39 | 0.126 / 0.084 | 0.51 / 0.45 | 185 / 151 |
| still | 28.05 / 29.91 | +1.86 | 5.60 / 4.79 | -14 % | 30.5 / 36.2 | 4.16 / 5.44 | 1.767 / 1.249 | 0.88 / 0.69 | 224 / 149 |
| fractal | 30.84 / 34.77 | +3.93 | 11.47 / 8.58 | -25 % | 34.1 / 42.4 | 1.55 / 1.77 | 0.556 / 0.329 | 0.53 / 0.23 | 225 / 151 |
| median | | +1.50 | | -14 % | | | | | |

#### diffusion: ffmpeg / bbgif

| clip | PSNR dB | difference | MB | size | soft PSNR | OkLab error | after blur | flicker | peak MB |
|---|---|---|---|---|---|---|---|---|---|
| camera | 27.99 / 29.53 | +1.54 | 18.39 / 15.34 | -17 % | 32.4 / 38.3 | 4.64 / 5.95 | 0.964 / 0.618 | 3.63 / 1.80 | 295 / 155 |
| screen | 51.78 / 50.20 | -1.58 | 1.73 / 1.39 | -20 % | 60.3 / 60.9 | 0.04 / 0.09 | 0.005 / 0.007 | 0.01 / 0.01 | 183 / 148 |
| gradient | 40.79 / 41.55 | +0.76 | 9.02 / 9.98 | +11 % | 44.3 / 50.0 | 0.28 / 0.38 | 0.105 / 0.050 | 0.55 / 0.51 | 187 / 154 |
| still | 27.73 / 29.46 | +1.73 | 10.48 / 4.08 | -61 % | 31.9 / 38.2 | 4.76 / 6.11 | 1.075 / 0.656 | 2.95 / 0.78 | 284 / 149 |
| fractal | 30.61 / 34.84 | +4.23 | 11.86 / 8.89 | -25 % | 35.5 / 45.0 | 1.73 / 1.73 | 0.376 / 0.160 | 0.89 / 0.37 | 248 / 151 |
| median | | +1.54 | | -20 % | | | | | |

#### ffmpeg default against bbgif diffusion: ffmpeg / bbgif

| clip | PSNR dB | difference | MB | size | soft PSNR | OkLab error | after blur | flicker | peak MB |
|---|---|---|---|---|---|---|---|---|---|
| camera | 26.73 / 29.53 | +2.80 | 21.53 / 15.34 | -29 % | 32.5 / 38.3 | 6.72 / 5.95 | 0.728 / 0.618 | 6.92 / 1.80 | 296 / 155 |
| screen | 50.87 / 50.20 | -0.67 | 1.79 / 1.39 | -23 % | 61.8 / 60.9 | 0.05 / 0.09 | 0.004 / 0.007 | 0.02 / 0.01 | 182 / 148 |
| gradient | 38.21 / 41.55 | +3.33 | 12.12 / 9.98 | -18 % | 45.8 / 50.0 | 0.49 / 0.38 | 0.053 / 0.050 | 0.79 / 0.51 | 201 / 154 |
| still | 26.44 / 29.46 | +3.02 | 16.86 / 4.08 | -76 % | 32.3 / 38.2 | 7.16 / 6.11 | 0.694 / 0.656 | 6.50 / 0.78 | 285 / 149 |
| fractal | 29.20 / 34.84 | +5.65 | 15.41 / 8.89 | -42 % | 36.0 / 45.0 | 2.73 / 1.73 | 0.200 / 0.160 | 2.04 / 0.37 | 251 / 151 |
| median | | +3.02 | | -29 % | | | | | |

- **soft PSNR**: after a 5x5 blur of both sides. It shows what the eye averages, so banding counts. Higher is better.
- **OkLab error**: mean squared error in OkLab times 10,000, per pixel and after the blur. Lower is better.
- **flicker**: mean change between neighbouring frames where the source stands still. Lower is better.

### Two ways to measure colour

ffmpeg's palette filters choose colours in OkLab, a space made to follow the eye. PSNR counts red, green and blue alike. `bbgif` uses a sum of both distances, so it is favoured by PSNR and slightly behind in OkLab error per pixel: 4.54 against 4.12 on the camera clip without dithering. After the blur it is level or better in OkLab too, except on the screen recording, and without dithering on the gradient clip. As a cross-check, Pillow's median cut gave 29.3 dB on the camera clip without dithering, between ffmpeg's 28.3 and 30.6 here.

### Looking at the pictures

Enlarged crops of source, ffmpeg and `bbgif` were compared by eye for all clips, and differences of neighbouring frames for camera, still and gradient.

- Without dithering both sides show bands in soft areas.
- With ordered dithering `bbgif` breaks the bands up; ffmpeg at `bayer_scale=5` hardly dithers.
- With diffusion `bbgif` shows fewer bands on the gradient clip than `atkinson`, and clearly less flicker on the still clip. In dark smooth areas single brighter dots can be seen when enlarged, on both sides.
- Text on the screen recording looks the same.

## How it works

1. **Counting.** Every worker counts pixels in its own histogram with 6 bits per channel. A cell also sums the low bits, so its average colour is exact.
2. **Colour table.** Splitting by variance (after Wu, 1991) gives 255 colours, then k-means (Lloyd) improves them in at most 24 rounds. The distance is RGB plus OkLab. A clip with at most 255 colours keeps them exactly and is not dithered.
3. **Lookup.** The nearest entry is worked out once for each of the 262,144 cells. An exact table is looked up by full colour instead.
4. **Drawing.** Diffusion uses the two-row Sierra weights and passes on 81 % of the error. Ordered dithering chooses between the two entries on either side of the wanted colour with an 8x8 Bayer pattern.
5. **Only what changed.** A pixel keeps the colour on the screen when that is about as good as the best entry (`--hold`). This makes files smaller and calmer; with `--hold 0` the diffusion files are up to twice as large (still clip: 8.2 MB instead of 4.1 MB). Only the rectangle that changed is written, with one index for "unchanged".
6. **LZW.** An unchanged pixel may be coded as "unchanged" or as its own index, whichever continues the current match.

**All cores.** A row of a frame needs only the same row of the frame before. A worker therefore starts on the next frame as soon as the one before is a row ahead. The file is the same, byte for byte, for any number of threads.

**Bounded memory.** The single table for the whole clip needs only the histogram, about 4 MB per worker plus 8 MB, whatever the length. The frames are needed a second time for drawing:

- `--in FILE`: the file is mapped and read twice. Mapped pages count as resident memory, but the system can take them back.
- Standard input: up to `--memory` MB of raw frames (default 512) stay in memory, the rest goes to a temporary file that is already unlinked.
- `--table frame` needs no second pass.

Camera clip repeated ten times, 1,440 frames, 995 MB raw (one run each):

| | time | peak memory |
|---|---|---|
| `bbgif`, standard input, `--memory 0` | 6.5 s | 97 MB |
| `bbgif`, standard input, `--memory 128` | 4.9 s | 202 MB |
| `bbgif`, standard input, default | 3.5 s | 582 MB |
| ffmpeg, `dither=none` | 47.3 s | 1,379 MB |

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build gif.main -o bbgif
blood test libs/gif --release
```

The second line runs only the tests of this package. Without `--release` they pass too, but take longer.

Measuring (needs ffmpeg, Pillow, numpy; about two hours; the clips take several hundred MB):

```
bash libs/gif/bench/media.sh media
python3 libs/gif/bench/speed.py ./bbgif media speed_raw.json raw 10     # also: job, one
python3 libs/gif/bench/opponent.py media opponent.json
python3 libs/gif/bench/compare.py ./bbgif media compare.json
python3 libs/gif/bench/check.py ./bbgif media
python3 libs/gif/bench/report.py libs/gif/results                            # the tables above
```

Raw results, with every single run, are in `libs/gif/results/`. After the timing runs the lookup for exact tables was added. None of the five clips uses it: all 30 files made from them with either colour table are byte for byte the same before and after, and the time did not change in a short comparison. Commands ran in turn, after one round of warm-up that is not counted. The clips are not in the repository; their checksums are.

## Faults found in Blood

- No wrong result was traced to the compiler or the standard library. The faults met on the way were in this code.
- `blood fmt` is not there yet ("formatting is not implemented yet").
- `blood test` stops a test after 30 s and builds without optimisation by default. A test that made many tables ran into that limit; it was made smaller.
- Rows of the shared screen are copied number by number through atomics, because plain memory cannot be shared between a worker that writes one row and one that reads another. This costs a little time.
- Not a fault, but a trap that was avoided: a worker that starts parallel work inside parallel work might pick up another outer job while it waits. Here that could have made a worker wait for itself, so nested work stays on one thread.

## Limits

- Input is raw RGB24 only. Decoding, scaling and transparency in the source are left out on purpose.
- The gain in the whole job depends on the clip: 1.2 to 1.4 times on screen recording and gradients, where decoding is nearly everything.
- GIF counts time in hundredths of a second. Frames are rounded so that the clip does not drift; many viewers slow down anything above 50 frames per second.
- The lookup has 6 bits per channel. Two entries closer than that can be confused, which probably explains most of the 1.5 dB on the screen recording. Clips with at most 255 colours are not affected.
- Workers wait for each other by spinning. On a busy machine that wastes processor time.
- When making a GIF fails, an incomplete output file can remain.
- The clips are generated. Real camera footage was not tested, nor was Windows. On a Mac with an M4 the tool works and is 1.7 to 27 times faster than ffmpeg from raw frames: [linux-tools-on-mac.md](linux-tools-on-mac.md).
