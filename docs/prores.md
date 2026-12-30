# ProRes in Blood: `bbprores`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine, shared with others).

## Answer

1. **All fixed checks pass, also with Apple's own decoder**: a Mac plays all six test files. Its samples differ from ffmpeg's by at most one step, except in the last column of the file with an odd width (853x479), where the difference is up to 89 steps.
2. **Writing 422 HQ on 4 cores is 2.5 to 2.7 times as fast as ffmpeg's fastest ProRes command**, in the median over nine real clips in 1080p and 4K; the mark was 1.5. The files have the same size (3.0 % larger at most) and a PSNR that is 0.2 to 2.1 dB higher.
3. That fastest command is `prores_ks -q:v N`, not the usual `prores_aw`, against which the factor is 3.5.
4. **Reading on 4 cores is 2.6 times as fast** as ffmpeg's best setting for each clip, and 2.2 times when the frames are written to a file. The mark was 1.3.
5. One thread against one thread: writing 2.9 times, reading 2.4 times as fast. The gate was 1.1.
6. All 255 files written in a mix of sizes, profiles, colours and pictures are decoded by ffmpeg without a message and with the right tags. Samples are at most 1 step of 10 bits from ffmpeg's, on our files and on 174 of ffmpeg's; 2 steps were allowed.
7. The inverse transform uses less than 5 % of every error limit in annex A of RDD 36.
8. The bytes are the same for 1, 2 and 4 threads. Reading 4K to a file takes 30 MB of memory (ffmpeg 690 MB).
9. One hour of damaged files, 8.9 million of them in memory and 390,508 through the real program, caused no crash and no hang. The slowest took 0.27 s, and no process needed more than 96 MB.
10. The standalone encoder handles progressive pictures. Interlaced encoding, transparency, ProRes RAW and audio fall outside that test.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| One core against ffmpeg with one thread (gate) | reported | neither reaches 1.1 times its speed | encoder 2.89 times (clips from 2.53 to 2.99), decoder 2.35 times (2.09 to 2.70): gate passed |
| Our files, at least 150 combinations, odd sizes included | all | any left wrong after repair | 255 of 255: pass |
| Decoded samples against ffmpeg's decoder | at most 2 steps of 10 bit | any larger difference | at most 1 step, on 174 files of ffmpeg and 255 of ours: pass |
| Accuracy test of RDD 36, annex A | within the limits | | below 5 % of each limit: pass |
| Encode on 4 cores, 422 HQ, median, files at most 5 % larger and PSNR at most 0.2 dB lower | 1.5 times faster | below 1.1 | 2.66 times against `prores_ks -q:v 2`, 2.45 against `-q:v 4`, 3.51 against `prores_aw`; lowest clip 2.15. Size -1.2 to +3.0 %, PSNR +0.16 to +3.63 dB: pass |
| Decode on 4 cores, 422 HQ | 1.3 times faster | below 1.0 | 2.59 times; lowest clip 2.25: pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal on all nine clips, by file and by pipe: pass |
| Damaged files, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 9.2 million inputs, no crash, slowest 0.27 s, at most 96 MB: pass |
| Apple's own decoder on a Mac | plays | | plays six of six files, at most 1 step from ffmpeg except the last column at an odd width: pass |

## Commands

```
bbprores encode --size WxH --fps N[/D] [--profile proxy|lt|422|hq|4444] [--bitrate MBIT | --quant N]
                [--color bt709|bt601-525|bt601-625|bt2020|pq|hlg] [--threads N] IN.yuv|- -o OUT.mov
bbprores decode IN.mov [--bits 10|12] [--no-alpha] [--threads N] -o OUT.yuv|-
```

`encode` reads raw frames, yuv422p10le, or yuv444p10le for 4444, and writes progressive frames. Without `--bitrate` a frame gets about the size that Apple's white paper names for the profile, less when the picture needs less. `--bitrate` sets another target in Mbit/s, `--quant` one quantization index for everything. Without `--color` the colours are BT.709, or BT.601 up to 768x576.

`decode` reads all six kinds of ProRes 422 and 4444, progressive and interlaced (the fields are woven into frames). Frames come out as yuv422p10le or yuv444p10le, with `--bits 12` as the 12 bit formats. If there is transparency, it follows as a fourth plane; `--no-alpha` leaves it out. Both commands print one line of JSON to the standard error output.

## For other packages

`prores.Line` and `prores.Crew` take frames one after the other and give finished ones back in the same order, in both directions; the comment at the top of `libs/prores/film.blood` shows the few lines that are needed. `prores.Decoder.frame` and `prores.Encoder.frame` do one frame on the calling thread.

## How it works

- **Frames are the unit of work.** No ProRes frame needs another one, so each thread takes the next whole frame. At most two more frames than there are threads are in memory. When the output is a regular file, the threads write into it themselves, one row of macroblocks at a time, so the samples of a frame never leave the cache before the system copies them.
- **Transform:** the method of Arai, Agui and Nakajima (1988) in 32 bit floating point, eight blocks side by side, one in each lane of a vector. The coefficients of a slice lie in the file ordered by frequency and then by block, which is just this order.
- **Reading codes:** one look into a table gives a run, a level, its sign and the codes that follow. A code depends on the one before it, so the processor has to wait after each. Therefore luma is read side by side with chroma.
- **Writing codes:** a bit mask finds the coefficients that are not zero, and a table has the finished words.
- **Choosing the size:** about a hundred slices of a frame are encoded at one scale, and again where that says the target is. Between two scales some slices take one and some the other. All slices of a frame otherwise have the same scale, which gives the smallest error for a size.
- **Matrices:** the default ones of RDD 36, all 4, for every profile. The profiles differ only in their target size.

Written from SMPTE RDD 36:2022 and the QuickTime File Format. No source of FFmpeg or another codec was read.

## Speed

Seconds, median (lowest to highest) of 10 runs after a warm-up. All commands for a clip ran in turn, with nothing else running, on input in memory (`/dev/shm`) and with the old output removed before each run. For every ffmpeg encoder our files got the size of its file through `--bitrate`, so the quality is compared at equal size. ffmpeg chose its number of threads by itself unless a number is given. The machine is shared: single runs differ by up to twice, for both sides, so small differences between clips mean nothing.

The nine clips have 60 frames of 1080p or 20 frames of 4096x2160. PSNR is ffmpeg's average over all components, computed with ffmpeg's decoder.

### Times faster than ffmpeg, medians over the clips

| | all clips | 1080p | 4K | lowest to highest clip |
|---|---|---|---|---|
| Encode, 4 cores, against `prores_ks -q:v 2` | 2.66 | 2.67 | 2.66 | 2.40 to 2.86 |
| Encode, 4 cores, against `prores_ks -q:v 4` | 2.45 | 2.44 | 2.74 | 2.15 to 2.85 |
| Encode, 4 cores, against `prores_aw` | 3.51 | 3.61 | 3.51 | 3.11 to 3.91 |
| Encode, one thread each, against `prores_ks -q:v 2` | 2.89 | 2.68 | 2.97 | 2.53 to 2.99 |
| Decode, 4 cores, against ffmpeg's best setting for each clip | 2.59 | 2.58 | 2.91 | 2.25 to 3.09 |
| Decode, 4 cores, frames written to a file | 2.15 | 2.04 | 2.33 | 1.81 to 2.35 |
| Decode, one thread each | 2.35 | 2.26 | 2.67 | 2.09 to 2.70 |

### Encoding on 4 cores: seconds, size and quality

| clip | ffmpeg | seconds | MB | PSNR | ours | MB | size | PSNR |
|---|---|---|---|---|---|---|---|---|
| aspen | ks_q2 | 1.027 (0.849 to 1.172) | 83.5 | 60.38 | 0.396 (0.276 to 0.480) | 83.5 | -0.0 % | +0.91 dB |
| aspen | ks_q4 | 0.753 (0.671 to 0.963) | 52.5 | 55.93 | 0.323 (0.239 to 0.351) | 53.2 | +1.2 % | +1.14 dB |
| aspen | aw | 1.333 (1.275 to 1.568) | 83.3 | 59.17 | 0.340 (0.318 to 0.443) | 83.3 | -0.0 % | +2.09 dB |
| kayak | ks_q2 | 0.948 (0.770 to 1.015) | 78.5 | 60.49 | 0.369 (0.299 to 0.548) | 79.6 | +1.3 % | +1.04 dB |
| kayak | ks_q4 | 0.733 (0.638 to 0.904) | 48.4 | 56.08 | 0.299 (0.260 to 0.524) | 49.4 | +2.1 % | +1.19 dB |
| kayak | aw | 1.338 (1.223 to 1.713) | 83.1 | 59.66 | 0.402 (0.310 to 0.635) | 83.2 | +0.1 % | +2.30 dB |
| riverbed | ks_q2 | 1.109 (0.944 to 1.364) | 106.3 | 60.06 | 0.404 (0.364 to 0.611) | 105.7 | -0.5 % | +1.87 dB |
| riverbed | ks_q4 | 0.926 (0.827 to 1.219) | 70.4 | 54.82 | 0.431 (0.366 to 0.569) | 70.7 | +0.4 % | +1.80 dB |
| riverbed | aw | 1.244 (1.122 to 1.983) | 82.0 | 56.29 | 0.355 (0.318 to 0.639) | 82.7 | +0.8 % | +2.33 dB |
| skater | ks_q2 | 0.678 (0.629 to 0.793) | 44.5 | 63.50 | 0.237 (0.228 to 0.313) | 45.8 | +3.0 % | +1.63 dB |
| skater | ks_q4 | 0.506 (0.463 to 0.533) | 22.3 | 58.12 | 0.178 (0.173 to 0.207) | 22.2 | -0.5 % | +0.16 dB |
| skater | aw | 0.826 (0.768 to 0.870) | 63.0 | 68.02 | 0.266 (0.222 to 0.343) | 62.3 | -1.1 % | +3.63 dB |
| touchdown | ks_q2 | 0.927 (0.870 to 1.174) | 79.1 | 59.58 | 0.326 (0.294 to 0.429) | 78.7 | -0.4 % | +0.91 dB |
| touchdown | ks_q4 | 0.721 (0.646 to 0.833) | 43.1 | 55.24 | 0.274 (0.229 to 0.423) | 43.2 | +0.1 % | +0.65 dB |
| touchdown | aw | 1.259 (1.191 to 1.434) | 82.7 | 59.67 | 0.339 (0.301 to 0.492) | 81.9 | -0.9 % | +1.26 dB |
| tractor | ks_q2 | 0.968 (0.920 to 1.203) | 112.4 | 59.99 | 0.399 (0.381 to 0.461) | 113.0 | +0.5 % | +1.99 dB |
| tractor | ks_q4 | 0.853 (0.798 to 0.961) | 76.3 | 54.76 | 0.350 (0.299 to 0.388) | 77.0 | +0.9 % | +1.84 dB |
| tractor | aw | 1.237 (1.155 to 1.403) | 82.9 | 55.01 | 0.330 (0.292 to 0.455) | 84.3 | +1.7 % | +2.79 dB |
| chimera01 | ks_q2 | 1.575 (1.419 to 1.847) | 148.7 | 59.93 | 0.591 (0.506 to 0.771) | 147.5 | -0.8 % | +2.09 dB |
| chimera01 | ks_q4 | 1.340 (1.244 to 1.658) | 95.5 | 54.48 | 0.489 (0.422 to 0.704) | 95.6 | +0.0 % | +1.97 dB |
| chimera01 | aw | 1.980 (1.819 to 2.315) | 116.2 | 55.98 | 0.567 (0.490 to 0.842) | 116.3 | +0.1 % | +3.06 dB |
| chimera08 | ks_q2 | 1.890 (1.556 to 2.250) | 133.8 | 60.09 | 0.691 (0.579 to 1.026) | 132.5 | -0.9 % | +1.94 dB |
| chimera08 | ks_q4 | 1.623 (1.343 to 2.332) | 84.1 | 54.74 | 0.710 (0.462 to 1.157) | 83.7 | -0.5 % | +1.56 dB |
| chimera08 | aw | 2.384 (2.192 to 3.782) | 109.7 | 56.10 | 0.679 (0.488 to 1.060) | 108.4 | -1.2 % | +3.42 dB |
| chimera12 | ks_q2 | 1.715 (1.582 to 2.045) | 121.0 | 60.07 | 0.715 (0.581 to 0.929) | 121.7 | +0.5 % | +1.84 dB |
| chimera12 | ks_q4 | 1.496 (1.191 to 1.773) | 73.5 | 54.94 | 0.546 (0.474 to 0.738) | 74.4 | +1.2 % | +1.19 dB |
| chimera12 | aw | 2.497 (2.331 to 2.661) | 117.2 | 58.86 | 0.649 (0.592 to 0.801) | 118.1 | +0.7 % | +2.75 dB |

### Decoding: seconds

| clip | ffmpeg auto | 4 slices | 4 frames | ours | ffmpeg, 1 thread | ours, 1 thread | ffmpeg to a file | ours to a file |
|---|---|---|---|---|---|---|---|---|
| aspen | 0.672 (0.602 to 0.814) | 0.750 (0.533 to 1.199) | 0.728 (0.611 to 0.798) | 0.250 (0.211 to 0.437) | 1.641 (1.548 to 1.733) | 0.749 (0.692 to 0.893) | 0.701 (0.569 to 0.795) | 0.343 (0.279 to 0.507) |
| kayak | 0.674 (0.554 to 0.879) | 0.841 (0.534 to 1.022) | 0.760 (0.542 to 1.127) | 0.263 (0.226 to 0.571) | 1.676 (1.596 to 1.746) | 0.751 (0.666 to 0.786) | 0.731 (0.620 to 1.093) | 0.358 (0.295 to 0.523) |
| riverbed | 0.666 (0.566 to 1.292) | 0.701 (0.645 to 0.940) | 0.756 (0.576 to 0.969) | 0.262 (0.215 to 0.371) | 1.796 (1.659 to 1.969) | 0.764 (0.712 to 0.794) | 0.761 (0.684 to 0.988) | 0.381 (0.245 to 0.546) |
| skater | 0.547 (0.444 to 0.633) | 0.605 (0.436 to 0.746) | 0.552 (0.459 to 0.598) | 0.211 (0.183 to 0.275) | 1.384 (1.268 to 1.499) | 0.664 (0.575 to 0.700) | 0.585 (0.502 to 0.731) | 0.322 (0.228 to 0.425) |
| touchdown | 0.714 (0.589 to 0.882) | 0.696 (0.565 to 1.025) | 0.718 (0.583 to 0.926) | 0.229 (0.208 to 0.381) | 1.787 (1.696 to 1.863) | 0.695 (0.654 to 0.729) | 0.780 (0.675 to 1.070) | 0.361 (0.235 to 0.460) |
| tractor | 0.565 (0.513 to 0.635) | 0.566 (0.515 to 0.694) | 0.565 (0.516 to 0.635) | 0.231 (0.211 to 0.282) | 1.634 (1.598 to 1.714) | 0.712 (0.649 to 0.746) | 0.598 (0.552 to 0.628) | 0.278 (0.241 to 0.334) |
| chimera01 | 1.180 (0.981 to 1.378) | 1.199 (0.949 to 1.788) | 1.216 (0.968 to 1.773) | 0.406 (0.326 to 0.568) | 2.767 (2.587 to 3.218) | 1.024 (0.993 to 1.085) | 1.258 (1.123 to 1.633) | 0.541 (0.379 to 0.813) |
| chimera08 | 1.105 (0.914 to 2.056) | 1.254 (1.043 to 1.623) | 1.176 (1.024 to 1.546) | 0.492 (0.360 to 0.572) | 2.670 (2.535 to 3.006) | 1.000 (0.905 to 1.056) | 1.252 (1.043 to 1.542) | 0.551 (0.416 to 0.948) |
| chimera12 | 1.255 (1.025 to 1.595) | 1.284 (1.051 to 1.689) | 1.285 (1.092 to 1.746) | 0.406 (0.347 to 0.912) | 2.848 (2.717 to 3.049) | 1.123 (1.022 to 1.202) | 1.263 (1.097 to 1.679) | 0.538 (0.473 to 0.857) |

### Processor time and memory, medians over the clips

| | processor seconds, 1080p | 4K | peak memory in MB, 1080p | 4K |
|---|---|---|---|---|
| encode, ffmpeg ks_q2 | 3.43 | 5.99 | 194 | 501 |
| encode, ours at ks_q2 | 1.32 | 2.39 | 75 | 247 |
| encode, ffmpeg aw | 4.60 | 8.33 | 299 | 933 |
| encode, ours at aw | 1.22 | 2.22 | 75 | 240 |
| decode, ffmpeg auto | 2.10 | 3.64 | 232 | 600 |
| decode, ours | 0.89 | 1.46 | 61 | 241 |
| decode, ffmpeg auto, to a file | 2.22 | 3.79 | 243 | 691 |
| decode, ours, to a file | 1.21 | 1.80 | 14 | 30 |

What this does not show:

- ffmpeg run several times side by side on parts of a clip was not measured. For the same work it needs 2.5 times our processor time, so it could not win that way.
- Where the frames go to a file, more of the time is the system's own copying, which no decoder can shorten.

## Quality of all profiles

Our files against those of ffmpeg's encoders with their default settings, at the size of ffmpeg's file: 12 frames of the six clips in 1080p, median (lowest to highest). Higher is better for ours. In all 48 comparisons both measures are higher (`bench/profiles.py`, `results/profiles.txt`).

| Profile | against | size | PSNR | SSIM |
|---|---|---|---|---|
| proxy | `prores_ks` | -2.0 to +3.7 % | +1.6 dB (+0.5 to +5.0) | +1.1 dB (+0.4 to +1.9) |
| proxy | `prores_aw` | -2.4 to +3.1 % | +1.1 dB (+0.1 to +1.8) | +0.6 dB (+0.1 to +0.9) |
| lt | `prores_ks` | -1.3 to +1.9 % | +1.9 dB (+1.4 to +5.2) | +1.6 dB (+0.9 to +2.5) |
| lt | `prores_aw` | +0.0 to +2.2 % | +1.7 dB (+0.6 to +3.1) | +1.2 dB (+0.5 to +1.4) |
| 422 | `prores_ks` | -0.4 to +2.0 % | +2.2 dB (+1.1 to +4.6) | +1.6 dB (+0.9 to +2.2) |
| 422 | `prores_aw` | -0.4 to +2.1 % | +2.2 dB (+0.7 to +2.8) | +1.1 dB (+0.6 to +1.7) |
| hq | `prores_ks` | -2.6 to +2.0 % | +2.8 dB (+0.9 to +5.4) | +1.7 dB (+0.8 to +4.9) |
| hq | `prores_aw` | -2.9 to +4.0 % | +2.4 dB (+1.1 to +3.7) | +1.7 dB (+1.0 to +3.4) |

Where it comes from was not taken apart. What the files show: in one frame of `tractor` `prores_ks` uses scales from 1 to 12 for its slices and `prores_aw` from 1 to 6, `bbprores` only 8 and 9; and both ffmpeg encoders use a matrix that is coarser for fine detail, up to 7 instead of 4. Both measures compare numbers, not what the eye sees, and nobody has looked at the pictures.

## Correctness

`bench/check.py` compares with ffmpeg in both directions.

- **Files of ffmpeg:** `prores_ks` and `prores_aw`, every profile, progressive and both field orders, 4:2:2, 4:4:4 and transparency with 8 and 16 bits, slices of 1 to 8 macroblocks, 11 sizes from 16x16 to 1920x1080, generated and real pictures. 180 were asked for. `prores_aw` crashed with a segmentation fault for 6 of them (interlaced frames of 1280x720; in earlier runs also of 176x144) and wrote no file. The other 174 are right.
- **Our files:** 17 sizes from 1x1 to 2048x1080, five profiles, three pictures and settings each, six kinds of colours and eight frame rates. Size, number of frames, length, rate, kind, colours and field order are checked with ffprobe, and ffmpeg must decode without a warning.

Three things in files of `prores_ks` do not follow RDD 36 and are accepted all the same: 4:4:4 frames that call themselves version 0; transparency for 16 rows where the last slices have fewer; and the last bits of the transparency cut off when they do not fill a byte.

ffmpeg's decoder keeps samples 4 away from both ends of the range (4 to 1019 of 10 bits). RDD 36 allows this in 7.5.1, and `bbprores` does the same.

Unit tests (`blood test --release libs/prores`, 4 seconds) hold annex A with its random numbers, the code words of the document, planes and frames there and back, damaged planes and frames, and the comparison of threads.

## Damaged files

Seeds are nine small files of all kinds (`bench/seeds.sh`). Bits, bytes and pieces were changed, cut out, repeated or put in between, mostly in headers, tables and the beginning of slices.

| Test, all three at the same time for one hour | Inputs | Result |
|---|---|---|
| `fuzz`, two processes, everything in memory; every third input also with three threads that write to a file | 8,851,306 | no crash, both ways agree, slowest 0.103 s, 95 MB |
| The real `bbprores decode` with 1, 2 or 4 threads, to a file or `/dev/null` | 390,508 | status 0, or 1 with a message, slowest 0.27 s, 15 MB |

89 % of the inputs were refused with a message. Of the others a quarter gave the same frames as before, and the rest gave other pictures without a message: ProRes has no check sums, so a changed coefficient cannot be noticed. A short run before had found one undamaged file of ffmpeg that was refused (cut bits, see above); that was repaired.

Frames above 16384 samples in one direction or 8192x8192 in all are refused, and a frame must have at least 11 bytes for each slice that it claims, before memory is taken for its samples.

## Clips

| Clip | Source | Format | Terms |
|---|---|---|---|
| aspen, kayak, touchdown | NTIA/ITS, "Aspen", "RedKayak", "TouchdownPass" | 1080p, 4:2:2, 8 bit | research only, owner to be named |
| riverbed, tractor | Taurus Media Technik, "Riverbed", "Tractor", distributed by TU München | 1080p, 4:2:0, 8 bit | "No restrictions", "No Copyright" in its readme |
| skater | Jim Skinner, "Skater227" | 1080p, 4:2:0, 10 bit, once ProRes HQ | CC BY-SA 4.0 |
| chimera01, 08, 12 | Netflix, "Chimera" | 4096x2160, 4:2:2, 10 bit | Netflix gives its test clips under CC BY-NC-ND 4.0; the link for these three is broken |

All from https://media.xiph.org. `bench/fetch.sh` gets the parts that were used and makes yuv422p10le of them; checksums are in `results/clips.txt`. Only the three from Netflix are 4:2:2 with 10 bits from the start.

Two other clips were measured first and then replaced together with their results, because their owners allow them for work on technology standards only: "CrowdRun" of SVT and "v1_texture" of Intel. The clips are not in the repository.

## Running it

In the root of the repository, with Blood 0.0.25:

```
(cd prores && blood build -o ../bbprores)
blood test --release libs/prores
```

Measuring needs ffmpeg and numpy. `CLIPS` is a folder with the raw clips:

```
libs/prores/bench/fetch.sh URL FRAME_BYTES FIRST COUNT CLIPS/NAME
python3 libs/prores/bench/opponent.py CLIPS skater 1920x1080 30 libs/prores/results/opponent/skater.json 3
python3 libs/prores/bench/speed.py ./bbprores CLIPS skater 1920x1080 30 libs/prores/results/speed/skater.json 10
python3 libs/prores/bench/speed_table.py libs/prores/results/speed
python3 libs/prores/bench/check.py decode ./bbprores libs/prores/results/decode_check.txt CLIPS
python3 libs/prores/bench/check.py encode ./bbprores libs/prores/results/encode_check.txt CLIPS
libs/prores/bench/threads.sh ./bbprores CLIPS
libs/prores/bench/seeds.sh ./bbprores SEEDS
(cd prores && blood build prores.fuzz.main -o ../fuzz) && ./fuzz SEEDS FIRST_NUMBER COUNT SECONDS
python3 -I libs/prores/bench/hostile.py ./bbprores SEEDS 3600 5 libs/prores/results/damaged/processes.json
```

Every single run is in `libs/prores/results/`.

## Refused

- ProRes RAW, other codecs, bitstream versions above 1.
- MOV files through a pipe, in both directions.
- For writing: interlaced frames, transparency, 4444 XQ, raw input that is not a whole number of frames. After a cut in a pipe the complete frames are kept and the status is 1.
- A damaged slice ends the decoding with a message and status 1. The frames before it are written. ffmpeg goes on in that case.

## Not known

- **Whether the usual editors play our files.** ffmpeg, our own decoder and Apple's decoder on a Mac have read them.
- How the reader does on files made by Apple or by cameras. All files here came from ffmpeg or from us.
- How the lower profiles look. They use the same flat matrices as HQ, and only PSNR and SSIM were measured.
- Whether an editor minds that a frame can miss its target size by about 3 %, or that easy pictures stay far below it.
- Edit lists are not followed: `decode` gives every frame of the first ProRes track.
- Speed on other processors, on ARM, with more than 4 cores and with slow disks.

## Faults found in Blood

- `blood check` accepts a call of a closure parameter inside `scope { }`, and `blood build` then refuses it ("BIR ownership rule UseUninit: reading from an uninitialized or already-moved slot"). The threads are therefore started in both commands separately.
- An array type cannot have a named constant as its length, so 4096 is written out many times.
- `std.simd` has no functions for shuffles, for the bits of a float, or for `min` and `max` of unsigned 16 bit numbers. Writing the lanes out by hand gives good machine code.
- No wrong result was traced to the compiler or the standard library.

## What ffmpeg does (measured before the codec was written, except for two clips)

60 frames of 1920x1080 or 20 of 4096x2160, yuv422p10le, 422 HQ. Input and output in memory. Median of 3 runs (`ks auto`: one run; chimera12: 2 runs). `riverbed` and `tractor` were measured after the codec, as replacements for two other clips. `libs/prores/bench/opponent.py` holds the commands.

- `aw` is `prores_aw`, the same as `prores`; `ks` is `prores_ks`. `q1`, `q2`, `q4` are `-q:v` with that number. `t1` is one thread, `auto` ffmpeg's own choice.
- `null` writes no frames (`-f null`), the others give them out as raw video.

Encoding, 422 HQ, frames per second (MB for the clip, PSNR of all components)

| | aspen | kayak | riverbed | skater | touchdown | tractor | chimera01 | chimera08 | chimera12 |
|---|---|---|---|---|---|---|---|---|---|
| aw t1 | 14.1 (83, 59.2) | 14.7 (83, 59.7) | 15.4 (82, 56.3) | 20.8 (63, 68.0) | 13.7 (83, 59.7) | 12.9 (83, 55.0) | 3.3 (116, 56.0) | 3.1 (110, 56.1) | 2.9 (117, 58.9) |
| aw auto | 48.6 (83, 59.2) | 47.4 (83, 59.7) | 37.8 (82, 56.3) | 62.8 (63, 68.0) | 47.3 (83, 59.7) | 39.6 (83, 55.0) | 8.9 (116, 56.0) | 9.1 (110, 56.1) | 8.3 (117, 58.9) |
| ks q1 t1 | 17.1 (123, 65.4) | 17.3 (117, 65.5) | 16.2 (147, 65.5) | 21.5 (64, 68.6) | 14.8 (121, 64.9) | 15.5 (154, 65.4) | 4.1 (208, 65.4) | 4.0 (191, 65.5) | 3.7 (179, 65.4) |
| ks q1 auto | 55.1 (123, 65.4) | 62.1 (117, 65.5) | 44.5 (147, 65.5) | 71.2 (64, 68.6) | 48.9 (121, 64.9) | 26.3 (154, 65.4) | 11.7 (208, 65.4) | 12.2 (191, 65.5) | 9.7 (179, 65.4) |
| ks q2 t1 | 22.8 (84, 60.4) | 23.9 (79, 60.5) | 18.1 (106, 60.1) | 26.6 (44, 63.5) | 19.1 (79, 59.6) | 16.2 (112, 60.0) | 4.0 (149, 59.9) | 4.3 (134, 60.1) | 4.1 (121, 60.1) |
| ks q2 auto | 76.2 (84, 60.4) | 78.7 (79, 60.5) | 40.0 (106, 60.1) | 84.1 (44, 63.5) | 59.9 (79, 59.6) | 39.5 (112, 60.0) | 11.5 (149, 59.9) | 12.6 (134, 60.1) | 10.4 (121, 60.1) |
| ks q2 slice | 23.0 (84, 60.4) | 24.0 (79, 60.5) | 17.7 (106, 60.1) | 26.3 (44, 63.5) | 18.7 (79, 59.6) | 15.9 (112, 60.0) | 4.0 (149, 59.9) | 4.2 (134, 60.1) | 4.2 (121, 60.1) |
| ks q4 auto | 90.2 (53, 55.9) | 99.7 (48, 56.1) | 59.4 (70, 54.8) | 115.6 (22, 58.1) | 78.9 (43, 55.2) | 49.8 (76, 54.8) | 13.3 (96, 54.5) | 14.6 (84, 54.7) | 13.0 (74, 54.9) |
| ks auto | 17.8 (58, 55.4) | 18.7 (58, 55.5) | 13.2 (58, 52.4) | 20.3 (56, 65.4) | 13.9 (58, 56.6) | 11.6 (58, 50.9) | 3.4 (83, 52.4) | 2.9 (81, 52.6) | 2.9 (82, 55.1) |

Decoding the file of prores_aw, frames per second to rawvideo in /dev/null

| | aspen | kayak | riverbed | skater | touchdown | tractor | chimera01 | chimera08 | chimera12 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 39.2 | 37.7 | 33.4 | 44.0 | 33.0 | 31.7 | 7.5 | 7.8 | 7.0 |
| 4 slice | 117.5 | 113.7 | 51.1 | 100.5 | 71.5 | 51.4 | 17.8 | 16.7 | 12.4 |
| 4 frame | 115.6 | 119.1 | 53.0 | 115.4 | 84.3 | 66.7 | 17.5 | 18.2 | 13.4 |
| auto | 110.8 | 114.4 | 67.7 | 110.4 | 92.8 | 87.9 | 17.6 | 17.8 | 15.2 |
| 1 null | 40.8 | 38.8 | 33.5 | 44.9 | 34.0 | 33.0 | 7.9 | 8.2 | 7.5 |
| 4 slice null | 132.6 | 122.9 | 51.1 | 107.7 | 82.4 | 55.6 | 21.0 | 18.4 | 16.3 |
| 4 frame null | 130.3 | 122.8 | 55.9 | 110.9 | 88.9 | 61.1 | 15.5 | 18.7 | 16.0 |
| auto null | 121.2 | 115.2 | 59.0 | 117.1 | 80.9 | 84.2 | 19.0 | 19.2 | 17.4 |

What follows from it:

- The usual advice is `prores_aw` for speed and `prores_ks` for quality. **The fastest command is neither: it is `prores_ks` with `-q:v`**, which leaves out the search for the rate. It is up to 2.1 times as fast as `prores_aw`, 1.3 times in the median with `-q:v 2`, and the size then follows the picture instead of the target.
- `prores_ks` uses several threads only for whole frames here. With `-thread_type slice` it is as slow as with one.
- The decoder gains nothing certain from more than four threads.
- The machine is shared: the same command varies by 10 to 30 % between runs.

## ProRes HQ through the FFmpeg-compatible command

The `dropin` executable can now make a ProRes 422 HQ movie with signed little-endian PCM audio.

```
smear -y -i short.mp4 -c:v prores_ks -profile:v 3 -c:a pcm_s16le out.mov
```

This path takes one local MP4 or MOV input with progressive, limited-range, 8-bit H.264 4:2:0, constant frame rate, square pixels and even dimensions. Use `-an` to omit sound. Selected audio must be mono or stereo AAC-LC with a conventional channel layout and a sample rate below 65536 Hz. The command also accepts `-profile:v hq` and `-pix_fmt yuv422p10le`. Other profiles, explicit chroma positioning, filtering and trimming go to the installed FFmpeg.

Encoder workers expand luma to 10 bits and interpolate chroma vertically at quarter-pixel offsets. The HQ size target keeps a minimum quantization scale of 2 to avoid overspending on easy pictures. The standalone encoder retains its old defaults. The MOV writer interleaves 16-bit audio with video, indexes individual PCM frames and respects the AAC edit list including a partial final packet.

On 29 December 2026, Blood 0.0.25 on macOS arm64 and FFmpeg 9.0.2 produced the following results for the command above. The compatibility check ran with no FFmpeg in the native command's search path. Times are medians of four runs after warm-up.

| Five-second 1280×720 input at 30 fps | smear | FFmpeg |
|---|---:|---:|
| Wall time | 157 ms | 819 ms |
| File size | 33,755,898 bytes | 33,720,255 bytes |
| Video frames | 150 | 150 |
| Stereo PCM samples per channel at 48 kHz | 240,000 | 240,000 |
| SSIM against input in 8-bit 4:2:0 | 0.999398 | 0.999279 |
| PSNR against input converted to 10-bit 4:2:2 | 71.99 dB | 58.81 dB |

The PCM samples differed by 0.71 of a 16-bit step RMS. These measurements describe one fixture. Additional generated checks covered video-only output and a 526×322 clip at 24000/1001 fps with 56,007 mono samples at 44.1 kHz.
