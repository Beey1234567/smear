# A fast H.264 encoder in Blood: `bbh264enc`

28 December 2026. Blood v0.0.25, compared with ffmpeg 8.1.4 (static build with libx264), 4 processors (AMD EPYC, virtual machine), 14 real clips.

## Answer

1. **Mixed: small files, valid everywhere it was checked, but not as fast as hoped.** On four cores the encoder is 1.24 times as fast as the fastest ffmpeg command with x264 `ultrafast`, which is the one with a constant QP (median over 14 clips). The mark was 1.5, the stop number 1.1: **missed**.
2. Against the usual command, `-preset ultrafast` with its default CRF, it is 1.54 times as fast.
3. 4K is weaker than 1080p: 1.17 against 1.30 times, and 1.25 against 1.61 for the usual command. The worst clip, a ride through grass, is level: 0.96 and 1.04.
4. Files are **30 % smaller** than those of `ultrafast` at equal quality (VMAF; 28 % by PSNR). No clip is larger. At most 10 % larger was allowed.
5. By VMAF they are even smaller than those of `superfast` (20 % below `ultrafast`), and `superfast` takes 2.9 times as long. By PSNR `superfast` is far better (49 %), and so is `veryfast` in both (35 and 63 %).
6. On one core it is level with the fastest command (1.02 times, 0.79 to 1.42) and 1.37 times as fast as the usual one.
7. **Making a 1080p preview from a 4K MP4 gains nothing worth having**: 0.99 to 1.06 times. Decoding and scaling in ffmpeg take about 90 % of the time.
8. All 228 combinations of size, quality and content are decoded bit for bit by FFmpeg and by OpenH264, and the bytes are the same for 1, 2 and 4 threads.
9. The bit rate over a whole clip is within 5 % in 38 of 42 cases; the largest miss is 7.7 %.
10. It uses 58 MB at 1080p and 115 MB at 4K, where ffmpeg uses 190 to 212 and 560 to 650 MB.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| Valid files, two decoders, at least 200 combinations | all | any left wrong | 228 of 228, **pass** |
| Speed on 4 cores against the fastest command with `ultrafast`, median over the clips | 1.5 times | below 1.1 | **1.24, missed** (between the two); 1.54 against the usual command |
| Size at equal quality against `ultrafast`, median | at most 10 % larger | more than 30 % larger | 30 % smaller (VMAF), 28 % smaller (PSNR), **pass** |
| Bit rate over a whole clip | within 5 % | more than 15 % off | 38 of 42 within 5 %, median 0.6 %, largest 7.7 %: **missed in 4 cases** |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal in all combinations, **pass** |
| Hostile input, 30 minutes | no crash, no hang over 5 s, bounded memory | a memory fault | none of these in 329,694 runs and 2,212 endless inputs, **pass** |
| Gate: one core against `ultrafast` with one thread | at least 0.8 times | below 0.8 | 1.02 times against constant QP, 1.37 against the usual command, **pass** |

## Use

```
blood build h264enc.cli.main -o bbh264enc --release
bbh264enc clip.y4m -o preview.mp4
bbh264enc --size 1920x1080 --fps 30000/1001 --bitrate 8M raw.yuv -o draft.mp4
ffmpeg -i film.mkv -vf scale=1280:-2 -f yuv4mpegpipe -strict -1 - | bbh264enc - -o preview.mp4
```

| Wish | Setting |
|---|---|
| Preview | nothing: quality 28, close to CRF 23 of `ultrafast` |
| Draft to judge the picture | `--quality 23` |
| Small files for the web | `--quality 33`; from there on the edges of blocks are filtered, which costs about a tenth of the time |
| Quick jumping in an editor | `--gop 25` |
| A fixed size | `--bitrate` |
| Smaller files, time does not matter | x264 `veryfast` or slower |
| 4K source to a small preview | ffmpeg alone is as good |

For the quickest preview with ffmpeg alone, use `-preset ultrafast -qp 26`; this encoder is a quarter faster, with smaller files. `superfast` is not the better choice for previews here: at equal VMAF its files are not smaller, and it takes 2.9 times as long. Whoever judges by PSNR, or needs clean, smooth areas at low bit rates, should take it all the same.

Other packages use `h264enc.Crew` and `h264enc.Encoder`; pictures go in one after the other. The way is shown at the top of `libs/h264enc/stream.blood`.

## Speed

Whole programs, raw pictures in memory (Y4M in /dev/shm) to an MP4 file in memory, 360 pictures (96 in 4K, clips repeated). Median of 10 runs after a warm-up, taken in turns, with the lowest and highest, in seconds. `bbh264enc` at its default quality.

- **Fastest**: `-preset ultrafast -qp 26`, the better of the default number of threads and 5. "At equal quality" is a series of its own with 5 runs, with the quality at which the VMAF is not below that of this command.
- **Usual**: `-preset ultrafast`, the better of the default and 6 threads; and `-preset superfast`.
- **One core**: 5 runs of 120 pictures (48 in 4K), one thread for each side.

| Clip | Fastest `ultrafast` | `bbh264enc` | Times as fast | At equal quality | Usual `ultrafast` | `superfast` | One core, fastest | One core, usual |
|---|---|---|---|---|---|---|---|---|
| crowd_run | 1.722 (1.678 to 2.052) | 1.443 (1.303 to 1.526) | 1.19 | 1.27 (Q 27) | 1.40 | 2.50 | 1.10 | 1.28 |
| pedestrian | 0.988 (0.913 to 1.214) | 0.837 (0.733 to 0.973) | 1.18 | 1.26 (Q 28) | 1.65 | 3.31 | 0.92 | 1.54 |
| dota2 | 0.970 (0.831 to 1.283) | 0.863 (0.766 to 1.004) | 1.12 | 1.08 (Q 28) | 1.47 | 2.54 | 0.97 | 1.33 |
| wikipedia | 0.563 (0.533 to 0.713) | 0.349 (0.326 to 0.476) | 1.61 | 1.61 (Q 29) | 1.86 | 3.05 | 1.03 | 1.58 |
| glasshalf | 0.871 (0.807 to 1.067) | 0.668 (0.611 to 1.035) | 1.30 | 1.46 (Q 27) | 1.65 | 3.22 | 0.95 | 1.38 |
| tractor | 1.291 (1.188 to 1.588) | 1.029 (0.896 to 1.258) | 1.25 | 1.18 (Q 26) | 1.56 | 3.16 | 1.00 | 1.42 |
| touchdown | 1.317 (1.237 to 1.391) | 0.992 (0.931 to 1.279) | 1.33 | 1.40 (Q 27) | 1.61 | 3.08 | 1.13 | 1.59 |
| spreadsheet | 1.092 (0.978 to 1.515) | 0.757 (0.660 to 0.896) | 1.44 | 1.35 (Q 27) | 1.61 | 2.54 | 1.13 | 1.56 |
| worldcup | 1.133 (0.922 to 1.397) | 0.850 (0.691 to 1.194) | 1.33 | 1.32 (Q 28) | 1.70 | 3.54 | 1.02 | 1.54 |
| motorcycle | 1.380 (1.232 to 1.888) | 1.445 (1.370 to 1.703) | 0.96 | 0.99 (Q 30) | 1.04 | 2.32 | 0.79 | 0.99 |
| old_town | 0.993 (0.822 to 1.141) | 0.664 (0.529 to 0.763) | 1.50 | 1.33 (Q 27) | 1.53 | 2.89 | 1.42 | 1.37 |
| crowd_run_4k | 1.115 (1.050 to 1.435) | 0.915 (0.812 to 1.221) | 1.22 | 1.12 (Q 27) | 1.28 | 2.94 | 1.11 | 1.10 |
| in_to_tree_4k | 1.262 (0.981 to 1.814) | 1.215 (0.916 to 1.531) | 1.04 | 1.06 (Q 27) | 1.25 | 2.93 | 0.99 | 1.19 |
| old_town_4k | 1.173 (1.086 to 1.349) | 1.001 (0.918 to 1.299) | 1.17 | 1.03 (Q 26) | 1.18 | 2.82 | 1.02 | 0.97 |
| **Median** | | | **1.24** | **1.26** | **1.54** | **2.93** | **1.02** | **1.37** |

- The machine was uneven: the same command took up to twice as long at other times of the day, and the two series were made at different times. Taking turns keeps each comparison fair, but a difference of a few percent means nothing.
- 4K is slower for its size than 1080p for this encoder, but not for x264. The rows that a thread works on no longer fit well into its 1 MB of cache.
- Processor time is 1.2 times lower than that of the fastest command and 1.55 times lower than that of the usual one (medians).
- The comparison with the usual command at equal quality gave 1.53 (4K 1.46).
- The series with the usual command were made before the last changes, which concern bit rates and memory that is used again. With a quality, as in all of them, the files are byte for byte the same.

## Size

BD-rate against `ultrafast`: how much larger or smaller files are at equal quality. Four qualities for each curve (Q 22, 26, 30, 35; CRF 20, 24, 28, 33). `ultrafast-qp` is the same preset with a constant QP: in the median as large as with CRF, but twice as large for screen recordings.

| Clip | bbh264enc, VMAF | bbh264enc, PSNR | ultrafast-qp, VMAF | ultrafast-qp, PSNR | superfast, VMAF | superfast, PSNR | veryfast, VMAF | veryfast, PSNR |
|---|---|---|---|---|---|---|---|---|
| crowd_run | -29 % | -37 % | -2 % | -2 % | -34 % | -56 % | -44 % | -64 % |
| pedestrian | -14 % | -26 % | +2 % | +1 % | -22 % | -55 % | -33 % | -62 % |
| dota2 | -26 % | -24 % | -6 % | -11 % | -30 % | -44 % | -36 % | -49 % |
| wikipedia | -31 % | -36 % | +101 % | +71 % | -15 % | -23 % | -40 % | -46 % |
| glasshalf | -0 % | -0 % | +12 % | +4 % | -18 % | -22 % | -31 % | -40 % |
| tractor | -31 % | -44 % | +0 % | -1 % | -18 % | -65 % | -33 % | -70 % |
| touchdown | -38 % | -61 % | +1 % | -1 % | -32 % | -70 % | -50 % | -78 % |
| spreadsheet | +0 % | -6 % | +103 % | +77 % | -34 % | -39 % | -42 % | -46 % |
| worldcup | -14 % | -15 % | +5 % | +2 % | -16 % | -44 % | -24 % | -51 % |
| motorcycle | -10 % | -15 % | -1 % | -1 % | -22 % | -31 % | -27 % | -37 % |
| old_town | -54 % | -69 % | -4 % | -10 % | -30 % | -72 % | -58 % | -83 % |
| crowd_run_4k | -35 % | -43 % | -8 % | -8 % | -14 % | -54 % | -33 % | -65 % |
| in_to_tree_4k | -38 % | -24 % | +13 % | -6 % | +13 % | -41 % | -38 % | -66 % |
| old_town_4k | -34 % | -30 % | -13 % | -21 % | +48 % | -56 % | -29 % | -81 % |
| **Median** | **-30.4 %** | **-27.9 %** | **+0.6 %** | **-1.1 %** | **-20.1 %** | **-48.7 %** | **-34.8 %** | **-62.7 %** |

The numbers were tuned on crowd_run, pedestrian, dota2, wikipedia and glasshalf. spreadsheet, which was not among them, showed a real gap (70 % larger, because it is scrolled sideways) that was then closed, so it counts as tuned too. The two 4K clips in_to_tree and old_town were used later for the bit rate control and for timing, not for size. The median of the clips never tuned for size is -34 % by VMAF.

VMAF and PSNR disagree about what is good here. The filter for block edges, for example, gains 5 % by PSNR (25 % on smooth pictures) and nothing by VMAF. By eye it helps at low quality.

## A 4K file to a 1080p preview

144 pictures of 4K H.264, everything in memory, median of 5 runs in seconds:

| Clip | ffmpeg, `ultrafast` | ffmpeg and `bbh264enc` | ffmpeg without encoding |
|---|---|---|---|
| crowd_run_4k | 3.08 (2.96 to 3.58), 13.5 MB | 3.10 (2.95 to 3.72), 13.5 MB | 2.79 |
| in_to_tree_4k | 2.96 (2.81 to 3.16), 3.9 MB | 2.84 (2.71 to 3.19), 3.0 MB | 2.52 |
| old_town_4k | 2.81 (2.73 to 3.12), 4.8 MB | 2.65 (2.62 to 2.70), 2.7 MB | 2.46 |

## The opponent

Sixteen commands took turns on three clips (`results/opponent.txt`): numbers of threads, `zerolatency`, `fastdecode`, constant QP, no look-ahead, slices as threads, plain H.264 as output, two versions of ffmpeg, slower presets, and OpenH264.

**A constant QP is the fastest way to use `ultrafast`**, 13 to 21 % quicker than the usual command:

```
ffmpeg -i IN.y4m -c:v libx264 -preset ultrafast -qp 26 OUT.mp4
```

At equal quality its files are as large in the median, 12 to 13 % larger on two clips, and twice as large for screen recordings. Anyone who stays with ffmpeg for previews gains more from this one option than from most others. This was noticed late: all tuning was done against the usual command, and the series against the fastest one was made at the end.

All other options stay within the noise or are slower. The current ffmpeg is a little faster than the 6.1.1 of Ubuntu 24.04. OpenH264 was three to six times slower than `ultrafast` and is not followed further.

## How it works

Written from Rec. ITU-T H.264 and general publications. Nothing was read or taken from x264, OpenH264, FFmpeg or JM; they were only run. Tables, the edge filter and the way finished rows are shared come from the decoder in this repository.

- **Threads.** Each thread encodes one picture, while the next one already follows a few rows behind. Finished rows are handed over in bands that nobody changes any more. A thread waits only for the rows that it really needs.
- **Pictures.** I and P, one reference, progressive, 4:2:0, 8 bit, High profile, CAVLC, one slice. Pictures are shown in the order in which they are coded.
- **Search.** The best of six starts, then downhill in whole samples. A parabola through the last five costs says where between the samples the best place should be, and only that one is tried.
- **Bit rate.** The QP follows from the sizes of earlier pictures up to a fixed distance, whatever the number of threads. How steeply sizes follow the QP is learned from the last 16 pictures.
- **Levels.** A picture that would become larger than its level allows gets a larger QP from row to row.

### What was kept and what was not

A tool stays if it saves more size than it costs time. Sizes are medians of the five tuning clips by VMAF. Costs are instructions, or time where it says so.

| Tool | Size | Cost | |
|---|---|---|---|
| One place between samples from a parabola | -9 % | 5 % | kept |
| A second step between samples | -1.4 % | 22 % | no |
| 4x4 prediction in key pictures and where motion fails | -8 % | 5 % time | kept |
| The same wherever it may help | -10 % | 7 to 29 % time | no |
| Key pictures with a QP smaller by 5 instead of 3 | about -2 % | none | kept |
| Small levels rounded up from 14/64 instead of 11/64 | -2.5 % | 1 % | kept |
| Dropping blocks with few small levels | +5 % | -3 % | no |
| Choice between 8x8 and 4x4 transform | about -1 %, screen -4 % | under 1 % with probes | kept |
| Filter for block edges | 0 % (PSNR -5 %) | 11 % | from QP 33 on |
| Scan up, down and sideways for scrolled text | 0 %; screen recordings less than half | about 1 % | kept |
| Comparing only half of the rows | +2.6 % | +2 % | no |
| Stopping when the start is good enough | under +1 % | -2 % | kept |
| CABAC, measured inside x264 | -5 to -17 % | 18 to 147 % time | no |
| Blocks of 8x8 with motion of their own, inside x264 | -8 % | 16 to 25 % time | no |

B pictures were not tried.

## Checks

- `tools/check.py`: 228 combinations, 16x16 to 3840x2160, qualities 12 to 51 and bit rates, clips, noise, extreme noise, cuts, fast motion. FFmpeg 6.1.1 and OpenH264 2.4.1 must give exactly the encoder's own pictures, without a message, from the stream and (FFmpeg) from the MP4 file. The same was done once with a build whose size limit is 40 times lower and whose filter is always on, so that QPs change inside pictures.
- 18 Blood tests: the fast functions against the formulas of the standard, levels read back, damaged headers, thread counts, and a round trip through the decoder of this repository.
- That decoder did not agree on everything at first: files 16 samples wide and more than 16 high came out wrong. The files were right; the fault was in the decoder and is repaired (`docs/h264.md`, "Narrow pictures"). The first round trip test had no picture narrower than 64 samples; now it has. 108 more files of this encoder, 16 to 32 wide and up to 2160 high, are equal in FFmpeg, `bbh264` and the encoder's own pictures, and in OpenH264 as well.
- `tools/hostile.py`: 30 minutes, 329,694 runs with damaged headers, absurd sizes and options, cut-off input and random pictures, and 2,212 with input that never ends. No crash, nothing slower than 0.17 s, at most 80 MB; 18,244 of the files were decoded and equal. Another 6,009 runs with the address checker built in found nothing either.
- The tests of all packages pass after merging main. One GIF test runs into its limit of 30 seconds when the machine is busy; it does so on main as well, and passes with more time.
- "Plays everywhere" means FFmpeg, OpenH264 and, since that repair, `bbh264`. No hardware player, browser or phone was tried.

## Limits

- 8 bit 4:2:0, progressive, even sizes from 16x16. Everything else is refused with a message.
- Pictures larger than 4K need level 6 and above. 8K was checked with FFmpeg only; OpenH264 and the decoder of this repository refuse that level, and so will many players.
- Vertical motion of more than 128 samples from one picture to the next is not found.
- With `--bitrate` at most 6 pictures are in work, so more than 6 threads do not help. In general a picture that is only a few rows high does not keep many threads busy.
- Rates that QP 12 or 51 cannot reach are missed. A video that stands still at its end stays below its rate. There is no upper limit for short times, as streaming would need.
- Raw files cannot say which colours they mean. The file then says what players assume for its size: BT.709 from 1280 wide or more than 576 high, else BT.601. `--colour` changes that.
- Pixel shapes beyond 10 to 1 are left out: FFmpeg shows only the first picture of small files that have them.

## Not known

- How it does on other processors. The build is for x86-64-v3; everything was timed on one kind of machine.
- How it does with more than four cores.
- Whether another round of work would bring the missing speed. The time is spread evenly: writing levels takes about a fifth, everything else less than a tenth each.
- Why the motorcycle clip gains so little. Motion prediction fails on most of it.

## Faults and traps found in Blood 0.0.25

1. **`@inline(always)` is dropped without a word when a function gets large.** The vector helpers in the largest function then became 74 calls with every vector going through memory. The way out is to keep functions at medium size; a look at the machine code is needed to notice it.
2. **Changes to a value taken out with `let .Some(x) = place else { .. }` are lost.** `x` is a copy, and `x.list.push(7)` compiles without a warning. It made the first MP4 files empty.
3. There are no functions for the sum of absolute differences, packing with limits, or the high half of a product. The compiler finds the machine instructions in plain loops over one vector, but only as long as nothing is moved out of the loop. The comparison of blocks had to become a function of its own; inside a longer loop it needed three times as many instructions.
4. Checks of row after row in a picture are not joined, even when one check in front covers them all. With the distance between rows written out as a number they are; that made the whole encoder 8 % faster.

## Clips

From the Xiph collection (media.xiph.org), the first 120 pictures (touchdown 90, 4K 48):

| Clip | Content | Source and terms |
|---|---|---|
| crowd_run, old_town, in_to_tree (1080p, 4K) | sport, city from above, landscape, with grain | derf collection, from SVT; terms in the documents linked there |
| pedestrian, tractor | street, farm | derf collection, from TU Munich; terms in its read-me file |
| touchdown | American football; 4:2:2, made 4:2:0 with ffmpeg | derf collection, from NTIA; terms in its read-me file |
| wikipedia | screen recording, scrolled | AOM test set, Thomas Daede, CC0 |
| spreadsheet | screen recording, scrolled sideways | AOM test set, Netflix, CC BY 4.0 |
| glasshalf | animation | AOM test set, Blender, CC BY 4.0 |
| dota2 | game recording | AOM test set, public domain, may show protected works |
| worldcup | football crowd | AOM test set, James Leslie Skinner, CC BY-SA 4.0 |
| motorcycle | ride through grass | AOM test set, Neil Birkbeck, CC BY-SA 4.0 |

## Doing it again

```
python3 libs/h264enc/tools/check.py bbh264enc openh264 out.jsonl CLIPS         # openh264 is built from tools/openh264.c
python3 libs/h264enc/tools/bench.py bbh264enc speed.json CLIPS --ffmpeg FFMPEG --cases "ultrafast,ultrafast 6 threads,superfast,bb"
python3 libs/h264enc/tools/bench.py bbh264enc speed-constant-qp.json CLIPS --ffmpeg FFMPEG --cases "ultrafast qp,ultrafast qp 5 threads,bb"
python3 libs/h264enc/tools/opponent.py bbh264enc FFMPEG OLD_FFMPEG 5 CLIPS
python3 libs/h264enc/tools/quality.py bbh264enc FFMPEG quality.json CLIPS      # needs an ffmpeg with libvmaf
python3 libs/h264enc/tools/rate.py bbh264enc rate.json CLIPS
python3 libs/h264enc/tools/preview.py bbh264enc preview.json CLIPS_4K --ffmpeg FFMPEG
python3 libs/h264enc/tools/hostile.py bbh264enc 30
python3 -I libs/h264enc/tools/tables.py libs/h264/tables.blood > libs/h264enc/tables.blood
```

Raw results are in `libs/h264enc/results/`.
