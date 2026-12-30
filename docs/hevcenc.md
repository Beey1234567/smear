# An HEVC encoder in Blood: `bbhevcenc`

## Usage

```
blood build hevcenc.cli.main -o bbhevcenc --release --lto thin
bbhevcenc clip.y4m -o film.mp4
bbhevcenc --size 1920x1080 --fps 30000/1001 --depth 10 --bitrate 5M raw.yuv -o film.mp4
ffmpeg -i film.mkv -f yuv4mpegpipe -strict -1 - | bbhevcenc - -o film.mp4
```

| Wish | Setting |
|---|---|
| Good and small | nothing: quality 28, speed 1 |
| Very good, larger | `--quality 22` |
| Small files for the web | `--quality 33` |
| About as quick as x265 `ultrafast` | `--speed 2` or `--speed 3` |
| A fixed size | `--bitrate` |
| Quick jumping in an editor | `--gop 25` |

A file is written as `OUT.part` and gets its name when it is complete. A run that is stopped (Ctrl-C, SIGTERM) leaves nothing, and what was there before stays. When the input ends in the middle of a picture, what came before is kept, with a message and status 1.

`--lto thin` requires `ld.lld` from the `lld` package.

## Limitations

- 4:0:0, 4:2:2, 4:4:4, more than 10 bits, interlaced pictures, odd sizes, less than 16x16, more than 8192 on a side or 35,651,584 samples (level 6.2): always with a message and status 1.
- Motion of more than 384 samples up or down from one referenced picture to the other is not found; the anchors are eight pictures apart, so that is 48 rows for each picture.
- The level in the stream follows from size and frame rate, and from `--bitrate`. With a quality nobody knows the rate in advance, so a very good quality can exceed what the level promises; hardware may care.
- There is no limit for the rate over short times, as streaming would need.
- About fifty pictures are held to look ahead: 460 MB at 1080p on four threads, 190 MB on one, 1.6 GB at 4K.
- With more threads than about eight, pictures alone do not keep them all busy. Only four were tried.

- HDR values (mastering display, light levels) cannot be told; `--colour` knows 709, 601 and PAL only.
