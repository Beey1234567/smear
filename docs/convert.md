# Making a video smaller in one step: `bbconvert`

## Usage

```
bbconvert IN.mp4 [--height N | --width N | --size WxH] [--quality Q | --bitrate B | --max-size MB]
          [--start T] [--end T] [--sound-bitrate B | --no-sound] [--final] [--exact] [--threads N] -o OUT.mp4

bbconvert holiday.mp4 --height 720 -o small.mp4
bbconvert holiday.mp4 --height 720 --max-size 25 -o mail.mp4
bbconvert talk.mov --start 1:30 --end 4:00 --height 480 --sound-bitrate 64k -o part.mp4
```

| Option | Meaning |
|---|---|
| `--height`, `--width` | the size as seen on the screen, also for a phone video that is stored on its side; the other side follows |
| `--size` | both sides; the shape on the screen stays, by telling another shape of pixels, as ffmpeg does |
| `--quality` | the QP of the encoder, from 12 (very good, large) to 51; 28 if nothing is said |
| `--bitrate` | bits per second for the pictures, such as `5M` |
| `--max-size` | the whole file, in millions of bytes. The number of pictures is known beforehand, so one pass is nearly always enough; if not, the file is made again, up to five times |
| `--start`, `--end` | exact to the picture, not to the key frame |
| `--sound-bitrate` | AAC-LC with one or two channels at 44.1 or 48 kHz is encoded again; otherwise the sound is copied packet by packet |
| `--final` | for a file that is kept: another encoder, slower and with much smaller files, see `h264final.md`. Quality 23 if nothing is said. With a rate or a size the input is gone through twice |
| `--exact` | see "Decoding for a smaller picture" |
| `--threads` | how many threads encode, and twice as many decode; 1 does everything in one. The bytes are the same for any number |

The exit status is 0, 1 for a file that is refused or damaged, and 2 for wrong use. The new file appears under its name only when it is complete. Everything that is left out is named in a message.

## Limitations

| Input | What happens |
|---|---|
| HEVC, AV1, VP9, MPEG-4 Part 2, ProRes and others | refused with the name. HEVC is next: `libs/hevc/` is in main now and has the same interface as `libs/h264/`; the place is `find_video` in `libs/convert/source.blood` and `carry` in `libs/convert/work.blood` |
| Interlaced, 10 bit, 4:2:2, 4:4:4 and whatever else `libs/h264/` refuses | refused with the reason |
| A damaged picture | the whole conversion ends with a message and no file. ffmpeg paints over the damage and goes on |
| A file that was cut off | what is complete is converted, and a message says how much is missing |
| Sound that an MP4 file cannot hold as it is, such as PCM | refused; `--no-sound` leaves it out |
| `--sound-bitrate` with HE-AAC, more than two channels, or other rates | refused with the reason |
| More sound tracks, subtitles, chapters, time code, cover tracks | left out, with a message for each |
| Encrypted tracks, data in other files, more than 1000 edits in a track, more than 1.5 million pictures | refused |
