# The 60 everyday FFmpeg commands

The list in [everyday.txt](../dropin/tools/everyday.txt) covers copying, cutting,
audio, images, HLS and video encoding. It is a set of examples. A new input,
option, filter graph or output can change which program runs a command.

Open the [interactive report](benchmarks/README.md) to compare platforms,
inspect the exact arguments and export trials. It includes a matrix of input
and output formats with links to the open codec issues.

## Which program did the work?

On the generated 720p inputs on Apple M4, the native implementation completed
**60 of 60** with FFmpeg hidden. When FFmpeg 9.0.2 was available, the default
policy chose smear for **52 of 60**. The seven MP3 encodes and the explicit
libopus encode went to FFmpeg. The [MP3](mp3.md) and [Opus](opus.md) reports
describe the listening tests behind this choice. A sine wave checks the encoder
and decoder path but says little about perceptual quality on music.

Use `SMEAR_SAY=1` to see the decision on stderr. `SMEAR_USE=ours` requests
the native implementation even for jobs where [the rules](../dropin/rules.blood)
prefer FFmpeg. With that setting the same 60 commands ran here. Unsupported
combinations can still fall back. Keep FFmpeg installed for general use.

## What changed

| Cases | Native work | Limits of these tests |
|---|---|---|
| 6 | Transport stream to MP4, including the normal log level | H.264 and AAC, stream copy |
| 16–18, 23–24, 27, 29 | MP3 from video, WAV, FLAC and AAC, including `-q:a 0` | Stereo tone, constant and variable rates |
| 30, 33 | Opus at 96 kb/s and one-pass `loudnorm` | Mono or stereo, no second pass |
| 43 | PNG to lossy WebP | Default quality on graphics. Other images may go to libwebp |
| 49–52, 55–58 | H.264, scale, crop, PNG overlay, literal text and local SRT | Medium and fast at CRF 20–35. No general filter graph or matching font rasterizer |
| 53–54 | HEVC and VP9 | HEVC medium at CRF 24–32, VP9 with Opus in WebM |
| 59–60 | Numbered PNGs to H.264 and ProRes with PCM | RGB sequence, ProRes 422 HQ |

The accepted codec and preset names select smear encoders. Bitstreams,
compression and visual quality can differ. For example, a noisy moving gradient
at 720p exposed an H.264 level limit. The encoder now considers the compressed
video rate when choosing the level and preserves more detail in busy frames.
On that clip mean SSIM rose from 0.905 to 0.979. VMAF rose from 61.2 to 86.0,
still below x264 medium at 92.0. Both scores compare the encode with the source.

## Reproduce

For the installed-policy timings shown in the report, follow the
[benchmark instructions](benchmarks/README.md#reproduce-the-command-suite).
The commands below exercise all three routing modes and the 23 extra
implementation checks, including optional encoders.

Use a release build of `dropin` and an independent FFmpeg and ffprobe on
`PATH`. The full comparison needs libx264, libx265, libvpx, libmp3lame, libopus,
libwebp, drawtext, subtitles, astats and SSIM. Choose a fresh media directory.
The input generator uses a six-second test pattern repeated to fill the film
and a generated stereo tone. It downloads no recordings.

```sh
blood build dropin --release -o ./smear
python3 dropin/tools/media.py synthetic media
python3 dropin/tools/everyday.py share ./smear media standalone.json --standalone
python3 dropin/tools/everyday.py share ./smear media default.json --installed
SMEAR_USE=ours python3 dropin/tools/everyday.py share ./smear media preferred.json --installed
python3 dropin/tools/compat_check.py ./smear media checked.json --runs 6
```

The last command times the 23 cases in the table. It alternates execution
order, checks the native trace and decodes every distinct pair of outputs.
See [the acceptance checks](../dropin/tools/compat_check.md) for the thresholds
and how to select the reference. Use `--installed --ours` with FFmpeg 6 or 7
so the wrapper can account for the last AAC packet in the same way.

For the earlier cases, [compare.py](../dropin/tools/compare.py) checks the
outputs against FFmpeg with [documented tolerances](../dropin/tools/named.txt).
On M4 one difference exceeds the tolerance. In case 22 the default ARM64
FFmpeg 9.0.2 path rounds MP3 samples to 16-bit PCM differently. The maximum
difference is one 16-bit step and the RMS difference is 0.707 steps. Disabling
FFmpeg's CPU-specific path with `-cpuflags 0` reduced the RMS difference to
0.024. The ordinary comparison still flags the difference.
[Reproduce the PCM diagnostic](benchmarks/README.md#output-checks).
