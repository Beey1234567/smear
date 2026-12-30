# Opus in Blood: `bbopus`

## Commands

```
bbopus decode IN.opus|IN.webm|IN.mka -o OUT.wav      # 48000 Hz, 16 bit
      --format s16|s24|f32
bbopus encode IN.wav --bitrate 96k -o OUT.opus       # 32k to 256k
      --threads N                                    # the result does not depend on it
```

`decode` takes the Opus stream of an Ogg file, or the first Opus track of a WebM or Matroska file. It follows the pre-skip, the gain and the end of the header and of the last page, and joins streams that stand one after another in a file; the first one decides whether the WAV has one or two channels. `encode` takes WAV, RF64 or BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, one or two channels, 8000 to 192000 Hz; other rates than 48000 go through the filter of `bbresample`. Both print one line of JSON. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

`--bitrate` is the aim for usual sound. A frame gets more or less by need, as with libopus: the 15 clips came out between 85 and 115 kbit/s, 98.7 in the mean (libopus: 79 to 129, 99.3).

## Limitations

- `decode`: more than two channels, channel tables other than the plain order, headers of another version, files without Opus, more than 8 million packets.
- `encode`: more than two channels, rates outside 8000 to 192000 Hz, bit rates outside 32 to 256 kbit/s, WAV without sound or with compressed sound.
- Opus in MP4 and in MPEG-TS is not read. Raw packets are read by `opus.vector` only.

A packet that breaks a rule of the RFC does not stop decoding: its time is filled like that of a lost one, and `bad_packets` in the output counts it. A packet whose length cannot be known is left out and counted too.

## Sources and licences

- RFC 6716 (text and source listing), RFC 8251, RFC 7845, RFC 3533. The listing is part of the standard and stands under a BSD licence with three clauses.
- **These files follow the listing closely** and name the parts they follow; the copyright notice stands in `libs/opus/tables.blood`: `tables.blood` (all tables, written by `tools/tables.py`), `silk_read`, `silk_lsf`, `silk_voice`, `silk_loss`, `silk_up`, `silk`, `share`, `bands`, `celt`, `celt_loss`, `decoder`; in the encoder the pitch search in `look` and the energies, the choice of the resolution and the spreading in `press`.
