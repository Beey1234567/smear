# MP3 in Blood: `bbmp3`

## Commands

```
bbmp3 decode IN.mp3 -o OUT.wav [--format s16|s24|f32] [--threads N] [--block N]
bbmp3 encode IN.wav -o OUT.mp3 [--bitrate 64|128|160|192|224|256|320] [--threads N]
bbmp3 encode IN.wav -o OUT.mp3 --quality 0 [--threads N]
```

The default is 128 kbit/s. A constant rate of 64 kbit/s requires mono. Use `--quality` instead of `--bitrate` for VBR, with an integer from 0 (highest fidelity) to 9 (smallest files). Individual frames can use any MPEG-1 rate from 32 to 320 kbit/s. In VBR mode the JSON `kbits` is the rounded mean across audio frames, excluding the Xing tag.

Both print one line of JSON. `decode` gives rate, channels, samples, frames, what was left out at both ends, granules that could not be read (they become silence) and bytes that belonged to no frame. `encode` gives the size and `noise_over_masks_db`: how far the noise lies over the calculated threshold of hearing on average. Around -10 a clip is easy, around -3 it is hard.

`decode` reads MPEG-1, MPEG-2 and MPEG-2.5 Layer III, mono and stereo, all kinds of joint stereo, constant and variable bit rate. ID3v1, ID3v2 and APE tags are skipped. The padding in a LAME header is left out. WAV files over 4 GB become RF64. `encode` reads WAV and RF64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, one or two channels, 32, 44.1 or 48 kHz.

## Limitations

- Free format, Layer I and II, a change of the sampling rate within a file.
- Files without frames in the first megabyte.
- For writing: more than two channels, other sampling rates than 32, 44.1 and 48 kHz, bit rates other than the six above, WAV files that are cut off.
