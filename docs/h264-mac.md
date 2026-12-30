# H.264 decoding on Apple M4

28 December 2026. The final comparison ran the baseline decoder, the first CABAC patch, the new decoder, a profile-guided build of the same decoder and FFmpeg in a single rotation. All five programs produced identical raw pictures.

Times are **median milliseconds** over ten decodes. The last three columns show time saved. A negative percentage means a slower run. All clips are synthetic. The [Linux measurements from the PR](h264.md) used different inputs, hardware and storage. These results only describe this Mac.

## Four decoder threads

The new release saved **15.5%** against the PR and **12.5%** against the first patch. It beat the first patch in 86 of 90 paired decodes. The optional profiled build saved another **6.0%** against the new release. Each percentage is the median of the nine per-clip reductions. The new release finished ahead of FFmpeg on all nine clips.

| Clip | PR | First patch | New | Profiled | FFmpeg | New vs PR | New vs first | Profiled vs first |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 368.7 | 356.2 | 311.5 | 300.8 | 394.2 | 15.5% | 12.5% | 15.5% |
| Camera 4K | 802.3 | 791.3 | 705.8 | 663.1 | 897.5 | 12.0% | 10.8% | 16.2% |
| Editor | 76.9 | 75.3 | 60.7 | 57.6 | 110.1 | 21.1% | 19.5% | 23.6% |
| Still | 102.8 | 100.7 | 85.5 | 79.2 | 143.3 | 16.8% | 15.1% | 21.4% |
| Camera CRF 24 | 212.7 | 210.2 | 191.1 | 184.3 | 227.4 | 10.1% | 9.1% | 12.3% |
| Fractal | 247.7 | 244.7 | 209.2 | 195.8 | 264.4 | 15.5% | 14.5% | 20.0% |
| CAVLC | 109.7 | 110.8 | 109.3 | 100.8 | 128.6 | 0.4% | 1.4% | 9.0% |
| Gradient | 97.6 | 97.3 | 88.0 | 81.1 | 106.6 | 9.9% | 9.5% | 16.6% |
| Test pattern | 122.6 | 119.0 | 99.3 | 94.5 | 143.7 | 19.0% | 16.6% | 20.6% |

Against the original PR, the profiled build saved **18.4%** across clips. The new release beat the first patch on every paired camera decode at 1080p and 4K. On the CAVLC stream, the code-only difference was small and the new release won seven of ten runs.

## One decoder thread

The new release saved **13.0%** against the PR and **10.5%** against the first patch. It beat the first patch in 81 of 90 paired decodes. The optional profiled build saved another **5.4%** against the new release. Each percentage is the median of the nine per-clip reductions. The new release finished ahead of FFmpeg on six of the nine clips.

| Clip | PR | First patch | New | Profiled | FFmpeg | New vs PR | New vs first | Profiled vs first |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 1053.6 | 1022.0 | 914.7 | 881.1 | 984.2 | 13.2% | 10.5% | 13.8% |
| Camera 4K | 2583.4 | 2536.7 | 2251.5 | 2130.8 | 2297.3 | 12.8% | 11.2% | 16.0% |
| Editor | 207.3 | 202.4 | 151.4 | 144.0 | 178.8 | 27.0% | 25.2% | 28.9% |
| Still | 225.6 | 224.2 | 177.1 | 164.1 | 227.0 | 21.5% | 21.0% | 26.8% |
| Camera CRF 24 | 528.0 | 515.1 | 479.7 | 452.4 | 465.4 | 9.1% | 6.9% | 12.2% |
| Fractal | 536.4 | 520.6 | 466.5 | 441.5 | 499.0 | 13.0% | 10.4% | 15.2% |
| CAVLC | 364.4 | 363.9 | 359.6 | 332.6 | 330.3 | 1.3% | 1.2% | 8.6% |
| Gradient | 289.1 | 287.3 | 266.5 | 246.3 | 244.1 | 7.8% | 7.2% | 14.3% |
| Test pattern | 406.9 | 393.1 | 326.3 | 314.4 | 383.6 | 19.8% | 17.0% | 20.0% |

With one thread, the profiled build saved **17.5%** against the PR. FFmpeg was still quicker on CAVLC and the gradient clip. The CAVLC result for the new release versus the first patch split five wins each.

## Eight decoder threads

The PR used eight threads on four processors. These two cases use eight threads on the same ten-core Mac as the rest of this comparison.

| Clip | PR | First patch | New | Profiled | FFmpeg | New vs PR | New vs first | Profiled vs first |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Camera 1080p | 210.2 | 204.3 | 188.0 | 179.0 | 258.8 | 10.6% | 8.0% | 12.4% |
| Camera 4K | 565.4 | 550.4 | 495.8 | 466.4 | 731.5 | 12.3% | 9.9% | 15.3% |

## What changed

- The first patch simplifies CABAC range selection. The new decoder stores four possible ranges and two transitions together in each context. It normalizes both ranges before selection and refills five bytes at once. Each worker needs 3.5 KiB more context storage. The same `Arith.bin` method still accepts byte contexts.
- For a stationary 16×16 block with default weights, the decoder copies or averages pixels directly from the reference bands. It checks weights for the actual reference indices. It skips redundant motion calculations when the neighbouring blocks already determine the result.
- The optional [profiled build](../libs/h264/tools/build_profiled.sh) uses full link-time optimization for both training and compilation. Its eight generated training files are separate from the timing inputs. Blood reported no stale functions and 612 live functions without a profile. The speedup depends on the training material.

## Method and limits

MacBook Air with an Apple M4, four performance and six efficiency cores, 16 GB, macOS 27.3.1. Blood 0.0.25 with `--release`, FFmpeg 9.0.2, software decoding, no CPU affinity. The Mac was plugged in and shared with other applications. Thread counts are decoder settings. The camera clips have 120 frames at 1920×1080 and 90 at 3840×2160. The other seven clips have 120 frames at 1920×1080.

The [raw measurements](../libs/h264/results/mac-final.jsonl) include the input hash, output hash and byte count, elapsed seconds, CPU seconds and medians. The [benchmark](../libs/h264/tools/bench_local.py) checks all output bytes against FFmpeg via SHA-256 before timing each case. After one warm-up per program, each program occupies each position twice, once in each direction. Each timed command includes startup, demuxing, software decoding and planar 8-bit 4:2:0 output to `/dev/null`. Storage throughput is excluded. Startup can affect the comparison on these short clips.

| Raw key | Build |
|---|---|
| `before` | Baseline decoder, all 23 Blood files matched the pre-release decoder (revision `0c397b5`) byte for byte. The local baseline is `0cf1419`. |
| `previous` | First CABAC patch at `88f6181` |
| `after` | New release at `282759f` with the benchmark at `9f4ccf9` |
| `profiled` | Same source with full link-time optimization and profile-guided optimization |
| `ffmpeg` | FFmpeg with the same requested decoder thread count |

All four Blood builds use the same local MP4 package from `1b5b086`. Its write path differs from the upstream revision. For comparisons within each clip, time saved is 100 × (1 − candidate time / reference time). The [earlier runs](h264-mac-trials.md) used a separate packed-context method, measured full LTO on its own and include a repeated CAVLC check. Their raw times are kept separately because system load changed.

## Validation

- All 19 tests passed in development, release, AddressSanitizer and UndefinedBehaviorSanitizer builds. They include 65,280 CABAC decisions across both sides of every range split, the exact bits retained across refills, weighted P and B prediction and cropped band boundaries.
- The standard and profiled builds both matched FFmpeg on all 94 [x264 test files](../libs/h264/tools/make_clips.py), 5,418 frames at each of one, four and eight threads.
- All five [stress streams](../libs/h264/tools/make_hostile.py) produced the same byte counts and checksums for the baseline, the first patch and the new standard and profiled builds at one and eight threads.
- On the nine timing clips, key-frame-only output matched the two earlier builds and FFmpeg with both `-discard nokey` and `-skip_frame nokey` (11 key frames).
- The existing damage harness ran 20,000 mutations of ten generated streams, starting at input 100,000. The baseline and new release decoded 240,782 pictures each. Both reported a problem for 15,904 inputs. Both produced different pictures from the undamaged source without a message for 1,345 inputs. Neither run crashed, took over five seconds on an input or reported a disagreement on the one-versus-four-thread checks. A second pass logged the frame count, sample checksum and message per input. All 20,000 records matched the baseline.
- A separate client built and ran against the byte-array interface. `blood lint h264` still reports the two existing `silent_catch` warnings in `h264.cli.same_file`. Its findings match the first patch.
- This run covers a subset of the conformance and damage testing in the Linux report.

## Repeat

Build each release revision in its own checkout with `blood build --release h264.cli.main -o /path/to/binary`. Use the [input generation commands](h264-mac-trials.md#repeat) and the PR's linked `make_clips.py` to populate `verify/`. Use compatible `llvm-profdata` for the optional build. The script uses Xcode's version on macOS and accepts an override via `LLVM_PROFDATA`.

```bash
libs/h264/tools/build_profiled.sh ./trained \
    verify/{size-1920x1080,size-3840x2160,cavlc-8x8,profile-baseline-crf8,tune-stillimage,direct-auto,weightp-2,intra-only}.mp4
python3 -I libs/h264/tools/bench_local.py ./original ./new hd14.mp4 uhd14.mp4 \
    media/{cavlc,screen,pan,fractal,still,gradient,pattern}.mp4 \
    --previous ./first --profiled ./trained --runs 10 --threads 4 1 > final.jsonl
python3 -I libs/h264/tools/bench_local.py ./original ./new hd14.mp4 uhd14.mp4 \
    --previous ./first --profiled ./trained --runs 10 --threads 8 >> final.jsonl
```

To repeat the damage check with the same set of seed names, run this once per checkout after making the x264 clips.

```bash
mkdir -p damage-seeds
cp verify/annexb.h264 verify/{direct-spatial,preset-medium,profile-main-crf40,pyramid-normal,size-16x16,size-176x144,size-34x50,slices-2,weightp-1}.mp4 damage-seeds/
blood build --release h264.fuzz.main -o ./damage-check
./damage-check damage-seeds 100000 20000
```
