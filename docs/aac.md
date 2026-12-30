# AAC in Blood: `bbaac`

## Commands

```
bbaac encode IN.wav --bitrate 128k -o OUT.m4a      # 48k to 256k, mono or stereo, 44.1 or 48 kHz; default 128k
bbaac decode IN.m4a -o OUT.wav                     # AAC-LC, mono or stereo, 8 to 96 kHz, to WAV with 16 bits
      --threads N                                  # the result does not depend on it
```

Input of `encode`: WAV, RF64 or BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point. Input of `decode`: the first sound track of an MP4, M4A or MOV file, also with pictures beside it or in fragments. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

## Limitations

- `encode`: more than two channels, sampling rates other than 44.1 and 48 kHz, bit rates outside 48 to 256 kbit/s, WAV files without sound or with compressed sound.
- `decode`: HE-AAC (announced in the settings, or found in the packets), all other MPEG-4 kinds, more than two channels, coupling and LFE elements, frames of 960 samples, sampling rates outside the list of the standard, raw ADTS streams.
