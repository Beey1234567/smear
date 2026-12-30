# smear against ffmpeg on an M4 Mac

## Answer

1. By the limits fixed before the work, the GPU library is **not worth it on the Mac**: jobs 2, 3 and 4 reach 1.08, 1.09 and 1.11 times the best ffmpeg command; below 1.2 means stop.
2. Job 1 (plain scale) passes: 1.08 times the best ffmpeg command, needed was 1.0.
3. The reason is the hardware H.264 encoder. Alone it needs about 7.9 s for these 1800 frames; smear needs 8.1 s for every job. No program that uses this encoder at this size can be much faster.
4. So even a perfect GPU library could reach only about 1.1 here. The kernels take 1.2 to 2.6 ms of GPU time per frame; the encoder takes 4.4 ms.
5. The output is right: all kernels are within 1 step of 8 bit of the CPU reference (at least 75 dB), and frames, duration and audio packets match the source.
6. Quality at the same bitrate equals the best ffmpeg command: VMAF 95.3 against 95.2 in job 1.
7. What does improve is the load: 3 s of CPU time in the process instead of 22 to 58 s, and 140 to 213 MiB of memory instead of 287 to 442 MiB.
8. Against ffmpeg with libx264 it is 2.6 to 3.6 times as fast, but the files are twice as large. This is information, not a verdict.
9. The best ffmpeg command for H.264 input is not the obvious one: decoding in software took 8.8 s, everything on VideoToolbox 16.4 s.
10. The npm package blood-use-gpu has nothing for video. With the copy included, its GPU functions lose to its own C code on all cores in all six cases compared.

## Results

Source: 3840x2160, 30 frames/s, 60 s, AAC audio. Output: 1920x1080 H.264. Median of 7 runs, range in brackets.
A is ffmpeg in software with libx264 medium crf 23. B is the best ffmpeg command found for this Mac.

| Job | Program | Wall time, s | Speed of smear against it | CPU time, s: process / whole machine | Peak memory, MiB | File, MB | VMAF | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1. H.264 to 1080p | smear | 8.12 (8.10-8.13) | | 3.2 / 14.7 | 140 | 60.7 | 95.3 | **pass** (limit 1.0) |
| | B | 8.80 (8.77-8.81) | 1.08 | 57.5 / 64.1 | 441 | 60.6 | 95.2 | |
| | A | 21.83 (21.66-22.18) | 2.69 | 196.5 / 210.4 | 1054 | 29.8 | 92.6 | |
| 2. Job 1 with logo and text | smear | 8.14 (8.14-8.15) | | 3.2 / 15.4 | 180 | 61.0 | 95.2 | **stop** (below 1.2) |
| | B | 8.80 (8.75-8.84) | 1.08 | 57.8 / 64.8 | 442 | 60.9 | 95.5 | |
| | A | 21.42 (21.39-21.57) | 2.63 | 194.8 / 209.4 | 1055 | 29.7 | 93.1 | |
| 3. HDR HEVC to SDR 1080p | smear | 8.07 (8.05-8.07) | | 2.9 / 13.6 | 180 | 61.1 | 95.5 | **stop** (below 1.2) |
| | B | 8.75 (8.68-10.23) | 1.09 | 21.9 / 30.7 | 287 | 61.2 | 94.9 | |
| | A | 29.30 (29.13-29.55) | 3.63 | 263.8 / 284.4 | 1337 | 28.4 | 94.1 | |
| 4. Jobs 2 and 3 together | smear | 8.09 (8.08-8.10) | | 3.0 / 14.5 | 213 | 61.0 | 95.4 | **stop** (below 1.2) |
| | B | 8.98 (8.92-9.08) | 1.11 | 22.9 / 32.0 | 319 | 61.2 | 94.8 | |
| | A | 29.39 (29.23-29.86) | 3.63 | 264.8 / 284.7 | 1342 | 28.7 | 94.2 | |

VMAF in job 1 compares with ffmpeg's bicubic scale of the source. With a Lanczos reference it is 94.9 for smear, 94.6 for B and 92.1 for A.
In jobs 2 to 4 every program draws text and maps tones in its own way, so there is no common reference. Each output is compared
with a nearly lossless output of the same program. Those numbers show encoding loss only, not which tone mapping looks better.

Raw data of all runs: [benchmark-mac-runs.jsonl](benchmark-mac-runs.jsonl).

## Correctness

- Kernels against the CPU reference, full 4K frames: at most 1 step of 8 bit everywhere. PSNR luma/chroma: scale 77.2/77.1 dB, with overlay 76.8/76.9, HDR 82.1/81.4, HDR with overlay 80.4/80.0. Small frames: 75.7 to 82.7 dB. All 15 tests pass.
- All four smear outputs: 1800 frames, 60.000 s, the same 2814 audio packets and the same time stamps as the source, BT.709 tags, no decode errors.
- B has the right frames and audio; its time stamps differ from the source by fractions of a millisecond (0.033398 s instead of 0.033333 s for one frame) because ffmpeg uses a coarser time base.
- Job 2 against a common reference, without the area of logo and text: smear 95.2, B 95.1, A 92.2.
- 14 kinds of bad input or options (missing, cut off, damaged, wrong codec, wrong size, unwritable output and others) give a message and exit status 1, and leave no new output file.

## GPU time per frame

Kernels alone, 4K to 1080p, median of 200 frames, middle of three runs, in ms. The steps are timed separately and need not add up to the chain.

```text
                    whole chain   across   down (luma)   chroma
scale                     1.196    0.828         0.293    0.075
scale+overlay             1.247    0.823         0.330    0.093
scale+HDR                 2.584    0.951         1.519    0.093
scale+HDR+overlay         2.603    0.952         1.530    0.107
```

## Method

- Machine: MacBook Air (Mac16,12), M4 with 4 fast and 6 efficient cores, 8 GPU cores, 16 GB, no fan; macOS 27.3.1.
- Programs: Blood 0.0.25; ffmpeg 9.0.2 built from source with zimg 3.0.6, x264, freetype, harfbuzz and OpenCL, because the installed Homebrew build lacks `zscale` and `drawtext`. For the job 1 candidates both builds were within 2 %.
- Per job: 1 warm-up round, then 7 rounds. Every round runs smear, A and B in changing order.
- Before each run the script waits until the load average is 3 or lower. Mains power. `pmset -g therm` showed no warning before or after any run.
- The sets have 29 minutes of run time, including the repeated one, and 82 minutes of waiting between runs. Trials to find B came on top and were not added up.
- Encoder in smear and B: VideoToolbox H.264 High, 8 Mbit/s average, key frame at least every 60 frames, B-frames on.
- Process CPU time leaves out Apple's decoder and encoder services; the whole machine figure includes them and everything else that ran.
- Peak memory is the `phys_footprint` maximum of the process.
- Media are generated: moving test patterns, gradients and noise. H.264 at 43.5 Mbit/s; HEVC Main 10 PQ BT.2020 at 46.4 Mbit/s with MaxCLL 1000.

## How B was found

Seconds for the whole job, from single or few trial runs. Commands with a "*" were used as B.

```text
Job 1  software decode, scale *                                     8.8
       the same, fast_bilinear                                      8.8
       software decode, upload, scale_vt                            9.4
       VideoToolbox decode, scale_vt (all on the GPU)              16.4
       two halves in parallel, software decode                      8.5   (one run)
       two halves in parallel, all on VideoToolbox                 11.8 - 12.0
Job 2  software decode, scale, overlay, drawtext *                  8.9
       the same, logo and text drawn once                           9.2
       upload, scale_vt, download, overlay                         10.7
       VideoToolbox decode, scale_vt, download, overlay            16.6
       overlay_opencl                                              18.5
Job 3  VideoToolbox decode, scale_vt to BT.709 light, matrix in
       swscale *                                                    8.6 - 9.6
       scale_vt for everything, right colours                      18   - 21
       zscale and tonemap                                          16.1
       tonemap_opencl                                              28.2
Job 4  as job 3, logo and text drawn once *                         8.9
       as job 3, logo and text drawn on every frame                21   - 26
```

- Halves in parallel are a different kind of command (two inputs, then joining), so they are not B. With 8.5 s instead of 8.8 s the verdict for job 1 would stay the same (1.05).
- The decoder explains job 1: ffmpeg decodes this H.264 file at 4K in 16.3 s with VideoToolbox and in 7.3 s in software. HEVC takes 7.7 s with VideoToolbox.
- `scale_vt` really converts HDR to SDR, in pixels and tags. Highlights look clipped rather than rolled off.

## Commands

Build as in the [README](../README.md), then on the Mac, from the repository copy in `~/smear/src`:

```sh
for i in 0 1 2 3 4 5; do zsh scripts/make-media.sh sdr $i; zsh scripts/make-media.sh hdr $i; done
zsh scripts/make-media.sh join
for job in 1 2 3 4; do for r in 0 1 2 3 4 5 6 7; do python3 scripts/bench.py round $job $r; done; done
python3 scripts/bench.py show
zsh scripts/verify.sh files
python3 scripts/bench.py references
for job in 1 2 3 4; do zsh scripts/verify.sh vmaf $job; done
build/smear kernels
blood test --release --show-output
zsh scripts/use-gpu-bench.sh
```

The measured commands, as printed by `python3 scripts/bench.py commands`:

```sh
# job 1, ours
~/smear/src/build/smear -q -y --size 1920x1080 ~/smear/media/sdr.mp4 out.mp4
# job 1, A
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/sdr.mp4 -vf scale=1920:1080 -c:v libx264 -preset medium -crf 23 -c:a copy out.mp4
# job 1, B
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/sdr.mp4 -vf scale=1920:1080,format=nv12 -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
# job 2, ours
~/smear/src/build/smear -q -y --size 1920x1080 --logo ~/smear/media/logo.png --text 'smear benchmark' ~/smear/media/sdr.mp4 out.mp4
# job 2, A
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/sdr.mp4 -i ~/smear/media/logo.png -filter_complex '[0:v]scale=1920:1080[v];[v][1:v]overlay=40:40,drawtext=fontfile=/System/Library/Fonts/Helvetica.ttc:text='"'"'smear benchmark'"'"':fontsize=48:fontcolor=white:x=40:y=h-th-40' -c:v libx264 -preset medium -crf 23 -c:a copy out.mp4
# job 2, B
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/sdr.mp4 -i ~/smear/media/logo.png -filter_complex '[0:v]scale=1920:1080[v];[v][1:v]overlay=40:40,drawtext=fontfile=/System/Library/Fonts/Helvetica.ttc:text='"'"'smear benchmark'"'"':fontsize=48:fontcolor=white:x=40:y=h-th-40,format=nv12' -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
# job 3, ours
~/smear/src/build/smear -q -y --size 1920x1080 --sdr ~/smear/media/hdr.mp4 out.mp4
# job 3, A
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/hdr.mp4 -vf zscale=w=1920:h=1080:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p -c:v libx264 -preset medium -crf 23 -c:a copy out.mp4
# job 3, B
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld -i ~/smear/media/hdr.mp4 -vf scale_vt=1920:1080:color_matrix=bt2020nc:color_primaries=bt709:color_transfer=bt709,hwdownload,format=p010le,scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=nv12,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709 -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
# job 4, ours
~/smear/src/build/smear -q -y --size 1920x1080 --sdr --logo ~/smear/media/logo.png --text 'smear benchmark' ~/smear/media/hdr.mp4 out.mp4
# job 4, A
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -i ~/smear/media/hdr.mp4 -i ~/smear/media/logo.png -filter_complex '[0:v]zscale=w=1920:h=1080:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p[v];[v][1:v]overlay=40:40,drawtext=fontfile=/System/Library/Fonts/Helvetica.ttc:text='"'"'smear benchmark'"'"':fontsize=48:fontcolor=white:x=40:y=h-th-40' -c:v libx264 -preset medium -crf 23 -c:a copy out.mp4
# job 4, B
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld -i ~/smear/media/hdr.mp4 -i ~/smear/media/logo.png -filter_complex 'color=c=black@0:s=1920x1080,format=rgba,trim=end_frame=1[bg];[1:v]format=rgba[lg];[bg][lg]overlay=40:40:format=rgb,drawtext=fontfile=/System/Library/Fonts/Helvetica.ttc:text='"'"'smear benchmark'"'"':fontsize=48:fontcolor=white:x=40:y=h-th-40[o];[0:v]scale_vt=1920:1080:color_matrix=bt2020nc:color_primaries=bt709:color_transfer=bt709,hwdownload,format=p010le,scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709[v];[v][o]overlay=eof_action=repeat,format=nv12' -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
```

## blood-use-gpu 0.3.0 as it is

Its functions count or sum things in text and tables: JSON objects, JSON select and sum, TSV sum, a fixed log pattern, float parsing,
BLAKE3 and a column filter. There is no image, pixel format or texture function, so nothing in it is usable for video.

What really ran on the GPU: all seven kernels, through Metal (backend 1). The package also builds and runs from a Blood 0.0.25 program.
Its own two benchmarks do not touch the GPU: `bench` measures a WebAssembly memory allocator in Node, `v2` measures JavaScript.
The GPU figures they print next to that are constants in the source, measured by its author on an M5 Pro.

Own measurement, median of 9 calls, in ms. "Copy" is ordinary memory, which the package copies on each call.
"No copy" needs memory that starts on a page boundary and fills whole pages. The CPU rival is the package's own C fallback, cut into one part per core.

```text
                         GPU, copy   GPU, no copy   CPU, 1 thread   CPU, all cores   same result
JSON objects,  73 MB         11.65           7.76           28.75             4.46   yes
JSON select,   73 MB          9.58           5.58           39.66             7.85   yes
TSV sum,      162 MB         16.04           6.51           78.68            13.47   yes
log pattern,  500 MB         59.01          30.46          288.76            50.39   yes
floats,       227 MB         68.97          56.36          350.18            58.58   yes
floats, 12 decimals, 16 MB    4.93           3.99           17.86             3.97   NO
BLAKE3,        41 MB          8.08           4.12           34.63     not measured   yes
column filter, 41 MB          4.75           1.09            7.04             1.49   yes
```

- With the copy, all cores of the CPU win in all six cases with a right result and a rival on all cores. Without the copy, the GPU is 1.4 to 2.1 times as fast in four of them, equal for floats, and slower for JSON objects.
- Start-up is not in the table: 15 to 20 ms per process for compiling the kernels, 216 ms the very first time. That is more than most of these calls take.
- Floats with 12 decimals give a wrong result without an error. Failed GPU calls return 0, which looks like a result.
- Its loader for files (`MTLIO`) took 24 ms for 256 MB, plain `fread` 14 ms. The file was cached by the system; reading from a cold disk was not measured.
- The claimed 4.6 to 40 times cannot be confirmed here. The rivals in its table are other Blood programs, partly on one thread, and are not in the package. The sort, zlib and image rows have no code in the package at all.

## What went wrong

- The first set of job 3 was thrown away and repeated: B took 8.8 s in some runs and 10.6 to 10.8 s in others, 20 % between the first and last run. The repeated set drifted 3.6 % but still has one run of 10.23 s. The cause is unknown. The discarded runs are marked in the raw data; that set alone gave a ratio of 1.11.
- The first B for jobs 3 and 4 was fast but wrong: it delivered BT.2020 colour coefficients. It was replaced before the measurement.
- The first HDR kernel missed the limit (2 steps off in dark areas), because 16 bit intermediate values are too coarse before the gamma curve. The colour path now uses 32 bit floats.
- The first check of job 2 gave smear 93.3 and B 95.4, because the reference had ffmpeg's letter shapes in it. This is why jobs 2 to 4 use their own references.
- The first run of the float rival on all cores was slower than one thread, because `strtod` on macOS takes a lock. The table uses `strtod_l` instead, which is fair to the CPU.

## What is not known

- Why some light ffmpeg commands are so slow here. Their clock rate looks like that of the efficient cores (about 1.9 GHz against 3.4 GHz); a direct check needs administrator rights and was not made.
- Other output sizes, HEVC output, several jobs at once, other Macs. A Mac with more than one encoder engine would move the limit named above, and the result could differ.
- Real camera material. Generated patterns with noise are harder to encode than most films, and their colours in HDR lie far outside BT.709.
- Whether viewers prefer this tone mapping to that of ffmpeg; nobody compared them.
- Energy use. Lower CPU time suggests less, but it was not measured.
- The signature of the ffmpeg source archive was not checked.
