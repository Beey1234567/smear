# DTS in Blood: `bbdts`

## Commands

```
bbdts decode IN.dts|IN.mkv|IN.mp4 [--channels 2] -o OUT.wav
      --format s16|s24|f32     # s16 without the option
      --extensions             # also XCH, XXCH, X96 and lossless streams without a core
      --threads N              # the result does not depend on it
```

`decode` takes raw streams in all four ways of packing, and the first DTS track of a Matroska, MP4 or MOV file. What stands between the frames of a raw stream is passed over, so WAV files with DTS inside work, too. The channels keep their places: the WAV file names the loudspeakers. It prints one line of JSON: what was found and decoded, which extensions there are, why something was left out, and how many frames were damaged. A damaged frame becomes silence of the same length. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

## Limitations

- The gain for dialogue (DIALNORM) and the ranges (RANGE) are read and not applied, like ffmpeg does without options.
- Embedded coefficients for a mix to stereo are not used; the mix is always that of ITU-R BS.775, lowered so that nothing can go over full scale.
- Gaps between the times of Matroska packets are not filled.
- Frames that end inside a block of eight steps are silent and counted.
- Substreams with the low byte first, and core frames inside a substream.

## Format reference

The DTS core bitstream specification is ETSI TS 102 114.
