# smear vs FFmpeg

[Download the offline report](https://github.com/alecharmon/smear/raw/refs/heads/main/docs/benchmarks/index.html) · [Report source](index.html) · [Command list](../../dropin/tools/everyday.txt) · [Raw GIF trials](gif-trials.csv) · [Frame trials](frame-trials.csv)

Open `docs/benchmarks/index.html` in a browser. It contains the measurements and
runs offline. Select a platform, choose a matrix cell, or sort **Command timings**
by **Time saved**. **Export data** offers command and matrix CSVs for the selected
platform and one JSON download for the whole study.

## Results

We measured release builds compiled with Blood 0.0.25 before the public
rename. The build IDs `19ee1a6` and `33add4e` refer to the original benchmark
runs. The exported hashes identify the binaries. Commands use today's
`smear` executable and environment variable names. Each platform ran its own reference FFmpeg.
Use the ratios within each row. The processors, FFmpeg versions and generated
input bytes differ across machines.

All measurements use CPU software codecs. For NVIDIA
T4 and L4 measurements with `bbnvidia`, see the [separate GPU tests](../nvidia.md).

| CPU | FFmpeg | Native passes | smear wins | Median speedup | FFmpeg → smear, one of each |
| --- | --- | ---: | ---: | ---: | ---: |
| Apple M4 | 9.0.2 | 51/52 | 51/51 | **3.04×** | 71.9 s → 44.7 s |
| AMD EPYC | 6.1.1 | 52/52 | 52/52 | **5.60×** | 184.0 s → 125.1 s |

The Apple M4 run flagged #22, MP3 to WAV. The maximum difference was one
16-bit sample step. The [rounding diagnostic](#output-checks) isolates the
conversion that accounts for most of this difference. The flagged command
is excluded from the speedup and total.

For just the 12 video encodes (#49–60), including scaling, overlays,
subtitles and the image sequence, the same calculation gives the following.

| CPU | smear wins | Median speedup | FFmpeg → smear, one of each | Time saved |
| --- | ---: | ---: | ---: | ---: |
| Apple M4 | 12/12 | 1.31× | 67.1 s → 43.2 s | 35.6% |
| AMD EPYC | 12/12 | 1.24× | 168.0 s → 120.0 s | 28.6% |

The median gives a short stream copy the same weight as a long encode. The
total adds one median run of each passing native command, so the longer jobs
carry more weight. A 2× result means smear took half as long. Startup, file I/O
and process exit count. Fixture generation and the output checks are outside
the timer. Treat small differences around 1× as uncertain.

### What ran natively?

The [60-command suite](../everyday.md) tests the default policy with FFmpeg
installed. Separate untimed checks exercise the same commands without FFmpeg
and with `SMEAR_USE=ours`. In the default configuration, smear hands seven MP3
encodes and one Opus encode to FFmpeg. These have no timing or speedup.

The matrix has 49 video, 42 audio and 20 image cells. It reuses 31 identical
suite commands and adds 70 recipes. Ten stream copies do not apply to the input.
**Uses FFmpeg** links to the corresponding [codec issue](https://github.com/alecharmon/smear/issues).
Expand **52 conversions use FFmpeg** under the matrix for the 13 issue links.
Of those handoffs, 28 are video, 15 audio and nine image jobs. A separate
probe still used FFmpeg for 39 of them even with `SMEAR_USE=ours`. The other
13 can use an optional native audio encoder. Selecting a cell shows its route.

Stream copy preserves compressed packets. Choose a video encoding column to
measure a full transcode.

### GIF follow-up

A separate [30-round experiment](gif-trials.csv) on the Apple M4 compared the
earlier build (`33add4e`) with the frame sampling and palette changes (`19ee1a6`).
The table gives median wall time in milliseconds.

| Command | Earlier smear | Updated smear | FFmpeg 9.0.2 |
| --- | ---: | ---: | ---: |
| #45 GIF | 99.30 | 67.54 | 72.71 |
| #46 GIF with palettegen and paletteuse | 98.44 | 67.44 | 190.80 |

Each program warmed up once. Execution order rotated between rounds. Both
native builds ran with FFmpeg hidden and produced byte-identical files for
each command. FFmpeg used the same five-second input and produced the same
50-frame timeline at 320 × 180. The programs choose different palettes.
These trials are separate from the six pairs per command in the headline.

### Frame and GIF performance on other inputs

We repeated the four frame and GIF commands on the same 20 two-second clips
as the quality study, on the M4. A [separate set of trials](frame-trials.csv)
compares both smear builds and FFmpeg 9.0.2 with FFmpeg installed. Every
smear invocation reported native execution.

| Output | Speedup vs earlier smear | Speedup vs FFmpeg | Faster than FFmpeg | Within 5% of FFmpeg |
| --- | ---: | ---: | ---: | ---: |
| #38 PNG at 1 fps | 1.16× | 5.22× | 20/20 | 0/20 |
| #39 JPEG at 1 fps | 1.15× | 2.24× | 20/20 | 0/20 |
| #45 GIF | 1.38× | 1.17× | 19/20 | 7/20 |
| #46 GIF with a custom palette | 1.44× | 4.78× | 20/20 | 0/20 |

The first two columns are medians of 20 per-clip speedups. Both smear
versions produced identical bytes in all 80 comparisons. FFmpeg matched the
frame counts, dimensions and GIF delays. This check makes no claim about
matching FFmpeg's pixels. The closest result was the plain GIF on
`MR1_MW_A` at 0.996×. Small margins can easily reverse on a different run.

To repeat, substitute each prepared clip for `film.mp4` or `short.mp4` in
commands 38, 39, 45 and 46. Warm up all three programs once. Time each of
the six possible program orders once per clip and command. Clear previous
outputs before each run and check the output hashes outside the timer.
Each still sequence has two images and each GIF has 20 frames. On a
two-second input, process startup is a larger share of elapsed time than
on the longer inputs in the main suite.

## Reproduce the command suite

Run the following from the repository root. Use Python 3.10 or newer with
NumPy and Pillow, and a separate FFmpeg and ffprobe on `PATH`. The FFmpeg
build needs x264, x265, libvpx, LAME, Opus, WebP, drawtext, subtitles, astats
and SSIM. Choose an empty input directory. Allow several hours on a small VM.
The generator uses a repeated 720p test pattern, a stereo tone and generated
still images. It downloads no recordings.

```sh
mkdir -p build/results
blood build dropin --release -o build/smear
python3 dropin/tools/media.py synthetic build/inputs
python3 dropin/tools/everyday_report.py build/smear build/inputs build/results/local --runs 6
python3 dropin/tools/format_matrix.py build/smear build/inputs build/results/local/matrix.json --runs 6
```

Each native timing starts with one warm-up per engine, then six paired runs
with alternating order. Both runners accept `--ffmpeg PATH --ffprobe PATH`.
`--resume` skips completed steps or matrix cells after checking the hashes of
the executables, tools and input set. The command suite and matrix run
independently. Inspect nonzero exits for mismatches, even if the results file
was written.

### Output checks

The suite compares 37 commands with the [output comparator](../../dropin/tools/compare.py)
and records [known differences](../../dropin/tools/named.txt). The other 23
use [stream and decoded-media checks](../../dropin/tools/compat_check.md) when
native. The matrix checks the last output pair for each additional native
recipe. The report excludes flagged rows from the headline. A pass can still
include differences in bitrate, metadata, appearance or sound.

To isolate the MP3 to WAV rounding discrepancy on the M4, compare the
decoder output with the same float samples converted by FFmpeg with CPU
optimizations enabled and disabled. To include this optional diagnostic,
save it alongside the results for that machine.

```sh
python3 dropin/tools/pcm_rounding.py build/smear build/inputs/song.mp3 > build/results/local/rounding.json
```

### Run on Google Colab

Start with a Linux x86-64 release build of `dropin`. The packer checks the ELF
header and includes only that executable and the eight runner files. The CPU
runtime uses its own FFmpeg and generates the inputs there. The commands below
use an authenticated `colab` CLI, a fresh session name and a separate local
session file. The runtime consumes compute units until stopped.

```sh
python3 dropin/tools/colab_cpu.py --pack build/smear build/smear-input.zip
session="smear-cpu-$(date +%s)"
state="$PWD/build/smear-colab.json"
colab --config "$state" new -s "$session"
colab --config "$state" upload -s "$session" build/smear-input.zip /content/smear-input.zip
colab --config "$state" exec -s "$session" --timeout 0 -f dropin/tools/colab_cpu.py
colab --config "$state" download -s "$session" /content/smear-results.zip build/smear-results.zip
python3 -m zipfile -t build/smear-results.zip
python3 -m zipfile -e build/smear-results.zip build/results/colab
colab --config "$state" stop -s "$session"
```

Compare the printed bundle and executable hashes before using the results.
The runtime writes the eight result files and a log to the ZIP. An interrupted
run can resume in the same session. If you cancel, stop the session explicitly.
Keep the session file private. No Google Drive mount is needed.

## Rebuild the offline report

For the separate quality study, [the source manifest](../../dropin/tools/quality_sources.json)
lists 16 externally supplied samples and four generated patterns. Put the listed
`.264` and `.yuv` files in `build/samples`. Use FFmpeg with libvmaf. The script
verifies the input blobs and prepares the clips when missing. Different FFmpeg
versions can produce different bytes. To record a new set of hashes, pass
`--allow-regenerated`.

```sh
python3 dropin/tools/clip_quality.py build/smear build/clips build/results/quality.json --samples build/samples
```

For the recorded M4 build and clip set, copy [frame-trials.csv](frame-trials.csv)
into `build/results/` to include the optional before-and-after section. Omit
that file when collecting fresh results.

Create `build/results/snapshot.json` with the measurement date, the full Git
revision used for the binary, the compiler version and one entry per results
directory. Set `id` to the directory name. The quality run must match one of
the binaries.

```json
{
  "date": "2026-12-30",
  "revision": "19ee1a6bf71c5a33cfe9ae33bd0c8bf19f0ce76a",
  "blood": "0.0.25",
  "hosts": [
    {"id": "local", "name": "macOS", "cpu": "Apple M4", "os": "macOS 27.3.1", "spec": "10 cores · 16 GB"}
  ]
}
```

```sh
python3 dropin/tools/benchmark_page.py build/results --output build/report.html
python3 dropin/tools/test_benchmark_page.py
```

Omit `--output` to refresh the checked-in page. The tests validate the
checked-in data and exercise the route checks without running any encoders.
