# Thumbnails in Blood: `bbthumbs`

## Usage

```
bbthumbs IN.mp4 [--count N | --every T | --at T,T,...] [--width N] [--sheet COLSxROWS] [--exact] [--plain] [--quality N] [--threads N] -o DIR/%03d.png
```

Without options these are 20 pictures 320 wide, from the middles of 20 equal parts of the film.

- **Which picture.** The key frame nearest to each time; of two equally near ones the earlier. With `--exact` it is the picture that is on the screen at that time, decoded from the key frame before it.
- **Black pictures** and those of one colour are passed over if a neighbour is better: up to four other key frames are tried, none further away than half of the distance between two pictures (ten seconds for a single one). `--plain` switches this off. A damaged key frame is passed over in the same way. If no neighbour is better, the plain picture is taken.
- **No key frame there.** Some files mark places as key frames from which the picture only builds up (gradual refresh), and an edit list can hide the only key frame. Then the picture at the very time is decoded, as with `--exact`.
- **Size.** `--width` is the width as it is seen; the height follows from the film, also when its samples are not square. `--width 0` keeps the size of the film. Pictures are never made larger. Films that a phone has marked as turned or mirrored are turned.
- **Kind of file.** `-o NAME.png` gives PNG, `NAME.jpg` JPEG with the writer of `libs/jpeg/`; `--quality` goes from 1 to 100 and is 85 without it.
- `-o NAME.yuv` saves the decoded pictures as they are, planar 4:2:0 in the size of the film. The checks below use it.

Each picture gives a line of JSON, in the order of the times:

```
{"file":"out/006.png","asked":5.500000,"time":5.920000,"passed_over":1}
```

`asked` is the time that was wanted, `time` when the picture really begins, both in seconds of the presentation, and `passed_over` how many key frames were not good enough. With `--sheet` there are also `column` and `row`. The exit status is 0, 1 for a film that is refused or damaged or a file error, and 2 for wrong use. If one picture fails, the others are still written, and the status is 1.

## Limitations

| Input | Message |
|---|---|
| HEVC, AV1, VP9, MPEG-4 and so on | `the video in this file is hevc, not H.264` |
| Files that are not MP4 or MOV, among them MKV and H.264 with start codes | `there is no moov box: not an MP4 or MOV file, or one that was not finished` |
| Interlaced video, more than 8 bit, 4:2:2, 4:4:4, lossless | the name of the form, as in [h264.md](h264.md#limitations) |
| Files without video | `the file has no video` |
| A time behind the end | `the film ends at 3.000000 s, there is no picture at 99.000000 s` |
| More than 2 million key frames, more than 100,000 pictures, a sheet of more than 268 MB | the limit |
