# Everyday picture edits in Blood: `bbedit`

## Usage

```
bbedit --size WxH --fps N[/D] [edits] [options] IN|- -o OUT|-
bbedit [edits] [options] IN.y4m|- -o OUT.y4m|-

bbedit --size 1920x1080 --fps 25 --crop 1600x900+160+90 --logo logo.png:1240:40:0.8:2-10 --fade in:0:1.5 in.yuv -o out.yuv
ffmpeg -i in.mp4 -pix_fmt yuv420p -f yuv4mpegpipe - | bbedit --rotate 90 - -o - | ffmpeg -i - out.mp4
```

| Option | What it does |
|---|---|
| `--crop WxH+X+Y` | keeps this part; X and Y are even |
| `--rotate 90\|180\|270` | turns clockwise |
| `--flip h\|v` | mirrors from left to right, or from top to bottom |
| `--pad WxH[+X+Y]:COLOR` | puts the picture into a larger one, in the middle or at X, Y; all numbers are even |
| `--logo FILE.png:X:Y[:OPACITY][:FROM-TO]` | lays a PNG image over the picture; its place may be outside, also negative |
| `--fade in\|out:START:LENGTH` | from black or to black; before a fade in and after a fade out the picture is black |
| `--matrix`, `--range` | colours of logo and border: `auto` (BT.709 from 1280 pixels of width or 720 lines up, else BT.601), `bt601`, `bt709`, `bt2020`; `limited` or `full` |
| `--threads N`, `--stats` | number of workers; pictures and bytes at the end |

Times are in seconds, or in pictures with an `f` behind: `1.5` or `45f`. Edits are done in the order given. The output is of the same kind as the input. A file is written as `OUT.part` first and gets its name at the end; a failed run leaves nothing. An existing `OUT.part` is overwritten.

**From other packages**, for one picture:

```
let p = edit.Plan.new(1920, 1080, 25, 1, edit.Matrix.named("auto", false, 1920, 1080)?, [.Rotate { quarters: 1 }, .FlipDown])?
p.picture(n, source, mut out)?          // p.bytes_in() and p.bytes_out() bytes, p.w and p.h
```

`Plan.make_lines` makes a few lines only, so that several threads can share a picture. `edit.Image.from_png` reads a logo.

## Limitations

- Everything but 8 bit 4:2:0. Pictures over 16384 pixels a side or 268,435,456 bytes.
- Odd places of crops, and borders with an odd size or around a picture with an odd size: two columns and two lines share their colour. ffmpeg rounds in these cases; here a message says what is wrong. Odd sizes of a crop are fine.
- A crop or border that does not fit, more than 64 edits, an opacity over 1, a fade without length.
- PNG: interlaced files, over 16,777,216 pixels or 128 MiB, wrong checksums. All logos of a chain together may cover 16,777,216 pixels. Colour profiles and gamma are ignored. 16 bit samples are rounded to 8.
- Raw input that ends in the middle of a picture. With files this is known before the work starts, with pipes only at the end.
