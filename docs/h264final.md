# H.264 for files that are kept: `bbh264enc --final`

## Usage

```
blood build h264enc.cli.main -o bbh264enc --release
bbh264enc --final film.y4m -o film.mp4
bbh264enc --final --quality 20 film.y4m -o film.mp4
bbh264enc --final --bitrate 5M film.y4m -o film.mp4
bbh264enc --final --max-size 700M film.y4m -o film.mp4
ffmpeg -i film.mov -f yuv4mpegpipe -strict -1 - | bbh264enc --final - -o film.mp4
bbconvert film.mp4 --height 720 --final -o small.mp4
```

| Option | Meaning |
|---|---|
| `--final` | Use the full encoder search. |
| `--quick` | Use a shorter encoder search. |
| `--quality` | 12 to 51, with a default of 23 |
| `--bitrate` | a file is looked at from beginning to end first, then encoded; if the rate is still missed by more than 3 %, once more. What comes through a pipe can only be looked at 40 pictures ahead |
| `--max-size` | bytes for the whole file. Input and output must be files. If one attempt is too large the file is made again, up to six times; if that does not help either there is an error and no file |
| `--gop` | the most pictures from one key frame to the next, 250 if nothing is said. New scenes get a key frame of their own |
| `--main-profile`, `--no-b-pictures`, `--no-filter` | for old or slow players |

The files are High profile, level by size and rate (4.1 for 1080p up to 30 pictures in a second, 4.2 for 60), 8 bit 4:2:0, progressive, at most 4 pictures to keep and 3 to reorder. Other packages use `h264enc.Studio` and `h264enc.Film`; the way is shown at the top of `libs/h264enc/final/film.blood`.

## Limits

- 8 bit 4:2:0, progressive, even sizes from 16x16. Everything else is refused with a message.
- No blocks smaller than 8x8 move on their own, no field coding, no buffer model (HRD), no limit on the bit rate of short stretches. Streaming needs those.
- Vertical motion of more than 124 samples between a picture and the one it refers to is not found.
- QPs below 12 are not used, so rates that need them are not reached (`wikipedia` with 3 Mbit/s and more).
- Weights for fades are used in P pictures only, and one for the whole picture.
- With `--bitrate` or `--max-size` at most 8 pictures are in work, so more than about 6 threads hardly help.
