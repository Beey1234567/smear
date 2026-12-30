# Encoders and Apple's noise filter on an M4 Mac

## Answer

1. **No encoder of our own.** The question of an AV1 encoder was to stay open only if no SVT-AV1 preset reached 60 frames/s at 1080p with files at least 30 % smaller than Apple's HEVC. Preset 8 reaches 144 to 164 frames/s with files 41 % to 42 % smaller (median of three clips, at VMAF 93 and 90; no single clip below 35 %). The question is closed.
2. H.264 and HEVC are encoded by the chip at about 210 frames/s with almost no processor work. A program of ours could not come near that.
3. The chip encodes and decodes H.264, HEVC and ProRes. It decodes AV1 and VP9, but does not encode them.
4. For small files SVT-AV1 is the choice: preset 6 needs about half the size of Apple's HEVC at 65 to 77 frames/s, preset 8 about 59 % at twice that speed. Both keep all cores busy.
5. For speed with an idle processor Apple's HEVC is the choice. With a quality setting (`-q:v`) its files are 21 % to 25 % smaller than with a bit rate, at the same speed and VMAF.
6. Apple's H.264 makes files about 1.6 times as large as its HEVC. libx264 veryfast is slightly faster and 1.7 times as large.
7. **Our own noise reduction is not written, by the rule set before.** Apple's filter is 0.6 dB PSNR below `nlmeans=s=4:p=5:r=9` (median of three clips: 0.2, 0.6 and 4.0 dB); more than 1 dB was the condition. An earlier version of this document said the opposite, from a wrong measurement (see "What went wrong").
8. It is fast: 6.2 ms per 1080p frame, where 13 ms were allowed and `nlmeans` takes 82 ms on all cores.
9. One clip of three speaks against it: on `ride` it stays 4 dB behind and leaves visible grain on flat areas. In `foodmarket` it keeps leaves and straw that `nlmeans` smears.
10. Not known: noise from real cameras, 4K, 10 bit, long runs on a warm Mac.

## What the chip does

Asked from VideoToolbox (`scripts/hw-codecs.m`): `VTIsHardwareDecodeSupported`, and a compression session that insists on hardware.

| | Decodes in hardware | Encodes in hardware |
|---|---|---|
| H.264 | yes | yes |
| HEVC | yes | yes |
| AV1 | yes | no (status -12908) |
| VP9 | yes | no (status -12908) |
| ProRes 422 | yes | yes |

macOS brings no AV1 or VP9 encoder in software either.

## Encoders

1920x1080, 60 frames/s, 8 bit, 600 frames per run. Speed: median and range of three runs at the middle step, after one round to warm up. Processor time is for 600 frames, median over the clips.

| Encoder | foodmarket, frames/s | ride | driving | Processor time, s |
|---|---|---|---|---|
| Apple H.264 | 214 (214 to 215) | 214 (212 to 214) | 214 (214 to 215) | 4.4 |
| Apple HEVC, bit rate | 207 (207 to 208) | 208 (208 to 210) | 208 (207 to 208) | 4.4 |
| Apple HEVC, `-q:v` | 212 (212 to 212) | 216 (215 to 216) | 214 (213 to 214) | 4.4 |
| libx264 ultrafast | 784 (742 to 810) | 778 (720 to 779) | 745 (720 to 752) | 6.9 |
| libx264 veryfast | 266 (266 to 268) | 239 (236 to 239) | 250 (250 to 252) | 20.1 |
| libx264 medium | 111 (110 to 112) | 103 (102 to 103) | 102 (102 to 103) | 47.7 |
| SVT-AV1 preset 6 | 77 (75 to 78) | 71 (70 to 71) | 65 (58 to 66) | 73.8 |
| SVT-AV1 preset 8 | 164 (164 to 165) | 160 (160 to 161) | 144 (143 to 145) | 31.3 |
| SVT-AV1 preset 10 | 355 (353 to 356) | 328 (323 to 333) | 299 (294 to 304) | 14.9 |

Size at the same VMAF, against Apple's HEVC with `-q:v` (100 %). Read from three steps per encoder on straight lines over the logarithm of the bit rate. A dash means that the three steps do not reach this VMAF on that clip.

| Encoder | VMAF 90: foodmarket, ride, driving | Median | VMAF 93: foodmarket, ride, driving | Median |
|---|---|---|---|---|
| Apple HEVC, `-q:v` | 5.34, 4.48, 6.95 Mbit/s | 100 % | 7.23, 5.24, 8.39 Mbit/s | 100 % |
| Apple HEVC, bit rate | 126, 133, 112 % | 126 % | 133, 137, 116 % | 133 % |
| Apple H.264 | 157, 159, 133 % | 157 % | 155, 157, 132 % | 155 % |
| libx264 ultrafast | 241, 227, 247 % | 241 % | 244, 227, 250 % | 244 % |
| libx264 veryfast | 155, 166, 163 % | 163 % | 177, 164, 170 % | 170 % |
| libx264 medium | 120, 124, 114 % | 120 % | 111, 125, 114 % | 114 % |
| SVT-AV1 preset 6 | 53, 48, 50 % | **50 %** | 53, 50, 52 % | **52 %** |
| SVT-AV1 preset 8 | 65, 57, 58 % | **58 %** | 65, 59, 59 % | **59 %** |
| SVT-AV1 preset 10 | 81, 78, 80 % | 80 % | -, 84, 88 % | - |

All steps, as Mbit/s / VMAF:

| Encoder, steps | foodmarket | ride | driving |
|---|---|---|---|
| Apple H.264, 6 10 18 Mbit/s | 6.1/86.1 10.1/92.4 18.2/96.0 | 6.1/86.9 10.0/97.0 18.0/99.9 | 6.1/81.1 10.1/92.1 18.2/98.3 |
| Apple HEVC, 4 8 14 Mbit/s | 4.1/85.5 8.0/91.6 14.1/96.0 | 4.1/84.0 8.2/95.1 14.1/99.8 | 4.1/80.0 8.2/90.9 14.2/97.7 |
| Apple HEVC, `-q:v` 45 55 65 | 2.3/75.1 4.7/88.6 8.9/95.1 | 3.7/86.1 6.5/97.2 10.5/99.9 | 4.5/83.3 8.9/94.0 15.5/98.9 |
| x264 ultrafast, crf 30 25 20 | 4.4/72.0 9.8/87.4 28.1/97.4 | 7.5/84.2 14.3/96.6 28.4/100.0 | 9.4/80.1 20.1/92.6 42.3/99.6 |
| x264 veryfast, crf 27 22 18 | 3.7/75.7 7.9/89.7 21.3/96.5 | 6.1/85.7 10.7/97.7 17.6/99.9 | 6.1/77.1 11.8/90.9 20.7/97.3 |
| x264 medium, crf 29 24 19 | 3.9/80.7 7.3/92.3 18.0/98.2 | 5.3/89.2 8.9/98.9 16.1/100.0 | 5.9/85.2 10.6/94.7 20.1/99.5 |
| SVT-AV1 6, crf 56 48 38 | 1.4/80.2 2.3/88.1 4.3/94.2 | 1.8/87.5 3.1/95.7 5.8/99.7 | 2.7/86.4 4.4/93.2 8.4/98.4 |
| SVT-AV1 8, crf 56 48 38 | 1.5/79.1 2.7/87.7 5.4/94.2 | 2.1/87.1 3.7/95.4 6.8/99.7 | 3.0/86.0 5.1/93.2 9.5/98.5 |
| SVT-AV1 10, crf 56 48 38 | 1.2/71.7 2.3/82.3 4.8/91.3 | 1.9/78.5 3.3/89.3 6.3/97.7 | 2.6/78.2 4.7/88.0 9.5/95.8 |

## Noise filter

`VTTemporalNoiseFilterConfiguration` (macOS 26) works on frames in Apple's compressed memory layouts only, from 160x64 to 16384x8192, and looks at one frame before and two after. Noise, clips and frames are those of [frame-rate-mac.md](frame-rate-mac.md); the `nlmeans` row is from there. PSNR of the luma in dB / VMAF.

| Filter | foodmarket | ride | bunny1 | ms per frame |
|---|---|---|---|---|
| none | 31.8 / 95.9 | 31.8 / 100.0 | 31.8 / 91.0 | |
| Apple, strength 0.25 | 36.6 / 96.9 | 34.3 / 100.0 | 37.7 / 93.0 | 6.2 |
| Apple, strength 0.5 | 35.9 / 97.1 | 35.1 / 100.0 | 37.4 / 93.0 | 6.2 |
| Apple, strength 0.65 | 37.6 / 95.8 | **37.2** / 100.0 | 39.0 / 93.0 | 6.1 |
| Apple, strength 0.75 | 37.2 / 93.7 | 36.5 / 100.0 | 40.1 / 91.5 | 6.2 |
| Apple, strength 0.85 | 37.2 / 92.3 | 34.5 / 100.0 | 40.6 / 90.0 | 6.2 |
| Apple, strength 1 | **37.9** / 89.4 | 36.1 / 100.0 | **40.6** / 89.7 | 6.2 |
| `nlmeans=s=4:p=5:r=9` | 38.1 / 90.8 | 41.1 / 99.9 | 41.2 / 87.6 | 82 (all cores) |
| Best of Apple against `nlmeans` | -0.2 | -4.0 | -0.6 | |

- The time is the filter call alone, 400 frames per run, 95 % of the calls below 9 ms.
- A strength of 0 gives back the noisy picture, with exactly its score. In between, more strength is not always more PSNR.
- With one strength for all clips the result is the same: at strength 1 the filter is 0.2, 5.0 and 0.6 dB below `nlmeans`.
- Looked at (ride, foodmarket, one frame each at full size next to the clean, the noisy and the `nlmeans` frame): on the blue wall and in the sky of `ride` Apple leaves a faint grain where `nlmeans` is clean. In `foodmarket` Apple keeps the single leaves and stalks; `nlmeans` turns the dark straw into smooth patches.

## Method

- MacBook Air M4 (4 fast and 6 efficient cores, 16 GB, no fan), macOS 27.3. ffmpeg 9.0.2 with SVT-AV1 4.3.0, built by `scripts/build-svt.sh` inside `~/smear`.
- Decoding does not count: the encoders read raw frames, already in memory. Reading 600 frames takes 0.11 s and is part of the times.
- Before every timed run: load below 3, mains power, no thermal warning before or after. The timed runs took 6 minutes together, those for VMAF about 7 in each of the two passes.
- Clips: `foodmarket`, `ride`, `driving` of `scripts/make-clips.sh`, 300 frames, twice in a row. Sources and licences are listed in [frame-rate-mac.md](frame-rate-mac.md). VMAF on every second frame.
- Every encoder with a key frame at least every 120 frames; Apple's with two frames of reordering.

```sh
zsh scripts/build-svt.sh
clang -O2 -fobjc-arc -Wall scripts/hw-codecs.m -o build/hw-codecs -framework Foundation -framework CoreMedia -framework VideoToolbox && build/hw-codecs
clang -O2 -fobjc-arc -Wall scripts/apple-noise.m -o build/apple-noise -framework Foundation -framework CoreMedia -framework CoreVideo -framework VideoToolbox
for c in foodmarket ride driving; do MEDIA=~/smear/media/enc FRAMES=300 zsh scripts/make-clips.sh $c; done
cd scripts
python3 encoders.py raw
for c in foodmarket ride driving; do python3 encoders.py quality $c; done
python3 encoders.py round 0 ride
for r in 1 2 3; do for c in foodmarket ride driving; do python3 encoders.py round $r $c; done; done
python3 encoders.py read ride; python3 encoders.py show
for c in foodmarket ride bunny1; do python3 encoders.py noise $c 0 0.25 0.5 0.65 0.75 0.85 1; done
python3 encoders.py commands            # the ffmpeg commands in full
```

One of them:

```sh
ffmpeg -stream_loop 1 -f rawvideo -pix_fmt yuv420p -s 1920x1080 -r 60 -i ride.yuv -frames:v 600 -c:v libsvtav1 -preset 8 -crf 48 -g 120 -color_range tv -colorspace bt709 out.mp4
```

Raw data: [encoders-mac-runs.jsonl](encoders-mac-runs.jsonl).

## What went wrong

- The first speeds were taken while other work ran (load up to 38) and are not used; only their VMAF and sizes are.
- **All VMAF and PSNR values of the first version were wrong.** One side of each comparison was raw video without colour tags, the other a file tagged BT.709. ffmpeg then converts one of them from BT.601 to BT.709 without a message. The noise filter lost up to 4.7 dB that way, which turned the decision around; the VMAF of the encoders was off by up to 2.3 points, less for AV1 than for the others, and the decision stayed. Everything was measured again: both sides now get the same tags, and the scripts stop if ffmpeg puts in a colour conversion. Speeds and file sizes were not affected. The old values are in the raw data, marked `wrong-colours`.
- The first pictures of the noise filters next to each other showed different frames, because their time units differed. The scores were not affected by that.
- The three runs of SVT-AV1 preset 6 on `driving` differ by 12 % (65, 66 and 58 frames/s). Four more runs gave 64.4 to 65.4; the table shows the first three. The other sets differ by at most 9 % from first to last run.

## What is not known

- Speed over minutes instead of seconds. The Mac has no fan, and the software encoders use all cores.
- 4K, 10 bit, film grain, screen recordings. Three clips are few, and two of them were toned down from HDR.
- How viewers judge the files. VMAF was made for H.264 and tends to favour some encoders.
- Hardware encoding of AV1 on later chips.
- Noise from real cameras, which differs from the artificial noise used here, above all after compression.
