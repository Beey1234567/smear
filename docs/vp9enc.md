# A VP9 encoder in Blood: `bbvp9enc`

29 December 2026. Blood v0.0.25; compared with libvpx-vp9 through ffmpeg 9.1 (BtbN build of 28 December, libvpx master) and ffmpeg 6.1.1 (Ubuntu 24.04, libvpx 1.14.0). 4 processors (AMD EPYC, Zen 4, virtual machine), 8 GB.

- `bbvp9enc` turns Y4M or raw pictures into VP9 (profile 0) in WebM, MP4 or IVF, in plain Blood, on all cores. All five checks fixed before the work are passed.
- **Files are smaller than those of libvpx.** Against the libvpx setting that takes the most similar time, over ten clips not used for tuning: speeds 9 and 7 give 40 % smaller files by VMAF and 33 to 35 % by SSIM, speed 5 gives 20 and 19 %.
- **Against libvpx `good -cpu-used 5` it is smaller and faster**: speed 7 needs 16 % fewer bits and half the time.
- **Realtime libvpx is faster than any speed here.** `-cpu-used 5` takes two thirds of the time of speed 9 and `-cpu-used 9` a third, with files that are larger by half or more. The gap in time is widest from 17 Mbit/s on.
- On one core speed 9 is twice as fast as the libvpx setting that comes closest in size, and its files are still smaller.
- FFmpeg, libvpx and `bbvp9` give exactly the encoder's pictures in 480 of 480 combinations, and files do not depend on the number of threads.
- An hour of damaged and hostile input: 88,827 runs without a fault. Before that the same test had found a crash with a bit rate and several threads, which is repaired.
- It needs more memory than libvpx, 0.5 to 0.7 GB for 1080p against 0.2 to 0.3, and reads 60 pictures before the first one comes out: not for calls or live pictures.
- Weak: pictures with much fine movement at the fast speeds (by SSIM up to 12 % larger than `good`), and bit rates on very short clips.
- Not tried: browsers, players, decoder chips, more than 4 processors. Nobody has looked at the pictures; quality is VMAF, SSIM and PSNR.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Valid files: ffmpeg, libvpx and `libs/vp9/` give the pictures of the encoder; at least 200 combinations | all | any left wrong | 480 of 480 | **passed** |
| One core: time against libvpx with one thread at equal quality and size, best setting | at least 0.5 times as fast | below 0.25 | 1.97 times as fast as `good -cpu-used 5`, the closest in size, with files 17 % smaller (speed 9, three clips) | **passed** |
| 4 cores: size at equal quality in the time of the nearest libvpx setting, median over at least 10 real clips | at most 5 % larger | some libvpx setting is faster and at least 25 % smaller | speed 9: -40 % VMAF, -33 % SSIM; speed 7: -41 %, -35 %; speed 5: -20 %, -19 %. No libvpx setting that was measured has smaller files by VMAF or SSIM in the median of the clips | **passed** |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal; 480 files with two numbers of threads each, and a test | **passed** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | 61 minutes, 88,827 runs, no fault; slowest 4.3 s, largest 496 MB | **passed** |

There is no libvpx setting of equal quality *and* size on one core, because its files are all larger. Read the strictest way, against the fastest realtime setting that was timed with one thread (`-cpu-used 7`) and leaving aside that its files are 1.6 times as large, speed 9 is 0.39 times as fast: between pass and stop.

## Use

```
blood build --release vp9enc.cli.main -o bbvp9enc

bbvp9enc clip.y4m -o clip.webm
bbvp9enc clip.y4m --speed 8 --quality 36 -o draft.webm
bbvp9enc clip.y4m --speed 2 --bitrate 2M --sound clip.opus -o web.webm
ffmpeg -v error -i film.mkv -f yuv4mpegpipe -pix_fmt yuv420p - | bbvp9enc - -o film.mp4
bbvp9enc --size 1920x1080 --fps 30000/1001 raw.yuv -o clip.ivf
```

| Option | Meaning |
|---|---|
| `--quality Q` | 1 (very good and large) to 63; 32 if nothing is said, which is a VMAF of about 95 on the test clips |
| `--bitrate B` | bits per second to aim at instead, such as `2M` |
| `--speed S` | 0 (slow and small) to 9; 5 if nothing is said |
| `--gop N` | the most pictures between key pictures, 256; new scenes begin with one anyway |
| `--sound FILE.opus` | Ogg Opus, for instance from `bbopus`, copied into the WebM file |
| `--tile-columns N` | cuts the picture into 2^N columns that decoders can work on side by side; as few as allowed if nothing is said |
| `--threads N` | as many as processors if nothing is said; the file does not depend on it |
| `--colour C`, `--full-range` | what the file says about the colours; nothing is converted |

Input is Y4M or raw 4:2:0 with 8 bits, from a file or a pipe. Output is WebM, Matroska, MP4 or IVF by the ending of the name. Other packages use `vp9enc.Crew` and `vp9enc.Encoder`; the way is shown in `libs/vp9enc/cli/main.blood`.

## VP9 and Opus through smear

```
smear -y -i short.mp4 -c:v libvpx-vp9 -crf 30 -b:v 0 out.webm
```

This command uses the native profile 0 encoder and the WebM writer. For constant quality, give `-b:v 0` and a whole CRF between 1 and 63. CRF 30 selects quality 22 at speed 5. The adjustment decreases toward both ends of the scale. A nonzero video bitrate, explicit profile or preset, and lossless mode are left to FFmpeg.

For a full MP4 or MOV with mono or stereo AAC, smear encodes Opus at 48 kHz (64 or 96 kbit/s respectively by default). Use `-an` for video alone. The writer carries each track's language and writes the final Opus packet even when it starts at the video end. Opus pre-skip means that packet can still hold audible samples.

On the five-second 720p compatibility fixture (case 54), smear and FFmpeg 9.0.2 both produced 150 frames and 240,000 decoded samples per channel. The native file was 2,062,638 bytes with SSIM 0.996756 against the input. FFmpeg's file was 2,101,066 bytes with SSIM 0.997496. This fixture was used to tune the quality setting.

## Speed and size

Ten test clips, 120 pictures each, 4 threads, all settings at the VMAF that `bbvp9enc --speed 5 --quality 32` has on the clip (84 to 97). Median over the clips of the median of 10 runs; every single run is in [times.json](../libs/vp9enc/results/times.json). Files compared by the area between the curves of size and quality, "-" means that `bbvp9enc` makes smaller files.

| Setting | Time | Pictures per second | Processor time | Memory |
|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | 5.0 s | 25 | 16.4 s | 260 to 621 MB |
| **`bbvp9enc --speed 7`** | 6.0 s | 21 | 19.5 s | 278 to 583 MB |
| **`bbvp9enc --speed 5`** | 7.7 s | 16 | 25.9 s | 266 to 659 MB |
| libvpx `realtime -cpu-used 9` | 1.6 s | 76 | 4.9 s | 115 to 206 MB |
| libvpx `realtime -cpu-used 7` | 2.1 s | 56 | 6.8 s | 113 to 208 MB |
| libvpx `realtime -cpu-used 5` | 3.6 s | 34 | 12.3 s | 113 to 207 MB |
| libvpx `good -cpu-used 5` | 13.6 s | 9 | 35.9 s | 176 to 327 MB |

| | against | takes, times as long | VMAF | SSIM | PSNR | |
|---|---|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 9` | 0.30 (0.18 to 0.72) | -43 % (-63 to -29) | -40 % (-62 to -13) | -36 % (-60 to -20) |  |
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 7` | 0.42 (0.25 to 1.04) | -38 % (-55 to -30) | -34 % (-50 to -15) | -32 % (-45 to -19) |  |
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 5` | 0.67 (0.44 to 1.56) | -40 % (-51 to -29) | -33 % (-45 to -15) | -29 % (-40 to -20) | nearest |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 5` | 2.43 (1.59 to 3.81) | -13 % (-41 to -1) | -8 % (-33 to +1) | -9 % (-20 to +3) |  |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 9` | 0.27 (0.17 to 0.55) | -47 % (-67 to -30) | -43 % (-68 to -16) | -39 % (-65 to -22) |  |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 7` | 0.35 (0.25 to 0.79) | -42 % (-55 to -30) | -38 % (-55 to -17) | -36 % (-49 to -21) |  |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 5` | 0.58 (0.44 to 1.18) | -41 % (-52 to -30) | -35 % (-50 to -17) | -31 % (-44 to -21) | nearest |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 5` | 2.16 (1.62 to 3.45) | -16 % (-41 to -8) | -15 % (-33 to -6) | -10 % (-25 to -5) |  |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 9` | 0.20 (0.12 to 0.42) | -50 % (-70 to -31) | -46 % (-70 to -17) | -42 % (-68 to -24) |  |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 7` | 0.27 (0.18 to 0.52) | -45 % (-56 to -32) | -41 % (-58 to -19) | -38 % (-52 to -22) |  |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 5` | 0.45 (0.30 to 0.77) | -43 % (-53 to -32) | -37 % (-54 to -18) | -33 % (-47 to -23) |  |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 5` | 1.65 (1.09 to 2.39) | -20 % (-43 to -12) | -19 % (-35 to -8) | -14 % (-32 to -6) | nearest |

Seconds by clip, median and range of 10 runs:

| Clip | **`bbvp9enc --speed 9`** | **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 9` | libvpx `realtime -cpu-used 5` | libvpx `good -cpu-used 5` |
|---|---|---|---|---|---|
| worldcup_far | 4.00 (3.79 to 5.80) | 6.19 (5.86 to 8.59) | 1.54 (1.36 to 3.18) | 3.19 (2.58 to 5.11) | 11.27 (7.88 to 20.14) |
| cosmos | 3.62 (3.15 to 5.02) | 5.24 (4.61 to 6.25) | 0.82 (0.68 to 1.49) | 2.15 (1.66 to 3.05) | 7.10 (5.78 to 9.66) |
| johnny | 0.86 (0.72 to 0.98) | 1.26 (1.10 to 1.46) | 0.44 (0.28 to 0.85) | 0.74 (0.64 to 0.83) | 3.00 (2.60 to 3.64) |
| bees | 2.43 (2.00 to 4.59) | 3.49 (2.74 to 3.99) | 1.47 (1.14 to 4.91) | 2.16 (1.97 to 6.03) | 8.08 (6.67 to 13.26) |
| soccer | 8.34 (7.36 to 10.97) | 11.76 (9.54 to 14.71) | 1.61 (1.22 to 3.52) | 4.00 (2.95 to 5.00) | 18.53 (15.46 to 22.41) |
| walk_zoo | 6.04 (5.18 to 6.89) | 9.21 (8.33 to 10.62) | 2.04 (1.42 to 3.16) | 4.54 (3.52 to 6.45) | 15.98 (14.20 to 19.88) |
| trees | 11.11 (9.72 to 13.29) | 16.27 (14.47 to 17.90) | 2.87 (1.66 to 7.18) | 4.86 (4.07 to 8.70) | 17.73 (13.73 to 31.51) |
| mountainbike | 11.42 (10.13 to 13.94) | 17.42 (15.31 to 19.96) | 2.10 (1.70 to 3.82) | 5.68 (4.41 to 7.47) | 20.60 (16.39 to 25.75) |
| carnaby | 1.84 (1.39 to 1.99) | 3.70 (2.58 to 4.13) | 1.32 (0.83 to 1.70) | 2.86 (1.97 to 3.56) | 7.01 (4.97 to 8.37) |
| sniper | 10.31 (9.29 to 11.49) | 14.70 (13.74 to 16.54) | 1.94 (1.63 to 3.38) | 4.75 (3.63 to 5.80) | 19.79 (18.18 to 24.75) |

"Nearest" is the setting whose time is closest, by the median ratio over the clips.

What this says:

- **`good` loses on both sides.** `-cpu-used 5` takes 1.7 to 2.4 times as long and its files are larger. `-cpu-used 4` and `3` were no slower on the three clips where they were timed; their files are larger as well. Two passes take about twice as long.
- **Realtime libvpx is faster than any speed here.** `-cpu-used 5` takes two thirds of the time of speed 9, `-cpu-used 9` a third. It pays with files that are larger by half or more. Who has no time and enough room should take it.
- Speed 9 is hardly faster than 7. With many bits (17 to 26 Mbit/s: sniper, mountainbike, trees, soccer) an encoding takes 8 to 11 seconds, with fewer 1 to 6: then the time seems to go into coding levels and not into searching.
- Speed 3 takes about the time of `good` and makes files smaller by a fifth to a quarter; speed 1 gains 1 to 3 % more for 1.7 times the time.
- Three times the memory of realtime libvpx, twice that of `good`.

Size at equal quality over all 13 test clips, median and range:

| | against | VMAF | SSIM | PSNR |
|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 9` | -37 % (-63 to -24) | -36 % (-85 to -2) | -34 % (-85 to -16) |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 9` | -39 % (-67 to -26) | -42 % (-86 to -7) | -39 % (-86 to -19) |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 9` | -42 % (-70 to -27) | -46 % (-86 to -9) | -40 % (-86 to -21) |
| **`bbvp9enc --speed 3`** | libvpx `realtime -cpu-used 9` | -42 % (-71 to -27) | -44 % (-71 to -11) | -44 % (-86 to -24) |
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 7` | -38 % (-55 to -27) | -33 % (-86 to -6) | -31 % (-85 to -12) |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 7` | -39 % (-55 to -28) | -35 % (-86 to -11) | -34 % (-86 to -14) |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 7` | -42 % (-56 to -30) | -37 % (-87 to -12) | -36 % (-86 to -16) |
| **`bbvp9enc --speed 3`** | libvpx `realtime -cpu-used 7` | -42 % (-57 to -30) | -39 % (-59 to -14) | -40 % (-86 to -19) |
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 5` | -40 % (-84 to -27) | -33 % (-82 to -6) | -29 % (-82 to -9) |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 5` | -40 % (-52 to -28) | -34 % (-83 to -10) | -30 % (-83 to -11) |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 5` | -42 % (-53 to -29) | -37 % (-83 to -12) | -32 % (-83 to -13) |
| **`bbvp9enc --speed 3`** | libvpx `realtime -cpu-used 5` | -42 % (-54 to -29) | -38 % (-84 to -14) | -34 % (-83 to -17) |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 5` | -12 % (-41 to -1) | -6 % (-33 to +12) | -8 % (-28 to +13) |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 5` | -14 % (-41 to -6) | -14 % (-33 to +4) | -10 % (-30 to +4) |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 5` | -19 % (-43 to -10) | -19 % (-35 to +2) | -14 % (-32 to +2) |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 5` | -19 % (-44 to -10) | -21 % (-40 to -0) | -17 % (-36 to -3) |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 4` | -15 % (-49 to +3) | -6 % (-45 to +29) | -3 % (-20 to +17) |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 4` | -17 % (-49 to -2) | -12 % (-46 to +23) | -6 % (-21 to +9) |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 4` | -19 % (-50 to -6) | -17 % (-47 to +21) | -12 % (-28 to +8) |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 4` | -19 % (-51 to -6) | -21 % (-51 to +15) | -16 % (-33 to +5) |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 3` | -11 % (-39 to +13) | -3 % (-31 to +46) | +1 % (-15 to +27) |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 3` | -14 % (-39 to +9) | -9 % (-31 to +40) | -3 % (-19 to +23) |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 3` | -17 % (-41 to +10) | -15 % (-34 to +37) | -9 % (-26 to +21) |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 3` | -17 % (-42 to +6) | -18 % (-39 to +32) | -14 % (-30 to +18) |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 5`, two passes | -13 % (-55 to +5) | -0 % (-37 to +15) | -3 % (-40 to +11) |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 5`, two passes | -15 % (-55 to -6) | -6 % (-38 to +1) | -6 % (-43 to +2) |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 5`, two passes | -20 % (-56 to -13) | -9 % (-40 to -3) | -10 % (-43 to -3) |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 5`, two passes | -21 % (-56 to -14) | -11 % (-44 to -5) | -12 % (-45 to -5) |

By clip, speed 7 against `good -cpu-used 5` ("-": smaller files of `bbvp9enc`):

| Clip | VMAF | SSIM | PSNR |
|---|---|---|---|
| bees | -20 % | -24 % | -25 % |
| carnaby | -8 % | -12 % | -8 % |
| cosmos | -18 % | -22 % | -22 % |
| johnny | -27 % | -26 % | -19 % |
| mountainbike | -20 % | -9 % | -5 % |
| neon | -6 % | +3 % | +3 % |
| quad | -11 % | +4 % | +4 % |
| sniper | -13 % | -6 % | -10 % |
| soccer | -41 % | -33 % | -19 % |
| spreadsheet | -38 % | -20 % | -30 % |
| trees | -13 % | -17 % | -10 % |
| walk_zoo | -14 % | -9 % | -5 % |
| worldcup_far | -13 % | -14 % | -10 % |

**Where it is weak:** quad, neon and carnaby, camera pictures with much fine movement. Among the tuning clips `wikipedia`, a scrolled page, was about 39 % larger than with `good -cpu-used 5` in the last measurement, before the final improvements; `spreadsheet`, the screen recording among the test clips, is 38 % smaller.

### One core

Three clips, everything with `--threads 1` or `-threads 1`, 10 runs ([times-one-thread.json](../libs/vp9enc/results/times-one-thread.json)).

| Setting | Time | Pictures per second | Processor time | Memory |
|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | 11.1 s | 11 | 11.1 s | 143 to 296 MB |
| **`bbvp9enc --speed 7`** | 12.3 s | 10 | 12.3 s | 143 to 294 MB |
| **`bbvp9enc --speed 5`** | 16.4 s | 7 | 16.3 s | 142 to 291 MB |
| libvpx `realtime -cpu-used 7` | 4.0 s | 30 | 4.2 s | 95 to 167 MB |
| libvpx `good -cpu-used 5` | 21.9 s | 5 | 22.1 s | 154 to 278 MB |
| libvpx `good -cpu-used 4` | 23.5 s | 5 | 23.7 s | 155 to 277 MB |

| | against | takes, times as long | VMAF | SSIM | PSNR | |
|---|---|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | libvpx `realtime -cpu-used 7` | 0.39 (0.28 to 0.47) | -39 % (-46 to -38) | -39 % (-48 to -33) | -34 % (-44 to -29) |  |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 5` | 1.97 (1.74 to 2.68) | -17 % (-17 to -4) | -17 % (-20 to -5) | -9 % (-20 to -1) | nearest |
| **`bbvp9enc --speed 9`** | libvpx `good -cpu-used 4` | 2.11 (1.74 to 2.94) | -17 % (-24 to -4) | -18 % (-23 to -5) | -6 % (-20 to +2) |  |
| **`bbvp9enc --speed 7`** | libvpx `realtime -cpu-used 7` | 0.35 (0.27 to 0.45) | -43 % (-50 to -39) | -44 % (-52 to -35) | -39 % (-48 to -30) |  |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 5` | 1.78 (1.68 to 2.56) | -18 % (-23 to -11) | -22 % (-23 to -13) | -16 % (-21 to -9) | nearest |
| **`bbvp9enc --speed 7`** | libvpx `good -cpu-used 4` | 1.91 (1.67 to 2.81) | -23 % (-25 to -12) | -24 % (-26 to -13) | -12 % (-21 to -5) |  |
| **`bbvp9enc --speed 5`** | libvpx `realtime -cpu-used 7` | 0.27 (0.19 to 0.32) | -47 % (-52 to -40) | -46 % (-54 to -36) | -42 % (-51 to -32) |  |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 5` | 1.34 (1.18 to 1.83) | -20 % (-27 to -18) | -24 % (-26 to -17) | -21 % (-23 to -14) | nearest |
| **`bbvp9enc --speed 5`** | libvpx `good -cpu-used 4` | 1.43 (1.18 to 2.01) | -27 % (-27 to -18) | -27 % (-28 to -18) | -17 % (-23 to -11) |  |

Even at speed 9 the files are smaller than those of any libvpx setting here, so there is no pair of exactly equal size. The closest in size are those of `good`, and they take 1.3 to 2 times as long. The fastest realtime libvpx of this table takes 0.39 of the time of speed 9, for files that are larger by 1.6.

### Slow settings and 4K

3 clips, 3 runs, 4 threads ([times-slow.json](../libs/vp9enc/results/times-slow.json)):

| Setting | Time | Pictures per second | Processor time | Memory |
|---|---|---|---|---|
| **`bbvp9enc --speed 3`** | 10.9 s | 11 | 32.0 s | 292 to 581 MB |
| **`bbvp9enc --speed 1`** | 18.0 s | 7 | 56.1 s | 290 to 578 MB |
| libvpx `good -cpu-used 5` | 10.5 s | 11 | 27.6 s | 172 to 294 MB |
| libvpx `good -cpu-used 5`, two passes | 19.5 s | 6 | 37.5 s | 239 to 422 MB |
| libvpx `good -cpu-used 4` | 9.7 s | 12 | 28.6 s | 174 to 289 MB |
| libvpx `good -cpu-used 3` | 8.3 s | 14 | 27.1 s | 172 to 292 MB |

| | against | takes, times as long | VMAF | SSIM | PSNR | |
|---|---|---|---|---|---|---|
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 5` | 0.96 (0.70 to 2.13) | -21 % (-31 to -19) | -26 % (-31 to -23) | -26 % (-27 to -22) | nearest |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 5`, two passes | 1.79 (1.34 to 3.82) | -21 % (-22 to -21) | -11 % (-13 to -11) | -19 % (-20 to -19) |  |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 4` | 0.89 (0.57 to 2.21) | -27 % (-29 to -18) | -29 % (-30 to -22) | -23 % (-26 to -19) |  |
| **`bbvp9enc --speed 3`** | libvpx `good -cpu-used 3` | 0.76 (0.62 to 2.19) | -24 % (-28 to -16) | -25 % (-25 to -20) | -19 % (-21 to -16) |  |
| **`bbvp9enc --speed 1`** | libvpx `good -cpu-used 5` | 0.58 (0.49 to 1.46) | -23 % (-33 to -21) | -27 % (-33 to -26) | -27 % (-30 to -25) |  |
| **`bbvp9enc --speed 1`** | libvpx `good -cpu-used 5`, two passes | 1.08 (0.93 to 2.61) | -23 % (-26 to -21) | -15 % (-15 to -13) | -21 % (-22 to -21) | nearest |
| **`bbvp9enc --speed 1`** | libvpx `good -cpu-used 4` | 0.54 (0.40 to 1.51) | -28 % (-32 to -23) | -30 % (-32 to -25) | -26 % (-26 to -22) |  |
| **`bbvp9enc --speed 1`** | libvpx `good -cpu-used 3` | 0.46 (0.43 to 1.50) | -25 % (-30 to -20) | -26 % (-28 to -23) | -22 % (-22 to -20) |  |

neon, 60 pictures of 3840x2160, 3 runs ([times-4k.json](../libs/vp9enc/results/times-4k.json)):

| Setting | Time | Pictures per second | Processor time | Memory |
|---|---|---|---|---|
| **`bbvp9enc --speed 9`** | 5.9 s | 10 | 21.4 s | 1847 to 1847 MB |
| **`bbvp9enc --speed 7`** | 7.4 s | 8 | 26.8 s | 1847 to 1847 MB |
| **`bbvp9enc --speed 5`** | 10.5 s | 6 | 38.4 s | 2126 to 2126 MB |
| libvpx `realtime -cpu-used 9` | 2.5 s | 24 | 8.2 s | 485 to 485 MB |
| libvpx `realtime -cpu-used 7` | 3.5 s | 17 | 12.1 s | 482 to 482 MB |
| libvpx `good -cpu-used 5` | 15.5 s | 4 | 43.0 s | 886 to 886 MB |

### The best command of libvpx

Two clips, 23 variants, 3 runs each ([opponent.txt](../libs/vp9enc/results/opponent.txt)); this series ran before the rule about disturbed runs below, so only large differences in time count.

- Realtime, `-cpu-used 7`: the usual `-threads 4 -row-mt 1 -tile-columns 2` with `-lag-in-frames 0` was not beaten beyond the noise. One column took longer, more columns or 8 threads changed nothing, `-aq-mode 3` made files up to 3 % larger, and looking ahead made them up to 2 % smaller.
- `good -cpu-used 5`: none of ten switches (look ahead, adaptive steps, frame-parallel, rows, columns, threads, TPL, alternate references) changed the size by more than 1 % or the time beyond the noise.
- Two passes, `good -cpu-used 5`: over all 13 clips a median of 1 % larger by VMAF and 3 % smaller by SSIM than one pass, between a quarter smaller and a quarter larger, in twice the time. By SSIM this is the best that libvpx did, and speed 9 here only draws level with it.
- ffmpeg 6.1.1 with libvpx 1.14.0 writes the same bytes and was never faster.

### Method

- A run is a whole program, from Y4M in memory (`/dev/shm`) to WebM in memory, the old file removed. All settings take turns; one round to warm up, then 10.
- The machine is a virtual one, and for hours its host gave up to half of the processors to others. A run in which it took more than 5 % (`steal` in `/proc/stat`) was repeated at once, at most three times, and the least disturbed one counts, whatever its time. A first series without this rule was thrown away: its times varied by a factor of three. The ranges are still wide.
- VMAF (model 0.6.1), SSIM and PSNR of luma from libvmaf in ffmpeg 9.1, against the source. Curves have four qualities for each setting; between them a monotone cubic through the logarithm of the size.
- Tuning was done on six clips, the numbers here come from others.

### A check on other films

Done after the report by somebody else, with 13 scenes of 8 seconds that had no part in it: Tears of Steel (seven, two of them scaled to 960 wide), Big Buck Bunny (three, one scaled), Sintel (three, 720p). All are under CC BY and come from files that were compressed before. libvpx and x264 are those of ffmpeg n9.0.2, libvpx with `-b:v 0 -row-mt 1 -tile-columns 2 -threads 4`; `--quality` 20, 27, 35 and 44 against CRF 22, 29, 37 and 46, x264 19, 23, 27 and 32; BD-rate with straight lines between the points, 4 processors, time the median of three runs in turns. None of the files says anything about its colours, so nothing is converted before the comparison.

| | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF | Time in that of `good -cpu-used 5` |
|---|---|---|---|---|---|
| `--speed 5` against libvpx `good -cpu-used 5` | -21 % | -22 % | -27 % | -44 to -7 % | 0.40 |
| against libvpx `good -cpu-used 2` | -18 % | -17 % | -19 % | | 1.20 |
| against libvpx `realtime -cpu-used 5` | -39 % | -40 % | -37 % | -56 to -32 % | 0.29 |
| against x264 `medium` | -36 % | -35 % | -16 % | -52 to -17 % | 0.37 |
| `--speed 9` against libvpx `realtime -cpu-used 5` | -32 % | -31 % | -30 % | -52 to -23 % | 0.29, itself 0.25 |
| `--speed 9` against libvpx `good -cpu-used 5` | -12 % | -13 % | -19 % | | |

- **It has smaller files than libvpx in all 13 scenes**, by all three measures, at both speeds.
- 260 small files with settings by chance: ffmpeg's own decoder, libvpx and `bbvp9` give the same pictures for all. 142,400 damaged inputs: no crash, slowest 0.1 s.
- Bit rates of 200, 800 and 3,000 kbit/s for 8 seconds: within 1 %.
- Sound of exactly the length of the film lost its last packet, 6.5 ms.
- A stopped run (Ctrl-C, SIGTERM) leaves an unfinished file.

## How it works

Everything about the format comes from the decoder in this repository: `libs/vp9/`, its tables and its document. The specification was not opened again. Nothing was read or taken from libvpx, SVT-VP9, FFmpeg or other encoders; they were only run. Ideas from publications are named in the code.

- **A pyramid of pictures.** Of up to 16 pictures the last is coded first, then the middle one, then those in the middle of the halves, and so on. Each is predicted from the nearest coded pictures before and after it, or from the mean of two. All pictures are coded hidden and then shown by a picture of one byte. That is what makes files small, and pictures of the same height do not need each other, so the threads work on whole pictures without waiting for rows.
- **Looking ahead.** All searches between pictures of the source are done before anything is coded, 25 to 41 pictures behind the present group. Going back from the last known picture to the first, each block of 32x32 hands on what it is worth to where it is predicted from. A picture on which much depends gets a smaller step, a superblock on which little depends dearer bits. Without this, with fixed steps for each height, files were 7 to 10 % larger.
- **Groups only as long as they pay.** Before a pyramid is chosen its cost is compared with that of the same pictures one after the other. For scrolled text a chain is right, and the pyramid cost a third more.
- **Only writing is a chain.** The probabilities a picture is written with follow from the picture written before it. But choosing blocks only needs estimates, and takes them from the pictures it refers to. So all heavy work is parallel; the chain is about 2 % of the time.
- **The search** compares blocks with four planes of each reference: whole samples, half a sample to the right, down, and both, and with means of them. The real filter runs only for the one to four best candidates. The best vectors of the look ahead, of the neighbours and of the square around are where it begins.
- **Cutting.** Squares from 64x64 to 8x8, halves of them at speeds 0 to 4, by squared error and bits at a price of 0.08 of a squared step for each bit. Blocks smaller than 8x8 are not used.
- **Levels** are rounded to the nearest, then each may become one less and the last ones may go, if that costs less in error than it saves in bits.
- **Bit rate.** The size of a picture is close to K x (differences found by the look ahead) / step. K differs between clips, but hardly within one: between qualities 22 and 46 it changed by less than a factor of 1.5. So the step follows from the look ahead, and K from finished groups; always the same ones, whatever the number of threads.
- **Sixteen bits.** The format demands that nothing on the way back from coefficients leaves 16 bits. Coarse steps can break that with extreme noise, and then decoders show different pictures. Such blocks are found and repaired, see [Correctness](#correctness).

### What was tried and what it gave

Files at equal quality, mean of the tuning clips (raw numbers: `libs/vp9enc/results/trials.txt`). "-" is smaller.

| Tried | VMAF | SSIM | |
|---|---|---|---|
| The search in planes between the samples instead of the real filter | -5 % | -5 % | kept, with half the time |
| Blocks predicted inside the picture, in all pictures | -6 % | -8 % | kept |
| Half as high a price for bits as at first | -4 % | -5 % | kept |
| Steps from the look ahead, with an exponent of 0.5 | -7 to -10 % | -3 to -9 % | kept |
| The look ahead on full pictures instead of small ones, and groups that pay | -12 % | -10 % | kept; a third on scrolled text |
| Assuming that what is reused goes on being reused | -2 % | -1 % | kept |
| 41 pictures to look ahead instead of 25 | -6 % | -3 % | speeds 0 to 3, needs 65 MB more at 1080p |
| Two candidates coded for real instead of one | -3 % | -1 % | speeds 0 to 5, 15 % more time |
| Each level may become one less, rounding to the nearest | -4 % | -1 % | kept |
| Blocks with two references | -1 % | -6 % | kept |
| Halves of squares | -2 % | -3 % | speeds 0 to 4, 50 % more time |
| No blocks of 8x8 | +14 % | +10 % | no |
| Other filters chosen by a rough measure | +2 % | 0 % | no; chosen by real coding at speeds 0 to 3 |
| Vectors in eighths of a sample | 0 % | +1 % | only at speed 0 |
| Other steps in parts of a picture (segments), by what depends on them | +1 % | +4 % | no |
| The same by how busy they are | +5 % | -1 % | no |
| Noise taken out of the lowest pictures of the pyramid | 0 % | 0 % | no |
| Two past references in those pictures | 0 % | 0 % | no |
| Filter level 40 % higher or lower | 0 % | 0 % | left as it was |

## Correctness

- **Three decoders.** 480 combinations of 26 sizes from 1x1 to 1920x1080, ten kinds of content, all speeds, qualities 1 to 63 or a bit rate, group lengths, columns of tiles, three file formats and one to seven threads: FFmpeg's own decoder, libvpx (`vpxdec`) and `bbvp9` give exactly the pictures that the encoder says it made, in all 480 ([check.jsonl](../libs/vp9enc/results/check.jsonl)). After the last merge with main, 90 further combinations: all right ([check-merged.jsonl](../libs/vp9enc/results/check-merged.jsonl)). By hand: 16384x64, 64x16384, 16384x2176, 5120x2880 and 8192x4320.
- **Threads.** Each of the 480 files was made twice with different numbers of threads, and both had the same bytes. A test compares 1, 2 and 4 threads.
- **Hostile input, 61 minutes:** 88,827 runs with damaged headers, absurd sizes and options, cut and endless input, and damaged sound; no crash, no hang, no fault. The slowest took 4.3 s (21 pictures of noise at speed 1 with one thread), the largest 496 MB (1x16384). 4,684 of the files were decoded and compared ([hostile.txt](../libs/vp9enc/results/hostile.txt)).
- **Extreme pictures, 25 minutes:** 16,041 files of samples 0 and 255 in noise, stripes and waves at coarse steps; FFmpeg 6.1, FFmpeg 9.1 and libvpx agree on all ([extreme.txt](../libs/vp9enc/results/extreme.txt)). This ran before the last two repairs below, which do not touch how pictures of these sizes are coded.
- **Containers.** ffprobe, FFmpeg and `bbvp9` read IVF, WebM and MP4 and find the same pictures. Opus sound in WebM comes out sample for sample as from the Ogg file.

These tests found faults that ordinary clips did not show. All are repaired:

- A file depended on the number of threads: vectors of another picture were used as a starting point for a search (1 of the first 240 combinations).
- With extreme noise and coarse steps the way back from the coefficients left 16 bits, and FFmpeg 6.1 and libvpx showed different pictures. Blocks are now checked; the limit was too loose at first and still let 1 of 9,898 files through.
- **A crash with a bit rate and several threads.** What was known of a group could be dropped while its sizes were awaited. Blood's check of the subtraction stopped the program; no wrong file was written. With 1 to 8 threads one long, small video crashed in 32 of 60 runs. After the repair: none in 60 runs, and a test holds it.
- Pictures above 4K were held in the same number as small ones, more than 6 GB for 8192x4320 by calculation.
- The first hostile run was stopped twice: it ran on an overloaded machine, where valid work took 7 seconds, and its memory limit forgot the room around thin pictures. The limit now follows from the size that the program is told. The result above is from one full hour with the final program.

## Limits

- 8 bits, 4:2:0, progressive, from 1x1 to 16384 in each direction and 35,651,584 samples in all (level 6.2). Everything else is refused with a message, 10 bits and 4:4:4 among it.
- Output starts late: with 4 threads 60 pictures are read before the first packet comes, 76 at speeds 0 to 3. This is no encoder for calls or live pictures.
- Memory grows with the picture: 1920x1080 takes 0.5 to 0.7 GB with 4 threads and 0.3 GB with one, 1280x720 0.3 GB, 3840x2160 2.1 GB. It does not grow with the length: 1,000 and 10,000 small pictures took 21 and 25 MB. Each picture is held with 96 samples around it, so thin ones cost more than they look: 1x16384 takes 0.4 GB with one thread and 0.9 GB with four, and up to 1.5 GB with 64.
- Above 3840x2160 (10 million samples with that room) pyramids have 8 pictures instead of 16 and the look ahead is 10 instead of 24 or 40. Otherwise 8192x4320 would need more than 6 GB; now it takes 3.6 GB. The price in size was not measured.
- A flash or a cut that lasts one picture gives two key pictures.
- Scrolled text is coded as a chain, one picture after the other, so more than one thread hardly helps there.
- Sound is copied from Ogg Opus with one or two channels into WebM only, and ends with the pictures.
- A bit rate is met over a whole file, not over short times as streaming would need, and short clips give little time to correct a wrong start. On nine test clips of 2 to 5 seconds it was met within 5 % in 13 of 18 cases. Soccer, all noise and 2.4 seconds long, came out 32 and 21 % too large, johnny (2 seconds) 10 and 8 %. Where even quality 63 is larger than asked for, the file is too large as well (`libs/vp9enc/results/rates.txt`).

## Not known

- More than 4 processors. The pyramid gives up to eight pictures to work on at the same time; beyond that the gain must end.
- Other processors. The build needs AVX2 and does not use AVX-512, which this processor has and libvpx may use.
- Players, browsers and decoder chips were not tried; only FFmpeg, libvpx and `bbvp9`. Pictures that are shown by a packet of one byte are part of the format, and libvpx writes them too.
- Nobody has watched the results. All statements about quality are VMAF, SSIM and PSNR.

## Blood

No wrong result of compiled code was seen. Good to know:

- **The byte multiplication `vpmaddubsw` can be reached after all**; `vp9.md` says that it cannot. A loop over the lanes that adds two products and cuts them off at 16 bits becomes that instruction (`libs/vp9enc/taps.blood`), but only while the compiler sees nothing special about the taps: they must come from memory, through a function that is not put in place, and no two products may use the same copy. The filter then needs half the instructions of the one in `libs/vp9/inter.blood`, with the same results. The decoder could use it as well.
- `h264enc.mean` in front of a sum of absolute differences spoils `vpsadbw`: the compiler mixes both loops. The mean written as `(a | b) - ((a ^ b) >> 1)` does not.
- Rounding multiplication (`vpmulhrsw`) was not found; the plain high half (`vpmulhw`) is.
- `(a, b) = (b, a)` is refused; tuples can only be bound with `let`. A field cannot have a tuple as its default value.
- `try` takes a call with one kind of failure only.

## Doing it again

```sh
blood build --release vp9enc.cli.main -o bbvp9enc && blood build --release vp9.cli.main -o bbvp9
blood test libs/vp9enc --release && blood test libs/vp9 --release
cd libs/vp9enc/tools

# Three decoders, 480 combinations, two numbers of threads each
python3 check.py ./bbvp9enc FFMPEG /usr/bin/vpxdec ./bbvp9 check.jsonl trees.y4m johnny.y4m cosmos.y4m --count 480
# Damaged and hostile input for an hour; the hunt for files that decoders disagree about
python3 hostile.py ./bbvp9enc 61 --seed 77 --jobs 2
python3 extreme.py ./bbvp9enc 25 ffmpeg:/usr/bin/ffmpeg vpxdec:/usr/bin/vpxdec ffmpeg:FFMPEG

# Size against quality, then times at equal VMAF (nothing else may run), then both together
python3 quality.py ./bbvp9enc FFMPEG curves.json own-9,own-7,own-5,own-3 CLIPS.y4m --points 26,32,38,45
python3 quality.py ./bbvp9enc FFMPEG curves.json rt-9+lag0,rt-8+lag0,rt-7+lag0,rt-5+lag0,good-5,good-4,good-3,good2-5 CLIPS.y4m --points 36,43,50,57
python3 bench.py ./bbvp9enc FFMPEG times.json own-9,own-7,own-5,rt-9+lag0,rt-7+lag0,rt-5+lag0,good-5 CLIPS.y4m --curves curves.json
python3 bench.py ./bbvp9enc FFMPEG times-one-thread.json own-9+t1,own-7+t1,own-5+t1,rt-7+lag0+t1,good-5+t1,good-4+t1 worldcup_far.y4m cosmos.y4m johnny.y4m --curves curves.json
python3 report.py curves.json times.json
# The best command of libvpx
python3 opponent.py opponent.txt 3 45 FFMPEG rt-7+lag0,rt-7,rt-7+lag0+aq0,rt-7+lag0+c1,rt-7+lag0+t8 worldcup_far.y4m

python3 -I forward.py > ../waves.blood     # the forward transforms
```

Names such as `rt-7+lag0` are explained in `libs/vp9enc/tools/commands.py`; `times.json` has every command in full. The commands of libvpx are of this kind:

```sh
ffmpeg -i IN.y4m -c:v libvpx-vp9 -deadline realtime -cpu-used 7 -threads 4 -crf 45 -b:v 0 -row-mt 1 -tile-columns 2 -lag-in-frames 0 OUT.webm
ffmpeg -i IN.y4m -c:v libvpx-vp9 -deadline good -cpu-used 5 -threads 4 -crf 45 -b:v 0 -row-mt 1 -tile-columns 2 OUT.webm
```

### Clips

From the [test set of the AOM common test conditions](https://media.xiph.org/video/aomctc/test_set/), the first 120 pictures (Neon1224: 60). Terms are in the file `..._Copyright.txt` beside each clip and were read before the clip was loaded. No clip is in the repository.

| Name | File | Author | Terms |
|---|---|---|---|
| *for tuning* | | | |
| glasshalf | b1_syn/GlassHalf_1920x1080p_24p_8bit_420 | Blender Cloud, Ton Roosendaal | CC BY 4.0 |
| motorcycle | a2_2k/Motorcycle_1920x1080_30fps_8bit | Neil Birkbeck | CC BY-SA 4.0 |
| skater | a2_2k/Skater227_1920x1080_30fps (10 to 8 bits) | James Leslie Skinner | CC BY-SA 4.0 |
| walking | a2_2k/WalkingInStreet_1920x1080_30fps (upright) | Victor Cherepanov | CC BY-SA 4.0 |
| wikipedia | b2_scc/Wikipedia_1920x1080p30 | Thomas Daede | CC0 |
| worldcup | a2_2k/WorldCup_1920x1080_30p | James Leslie Skinner | CC BY-SA 4.0 |
| *for testing only* | | | |
| bees | a2_2k/Vertical_bees_1080x1920_2997 | James Leslie Skinner | CC BY-SA 4.0 |
| carnaby | a2_2k/Vertical_Carnaby_1080x1920_5994 | James Leslie Skinner | CC BY-SA 4.0 |
| cosmos | b1_syn/CosmosTreeTrunk_sdr_2048x858_25_8bit | Blender Foundation | CC BY 3.0 |
| johnny | a3_720p/Johnny_1280x720_60 | Vidyo | public domain |
| mountainbike | a2_2k/MountainBike_1920x1080_30fps_8bit | Neil Birkbeck | CC BY-SA 4.0 |
| neon | a1_4k/Neon1224_3840x2160_2997fps (10 to 8 bits) | James Leslie Skinner | CC BY-SA 4.0 |
| quad | e_nonpristine/Shaky_Quad_1920x1080_30fps | Илья Гаврилюк | CC BY-SA 4.0 |
| sniper | b1_syn/Sniper_1920x1080P_30fps_8bit | [bass]-The Black Knight | CC BY-SA 4.0 |
| soccer | e_nonpristine/Noise_Soccer_1920x1080_50fps | Ady Metzeler | CC BY-SA 4.0 |
| spreadsheet | b2_scc/Spreadsheet_1920x1080_30fps_8bit_420_130f | Netflix | CC BY 4.0 |
| trees | a2_2k/TreesAndGrass_1920_1080_30fps_8bit | Hangyu Kuang | CC BY-SA 4.0 |
| walk_zoo | e_nonpristine/Shaky_Walk_1920x1080_25fps | Maks PlayGames | CC BY-SA 4.0 |
| worldcup_far | a2_2k/WorldCup_far_1920x1080_30p | James Leslie Skinner | CC BY-SA 4.0 |

**Left alone:** the clips of the same set under CC BY-NC-ND (most from Netflix), from NTIA (terms of their own, for research and development), Vidyo3 and the slides of Tencent (only for making standards), Life (only for benchmarks and research, rights kept), and the older collection at media.xiph.org/video/derf, which is only "believed" to be free. The test films of libvpx and the specification of VP9 were not opened.

### Programs

- FFmpeg 9.1, static build of BtbN, `ffmpeg-n9.1-latest-linux64-gpl-9.1.tar.xz` of 28 December 2026 (SHA-256 `af0549dc6a0c9f60051ec9a535f965602012356a2b97ff968e17db289d747d1f`), GPL 3, with libvpx, libvmaf (BSD 2-clause) and libopus.
- Ubuntu 24.04: ffmpeg 6.1.1 (GPL), vpx-tools 1.14.0 (BSD 3-clause).
