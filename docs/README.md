# smear docs

[Build the CLI](../README.md#build-from-source) · [Try a command](../README.md#try-it) · [Browse all tools](tools.md) · [Contribute](../CONTRIBUTING.md)

## Start here

| Task | Guide |
| --- | --- |
| Compare conversion speed and output quality | [Interactive benchmark report](benchmarks/README.md) |
| Check which FFmpeg arguments run natively | [60 everyday commands](everyday.md) |
| Inspect streams, packets or chapters | [ffprobe compatibility](ffprobe.md) |
| Merge downloads from yt-dlp | [MP4 and WebM trials](yt-dlp.md) |
| Understand dispatch and fallback | [CLI implementation and earlier measurements](dropin.md) |
| Add slow motion or interpolate frames on Apple silicon | [Mac GPU tool](mac-gpu.md) |

## Media libraries

The [library directory](../libs/) holds the codecs and processing tools.
The reports below include test inputs, measurement procedures and known limits.

| Area | Reports |
| --- | --- |
| Containers | [MP4 and MOV](mp4.md) · [Matroska and WebM](mkv.md) · [HLS and MPEG-TS](hls.md) |
| H.264 | [Decoder](h264.md) · [Additional formats](h264more.md) · [Preview encoder](h264enc.md) · [Final encoder](h264final.md) |
| HEVC, AV1 and VP9 | [HEVC](hevc.md) · [HEVC encoder](hevcenc.md) · [AV1](av1.md) · [AV1 encoder](av1enc.md) · [VP9](vp9.md) · [VP9 encoder](vp9enc.md) |
| Video workflows | [Conversion](convert.md) · [ProRes](prores.md) · [FFV1](ffv1.md) · [Screen capture](capture.md) · [Network I/O](net.md) |
| Audio codecs | [MP3](mp3.md) · [AAC](aac.md) · [Opus](opus.md) · [FLAC](flac.md) · [Vorbis](vorbis.md) · [AC-3](ac3.md) · [DTS](dts.md) |
| Audio processing | [Sound](sound.md) · [Resampling](resample.md) · [Loudness](loudness.md) |
| Pictures | [Thumbnails](thumbs.md) · [Frame extraction](frames.md) · [JPEG](jpeg.md) · [WebP](webp.md) · [GIF](gif.md) |
| Editing | [Scale](scale.md) · [Crop and overlay](edit.md) · [Titles](titles.md) · [Subtitles](subs.md) |

## Performance reports

- [Reproduce the benchmark report](benchmarks/README.md#reproduce-the-command-suite) and [read the output checks](../dropin/tools/compat_check.md)
- [Linux tools on the Mac](linux-tools-on-mac.md), [H.264 decoding on M4](h264-mac.md) and [optimization trials](h264-mac-trials.md)
- Apple silicon [GPU filters](benchmark-mac.md), [frame rate conversion](frame-rate-mac.md), [background exports](busy-mac.md) and [encoders](encoders-mac.md)
- [NVIDIA processing](nvidia.md)

The [original engineering plan](plan.md) records the experiments that led to
the current toolset. Some historical reports describe older builds. Use the
[everyday guide](everyday.md) for the current CLI.
