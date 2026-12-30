# A VP9 encoder in Blood: `bbvp9enc`

## Usage

```
blood build --release vp9enc.cli.main -o bbvp9enc

bbvp9enc clip.y4m -o clip.webm
bbvp9enc clip.y4m --speed 8 --quality 36 -o draft.webm
bbvp9enc clip.y4m --speed 2 --bitrate 2M --sound clip.opus -o web.webm
ffmpeg -v error -i film.mkv -f yuv4mpegpipe -pix_fmt yuv420p - | bbvp9enc - -o film.mp4
bbvp9enc --size 1920x1080 --fps 30000/1001 raw.yuv -o clip.ivf
```

| Option | Meaning |
|---|---|
| `--quality Q` | Choose a value from 1 to 63. The default is 32. |
| `--bitrate B` | bits per second to aim at instead, such as `2M` |
| `--speed S` | 0 (slow and small) to 9; 5 if nothing is said |
| `--gop N` | the most pictures between key pictures, 256; new scenes begin with one anyway |
| `--sound FILE.opus` | Ogg Opus, for instance from `bbopus`, copied into the WebM file |
| `--tile-columns N` | cuts the picture into 2^N columns that decoders can work on side by side; as few as allowed if nothing is said |
| `--threads N` | as many as processors if nothing is said; the file does not depend on it |
| `--colour C`, `--full-range` | what the file says about the colours; nothing is converted |

Input is Y4M or raw 4:2:0 with 8 bits, from a file or a pipe. Output is WebM, Matroska, MP4 or IVF by the ending of the name. Other packages use `vp9enc.Crew` and `vp9enc.Encoder`; the way is shown in `libs/vp9enc/cli/main.blood`.

## Limits

- 8 bits, 4:2:0, progressive, from 1x1 to 16384 in each direction and 35,651,584 samples in all (level 6.2). Everything else is refused with a message, 10 bits and 4:4:4 among it.
- Output starts late: with 4 threads 60 pictures are read before the first packet comes, 76 at speeds 0 to 3. This is no encoder for calls or live pictures.

- A flash or a cut that lasts one picture gives two key pictures.
- Scrolled text is coded as a chain, one picture after the other, so more than one thread hardly helps there.
- Sound is copied from Ogg Opus with one or two channels into WebM only, and ends with the pictures.
