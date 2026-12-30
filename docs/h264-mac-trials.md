# Earlier H.264 trials on Apple M4

See the [final comparison](h264-mac.md) for the release that uses the same arithmetic-decoding method for byte and packed contexts. This page retains the earlier results from `4af15ad`. The extra tests landed in `cd885ad` and used the same decoder code as these measurements.

28 December 2026. Whole-program software decoding to planar 8-bit 4:2:0. The [Linux decoder results](h264.md) used different inputs, processors, thread settings and output storage. This comparison measures the change on one Mac.

## Four decoder threads

Median time saved across the nine clips was **12.3%** against the PR and **10.8%** against the first patch. The new build finished ahead of FFmpeg on 9 of 9 clips.

| Clip | PR (ms) | First patch (ms) | New (ms) | FFmpeg (ms) | Saved vs PR | Saved vs first |
|---|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 366.4 | 360.1 | 319.3 | 395.4 | 12.9% | 11.3% |
| Camera 4K | 832.4 | 818.6 | 730.1 | 929.0 | 12.3% | 10.8% |
| Editor | 76.8 | 74.6 | 60.3 | 108.3 | 21.5% | 19.2% |
| Still | 103.3 | 101.5 | 86.3 | 145.6 | 16.5% | 15.0% |
| Camera CRF 24 | 201.3 | 198.7 | 180.5 | 214.9 | 10.3% | 9.1% |
| Fractal | 219.0 | 214.1 | 193.8 | 232.1 | 11.5% | 9.5% |
| CAVLC | 110.2 | 109.5 | 109.2 | 121.8 | 0.9% | 0.3% |
| Gradient | 97.3 | 97.1 | 87.0 | 107.7 | 10.6% | 10.4% |
| Test pattern | 122.2 | 119.0 | 99.0 | 146.6 | 18.9% | 16.8% |

Across the eight CABAC clips, the new release finished ahead of the first patch in all 64 paired runs. On CAVLC, each release won four runs. The 0.3% difference on that clip is within the variation between runs.

## One decoder thread

Median time saved across the nine clips was **12.9%** against the PR and **10.6%** against the first patch. The new build finished ahead of FFmpeg on 6 of 9 clips.

| Clip | PR (ms) | First patch (ms) | New (ms) | FFmpeg (ms) | Saved vs PR | Saved vs first |
|---|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 1054.1 | 1026.9 | 918.5 | 987.8 | 12.9% | 10.6% |
| Camera 4K | 2581.9 | 2520.8 | 2241.9 | 2275.2 | 13.2% | 11.1% |
| Editor | 188.9 | 185.6 | 143.0 | 172.4 | 24.3% | 22.9% |
| Still | 228.3 | 226.0 | 180.3 | 227.9 | 21.0% | 20.2% |
| Camera CRF 24 | 500.5 | 493.4 | 460.9 | 453.3 | 7.9% | 6.6% |
| Fractal | 544.8 | 530.9 | 479.2 | 507.3 | 12.0% | 9.7% |
| CAVLC | 343.5 | 343.7 | 344.2 | 304.7 | -0.2% | -0.2% |
| Gradient | 290.0 | 288.9 | 266.8 | 243.4 | 8.0% | 7.7% |
| Test pattern | 407.2 | 392.5 | 326.2 | 383.7 | 19.9% | 16.9% |

The new release finished ahead of the first patch in 65 of 72 paired runs. FFmpeg remained faster on the single-thread CAVLC, gradient and CRF 24 camera cases.

## What changed

- CABAC stores the four possible ranges and both transitions in one 64-bit word per context, computed from the standard tables at compile time. Each transition carries the decoded bit. Both candidate ranges are normalized before selection. The buffer refills five bytes at a time. The context array grows by 3.5 KiB per worker.
- For a stationary 16×16 block with default weights, copy or average the two parts of the block directly from reference bands. Other blocks still use the interpolation path. We check the actual reference before using the default weight. An implicit weight of 32 gives the ordinary rounded mean.
- Skip motion prediction can finish early when neighbours determine its result. When 4×4 blocks within an 8×8 partition share motion, save that motion once for all four blocks.

## Method

MacBook Air, Apple M4 (four performance and six efficiency cores), 16 GB, macOS 27.3.1. Blood 0.0.25 with `--release`, FFmpeg 9.0.2. Thread counts are explicit decoder settings. Neither process was pinned to a subset of cores. The first run started on battery power.

The baseline uses the 23 Blood files from the pre-release decoder (revision `0c397b5`), checked byte for byte, with the local MP4 package from `1b5b086`. The MP4 write path differed upstream. All three builds use the same dependency. Local revisions are `0cf1419` (baseline), `88f6181` (first CABAC patch) and `4af15ad` (new build and benchmark). No hardware acceleration is enabled.

[Raw times and checksums](../libs/h264/results/mac-arm64.jsonl) use `before`, `previous`, `after` and `ffmpeg` in that order. For every clip and thread setting, the [harness](../libs/h264/tools/bench_local.py) checks SHA-256 and byte count on the full raw output from each program, then runs one warm-up and eight timed decodes to `/dev/null`. Each program occupies each position twice. Timings include process startup, demux, decoding and packing for output. They exclude storage throughput. Values are the median elapsed milliseconds. Time saved is 100 × (1 − new time / reference time). Negative values indicate slower runs. All clips are synthetic. Short clips can favour tools with lower startup cost.

## Accuracy

All 19 decoder tests passed in development, release, AddressSanitizer and UndefinedBehaviorSanitizer builds. The new tests cover both sides of every CABAC split across 128 states and 255 normalized ranges, five-byte refills, explicit luma and chroma offsets, implicit weights and cropped spatial B skips across band boundaries. The [x264 generator](../libs/h264/tools/make_clips.py) produced 94 streams. Their 5,418 frames matched FFmpeg at 1, 4 and 8 threads. A 25-second smoke run of the existing damage harness exercised 9,438 mutated inputs without a crash, timeout or reported disagreement between thread counts. The five [stress streams](../libs/h264/tools/make_hostile.py) had the same output size and SHA-256 across the baseline, first patch, new release and profiled build at one and eight threads. This is a subset of the validation described in the Linux report.

## Optional compiler settings

On the same source, full link-time optimization (LTO) with a training profile saved another **6.5%** at four threads and **4.0%** at one thread, taking the median across clips. This was a separate comparison on AC power. System load changed during testing. Both the decoder and FFmpeg took longer on some of the four-thread runs, particularly CAVLC and Camera CRF 24. Compare times within each row. The earlier table measures code changes with the same compiler settings throughout.

The [profiled build script](../libs/h264/tools/build_profiled.sh) collects profiles with full LTO enabled, using eight generated x264 clips and one decoder thread. The nine timing inputs are separate files. The compiler reported no stale functions and 612 unprofiled live functions. Results depend on the training inputs. For example, on the four-thread 4K clip, LTO alone had a lower median than LTO with the profile. All 94 x264 streams also matched FFmpeg at one, four and eight threads with the profiled build.

In the [build measurements](../libs/h264/results/mac-builds.jsonl), `before` is the new standard release, `previous` enables full LTO, and `after` adds the profile. All durations are median milliseconds over eight runs. The last column compares the profiled build to the standard release.

| Clip | Threads | Release | Full LTO | LTO + profile | FFmpeg | Saved |
|---|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 4 | 321.8 | 313.4 | 303.8 | 399.8 | 5.6% |
| Camera 4K | 4 | 828.7 | 782.6 | 804.4 | 1064.0 | 2.9% |
| Editor | 4 | 108.2 | 112.8 | 107.4 | 191.2 | 0.8% |
| Still | 4 | 176.9 | 163.0 | 161.0 | 322.7 | 9.0% |
| Camera CRF 24 | 4 | 450.6 | 433.5 | 421.4 | 556.6 | 6.5% |
| Fractal | 4 | 441.9 | 415.1 | 406.5 | 568.6 | 8.0% |
| CAVLC | 4 | 214.8 | 207.7 | 199.6 | 234.8 | 7.1% |
| Gradient | 4 | 170.7 | 164.8 | 157.0 | 211.5 | 8.0% |
| Test pattern | 4 | 147.0 | 147.7 | 147.0 | 233.7 | 0.0% |
| Camera 1080p | 1 | 924.3 | 897.3 | 887.5 | 985.2 | 4.0% |
| Camera 4K | 1 | 2414.7 | 2363.2 | 2337.5 | 2411.5 | 3.2% |
| Editor | 1 | 171.8 | 168.5 | 166.9 | 207.5 | 2.8% |
| Still | 1 | 182.4 | 174.2 | 167.2 | 230.2 | 8.3% |
| Camera CRF 24 | 1 | 527.3 | 553.4 | 493.8 | 512.1 | 6.4% |
| Fractal | 1 | 515.9 | 531.8 | 502.9 | 557.8 | 2.5% |
| CAVLC | 1 | 416.8 | 409.2 | 385.8 | 354.8 | 7.4% |
| Gradient | 1 | 509.7 | 432.6 | 453.3 | 343.4 | 11.1% |
| Test pattern | 1 | 403.9 | 380.5 | 395.8 | 426.9 | 2.0% |

The [CAVLC repeat](../libs/h264/results/mac-cavlc-repeat.jsonl) used 12 runs per program. At four threads the release and profiled medians were 176.6 and 165.6 ms, saving 6.2%. At one thread they were 378.2 and 364.4 ms, saving 3.6%. The repeat is separate from the nine-clip results.

### Eight decoder threads

The Linux report used eight threads on a four-processor VM. This [eight-thread check](../libs/h264/results/mac-8.jsonl) ran on the same ten-core Mac as the other measurements. Here `before` is the first patch, `previous` is the new release and `after` is the profiled build. Durations are median milliseconds.

| Clip | First patch | New release | LTO + profile | FFmpeg | Saved vs first |
|---|---:|---:|---:|---:|---:|
| Camera 1080p | 391.2 | 356.1 | 329.1 | 492.6 | 15.9% |
| Camera 4K | 1060.4 | 922.0 | 845.5 | 1302.7 | 20.3% |

## Repeat

Use Blood 0.0.25 to build each revision in its own checkout with `blood build --release h264.cli.main -o /path/to/binary`. The input generator uses the repository's [GIF test sources](../libs/gif/bench/media.sh) with Menlo on macOS. FFmpeg versions, fonts and encoder threading can change the compressed bytes. The primary comparison always uses the same files on every side.

```bash
mkdir -p source media
sed 's|^FONT=.*|FONT=/System/Library/Fonts/Menlo.ttc|' libs/gif/bench/media.sh > source/media-mac.sh
bash source/media-mac.sh "$PWD/source"
ffmpeg -v error -i source/camera.mp4 -frames:v 120 -vf scale=1920:1080 -c:v libx264 -preset veryfast -crf 19 hd14.mp4
ffmpeg -v error -i source/camera.mp4 -frames:v 90 -c:v copy uhd14.mp4
for name in screen fractal gradient still; do
  ffmpeg -v error -i source/$name.mp4 -frames:v 120 -an -vf scale=1920:1080 -c:v libx264 -preset medium -crf 22 media/$name.mp4
done
ffmpeg -v error -i source/camera.mp4 -an -frames:v 120 -vf scale=1920:1080 -c:v libx264 -preset medium -crf 24 media/pan.mp4
ffmpeg -v error -i source/camera.mp4 -an -frames:v 120 -vf scale=1920:1080 -c:v libx264 -preset veryfast -crf 23 -profile:v baseline media/cavlc.mp4
ffmpeg -v error -f lavfi -i testsrc2=s=1920x1080:r=30 -vframes 120 -c:v libx264 -preset medium -crf 20 media/pattern.mp4
python3 -I libs/h264/tools/bench_local.py ./original ./new hd14.mp4 uhd14.mp4 \
    media/{screen,still,pan,fractal,cavlc,gradient,pattern}.mp4 \
    --previous ./first --runs 8 --threads 4 1 > results.jsonl
```

For the optional comparison, build the same decoder with full LTO, then use the script introduced in `478f374`. The script needs a compatible `llvm-profdata`. It uses Xcode's version on macOS and accepts an override via `LLVM_PROFDATA`. Use the PR's linked `make_clips.py` to populate `verify/`.

```bash
blood build --release --lto full h264.cli.main -o ./full
libs/h264/tools/build_profiled.sh ./trained \
    verify/{size-1920x1080,size-3840x2160,cavlc-8x8,profile-baseline-crf8,tune-stillimage,direct-auto,weightp-2,intra-only}.mp4
python3 -I libs/h264/tools/bench_local.py ./new ./trained hd14.mp4 uhd14.mp4 \
    media/{cavlc,screen,pan,fractal,still,gradient,pattern}.mp4 \
    --previous ./full --runs 8 --threads 4 1 > builds.jsonl
python3 -I libs/h264/tools/bench_local.py ./new ./trained media/cavlc.mp4 \
    --previous ./full --runs 12 --threads 4 1 > cavlc-repeat.jsonl
python3 -I libs/h264/tools/bench_local.py ./first ./trained hd14.mp4 uhd14.mp4 \
    --previous ./new --runs 8 --threads 8 > eight.jsonl
```
