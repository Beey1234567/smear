# Loudness in Blood: `bbloud`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), five generated clips.

## Answer

1. **All five fixed checks pass.** One hour of WAV is measured in 0.26 to 0.42 s: 67 times faster than ffmpeg's `ebur128` (median; at least 44 times). The mark was 5.
2. Against a quicker ffmpeg way found here, two processes side by side, it is still 34 times faster (at least 31).
3. Levelling WAV to WAV is 6.6 times faster than the quickest ffmpeg way (median). The lowest is **4.4**, on the clip where the limiter works hardest. The mark was 4.
4. **From AAC to AAC nothing is gained:** 0.99 and 1.02 times. ffmpeg's encoder takes nearly all of that time.
5. **On one processor levelling with the limiter gains little:** 0.95 (ffmpeg is slightly faster), 1.4 and 2.3 times on three clips of 180 s. With a plain gain it is 9 to 13 times faster. Measuring on one processor is 11 to 24 times faster.
6. 67 checks made from the tables of EBU Tech 3341 and 3342 are within tolerance. The four signals that are recordings of real programmes were not available.
7. Loudness is within 0.01 LU of ffmpeg on the five clips, true peak within 0.005 dB. Larger differences, up to 1.5 LU, appear with 6.1 and 7.1 sound and at sampling rates of 11 kHz and below. In these cases a plain calculation from the standard agrees with `bbloud`.
8. Levelled files are within 0.01 LU of the target with a gain alone, and within 0.04 LU with the limiter in all cases but one (0.13 LU). The true peak is at most 0.03 dB over the limit.
9. The limiter does not distort steady tones from 50 Hz up (below -146 dB) and has -105 dB at 30 Hz. It keeps the true peak, which `alimiter` and `loudnorm` did not always do.
10. Blood's own meter is good but uses one core, takes 5 s for an hour, handles stereo only, and read one true peak 0.29 dB too low. Its ideas are fine; its code was not used.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| Measure 1 h of 48 kHz WAV with loudness, range and true peak, 4 processors, against `ebur128=peak=true:framelog=quiet` | 5 times faster | below 2 | 67 times, lowest 44: pass |
| Level WAV to WAV, 4 processors, against the quickest ffmpeg way with the same result | 4 times faster | below 2 | 6.6 times, lowest 4.4: pass |
| Test signals of EBU Tech 3341 and 3342 | all within tolerance | any outside | 67 checks, 0 outside: pass for the signals that can be made |
| Against ffmpeg on all clips | loudness within 0.1 LU, true peak within 0.2 dB, or explained | a wrong value | within 0.009 LU and 0.005 dB on the five clips; larger differences in other formats explained below: pass |
| Result of levelling, measured by ffmpeg | within 0.1 LU, 0.5 LU with the limiter; true peak at most 0.1 dB over | more than 1 LU or 0.3 dB | gain 0.008 LU; limiter 0.13 LU, 0.03 dB over: pass |

A target the limiter cannot reach is reported, not forced: the one-hour clip `peaks` at -12 LUFS ends at -13.9 and the answer says `"reached":false`.

The clip `film` is 5.1 sound and lasts 20 minutes instead of one hour, because of the size of the file. The other four last one hour.

## Commands

```
bbloud measure FILE.wav
bbloud measure --rate 48000 --channels 2 --format s16 -          # raw samples from standard input
bbloud level --to -16 --peak -1.5 IN.wav -o OUT.wav
```

One line of JSON is the answer. `measure` gives integrated loudness, range, highest momentary and short-term loudness and true peak. `level` adds the method (`gain` or `gain and limiter`), the gain, the most the limiter took away, whether the target was reached, and the loudness before and after.

Input: WAV with 16, 24 or 32 bit whole numbers or 32 bit floating point, 1 to 8 channels, 8 to 384 kHz, WAVE_FORMAT_EXTENSIBLE, and RF64 or BW64 for files over 4 GB. The output has the format of the input. Text and marker chunks (`LIST`, `bext`, `iXML`, `cue` and others) are kept; loudness values in `bext` are cleared because they are no longer true.

## Speed

Seconds, median (lowest to highest) of 10 runs after a round of warm-up. The commands ran in turn, files were in the page cache for both sides, and output went to the same disk. The machine was uneven: some ffmpeg runs took twice the median.

### Measuring, 4 processors

| clip | bbloud | ffmpeg ebur128 | ffmpeg in two halves |
|---|---|---|---|
| speech | 0.27 (0.26 to 0.35) | 18.10 (14.63 to 27.70) | 9.17 (7.33 to 20.46) |
| music | 0.35 (0.28 to 0.43) | 21.52 (17.30 to 35.25) | 11.67 (9.68 to 24.64) |
| peaks | 0.26 (0.20 to 0.32) | 20.38 (15.95 to 28.29) | 9.46 (6.79 to 12.85) |
| sparse | 0.26 (0.22 to 0.33) | 22.95 (20.81 to 39.87) | 14.06 (11.94 to 17.99) |
| film | 0.42 (0.35 to 0.48) | 18.41 (16.41 to 31.82) | 12.90 (10.90 to 18.49) |

| times faster | ffmpeg ebur128 | ffmpeg in two halves | quickest |
|---|---|---|---|
| speech | 67.42 | 34.15 | 34.15 |
| music | 61.57 | 33.40 | 33.40 |
| peaks | 78.98 | 36.68 | 36.68 |
| sparse | 89.45 | 54.83 | 54.83 |
| film | 43.99 | 30.82 | 30.82 |
| median | 67.42 | 34.15 | 34.15 |
| lowest | 43.99 | 30.82 | 30.82 |

Processor seconds, all clips together: bbloud 6.0, ffmpeg ebur128 104.5, ffmpeg in two halves 119.6.

The two halves are `ebur128` without true peak in one process, and `aresample=192000,volumedetect` for the true peak in another, at the same time:

```
ffmpeg -i IN.wav -af ebur128=framelog=quiet -f null - &
ffmpeg -i IN.wav -af aresample=192000,volumedetect -f null - & wait
```

### Measuring, one processor (`taskset -c 0`)

| clip | bbloud | ffmpeg ebur128 |
|---|---|---|
| speech | 0.98 (0.89 to 1.04) | 14.53 (13.77 to 18.21) |
| music | 1.12 (0.90 to 1.40) | 16.67 (13.68 to 18.25) |
| peaks | 0.80 (0.71 to 0.94) | 15.43 (13.71 to 17.89) |
| sparse | 0.82 (0.70 to 1.00) | 19.77 (17.86 to 23.52) |
| film | 1.25 (1.03 to 1.49) | 14.06 (13.23 to 18.00) |

| times faster | ffmpeg ebur128 | quickest |
|---|---|---|
| speech | 14.87 | 14.87 |
| music | 14.95 | 14.95 |
| peaks | 19.40 | 19.40 |
| sparse | 23.96 | 23.96 |
| film | 11.27 | 11.27 |
| median | 14.95 | 14.95 |
| lowest | 11.27 | 11.27 |

Processor seconds, all clips together: bbloud 5.0, ffmpeg ebur128 80.4.

### Levelling to -16 LUFS and at most -1.5 dBTP, 4 processors

ffmpeg measures with the two halves above and then writes with `volume`, or with `volume` and `alimiter` where the peaks would go over the limit.

| clip | bbloud | ffmpeg gain | ffmpeg limiter at 48 kHz | ffmpeg limiter at 192 kHz |
|---|---|---|---|---|
| speech | 0.95 (0.85 to 1.31) | 13.54 (10.22 to 21.62) |  |  |
| music | 3.44 (2.92 to 3.93) |  | 19.45 (16.18 to 25.58) | 37.79 (34.76 to 47.91) |
| peaks | 3.47 (3.09 to 3.97) |  | 15.14 (13.16 to 19.60) | 30.50 (27.47 to 44.74) |
| sparse | 1.40 (0.98 to 1.77) | 20.42 (16.66 to 29.83) |  |  |
| film | 3.04 (2.41 to 3.90) |  | 20.22 (18.81 to 28.81) | 34.91 (30.71 to 61.41) |

| times faster | ffmpeg gain | ffmpeg limiter at 48 kHz | ffmpeg limiter at 192 kHz | quickest |
|---|---|---|---|---|
| speech | 14.28 |  |  | 14.28 |
| music |  | 5.66 | 11.00 | 5.66 |
| peaks |  | 4.36 | 8.79 | 4.36 |
| sparse | 14.63 |  |  | 14.63 |
| film |  | 6.64 | 11.47 | 6.64 |
| median | 14.45 | 5.66 | 11.00 | 6.64 |
| lowest | 14.28 | 4.36 | 8.79 | 4.36 |

Processor seconds, all clips together: bbloud 41.2, ffmpeg gain 63.0, ffmpeg limiter at 48 kHz 93.6, ffmpeg limiter at 192 kHz 142.4.

ffmpeg gets an advantage in the limiter cases. `alimiter` works on samples, not on true peaks, so gain and ceiling had to be searched for until the result fitted. That search took up to 12 runs per clip and is **not** in the times. `bbloud` does its own search within its time. The settings found:

- music, limiter at 48 kHz: `volume=6.95dB,alimiter=limit=0.71614:level=0:latency=1` gives -16.0 LUFS, -1.5 dBTP
- music, limiter at 192 kHz: `volume=6.60dB,aresample=192000,alimiter=limit=0.81283:level=0:latency=1,aresample=48000` gives -16.1 LUFS, -1.5 dBTP
- peaks, limiter at 48 kHz: `volume=16.47dB,alimiter=limit=0.62373:level=0:latency=1` gives -16.0 LUFS, -1.5 dBTP
- peaks, limiter at 192 kHz: `volume=13.48dB,aresample=192000,alimiter=limit=0.80353:level=0:latency=1,aresample=48000` gives -16.1 LUFS, -1.5 dBTP
- film, limiter at 48 kHz: `volume=4.03dB,alimiter=limit=0.82224:level=0:latency=1` gives -16.0 LUFS, -1.5 dBTP
- film, limiter at 192 kHz: `volume=4.03dB,aresample=192000,alimiter=limit=0.83176:level=0:latency=1,aresample=48000` gives -15.9 LUFS, -1.5 dBTP

### Levelling, one processor, clips of 180 s

| clip | bbloud | ffmpeg |
|---|---|---|
| speech | 0.14 (0.12 to 0.15) | 1.25 (1.13 to 1.37) |
| music | 0.62 (0.52 to 0.67) | 1.42 (1.19 to 1.61) |
| peaks | 1.36 (1.17 to 1.59) | 1.30 (1.06 to 1.49) |
| sparse | 0.12 (0.07 to 0.17) | 1.54 (1.44 to 1.81) |
| film | 2.64 (2.28 to 2.99) | 3.76 (3.40 to 4.34) |

| times faster | ffmpeg | quickest |
|---|---|---|
| speech | 9.21 | 9.21 |
| music | 2.29 | 2.29 |
| peaks | 0.95 | 0.95 |
| sparse | 12.89 | 12.89 |
| film | 1.42 | 1.42 |
| median | 2.29 | 2.29 |
| lowest | 0.95 | 0.95 |

Processor seconds, all clips together: bbloud 4.8, ffmpeg 9.2.

Files this short are gone over up to six times with the limiter. In files of about 13 minutes and longer the gain is first looked for in every eighth block, and two full passes were enough on the three long clips that need the limiter.

### Against the usual two passes of `loudnorm`, clips of 180 s, 4 processors

| clip | bbloud | ffmpeg loudnorm |
|---|---|---|
| speech | 0.05 (0.04 to 0.05) | 3.85 (3.59 to 4.36) |
| music | 0.18 (0.14 to 0.20) | 6.91 (6.57 to 7.55) |
| peaks | 0.40 (0.32 to 0.48) | 6.90 (6.65 to 7.65) |
| sparse | 0.07 (0.05 to 0.15) | 4.56 (4.06 to 4.85) |
| film | 0.76 (0.70 to 0.82) | 25.81 (25.07 to 27.62) |

| times faster | ffmpeg loudnorm | quickest |
|---|---|---|
| speech | 76.17 | 76.17 |
| music | 39.14 | 39.14 |
| peaks | 17.22 | 17.22 |
| sparse | 60.86 | 60.86 |
| film | 34.02 | 34.02 |
| median | 39.14 | 39.14 |
| lowest | 17.22 | 17.22 |

Processor seconds, all clips together: bbloud 4.6, ffmpeg loudnorm 49.1.

`loudnorm` was given `linear=true` and the values of its first pass. It still changes the loudness along the programme when the peaks would go over the limit.

### AAC to AAC, clips of 180 s

ffmpeg decodes and encodes on both sides (`-c:a aac -b:a 160k`, a gain of -7 dB). Only the measuring differs.

| clip | bbloud | ffmpeg |
|---|---|---|
| speech | 7.44 (5.94 to 8.93) | 7.40 (6.59 to 9.37) |
| music | 5.36 (4.20 to 5.90) | 5.46 (4.30 to 6.66) |

| times faster | ffmpeg | quickest |
|---|---|---|
| speech | 0.99 | 0.99 |
| music | 1.02 | 1.02 |
| median | 1.01 | 1.01 |
| lowest | 0.99 | 0.99 |

Processor seconds, all clips together: bbloud 13.2, ffmpeg 14.4.

Measuring an AAC file alone, decoding included:

| clip | bbloud | ffmpeg | ffmpeg ebur128 |
|---|---|---|---|
| speech | 0.36 (0.27 to 0.45) | 0.65 (0.48 to 0.80) | 1.04 (0.76 to 1.38) |
| music | 0.38 (0.27 to 0.56) | 0.60 (0.44 to 0.81) | 1.03 (0.82 to 1.46) |

| times faster | ffmpeg | ffmpeg ebur128 | quickest |
|---|---|---|---|
| speech | 1.79 | 2.85 | 1.79 |
| music | 1.58 | 2.73 | 1.58 |
| median | 1.69 | 2.79 | 1.69 |
| lowest | 1.58 | 2.73 | 1.58 |

Processor seconds, all clips together: bbloud 1.0, ffmpeg 2.5, ffmpeg ebur128 2.1.
Decoding alone takes 0.34 s for speech and 0.29 s for music.

### Memory

Highest resident memory, one run each (`libs/loud/results/long.txt`).

| File | measure | level |
|---|---|---|
| speech, 1 h, 0.7 GB | 28 MB | 49 MB (gain) |
| music, 1 h, 1.0 GB | 37 MB | 110 MB (limiter) |
| film, 5.1, 20 min, 1.0 GB | 71 MB | 178 MB (limiter) |
| speech, 10 h, 6.9 GB, RF64 | 78 MB, 3.4 s | 178 MB, 20.9 s (limiter) |

ffmpeg's `ebur128` needs 55 MB for one hour and for ten. The memory of `bbloud` grows slowly with the length, by about 3 MB per hour for each list of energies. The ten-hour file was made by ffmpeg (`-rf64 auto`), and ffmpeg read the levelled result as 10 hours, -14.0 LUFS and -1.5 dBTP for a target of -14.

## Correctness

### Test signals of EBU Tech 3341 and 3342

The signals were made from the tables in the documents, because the server of the EBU refuses automated downloads. Signals 7 and 8 of Tech 3341 and 5 and 6 of Tech 3342 are recordings of real programmes and are missing. All 67 checks of the others are within tolerance.

An early version looked for the highest momentary and short-term loudness in steps of 100 ms, as most meters do, and failed 17 checks (signals 13 and 14 of Tech 3341). It now moves in steps of 10 ms. Integrated loudness and range use steps of 100 ms, as the documents say.

### Against ffmpeg

"Plain" is a separate calculation in numpy (`exact` in `libs/loud/bench/compare.py`): bring the sound to 48 kHz, filter it with the numbers printed in BS.1770 in one run, then gate. ffmpeg's values come from the metadata of `ebur128`, which has three digits.

| clip | I | range | true peak | minus ffmpeg: I | range | true peak | minus plain: I | ffmpeg minus plain: I |
|---|---|---|---|---|---|---|---|---|
| speech  | -14.69 | 6.06 | -1.43 | +0.008 | -0.04 | +0.002 | +0.000 | -0.008 |
| music  | -20.84 | 3.62 | -4.05 | +0.005 | +0.01 | +0.005 | +0.000 | -0.005 |
| peaks  | -21.28 | 16.35 | 1.45 | +0.004 | +0.00 | +0.005 | -0.005 | -0.009 |
| sparse  | -15.32 | 14.23 | -3.85 | +0.009 | +0.01 | -0.001 | +0.004 | -0.005 |
| film  | -18.19 | 5.39 | -1.38 | +0.004 | +0.00 | +0.001 | -0.001 | -0.005 |
| music s16  | -21.4 | 3.12 | -5.31 | +0.004 | +0.02 | -0.006 | -0.001 | -0.005 |
| music s24  | -21.4 | 3.12 | -5.31 | +0.004 | +0.02 | -0.006 | -0.001 | -0.005 |
| music s32  | -21.4 | 3.12 | -5.31 | +0.004 | +0.02 | -0.006 | -0.001 | -0.005 |
| music f32  | -21.4 | 3.12 | -5.31 | +0.004 | +0.02 | -0.006 | -0.001 | -0.005 |
| music 8000 Hz  | -21.6 | 3.12 | -7.0 | -0.213 | +0.01 | -0.006 | -0.002 | +0.211 |
| music 11025 Hz  | -21.58 | 3.12 | -7.08 | -0.128 | +0.02 | -0.008 | +0.004 | +0.132 |
| music 16000 Hz  | -21.56 | 3.12 | -6.67 | -0.082 | +0.02 | +0.000 | +0.002 | +0.084 |
| music 22050 Hz  | -21.53 | 3.12 | -6.45 | -0.045 | +0.01 | -0.020 | +0.005 | +0.050 |
| music 32000 Hz  | -21.49 | 3.12 | -6.04 | -0.021 | +0.02 | -0.002 | +0.000 | +0.021 |
| music 44100 Hz  | -21.43 | 3.12 | -5.25 | +0.002 | +0.01 | +0.038 | +0.007 | +0.005 |
| music 88200 Hz  | -21.41 | 3.12 | -5.33 | +0.021 | +0.01 | -0.026 | +0.007 | -0.014 |
| music 96000 Hz  | -21.41 | 3.12 | -5.31 | +0.023 | +0.02 | -0.006 | +0.007 | -0.016 |
| music 176400 Hz  | -21.41 | 3.12 | -5.33 | +0.033 | +0.02 | -0.026 | +0.007 | -0.026 |
| music 192000 Hz  | -21.41 | 3.12 | -5.31 | +0.034 | +0.02 | -0.006 | +0.007 | -0.027 |
| 1 channels 4  | -36.95 | 3.58 | -17.32 | +0.005 | +0.04 | +0.009 | +0.000 | -0.005 |
| 3 channels 7  | -31.16 | 3.32 | -14.51 | +0.008 | +0.05 | +0.007 | +0.003 | -0.005 |
| 4 channels 33 quad | -28.46 | 3.55 | -14.51 | +0.007 | -0.01 | +0.007 | +0.002 | -0.005 |
| 5 channels 37 5.0 | -24.72 | 1.35 | -10.09 | +0.009 | +0.04 | -0.001 | +0.005 | -0.004 |
| 6 channels 3F 5.1, back pair | -23.07 | 0.83 | -10.09 | +0.003 | +0.03 | -0.001 | -0.002 | -0.005 |
| 6 channels 60F 5.1, side pair | -23.07 | 0.83 | -10.09 | +0.003 | +0.03 | -0.001 | -0.002 | -0.005 |
| 7 channels 70F 6.1 | -22.77 | 0.97 | -10.09 | -0.472 | +0.06 | -0.001 | -0.004 | +0.468 |
| 8 channels 63F 7.1 | -22.49 | 1.12 | -10.09 | -0.843 | +0.11 | -0.001 | -0.003 | +0.840 |
| 8 channels 63F 7.1, front only | -33.98 | 3.54 | -17.06 | +0.001 | +0.05 | +0.017 | -0.004 | -0.005 |
| 8 channels 63F 7.1, side only | -32.48 | 3.54 | -17.06 | +0.009 | +0.05 | +0.017 | +0.004 | -0.005 |
| 8 channels 63F 7.1, behind only | -33.98 | 3.54 | -17.06 | -1.491 | +0.05 | +0.017 | -0.004 | +1.487 |
| 7 channels 70F 6.1, behind only | -36.95 | 3.58 | -17.32 | -1.487 | +0.04 | +0.009 | +0.000 | +1.487 |

Two differences are larger than 0.1 LU:

- **6.1 and 7.1.** BS.1770 gives the factor 1.41 to loudspeakers between 60 and 120 degrees at the side, and 1 to those behind. ffmpeg also gives 1.41 to the pair behind when there is a pair at the side. With sound only behind, the difference is 1.49 LU, which is that factor.
- **Low sampling rates.** The standard gives its filter for 48 kHz only. The common conversion to another rate (bilinear transform) bends the filter near half the sampling rate, by up to 0.3 dB at 8 kHz. ffmpeg's values fit that. `bbloud` keeps the gain of the 48 kHz filter within 0.035 dB from 100 Hz up at every rate.

### Levelling, measured by ffmpeg

| clip | target | method | gain dB | most taken by the limiter dB | loudness off LU | true peak over the limit dB |
|---|---|---|---|---|---|---|
| speech | -23 | gain | -8.36 | 0.0 | -0.005 | -8.289 |
| speech | -16 | gain | -1.31 | 0.0 | -0.008 | -1.245 |
| speech | -14 | gain and limiter | 1.43 | 1.5 | -0.015 | +0.006 |
| music | -23 | gain | -2.16 | 0.0 | -0.005 | -4.714 |
| music | -16 | gain and limiter | 4.98 | 2.42 | -0.034 | +0.006 |
| music | -14 | gain and limiter | 8.16 | 5.61 | -0.019 | +0.006 |
| peaks | -23 | gain and limiter | -1.72 | 1.22 | -0.018 | -0.004 |
| peaks | -16 | gain and limiter | 14.1 | 17.05 | -0.003 | -0.004 |
| peaks | -14 | gain and limiter | 18.65 | 21.6 | -0.130 | +0.006 |
| sparse | -23 | gain | -7.68 | 0.0 | -0.006 | -10.035 |
| sparse | -16 | gain | -0.68 | 0.0 | -0.006 | -3.024 |
| sparse | -14 | gain | 1.32 | 0.0 | -0.006 | -1.022 |
| film | -23 | gain | -4.81 | 0.0 | -0.005 | -4.696 |
| film | -16 | gain and limiter | 5.55 | 5.66 | -0.009 | +0.006 |
| film | -14 | gain and limiter | 12.91 | 13.02 | -0.005 | +0.027 |

### Damaged files

281,776 runs with changed headers in 10 minutes: no crash, nothing over 5 s, at most 15 MB, no output left behind after an error. A first run had found a fault: floating-point samples near the largest possible number gave `inf` in the answer, which is not JSON. Samples more than 180 dB over full scale are now refused. What is not a number (NaN) or infinite counts as silence and is written as silence.

## The limiter

One gain curve serves all channels. It falls during 5 ms before a peak, holds for 10 ms, and rises again with a time constant of 100 ms. It is smoothed twice, so that it has no corners. The true peak of every written block is measured, and the ceiling is lowered if it is over the limit.

A quiet tone, then a loud one for 5 s, raised by 6 LU. "Distortion" is everything in the loud tone that is not the tone; "below" is how far the tone was pushed under the limit without need.

| sine | bbloud | alimiter | alimiter at 192 kHz | loudnorm, two passes |
|---|---|---|---|---|
| 30 Hz | -105.1 dB, at the limit | -31.9 dB, **0.30 dB over** | -31.9 dB, **0.30 dB over** | -30.8 dB, 0.82 dB below |
| 50 Hz | -148.8 dB, at the limit | -36.6 dB, **0.18 dB over** | -36.6 dB, **0.18 dB over** | -24.1 dB, 1.97 dB below |
| 100 Hz | -148.2 dB, at the limit | -148.1 dB, at the limit | -146.9 dB, at the limit | -21.4 dB, 2.92 dB below |
| 1000 Hz | -148.9 dB, at the limit | -146.6 dB, at the limit | -146.6 dB, at the limit | -20.8 dB, 3.69 dB below |
| 5000 Hz | -146.9 dB, at the limit | -147.6 dB, at the limit | -146.1 dB, at the limit | -18.8 dB, 5.27 dB below |

| clip, target | bbloud | alimiter | alimiter at 192 kHz | loudnorm, two passes |
|---|---|---|---|---|
| music, -14 | -14.0 LUFS, -1.5 dBTP | -13.3 LUFS, -0.1 dBTP | -13.4 LUFS, -1.3 dBTP | -14.3 LUFS, -1.1 dBTP |
| peaks, -16 | -16.0 LUFS, -1.5 dBTP | -15.6 LUFS, 0.9 dBTP | -15.6 LUFS, -1.1 dBTP | -18.4 LUFS, -0.9 dBTP |
| film, -14 | -14.0 LUFS, -1.5 dBTP | -12.9 LUFS, -0.8 dBTP | -12.9 LUFS, -1.2 dBTP | -15.9 LUFS, -1.2 dBTP |
| speech, -14 | -14.0 LUFS, -1.5 dBTP | -13.8 LUFS, -1.3 dBTP | -13.9 LUFS, -1.5 dBTP | -14.1 LUFS, -1.5 dBTP |

The gain was the same for `bbloud` and both uses of `alimiter`; `loudnorm` chose its own. A steady tone is an easy case. Limiting music by many dB changes its sound, and **nobody listened to the results.** `limiter_max_db` in the answer shows how hard the limiter worked: 17 dB on the clip `peaks` at -16 LUFS is far more than anyone should want.

## How the sound is split

1. **Blocks** start at places that depend only on the format of the file, not on the number of threads. A block is eight stretches of up to 3 s, filtered side by side in the eight lanes of a vector. Each thread takes the next free block.
2. **The error.** A filter remembers what came before. Every stretch therefore starts 300 ms early with empty filters, and those 300 ms are not counted. The slowest part of the filter fades by 2080 dB per second, so what is missing is more than 600 dB below the sound before it. The rounding of the arithmetic is far larger than that, and the answer is printed with two digits after the point. A test compares the energies of the pieces with one long run; they agree to a part in 10,000,000,000.
3. **The same result for any number of threads.** The energies of the blocks are put in order before anything is added up. Tests compare 1, 2, 3 and 7 threads for equal numbers and levelled files for equal bytes. On three of the long clips the files written with 1 and 4 threads were also equal.
4. **True peak.** Three points are worked out between neighbouring samples (one from 88.2 kHz, none from 176.4 kHz), with a filter of 32 samples. Places that cannot be higher than the highest point so far are skipped; this does not change the result.
5. **The limiter** looks 2 s back and 5 ms ahead. The gain starts from full at that place, and what is missing has faded to 2e-9.
6. **The gain.** The limiter takes some loudness away, so the gain is raised until the result is within 0.03 LU of the target. It stops when less than a quarter of a raise arrives.

## Blood's own meter

`audio.measure_lufs` in Blood's package `audio` was read first and measured as it is, on one core (`libs/loud/results/own_meter.txt`).

| | Blood's meter | `bbloud` | ffmpeg |
|---|---|---|---|
| One hour of speech, one core | 4.8 to 5.1 s, meter alone (3 runs) | 0.96 to 1.06 s, whole program (3 runs) | 14.5 s |
| speech, 180 s: loudness, range, true peak | -14.69, 6.10, -1.44 | -14.69, 6.06, -1.43 | -14.70, 6.10, -1.43 |
| peaks, 180 s: loudness, range, true peak | -21.28, 16.35, **1.16** | -21.28, 16.35, 1.45 | -21.28, 16.35, 1.45 |

It is about three times faster than ffmpeg on one core, and loudness and range are right. It was replaced because:

- it takes stereo in memory only: no other channel counts, no weights, no file larger than memory;
- it works on one core and gives no highest short-term loudness;
- its true peak is 0.29 dB too low on one clip, outside the 0.2 dB allowed here (12 taps instead of 32);
- it looks for the highest momentary loudness in steps of 100 ms, which misses signals 13 and 14 of Tech 3341.

Its limiter was tried on the clip `peaks`: loudness right, but ffmpeg reads a true peak of -1.0 for a limit of -1.5.

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build loud.main -o bbloud
blood test libs/loud --release
```

Measuring needs ffmpeg, numpy and scipy, about 9 GB of disk and two hours; the ten-hour file needs 14 GB more.

```
python3 libs/loud/bench/media.py media/min 180
python3 libs/loud/bench/media.py media/hour 3600
python3 libs/loud/bench/speed.py ./bbloud media/hour libs/loud/results/speed.json measure=10 level=10 one=10
python3 libs/loud/bench/speed.py ./bbloud media/min libs/loud/results/speed-short.json loudnorm=10 aac=10
python3 libs/loud/bench/speed.py ./bbloud media/min libs/loud/results/speed-one-level.json onelevel=10
python3 libs/loud/bench/ebu.py ./bbloud libs/loud/results/ebu.json
python3 libs/loud/bench/compare.py ./bbloud media/min libs/loud/results/compare.json
python3 libs/loud/bench/quality.py ./bbloud media/min libs/loud/results/quality.json
python3 libs/loud/bench/hostile.py ./bbloud 10 libs/loud/results/hostile.json
python3 libs/loud/bench/report.py libs/loud/results                          # the tables above
```

`media.py` makes one hour of `film` (3.1 GB). For the runs above it was replaced by ten minutes written twice:

```
rng = np.random.default_rng(104); ten = [film(rng, RATE * 60) for _ in range(10)]
write_wav("media/hour/film.wav", ten * 2, "s24", mask=0x3F)
```

Every single run is in `libs/loud/results/`, with every command in `speed.log`. After the timing runs two small things were added: refusing impossible samples, and replacing unprintable letters of a chunk name in error messages. The comparison with ffmpeg was repeated with the last program and gave the same output, letter for letter. Measuring was timed again after the first of the two (6 runs): medians of 0.30, 0.36 and 0.40 s for speech, music and film, against 0.27, 0.35 and 0.42 s before. The sounds are not in the repository; their checksums are.

## Faults found in Blood

- No wrong result was traced to the compiler or the standard library. The faults met on the way were in this code, among them a limiter that let the first 5 ms of a file through too loud and an index that went below zero. Blood stopped the program there with a clear message instead of giving a wrong answer.
- The compiler does not see that two fields of `list[0]` are separate things. The work of a thread had to move into functions that take the whole element.
- `blood lint` calls the deliberate "treat every failure as no" in a few places a silent failure. These hints were left.

## Limits

- All sounds are generated. No real programme was measured, and nobody listened to the limiter.
- Only WAV. For other formats ffmpeg has to decode, and then its time counts.
- The standalone `bbloud` tool uses one gain for the whole file. The drop-in CLI also implements dynamic `loudnorm` as described below.
- Whole-number output is rounded without dither. In 16 bit a file that is turned down a lot loses its quietest detail, as with `volume` in ffmpeg.
- A file with a data length beyond its end is refused as cut off, not measured in part.
- Raw samples from standard input can be measured but not levelled.
- Windows and slow disks were not tested. A Mac with an M4 was, with the same accuracy and 20 to 22 times the speed of ffmpeg for measuring: [linux-tools-on-mac.md](linux-tools-on-mac.md). With a slow disk, reading will take most of the time.

## One-pass loudnorm in the drop-in CLI

The native filter reads a whole mono or stereo WAV, FLAC or MP3 file at 32, 44.1 or 48 kHz. It writes WAV at 192 kHz with the original channel layout and 16-bit PCM by default. The other output choices are `pcm_s24le` and `pcm_f32le`.

```sh
smear -y -i song.mp3 -af loudnorm=I=-16:TP=-1.5:LRA=11 out.wav
```

The defaults are −24 LUFS, −2 dBTP and a loudness range of 7 LU. The filter accepts decimal `I` (−70 to −5), `TP` (−9 to 0) and `LRA` (1 to 50), also in lowercase. With no measurements supplied, either value of `linear=true` or `linear=false` gives the one-pass behaviour. A clip shorter than three seconds gets a constant, peak-capped gain. On longer inputs, the requested loudness is a target. Changes in level and peak limiting can move the final measurement away from it.

The CLI hands other options to FFmpeg, including measured two-pass parameters, dual mono, logging of filter statistics, filter chains, trims, channel changes and other output rates. It also hands off pipes, files shorter than 64 input frames, outputs of at least 4,000,000,000 audio bytes and sustained overloads across the final flush where the reference can clip instead of increasing attenuation.

### Implementation

The one-pass control law was measured on generated tones, level changes, silence and impulses. The native implementation reads the decoded samples twice to keep the amount of PCM in memory bounded. Workers process independent 1.6-second blocks. They first interpolate with a 32-tap Kaiser-windowed sinc filter, K-weight at 192 kHz using the eight-lane filter from `loud`, and collect 100 ms energies and quarter-millisecond peak maxima. The second read repeats interpolation and applies the gain. There is no temporary 192 kHz audio file.

The control signal uses a running 0.1 LU histogram of gated 400 ms windows, a three-second short-term average and Gaussian smoothing in linear amplitude. A linked limiter follows peaks in both channels with 10 ms attack and 100 ms release. The quarter-millisecond peak intervals can start attenuation slightly early or end it slightly late. The result is not bit-exact.

### Reproduction and measurements

```sh
blood build dropin --release -o ./smear
blood test dropin -k loudnorm
python3 dropin/tools/loudnorm_check.py ./smear
```

The Python test uses the standard library, FFmpeg and ffprobe. It checks the native route, duration in samples, channel layout, waveform error, 100 ms level differences, integrated loudness, peak and unsupported-command handoffs. On macOS with FFmpeg 9.0.2 the six synthetic comparisons gave the following results.

| Signal | Input | Waveform SNR vs FFmpeg | Largest 100 ms level error |
| --- | --- | ---: | ---: |
| Stepped tone, partial final block | 48 kHz mono WAV | 90.7 dB | 0.001 dB |
| Alternating channel impulses around worker boundaries | 44.1 kHz stereo WAV | 41.7 dB | 0.125 dB |
| Silence followed by a tone | 32 kHz mono WAV | 101.5 dB | <0.001 dB |
| Tone near Nyquist | 32 kHz stereo FLAC | 83.2 dB | <0.001 dB |
| Short stepped tone | 44.1 kHz mono WAV | 89.8 dB | <0.001 dB |
| Stepped tone encoded to MP3 | 48 kHz stereo MP3 | 89.3 dB | <0.001 dB |

For everyday case 33, the 60-second MP3 fixture produced 11,520,000 stereo frames in each program. Both outputs measured −15.95 LUFS and −15.48 dBTP. Waveform SNR was 87.79 dB per channel. Two timed runs after warmup had medians of 62.97 ms for the native CLI and 1335.70 ms for FFmpeg (21.21×). This timing applies to that fixture and machine.
