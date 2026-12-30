# A fast H.264 encoder in Blood: `bbh264enc`

## Usage

```
blood build h264enc.cli.main -o bbh264enc --release
bbh264enc clip.y4m -o preview.mp4
bbh264enc --size 1920x1080 --fps 30000/1001 --bitrate 8M raw.yuv -o draft.mp4
ffmpeg -i film.mkv -vf scale=1280:-2 -f yuv4mpegpipe -strict -1 - | bbh264enc - -o preview.mp4
```

| Wish | Setting |
|---|---|
| Preview | Default quality 28 |
| Draft to judge the picture | `--quality 23` |
| Small files for the web | `--quality 33` enables block edge filtering. |
| Quick jumping in an editor | `--gop 25` |
| A fixed size | `--bitrate` |

Other packages use `h264enc.Crew` and `h264enc.Encoder`; pictures go in one after the other. The way is shown at the top of `libs/h264enc/stream.blood`.

## Limits

- 8 bit 4:2:0, progressive, even sizes from 16x16. Everything else is refused with a message.
- Pictures larger than 4K need level 6 and above. 8K was checked with FFmpeg only; OpenH264 and the decoder of this repository refuse that level, and so will many players.
- Vertical motion of more than 128 samples from one picture to the next is not found.
- With `--bitrate` at most 6 pictures are in work, so more than 6 threads do not help. In general a picture that is only a few rows high does not keep many threads busy.
- Rates that QP 12 or 51 cannot reach are missed. A video that stands still at its end stays below its rate. There is no upper limit for short times, as streaming would need.
- Raw files cannot say which colours they mean. The file then says what players assume for its size: BT.709 from 1280 wide or more than 576 high, else BT.601. `--colour` changes that.
- Pixel shapes beyond 10 to 1 are left out: FFmpeg shows only the first picture of small files that have them.
