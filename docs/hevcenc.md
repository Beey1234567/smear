# An HEVC encoder in Blood: `bbhevcenc`

29 December 2026, with a second round on the same day. Blood v0.0.25, compared with x265 4.4 (in ffmpeg 8.1.4, static build), x265 3.5 (ffmpeg 6.1.1 of Ubuntu 24.04), x264 `medium` and SVT-HEVC 1.5.1. 4 processors (AMD EPYC, virtual machine, 8 GB).

## Answer

1. **In the same time files are smaller than those of x265, by 21 % (VMAF) and 16 % (SSIM)**, median over 12 real clips on four cores. Up to 5 % larger was allowed.
2. **Four scenes of Sintel, Tears of Steel and Big Buck Bunny**, for which much larger files had been reported, are -13 % to 0 % against `superfast` by VMAF. The report came from a comparison in which ffmpeg converted one side; measured with the same colour tags on both sides the first encoder already had -10 % to +7 % there.
3. The usual setting, `--speed 1`, takes 1.26 times as long as `superfast`. Its files are smaller than those of `superfast` by 14 % and 24 %, of `veryfast` by 22 % and 15 %, of `medium` by 15 % and 2 %, and of x264 `medium` by 29 % and 32 % (VMAF and SSIM, 15 clips).
4. `--speed 2` takes 1.13 times as long as `ultrafast` and makes files 22 % and 25 % smaller; `--speed 3` takes 1.02 times as long, with 17 % and 16 %.
5. On one core `superfast` takes 0.92 times as long as `--speed 1` and `medium` 1.84 times, with larger files both. The gate was half as fast.
6. **Recorded screens are no longer a weak spot**: a scrolled page is 48 % smaller than with the first encoder and 30 % smaller than with x264 `medium`, which was ahead by 33 %.
7. ffmpeg and this repository's decoder get the encoder's own pictures bit for bit in all 293 combinations of size, depth, content and quality, and the bytes are the same for 1, 2 and 4 threads.
8. Main and Main 10, with a quality or a bit rate; 18 of 20 rates were met within 5 %.
9. A run that is stopped leaves no unfinished file.
10. **Weaker**: 4K, where it takes 1.33 times as long as `superfast` for 19 to 21 % smaller files (one enlarged clip).
11. x265 was compared up to `medium`. At `slow` and beyond it probably wins; that was not measured. Nobody has compared by eye but for a few places.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| Valid files: ffmpeg and `libs/hevc/` give the pictures of the encoder, at least 200 combinations | all | any left wrong | 293 of 293: **pass** |
| Gate, one core: time against x265 with one thread at equal quality and size, best preset | at least 0.5 times as fast | below 0.25 | 0.92 times as fast as `superfast` and 1.84 times as fast as `medium` (medians of five clips), whose files are larger at equal VMAF in nine of the ten comparisons: **pass** |
| 4 cores, size at equal quality in the same time as the nearest preset, median over at least 10 real clips | at most 5 % larger | a preset is faster and at least 25 % smaller | 21 % smaller (VMAF), 16 % smaller (SSIM), 12 clips: **pass**. No faster preset has smaller files |
| Size at equal quality against x264 `medium` | at least 15 % smaller | larger | 29 % (VMAF), 32 % (SSIM) smaller, median of 15; crowd_run is 1 % larger by SSIM and park_joy is 3 % larger by SSIM: **pass** |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal: **pass** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | none of these in 192,463 runs of the first encoder, nor in 36,168 of the present one (21 minutes): **pass** |

The second round had its own numbers:

| Check | Pass | Result |
|---|---|---|
| Worst of the four scenes, against `superfast` by VMAF | at most +15 % | 0 % (Bunny): **pass** |
| Median against the preset nearest in time, films not used for tuning, VMAF and SSIM | at most +5 % each | to be measured by somebody else. The clips of the first report that were never used for tuning: -21 % and -18 % |
| Clips of the first report | medians not worse by more than 1 point, VMAF and SSIM | against `superfast` -14.1 and -24.5 after -12.5 and -22.0, `veryfast` -22.4 and -15.1 after -22.0 and -14.3, `medium` -15.3 and -2.0 after -14.3 and -4.2, x264 `medium` -29.1 and -32.1 after -27.2 and -32.2; the files themselves changed by -3.4 % and +0.1 % (medians). Seven of eight: **pass**; SSIM against `medium` is 2.2 points worse, because another clip is in the middle, while the files are level with those of the first encoder: **missed** there |
| Time of `--speed 1`, median | at most 1.3 times `superfast` | 1.26: **pass** |
| Valid files, the same bytes for 1, 2 and 4 threads | all | 293 of 293: **pass** |
| 20 minutes of hostile input | as before | 36,168 runs, no crash, slowest 1.71 s, at most 139 MB: **pass** |
| A run stopped with Ctrl-C or SIGTERM | no unfinished file at the name of the output | 17 cases of `tools/stop.py`: **pass** |

"Nearest in time" is `veryfast` for nine and `superfast` for three. The clips that were never used for tuning do as well as the others: 21 % and 18 % smaller.

## Use

```
blood build hevcenc.cli.main -o bbhevcenc --release --lto thin
bbhevcenc clip.y4m -o film.mp4
bbhevcenc --size 1920x1080 --fps 30000/1001 --depth 10 --bitrate 5M raw.yuv -o film.mp4
ffmpeg -i film.mkv -f yuv4mpegpipe -strict -1 - | bbhevcenc - -o film.mp4
```

| Wish | Setting |
|---|---|
| Good and small | nothing: quality 28, speed 1 |
| Very good, larger | `--quality 22` |
| Small files for the web | `--quality 33` |
| About as quick as x265 `ultrafast` | `--speed 2` or `--speed 3` |
| A fixed size | `--bitrate` |
| Quick jumping in an editor | `--gop 25` |

A file is written as `OUT.part` and gets its name when it is complete. A run that is stopped (Ctrl-C, SIGTERM) leaves nothing, and what was there before stays. When the input ends in the middle of a picture, what came before is kept, with a message and status 1.

`--lto thin` needs `ld.lld` (package `lld`) and makes the program about 8 % faster; the output is the same without it. The output is an MP4 file with the brand `hvc1`, or with the ending `.hevc` a stream with start codes. Other packages use `hevcenc.Crew` and `hevcenc.Encoder`; the way is shown at the top of `libs/hevcenc/stream.blood`.

## Speed

Whole programs, Y4M in memory to a file in memory, 120 pictures of 1080p (skater has only 60). Median of 10 runs after a warm-up, all programs in turn, with the lowest and highest, in seconds. `bbhevcenc` at quality 28; x265 at the CRF that gives the same VMAF, read from its curve; where that CRF is below 20, the end of the curves, 20 was used, which makes x265 a little faster than at equal quality. For blue_sky and tractor the VMAF is above 99, where it says little. The machine is shared and its speed changes by up to a half between minutes; taking turns keeps the ratios fair, but a few percent mean nothing.

### Four cores

| Clip | speed 1 | `superfast` | `veryfast` | speed 2 | speed 3 | `ultrafast` |
|---|---|---|---|---|---|---|
| blue_sky | 2.29 (1.88 to 2.65) | 2.01 (1.73 to 2.52) | 2.71 (2.42 to 3.51) | 1.60 (1.39 to 1.96) | 1.45 (1.31 to 1.82) | 1.54 (1.39 to 2.02) |
| motorcycle | 9.33 (7.34 to 10.51) | 7.43 (5.64 to 8.14) | 8.92 (6.81 to 10.59) | 4.83 (3.70 to 5.23) | 4.05 (3.08 to 4.88) | 4.47 (3.56 to 5.58) |
| riverbed | 10.88 (9.74 to 11.77) | 7.03 (6.38 to 7.77) | 10.01 (8.87 to 11.12) | 4.69 (3.97 to 5.26) | 4.22 (3.76 to 4.95) | 4.15 (3.80 to 5.02) |
| rush_hour | 4.47 (3.94 to 4.92) | 3.20 (2.68 to 3.57) | 4.68 (4.37 to 6.16) | 2.87 (2.59 to 3.26) | 2.53 (2.23 to 2.70) | 2.33 (1.98 to 2.51) |
| skater | 1.95 (1.72 to 3.31) | 1.42 (1.23 to 1.79) | 2.45 (2.17 to 3.14) | 1.63 (1.38 to 1.89) | 1.44 (1.30 to 2.15) | 1.18 (1.09 to 2.19) |
| station | 2.06 (1.87 to 2.24) | 1.65 (1.56 to 1.83) | 2.38 (2.21 to 2.64) | 1.43 (1.30 to 1.83) | 1.33 (1.18 to 1.57) | 1.45 (1.32 to 1.71) |
| sunflower | 2.07 (1.87 to 2.43) | 1.86 (1.75 to 2.05) | 2.39 (2.16 to 2.48) | 1.44 (1.28 to 1.59) | 1.37 (1.19 to 1.41) | 1.47 (1.24 to 1.69) |
| pedestrian | 3.83 (3.31 to 4.26) | 2.41 (2.16 to 3.44) | 3.12 (3.08 to 3.59) | 2.06 (1.89 to 2.45) | 1.89 (1.66 to 2.12) | 1.73 (1.54 to 1.86) |
| tractor | 4.62 (4.10 to 4.85) | 3.84 (3.24 to 4.49) | 5.14 (4.28 to 5.52) | 2.57 (2.20 to 2.77) | 2.28 (1.96 to 2.60) | 2.28 (2.05 to 3.24) |
| worldcup | 3.15 (2.82 to 3.43) | 2.23 (1.98 to 2.49) | 3.18 (2.81 to 3.64) | 2.14 (2.01 to 2.48) | 1.97 (1.75 to 2.21) | 1.75 (1.51 to 2.07) |
| old_town | 2.10 (1.86 to 2.61) | 1.77 (1.57 to 2.07) | 2.37 (2.10 to 3.19) | 1.43 (1.28 to 1.93) | 1.34 (1.20 to 1.76) | 1.23 (1.14 to 1.58) |
| crowd_run | 5.70 (5.42 to 5.97) | 5.02 (4.73 to 5.60) | 6.43 (5.88 to 6.88) | 3.13 (2.80 to 3.31) | 2.72 (2.42 to 3.31) | 3.23 (2.91 to 3.37) |
| glasshalf | 2.93 (2.74 to 3.35) | 2.33 (2.00 to 3.05) | 3.49 (2.87 to 4.78) | 2.28 (2.02 to 2.86) | 1.94 (1.76 to 2.56) | 1.74 (1.64 to 2.13) |
| **Median share of the time of `superfast`** | **1.26** | **1.00** | **1.35** | **0.81** | **0.76** | **0.73** |
| Processor time, the same | 1.19 | 1.00 | 1.34 | 0.75 | 0.70 | 0.74 |
| Most memory, MB, median | 487 | 424 | 498 | 485 | 479 | 379 |

`medium` was not timed again; in the series of the first round it took 2.24 times as long as `superfast`.

### The same time

The size at equal quality is from the curves below, which were made with 60 pictures.

| Clip | Time of speed 1 | Nearest preset | Its time | Size against it, VMAF | SSIM |
|---|---|---|---|---|---|
| blue_sky | 2.29 | `superfast` | 2.01 | -13 % | -30 % |
| motorcycle | 9.33 | `veryfast` | 8.92 | -17 % | -19 % |
| riverbed | 10.88 | `veryfast` | 10.01 | -37 % | -17 % |
| rush_hour | 4.47 | `veryfast` | 4.68 | -20 % | -11 % |
| skater | 1.95 | `veryfast` | 2.45 | -27 % | -15 % |
| station | 2.06 | `veryfast` | 2.38 | -26 % | -27 % |
| sunflower | 2.07 | `superfast` | 1.86 | -19 % | -37 % |
| pedestrian | 3.83 | `veryfast` | 3.12 | -27 % | -15 % |
| tractor | 4.62 | `veryfast` | 5.14 | -12 % | -8 % |
| worldcup | 3.15 | `veryfast` | 3.18 | -22 % | -16 % |
| old_town | 2.10 | `veryfast` | 2.37 | -21 % | -11 % |
| crowd_run | 5.70 | `superfast` | 5.02 | -11 % | -12 % |
| glasshalf | 2.93 | `veryfast` | 3.49 | -39 % | -36 % |
| **All real clips (12)** | | | | **-21 %** | **-16 %** |
| **Without those from SVT (10)** | | | | **-21 %** | **-17 %** |
| **Never used for tuning (8)** | | | | **-21 %** | **-18 %** |

### One core

24 pictures, one thread on each side (`pools=none:frame-threads=1:no-wpp=1` for x265).

| Clip | speed 1 | `superfast` | `medium` | `medium` against speed 1 |
|---|---|---|---|---|
| pedestrian | 3.38 (2.76 to 3.82) | 2.49 (2.11 to 2.91) | 5.71 (4.62 to 6.99) | 1.69 |
| sunflower | 1.78 (1.59 to 1.95) | 1.93 (1.81 to 2.24) | 3.87 (3.55 to 3.99) | 2.18 |
| rush_hour | 3.26 (2.99 to 3.52) | 2.67 (2.48 to 3.02) | 5.98 (5.77 to 6.35) | 1.83 |
| station | 1.52 (1.39 to 1.77) | 1.69 (1.58 to 1.81) | 3.05 (2.91 to 3.34) | 2.01 |
| tractor | 3.89 (3.60 to 4.17) | 3.59 (3.40 to 4.11) | 7.18 (6.57 to 8.02) | 1.84 |
| **Median, against speed 1** | 1 | **0.92** | **1.84** | |

Measured just before the last change of two strengths, like 4K below.

### 4K

The 4K test used 48 upscaled frames of tractor. Files are 21 % (VMAF) and 19 % (SSIM) smaller than those of `superfast` (qualities 25, 29 and 34). At the same VMAF, quality 34, speed 1 took 6.23 (5.49 to 7.10) s and `superfast` 4.69 (4.52 to 8.23), medians of seven runs in turns: 1.33 times as long. At 1080p the same clip needs 1.20 times. Memory: 1.0 GB, x265 1.3 GB.

## Size

BD-rate: how much larger (+) or smaller (-) files are at equal quality. Four qualities each (22, 26, 30, 35; CRF 20, 24, 28, 33; x264 18, 22, 26, 31), 60 pictures. (t) marks clips used for tuning, (S) those from SVT, see "Clips and programs".

| Clip | speed 1 against `superfast`, VMAF | SSIM | speed 1 against `veryfast`, VMAF | SSIM | speed 1 against `medium`, VMAF | SSIM | speed 1 against x264 `medium`, VMAF | SSIM |
|---|---|---|---|---|---|---|---|---|
| blue_sky | -13 % | -30 % | -22 % | -11 % | -15 % | -2 % | -26 % | -36 % |
| motorcycle | -12 % | -26 % | -17 % | -19 % | -8 % | -8 % | -7 % | -5 % |
| riverbed | -36 % | -21 % | -37 % | -17 % | -29 % | -8 % | -38 % | -32 % |
| rush_hour | -16 % | -27 % | -20 % | -11 % | -15 % | -2 % | -46 % | -43 % |
| skater | -25 % | -22 % | -27 % | -15 % | -22 % | -7 % | -59 % | -54 % |
| station | -6 % | -25 % | -26 % | -27 % | -10 % | -7 % | -24 % | -43 % |
| sunflower | -19 % | -37 % | -11 % | +3 % | -13 % | +6 % | -42 % | -52 % |
| pedestrian (t) | -24 % | -23 % | -27 % | -15 % | -14 % | -1 % | -45 % | -41 % |
| tractor (t) | -14 % | -19 % | -12 % | -8 % | -11 % | -2 % | -29 % | -33 % |
| worldcup (t) | -14 % | -24 % | -22 % | -16 % | -10 % | 0 % | -37 % | -27 % |
| ducks (S) | -24 % | -21 % | -27 % | -15 % | -22 % | -7 % | -34 % | -31 % |
| in_to_tree (S) | -11 % | -25 % | -33 % | -16 % | -28 % | -10 % | -28 % | -27 % |
| old_town (S) | -2 % | -34 % | -21 % | -11 % | -18 % | -10 % | -10 % | -14 % |
| park_joy (S) | -18 % | -11 % | -24 % | -3 % | -19 % | +2 % | -9 % | +3 % |
| crowd_run (t) (S) | -11 % | -12 % | -21 % | -2 % | -16 % | +3 % | -10 % | +1 % |
| glasshalf | -31 % | -45 % | -39 % | -36 % | -13 % | -7 % | -32 % | -27 % |
| **All real clips (15)** | **-14 %** | **-24 %** | **-22 %** | **-15 %** | **-15 %** | **-2 %** | **-29 %** | **-32 %** |
| **Without those from SVT (10)** | **-15 %** | **-25 %** | **-22 %** | **-15 %** | **-14 %** | **-2 %** | **-37 %** | **-38 %** |
| **Never used for tuning (11)** | **-16 %** | **-25 %** | **-24 %** | **-15 %** | **-18 %** | **-7 %** | **-28 %** | **-32 %** |

| Clip | speed 2 against `ultrafast`, VMAF | SSIM | speed 2 against `superfast`, VMAF | SSIM | speed 3 against `ultrafast`, VMAF | SSIM | speed 3 against `superfast`, VMAF | SSIM |
|---|---|---|---|---|---|---|---|---|
| blue_sky | -15 % | -36 % | -6 % | -21 % | -9 % | -30 % | +2 % | -12 % |
| motorcycle | -22 % | -24 % | -8 % | -10 % | -15 % | -14 % | -1 % | +2 % |
| riverbed | -39 % | -23 % | -35 % | -21 % | -34 % | -10 % | -29 % | -8 % |
| rush_hour | -18 % | -26 % | -14 % | -25 % | -14 % | -18 % | -11 % | -17 % |
| skater | -29 % | -22 % | -22 % | -20 % | -28 % | -14 % | -21 % | -12 % |
| station | -9 % | -25 % | +1 % | -21 % | -2 % | -20 % | +9 % | -15 % |
| sunflower | -23 % | -36 % | -15 % | -34 % | -20 % | -31 % | -12 % | -29 % |
| pedestrian (t) | -29 % | -27 % | -20 % | -19 % | -20 % | -15 % | -9 % | -6 % |
| tractor (t) | -20 % | -21 % | -9 % | -13 % | -16 % | -15 % | -4 % | -6 % |
| worldcup (t) | -18 % | -28 % | +1 % | -7 % | -11 % | -19 % | +9 % | +4 % |
| ducks (S) | -28 % | -23 % | -22 % | -20 % | -24 % | -16 % | -17 % | -12 % |
| in_to_tree (S) | -27 % | -34 % | -3 % | -20 % | -21 % | -29 % | +6 % | -13 % |
| old_town (S) | -20 % | -47 % | +11 % | -26 % | -12 % | -42 % | +22 % | -20 % |
| park_joy (S) | -27 % | -19 % | -12 % | -4 % | -22 % | -13 % | -6 % | +3 % |
| crowd_run (t) (S) | -22 % | -22 % | 0 % | +2 % | -17 % | -16 % | +7 % | +11 % |
| glasshalf | -30 % | -51 % | +9 % | -3 % | -24 % | -45 % | +17 % | +8 % |
| **All real clips (15)** | **-22 %** | **-25 %** | **-9 %** | **-20 %** | **-17 %** | **-16 %** | **-4 %** | **-12 %** |
| **Without those from SVT (10)** | **-21 %** | **-25 %** | **-12 %** | **-20 %** | **-16 %** | **-17 %** | **-7 %** | **-10 %** |
| **Never used for tuning (11)** | **-23 %** | **-25 %** | **-12 %** | **-21 %** | **-20 %** | **-18 %** | **-6 %** | **-12 %** |

## A check on other films

Done after the report by somebody else, with 13 scenes of 8 seconds that had no part in it: Tears of Steel (seven, two of them scaled to 960 wide), Big Buck Bunny (three, one scaled), Sintel (three, 720p). All are under CC BY and come from files that were compressed before. x265 and x264 are those of ffmpeg n9.0.2, x265 with `-tune ssim`, qualities 20, 24, 28 and 33 (`bbhevcenc` 22 to 35), BD-rate with straight lines between the points, 4 processors, time the median of runs in turns. SSIM is that of all three planes.

**The first version of this section was wrong.** It compared files that say BT.709 with a Y4M that says nothing about its colours; ffmpeg then converts one side without a word, and that counted as loss: about 2.5 points of VMAF at good quality. Now both sides get the same tags (`setparams`), as described in [h264final.md](h264final.md). Times are those of the first measurement; they were not affected.

The first version:

| `--speed 1` against | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF | Its time in that of x265 `superfast` |
|---|---|---|---|---|---|
| x265 `superfast` | -11 % | -12 % | -17 % | -19 to +1 % | 1.00 |
| x265 `veryfast` | -15 % | -16 % | -4 % | -22 to -1 % | 1.36 |
| x265 `medium` | -8 % | -10 % | +3 % | -14 to +10 % | 2.12 |
| x264 `medium` | -27 % | -28 % | -16 % | -51 to -6 % | 1.24 |

`--speed 1` itself takes 1.24. `--speed 2` takes 0.84; against `ultrafast`, which takes 0.67, it is -20 %, -21 %, -30 % (VMAF, NEG, SSIM), against `superfast` -5 %, -8 %, -9 %.

- **The tables above are confirmed**, if with a somewhat smaller lead: files are smaller than those of `superfast` and `veryfast` in the median by all three measures.
- The weakest scene is Big Buck Bunny at 60 s in 1080p: level with `superfast` and `veryfast` by VMAF, 10 % larger than `veryfast` by SSIM.
- Colours are right: smooth surfaces are off by 0.1 to 0.35 steps of 255 on average, less than with x265 at the same size in most cases.
- Bit rates on three other scenes: at 1.5 and 6 Mbit/s within 9 %, at 400 kbit/s 4 to 19 % too large.
- 260 small files with settings by chance: ffmpeg 6.1.1, ffmpeg 9.0.2 and `bbhevc` give the same pictures for all. 304,000 damaged inputs: no crash, slowest 0.4 s.
- A stopped run (Ctrl-C, SIGTERM) left an unfinished file; repaired in the second version.

### The second version

The same scenes, with equal tags, and times taken anew (x265 `veryfast` 1.33, x264 `medium` 1.16 times `superfast`). Four of the scenes took part in tuning (Big Buck Bunny at 60 s, Tears of Steel at 40 and 415 s, Sintel at 120 s); the other nine did not and gained as much.

| `--speed 1` | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF |
|---|---|---|---|---|
| Second version against the first | -4 % | -4 % | -2 % | -9 to -2 % |
| against x265 `superfast` | -15 % | -15 % | -18 % | -24 to -6 % |
| against x265 `veryfast` | -19 % | -19 % | -9 % | -25 to -8 % |
| against x264 `medium` | -29 % | -31 % | -19 % | -52 to -7 % |

- **Files are smaller in all 13 scenes, for 4 % more time**: 1.18 times that of `superfast` after 1.14. The marks of the second round are met.
- 260 small files with settings by chance: two versions of ffmpeg and `bbhevc` give the same pictures for all. 84,800 damaged inputs: no crash, slowest 0.1 s.
- A run stopped with Ctrl-C or SIGTERM leaves nothing; after SIGKILL `OUT.part` stays.
- Bit rates of 1.5 and 6 Mbit/s are met within 10 %, 400 kbit/s is missed by 4 to 21 %, always upwards.

## The second round

It began with four scenes whose files seemed much larger than those of x265: Sintel from 120 s, Tears of Steel from 40 s and from 415 s, Big Buck Bunny from 60 s, 8 seconds each. **That was a fault in measuring.** A stream of `bbhevcenc` says that its colours are BT.709, a Y4M file says nothing, and ffmpeg then converts one side before it compares, which counts as loss. Bunny at quality 22 (1,837,606 bytes) has VMAF 93.29 and 41.72 dB so, and 96.87 and 50.02 dB when both sides have the same tags. Plain arithmetic on the decoded samples gives 50.02 dB as well. Streams of x265 and x264 as ffmpeg writes them here carry no tags and measure the same both ways.

All sizes in this document were measured with the same tags on both sides (`tools/curve.py`). "A check on other films" is of the first encoder. The way to do it, with pictures paired by their numbers:

```
S=setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709,settb=1/1000,setpts=N*40
ffmpeg -i out.hevc -i in.y4m -filter_complex "[0:v]$S[a];[1:v]$S[b];[a][b]libvmaf" -f null -
```

| Scene, `--speed 1` against `superfast`, VMAF / NEG / SSIM | First encoder | Now |
|---|---|---|
| Big Buck Bunny, 60 s | +7 % / +5 % / -10 % | **0 % / -3 % / -16 %** |
| Tears of Steel, 415 s | -10 % / -11 % / -20 % | **-13 % / -13 % / -21 %** |
| Tears of Steel, 40 s | -9 % / -10 % / -12 % | **-13 % / -14 % / -15 %** |
| Sintel, 120 s | -4 % / -6 % / -6 % | **-10 % / -11 % / -12 %** |

| `--speed 1`, mean of the four scenes | VMAF | NEG | SSIM |
|---|---|---|---|
| against `superfast` | -4 %, now -9 % | -6 %, now -10 % | -12 %, now -16 % |
| against `veryfast` | -10 %, now -15 % | -10 %, now -14 % | 0 %, now -3 % |
| against x264 `medium` | -28 %, now -31 % | -30 %, now -33 % | -18 %, now -20 % |

By SSIM `veryfast` no longer has the smaller files, but for Bunny, where it is ahead by about 2 %.

### What was changed

Only the four scenes and the four old clips marked (t) were used for tuning. Each change was taken back alone and had to be worth something with equal tags on both sets. Size at equal quality with the change against without it, negative is better; 49 pictures of the scenes, 33 of the clips.

| Change | Scenes, VMAF / NEG / SSIM | Old clips | |
|---|---|---|---|
| Bits for offsets (SAO) have to be worth twice as much | -2.7 / -2.2 / -0.1 % | -1.3 / -1.0 / 0 % | stays |
| Luma offsets only in pictures that others refer to | -0.6 / -0.5 / 0 % | -0.6 / -0.5 / +0.2 % | stays |
| The last picture that looking ahead knows inherits worth from the first | -0.9 / -0.8 / -1.2 % | +0.3 / +0.2 / -0.4 %; with 97 pictures -0.3 / -0.3 / -1.2 % | stays |
| Motion up to 384 rows, looked for along the motion of all pictures between | -0.7 / -0.7 / -0.3 % | -0.2 / -0.1 / -0.2 % | stays; made for scrolled pages |
| QP by variance stronger, 0.3 instead of 0.2 | +0.9 / +1.0 / -0.6 % | +1.0 / +1.0 / -0.5 % | taken out |
| Worth counted 1.1 times | 0 / -0.3 / -0.4 % | +0.5 / +0.4 / -0.1 % | taken out |

Tools for drawn pictures (4x4 blocks without a transform, 4x4 transforms between pictures) make glasshalf 3 % (VMAF) and 4 % (SSIM) smaller, worldcup 1 %, and the recorded page 9 and 12 %. Films do not use them.

### What was tried to find out what matters

The scenes against the first encoder, mean change of the size at equal quality.

| Change | VMAF | NEG | SSIM |
|---|---|---|---|
| No offsets (SAO) at all | -8.3 % | -6.0 % | +3.0 % |
| No offsets for luma | -7.9 % | -5.5 % | +4.1 % |
| No offsets for chroma | -0.4 % | -0.4 % | -0.5 % |
| No edge filter | +3.6 % | +3.0 % | +6.5 % |
| Edge filter weaker by two steps | +0.6 % | +0.4 % | +1.2 % |
| No QP by variance | -2.2 % | -2.2 % | +1.7 % |
| No QP by worth | +5.8 % | +5.7 % | +8.0 % |
| Levels by plain rounding at 1/2, at 2/3 of a step | +1.6 %, +10.7 % | +2.9 %, +9.1 % | +2.3 %, +2.9 % |
| Key pictures 2 QPs better still | +0.9 % | +1.1 % | 0 |
| Lambda 15 % smaller | +0.3 % | +0.4 % | +0.1 % |
| A second reference for the pictures between | 0 to +1.7 % | | |
| Groups of 16, twice the memory | +1.0 % | +1.3 % | +1.4 % |

- **By kind of picture and part of VMAF nothing stands out.** Key pictures alone are 13 to 16 % smaller than those of `superfast` in all four scenes. In Bunny the pictures between lose a little in the finest scale (VIF scale 0) and in ADM against `veryfast` at the same size, and key pictures gain more.
- **Offsets are where the measures disagree.** Without them VMAF rises and SSIM falls, so only what costs no SSIM was taken. Pictures were cut out at equal size of the file and looked at (Tears of Steel, worldcup, the recorded page). In the films the difference is hard to see; without chroma offsets colours became slightly blotchy, so those stayed. It was a look at a few places, not a test with viewers.

## The opponent

`libs/hevcenc/tools/opponent.py` let 23 commands take turns on two clips (`results/opponent*.json`). The command used everywhere in this report is

```
ffmpeg -i IN.y4m -c:v libx265 -preset PRESET -tune ssim -crf N OUT
```

- **`-tune ssim` or `psnr` costs nothing and makes x265 better by both measures used here**: up to 7 % by SSIM and 2.5 % by VMAF. The plain preset aims at how pictures look to the eye, which neither measure rewards. Whoever compares by eye may come to another ranking.
- Other numbers of threads and AVX-512 change nothing beyond the noise. Without wavefronts files are 2 to 5 % smaller and it takes 1.4 to 1.5 times as long.
- `superfast` works without adaptive quantization. Turned on, it gains 12 % by SSIM on one clip and loses 3 % by VMAF; on the other it loses in both. So the preset stays as it is.
- The current x265 is 1.1 to 1.2 times as fast as the 3.5 in Ubuntu.
- SVT-HEVC 1.5.1 (built from its source, licence BSD-2-Clause-Patent; its repository is archived) took 2.7 to 3.7 times as long as `superfast` on these two clips at modes 7 to 9, with files 12 % smaller to 12 % larger by VMAF. It is not followed further.

## How it works

Written from Rec. ITU-T H.265 and published papers. Nothing was read or taken from x265, SVT-HEVC, FFmpeg or HM; the first three were only run. Tables, filters for prediction, the inverse transforms and the two loop filters come from the decoder in this repository (`libs/hevc/`), the way finished rows are shared from `libs/h264enc/`.

- **Threads.** Each thread encodes one picture, while others already read its finished rows. Pictures are not begun in the order in which they are written: those that refer to earlier ones only go two groups ahead, the ones in the middle of a group one. So nearly every picture finds what it refers to finished.
- **Pictures.** Groups of eight in a hierarchy, the last one with two references, all others with one on each side. Key pictures at cuts and at least every 250 pictures. 8 and 10 bits come from the same code.
- **Looking ahead.** Sources are compared at a quarter and at half the size, each picture with those that it will refer to. That gives cuts, starting points for the search, and how much of each 16x16 block lives on in later pictures; those blocks get a smaller QP. The idea is from Garrett-Glaser's paper on macroblock trees (2009); here the worth follows the real references. The search for a picture eight away begins where the motion of all pictures between them leads, block by block; a page that is scrolled by hand moves differently in each. What the last known picture is worth to later ones is guessed from what the first one turned out to be worth.
- **Blocks.** Units from 64x64 to 8x8, decided by squared error plus lambda times bits; what is worth that is found by Hadamard sums. Merging, skipping, search in whole samples and then between them, both directions, prediction inside the picture down to 4x4, transforms from 32x32 to 4x4 with one more split. Motion reaches 384 rows up and down; the rows below are waited for only when a block looks there.
- **Drawn pictures.** A picture counts as drawn when in more than a tenth of its lively 16x16 blocks at least half of the samples equal the ones below them: 84 % and more of those blocks in the recorded page, 11 to 26 % in glasshalf and worldcup, below 8 % in nearly all pictures of the other 18 clips. Only there 4x4 blocks may be coded without a transform, and units of 8x8 between pictures split their transform. The two kinds of pictures name different parameter sets, so films pay nothing for it, not even the flag.
- **Levels.** Each of the sixteen places of a group has a limit, from the prices of its flags, above which a coefficient is worth a level. Deciding a group so takes some vector instructions instead of a loop over levels. Hidden signs, chosen where they do the least harm.
- **Writing.** Decisions become a tape of bins; the arithmetic coder reads it when the row is filtered, because the offsets of the last filter stand in front of each block. Offsets for luma are used in pictures that others refer to, for chroma in all.
- **Bit rate.** The quality of a group follows from the sizes of groups a fixed number back and from what looking ahead says it will cost, never from which thread was faster.

### What each part is worth

Sizes are means of the four tuning clips (25 or 33 pictures), VMAF and SSIM; work is instructions for each sample, counted with callgrind, because times on this machine are not steady enough for small differences.

| Part | Size | Work |
|---|---|---|
| Looking ahead: worth of blocks, starting points | -6 %, -9 % | +7 % |
| Levels chosen one by one by their cost | -4 %, -2 % | about level |
| The same with a limit for each place instead | another -4.5 %, -1 % | -5 to -20 % |
| Units of 8x8 between key pictures | -7 %, -9 % | +23 to 51 % |
| QP steps and lambda for each layer tuned at the end | -4 %, 0 | +5 % |
| QP by variance (strength 0.2) | +1 %, -2 % | 0 |
| The same with strength 0.5 | +6 %, -2 % | not used |
| Smaller transforms where a block is uneven | -0.5 %, -0.3 % | +5 % |
| 64x64 units search only when their quarters move alike | +1 %, +1 % | -9 % |
| Transforms and block functions with fixed lengths written out | 0 | -17 % |
| Pictures begun ahead of time | 0 | waiting from 27 to 14 % of the busy time |

What the second round tried is listed under "The second round". Not tried: parts of units (Nx2N and the like), weights for fades.

## Checks

- **Two decoders.** `tools/check.py`: 293 combinations of 25 sizes from 16x16 to 3840x2160, 8 and 10 bits, qualities 8 to 51 and bit rates, clips, noise, extreme noise, drawn patterns, cuts, fast motion, and pages of letters that scroll 2 to 52 rows with each picture. ffmpeg and `bbhevc` give exactly the encoder's own pictures, without a message, from the stream and from the MP4 file; the bytes are the same for 1, 2 and 4 threads. Twelve whole clips and an enlarged 4K one were decoded and compared too.
- **What these checks found.** Five faults, all repaired. With key pictures only, a comparison could come back for a picture that was gone, and the program stopped with a message. The cut detector looked at results that were sometimes not there yet. And three places read what a thread had left from an earlier block or picture. That last kind hid well: once all combinations passed with one still inside. So another test was added: a build that begins every picture with fresh memory has to give the same bytes; it does for 200 random combinations of size, depth, content and speed. In the second round the hostile input found one more: with the longer reach, windows of 1,100 rows even for pictures of 16, up to 193 MB on 64 threads.
- **19 Blood tests** (`blood test libs/hevcenc --release`): the fast functions against the formulas of the standard, the arithmetic coder against a plain decoder, thread counts, MP4 times, refusals, the bit rate model, and round trips through `bbhevc`.
- **Bad input.** `tools/hostile.py`, 36,168 runs in 21 minutes with this build: no fault, slowest 1.71 s, at most 139 MB; one run in 25 was told to stop, and nothing was left. The first encoder had 61 minutes: 192,463 runs with damaged headers, absurd sizes and options, cut-off input and random pictures, and 1,291 with input that never ends. No crash, nothing slower than 2.4 s, at most 171 MB for these small pictures; 9,603 files were decoded and equal. 
- The tests of all packages that build on Linux pass after merging main.
- No hardware player, phone or browser was tried.

## Bit rates

Ten clips of 60 to 120 pictures at 2 and 8 Mbit/s: 18 of 20 within 5 %, median 0.6 %, largest 8.7 % (`results/rate.json`). The two are station at 2 Mbit/s, which stays below because it needs less, and pedestrian at 2 Mbit/s, 5.0 % over. Short clips are harder, because the first second is a guess.

## Refused, and limits

- 4:0:0, 4:2:2, 4:4:4, more than 10 bits, interlaced pictures, odd sizes, less than 16x16, more than 8192 on a side or 35,651,584 samples (level 6.2): always with a message and status 1.
- Motion of more than 384 samples up or down from one referenced picture to the other is not found; the anchors are eight pictures apart, so that is 48 rows for each picture.
- The level in the stream follows from size and frame rate, and from `--bitrate`. With a quality nobody knows the rate in advance, so a very good quality can exceed what the level promises; hardware may care.
- There is no limit for the rate over short times, as streaming would need.
- About fifty pictures are held to look ahead: 460 MB at 1080p on four threads, 190 MB on one, 1.6 GB at 4K.
- With more threads than about eight, pictures alone do not keep them all busy. Only four were tried.
- **Text and other drawn pictures**: on a recording of a scrolled web page files are now 74 % smaller than those of x265 `superfast`, 65 % smaller than those of `medium` and 30 % smaller than those of x264 `medium` (VMAF; SSIM 84, 67 and 19 %; `results/screen.json`). They were 33 % larger than the last ones before. Most of that came from motion that reaches further, the rest from 4x4 blocks without a transform. Part of the lead over x265 and x264 is their threads: with several pictures at once they look less far down. With one thread each they need much less, and then `medium` of both and `--speed 1` make files of about the same size (2 and 5 % smaller by VMAF, 2 % smaller and 8 % larger by SSIM). It is one clip. `--speed 2` gains less there.
- HDR values (mastering display, light levels) cannot be told; `--colour` knows 709, 601 and PAL only.

## Not known

- How it looks to viewers. All sizes here are by VMAF and SSIM; only a few places in three clips were looked at.
- Other processors, and more than four cores.
- Real 4K footage.
- Whether the lead over x265 holds at its slow presets: at `slow` and beyond x265 has tools that are missing here, and probably wins.

## Faults and traps found in Blood 0.0.25

No wrongly compiled code and no memory fault was seen. What cost time:

1. **A loop with a length that follows from an inlined argument is not specialised.** A transform written as `while n > 2 { .. n = n / 2 }` in an `@inline(always)` function kept divisions in its inner loop, although every caller passes a number. Written out as calls with numbers it needs a third of the instructions.
2. **Checks of row after row are not joined** (also in `docs/h264enc.md`). Cutting the slice to its exact length first, with the size written as a number, leaves one check for a block; 7 % of all instructions.
3. There is no smallest or largest lane of a vector of 16 bit numbers (`reduce_min` exists for other widths).
4. `Vec.remove(0)` and `let _ = try ..` are what lint complains about; the lists here have at most some dozen entries.

## Clips and programs

First 60 pictures for sizes, 120 for times, 1080p, from media.xiph.org:

| Clip | Terms |
|---|---|
| pedestrian, tractor, blue_sky, rush_hour, riverbed, sunflower, station | derf collection, from Taurus Media Technik and TU Munich; the read-me file says "No restrictions" |
| worldcup, skater (10 bits) | AOM test set, James Leslie Skinner, CC BY-SA 4.0 |
| motorcycle | AOM test set, Neil Birkbeck, CC BY-SA 4.0 |
| glasshalf (drawn), wikipedia (screen) | AOM test set, Blender, CC BY 4.0; Thomas Daede, CC0 |
| crowd_run, old_town, in_to_tree, ducks, park_joy, marked (S) | derf collection, from SVT. **Their document says that they "may only be used for the purpose of developing, testing and presenting technology standards".** Earlier reports in this repository used them too. This was read only after crowd_run had been used for tuning. Whether this work is covered is a question for a person; every median is therefore also given without them. |

The numbers were tuned on crowd_run, pedestrian, tractor and worldcup, marked (t). No media are in the repository.

ffmpeg 8.1.4 is the build of BtbN (`autobuild-2026-12-28-13-27`, GPL 3), the older one Ubuntu's; SVT-HEVC is tag v1.5.1 of github.com/OpenVisualCloud/SVT-HEVC. All were only run.

**A trap in measuring**: ffmpeg converts one side before it compares when a stream names its colours and the Y4M file does not; see "The second round". `tools/curve.py` puts the same names on both sides and pairs pictures by their numbers.

The four scenes of the second round are from *Tears of Steel* and *Sintel* and *Big Buck Bunny* (Blender Foundation, CC BY 3.0), cut with `-ss 40`, `-ss 415`, `-ss 120` and `-ss 60`, 8 seconds each. The soundtrack of Tears of Steel, which has other terms, was not used.

## Doing it again

```
python3 libs/hevcenc/tools/check.py bbhevcenc bbhevc FFMPEG out.jsonl CLIPS
python3 libs/hevcenc/tools/curve.py sizes.json --side 2 --clips A.y4m,B.y4m --cases bb/--speed/1,superfast/ssim,medium/ssim,x264-medium
python3 libs/hevcenc/tools/bd.py sizes.json --base superfast/ssim
python3 libs/hevcenc/tools/bench.py speed.json sizes.json CLIPS --cases bb/--speed/1,superfast/ssim,veryfast/ssim,medium/ssim
python3 libs/hevcenc/tools/bench.py one-core.json sizes.json CLIPS --frames 30 --cases bb/--speed/1@1,superfast/ssim@1,medium/ssim@1
python3 libs/hevcenc/tools/tables.py sizes.json speed.json
python3 libs/hevcenc/tools/opponent.py opponent.json CLIP
python3 libs/hevcenc/tools/rate.py bbhevcenc rate.json CLIPS
python3 libs/hevcenc/tools/hostile.py bbhevcenc FFMPEG 60
python3 libs/hevcenc/tools/stop.py bbhevcenc CLIP
```

Raw results are in `libs/hevcenc/results/`.
