# Sample rate and channels in Blood: `bbresample`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), one hour of generated sound, six real recordings.

## Answer

1. **All fixed checks pass, but a whole job that starts from an MP4 gains nothing.** One hour of 48 kHz stereo WAV becomes 16 kHz mono in 0.13 to 0.19 s on four processors. That is 4.7 to 5.1 times faster than the fastest single ffmpeg command found. The mark was 3.
2. Against the fastest ffmpeg command with a comparable filter (`soxr`) it is 5.2 to 5.4 times faster. Against four ffmpeg processes on parts of the file it is 2.4 to 3.0 times faster.
3. On one processor it is 1.3 times faster than ffmpeg's fastest command, and 5.6 times faster than the usual `-ar 16000 -ac 1`. The first gate asked for half of ffmpeg's speed.
4. **Two options make ffmpeg itself four times faster** at this job: `-max_size 65536`, and mixing to mono first with `pan`. For many users that is the easier gain.
5. **From AAC in MP4 ffmpeg alone wins.** Converting is only 12 to 19 % of that job, decoding is the rest. ffmpeg decoding into the pipe of `bbresample` takes 6 to 7 % longer than the usual ffmpeg command and 11 to 15 % longer than the best one. Four ffmpeg processes on parts of the file halve the time.
6. Quality: in floating point there is at least 8 dB less noise and aliasing than with ffmpeg's default, at every frequency. In 16 bit both sit on the noise of rounding and are equal within its scatter; above the edge of the band ffmpeg's default lets much more through (-22 dB against -111 dB at 105 %).
7. The length is always exact and the time offset is 0.0000 samples.
8. Between 44.1 and 48 kHz it is 2 times faster in 16 bit but only 1.1 times in 24 bit, and it uses more processor time than ffmpeg's default. Between odd rates such as 48,000 and 47,999 Hz it is **2.8 times slower**.
9. A clip of 10 s takes 3 ms instead of 48 ms, because ffmpeg is slow to start.
10. One hour of damaged files, 2.26 million runs: no crash, nothing over 0.23 s, at most 29 MB.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| First gate: one core of a trial against one core of ffmpeg | half as fast | slower | trial 0.74 to 0.81 s, ffmpeg 0.89 s at best and 1.14 s in the median with the best command known then: pass. Now 0.51 s against 0.69 s |
| Aliasing and noise, sines and sweep, 16 kHz mono and 44.1/48 kHz | not worse than ffmpeg's default at any frequency | more than 6 dB worse below 90 % of the band | floating point: at least 8 dB better everywhere. 16 bit: at most 0.2 dB worse at a sine and 1.3 dB in one window of the sweep, which is the scatter of rounding: pass |
| Length and time offset | exact, at most 1 output sample | anything else | exact, 0.0000 samples: pass |
| One hour 48 kHz stereo to 16 kHz mono, 4 processors, against ffmpeg's fastest single command of at least the same quality | 3 times faster | below 1.5 | 5.2 to 5.4 times against `soxr`, whose filter is comparable; 4.7 to 5.1 against the fastest of any quality: pass |
| The same against ffmpeg in four parts | reported | none | 2.4 to 2.6 times, 3.0 with the parts joined |
| Whole job from AAC in MP4 | reported | none | 6 to 15 % **slower** than ffmpeg alone |
| Broken WAV files, 1 hour | no crash, nothing over 5 s, at most 256 MB | a memory fault | 2,259,726 runs, no crash, slowest 0.22 s, at most 28.5 MB: pass |

ffmpeg's default filter is weaker than that of `bbresample`, so the fourth check could have been made against `soxr` only. Both numbers are given.

## Commands

```
bbresample IN.wav --rate 16000 --channels 1 -o OUT.wav
bbresample IN.wav --rate 48000 -o OUT.wav
bbresample IN.wav --format s16 --dither -o OUT.wav
ffmpeg -v error -i IN.mp4 -vn -f s16le - | \
  bbresample --in-rate 48000 --in-channels 2 --in-format s16 --rate 16000 --channels 1 - -o OUT.wav
```

In a script the pipe needs `set -o pipefail`: when ffmpeg stops half-way, `bbresample` cannot know that sound is missing.

What is not asked for stays as it is: without `--format` the output has the format of the input, while ffmpeg writes 16 bit into every WAV unless told otherwise. One line of JSON is the answer: rate, channels, format and number of frames.

- Input: WAV with 16, 24 or 32 bit whole numbers or 32 bit floating point, 1 to 8 channels, any whole rate from 8,000 to 192,000 Hz, `WAVE_FORMAT_EXTENSIBLE`, and RF64 or BW64 for files over 4 GB. Or raw samples of the same kinds from standard input.
- Output: WAV of the same kinds, RF64 when it is over 4 GB.
- `--dither` adds triangular noise of one step before rounding to whole numbers. The noise depends only on the place of the sample, so it is the same in every run.

## Speed

Seconds, median (lowest to highest) of 10 runs after a round of warm-up. The commands ran in turn and nothing else was running. All files were in memory (`/dev/shm`), and the old output was removed before every run. "Processor seconds" counts all processes of a command together; memory is that of the largest single process.

The sound is one hour, 48 kHz, stereo, 16 bit (691 MB), if nothing else is said.

### To 16 kHz mono, four processors

The speed of the machine changed during the day, so the main rows were timed twice: 10 runs, and later 20 runs. Processor seconds and memory are those of the second table where there is one.

| | first: seconds | first: times bbresample | second: seconds | second: times bbresample | processor seconds | memory MB |
|---|---|---|---|---|---|---|
| bbresample | 0.188 (0.159 to 0.200) | 1.00 | 0.127 (0.115 to 0.170) | 1.00 | 0.49 | 13 |
| ffmpeg usual | 5.000 (3.255 to 7.397) | 26.56 |  |  | 5.42 | 52 |
| ffmpeg fastest | 1.171 (0.752 to 1.477) | 6.22 | 0.601 (0.531 to 0.837) | 4.74 | 0.77 | 55 |
| ffmpeg fastest, soxr | 1.323 (0.799 to 2.029) | 7.03 | 0.697 (0.636 to 0.843) | 5.50 | 0.88 | 55 |
| ffmpeg fastest, soxr 16 | 1.255 (0.833 to 1.548) | 6.67 | 0.682 (0.585 to 0.877) | 5.39 | 0.86 | 55 |
| ffmpeg fastest, held on one processor | 0.954 (0.768 to 1.050) | 5.07 | 0.599 (0.563 to 0.687) | 4.73 | 0.60 | 55 |
| the same, soxr | 1.039 (0.882 to 1.284) | 5.52 | 0.674 (0.633 to 0.818) | 5.32 | 0.67 | 55 |
| the same, soxr 16 | 1.019 (0.907 to 1.214) | 5.41 | 0.663 (0.610 to 0.808) | 5.24 | 0.66 | 55 |
| sox | 2.985 (2.694 to 3.336) | 15.86 |  |  | 2.98 | 13 |
| ffmpeg in four parts | 0.484 (0.383 to 0.692) | 2.57 | 0.306 (0.260 to 0.421) | 2.42 | 1.07 | 54 |
| ffmpeg in four parts, joined | 0.560 (0.455 to 0.764) | 2.97 | 0.374 (0.278 to 0.451) | 2.95 | 1.12 | 54 |
| bbresample to f32 | 0.381 (0.329 to 0.470) | 2.03 |  |  | 1.48 | 13 |
| ffmpeg fastest to f32 | 1.250 (1.062 to 1.927) | 6.64 |  |  | 1.53 | 55 |

ffmpeg's converter uses one processor, and its threads for reading and writing cost more than they bring here. Its fastest single command is therefore the one held on one processor:

```
taskset -c 1 ffmpeg -max_size 65536 -i IN.wav -af 'pan=mono|c0=0.5*c0+0.5*c1,aresample=16000' OUT.wav
```

"Fastest" means: mixing to mono first with `pan`, and reading in pieces of 64 KB (`-max_size 65536`). Together they make ffmpeg about four times faster than the usual `-ar 16000 -ac 1`, with the same filter. "soxr 16" and "soxr" add `:resampler=soxr:precision=16` and `:resampler=soxr`. "Four parts" are four ffmpeg processes with `-ss` and `-t`; "joined" also puts the parts into one WAV. Each part starts and ends with silence around it, so the sound at the three seams is not quite that of one run.

### To 16 kHz mono, one processor

| | seconds | times bbresample | processor seconds | memory MB |
|---|---|---|---|---|
| bbresample | 0.512 (0.454 to 0.607) | 1.00 | 0.51 | 13 |
| ffmpeg usual | 2.883 (2.799 to 3.123) | 5.63 | 2.88 | 52 |
| ffmpeg fastest | 0.685 (0.649 to 0.752) | 1.34 | 0.68 | 55 |
| ffmpeg fastest, soxr | 0.793 (0.731 to 0.885) | 1.55 | 0.79 | 55 |
| ffmpeg fastest, soxr 16 | 0.753 (0.727 to 0.795) | 1.47 | 0.75 | 55 |
| sox | 2.474 (2.410 to 2.609) | 4.83 | 2.47 | 13 |

All settings tried for ffmpeg, 5 runs each on one processor (`time-search.json`, `time-search2.json`); the last row of the second list is `bbresample` before its last speed-up:

| | seconds | | seconds |
|---|---|---|---|
| usual | 2.757 | pan first, packets 16 KB | 0.881 |
| packets 64 KB | 0.757 | pan first, packets 32 KB | 0.671 |
| packets 256 KB | 0.827 | pan first, packets 64 KB | 0.581 |
| packets 1 MB | 0.898 | pan first, packets 128 KB | 0.600 |
| raw input | 2.547 | pan first, packets 256 KB | 0.657 |
| packets 1 MB, raw output | 0.911 | pan first, s16p inside, 64 KB | 0.593 |
| packets 1 MB, one thread | 0.864 | pan first, raw output, 64 KB | 0.600 |
| packets 1 MB, s16p inside | 0.765 | pan first, one thread, 64 KB | 0.575 |
| packets 1 MB, not exact | 0.880 | pan first, soxr, 64 KB | 0.680 |
| packets 1 MB, pan first | 0.625 | pan first, soxr 16, 64 KB | 0.653 |
| packets 1 MB, filter 64 | 1.324 | pan first, filter 64, 64 KB | 0.785 |
| packets 1 MB, filter 128 | 2.476 | soxr, 64 KB | 0.924 |
| packets 1 MB, soxr | 1.009 | bbresample | 0.562 |
| packets 1 MB, soxr 16 | 0.960 |  |  |
| copy only | 0.510 |  |  |

"Copy only" shows that ffmpeg spends most of its time on moving samples, not on the filter.

### The whole job: from AAC in MP4 to 16 kHz mono

One hour, 160 kbit/s. ffmpeg decodes in all rows.

| | one processor: seconds | one processor: times ffmpeg alone | four: seconds | four: times ffmpeg alone | processor seconds | memory MB |
|---|---|---|---|---|---|---|
| ffmpeg alone | 3.894 (3.631 to 4.827) | 1.00 | 3.613 (3.049 to 4.715) | 1.00 | 4.38 | 55 |
| ffmpeg alone, mixing first | 3.599 (3.341 to 4.660) | 0.92 | 3.442 (2.878 to 4.651) | 0.95 | 4.21 | 55 |
| ffmpeg alone, soxr | 3.778 (3.504 to 4.711) | 0.97 | 3.735 (3.320 to 4.610) | 1.03 | 4.40 | 55 |
| ffmpeg, decoding only | 3.149 (2.946 to 3.575) | 0.81 | 3.355 (2.970 to 4.379) | 0.93 | 4.13 | 55 |
| ffmpeg s16 \| bbresample | 4.153 (3.887 to 4.703) | 1.07 | 3.823 (3.062 to 4.673) | 1.06 | 5.50 | 55 |
| ffmpeg f32 \| bbresample | 4.041 (3.816 to 4.363) | 1.04 | 3.977 (3.571 to 4.917) | 1.10 | 5.65 | 55 |
| ffmpeg alone, mixing first, one processor |  |  | 3.413 (3.187 to 3.767) | 0.94 | 3.41 | 55 |
| ffmpeg in four parts, joined |  |  | 1.659 (1.159 to 2.093) | 0.46 | 4.97 | 55 |

Decoding is the job. Everything after it, converting and writing, is 19 % of the time with the usual command and 12 % with the faster one. The pipe costs more than the faster converter saves. What helps here is decoding in parts at the same time.

### Other rates and formats, four processors

| | seconds | processor seconds |
|---|---|---|
| 44.1 to 48, s16: bbresample | 0.548 (0.492 to 0.592) | 2.16 |
| 44.1 to 48, s16: ffmpeg | 1.070 (0.964 to 1.273) | 1.50 |
| 44.1 to 48, s24: bbresample | 1.115 (1.060 to 1.172) | 4.40 |
| 44.1 to 48, s24: ffmpeg | 1.276 (1.169 to 1.393) | 1.80 |
| 44.1 to 48, s24: ffmpeg soxr | 2.789 (2.583 to 4.013) | 3.35 |
| 48 to 44.1, s16: bbresample | 0.526 (0.508 to 0.611) | 2.04 |
| 48 to 44.1, s16: ffmpeg | 1.114 (0.971 to 1.448) | 1.51 |
| 44.1 to 16 mono, s16: bbresample | 0.161 (0.131 to 0.188) | 0.60 |
| 44.1 to 16 mono, s16: ffmpeg | 0.980 (0.844 to 1.228) | 1.25 |
| 48 to 47.999, s16: bbresample | 4.344 (4.125 to 4.832) | 17.23 |
| 48 to 47.999, s16: ffmpeg | 1.534 (1.308 to 2.135) | 1.94 |

ffmpeg was given `-max_size 65536` here too. In these cases `bbresample` spends more processor time than ffmpeg's default filter, for a filter that is four times as long (six times for 24 bit); it wins by using all processors. **With rates that have almost nothing in common (48,000 to 47,999 Hz) it is 2.8 times slower than ffmpeg**, because it works out new weights for every sample.

### Fifty clips of 10 s, one after the other

| | seconds for all fifty |
|---|---|
| bbresample | 0.15 (0.11 to 0.32) |
| ffmpeg | 2.40 (2.15 to 3.63) |
| ffmpeg, 64 KB | 4.59 (4.15 to 6.64) |

Here ffmpeg spends its time on starting up.

## Quality

Sines of 1 s, 29 below and up to 22 above the edge of the new band, with half of full scale. "Loss" is how much quieter a sine becomes, against one near 0 Hz. The columns from 100.3 % on are sines above half the new rate, which should vanish; the number says what is left of them, in dB under the input. Percentages are parts of half the lower rate: 8 kHz for output at 16 kHz.

#### 48 to 16 kHz, mono, 16 bit

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 1.01 | 3.95 | 6.03 | 8.76 | -91 | -11 | -17 | -22 | -43 | -103 | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.73 | 6.04 | 21.93 | -91 | -44 | -97 | -108 | -102 | -109 | 0.0000 |
| ffmpeg soxr | 0.00 | 0.00 | 2.90 | 17.52 | 59.08 | -92 | -113 | -112 | -111 | -120 | -111 | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.00 | 3.02 | 21.97 | 78.21 | -92 | -113 | -112 | -111 | -120 | -111 | 0.0000 |
| sox | 0.00 | 0.00 | 2.92 | 17.59 | 59.26 | -92 | -113 | -112 | -111 | -120 | -111 | 0.0000 |
| bbresample | 0.00 | 0.00 | 1.06 | 6.04 | 18.91 | -92 | -34 | -112 | -111 | -120 | -111 | 0.0000 |

#### 48 to 16 kHz, mono, floating point

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 1.01 | 3.95 | 6.03 | 8.76 | -141 | -8 | -14 | -19 | -40 | -97 | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.73 | 6.04 | 21.93 | -138 | -41 | -93 | -104 | -97 | -102 | 0.0000 |
| ffmpeg soxr | 0.00 | 0.00 | 2.90 | 17.52 | 59.08 | -132 | -131 | -132 | -128 | -134 | -136 | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.00 | 3.02 | 21.97 | 78.52 | -146 | -156 | -156 | -155 | -156 | -156 | 0.0000 |
| sox | 0.00 | 0.00 | 2.92 | 17.59 | 59.27 | -146 | -133 | -135 | -133 | -138 | -144 | 0.0000 |
| bbresample | 0.00 | 0.00 | 0.56 | 6.04 | 24.22 | -152 | -48 | -149 | -153 | -158 | -153 | 0.0000 |

#### 44.1 to 16 kHz, mono, 16 bit

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 1.00 | 3.95 | 6.03 | 8.76 | -91 | -11 | -17 | -22 | -43 | -100 | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.73 | 6.04 | 21.95 | -91 | -44 | -96 | -107 | -101 | -107 | 0.0000 |
| ffmpeg soxr | 0.00 | 0.01 | 2.85 | 17.94 | 61.35 | -91 | -109 | -111 | -111 | -108 | -110 | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.01 | 2.98 | 22.47 | 81.89 | -91 | -109 | -111 | -111 | -108 | -110 | 0.0000 |
| sox | 0.00 | 0.00 | 2.86 | 18.00 | 61.55 | -91 | -109 | -111 | -111 | -108 | -110 | 0.0000 |
| bbresample | 0.00 | 0.00 | 1.06 | 6.04 | 18.85 | -91 | -34 | -111 | -110 | -108 | -110 | 0.0000 |

#### 44.1 to 48 kHz, 16 bit

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | time offset, samples |
|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 0.38 | 1.96 | 3.22 | 4.96 | -27 | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.00 | 0.15 | 2.55 | -89 | 0.0000 |
| ffmpeg soxr | 0.00 | 0.01 | 2.84 | 17.95 | 61.92 | -89 | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.01 | 2.97 | 22.42 | 81.60 | -89 | 0.0000 |
| sox | 0.00 | 0.00 | 2.85 | 18.02 | 62.11 | -89 | 0.0000 |
| bbresample | 0.00 | 0.00 | 0.13 | 1.79 | 8.34 | -89 | 0.0000 |

#### 44.1 to 48 kHz, floating point

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | time offset, samples |
|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 0.38 | 1.96 | 3.22 | 4.96 | -27 | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.00 | 0.15 | 2.55 | -99 | 0.0000 |
| ffmpeg soxr | 0.00 | 0.01 | 2.84 | 17.95 | 61.92 | -133 | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.01 | 2.97 | 22.42 | 81.49 | -151 | 0.0000 |
| sox | 0.00 | 0.00 | 2.85 | 18.02 | 62.11 | -135 | 0.0000 |
| bbresample | 0.00 | 0.00 | 0.02 | 1.18 | 9.06 | -150 | 0.0000 |

#### 48 to 44.1 kHz, 16 bit

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 1.02 | 3.96 | 6.02 | 8.73 | -88 | -11 | -17 | -22 |  | | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.73 | 6.02 | 21.98 | -89 | -44 | -90 | -92 |  | | 0.0000 |
| ffmpeg soxr | 0.00 | 0.01 | 2.84 | 17.94 | 61.87 | -89 | -95 | -95 | -94 |  | | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.00 | 2.97 | 22.37 | 81.36 | -89 | -95 | -95 | -94 |  | | 0.0000 |
| sox | 0.00 | 0.00 | 2.85 | 18.00 | 62.05 | -89 | -95 | -95 | -94 |  | | 0.0000 |
| bbresample | 0.00 | 0.00 | 0.99 | 6.02 | 19.46 | -89 | -36 | -94 | -94 |  | | 0.0000 |

#### 48 to 44.1 kHz, floating point

| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ffmpeg default | 0.00 | 1.02 | 3.96 | 6.02 | 8.73 | -95 | -11 | -17 | -22 |  | | 0.0000 |
| ffmpeg filter 128 float | 0.00 | 0.00 | 0.73 | 6.02 | 21.98 | -107 | -44 | -96 | -100 |  | | 0.0000 |
| ffmpeg soxr | 0.00 | 0.01 | 2.84 | 17.94 | 61.87 | -131 | -134 | -134 | -139 |  | | 0.0000 |
| ffmpeg soxr 28 | 0.00 | 0.00 | 2.97 | 22.37 | 81.22 | -151 | -154 | -154 | -154 |  | | 0.0000 |
| sox | 0.00 | 0.00 | 2.85 | 18.00 | 62.06 | -135 | -135 | -136 | -146 |  | | 0.0000 |
| bbresample | 0.00 | 0.00 | 0.57 | 6.02 | 24.01 | -151 | -47 | -149 | -151 |  | | 0.0000 |

The remaining rows, with other settings of ffmpeg, are in `libs/resample/results/quality.txt`.

ffmpeg's rows for "float" are the same as those without it: with a change of channels or rate, `aresample` already worked in floating point here. In floating point ffmpeg's mono is 3 dB louder, because it then does not lower the sum of two channels; its aliases are 3 dB higher for the same reason.

### Difference from ffmpeg's default, at every sine and along a sweep

The largest difference in dB, with the place where it is, as a part of half the lower rate. A negative number means better than ffmpeg's default everywhere. "Noise" is everything that does not belong: noise, aliases, images. The sweep runs through all frequencies in 20 s. In 16 bit, nothing below the noise of rounding is counted.

| | noise, sines | noise, sweep | noise, sweep, below 90 % | loss up to 97 % | loss above 97 % |
|---|---|---|---|---|---|
| 48000-16000-s16, bbresample | +0.1 at 97 % | +0.8 at 97 % | +0.2 at 13 % | +0.0 at 1 % | +16.3 at 100 % |
| 48000-16000-s16, ffmpeg soxr 28 | +0.2 at 95 % | +1.0 at 99 % | +0.1 at 36 % | +4.6 at 96 % | +140.7 at 100 % |
| 48000-16000-f32, bbresample | -9.2 at 43 % | -8.0 at 43 % | -8.0 at 43 % | +0.0 at 0 % | +25.5 at 100 % |
| 44100-16000-s16, bbresample | +0.2 at 97 % | +1.3 at 40 % | +1.3 at 40 % | +0.0 at 0 % | +16.2 at 100 % |
| 44100-16000-s16, ffmpeg soxr 28 | +0.2 at 99 % | +1.3 at 70 % | +1.3 at 70 % | +4.7 at 96 % | +144.2 at 100 % |
| 44100-16000-f32, bbresample | -21.5 at 90 % | -19.5 at 24 % | -19.5 at 24 % | +0.0 at 0 % | +26.9 at 100 % |
| 44100-48000-s16, bbresample | +0.0 at 20 % | +0.9 at 42 % | +0.9 at 42 % | +0.0 at 0 % | +6.8 at 100 % |
| 44100-48000-s16, ffmpeg soxr 28 | -0.0 at 80 % | +1.2 at 72 % | +1.2 at 72 % | +19.2 at 97 % | +122.7 at 100 % |
| 44100-48000-f32, bbresample | -15.1 at 100 % | -14.0 at 100 % | -31.8 at 66 % | +0.0 at 0 % | +9.2 at 100 % |
| 48000-44100-s16, bbresample | +0.0 at 7 % | +1.1 at 76 % | +1.1 at 76 % | +0.0 at 0 % | +17.3 at 100 % |
| 48000-44100-s16, ffmpeg soxr 28 | +0.0 at 1 % | +1.0 at 78 % | +1.0 at 78 % | +16.4 at 97 % | +119.7 at 100 % |
| 48000-44100-f32, bbresample | -35.5 at 83 % | -24.6 at 18 % | -24.6 at 18 % | +0.0 at 0 % | +25.1 at 100 % |

In 16 bit both programs sit on the noise of rounding, and what is left of the difference is chance: soxr at its best setting scatters by as much. Above 97 % of the band `bbresample` loses more than ffmpeg's default. That is the other side of the steeper filter: ffmpeg lets more through on both sides of the edge.

### Real recordings

A minute from the middle of six recordings from Wikimedia Commons. The recordings are not in the repository; page and checksum are in `libs/resample/results/recordings-sources.json`.

| | recording | terms |
|---|---|---|
| roosevelt | [The Right of the People to Rule (Speech by Theodore Roosevelt).wav](https://commons.wikimedia.org/wiki/File:The_Right_of_the_People_to_Rule_(Speech_by_Theodore_Roosevelt).wav), speech, 1912 | Public domain |
| jimenez | [Discurso de Lucina Jiménez durante el XLII ENAJ.wav](https://commons.wikimedia.org/wiki/File:Discurso_de_Lucina_Jim%C3%A9nez_durante_el_XLII_ENAJ.wav), speech, modern, floating point | CC BY-SA 4.0, by Luis Alvaz |
| massie | [Rep. Thomas Massie Delivers Speech on the Anniversary of the Attack on the USS Liberty (June 8, 2026).wav](https://commons.wikimedia.org/wiki/File:Rep._Thomas_Massie_Delivers_Speech_on_the_Anniversary_of_the_Attack_on_the_USS_Liberty_(June_8,_2026).wav), speech, 2026 | Public domain |
| marshall | [Marshall Plan Speech.wav](https://commons.wikimedia.org/wiki/File:Marshall_Plan_Speech.wav), speech, 1947 (23 s) | Public domain |
| brahms | [Brahms - Symphony No. 3 in F major, Op. 90 - III. Poco allegretto (Musopen Symphony).flac](https://commons.wikimedia.org/wiki/File:Brahms_-_Symphony_No._3_in_F_major,_Op._90_-_III._Poco_allegretto_(Musopen_Symphony).flac), orchestra, 24 bit | Public domain |
| mozart | [Mozart - Symphony No. 40 in G minor, K550 - I. Molto allegro (Musopen Symphony).flac](https://commons.wikimedia.org/wiki/File:Mozart_-_Symphony_No._40_in_G_minor,_K550_-_I._Molto_allegro_(Musopen_Symphony).flac), orchestra, 24 bit | Public domain |

The measure is a very long filter worked out in 64 bit with scipy. The table gives the difference from it in dB under the sound itself: over all, and below 90 % of the band only. The measure has its edge at 97 %, like ffmpeg and `bbresample` going down in rate. soxr has it lower and is therefore at a disadvantage in the first number.

| recording | rates | format | ffmpeg default | ffmpeg soxr 28 | bbresample |
|---|---|---|---|---|---|
| brahms | 48000 to 16000, mono | s16 | -54, -67 | -57, -68 | -62, -68 |
| brahms | 48000 to 16000, mono | f32 | -55, -73 | -57, -123 | -64, -118 |
| brahms | 48000 to 44100 | s16 | -69, -70 | -69, -70 | -69, -70 |
| brahms | 48000 to 44100 | f32 | -103, -103 | -118, -152 | -124, -152 |
| jimenez | 44100 to 16000, mono | s16 | -24, -47 | -27, -71 | -31, -73 |
| jimenez | 44100 to 16000, mono | f32 | -24, -47 | -27, -74 | -33, -85 |
| jimenez | 44100 to 48000 | s16 | -74, -75 | -74, -75 | -74, -75 |
| jimenez | 44100 to 48000 | f32 | -97, -102 | -101, -137 | -105, -153 |
| marshall | 44100 to 16000, mono | s16 | -63, -78 | -64, -87 | -70, -87 |
| marshall | 44100 to 16000, mono | f32 | -63, -79 | -64, -109 | -71, -123 |
| marshall | 44100 to 48000 | s16 | -86, -87 | -86, -87 | -86, -87 |
| marshall | 44100 to 48000 | f32 | -100, -104 | -107, -151 | -107, -152 |
| massie | 44100 to 16000, mono | s16 | -44, -62 | -46, -69 | -50, -70 |
| massie | 44100 to 16000, mono | f32 | -44, -63 | -46, -99 | -52, -113 |
| massie | 44100 to 48000 | s16 | -77, -79 | -78, -79 | -78, -79 |
| massie | 44100 to 48000 | f32 | -84, -104 | -88, -144 | -88, -153 |
| mozart | 48000 to 16000, mono | s16 | -46, -60 | -50, -78 | -54, -78 |
| mozart | 48000 to 16000, mono | f32 | -46, -60 | -50, -98 | -56, -120 |
| mozart | 48000 to 44100 | s16 | -69, -78 | -70, -79 | -74, -79 |
| mozart | 48000 to 44100 | f32 | -70, -86 | -71, -133 | -78, -146 |
| roosevelt | 44100 to 16000, mono | s16 | -77, -82 | -78, -82 | -80, -82 |
| roosevelt | 44100 to 16000, mono | f32 | -78, -91 | -80, -127 | -87, -145 |
| roosevelt | 44100 to 48000 | s16 | -82, -83 | -82, -83 | -82, -83 |
| roosevelt | 44100 to 48000 | f32 | -96, -104 | -101, -150 | -101, -153 |

`bbresample` is at least as close as ffmpeg's default in every number but one, which is 0.1 dB worse (`massie`, 44100 to 48000, 16 bit). The number of output samples was exact in all rows. From the 23 s of `marshall` ffmpeg gave one sample too few at 16 kHz.

## How it works

1. **One filter.** Every output sample is a weighted sum of the input samples around it. The weights are a sinc with a Kaiser window. For each place an output sample can have between two input samples there is one row of weights (160 rows from 44.1 to 48 kHz).
2. **Halving first.** Going far down, the rate is first halved with a half-band filter, as often as possible, while at least 1.2 times the output rate is left. In such a filter every second weight is zero. From 48 to 16 kHz this means 48 to 24 to 16 kHz, with about half the work.
3. **Odd pairs of rates.** With more than 2,048 places (44,101 to 48,000 Hz) the rows are worked out from a grid of 256 places by third-order interpolation. That is slower but needs little memory.
4. **Two grades.** For output in 16 bit the work is done in 32-bit floating point and unwanted sound is at about -110 dB, below the noise of 16 bit. For all other output it is done in 64 bit with a longer filter, at about -150 dB.
5. **All cores.** The output is cut into blocks at places that depend only on the formats. Each block is read, filtered and written on its own. No sample depends on the one before it, so the result is the same for any number of threads.
6. **Time.** Output sample `n` lies at the time `n / rate`, the first one exactly on the first input sample. The output has every sample whose time lies before the end of the input. Before and after the sound there is silence.
7. **Channels.** ITU-R BS.775: a missing loudspeaker gives its sound to its neighbours 3 dB lower, the low-frequency channel is left out, and all is lowered until nothing can clip. For 16 bit these are the gains ffmpeg uses, measured for 60 of the 64 pairs of 1 to 8 channels. In the other four (4, 5, 6 or 8 channels to 7) ffmpeg brings left and right surround to the single loudspeaker at the back, while `bbresample` keeps them apart at the sides. From mono to stereo the sound becomes 3 dB quieter, as with ffmpeg.

## Correctness

- 16 tests in Blood. Sines through 18 pairs of rates, among them 8,000 to 192,000 and 44,101 to 48,000 Hz, agree with the sine worked out at the new times: within half a step of 16 bit, and within 1e-7 in floating point. Sines above the new band vanish. The same bytes come out with 1, 2 and 7 threads, with and without dither. Without a change of rate or channels every sample stays as it is.
- 150 random conversions (`libs/resample/bench/check.py`): the file and the pipe, each with 1 to 4 threads, give the same samples; 1,200 comparisons. ffprobe reads the expected length, rate and channels every time.
- Gains for mixing: the same as ffmpeg's in 60 of 64 pairs of channel numbers, within 0.0001. The other four are explained below.
- More than 4 GB: four hours in floating point (5.5 GB) were written from a pipe as RF64 with 15 MB of memory, read by ffprobe, and converted again. The first hour was the same as that of the one-hour file.
- A full disk ends with an error, and no output is left.

**Damaged files.** For one hour, three processes side by side changed bytes and whole numbers in the first part of small files, or cut the files, and drew the options at random. Every fifth run got the bytes through the pipe. In 2,259,726 runs every answer was a result of the right length or an error message, and no output was left after an error. An hour with an earlier version of the inner loops (2.33 million runs) had the same result.

## What is refused

- Everything but WAV and raw samples, rates outside 8,000 to 192,000 Hz, more than 8 channels, and samples of 8 or 64 bit. ffmpeg can decode those in front of the pipe.
- A file whose data length goes beyond its end (cut off), whose fields contradict each other, or that has more than 1,000 chunks before the sound.
- Mixing channels for loudspeakers above the listener. With an unchanged number of channels they pass through.
- An empty pipe. This is most often a decoder that failed.
- Writing over the input. After an error no output file is left.

Not refused, but changed: samples in floating point that are not a number, or are more than 180 dB over full scale, become silence. Text and marker chunks (`LIST`, `bext`, `cue` and others) are not carried over.

## What is not known

- **Nobody listened**, and no speech recogniser was run on the results.
- Only this processor was timed. It is a virtual machine that was uneven: see the ranges.
- With files on a slow disk, reading will take most of the time.
- The hour of sound is generated. The time does not depend on the content.
- ARM processors, macOS and Windows were not tested.
- 24-bit, 32-bit and 6- or 8-channel files are tested for correctness but were not timed as input.

## Faults found in Blood

- **No wrong result, crash or memory fault was traced to Blood.**
- In generic code, `a[i] = b[i]` for a type that can be copied counts as keeping a view of `b`. The compiler then refuses later uses of `a`. A function that returns the value (`Real.value`) gets around it.
- A generic struct cannot be changed inside `par_for_chunks_mut`: the compiler takes it for something that may hold on to local variables. The structs of the threads therefore have fixed types, and only the arithmetic is generic.
- A trait cannot be written for a vector type directly (`impl target cannot be a simd vector type`). A struct around the vector works, without any cost in the machine code.
- `blood lint` calls three places that deliberately treat every failure as "no" a silent failure, as it does in `libs/loud/`.

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build resample.main -o bbresample
blood test --release libs/resample
```

Measuring needs ffmpeg, sox, numpy and scipy, and 4 GB in `/dev/shm`.

```
python3 libs/resample/bench/quality.py libs/resample/results/quality.json.gz ./bbresample
python3 libs/resample/bench/check.py ./bbresample
python3 libs/resample/bench/recordings.py ./bbresample FOLDER libs/resample/results/recordings.json
python3 libs/resample/bench/hostile.py ./bbresample 60 libs/resample/results/hostile-11.json 11     # and 12, 13 beside it
python3 libs/resample/bench/commands.py ./bbresample /dev/shm/m four | python3 libs/resample/bench/timing.py libs/resample/results/time-four.json 10
python3 libs/resample/bench/report.py libs/resample/results                 # the tables above
```

The hour of sound came from the clips `speech` and `music` of `libs/loud/bench/media.py`:

```
one = speech(default_rng(100), 48000 * 60); two = music(default_rng(101), 48000 * 60) * 0.5; three = speech(the first generator, 48000 * 60)
write_wav("hour.wav", [one, two + one * 0.5, three] * 20, "s16")
ffmpeg -i hour.wav -c:a aac -b:a 160k hour.mp4
bbresample hour.wav --rate 44100 -o hour441.wav
ffmpeg -ss 65 -t 10 -i hour.wav clip.wav
```

The reading of WAV files was taken from the package `loud` of this repository. No other code was taken from anywhere. The filters follow J. F. Kaiser, "Nonrecursive digital filter design using the I0-sinh window function" (1974), and R. E. Crochiere and L. R. Rabiner, "Multirate Digital Signal Processing" (1983). The noise for `--dither` uses the mixing step of SplitMix64 (G. Steele, D. Lea, C. Flood, 2014; the reference code is in the public domain). ffmpeg and sox were only run, never read.
