# Sample rate and channels in Blood: `bbresample`

## Commands

```
bbresample IN.wav --rate 16000 --channels 1 -o OUT.wav
bbresample IN.wav --rate 48000 -o OUT.wav
bbresample IN.wav --format s16 --dither -o OUT.wav
ffmpeg -v error -i IN.mp4 -vn -f s16le - | \
  bbresample --in-rate 48000 --in-channels 2 --in-format s16 --rate 16000 --channels 1 - -o OUT.wav
```

In a script the pipe needs `set -o pipefail`: when ffmpeg stops half-way, `bbresample` cannot know that sound is missing.

What is not asked for stays as it is: without `--format` the output has the format of the input, while ffmpeg writes 16 bit into every WAV unless told otherwise. One line of JSON is the answer: rate, channels, format and number of frames.

- Input: WAV with 16, 24 or 32 bit whole numbers or 32 bit floating point, 1 to 8 channels, any whole rate from 8,000 to 192,000 Hz, `WAVE_FORMAT_EXTENSIBLE`, and RF64 or BW64 for files over 4 GB. Or raw samples of the same kinds from standard input.
- Output: WAV of the same kinds, RF64 when it is over 4 GB.
- `--dither` adds triangular noise of one step before rounding to whole numbers. The noise depends only on the place of the sample, so it is the same in every run.

## Limitations

- Everything but WAV and raw samples, rates outside 8,000 to 192,000 Hz, more than 8 channels, and samples of 8 or 64 bit. ffmpeg can decode those in front of the pipe.
- A file whose data length goes beyond its end (cut off), whose fields contradict each other, or that has more than 1,000 chunks before the sound.
- Mixing channels for loudspeakers above the listener. With an unchanged number of channels they pass through.
- An empty pipe. This is most often a decoder that failed.
- Writing over the input. After an error no output file is left.

Not refused, but changed: samples in floating point that are not a number, or are more than 180 dB over full scale, become silence. Text and marker chunks (`LIST`, `bext`, `cue` and others) are not carried over.
