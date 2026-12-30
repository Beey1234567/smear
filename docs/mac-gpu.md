# Apple silicon video pipelines

This is a separate build for the Metal and VideoToolbox workflows. For the FFmpeg-compatible CLI on macOS, use [the main build](../README.md#build-from-source). Both build scripts write `build/smear`.

Common ffmpeg jobs on the GPU of an Apple silicon Mac, written in the
[Blood](https://github.com/anomalyco/blood) programming language: 30 to 60 frames
per second, slow motion, scale, logo and text, HDR to SDR. Video goes from the hardware decoder through our own Metal
kernels to the hardware H.264 encoder without leaving shared memory. Audio is
copied unchanged.

Whether this is worth it is answered with measurements. Scaling, overlay and HDR to SDR gain little:
[docs/benchmark-mac.md](benchmark-mac.md). Changing the frame rate gains a lot; the new frames are
made by Apple's converter, `smear` adds scene cuts, parallel work and the way from file to file:
[docs/frame-rate-mac.md](frame-rate-mac.md). Exporting while the Mac is busy with other work is
measured in [docs/busy-mac.md](busy-mac.md), the encoders of the Mac and Apple's noise filter in
[docs/encoders-mac.md](encoders-mac.md).

## Build

Needs Apple silicon, Xcode with the Metal toolchain
(`xcodebuild -downloadComponent MetalToolchain`), and Blood **0.0.25** (pinned in
`workspace.blood`). The kernels are compiled for macOS 15 and later; everything was
tested on macOS 27.3.1 only.

```sh
# Blood, in any folder, without an installer
curl -LO https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-macos-arm64.tar.gz
shasum -a 256 blood-0.0.25-macos-arm64.tar.gz
# d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566
mkdir -p tools && tar xzf blood-0.0.25-macos-arm64.tar.gz -C tools

export PATH="$PWD/tools:$PATH"
zsh scripts/build.sh          # makes build/smear
```

`build.sh` compiles `native/kernels.metal` into a header first. `blood build` and
`blood test` alone fail until that has happened once (`build.sh kernels` does only
that step).

## Run

```sh
build/smear --size 1920x1080 in.mp4 out.mp4
build/smear --size 1920x1080 --logo logo.png --text "Hello" in.mp4 out.mp4
build/smear --size 1920x1080 --sdr hdr.mp4 out.mp4
build/smear --fps 60 in.mp4 out.mp4                      # also 59.94, 120, 60000/1001
build/smear --slow 2 in.mp4 out.mp4                      # half speed, without the sound
build/smear --fps 60 --size 1920x1080 4k.mp4 out.mp4
build/smear cuts in.mp4      # frame and time of every hard cut
build/smear probe in.mp4
build/smear kernels          # GPU time of the kernels alone
build/smear --help           # all options
```

Input: H.264 or HEVC, 8 or 10 bit 4:2:0, in MP4 or MOV. Output: H.264 High, 8 bit
BT.709, in MP4 or MOV. The exit status is 0 on success and 1 with a message on
any error; a failed run leaves no output file.

`--fps` and `--slow` need macOS 15.4 or later; older systems get a message (not tried on one). They work
together with `--size` and `--sdr`, not with `--logo` and `--text`. At a hard cut a frame is
repeated instead of mixing two scenes. `--fps` copies the sound unchanged. A run needs about
1.5 GB of memory at 1080p and 2.9 GB at 4K, and the very first run at a new frame size can take several
seconds longer, while macOS prepares the converter.

## Test

```sh
blood test --release smear                    # everything of this tool
blood test --release --skip-tag slow smear    # without the 4K frames
```

`blood test --release` alone also runs the tests of the other tools. `scripts/check-fps.py` and
`scripts/check-colour.py` check whole files; they need ffmpeg in `~/smear/tools`.

Every kernel runs through the production path and is compared with a CPU
reference (`src/reference_tests.blood`) that is written in f64 from the formulas
and shares no tables or constants with the program. Limits: 1 step of 8 bit,
60 dB PSNR.

## What the kernels do

- **Scale**: Lanczos (three lobes, default) or bicubic (Keys, a = -0.5), one pass
  across and one down. For a smaller output the kernel widens by the same
  factor. Edges repeat. Chroma positions of input and output are respected
  (output is left-sited). Filtering happens on the coded values, not in linear light.
- **Colour**: BT.601, BT.709 and BT.2020 matrices. A file without a matrix tag is taken for BT.709 from
  1280 pixels of width or 720 lines up, and for BT.601 if it is smaller in both; 10 bit to 8 bit rounds, without
  dither. If the source is BT.709 already, chroma is scaled directly and never
  goes through RGB.
- **HDR to SDR** (`--sdr`): PQ to linear light; the BT.2390 EETF on the largest of
  R, G and B, all three scaled by the same factor so that hues stay; black level 0;
  the 203 cd/m2 reference white of BT.2408 becomes SDR white; BT.2020 to BT.709
  primaries with clipping; gamma 1/2.4 (BT.1886). The source peak is MaxCLL, else
  the mastering display peak, else 1000 cd/m2; `--peak` overrides it. HLG is refused.
- **Overlay**: logo and text are drawn once (ImageIO, CoreText), converted once to
  Y'CbCr, and blended in the last pass of each plane.

## How frames are added

`native/bbm_rate.m` hands pairs of neighbouring frames, in groups of four, to four sessions of Apple's
`VTFrameRateConversion` that work at the same time (two above 1920x1200), and passes the results in
order to one encoder. A session's picture depends only on its two frames, so there are no seams.
Two small kernels convert to the half float R'G'B' that the converter wants, and back. Every made picture is
checked: now and then the converter returns infinities for the first picture of a session, and is
asked again.

`src/cuts.blood` finds the hard cuts on pictures of 128 pixels width: a frame starts a new scene if too
little of it is found in the frame before, even after motion, and if the frames around it rule out a
flash, a fade or shaking.

## Layout

| Path | Content |
|---|---|
| `src/*.blood` | the program: arguments, tables, colour constants, overlay, frame loop, frame rates, scene cuts, errors |
| `native/kernels.metal` | the kernels |
| `native/bbm_gpu.m` | Metal objects, one submission per frame |
| `native/bbm_media.m` | AVAssetReader, VideoToolbox encoder, AVAssetWriter |
| `native/bbm_rate.m` | the frame rate converter in parallel sessions |
| `native/bbm_image.m` | PNG and text |
| `native/bbm.h` | the C interface between Blood and the rest |
| `scripts/` | build, test media, benchmarks, checks; `apple-fps.m`, `apple-noise.m` and `hw-codecs.m` are small programs around Apple's interfaces for the measurements |

## Limits

`--fps` only adds frames. Ten of 406 cuts in the tests were missed and show one blended frame each.

One video track. No other codecs, containers, platforms or filters. Rotation flags and clean
aperture of the input are ignored. Full range input is delivered as video range by the decoder.
