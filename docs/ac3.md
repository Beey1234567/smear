# AC-3 and E-AC-3 in Blood: `bbac3`

## Commands

```
bbac3 decode IN.ac3|IN.eac3|IN.mp4|IN.mkv -o OUT.wav
      --channels all|1|2|6      # all (default): every channel of the stream
      --mix loro|ltrt|auto      # how several channels become two
      --drc on|off|heavy        # the gain words of the stream
      --dialogue 1..31          # brings dialogue to that many dB below full scale
      --format s16|s24|f32
      --threads N
```

It takes the first AC-3 or E-AC-3 track, and of a stream the first programme. The WAV has the channels in the order of its speaker mask. A line of JSON says what was found: speakers, frames, damaged frames, dialogue level, wished mix, and the tools that the stream uses. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

Other packages use `ac3.Decoder`: `Decoder.new(wish)`, then `packet(bytes, mut samples)` for each packet. Whole files go through `read_source`, `look`, `Job.new` and `Job.run`.

**Choices that the standard leaves open or that are worth knowing**

- Dynamic range control is on, as the standard demands (6.7.2.1) and as ffmpeg does.
- The dialogue level is reported and not applied, as with ffmpeg. `--dialogue 31` does what the standard describes.
- The mix to two channels takes the levels of the stream, the finer ones of annex D and E if they are there, and lowers everything so that no channel can pass full scale. It agrees with ffmpeg's `-downmix stereo` within 0.35 steps. The mix to one channel is half the sum of these two; ffmpeg's is 3.01 dB louder and can pass full scale.
- The bass channel takes part in a mix only if the stream names a level (E.2.9).
- With more than 5.1 channels, a mix to 1, 2 or 6 channels uses the main frame alone (E.2.8.2), and all channels follow the gain words of the last frame (E.2.8.5).
- A frame with a wrong check word, or one that cannot be decoded, becomes silence of the same length. ffmpeg decodes it if it can. This keeps the output independent of the number of threads.
- If the layout changes on the way, the later one is mixed to the first. If the sampling rate changes, the file is refused.

## Limitations

- Versions 9 and 10 (half and quarter sampling rates by custom) and rate code 3 of E-AC-3. This version of the standard reserves them.
- Streams whose bytes are swapped in pairs, transport streams, and AC-3 inside WAV.
- A change of the sampling rate within a file.

## Format reference

The AC-3 and E-AC-3 bitstream specification is ETSI TS 102 366.
