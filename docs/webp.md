# WebP images in Blood: `bbwebp`

## Usage

```
bbwebp encode --size WxH --format rgb24|rgba|yuv420p [--lossless | --quality Q] [--level fast|small] RAW|- -o DIR/%05d.webp
bbwebp encode --size WxH --format rgb24 --fps 25 [--loop N] RAW|- -o OUT.webp
bbwebp decode IN.webp ... [--format rgb24|rgba|yuv420p] -o DIR|OUT.pam|DIR/%05d.pam|-
```

`bbwebp` without arguments lists all options. A video goes in through ffmpeg:

```
ffmpeg -v error -i IN.mp4 -f rawvideo -pix_fmt rgb24 - | bbwebp encode --size 1920x1080 --format rgb24 --quality 75 - -o DIR/%05d.webp
```

- `--quality` was fitted so that a number gives about the likeness that it gives with libwebp.
- `yuv420p` has to be in ITU-R BT.601 with luma from 16 to 235, which is what a WebP file holds. HD video is mostly BT.709: ask ffmpeg for `rgb24`, or let it convert.
- With `--fps` the pictures become one animation. Only the smallest rectangle around what has changed is written, and a picture that is like the one before only makes that one last longer.
- `decode` writes PAM, with alpha only where something is transparent. Animations are put together on a clear canvas.

## Taken from RFC 6386

The text of the RFC contains listings, and some functions follow them closely, because every rounding counts: `Bools.bit` and `BoolWriter` (7.3), `predict_small` (12.3), `walsh_back` and `cosine_back` (14.3, 14.4), the filters and limits in `edges.blood` (15.2 to 15.4). The tables are made from the text by `libs/webp/tools/tables.py`. Two rules are not in the text, which refers to the attached source code for them: how the steps of Y2 and chroma are scaled (`dixie.c`), and the order in which the filter level is adjusted (`dixie_loopfilter.c`). Those few lines were read there; nothing else of the attachment was. The notice of the RFC is in `libs/webp/LICENSE-RFC6386.txt`. No source of libwebp or FFmpeg was read, except the public headers of libwebp that `opponent.c` needs.

## Limitations

| | |
|---|---|
| Reading | files cut off anywhere; lossy pictures that are not key frames; a picture whose size differs from what the file says; more than `--most-pixels`; `--format yuv420p` for lossless files and animations |
| Writing | sides above 16383; `--lossless` from YUV; a lossy picture whose modes need more than 512 KB, or a part more than 16 MB, which is a limit of the format |

Colour profiles, Exif and XMP are skipped when reading and never written. The background colour of animations is ignored, as the RFC allows.
