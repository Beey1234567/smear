# Reading, cutting and joining MP4 in Blood

## Limitations

- Encryption. `probe` lists encrypted tracks; `cut` and `audio` refuse them.
- HEIF images, other containers, compressed headers (`cmov`), data in other files.
- Cutting or joining a track with more than one edit, apart from a pause at its start.
- Joining files with different settings. That needs encoding.
- A file without a `moov` box, such as an ordinary recording that was never finished.
- Old QuickTime sound that is compressed and counts frames (MACE, QCELP, IMA). `probe` lists its packets, and
  `pack` moves the headers of a complete file; the other commands refuse it.
- Extracting sound that only QuickTime can describe (for example ALAC in a MOV file) into M4A.
- More than 1.5 million packets in a joined file, a cut, or a `pack` of fragments or of a file that was cut off. That is
  about 5 hours 45 minutes of picture and AAC sound, but only 30 s of PCM, because each sample is a packet.
- Macintosh language codes above 33 print as `und`.
- Time code, metadata and hint tracks and sample groups are not copied by `cut` and `join`, which name the tracks
  that they leave out.

## Commands

```
blood build mp4.cli.main -o bbmp4
bbmp4 probe FILE [--packets]
bbmp4 cut FILE --from S --to S -o OUT
bbmp4 audio FILE -o OUT.m4a
bbmp4 join FILE FILE... -o OUT
bbmp4 pack FILE -o OUT
bbmp4 pack FILE --in-place
```

Times are seconds (`12.5`) or `1:00:02.5`. The exit status is 0 when done, 1 when refused with a message, and 2
for wrong use.

## Format reference

MP4 and MOV use ISO/IEC 14496-12 and the QuickTime File Format specification.
