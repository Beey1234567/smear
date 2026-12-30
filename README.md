[![smear — audio and video tools in Blood](assets/smear.svg)](docs/README.md)

# smear

**smear** is a media toolkit for Linux and macOS written in [Blood](https://github.com/anomalyco/blood).
Use familiar FFmpeg arguments to trim video, change containers, extract audio,
make thumbnails or encode a new file. If smear can’t handle a whole command
itself, it passes the original arguments to an installed FFmpeg.

[Command guide](docs/everyday.md) · [Benchmarks](docs/benchmarks/README.md) · [All tools](docs/tools.md) · [Agent skill](.agents/skills/smear/SKILL.md) · [Contributing](CONTRIBUTING.md)

## Build

Install [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25).
Keep FFmpeg on your path for fallback and install ffprobe for comparisons.

```sh
git clone https://github.com/alecharmon/smear.git
cd smear
mkdir -p build
blood build dropin --release -o build/smear
```

| Platform | Build |
| --- | --- |
| Linux x86-64 with AVX2 | The command above builds the CLI. [Add HTTPS support](docs/dropin.md) with `dropin.tls.main` and OpenSSL 3. |
| macOS on Apple silicon | Use the same CLI build. For frame interpolation and HDR conversion, see the [separate Mac GPU tool](docs/mac-gpu.md). |

On Linux, install the CLI for your user with `install -Dm755 build/smear ~/.local/bin/smear`.
Make sure `~/.local/bin` is on your `PATH`. The examples below use the local build.

## Try it

```sh
# Trim ten seconds without re-encoding
build/smear -ss 10 -i input.mp4 -t 10 -c copy clip.mp4

# Save the audio from a video with an AAC track
build/smear -i input.mp4 -vn -c:a copy audio.m4a

# Scale a video and see which program ran the command
SMEAR_SAY=1 build/smear -i input.mp4 -vf scale=-2:480 -c:v libx264 -crf 28 -c:a copy small.mp4
```

To inspect streams with the same binary, run `ln -s smear build/smear-probe`,
then `build/smear-probe -show_streams -of json input.mp4`.

## Agent skill

The [smear skill](.agents/skills/smear/SKILL.md) teaches agents how to choose
a command, check its output and tell when FFmpeg handled the job. Open this
checkout in an agent that reads `.agents/skills`, or copy the
[skill folder](.agents/skills/smear) to your agent’s skills directory.

> Use $smear to extract the AAC audio from my video without re-encoding it
> and verify the saved file.

## What’s inside

- [**FFmpeg-compatible CLI**](dropin/) with stream copy, filters, audio conversion and video encoding.
- [**ffprobe-compatible CLI**](docs/ffprobe.md) for streams, chapters, metadata and packets.
- [**Media libraries**](libs/) for containers, codecs, subtitles and image processing.
- [**Apple silicon pipelines**](docs/mac-gpu.md) for slow motion, frame rate conversion and GPU filters.

## Benchmarks

The [interactive report](docs/benchmarks/README.md) compares smear with FFmpeg
on Apple silicon and an AMD EPYC Linux VM. Explore 60 commands, a conversion
matrix and a separate 20-clip quality study. The report opens offline.

| CPU | FFmpeg | Native checks passed | Median speedup | Time for one of each, FFmpeg → smear |
| --- | --- | ---: | ---: | ---: |
| Apple M4 | 9.0.2 | 51/52 | 3.04× | 71.9 s → 44.7 s |
| AMD EPYC | 6.1.1 | 52/52 | 5.60× | 184.0 s → 125.1 s |

The median gives each passing native command equal weight. The total adds
their individual median times. The M4 comparison flagged a one-step rounding
difference in MP3-to-WAV output. The [method and raw trials](docs/benchmarks/README.md)
cover the generated inputs, pre-release builds and output checks.

On the generated inputs, smear ran all 60 commands with FFmpeg hidden. With
FFmpeg installed, it handled 52 itself and sent seven MP3 encodes and one Opus
encode to FFmpeg. Those handoffs have no speedup. The
[command guide](docs/everyday.md) covers the tested settings and the
[yt-dlp trials](docs/yt-dlp.md) use actual download workflows.

## License

[MIT](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
