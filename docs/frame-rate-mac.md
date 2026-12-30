# 30 to 60 frames per second on an M4 Mac

First the comparison of ready-made programs, on which the decision rests. The tool that was built from it has its own [section](#the-tool-smear---fps-and---slow).

## Answer

1. **No own frame interpolation is built.** macOS offers one to programs (`VTFrameRateConversion` in VideoToolbox, macOS 15.4 and later), and it meets the limits that were set for ours. That was the condition for stopping.
2. Speed, file to file: 40 s of 1080p from 30 to 60 frames/s take 14.6 s with Apple's converter and 57.1 s with the best ffmpeg command, both cut into parts that run at the same time. That is **3.9 times as fast**; 3 was needed.
3. Picture, median of 12 clips: 39.48 dB PSNR and VMAF 90.8 against 39.55 dB and 90.1 for ffmpeg. 0.07 dB lower and 0.7 points higher; 0.3 dB and 1 point lower were allowed.
4. The speed needs four sessions at once. One session alone takes 66.4 s and is slower than ffmpeg.
5. On fast motion Apple's frames are clearly better to the eye: ffmpeg tears faces and lettering into blocks. On slow, detailed pictures ffmpeg is up to 1.2 dB better, and on moving text 4.7 VMAF points.
6. **Apple's converter does not notice scene cuts.** It melts the two scenes into one picture. A tool that uses it has to find cuts itself and repeat a frame there.
7. Apple's second converter (`VTLowLatencyFrameInterpolation`, macOS 26) takes 14.0 s in one session, but its picture is 3.3 dB and 8.5 points below ffmpeg's. That is beyond the stop numbers.
8. The best ffmpeg command is not the obvious one: blocks of 8 instead of 16, and 7 parts. Ten parts for ten cores are twice as slow as six, probably because each needs 670 MB of memory.
9. Noise reduction is worth a later step by the condition in the plan: `nlmeans` needs 241 ms per frame on all cores, 82 ms in a lighter setting, and the limit is 13 ms (three times the encoder). It also looks clearly better than `hqdn3d`. It was tested on artificial noise only. Apple's own filter was measured since and is close enough, so none of ours is written: [encoders-mac.md](encoders-mac.md).
10. Not measured: real 30 frames/s recordings, other sizes, other Macs, and how many sessions other chips can use.

## The tool: `smear --fps` and `--slow`

### Answer

1. `smear --fps 60` and `--slow 2` work from file to file and pass every limit that was set before the work.
2. Speed: 40 s of 1080p from 30 to 60 frames/s take 15.8 s, the best ffmpeg command 57.8 s. That is **3.65 times as fast**; 3 was needed.
3. The speed holds: five minutes of video take 116.8 s, per second of video as fast as the short runs, without a thermal warning.
4. Picture, median of 12 clips: 39.44 dB and VMAF 90.8 against 39.55 dB and 90.2 for ffmpeg. 0.11 dB lower and 0.7 points higher.
5. Hard cuts: at 396 of 406 (97.5 %) a frame is repeated. At the other ten the two scenes are blended in one frame.
6. False cuts: 2 in 10.4 minutes of flashes, pans, shaking, fades and zooms without a cut, and 6 in 27 minutes of two films. A false cut only repeats one frame.
7. No seams: four sessions give the same frames as one.
8. **Apple's converter has a fault.** In 2 to 7 % of the runs the first picture of a session consisted of infinities, and it reported success. The tool looks at every made picture and asks again.
9. It needs 1.5 GB of memory at 1080p and 2.9 GB at 4K. The first run at a new frame size takes up to 8 s longer.
10. Not tried: a macOS before 15.4, other Macs, real 30 frames/s recordings.

### Results against the limits

| | Pass | Stop | Result | |
|---|---|---|---|---|
| Whole job against ffmpeg `minterpolate`, `mb_size=8`, 7 parts | 3 times faster | below 1.5 | 3.65 | **pass** |
| Picture, median of 12 clips, against that command | at most 0.3 dB and 1 point below | more than 1 dB or 3 points | -0.11 dB, +0.7 points | **pass** |
| Hard cuts without a blended frame | 95 % | below 80 % | 97.5 % (396 of 406) | **pass** |
| False cuts per minute, material without cuts | at most 1 | more than 5 | 0.19 (2 in 10.4 min) | **pass** |
| Seams between sessions | same frames, or no visible jump | a visible jump | same frames, up to rounding | **pass** |
| Output file | frame count, length within one frame, sound unchanged | anything else | 28 of 28 kinds of job | **pass** |

### Speed

Source and output as in the table at the top. Median and range of 7 interleaved rounds after one to warm up.

| Program | Time, s | Against ffmpeg | Processor time, s: program / whole machine | Peak memory | File, MB |
|---|---|---|---|---|---|
| `smear --fps 60` | 15.81 (15.69 to 15.89) | **3.65** | 15.5 / 40.1 | 1.5 GB | 40.5 |
| ffmpeg, 7 parts at once | 57.78 (57.56 to 58.32) | 1 | 406.0 / 465.9 | about 670 MB per part | 37.8 |

Both files have 2404 frames and the 1876 sound packets of the source (equal hash). Load before each run below 3, no thermal warning before or after, first and last run within 0.4 %.

Single runs on 4 s of video, 240 frames out:

```text
1080p to 60 frames/s                2.3 s   1.4 GiB
1080p, --slow 4 (480 frames)        3.4 s   1.7 GiB
720p                                2.8 s   1.0 GiB
4K to 1080p, --size 1920x1080       2.4 s   1.6 GiB
HDR, --sdr                          2.6 s   1.6 GiB
4K, 2 sessions (used)               8.1 s   2.7 GiB
4K, 1 / 3 / 4 sessions              15.4 / 7.9 / 8.4 s   1.4 / 3.9 / 5.1 GiB
```

Why 720p takes longer than 1080p is not known.

### Picture

PSNR in dB and VMAF of the rebuilt frames, measured as above.

| Clip | smear | ffmpeg, mb_size 8, 6 parts |
|---|---|---|
| boat | 39.81 / 97.0 | 40.04 / 98.2 |
| foodmarket | 35.92 / 80.3 | 34.44 / 77.5 |
| coaster | 29.63 / 44.5 | 28.98 / 42.5 |
| ride | 38.94 / 96.8 | 34.98 / 94.3 |
| dancers | 39.06 / 55.2 | 39.05 / 55.3 |
| driving | 34.19 / 85.3 | 32.03 / 82.8 |
| ball | 35.95 / 93.8 | 29.02 / 77.0 |
| smithy | 42.13 / 93.6 | 43.69 / 95.2 |
| flyover | 40.92 / 89.1 | 41.34 / 90.2 |
| bunny1 | 42.77 / 90.2 | 42.36 / 90.1 |
| bunny2 | 44.97 / 96.9 | 44.66 / 97.4 |
| text | 39.83 / 91.5 | 40.69 / 96.2 |
| cuts (not in the median) | 40.13 / 88.4 | 40.48 / 89.5 |
| **Median** | **39.44 / 90.8** | **39.55 / 90.2** |

Frames were looked at around cuts, at changes of the session and in `--slow 4`: cuts repeat a frame cleanly, the motion goes on evenly.

At the same bit rate the original frames come back a little worse from `--fps 60` than from a plain conversion, because twice as many frames share the bits. A test pattern of 8 s with a cut, lowest original frame: 49.3 dB plain at 60 Mbit/s, 43.6 dB with `--fps 60` at 60 Mbit/s, 49.4 dB with `--fps 60` at 120 Mbit/s. The frames themselves are not changed on the way to the encoder.

### Colour tags

Many files carry no colour tags or only some. Without a matrix tag the tool takes BT.709 from 1280 pixels of width or 720 lines up, and BT.601 for pictures that are smaller in both, whatever the other tags say. BT.709 passes unchanged; BT.601 is converted. The output is always tagged BT.709. `scripts/check-colour.py` checks fourteen kinds of files, plain and with `--fps 60`: untagged and partly tagged, HD, SD and a film cropped to 1280x536, 8 and 10 bit. All 28 are right. (The width counts since step 21; before, an untagged 1280x536 film was taken for BT.601.)

A comparison in ffmpeg can suggest the opposite. If one input of `psnr` or `libvmaf` is untagged and the other is tagged BT.709, ffmpeg takes the first for BT.601 and converts one of them without a message. An untagged 1080p file against its conversion by `smear` then shows 26.7 dB instead of 60.0, and so does the file against a copy of itself in which only the tags were changed. Both sides need the same tags first:

```sh
T=settb=1/30,setpts=N,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709
ffmpeg -i in.mp4 -i out.mp4 -lavfi "[0:v]${T}[a];[1:v]${T}[b];[a][b]psnr" -f null -
```

Which published numbers were measured on untagged pictures:

| Numbers | Affected | What was done |
|---|---|---|
| VMAF and sizes at equal VMAF, PSNR of Apple's noise filter, in [encoders-mac.md](encoders-mac.md) | yes: raw frames against tagged files | measured again; the noise decision changed |
| Picture in this document | no, both sides are tagged | ride and bunny1 repeated, same values |
| VMAF in [benchmark-mac.md](benchmark-mac.md) | no, both sides are tagged | all four jobs scored both ways on 10 s, equal to the last digit |
| Speeds and file sizes | no | |

### Scene cuts

Every frame is shrunk to 128 pixels width. Blocks of 8x8 of the new picture are looked for in the one before, up to an eighth of the width away; what is not found, measured against the detail of the block itself, is the score. A cut has a high score that stands out from its neighbours. Flashes, fades and shaking are ruled out by the three frames before and after. The whole run of `smear cuts`, decoding included, takes 0.95 s for 40 s of 1080p.

| Material | Length | Cuts | Clean in the output | False |
|---|---|---|---|---|
| Tears of Steel | 12.2 min | 138 | 135 | 5 |
| Sintel | 14.8 min | 194 | 187 | 1 |
| 75 pieces of seven clips: as they are, dark, or similar to the one before | 0.8 min | 74 | 74 | 0 |
| **Together** | 27.9 min | **406** | **396 (97.5 %)** | 6 |
| Flashes, fast pans, shaking, fades, zooms, dissolves; 11 clips | 10.4 min | 0 | | **2** |

- "Clean" was checked in the converted file: the frame made at the cut must equal the one before or after it. The ten blended frames are the ten cuts that were not found.
- Missed: four title cards and a picture of near black in Sintel, and five cuts next to fast motion.
- False: muzzle flashes, a flickering hologram, line drawings in fast credits, an object that suddenly fills the picture.
- Tuned on Big Buck Bunny and on generated clips from bunny1, bunny2, text, dancers and ball. Judged on the material in the table, whose cuts in the films were labelled by eye. One place in Sintel could not be decided and is left out; title cards that appear at once count as cuts.
- A first judging found 397 of 406 but 1.6 false cuts per minute, more than allowed for a pass. The finder was repaired on tuning clips and judged again: new generated clips, the same two films. Both judgings are in the raw data.

### Apple's fault

In about 15 minutes of repeated runs the first picture of a session was sometimes wrong: right outlines, but bright green and black. Read directly from the converter it is all plus and minus infinity (3 of 162 runs, later 9 of 306), while `processWithParameters` reports success. Only first pictures were hit. It also happens in `scripts/apple-fps.m`, which has nothing in common with the tool but the converter. Asking again for the same picture gave the right one in all 9 cases; the files were the same as those of a good run, or 99 dB from them. After three failures in a row the tool stops with an error; that has not happened.

### Method

```sh
zsh scripts/build.sh
blood test --release smear
cd scripts
for c in boat foodmarket coaster ride dancers driving ball smithy flyover bunny1 bunny2 text cuts; do python3 fps.py quality $c smear mci-mb8@6; done
export FPS_IN=~/smear/media/fps/speed40.mp4
for r in 0 1 2 3 4 5 6 7; do python3 fps.py round $r smear mci-mb8@7; done
python3 fps.py show quality; python3 fps.py show speed
python3 cuts.py film tears; python3 cuts.py film sintel          # films in media/films
python3 cuts.py mixed judge-mixed 8 foodmarket ride driving coaster boat smithy flyover
python3 cuts.py judge tears sintel judge-mixed
for s in 31 32 33 34 35 36 37 38 39 40 41; do
  python3 cuts.py quiet judge-quiet-$s $s foodmarket ride driving coaster boat smithy flyover
  python3 cuts.py judge judge-quiet-$s
done
for n in tears sintel judge-mixed; do python3 cuts.py blended $n; done
python3 check-fps.py media; python3 check-fps.py files; python3 check-fps.py errors
python3 check-fps.py repeat ~/smear/media/fps/bunny2-half.mp4 50
```

The jobs themselves: `smear --fps 60 --bitrate 8M speed40.mp4 out.mp4`, and the ffmpeg command shown above.

Films: Tears of Steel (`tears_of_steel_720p.mov`) and Sintel (`Sintel.2010.720p.mkv`) from download.blender.org, Blender Foundation, CC BY 3.0. For the five minutes: Big Buck Bunny from 1:00, prepared like the source for the speed runs.
Peak memory is that of single runs; the field `footprint` in `tool-speed.jsonl` belongs to the measuring script.

Raw data, in [frame-rate-mac-runs](frame-rate-mac-runs/): `tool-speed.jsonl`, `tool-five-minutes.txt`, `tool-quality.jsonl`, `cuts-judge-first.jsonl`, `cuts-judge-second.jsonl`, `cuts-blended.jsonl`, `cuts/`, `check-files.jsonl`, `check-errors.jsonl`, `check-seams.txt`, `first-picture-fault.txt`.

### What went wrong

- The infinities were found only by chance, when the same command was run three times to check for seams.
- The first scores of the tool were 2 dB and 11 points too low and would have meant a stop. The formula for frame times in `fps.py`, `setpts=N/30/TB` or `N/60/TB`, rounded down for the time base of its files, so frames were compared with their neighbours. It is exact now. The same formula in a later check showed one original frame (number 123) at 31.6 dB that is really at 57.6. The earlier scores, of ffmpeg and of Apple's converter alone, change by at most 0.3 dB and 1.4 points, on four clips, and not in the median.
- A video that starts later than its sound got a black frame in front, in the older jobs as well. Fixed.
- A unit test for cuts failed because its generated scene was too uniform: everything was found again somewhere. The scene was changed, not the finder.

### What is not known

- The message on a macOS before 15.4 was built but never seen.
- Cuts in other kinds of video, such as sport, games or screen recordings.
- Whether the fault of the converter exists in other macOS versions or on other chips, and whether it can hit part of a picture. The check looks at 576 points.
- Speed next to other work, and how many sessions other chips can use.

## Speed

Source: 40 s of Big Buck Bunny, 1920x1080, 30 frames/s, H.264 16 Mbit/s, AAC sound. Output: 60 frames/s, H.264 8 Mbit/s from the hardware encoder, sound copied. Median of 7 interleaved rounds after one to warm up.

| Program | Time, s | Against ffmpeg | Processor time, s: program / whole machine | File, MB |
|---|---|---|---|---|
| Apple, normal, 4 parts at once | 14.60 (14.52 to 14.74) | **3.91** | 14.3 / 39.8 | 41.5 |
| Apple, normal, one session | 66.35 (65.82 to 66.50) | 0.86 | 41.1 / 123.6 | 41.2 |
| Apple, low latency, one session | 13.97 (13.96 to 14.01) | 4.09 | 1.3 / 16.9 | 41.1 |
| ffmpeg `minterpolate`, `mb_size=8`, 7 parts at once | 57.10 (56.88 to 57.34) | 1 | 402.3 / 460.2 | 37.8 |

All four files have twice as many frames as the source, a duration within one frame, the same sound packets (equal hash) and no decoding errors.

How many parts are best, single runs. For `mb_size=8` more than 7 parts were not tried; from 6 to 7 parts it gained 3 %.

```text
ffmpeg, mb_size 8, 40 s of video     4 parts 68.4 s   5 parts 62.5 s   6 parts 59.6 s   7 parts 57.7 s
ffmpeg, mb_size 16, 60 s of video    5 parts 90.0 s   6 parts 86.1 s   8 parts 171.7 s
Apple normal, 60 s of video          1 part  99.3 s   3 parts 23.2 s   4 parts 21.7 s   5 parts 21.1 s
Apple low latency, 60 s of video     1 part  20.8 s   2 parts 19.7 s
```

## Picture

Every second frame of a clip with 50 or 60 frames/s was removed, rebuilt and compared with the original. Only rebuilt frames count. Each cell is PSNR of the luma in dB and VMAF, mean over the frames. Outputs were encoded at 100 Mbit/s for this, so that the encoder hardly matters; the kept frames come back at 43 to 55 dB. The number behind @ is the number of parts.

| Clip | Apple normal, 4 parts | ffmpeg, mb_size 8 | ffmpeg, mb_size 16 | Apple low latency | Plain blending |
|---|---|---|---|---|---|
| boat | 39.99 / 97.3 | 40.04 / 98.2 | 39.22 / 97.7 | 35.03 / 84.3 | 26.95 / 67.1 |
| foodmarket | 35.90 / 80.4 | 34.44 / 77.5 | 34.97 / 78.3 | 36.25 / 80.3 | 26.59 / 14.0 |
| coaster | 29.55 / 44.2 | 28.92 / 42.2 | 29.06 / 42.5 | 30.20 / 45.9 | 24.35 / 10.4 |
| ride | 38.70 / 95.6 | 34.76 / 93.0 | 34.58 / 92.7 | 37.16 / 90.8 | 22.60 / 4.9 |
| dancers | 39.05 / 55.3 | 39.05 / 55.3 | 39.10 / 55.3 | 39.05 / 54.4 | 40.97 / 54.1 |
| driving | 33.97 / 84.2 | 31.91 / 82.0 | 32.02 / 81.5 | 32.94 / 78.5 | 24.14 / 39.7 |
| ball | 35.49 / 92.3 | 28.82 / 75.7 | 29.42 / 76.0 | 35.17 / 91.1 | 19.73 / 8.3 |
| smithy | 42.48 / 94.0 | 43.69 / 95.2 | 43.47 / 95.1 | 35.39 / 77.8 | 43.27 / 95.0 |
| flyover | 41.17 / 89.7 | 41.34 / 90.2 | 40.88 / 90.0 | 36.21 / 70.8 | 30.53 / 49.7 |
| bunny1 | 42.80 / 90.2 | 42.36 / 90.1 | 42.55 / 90.0 | 40.09 / 84.3 | 40.31 / 85.7 |
| bunny2 | 45.12 / 97.2 | 44.66 / 97.4 | 43.95 / 97.2 | 41.81 / 90.7 | 34.48 / 61.9 |
| text | 39.91 / 91.4 | 40.69 / 96.2 | 40.73 / 96.0 | 38.34 / 83.0 | 26.85 / 27.1 |
| cuts | 39.49 / 86.0 | 40.48 / 89.5 | 40.12 / 89.2 | 36.94 / 79.2 | 31.96 / 51.8 |
| **Median without cuts** | **39.48 / 90.8** | **39.55 / 90.1** | **39.16 / 90.0** | **36.23 / 81.7** | **26.90 / 44.7** |

Limits: at most 0.3 dB and 1 point below ffmpeg is a pass, more than 1 dB or 3 points is a stop. Apple normal: -0.07 dB, +0.7 points, **pass**. Apple low latency: -3.3 dB, -8.5 points, **stop**.

Other settings, median of the same 12 clips:

```text
apple-lowlatency     36.23 dB  81.7
apple-normal         39.44 dB  90.7
apple-quality        39.12 dB  90.1
mci@10               39.14 dB  89.9
mci-aobmc@10         39.16 dB  90.0
mci-vsbmc@10         39.00 dB  89.8
mci-bidir@10         38.72 dB  87.7
mci-bidir-aobmc@10   38.72 dB  87.7
mci-bidir-vsbmc@10   38.72 dB  87.7
mci-umh@10           37.91 dB  87.0
mci-ds@10            34.48 dB  63.7
blend@10             26.90 dB  44.7
framerate            26.90 dB  44.4
apple-normal@4       39.48 dB  90.8
mci-aobmc@6          39.16 dB  90.0
mci-mb8@6            39.55 dB  90.1
mci-far@6            39.16 dB  89.9
mci-mb4@6            38.00 dB  87.6
mci-mb8-far@6        39.50 dB  90.1
```

- Apple's "quality" mode is slower than "normal" (63 against 52 ms in one session) and not better here.
- The method favours a careful blur: a picture that is a little soft everywhere scores better than a sharp one that is slightly out of place.

### What the frames look like

Rebuilt frames next to the original, at full size:

- Fairground ride, a car passing quickly: Apple's frame is hard to tell from the original, the lettering "Pacific Park" is readable. In ffmpeg's frame the passenger's face is broken into blocks and the lettering is not readable.
- Roller coaster, the whole picture turning: both are good in the middle. At the lower edge, where the fixed car meets the moving scene, ffmpeg has blocks of wrong colour and Apple a slight smear.
- People walking, a drive through a street: no difference that one would notice at full size. ffmpeg has a small torn edge at a shirt.
- White text gliding over leaves: letters stay whole in both. ffmpeg leaves broken pieces of the letters above the line, Apple does not. The small line that rolls upward has a light double edge at its first and last letters in Apple's frame and at its first letter in ffmpeg's.
- Hard cuts: Apple mixes the old and new scene, bent into each other. ffmpeg repeats the last frame, as it should.

## Apple's interface

Read in the SDK 27.3 headers and in Apple's online documentation on 28 December 2026; format and speed were tried out.

| | `VTFrameRateConversionConfiguration` | `VTLowLatencyFrameInterpolationConfiguration` |
|---|---|---|
| Available | macOS 15.4, iOS 26 | macOS 26, iOS 26 |
| Largest frame on the Mac (header) | 8192x4320 | asked at run time |
| Pixel format at 1080p (tried) | 16 bit float RGBA only | 8 bit 4:2:0 |
| New frames | any number, at chosen points in time | at evenly spaced points |
| Settings | normal or quality | number of frames |
| Time per new 1080p frame, one session | 52 ms, quality 63 ms | 11 ms |
| Uses a trained model | not stated | yes, the header speaks of loading one |

Both process pictures in shared memory. The first one can also insert its work into a Metal command buffer. The header does not say how many sessions may run at once.
The same interface has a noise filter over time (`VTTemporalNoiseFilterConfiguration`, macOS 26). It is measured in [encoders-mac.md](encoders-mac.md).

## Filters

Milliseconds per 1080p source frame, the filter alone, raw frames in and nothing written. With several processes every one filters its own copy, and the time is divided by all frames. Median of three.

| Filter | 1 process | 4 | 6 | 10 |
|---|---|---|---|---|
| `minterpolate` to 60 frames/s, `mc_mode=obmc` (default) | 112 | | 46 | 153 |
| the same, `aobmc` | 120 | | 45 | 190 |
| the same, `aobmc`, `mb_size=8` | 133 | | 49 (7: 48) | |
| the same, `aobmc`, `vsbmc=1` | 135 | | 52 | 119 |
| default with `me_mode=bidir` | 199 | | 68 | 161 |
| default with `me=ds` | 141 | | | 182 |
| `aobmc` with `me_mode=bidir:me=umh` | 598 | 194 | 157 | 178 |
| `minterpolate=mi_mode=blend` | 3.2 | | 0.79 | 0.66 |
| `framerate` | 0.21 | | | 0.24 |
| `nlmeans` | 558 | 253 | 241 | 241 |
| `nlmeans=p=5:r=9` | 200 | 86 | 82 | 83 |
| `hqdn3d` | 4.3 | | 0.99 | 0.95 |
| `bwdif` | 0.29 | | 0.26 | 0.27 |
| no filter | 0.17 | | 0.10 | 0.10 |

The 6-process figure for plain `aobmc` comes from a single series that is not in the raw data. `me=esa` was too slow to finish in a reasonable time. `vidstab` is not in this ffmpeg build and was not measured.
For comparison: the hardware encoder needs 4.4 ms per 1080p frame. `bwdif` and `hqdn3d` are far below that, so a GPU version of them would gain nothing.

### Noise

Artificial noise (`noise=all_seed=7:alls=12:allf=t`) on 40 frames of three clips, removed again and compared with the clean frames. PSNR of the luma in dB, and VMAF.

| Filter | foodmarket | ride | bunny1 |
|---|---|---|---|
| none | 31.8 / 95.9 | 31.8 / 100.0 | 31.8 / 91.0 |
| `hqdn3d` | 32.4 / 94.9 | 32.5 / 100.0 | 32.8 / 91.4 |
| `hqdn3d=8` | 34.1 / 87.0 | 34.3 / 96.0 | 35.7 / 90.5 |
| `hqdn3d=12` | 34.6 / 73.6 | 35.2 / 85.8 | 37.8 / 85.1 |
| `nlmeans=s=2` | 31.8 / 95.9 | 31.8 / 100.0 | 31.8 / 91.0 |
| `nlmeans=s=4` | 37.0 / 91.5 | 39.4 / 99.8 | 38.9 / 88.2 |
| `nlmeans=s=6` | 37.0 / 82.0 | 40.1 / 95.3 | 40.4 / 81.7 |
| `nlmeans=s=4:p=5:r=9` | 38.1 / 90.8 | 41.1 / 99.9 | 41.2 / 87.6 |

- The best PSNR of `nlmeans` is 3.4 to 6.0 dB above the best of `hqdn3d`.
- VMAF does not help here: it rates the noisy frames themselves at 91 to 100.
- To the eye (ride and foodmarket, `hqdn3d=8` against `nlmeans=s=4:p=5:r=9`): `hqdn3d` leaves clearly visible grain. `nlmeans` removes it and keeps edges and lines, but smooths fine texture in dark places, such as straw and leaves.

## Method

- Machine: MacBook Air M4 (4 fast and 6 efficient cores, 16 GB, no fan), macOS 27.3.1; ffmpeg 9.0.2 as in [benchmark-mac.md](benchmark-mac.md).
- "In parts": the clip is cut into equal parts, one process each, and the encoded parts are joined without encoding again. Each part reads one or two frames beyond its end, so that no frame at a seam is missing.
- `minterpolate` stops before the last frame; the command repeats that frame at its input, so that every program delivers the same number of frames.
- Before each timed run: load below 3, mains power, no thermal warning before or after. Timing set: 20 minutes of run time with the warm-up, and 15 minutes of waiting.
- The number of parts changes the picture slightly: `mb_size=16` with 6 instead of 10 parts gives 0.5 dB more on one clip (ball) and at most 0.2 dB difference on the others. The table shows the parts used for each score; the timing runs of ffmpeg used 7.

Clips, 130 or 150 frames each, scaled to 1080p; exact positions are in `scripts/make-clips.sh`:

| Clip | Source | Licence |
|---|---|---|
| boat, foodmarket | Netflix Open Content, El Fuente | CC BY 4.0 |
| coaster, ride, dancers, driving, ball | Netflix Open Content, Chimera, toned down to SDR | CC BY 4.0 |
| smithy, flyover | SVT Open Content 2022, Natural Complexity | Creative Commons |
| bunny1, bunny2, the speed source | Big Buck Bunny, Blender Foundation | CC BY 3.0 |
| text, cuts | text drawn over bunny2; pieces of four clips with a cut every half second | as their sources |

The source for the speed runs, from the 60 frames/s file of the film:

```sh
ffmpeg -ss 250 -t 60 -i bunny.mp4 -map 0:v:0 -map 0:a:0 -vf "select=not(mod(n\,2)),setpts=N/30/TB,format=yuv420p" -r 30 -c:v libx264 -preset veryfast -b:v 16M -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 160k -ac 2 speed.mp4
ffmpeg -i speed.mp4 -t 40 -c copy speed40.mp4
```

```sh
clang -O2 -fobjc-arc -Wall scripts/apple-fps.m -o build/apple-fps -framework Foundation -framework AVFoundation -framework CoreMedia -framework CoreVideo -framework VideoToolbox
export FRAMES=150
for c in boat foodmarket coaster ride dancers driving ball smithy flyover bunny1 bunny2 text cuts; do
  zsh scripts/make-clips.sh $c
  python3 scripts/fps.py quality $c apple-normal@4 mci-mb8@6 mci-aobmc@6 apple-lowlatency blend@10
done
python3 scripts/fps.py show quality
export FPS_IN=~/smear/media/fps/speed40.mp4
for r in 0 1 2 3 4 5 6 7; do python3 scripts/fps.py round $r apple-normal@4 mci-mb8@7 apple-normal apple-lowlatency; done
python3 scripts/fps.py show speed
python3 scripts/fps.py filters          # all filters, 1 to 10 processes
for c in foodmarket ride bunny1; do
  python3 scripts/fps.py noise $c null hqdn3d hqdn3d=8 hqdn3d=12 nlmeans=s=2 nlmeans=s=4 nlmeans=s=6 nlmeans=s=4:p=5:r=9
done
```

One part of the ffmpeg command, here the second of seven of a source with 1202 frames:

```sh
ffmpeg -v error -nostdin -y -ss 5.716667 -i speed40.mp4 -an -vf "trim=end_frame=174,tpad=stop_mode=clone:stop=2,minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:mb_size=8,format=nv12" -frames:v 344 -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 01.mp4
```

Raw data: [frame-rate-mac-runs](frame-rate-mac-runs/).

## What went wrong

- Ten parts looked like the natural choice for ten cores and would have made ffmpeg look half as fast as it is. Six and seven were found only because the filter table showed no gain from ten processes.
- Apple's converter was first judged too slow, from one session at a time.
- The first version of Apple's converter in parts began each part one frame early. The kept frames gave it away: 35 dB instead of 50.
- The first text clip was mostly noise and was replaced before any result was used; a clip with a hidden cut was moved by two seconds.

## What is not known

- Noise from real cameras: it differs from artificial noise, above all after compression.
- Real recordings at 30 frames/s: their frames are exposed longer than those of a 60 frames/s clip with every second one removed.
- Slow motion with more than one new frame between two old ones: looked at on one clip for the tool, not measured.
- Whether four sessions stay as fast during a whole film on a Mac without a fan; the longest run with the tool took two minutes.
- How viewers judge the result in motion; single frames were compared.
- Whether Apple's results stay the same in later macOS versions.
