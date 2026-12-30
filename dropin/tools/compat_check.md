# Check the 23 remaining everyday commands

Use a disposable set of [everyday inputs](media.py) with audible sound in each channel.
Run from the repository root, supplying paths to the wrapper, input directory and JSON report.
Choose a new report filename for each run. The report is overwritten after each case.
The first command generates synthetic inputs in a new or empty directory. It needs
FFmpeg with x264 and LAME, ffprobe and either cwebp or FFmpeg with libwebp.

```sh
python3 dropin/tools/media.py synthetic media
python3 dropin/tools/compat_check.py ./build/smear media default.json --cases 16-18,23,24,27,29 --runs 0
python3 dropin/tools/compat_check.py ./build/smear media ours.json --cases 23,24,27 --installed --ours --runs 6
python3 dropin/tools/test_compat_check.py
```

Case numbers count non-comment commands in [everyday.txt](everyday.txt) starting at 1.
Omit `--cases` for all 23. Use `--ffmpeg PATH` and `--ffprobe PATH` to select real binaries,
especially if the installed FFmpeg lacks WebP, drawtext or subtitles. Use a recent build with
astats and SSIM. The script clears inherited `SMEAR_*` settings. Only `--ours` enables
`SMEAR_USE=ours`. By default smear sees an empty directory on PATH and cannot
invoke FFmpeg. Add `--installed` to set `SMEAR_FFMPEG` to the reference binary and
test routing with it available. Both modes require the native trace on every invocation.
Delegation, missing reference features, errors and
mismatches all cause a nonzero final status and suppress the affected ratio.

Both engines run the exact same arguments in a temporary directory next to the report,
with symlinks to the inputs. Leave room for all outputs of one case at a time.
Each gets one untimed warmup. Zero runs checks only the warmups. Otherwise the run count
must be even (default 4 per engine). FFmpeg goes first in round one and the order alternates.
Elapsed milliseconds include launching the command, decoding, processing, writing and
exiting. After timing, the script validates each distinct pair of file hashes. Each passing
timed row includes raw times, medians and FFmpeg median divided by smear median.
A ratio above 1 means smear was faster on this input.

## What a pass means

- Matching stream layout, codec, dimensions, pixel format, average frame rate, decoded
  video frame count, sample rate, channels and decoded sample count per channel.
  Copied streams must match FFmpeg's ordered packet payload hashes.
- Each audio channel has finite samples, RMS above −100 dBFS and peak at most +3 dBFS.
  Signal-to-noise ratio against FFmpeg must reach 6 dB per channel. Fixed-rate MP3 packet
  sizes allow one padding byte. Case 18 must show more variation. Case 33 must be within
  0.5 LU of FFmpeg's integrated loudness with true peak at most −1.4 dBTP.
- Both videos are scored against the original input after applying the requested filters,
  before encoding. Frames are aligned by index for SSIM. Case 60 compares both streams
  at 10-bit YUV 4:2:2 and checks the track languages. Other cases use 8-bit YUV 4:2:0.
  The native mean must reach 0.80 and be no more than 0.03 below FFmpeg's mean.

These thresholds screen for gross errors. They cannot establish perceptual parity, exact
encoder settings, individual timestamps or the presence of small text and logos. Inspect
localized edits and review file sizes alongside the timings before drawing conclusions.
