# Everyday sound edits in Blood: `bbsound`

## Commands

```
bbsound mix voice.wav music.wav:-12 jingle.wav:-3:62.5 -o OUT.wav      # gain in dB, then start in seconds
bbsound mix voice.wav music.wav --duck 12 --length first -o OUT.wav    # music 12 dB lower while the voice speaks
bbsound volume IN.wav --gain -6 -o OUT.wav
bbsound fade IN.wav --in 2 --out 3.5 --curve smooth -o OUT.wav
bbsound trim IN.wav --silence -50 --keep 0.2 -o OUT.wav                # both ends
bbsound trim IN.wav --silence -50 --inside --min 0.8 -o OUT.wav        # long pauses inside too
bbsound join A.wav B.wav C.wav --crossfade 1.5 -o OUT.wav
bbsound cut IN.wav --from 1:30 --to 2:45.5 -o OUT.wav
ffmpeg -v error -i IN.mp4 -vn -f s16le - | \
  bbsound volume - --in-rate 48000 --in-channels 2 --in-format s16 --gain -6 -o OUT.wav
```

In a script the pipe needs `set -o pipefail`: when ffmpeg stops half-way, `bbsound` cannot know that sound is missing.

- Input: what `libs/resample/` reads (its reader is used): WAV, RF64 and BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, 1 to 8 channels, 8,000 to 192,000 Hz. One input can be raw samples from standard input. They are first stored in a file beside the output that has no name and vanishes by itself.
- Output: WAV in the format of the first input, or `--format`; RF64 when it is over 4 GB. The answer is one line of JSON: rate, channels, format, frames, how far the limiter went, samples cut off.
- A name in `mix` that itself ends in something like `:2` is written with `::` behind it.

### What was decided

- **Over full scale.** In 16, 24 and 32 bit the default is a limiter, for every command. It lowers all channels together, begins 5 ms before the peak, holds for 10 ms and comes back in a straight line, at a speed of 0.5 s for the way from silence to full level. Sound further away stays untouched, to the bit. It works on samples, not on the curve between them: `bbloud` is the tool for true peaks. Floating point can hold more than full scale and is left alone. A floating point sample of exactly 1.0 becomes 32,767, one step less, without a message.
- **Mixing** adds up. Nothing is lowered because there are more inputs (ffmpeg's `amix` does that unless told `normalize=0`). The output has the loudspeakers of the input with the most channels; the others are brought there with the gains of `libs/resample/`, so mono comes out 3 dB lower in both channels of stereo, as with ffmpeg. Rates must be equal.
- **Silence** is a frame in which no channel is further from 0 than the level. There is no averaging: one loud click counts as sound. `--keep` (0.1 s unless given) stays at both ends. With `--inside`, a silence of at least `--min` (0.5 s) is shortened to `--keep`, half after the sound before and half before the next one, so that neither the end nor the start of a word is lost. A file that is silent throughout is an error.
- **Fades.** In a rise of n frames, frame k has the height k/n of the curve; in a fall, the last frame has 1/n. So a fall and a rise over each other add up to exactly 1 (`linear`, `smooth`). ffmpeg's `afade` does the same, but its `acrossfade` adds up to 1 - 1/n, a small dip. That is a hundredth of the sound in a crossfade of 100 frames, and less than one step of 16 bit in one of a second at 48 kHz.
- **Lowering music** (`--duck`): 50 ms ahead of the voice, held for 0.4 s, back at a speed of 1 s for the way from silence to full level. The voice counts as speaking above `--duck-level` (-40 dB).
- **Times** are exact to a billionth of a second and go to the nearest frame. `--to` behind the end means the end.
- Copying commands use two threads unless `--threads` says otherwise. More brought nothing and cost twice the processor time.

## Limitations

- Everything but WAV and raw samples, and what the reader of `libs/resample/` refuses: other sample formats, rates outside 8,000 to 192,000 Hz, more than 8 channels, files that are cut off or contradict themselves.
- Inputs with different rates. `bbresample` brings them to one.
- More than 256 inputs, more than 1,048,576 silences in one file, silences shorter than 0.01 s, and more than 2^40 frames of output.
- Fades longer than the sound, sounds shorter than their crossfades, a cut that begins behind the end, options that belong to another command.
- Writing over an input. After an error no output file is left; an output that was there before is lost once the work has begun.

Not refused, but changed: where samples in floating point are worked on, those that are not a number or more than 180 dB over full scale become silence. Where they are only copied they stay. Text and marker chunks (`LIST`, `bext`, `cue`) are not carried over. No dither is added when the output has fewer bits.
