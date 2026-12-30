# Variable bit rate MP3

29 December 2026, macOS arm64, Blood 0.0.25, FFmpeg 9.0.2 with libmp3lame and mpg123 1.33.7.

## Stream checks

All 900 generated files passed. The matrix covers ten integer qualities, 32, 44.1 and 48 kHz, mono and stereo, and fifteen lengths from 0 to 887,221 samples. The sample format rotates between signed 16-, 24- and 32-bit PCM and 32-bit float.

Each file was byte-identical with one and four threads. We checked all 100 Xing seek points against the measured frame starts, the byte and frame counts, the quality field, and the delay and padding. FFmpeg, mpg123 and the native decoder each returned the exact input sample count. The largest absolute sample difference between the native decoder and either independent decoder was 0.00000228 or less, with full scale 1.

Four very short files in an earlier 900-case run were mistaken for video by FFmpeg. A VBR file now contains at least six audio frames, with up to two extra frames at the beginning. Even for zero input samples, the encoded delay (2,832) and padding (4,080) fit in 12 bits each.

## Waveform comparison at quality 0

The table gives whole-file bitrate and the weaker channel's scale-invariant signal-to-distortion ratio after decoding with FFmpeg. SI-SDR discounts a constant gain difference. Larger numbers mean less waveform error.

| Signal | Native kb/s | LAME kb/s | Native dB | LAME dB |
|---|---:|---:|---:|---:|
| Separate 439 and 991 Hz tones | 146.42 | 160.85 | 70.76 | 59.26 |
| Opposing sweeps | 131.06 | 179.21 | 61.98 | 60.15 |
| Pink noise, one channel delayed | 252.54 | 255.04 | 16.40 | 14.99 |
| Changing harmonics and noise bursts | 290.11 | 292.17 | 36.78 | 37.50 |
| Impulses | 72.43 | 73.29 | 28.42 | 19.06 |
| Local 731 Hz fixture | 112.92 | 109.79 | 75.78 | 67.98 |

The generated signals helped tune the encoder. The local file named `song.wav` is also a tone. These measurements cannot establish listening quality on recordings. We did not repeat the historical ViSQOL or PEAQ measurements.

[Per-channel results](vbr.jsonl) include qualities 0, 3, 6 and 9. Rates and spectral cutoffs vary between encoders. Some lower-quality settings spend more bits than LAME, especially on sweeps. The raw wall times include command startup and substantial concurrent work on the host. Use an idle machine to benchmark throughput.

## Reproduce

Run from the repository root with Blood, Python with NumPy, FFmpeg and mpg123. The optional fixture is identified in [the CBR report](cbr.md). Omit `--wav media/song.wav` to use only generated signals.

```
blood build mp3.main --release -o bbmp3
blood test mp3 --release
python3 mp3/bench/vbr.py ./bbmp3 --validate
python3 mp3/bench/vbr.py ./bbmp3 --quality 0 3 6 9 --wav media/song.wav --runs 5
```
