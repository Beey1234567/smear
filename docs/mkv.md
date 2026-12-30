# MKV and WebM to MP4 in Blood

## Limitations

A file is refused if its main picture or main sound cannot be stored: the first track of the kind that is marked as
default, or the first one. Other tracks that cannot be stored are left out, and a message names each with its reason.

The 25 refused files:

| Reason | Number | Files |
|---|---|---|
| VP8: no rule for it was used here | 6 | `vp8-dash_video1` to `4`, `vp8-frame_size_change`, `vp8-RRSF49-short` |
| Vorbis | 4 | `mkv-xiph_lacing`, `vp8-dash_audio1` to `3` |
| "Video for Windows" codec number | 2 | `matroska-test1`, `matroska-test6` |
| ProRes | 2 | `mkv-prores_bz2`, `mkv-prores_zlib` |
| Theora | 1 | `matroska-test4` |
| Raw video | 1 | `mkv-h264_tta_undecodable` |
| PCM | 1 | `mkv-lzo` |
| WavPack | 1 | `mkv-wavpack_missing_codecprivate` |
| VP9 with 4:4:0 colours: the settings box has no number for it | 3 | `vp91-2-04-yuv440`, `vp93-2-20-10bit-yuv440`, `vp93-2-20-12bit-yuv440` |
| VP9 without a keyframe at the start, which would describe it | 1 | `vp90-2-16-intra-only` |
| No packet of picture or sound | 2 | `mkv-dvdsub-short-palette`, `mkv-tts10` |
| E-AC-3 with fewer than six blocks in a packet: annex F.2 asks for six | 1 | `eac3-serenity_english_5.1_1536_small` |

Also refused: encryption; zlib, bzip2 and LZO compression of picture or sound; more than one compression step; AC-3 with
half the usual rates ("version" 9 and 10), for which no published form exists; MPEG-4 audio other than AAC. Not in the new file: subtitles that are pictures or TTML, buttons, attachments, chapters, tags other than the title and the names of the
tracks, transparency (WebM keeps it beside the picture), the fact that a picture is 3D or for a sphere, and a second recording behind the
first one in the same file. All of these give a message except the tags.

## Commands

```
blood build mkv.cli.main -o bbmkv
bbmkv probe FILE [--packets]
bbmkv mp4 FILE -o OUT.mp4
```

`probe` prints the JSON of `bbmp4 probe`. For tracks that can be stored, the times are those of the new MP4 file before it is moved to zero; for
others, those of the Matroska file. The exit status is 0 when done, 1 when refused with a message, and 2 for wrong use.

## Format reference

The container reader follows RFC 8794 (EBML), RFC 9559 (Matroska) and the WebM container guidelines.
