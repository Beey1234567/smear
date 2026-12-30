# Constant bitrate MP3 tone regression

On 29 December 2026 we compared the standalone encoder from `4ee4fd9` with the per-band gain and reservoir changes in this revision on macOS arm64 with Blood 0.0.25 and FFmpeg 9.0.2. A per-band scalefactor could push a coefficient past 8206 even when the global gain was safe. Writing only the available Huffman bits then lost part of the magnitude. The new encoder bounds the effective gain in each band. It also spends more bits at startup and before each reservoir reset.

The table gives the weaker channel's scale-invariant signal-to-distortion ratio in dB after decoding with FFmpeg. Higher is better. SI-SDR discounts an overall gain change. The local 60-second fixture named `song.wav` has identical channels dominated by a 731 Hz tone. These numbers describe synthetic signals. They do not establish subjective quality on recordings or update the historical PEAQ and ViSQOL scores.

| Signal | kb/s | Before | After | FFmpeg libmp3lame |
|---|---:|---:|---:|---:|
| 439 and 991 Hz | 128 | 6.72 | 56.31 | 58.23 |
| 439 and 991 Hz | 192 | 5.80 | 61.06 | 63.18 |
| 439 and 991 Hz | 320 | 5.78 | 66.96 | 64.45 |
| 731 Hz fixture | 128 | 75.84 | 76.11 | 76.38 |
| 731 Hz fixture | 192 | 7.58 | 79.84 | 77.56 |
| 731 Hz fixture | 320 | 7.54 | 80.98 | 77.26 |

At 128 kb/s the descending sweep's last two seconds improved from 11.8 to 42.2 dB, still below LAME's 58.4 dB. The simultaneous rising sweep reached 25.2 dB in the same interval, where LAME cut most of the signal. The [raw data](cbr.jsonl) include both channels, pink noise and timings.

For each of 12 clip and bitrate pairs we timed five invocations of each command after one warm-up, alternating order. The native encoder used four threads and FFmpeg used its defaults. The median ratio of new to previous wall time was 1.027. FFmpeg took 3.38 to 4.77 times the new encoder's wall time. These command timings include startup. Separately, `mp3/bench/valid.py` found no failures on 360 cases using the fixture, tones, sweep, pink noise and an additional 439 Hz / 19523 Hz pair.

Build the two revisions with `blood build mp3.main -o PATH` and run the following command with NumPy and FFmpeg. Omit the last two arguments to run only the generated signals.

```
python3 mp3/bench/cbr.py ./before ./after --wav media/song.wav
```

The fixture SHA-256 was `dec526fbf2b223f8d1173aac7a0ceaf6c864ddf9ccf3d1c028cabf368c648251`.
