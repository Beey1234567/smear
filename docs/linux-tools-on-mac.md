# The Linux tools on the Mac

28 December 2026. MacBook Air, M4 (4 performance and 6 efficiency cores), 16 GB, macOS 27.3.1. Blood v0.0.25, ffmpeg 9.0.2 built for ARM with Apple's codecs, LAME 3.100 and mpg123 from Homebrew.
`bbmp4`, `bbgif`, `bbmkv`, `bbloud`, `bbhls` and `bbmp3` were written and measured on Linux with x86-64 processors. This is what holds on ARM.

## Answer

1. **All six build and work without a change to a tool.** Two tests failed, both because of the limit of 30 s for a test; the tests were changed, not the programs.
2. **No wrong result was found** in 780 comparisons with ffmpeg, mpg123 and Apple's ImageIO, and no crash with 2.2 million damaged files.
3. **The bytes are the same as on Linux.** `scripts/same-bytes.py` makes its inputs itself and lists 93 checksums; all 93 were equal on a Linux machine on 28 December. On the Mac the list is the same for 1, 3 and 10 threads.
4. **Much faster than the best ffmpeg command:** measuring loudness 20 to 22 times, listing packets 44 times, writing MP3 6.4 times, GIFs from raw frames 1.7 to 27 times, levelling 2.5 to 8 times, reading MP3 2.1 times.
5. **Files of a gigabyte gain little.** Joining, HLS and TS to MP4 are 1.15 to 1.5 times faster, `pack` 2.1 times. On Linux it was 2 to 5 times. Here writing the file takes nearly all of the time: `dd` alone needs 0.52 s for what `bbmp4 pack` does in 0.53 s.
6. **Losses:** `bbmkv` is level with ffmpeg on large files (0.97 and 0.94 times, slightly slower). With one thread, `bbgif` is slower than ffmpeg in five of fifteen cases (0.68 to 0.85 times, on the screen recording and the gradient), and `bbloud` needs as much processor time as ffmpeg where the limiter works.
7. **GIFs from a 4K file** are 1.6, 1.9 and 3.8 times faster than ffmpeg. Decoding on ten cores is the fastest way for both; the decoder of the chip takes up to three times as long, but as little as a sixth of the processor time.
8. **Efficiency cores help where threads take the next free piece of work:** `bbloud` and writing MP3 become 1.45 to 1.6 times faster from 4 to 10 threads. Ten threads are 4.4 to 6 times as fast as one.
9. **In `bbgif` they can cost time.** Its workers wait for each other in a loop that keeps the core busy. On a quiet Mac 10 threads are as fast as 8. While other programs were at work, drawing took 0.40 s with 10 threads and 0.19 s with 6.
10. Apple's own codecs in ffmpeg do not change the picture: `mp3_at` is half as fast as ffmpeg's own decoder. `aac_at` makes AAC to AAC twice as fast, for both sides.

## Building and tests

| Tool | Build | Tests, `--release` | Tests without optimisation |
|---|---|---|---|
| `bbmp4` | 3.0 s | 32 of 32 | 32 of 32 |
| `bbgif` | 1.4 s | 9 of 9 | **8 of 9**, repaired: 10 of 10 |
| `bbmkv` | 1.1 s | 24 of 24 | 24 of 24 |
| `bbloud` | 1.2 s | **17 of 18**, repaired: 18 of 18 | 18 of 18 after the repair |
| `bbhls` | 1.7 s | 23 of 23 | 23 of 23 |
| `bbmp3` | 1.1 s | 10 of 10 | 10 of 10 |

- **`bbloud`, "damaged headers never stop the program"** ran into the limit of 30 s. It writes more than 3,000 small files with `Fs.write`, which waits until each is on the disk. That takes about 10 ms on macOS. The test now uses `Fs.write_atomic`, which does not wait; all tests of the package take 3 s. No tool writes its output with `Fs.write`.
- **`bbgif`, "the bytes do not depend on the number of threads"** took 178 s without optimisation (8 s with it). Nearly all of that is the search for the nearest colour, in vectors of eight numbers, for one table per frame. It is now two tests, and the one with a table for each frame has 4 frames and one kind of dithering instead of 20 and three. How long the old test takes on Linux was not recorded.

## Correctness

| Tool | Compared with | Result | On Linux |
|---|---|---|---|
| `bbmp4` packet lists | ffprobe, 45 generated files | 35 equal, 10 explained, 0 not | 48 files: 29 and 19 |
| `bbmp4` cut, sound | packets of the source, decoding; 180 jobs | 174 right, 5 refused (no sound), 1 wrong only for the script | generated files all right |
| `bbmp4` join | up to 100 files, H.264 and HEVC | 16 of 16 right, 8 of 8 that do not fit refused | the same |
| `bbmp4` pack | 45 files | 43 right, 2 explained | 46 and 2 of 48 |
| `bbmkv` | `ffmpeg -c copy`, 34 files | 34 right | 69 of 69 |
| `bbmkv` times | exact times, 18 files | largest error 0.000 ms; ffmpeg 1.0 ms | the same |
| `bbhls make` | ffmpeg's segments, 156 lines | 96 same, 42 as the source, 18 explained | 164: 106, 40, 18 |
| `bbhls mp4` | `ffmpeg -c copy`, 67 streams and playlists | 55 same, 12 explained | 70: 57 and 13 |
| `bbgif` | ffmpeg and ImageIO read 15 GIFs | same pixels, count and times in both; same bytes with 1 and 10 threads, from a file and from a pipe | Pillow instead of ImageIO |
| `bbloud` measuring | `ebur128`, 30 clips | loudness within 0.04 LU from 32 kHz up (0.05 at 22 kHz, 0.21 at 8 kHz, explained in [loudness.md](loudness.md)), true peak within 0.02 dB | the same |
| `bbloud` levelling | `ebur128`, 6 files | within 0.005 LU with a gain, 0.021 LU with the limiter; true peak at most 0.017 dB over | the same |
| `bbmp3` reading | ffmpeg and mpg123, 88 files by LAME | all lengths equal, largest error 1.4e-6 (limit 6.1e-5) | 9.3e-6 |
| `bbmp3` writing | decoded by ffmpeg and mpg123, 72 files | no message, exact lengths, same bytes with 1 and 10 threads | the same |

- **The one "wrong" cut** is `h264_ac3.mp4` from 2.5 to 4.25 s. The test tone repeats every 0.8 s, so its AC-3 packets do too, and `check_cut.py` takes the first place in the source where the 72 packets fit. They fit in five places, and the third one is at the right time, 2.0 s.
- "Explained" are the kinds of difference that [mp4.md](mp4.md) and [hls.md](hls.md) name; the files are the same ones as on Linux.
- PSNR of the GIFs, `bbgif` minus ffmpeg with the same kind of dithering: +2.3 dB without (median of five clips), +1.5 dB ordered, +1.5 dB diffusion, as on Linux. Files are 22, 14 and 20 % smaller. As on Linux, the screen recording is about 1.1 dB worse without dithering and with diffusion, and the gradient clip with diffusion is 13 % larger.

- **Damaged files:** the `fuzz` programs of four tools ran for 50 s each, one process, on small files made here: `bbmp4` 796,000 inputs, `bbmkv` 992,000, `bbhls` 324,000, `bbmp3` 67,000. No crash, no input over 0.05 s. This is a short look, not the hour of the reports.

**Not run:** the FATE files and the conformance streams (only generated inputs were asked for); HEVC from x265 (from Apple's encoder instead), VP9, Opus and the files of mkvmerge, because this ffmpeg has no encoders for them and mkvmerge is not here; playing in GStreamer; ViSQOL and PEAQ for `bbmp3`; the scripts that need numpy, scipy or Pillow, among them the test signals of the EBU. `scripts/mac-check.py` does the main comparisons of the last kind without these libraries.

## Speed

Medians of five runs with the range. "Faster" and "slower" mean more than 10 % between the medians, "equal" less. Times faster are against the best ffmpeg command that gives the right result, printed in bold.

"One thread" is not one core: macOS cannot bind a program to a core. ffmpeg uses several threads for reading, filtering and writing in all of these commands. For a comparison per core the processor seconds count.

### `bbmp4`

| Job | bbmp4 | ffmpeg | Times faster | Processor s | Memory MB | Linux |
|---|---|---|---|---|---|---|
| List 258,751 packets | 0.015 s (0.015 to 0.015) | **0.652** (0.650 to 0.763), ffprobe | 44, faster | 0.01 / 0.65 | 8 / 36 | 45 |
| Join ten files to 1.09 GB | 0.457 s (0.444 to 0.479) | **0.554** (0.550 to 0.578) | 1.21, faster | 0.20 / 0.52 | 8 / 33 | 2.4 |
| `pack` 1.09 GB | 0.530 s (0.459 to 0.554) | **1.106** (1.031 to 1.234), `+faststart` | 2.1, faster | 0.21 / 0.43 | 6 / 29 | 4.5 |

`bbmp4` works on one core in all jobs.

### `bbmkv`

| Job | bbmkv | ffmpeg, small probe | ffmpeg | Times faster | Processor s | Memory MB | Linux |
|---|---|---|---|---|---|---|---|
| 72 Mbit/s, 1.09 GB | 0.414 s (0.386 to 0.430) | **0.400** (0.392 to 0.414) | 0.508 (0.495 to 0.509) | 0.97, equal | 0.20 / 0.28 | 8 / 21 | 0.83 |
| Film, 1 hour, 1.09 GB | 0.497 s (0.492 to 0.517) | **0.468** (0.462 to 0.478) | 0.469 (0.466 to 0.522) | 0.94, equal | 0.33 / 0.64 | 42 / 39 | 2.6 |
| Small packets, 1 hour, 70 MB | 0.111 s (0.110 to 0.111) | 0.330 (0.324 to 0.337) | **0.317** (0.316 to 0.327) | 2.9, faster | 0.11 / 0.47 | 44 / 37 | 8.1 |

ffmpeg reads, writes and copies in several threads, `bbmkv` does not. It needs half the processor time for the film and gains nothing by it, because both wait for the file system. As on Linux, `bbmkv` puts the headers in front and ffmpeg here does not. In the first set of runs, without a pause between them, single runs of `bbmkv` on the first file took up to 1.46 s and its median was 0.84 s against 0.53 s; ffmpeg had such runs on other files.

### `bbhls`

| Job | bbhls | One thread | `-f segment` or plain copy | `-f hls` or large reads | Times faster | Processor s | Memory MB | Linux, in memory |
|---|---|---|---|---|---|---|---|---|
| MP4 to TS segments | 0.483 s (0.441 to 0.943) | 0.489 (0.401 to 0.976) | 0.810 (0.555 to 1.973) | **0.733** (0.475 to 1.750) | 1.5, faster | 0.34 / 0.55 | 53 / 1138 | 3.8 |
| MP4 to fMP4 segments | 0.443 s (0.425 to 0.534) | 0.540 (0.466 to 0.599) | **0.562** (0.540 to 0.856) | 0.797 (0.561 to 1.032) | 1.27, faster | 0.40 / 0.41 | 20 / 402 | 5.2 |
| TS to MP4 | 0.552 s (0.490 to 0.726) | 0.527 (0.514 to 1.163) | 0.676 (0.627 to 0.852) | **0.633** (0.621 to 1.442) | 1.15, faster | 0.79 / 0.87 | 150 / 37 | 2.1 |

The ranges overlap. An earlier set of runs without a pause between them gave 1.13, 1.10 and 1.22 times, so for TS segments anything from 1.1 to 1.5 is possible.

**Why the large files gain so little here.** On Linux the first table of [hls.md](hls.md) was measured in memory. macOS has no such folder without changing the system, so everything went to the SSD's file system. There `dd` takes 0.41 to 0.52 s to write 1.09 GB, whatever the number of threads. All tools and ffmpeg come within 0.1 to 0.3 s of that. After many such files in a row single runs took up to 3 s; the numbers above are from a second set with a pause of 2 s before each run, and both sets are in the raw results.

### `bbloud`

One hour of sound, stereo, 48 kHz: `talk` has 16 bits and needs only a gain, `music` has 24 bits and needs the limiter.

| Job | bbloud | One thread | ffmpeg | Times faster | One thread, by processor time | Processor s | Memory MB | Linux |
|---|---|---|---|---|---|---|---|---|
| Measure `talk` | 0.201 s (0.168 to 0.214) | 0.943 (0.904 to 0.966) | **4.407** (4.304 to 4.507), two halves; 12.452 `ebur128` | 22, faster | 8.7 | 1.51 / 8.15 | 130 / 34 | 34 |
| Measure `music` | 0.210 s (0.198 to 0.265) | 0.897 (0.844 to 1.230) | **4.287** (4.115 to 5.367); 12.184 | 20, faster | 8.9 | 1.51 / 7.92 | 156 / 34 | 33 |
| Level `talk` | 0.567 s (0.483 to 0.815) | 1.737 (1.700 to 1.769) | **4.730** (4.582 to 4.960) | 8.3, faster | 5.1 | 2.62 / 8.88 | 181 / 33 | 14 |
| Level `music` | 2.277 s (2.241 to 2.622) | 10.183 (10.018 to 10.325) | **5.796** (5.742 to 5.961) | 2.5, faster | 1.05, equal | 16.36 / 10.63 | 349 / 33 | 4.4 to 5.7 |
| AAC to AAC, 3 minutes, `aac_at` on both sides | 1.008 s (0.998 to 1.073) | | **1.117** (1.110 to 1.143); 2.320 with ffmpeg's own AAC | 1.11, faster | | 1.43 / 1.91 | 92 / 31 | 1.0 |

On one thread levelling `music` takes 1.76 times as long as ffmpeg by the clock, because ffmpeg then still runs its two halves side by side. The limiter had to take away up to 10.6 dB from this clip, which is much. ffmpeg's limiter settings were looked for beforehand and are not in its time, as on Linux.

### `bbmp3`

| Job | bbmp3 | One thread | Others | Times faster | Processor s | Memory MB | Linux |
|---|---|---|---|---|---|---|---|
| 1 hour of MP3 to WAV | 0.495 s (0.377 to 0.511) | 1.002 (0.973 to 1.164) | **ffmpeg in 10 parts 1.050** (0.880 to 1.886); ffmpeg 2.112 (2.097 to 2.135); mpg123 2.159; ffmpeg with `mp3_at` 4.098 (3.848 to 4.266) | 2.1, faster; 4.3 against one ffmpeg | 1.58 / 7.82, 4.08 | 16 / 134, 14 | 5.5; 14 |
| 10 minutes of WAV to MP3, 128 kbit/s | 0.364 s (0.356 to 0.389) | 2.192 (2.190 to 2.246) | **LAME `-q 9` 2.316** (2.307 to 2.345); `-q 7` 2.314; default 4.399 (4.396 to 4.467) | 6.4, faster; 12 against LAME's default | 3.23 / 2.31 | 59 / 3 | 4.6; 7.3 |

Apple has no MP3 encoder, and this ffmpeg is built without LAME, so the `lame` program was the opponent. On one thread writing is equal to LAME's quickest setting (1.06 times). The WAV file has 691 MB; from 4 threads on writing it down sets the pace.

### `bbgif`

144 frames of 640x360 from raw frames.

| Clip, dithering | bbgif | One thread | ffmpeg | Times faster | One thread | Processor s | Memory MB |
|---|---|---|---|---|---|---|---|
| camera, none | 0.153 s (0.146 to 0.171) | 0.707 (0.707 to 0.708) | 2.638 (2.637 to 2.666) | 17, faster | 3.7, faster | 1.10 / 3.00 | 264 / 248 |
| camera, ordered | 0.202 s (0.180 to 0.337) | 0.738 (0.734 to 0.741) | 2.891 (2.873 to 2.909) | 14, faster | 3.9, faster | 1.56 / 3.25 | 262 / 257 |
| camera, diffusion | 0.236 s (0.227 to 0.246) | 1.233 (1.230 to 1.246) | 5.962 (5.910 to 5.971) | 25, faster | 4.8, faster | 1.89 / 6.34 | 265 / 361 |
| screen, none | 0.076 s (0.073 to 0.093) | 0.257 (0.256 to 0.260) | 0.204 (0.201 to 0.206) | 2.7, faster | **0.79, slower** | 0.53 / 0.28 | 242 / 173 |
| screen, ordered | 0.119 s (0.107 to 0.178) | 0.305 (0.304 to 0.316) | 0.207 (0.205 to 0.211) | 1.7, faster | **0.68, slower** | 0.91 / 0.32 | 242 / 178 |
| screen, diffusion | 0.146 s (0.107 to 0.170) | 0.496 (0.494 to 0.499) | 0.683 (0.680 to 0.695) | 4.7, faster | 1.4, faster | 1.10 / 0.83 | 242 / 176 |
| gradient, none | 0.098 s (0.087 to 0.128) | 0.413 (0.412 to 0.415) | 0.352 (0.349 to 0.356) | 3.6, faster | **0.85, slower** | 0.72 / 0.44 | 251 / 175 |
| gradient, ordered | 0.144 s (0.127 to 0.184) | 0.498 (0.497 to 0.500) | 0.370 (0.368 to 0.374) | 2.6, faster | **0.74, slower** | 1.12 / 0.51 | 256 / 177 |
| gradient, diffusion | 0.179 s (0.166 to 0.186) | 0.940 (0.940 to 0.944) | 0.788 (0.786 to 0.797) | 4.4, faster | **0.84, slower** | 1.43 / 1.07 | 256 / 178 |
| still, none | 0.117 s (0.111 to 0.131) | 0.501 (0.500 to 0.503) | 2.075 (2.067 to 2.099) | 18, faster | 4.1, faster | 0.83 / 2.31 | 245 / 226 |
| still, ordered | 0.188 s (0.163 to 0.199) | 0.598 (0.595 to 0.601) | 2.284 (2.274 to 2.294) | 12, faster | 3.8, faster | 1.40 / 2.52 | 251 / 232 |
| still, diffusion | 0.178 s (0.173 to 0.212) | 0.933 (0.931 to 0.934) | 4.843 (4.834 to 4.892) | 27, faster | 5.2, faster | 1.38 / 5.16 | 247 / 344 |
| fractal, none | 0.146 s (0.141 to 0.164) | 0.659 (0.658 to 0.660) | 1.301 (1.297 to 1.309) | 8.9, faster | 2.0, faster | 1.05 / 1.60 | 251 / 223 |
| fractal, ordered | 0.195 s (0.177 to 0.202) | 0.724 (0.723 to 0.728) | 1.496 (1.481 to 1.496) | 7.7, faster | 2.1, faster | 1.48 / 1.80 | 252 / 232 |
| fractal, diffusion | 0.210 s (0.193 to 0.217) | 1.075 (1.075 to 1.081) | 2.278 (2.261 to 2.284) | 11, faster | 2.1, faster | 1.62 / 2.59 | 252 / 273 |

Medians over the clips: 8.9 without dithering, 7.7 ordered, 11 with diffusion; on Linux with 4 processors 12, 10 and 16. With one thread 2.0, 2.1 and 2.1; on Linux 4.5, 3.5 and 5.2. ffmpeg gains more from the M4 than `bbgif` does, see "What would be worth doing". ffmpeg's palette filters use one core, so its column is good for both comparisons.

The whole job from the 4K file (12 s, H.264, diffusion):

| Clip | bbgif | ffmpeg | Times faster | Linux | Decoding on the chip: bbgif | ffmpeg | Chip decodes and scales: bbgif | ffmpeg |
|---|---|---|---|---|---|---|---|---|
| camera | 1.953 s (1.948 to 1.994) | **7.409** (7.377 to 7.474) | 3.8, faster | 3.3 | 5.408 | 8.427 | 4.076 | 8.112 |
| screen | 0.903 s (0.841 to 0.975) | **1.416** (1.390 to 1.435) | 1.6, faster | 1.4 | 3.140 | 3.364 | 2.658 | 3.037 |
| fractal | 1.976 s (1.968 to 2.053) | **3.814** (3.789 to 3.818) | 1.9, faster | 1.9 | 5.235 | 5.378 | 3.861 | 5.419 |

ffmpeg decodes and scales on both sides. ffmpeg's own decoder on ten cores is quicker than the chip, which needs 2.4 to 3.8 s for these 360 frames of 4K whatever comes behind it. But the chip leaves the cores free: with it the camera clip costs `bbgif` 2.7 processor seconds instead of 15.5. On a busy Mac or on battery that can be the better choice. `scale_vt` has no Lanczos filter, so its pictures are slightly different.

## The efficiency cores

The same job with 1 to 10 threads (`BLOOD_THREADS`), median seconds of five runs. macOS seems to put the first threads on the four performance cores: up to four the time falls almost in step.

| Threads | 1 | 2 | 4 | 6 | 8 | 10 |
|---|---|---|---|---|---|---|
| `bbloud` measure, 1 hour | 0.845 | 0.439 | 0.251 | 0.207 | 0.183 | 0.172 |
| `bbloud` level with limiter, 1 hour | 10.13 | 5.78 | 3.55 | 3.00 | 2.48 | 2.30 |
| `bbmp3` encode, 10 minutes | 2.186 | 1.111 | 0.587 | 0.477 | 0.405 | 0.365 |
| `bbmp3` decode, 1 hour | 0.956 | 0.514 | 0.461 | 0.440 | 0.443 | 0.406 |
| `bbgif`, camera, diffusion | 1.233 | 0.645 | 0.337 | 0.285 | 0.242 | 0.243 |
| `bbhls make --ts`, 1.09 GB | 0.504 | 0.512 | 0.654 | 0.491 | 0.495 | 0.493 |
| `bbhls mp4`, 1.09 GB | 0.482 | 0.464 | 0.473 | 0.483 | 0.465 | 0.458 |
| Processor time of `bbmp3` encode | 2.19 | 2.21 | 2.28 | 2.80 | 3.11 | 3.33 |

- **`bbloud` and `bbmp3`** let each thread take the next free block. A slow core then simply does fewer blocks, and nothing waits but the very end. Six efficiency cores add 46 to 61 % to the speed of four performance cores.
- **`bbhls`** uses at most four threads, and the file system sets the pace anyway. Nothing to gain or lose.
- **`bbmp4` and `bbmkv`** use one thread.
- **`bbgif`** does two things that suit equal cores. It splits the colour table evenly, one share per thread, so all wait for the slowest core. And a worker that draws a frame follows the one before it, row by row, and asks again and again whether the next row is ready. A worker on an efficiency core, or one that has to give its core to another program, then holds up all behind it.

The stages of `bbgif` on the camera clip with diffusion, from `--stats`, median of five runs:

| Threads | 1 | 4 | 6 | 8 | 10 |
|---|---|---|---|---|---|
| Colour table, quiet Mac | | 85 ms | 80 ms | 65 ms | 57 ms |
| Drawing, quiet Mac (load 3 to 4) | | 231 ms | 186 ms | 156 ms | 163 ms |
| Colour table, busy Mac | 311 ms | 94 ms | 89 ms | | 70 ms |
| Drawing, busy Mac (load about 5) | 903 ms | 244 ms | 192 ms | | **395 ms** (339 to 483) |

## What would be worth doing for ARM

Not done here, by the rules of this step:

1. **`bbgif`: fewer drawing threads, or waiting without a loop.** On the busy Mac 6 threads draw twice as fast as 10, on the quiet one 8 are as fast as 10. This is the only place found where all cores cost time.
2. **`bbgif`: smaller shares for the colour table**, taken as each thread gets free. At most some 20 ms of 240 are to be had.
3. **Vectors.** The programs calculate with 256 bits at a time, which is one step with AVX2 and two on ARM. One thread of the M4 needs as long as one of the EPYC for writing MP3 (2.19 against 2.21 s, not the same clip). Whether other vector sizes help was not tried.
4. **Large files:** nothing in the tools. The time goes into writing through the file system.

## The change to `smear`

Video without a matrix tag now counts as BT.709 from 1280 pixels of width **or** 720 lines up; it was 720 lines only, so an untagged film of 1280x536 was taken for BT.601. `blood test --release smear`: 27 of 27. `scripts/check-colour.py`: 28 of 28, with three new kinds of files: 1280x536 untagged and tagged BT.601, and 1278x718 untagged.

## How it was measured

- `scripts/mac-tools.py` runs the commands of a job in turns, and the one that starts changes. One round warms up, five count. Before each run the old output is removed, `sync` is called and the input is read, so that it is in the page cache.
- Times, processor time and highest memory come from `wait4` for each process; for commands that run side by side the memory is added up.
- A job starts when the load is below 3; after ten minutes of waiting it starts anyway. That happened once, with the camera clip from 4K (load 5 to 15). This job and three others that ran at a load of up to 7 were repeated later; the tables have the repeated runs (`speed-quiet.jsonl`), the first ones are in `speed.jsonl`. During the runs in the tables the load was 2 to 9, part of it from the runs themselves. The Mac was never idle: the load was 2 to 5 without our runs. From 15:33 on another job of this project worked and timed on the same Mac too, which the times of its files show. All runs of `bbmp4`, `bbmkv`, `bbhls`, `bbloud` and `bbmp3` were over by then; those of `bbgif` were not. The narrow ranges of the `bbgif` runs in the tables say that it hardly disturbed them, but the other job's times may have suffered from these runs.
- The runs of `bbmp4`, `bbmkv`, `bbhls`, `bbloud` and `bbmp3` were on battery, from 48 % down to 27 %, those of `bbgif` in the tables mostly on mains (the screen clip from raw frames on battery at 20 %). Low power mode was off. `pmset -g therm` showed no warning. The MacBook Air has no fan; the temperature was not measured.
- Inputs: `scripts/mac-media.sh`. They are half as long as on Linux where the report there has 2 GB, to spare the disk. The columns "Linux" are from the reports of the tools: 4 processors, ffmpeg 6.1.1, other clips for sound. They show the direction, not a comparison of the machines.

## Commands

In the root of the repository, with `blood` and an ffmpeg with x264 and Apple's codecs on `PATH`; `W` is a work folder:

```sh
for t in "mp4.cli.main bbmp4" "gif.main bbgif" "mkv.cli.main bbmkv" "loud.main bbloud" "hls bbhls" "mp3.main bbmp3"; do
    set -- ${=t}; blood build $1 -o W/bin/$2
done
for p in mp4 gif mkv loud hls mp3; do blood test "libs/$p" --release; blood test "libs/$p"; done

python3 scripts/same-bytes.py W/bin W/same W/same-bytes.txt      # the comparison with Linux

zsh scripts/mac-samples.sh W/samples
python3 -I libs/mp4/tools/compare.py W/bin/bbmp4 mp4_compare.json W/samples/gen/*
python3 -I libs/mp4/tools/check_cut.py W/bin/bbmp4 W/w mp4_cut.json W/samples/gen/*
python3 -I libs/mp4/tools/check_join.py W/bin/bbmp4 W/w mp4_join.json parts W/samples/parts
python3 -I libs/mp4/tools/check_pack.py W/bin/bbmp4 W/w mp4_pack.json W/samples/gen/*
python3 -I libs/mkv/tools/compare.py W/bin/bbmkv W/w mkv_gen.json W/samples/mkv/*
python3 -I W/roundtrip.py W/bin/bbmkv W/w mkv_roundtrip.json     # libs/mkv/tools/roundtrip.py without mkvmerge, Opus and MP3
python3 libs/hls/tools/check_make.py W/bin/bbhls hls_make_1s.jsonl 1 W/samples/gen/*      # and 6
python3 libs/hls/tools/check_mp4.py W/bin/bbhls hls_mp4.jsonl W/samples/ts/*.ts W/samples/ts/*.m2ts W/samples/ts/*/index.m3u8

for g in sound big parts film gif; do zsh scripts/mac-media.sh $g W/m; done
ffmpeg -i W/m/big.mp4 -c copy W/m/big.ts                         # the same for big.mkv, and long.mkv from long.mp4
clang -O2 -fobjc-arc scripts/apple-gif.m -framework Foundation -framework ImageIO -framework CoreGraphics -o W/bin/apple-gif
for t in gif loud mp3; do python3 scripts/mac-check.py $t W/m W/bin W/w check-$t.jsonl; done
python3 scripts/mac-tools.py mp4 mkv hls loud mp3 gif threads W/m W/bin speed.jsonl
```

`W/roundtrip.py` is made by

```sh
sed -e 's/for program in ("ffmpeg", "mkvmerge")/for program in ("ffmpeg",)/' -e 's/("libopus", 48000), //; s/, ("libmp3lame", 44100)//' libs/mkv/tools/roundtrip.py
```

Every ffmpeg command is in the field `command` of `speed.jsonl`, `speed-rest.jsonl` (large files, with a pause before each run) and `speed-quiet.jsonl`. All raw results are in [linux-tools-on-mac-runs](linux-tools-on-mac-runs).

### The same bytes on both platforms

All six tools should write the same bytes everywhere: they use whole numbers, or plain floating point sums and products whose order does not depend on the threads. To compare, run on Linux in the root of the repository

```sh
python3 scripts/same-bytes.py BIN_DIR WORK_DIR same-bytes-linux.txt
diff docs/linux-tools-on-mac-runs/same-bytes-mac.txt same-bytes-linux.txt
```

`BIN_DIR` holds the six programs built there. The script needs Python 3.8 and nothing else. It makes its inputs itself: H.264 from uncompressed blocks, silent AAC, an MP4 and an MKV file around them, chords with noise, and coloured frames. Each line of the list has the SHA-256, the size and the command or file. If a line that begins with `input` differs, the comparison says nothing about the tools. If the input is the same and an output is not, the line names the command.

## Not known

- Whether the bytes are the same on Linux, until somebody runs the script there.
- Other Macs: chips with another mix of cores, a Mac with a fan, one that is idle.
- Real recordings. All inputs are generated.
- Speed on a disk in memory, where the difference between the tools and ffmpeg would show. On Linux it did.
- Why single runs with large files took three times as long now and then. The pause of 2 s made it rare.
- Why ffmpeg's palette filters gain more from this processor than `bbgif`. The width of the vectors is a guess.
