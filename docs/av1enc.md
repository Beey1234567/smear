# AV1 encoder in Blood: `bbav1enc`

29 December 2026. Blood v0.0.25, SVT-AV1 4.3.0, FFmpeg n9.1 (static GPL build with libx264, libdav1d, libaom, libvmaf), dav1d and aomdec of Ubuntu 24.04. 4 processors, virtual machine, 8 GB.

`libs/av1enc/` encodes raw 8 bit 4:2:0 video as AV1, main profile, to MP4, IVF or plain units, in plain Blood on all processors. The format was taken from the decoder in `libs/av1/`.

1. **The files are valid.** 540 combinations of size, content and options with the present version (1,080 with the first): ffmpeg with dav1d, ffmpeg with libaom and `bbav1` all give exactly the pictures that the encoder keeps.
2. **4 cores: between SVT-AV1's presets 10 and 9 in time, and near preset 9 in size.** The default takes 1.14 times as long as preset 10 (median of four film scenes) and makes files 14 % smaller by VMAF and 20 % by SSIM. Against preset 9 it takes 0.92 times as long; its files are 3.5 % larger by VMAF and 6.5 % smaller by SSIM.
3. `--speed 1` takes as long as preset 8 and is level with it on film scenes (+1.3 % by VMAF, +1.0 % by SSIM), but not on the clips of the first report (+16 %, +9 %).
4. **Against x264 `medium`** files are 25 % smaller by VMAF and 12 % by SSIM on the film scenes, in half the time. On the clips of the first report it is 16 % and 0 %.
5. **SVT-AV1 still wins where more time is allowed**, and on two clips with much small motion.
6. The second round found that most of what a check on other films had seen as loss came from the comparison. What was really weak were cuts, still scenes and one strength of CDEF for everything; see "The second round".
7. The file is the same, byte for byte, with 1, 2 and 4 threads, and from a pipe.
8. Damaged and absurd input: 181,043 runs in 20 minutes with the present version, 683,442 in an hour with the first; no crash, no hang.
9. A run that is stopped or fails leaves no unfinished file under the output's name.
10. Memory at 1080p: 440 to 550 MB; SVT-AV1 takes 720 to 1,000 with its fastest settings. If only size or speed counts, use SVT-AV1. The use of this encoder is that the tools here can write AV1 without ffmpeg, at the level of SVT-AV1's fast presets.

## The second round

29 December 2026. A check on other films (below) had shown files up to 163 % larger than those of SVT-AV1's preset 9, and a VMAF that stopped rising in Big Buck Bunny however many bytes were spent.

**That was the comparison, not the encoder.** `bbav1enc` writes into its files what players assume for the size, BT.709 for large pictures. The Y4M clips and the files of SVT-AV1 say nothing. ffmpeg then converts one of the two sides to other colours before it compares them, without a word, which changes luma wherever colours are strong. The same file of Bunny has a VMAF of 92.1 without equal tags and 95.6 with them; a file of SVT-AV1 has 95.8 both times. `libs/av1enc/tools/curves.py` puts the same tags on both sides and did so for all numbers of this report; `--no-tags` shows what happens without. Whoever compares files should do the same, or encode with `--colour unknown`.

### Against the numbers fixed for this round

| Check | Pass | Result | |
|---|---|---|---|
| Median size against the SVT-AV1 preset nearest in time, over films not used for tuning, VMAF and SSIM | at most +5 % each | to be checked by somebody else. On the four scenes used for tuning -6 and -14 %, on the ten clips of the first report -7 and -12 %; against preset 9 alone +3.5 and -6.5 %, and +7.9 and -0.5 % | open |
| Size against x264 `medium`, the same films, VMAF | at least 20 % smaller | the same; 25 % smaller on the four scenes | open |
| Worst scene of the four, against preset 10 | at most +20 % by VMAF | Tears of Steel at 40 s and at 415 s, -13 % | pass |
| Clips of the first report | medians not worse by more than 1 point | +0.2 by VMAF, -0.6 by SSIM | pass |
| Time at the default speed, against preset 10 | at most 1.25 times, median | 1.14 on the four scenes (1.09 to 1.28), 1.01 on the ten clips (0.74 to 1.35) | pass |
| Valid files; 1, 2, 4 threads; 20 minutes of hostile input | as before | 540 combinations, all equal; 181,043 runs, no fault | pass |

### The four scenes

Eight seconds each, cut with `ffmpeg -ss S -t 8 -i FILM -an -vf format=yuv420p,setsar=1`. Size at equal quality in percent, by VMAF and SSIM; negative means that `bbav1enc` is smaller. "Before" is the version of the first report.

| Scene | Before, against preset 10 | Now | Before, against preset 9 | Now | `--speed 1` against preset 8 | Now against x264 medium |
|---|---|---|---|---|---|---|
| Big Buck Bunny, 60 s | +12, +13 | -14, -16 | +29, +26 | +0, -5 | +5, +4 | -26, -12 |
| Tears of Steel, 415 s | -14, -5 | -13, -6 | +4, +1 | +4, -0 | +2, +9 | -25, -12 |
| Tears of Steel, 40 s | -16, -21 | -13, -24 | +1, -11 | +4, -13 | +0, -2 | -21, -2 |
| Sintel, 120 s | -33, -24 | -26, -31 | -5, +0 | +3, -8 | -1, -3 | -24, -21 |
| **Median** | -14.6, -12.9 | **-13.7, -20.0** | +2.6, +0.7 | **+3.5, -6.5** | +1.3, +1.0 | -24.6, -12.3 |

Bunny and all measures of SSIM gained; by VMAF the other three lost up to 7 %. About 2 % of that was given up for time, the rest is CDEF, which SSIM rewards and VMAF does not.

### What was changed, and what each change is worth

Everything was measured with equal tags. A change made because of the false lead stays only if it gains with them. Size by VMAF and SSIM, medians; negative is a gain.

| Change | Four scenes | Six clips for tuning | Time |
|---|---|---|---|
| **A key picture at each cut.** Before, a new scene began as the end of an ordinary group, with too few bytes, and all that followed from it stayed worse. SVT-AV1 spent 188 KB on such a picture, `bbav1enc` 72 | Bunny -17, -18; others about 0 | no cuts in them | +1 % |
| **The strength of CDEF is chosen for each superblock**, one of four, by the square error. A stronger one has to be 2 % better | -0.7, -1.7 | -0.4, -1.4 | +2 % |
| **Worth reaches further from group to group, only where nothing moves.** A first version reached further everywhere and was taken back: it lost 1.2 % by SSIM on the old clips | Bunny -9, -9; Sintel +5, -2; others 0 | still page -3, -8; others 0 | 0 |
| The search stops where what is left is lost in the quantizer anyway; other shortcuts | about +2, +2 | +2, +2 | -10 to -20 % |
| Twice as many threads as processors | the same file | the same file | -7 to -10 % where there are cuts |
| Link time optimization (`--lto full`) | the same file | the same file | -5 % |

- **Cuts** are found by comparing neighbouring pictures at an eighth of their size, and what looks like one once more at half the size. In the four scenes all nine cuts are found, in the 16 clips the only one, and nothing else is taken for one: neither the flashing effects in Tears of Steel nor scrolled text. A single different picture, like a flash, is no cut.
- **Looked for, but not the reason:** with CDEF off files are 2 % smaller by VMAF and 8 % larger by SSIM; without the deblocking filter 0 and +10 %; half as strong 0 and +1.5 %; without adaptive quantization by texture -2 and 0 %; without worth +2 and +11 % (Bunny +14 and +23 %); with the same quantizer for all levels +3 and +16 %. Key pictures alone are level with those of preset 9 (+6 and -2 %).
- **Tried and left out:** trying quarter samples in the default speed (-0.8, -1.2 for 5 to 10 % more time; `--speed 1` does it), CDEF in pictures that nobody refers to (+1.3, -1.0), whole superblocks only when their quarters move alike (+1.6, +0.8 for 2 % less time). Naming no colours at all was tried and taken back: it gains nothing with equal tags.
- **Not taken from `bbhevcenc`:** motion of up to 384 rows, and blocks without a transform. Both are for scrolled pages. The page among the clips for tuning (`wikipedia`) still needs twice the bytes of preset 9 and is the weakest clip of all.
- **By eye**, single pictures cut out at the same size of file, quality 185 to 200 against preset 9: in Bunny and Tears of Steel lines are cleaner and there are fewer block edges; all encoders lose the fine fur. In dark Sintel at 180 kbit/s, made brighter to see anything, a beard is softer than with preset 9, and the wall has fewer edges of blocks; both shift colours. Nobody has compared moving pictures.

### Time

Medians of ten runs after one to warm up, all programs in turns, whole programs with files in memory; SVT-AV1 with `--lp 5` and the CRF that gives the same VMAF as `--quality 140`. Seconds, with the range.

| Clip | bbav1enc | SVT 10 | 9 | 8 | `--speed 1` | x264 medium | memory: ours, SVT 10 |
|---|---|---|---|---|---|---|---|
| Sintel, 120 s | 1.13 (0.94 to 1.59) | 1.03 | 1.41 | 1.91 | 1.51 | 2.27 | 226, 389 MB |
| Tears of Steel, 40 s | 1.93 (1.83 to 2.22) | 1.75 | 2.20 | 2.88 | 2.92 | 4.77 | 442, 721 MB |
| Big Buck Bunny, 60 s | 1.75 (1.60 to 2.17) | 1.50 | 1.80 | 2.53 | 2.67 | 3.27 | 538, 914 MB |
| Tears of Steel, 415 s | 1.95 (1.64 to 2.29) | 1.53 | 2.02 | 2.53 | 2.89 | 4.64 | 425, 745 MB |
| johnny | 0.59 (0.56 to 0.72) | 0.64 | 0.81 | 1.23 | 0.83 | | 230, 421 MB |
| skater | 1.77 (1.50 to 2.10) | 1.48 | 1.95 | 2.51 | 2.46 | | 448, 980 MB |
| glasshalf | 1.80 (1.49 to 2.26) | 1.88 | 3.00 | 4.60 | 2.34 | | 458, 906 MB |
| spreadsheet | 2.07 (1.78 to 2.51) | 2.42 | 3.38 | 5.97 | 2.96 | | 463, 884 MB |
| worldcup | 1.86 (1.67 to 2.21) | 1.76 | 2.61 | 3.19 | 2.82 | | 501, 947 MB |
| carnaby | 1.87 (1.65 to 2.25) | 1.74 | 2.56 | 3.23 | 2.77 | | 495, 963 MB |
| walking | 2.82 (2.45 to 3.35) | 2.92 | 4.26 | 5.17 | 4.10 | | 552, 991 MB |
| trees | 3.25 (2.88 to 3.74) | 2.68 | 3.97 | 5.05 | 4.44 | | 551, 1002 MB |
| motorcycle | 2.82 (2.54 to 3.25) | 2.09 | 3.52 | 4.36 | 4.19 | | 544, 967 MB |
| neon4k | 3.10 (2.78 to 3.34) | 4.22 | 3.95 | 5.05 | 4.56 | | 1130, 2695 MB |

- **The machine was slowed down by its host**, which took 23 % of the processors' time and up to half of it in between. SVT-AV1 suffers more from that than `bbav1enc`, so these ratios flatter a little. In a calmer hour, before the last 7 % were saved, the four scenes took 1.28 times as long as preset 10. A repetition of the four scenes at the end gave 1.15 (1.06 to 1.22), and 1.18 without link time optimization.
- In processor time the default takes 1.38 times that of preset 10 on the four scenes and 1.05 times that of preset 9.
- Two clips were measured again because another run may have been in the way.

## The first round: against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Valid files, three decoders, at least 200 combinations | all | any left wrong | 1,080, all equal | pass |
| Gate, one core: speed against SVT-AV1 with one thread at equal quality and size, best preset | at least 0.4 times as fast | below 0.15 | 0.85 against preset 9, whose size is nearest (0.63 to 1.30); 0.58 against 10, 0.55 against 11 to 13 | pass |
| 4 cores: size at equal quality in the time of the nearest preset, median of at least 10 clips | at most 10 % larger | some preset is faster and at least 35 % smaller | 2.5 % smaller by VMAF, 3.5 % by SSIM; no faster preset is smaller by the median | pass |
| Size at equal quality against x264 `medium` | at least 20 % smaller | larger | VMAF 18.6 % smaller, PSNR 17.0 % smaller, SSIM 2.3 % larger | **missed; by SSIM past the stop line** |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal in all 1,080 combinations | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none in 683,442 runs | pass |

This and all tables up to "Threads and memory" are of the first version. The x264 goal did not say by which measure. By SSIM no fast AV1 encoder reaches it on these clips: SVT-AV1's preset 9 is 3 % smaller than x264 `medium`, preset 10 is 13 % larger. x264 spreads its bits in a way that SSIM rewards. More of that was tried here ("What was tried"); it costs VMAF.

## Use

```
blood build av1enc.cli.main -o bbav1enc --release --lto full
bbav1enc [--size WxH --fps N[/D]] [--quality Q] [--speed S] [--gop N] [--group N] [--threads N] [--colour C] [--full-range] [--recon FILE] IN -o OUT
```

`IN` is raw planar 4:2:0 video with 8 bits, plain (then `--size` and `--fps` are needed) or as Y4M; `-` is the standard input. `OUT` is an IVF file with the ending `.ivf`, plain units with `.obu`, otherwise an MP4 file; `-` is the standard output, as IVF. `--quality` goes from 1 (large, very good) to 255 and is 140 if nothing is said; `--speed` is 2, or 1 for files that are 3 to 6 % smaller and take half as much time more. A key picture comes at each cut and at least every `--gop` pictures (240). `--threads` is twice the number of processors if nothing is said. `--recon` also writes the pictures as decoders will show them. The exit status is 0, 1 for input or options that are refused or a file error, and 2 for wrong use.

`--lto full` needs `ld.lld` (package `lld`); without it the program takes about 5 % longer and writes the same files.

A file is written as `OUT.part` and gets its name when it is complete. A run that is stopped by Ctrl-C, SIGTERM or SIGHUP removes it and ends with 128 plus the number of the signal; a file that was there before stays. When the input ends in the middle of a picture, what came before it is kept. Pipes and devices are written to as they are. `libs/av1enc/tools/stop.py` checks 17 such cases.

There is no sound: `IN` has none. There is no target for the size of a file; `--quality` is the only control.

**From other packages.** `av1enc.Encoder` takes pictures with `push` and gives finished units with `pull`; the caller starts the threads, or none. `libs/av1enc/stream.blood` begins with an example and `libs/av1enc/cli/main.blood` has it in full.

## Speed and size with 4 processors

Medians of ten runs after one to warm up, with the range. All programs take turns on a clip and nothing else ran. Input, output and programs are in memory; the old output is removed first. SVT-AV1 runs with `--lp 5`, its fastest setting here, and with the CRF that gives the VMAF of `bbav1enc --quality 140`. Times are of whole programs, in seconds. The size is the difference between the curves of four qualities each (BD-rate): VMAF, SSIM, PSNR in percent; negative means that `bbav1enc` is smaller. The clips were not used for tuning. All are 1080p with 120 pictures, but `johnny` is 720p and `neon4k` is 4K with 48.

| Clip | bbav1enc | SVT 13 | 10 | 9 | 8 | nearest | size against the nearest | against 9 | against x264 medium |
|---|---|---|---|---|---|---|---|---|---|
| johnny | 0.47 (0.43 to 0.54) | 0.41 | 0.43 | 0.58 | 0.92 | 10 | -11, +0, -11 | +6, +22, +14 | -40, -45, -48 |
| skater | 1.41 (1.35 to 1.74) | 1.04 | 1.07 | 1.33 | 1.61 | 9 | -4, -14, -15 | -4, -14, -15 | -57, -49, -53 |
| glasshalf | 1.31 (1.23 to 1.70) | 1.16 | 1.16 | 1.82 | 2.92 | 13 | -35, -50, -40 | -3, -7, -8 | -11, +7, -9 |
| spreadsheet | 1.05 (1.01 to 1.20) | 1.03 | 1.13 | 1.51 | 2.50 | 13 | -36, -52, -45 | +8, -0, -2 | +55, +95, +52 |
| worldcup | 1.72 (1.45 to 1.86) | 1.27 | 1.38 | 1.96 | 2.38 | 9 | +8, -1, +1 | +8, -1, +1 | -26, -12, -26 |
| carnaby | 1.78 (1.61 to 2.21) | 1.47 | 1.57 | 2.12 | 2.60 | 10 | -1, -6, -13 | +6, +2, -0 | -44, -32, -43 |
| walking | 2.18 (2.03 to 2.43) | 1.67 | 1.66 | 2.26 | 2.80 | 9 | +23, +1, +6 | +23, +1, +6 | -3, -2, -14 |
| trees | 2.75 (2.53 to 2.81) | 1.81 | 1.89 | 2.80 | 3.41 | 9 | -5, -14, -13 | -5, -14, -13 | +60, +52, +37 |
| motorcycle | 3.51 (2.76 to 4.81) | 2.35 | 2.25 | 3.75 | 4.76 | 9 | +12, -0, +0 | +12, -0, +0 | -9, +14, -3 |
| neon4k | 3.23 (2.72 to 4.22) | 4.85 | 4.07 | 4.17 | 4.98 | 10 | +21, +22, +14 | +21, +22, +14 | -31, +12, -20 |
| **Median** | | | | | | | **-2.5, -3.5, -12.0** | +7.1, -0.4, +0.1 | **-18.6, +2.3, -17.0** |

- Presets 11, 12 and 13 give the same files in SVT-AV1 4.3.0, and at 4K 9 and 10 do, too.
- Median of the time against SVT-AV1: 1.26 times that of preset 13, 1.19 times that of 10, 0.86 times that of 9 and 0.70 times that of 8. In processor time: 1.54, 1.48, 1.01 and 0.77. SVT-AV1 at `--lp 5` keeps 3 of the 4 processors busy, `bbav1enc` 3.4.
- BD-rate looks at the whole curve. At the one point where the times were taken, the files differ more on some clips: against the nearest preset -47 to +50 %, median -1 %. `walking` is the worst with 7.2 MB against 4.8 MB of preset 9: the reason was not found.
- With `--speed 1` the nearest preset is 8 on most clips, and files are 8 % larger by both VMAF and SSIM. It is worth its time against x264, not against SVT-AV1, whose preset 8 is the better choice then.
- On the 6 clips for tuning, by VMAF, SSIM and PSNR: +6.4, +0.6, +0.6 % against preset 9; -9.2, -13.8, -13.2 % against 10; -22.6, -16.7, -19.3 % against x264. The clips that were kept apart are only a little worse.
- The host took 10.6 % of the processors' time for others while this ran. The ranges show that; the order of the programs in each round is the same for all.

### A check on other films

Done after the report by somebody else, with 13 scenes of 8 seconds that had no part in it: Tears of Steel (seven, two of them scaled to 960 wide), Big Buck Bunny (three, one scaled), Sintel (three, 720p). All are under CC BY and come from files that were compressed before. SVT-AV1 and x264 are those of ffmpeg n9.0.2, SVT-AV1 with `lp=5`; qualities 70, 105, 140 and 185 against CRF 22, 30, 38 and 47, BD-rate with straight lines between the points, 4 processors, time the median of runs in turns. SSIM is that of all three planes.

**The first version of this section was wrong.** It compared files that say BT.709 with a Y4M that says nothing about its colours; ffmpeg then converts one side without a word, and that counted as loss: about 2.5 points of VMAF at good quality. Now both sides get the same tags (`setparams`), as described in [h264final.md](h264final.md). Times are those of the first measurement; they were not affected.

The first version:

| Default speed against | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF | Its time in that of preset 9 |
|---|---|---|---|---|---|
| SVT-AV1 preset 10 | -10 % | -11 % | -7 % | -32 to +14 % | 0.77 |
| SVT-AV1 preset 9 | +8 % | +6 % | +9 % | -3 to +30 % | 1.00 |
| SVT-AV1 preset 8 | +12 % | +12 % | +20 % | 0 to +46 % | 1.54 |
| x264 `medium` | -23 % | -23 % | -6 % | -44 to +12 % | 1.73 |

`bbav1enc` itself takes 0.82. With `--speed 1` it takes 1.16; against preset 8 it is then +12 %, +10 %, +16 % (VMAF, NEG, SSIM), against preset 9 +7 %, +5 %, +6 %.

- **It lies between SVT-AV1's presets 10 and 9, in time and in size**, as in the tables above. The mark of 10 % against the preset nearest in time (10) is met; the mark of 20 % against x264 is met by VMAF and missed by SSIM.
- The weakest scenes are those of Big Buck Bunny: at 60 s 14 % larger than preset 10 and 30 % larger than preset 9.
- `--speed 1` gains 1 to 3 % for 40 % more time.
- 260 small files with settings by chance: ffmpeg with two decoders and `bbav1` give the same pictures for all. 194,400 damaged inputs: no crash, slowest 0.3 s.
- A run stopped with SIGTERM left an unfinished file; repaired in the second version.

#### The second version

The same scenes, with equal tags, built with `--lto full`, times taken anew. Four of the scenes took part in tuning, the other nine did not.

| Default speed | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF |
|---|---|---|---|---|
| Second version against the first | 0 % | 0 % | -3 % | -22 to +8 % |
| against SVT-AV1 preset 10 | -11 % | -12 % | -13 % | -25 to +1 % |
| against SVT-AV1 preset 9 | +6 % | +5 % | 0 % | 0 to +15 % |
| against x264 `medium` | -24 % | -23 % | -10 % | -42 to +12 % |
| `--speed 1` against preset 8 | +6 % | +4 % | +8 % | -5 to +39 % |

Time in that of preset 9: ours 0.80 (first version 0.77), `--speed 1` 1.11, preset 10 0.76, preset 8 1.50, x264 `medium` 1.67.

- **The gain is in the bad cases, not in the middle.** Against preset 10 the worst scene is 1 % larger, before 14 %; against preset 9 15 %, before 30 %. The files of Big Buck Bunny at 60 s are 22 % smaller than before.
- By VMAF the median file is as large as before. Sintel at 40 s is 8 % larger than before by VMAF and 9 % smaller by SSIM.
- 260 small files with settings by chance: ffmpeg with two decoders and `bbav1` give the same pictures for all. 149,600 damaged inputs: no crash, slowest 0.1 s.
- A run stopped with Ctrl-C or SIGTERM leaves nothing; after SIGKILL `OUT.part` stays.

### One core

SVT-AV1 with `--lp 1`. Speed is the time of SVT-AV1 divided by that of `bbav1enc --threads 1`; size as above, by VMAF and SSIM.

| Clip | bbav1enc | SVT 13 | 10 | 9 | 8 | speed against 13, 10, 9, 8 | size against 13, 10, 9, 8 |
|---|---|---|---|---|---|---|---|
| johnny | 1.31 (1.22 to 1.36) | 0.54 | 0.63 | 0.88 | 1.30 | 0.41, 0.48, 0.67, 0.99 | -18/-6, -11/+0, +6/+22, +26/+43 |
| skater | 4.38 (4.11 to 4.72) | 2.17 | 2.31 | 2.77 | 3.55 | 0.50, 0.53, 0.63, 0.81 | -26/-32, -15/-25, -4/-14, -4/+17 |
| glasshalf | 3.82 (3.51 to 4.09) | 2.28 | 2.51 | 4.11 | 7.29 | 0.60, 0.66, 1.08, 1.91 | -35/-50, -29/-47, -3/-7, +29/+29 |
| spreadsheet | 3.02 (2.66 to 3.20) | 2.20 | 2.55 | 3.93 | 7.10 | 0.73, 0.85, 1.30, 2.35 | -36/-52, -27/-42, +8/-0, +83/+89 |
| worldcup | 5.02 (4.52 to 5.52) | 2.52 | 2.73 | 4.21 | 5.31 | 0.50, 0.54, 0.84, 1.06 | -24/-30, -15/-26, +8/-1, +19/+16 |
| carnaby | 4.97 (4.48 to 5.20) | 2.53 | 2.60 | 3.45 | 4.51 | 0.51, 0.52, 0.69, 0.91 | -13/-12, -1/-6, +6/+2, +8/+26 |
| walking | 6.92 (6.37 to 7.39) | 3.83 | 4.03 | 5.70 | 6.89 | 0.55, 0.58, 0.82, 1.00 | -8/-18, +11/-9, +23/+1, +47/+10 |
| trees | 8.09 (7.37 to 8.46) | 4.63 | 5.07 | 7.01 | 8.49 | 0.57, 0.63, 0.87, 1.05 | -24/-27, -19/-24, -5/-14, +11/-9 |
| motorcycle | 8.51 (7.89 to 9.39) | 4.67 | 4.98 | 8.25 | 11.04 | 0.55, 0.58, 0.97, 1.30 | -8/-21, +4/-10, +12/-0, +20/+6 |
| neon4k | 8.86 (8.51 to 9.06) | 7.93 | 7.78 | 7.97 | 10.77 | 0.89, 0.88, 0.90, 1.22 | +21/+22, +21/+22, +21/+22, +28/+39 |
| **Median** | | | | | | **0.55, 0.58, 0.85, 1.05** | |

### Threads and memory

| Clip | 1 thread | 2 | 4 | memory with 1 and 4 threads | SVT 10 | SVT 10 `--lp 5` | x264 medium |
|---|---|---|---|---|---|---|---|
| johnny | 1.31 | 0.74 | 0.47 | 114, 155 MB | 0.53 s, 264 MB | 0.43 s, 425 MB | 1.14 s, 285 MB |
| skater | 4.38 | 2.52 | 1.41 | 235, 395 MB | 1.21 s, 564 MB | 1.07 s, 962 MB | 3.84 s, 579 MB |
| glasshalf | 3.82 | 2.04 | 1.31 | 234, 362 MB | 1.35 s, 545 MB | 1.16 s, 900 MB | 2.73 s, 579 MB |
| spreadsheet | 3.02 | 1.69 | 1.05 | 235, 347 MB | 1.26 s, 555 MB | 1.13 s, 880 MB | 1.76 s, 585 MB |
| worldcup | 5.02 | 2.72 | 1.72 | 237, 365 MB | 1.58 s, 564 MB | 1.38 s, 931 MB | 3.89 s, 569 MB |
| carnaby | 4.97 | 2.67 | 1.78 | 245, 374 MB | 1.87 s, 568 MB | 1.57 s, 971 MB | 4.72 s, 565 MB |
| walking | 6.92 | 3.75 | 2.18 | 246, 421 MB | 1.89 s, 571 MB | 1.66 s, 960 MB | 4.71 s, 583 MB |
| trees | 8.09 | 4.18 | 2.75 | 238, 401 MB | 2.43 s, 575 MB | 1.89 s, 1000 MB | 5.36 s, 597 MB |
| motorcycle | 8.51 | 4.81 | 3.51 | 238, 395 MB | 2.86 s, 574 MB | 2.25 s, 966 MB | 7.22 s, 575 MB |
| neon4k | 8.86 | 5.06 | 3.23 | 808, 917 MB | 3.60 s, 2036 MB | 4.07 s, 2694 MB | 10.35 s, 1955 MB |

A video from a pipe with 5,760 pictures took 665 MB with 4 threads, one with 1,920 took 635 to 651 and one with 240 took 528. So there is a limit, but it is reached only after a while. The largest pictures, 4096 x 2304, took 788 MB with one thread and 887 MB with four.

### The opponent's best command

Tried on two of the clips for tuning, 7 runs each (`libs/av1enc/results/opponent.json`): SVT-AV1's own program with `--lp` 2 to 6 and without, and ffmpeg with libsvtav1. `--lp 5` was the fastest. It took 12 % less time than no `--lp` on one clip and 33 % less on the other, with 1.6 times the memory; `--lp 6` was not faster and took 1.3 GB. ffmpeg was no faster than the program.

The settings of SVT-AV1 were left at their defaults. `libs/av1enc/results/curves.json` has all points of the curves.

## Correctness

`libs/av1enc/tools/check.py` takes size (16 x 16 to 4096 x 128 and 34 x 4096), content (noise, extremes, flat areas, gradients, waves, moving squares, strokes, cuts, and pieces of all 16 clips), length, quality 1 to 255, both speeds, group and gop by chance from a seed. Every file is decoded by ffmpeg with libdav1d, by ffmpeg with libaom and by `bbav1`, and all samples are compared with `--recon`. It is made with 1, 2 and 4 threads and from a pipe, and all four files must be equal. 570 of the final 1,080 were MP4 files, 510 IVF.

**It found one fault that the tests before had not:** in pictures wider than about 2,000 samples a square could follow something over more than 2,048 samples, and AV1 has no code for such a vector. The file was invalid. Motion is limited to 1,000 samples to each side now, and a test in the package checks it.

9 tests in the package: symbols, headers, transforms and directions against the decoder or plain versions; whole streams through `libs/av1/`; thread counts; cuts and flashes; wide pictures; what is refused.

## Damaged and absurd input

`libs/av1enc/tools/hostile.py`, one hour in portions with four processes: 683,442 runs with the first version. 20 minutes with the present one: 181,043 runs, 10,475 of which were stopped by a signal in the middle; none left a file, none crashed, the longest took 0.61 s.

| Kind | What |
|---|---|
| header | Y4M headers and frame lines with changed, missing, doubled and very long parts; cut and changed files |
| options | numbers from -1 to 10^26, empty and odd words, for all options |
| raw | plain video of any length with any size |
| large | headers up to 65534 x 65534, with little or much behind them |
| endless | pipes that do not end, among them a header line without an end |
| missing, full, closed | no input, folders and device files as input; a full disk, a folder, a file that cannot be written; an output pipe that is closed |

Every run ended by itself with status 0, 1 or 2, or by the closed pipe. The longest took 0.85 s, the most memory was 150 MB. **The first minute had found one hang:** `--threads` with more than about 8,000 (see "Blood"). More than 64 threads are refused now.

Memory for pictures is taken only after the size was checked, and a line of a header may have 4,096 bytes. The input is never overwritten, even if the output leads to it under another name.

## How it works

- **Groups.** 16 pictures form a group, fewer in front of a cut. Its last one is encoded first, then the one in the middle from both ends, and so on inwards. Half of all pictures are referred to by none, and take the least time.
- **A look ahead** at half and at an eighth of the size finds where each 16 x 16 samples come from. From that follows how much a superblock is worth to later pictures, and its quantizer: parts that stay get finer steps, parts that vanish coarser ones. What happens behind the group is guessed from how much stays within it. Superblocks with little texture get a little finer steps, too.
- **Noise.** The last picture of a group and key pictures are averaged with their neighbours along the motion, as far as these are alike. That makes files about 3 % smaller.
- **What of AV1 is used:** superblocks of 64 x 64, squares down to 8 x 8, one or two references (the mean of both), all intra directions in key pictures and five modes elsewhere, DCT and ADST from 4 x 4 to 64 x 64, transforms divided once, motion to a quarter of a sample, quantizers per superblock, deblocking, CDEF with one of four strengths for each superblock, skip mode, adapted probabilities.
- **What is left out:** oblong blocks, chroma from luma, palettes, intra block copy, filter intra, masks, overlapped and warped motion, global motion, other interpolation filters, loop restoration, superresolution, scaled references, film grain, more than one tile.
- **Two steps per picture.** First everything is decided and reconstructed, row by row; finished rows go to other threads as bands of 64 rows that nobody changes any more. Then all symbols are written at once. Decisions never depend on what other threads are doing, so that the file does not either.
- **No tiles.** Several pictures are encoded at once instead. Key pictures are the bottleneck, because all others wait for their rows.
- **Hot functions calculate without overflow checks**; each file says why its numbers are bounded. Every access to memory is checked everywhere.

### What was tried

In the first round, in percent of the size at equal VMAF, SSIM, PSNR; medians of the clips for tuning. The second round is above.

| Change | Result |
|---|---|
| CDEF: first strength 2.5 times as strong, second weaker | with finer key pictures given up: -1.4, -3.5, -3.6; kept |
| Finer steps for superblocks with little texture | +0.4, -1.9, +0.3; kept. Twice as much: +1.3, -3.2, +2.1; not kept |
| 8 x 8 squares and divided transforms in pictures that nobody refers to | -1.8, -1.2, -1.8 for 2 % more work; kept |
| Trying the four quarter samples around the estimate | -1.2, -1.2, -1.2 for a quarter more work; only `--speed 1` |
| Dividing further before stopping | -1.3, -2.3, -0.8 for 12 % more work; `--speed 1` goes part of the way |
| No noise filter | +2.9, +3.2, +3.3 |
| CDEF also where nobody refers to the picture | +1.0, -0.9, -0.6 for more time; not kept |
| Worth that reaches further into the future | +0.7, -0.6, +0.8; not kept |
| Groups of 32 | no difference; possible with `--group 32` |

## What is refused

| Input | Message |
|---|---|
| 10 bits, 4:2:2, 4:4:4, grey, interlaced Y4M | "the pictures are not 4:2:0 with 8 bits" or "the pictures are interlaced", before anything is encoded |
| Odd width or height, less than 16 x 16, more than 4096 wide, 8192 high or about 4096 x 2304 samples | with the size |
| More than 1,000 pictures per second, or a rate with 0 | with the rate |
| Options out of range, more than 64 threads | with the range |
| A last picture that is not complete | after all before it are encoded and the file is ended properly |

## Not known

- More than 4 processors. While a key picture is encoded the others mostly wait, so that more processors will help less and less.
- Other processors, ARM among them.
- Hardware decoders. Only dav1d, libaom and `bbav1` were tried.
- How the pictures look to people. All numbers are of VMAF, SSIM and PSNR.
- Slow changes from one scene to another. They are not taken for cuts.

## Blood

Found in v0.0.25:

1. **Many tasks that all wait stop the program.** 5,000 tasks that wait on a channel work, 9,000 never end, without a message:

```blood
scope {
    let t = Vec.new_linear<std.tasks.Task<(), std.tasks.NoError>>()
    for _ in 0..9000 { t.push_linear(fork { while (try c.recv()).ok() is .Some(_) {} }) }
    for i in 0..100u64 { let _ = c.send(i) }
    c.close()
    t.drain_with { move x => x.join_ok() }
}
```

2. An array that is an element of another array, such as one of `[[u8; 4160]; 3]`, is copied for every call that only reads it. In a hot function that was 4 KB each time. An array inside a struct without `Copy` is passed as it is.
3. `@inline(always)` is ignored without a message when the function around it is large.
4. Patterns for some vector instructions (sums of absolute differences, the high half of products) are lost when a constant is moved out of a loop or a row is split. Tables with the loop variable as the index, and explicit saturated subtractions, kept them.
5. Shifts of 16 bit vectors by a number that is not seen to be the same for all lanes become 32 bit code. Tuples cannot be defaults of fields. There is no `u64x4`.
6. `--pgo generate` and `--pgo use` run, but the second calls 416 functions stale right after the profile was made from the same source, and the program was no faster.

No wrong result of compiled code was seen.

## Test material

From https://media.xiph.org/video/aomctc/test_set/, where each clip has a text with its terms. Only the first 120 pictures were loaded (`neon4k`: 48 used). `skater` and `neon4k` are 10 bit clips that were converted to 8 bits with ffmpeg. None of it is in the repository.

| Clip | Author | Terms | Used for |
|---|---|---|---|
| pedestrian (PedestrianArea) | Taurus Media Technik, TU Munich | no restrictions | tuning |
| bees (Vertical_bees), worldcupfar (WorldCup_far) | James Leslie Skinner | CC BY-SA 4.0 | tuning |
| wikipedia | Thomas Daede | CC0 | tuning |
| cosmos (CosmosTreeTrunk) | Blender Foundation | CC BY 3.0 | tuning |
| mountainbike | Neil Birkbeck | CC BY-SA 4.0 | tuning |
| motorcycle | Neil Birkbeck | CC BY-SA 4.0 | results |
| trees (TreesAndGrass) | Hangyu Kuang | CC BY-SA 4.0 | results |
| skater (Skater227), carnaby (Vertical_Carnaby), worldcup, neon4k (Neon1224) | James Leslie Skinner | CC BY-SA 4.0 | results |
| walking (WalkingInStreet) | Victor Cherepanov | CC BY-SA 4.0 | results |
| glasshalf | Ton Roosendaal, Blender | CC BY 4.0 | results |
| spreadsheet | Netflix | CC BY 4.0 | results |
| johnny | Vidyo | public domain | results |

The four film scenes of the second round are from Big Buck Bunny (`bbb_sunflower_1080p_30fps_normal.mp4`), Tears of Steel (`tears_of_steel_1080p.mov`) and Sintel (`Sintel.2010.720p.mkv`), all from https://download.blender.org/demo/movies/, (CC) Blender Foundation, CC BY 3.0 according to the pages of the projects (peach, mango and durian.blender.org). Sound was not used, and no other part of the films. All four were used for tuning.

The ten clips for results were first measured in the middle of the last round of tuning. What they showed, a weakness by SSIM, was then worked on with the clips for tuning only.

Left out because of their terms: Netflix's Boat and Tango (no commercial use, no changes), RushFieldCuts (research only, by acceptance), Vidyo3 and MissionControlClip3 (only for work on standards or research), Life (only for tests, all rights kept), and the recordings of games (what is shown may be protected). libaom's test streams were not used.

The comparison used SVT-AV1 4.3.0, a static BtbN FFmpeg n9.1, and Ubuntu packages for dav1d, aom-tools and nasm.

The encoder was written from the decoder in this repository and from what is generally known about video encoding. The idea to carry the worth of a block back along the motion is known from x264 as "macroblock tree"; no source of another encoder was read.

## Repeating it

```
blood build av1enc.cli.main -o bbav1enc --release --lto full
blood build --release av1.cli.main -o bbav1
blood test libs/av1enc --release
python3 -I libs/av1enc/tools/check.py bbav1enc bbav1 FFMPEG check.json CLIP.y4m... --count 1080 --seed final --jobs 4
python3 -I libs/av1enc/tools/hostile.py bbav1enc hostile.json --seconds 3600 --jobs 4
python3 -I libs/av1enc/tools/curves.py curves.json --names "svt-8,svt-9,svt-10,svt-11,svt-12,svt-13,x264-medium,bb-2,bb-1" CLIP.y4m... --bb bbav1enc --svt SvtAv1EncApp --ffmpeg FFMPEG --jobs 3
python3 -I libs/av1enc/tools/curves.py curves.json --show svt-9 --names "svt-9,svt-10,x264-medium,bb-2,bb-1"
python3 -I libs/av1enc/tools/bench.py bbav1enc timing.json CLIP.y4m... --match curves.json --svt SvtAv1EncApp --ffmpeg FFMPEG --cases "svt 13 lp 5,svt 10 lp 5,svt 9 lp 5,svt 8 lp 5,svt 10,x264 medium,bb slow,bb 4 threads,bb"
python3 -I libs/av1enc/tools/bench.py bbav1enc timing.json CLIP.y4m... --match curves.json --svt SvtAv1EncApp --ffmpeg FFMPEG --cases "svt 13 1 thread,svt 10 1 thread,svt 9 1 thread,svt 8 1 thread,bb 2 threads,bb slow 1 thread,bb 1 thread"
python3 -I libs/av1enc/tools/report.py curves.json timing.json
python3 libs/av1enc/tools/stop.py bbav1enc CLIP.y4m
```

The programs under test ran as

```
bbav1enc IN.y4m --quality 140 --threads 0 -o OUT.ivf
SvtAv1EncApp --preset 9 --crf Q -i IN.y4m -b OUT.ivf --no-progress 1 --lp 5
ffmpeg -v error -nostdin -i IN.y4m -c:v libx264 -preset medium -crf Q -f mp4 -y OUT
```

`libs/av1enc/tools/transforms.py` writes `libs/av1enc/flows.blood`. `libs/av1enc/results/` has `check.json`, `hostile.json`, `curves.json`, `curves-tuning.json`, `opponent.json`, `timing.json` with every single run, and `report.txt` of the first round; and of the second `curves-scenes.json`, `curves-tuning-2.json`, `curves-2.json` (the clips of the first report), `timing-2.json`, `check-2.json` and `hostile-2.json`. In the curves `+first` marks the first version.
