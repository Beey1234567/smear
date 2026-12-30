# JPEG pictures in Blood: `bbjpeg`

## Usage

```
bbjpeg encode --size 1920x1080 --format yuv420p [--quality 85] frames.yuv -o out/%05d.jpg
ffmpeg -i film.mp4 -pix_fmt yuv420p -f rawvideo - | bbjpeg encode --size 1920x1080 --format yuv420p - -o out/%05d.jpg
bbjpeg encode --size 6000x4000 --format rgb24 --subsampling 444 picture.rgb -o picture.jpg
bbjpeg decode *.jpg -o folder
bbjpeg decode --format planes picture.jpg -o samples.yuv
bbjpeg info picture.jpg
```

- **Raw formats:** `rgb24`, `yuv420p`, `yuv422p`, `yuv444p`, `gray`. Pictures follow one another in a file or come from the standard input.
- **Planes are written as they are.** JPEG means the full range from 0 to 255 and the matrix of BT.601. Most videos have the range 16 to 235 and BT.709, so their frames look a little pale and off in colour, as with ffmpeg's `yuvj420p`. Nothing is converted here.
- Use `--quality` to control JPEG quantization.
- **`--restart ROWS`** sets a restart interval. Pictures from 4 million pixels on get one for each row of units, so that several cores can write and read one picture. That costs about 1 KB for 12 megapixels.
- **`info`** prints size, kind, subsampling, restart interval and the orientation from the Exif data. Pictures are never turned; the orientation is only reported.
- `--threads` limits the workers. The exit status is 0, 1 for a file that is refused or damaged or a file error, and 2 for wrong use. Files get the ending `.part` until they are complete.

**From other packages.** Nothing here needs the command line. The writer for one core, for example for `libs/thumbs/` or `libs/frames/`:

```blood
let o = jpeg.Options { shape: jpeg.Shape { w, h, format: .Rgb24 }, quality: 85 }
o.check()?
let maker = jpeg.Maker.new(o)      // one for each worker; its buffers are used again
let file = maker.make(pixels)      // good until the next call
```

| Function | For |
|---|---|
| `Maker.make_from` | a picture that is still in a file: a closure reads the rows |
| `encode_wide` | one large picture on several cores |
| `Picture.open`, `.rows`, `.plane` | reading, some rows at a time |
| `inspect` | the header only |

`libs/frames/` and `libs/thumbs/` were not changed.

## Limitations

| Form | |
|---|---|
| CMYK and YCCK | as pixels: their look depends on a colour profile. `--format planes` gives the samples. |
| Arithmetic coding, 12 bit, lossless, hierarchical, JPEG-LS | by name |
| A height that comes after the picture (DNL marker) | by name |

Colour profiles are not looked at.
