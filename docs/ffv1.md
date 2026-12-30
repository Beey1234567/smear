# FFV1 on all cores in Blood

## Usage

```
bbffv1 encode --size 1920x1080 --rate 25 --format yuv422p10 master.yuv -o master.mkv
ffmpeg -v error -i master.mov -f rawvideo -pix_fmt yuv422p10le - | bbffv1 encode --size 1920x1080 --rate 25 --format yuv422p10 - -o master.mkv
bbffv1 decode master.mkv -o - | ffmpeg -f rawvideo -pix_fmt yuv422p10le -s 1920x1080 -r 25 -i - ...
bbffv1 probe master.mkv
```

`encode` always writes version 3 with key frames only and slice checksums, as archives do. `--slices N` sets the number of slices (default 16, more for very large pictures, fewer for tiny ones),
`--threads N` the number of workers. The new file is written as `OUT.mkv.part` and gets its name when it is complete. The exit status is 0 when done, 1 when refused or damaged, with a message, and 2 for wrong use.

`decode` stops at the first damaged frame, names it, and ends with status 1. All frames before it are written.

## Limitations

Refused with a message:

- FFV1 of versions 0, 1, 2 and 4, RGB, grey, transparency, and other depths than 8 and 10 bit
- Golomb-Rice coding above 8 bit, more than 256 slices, and pictures with a side above 16,384
- raw input with samples above 10 bits, or that ends in the middle of a frame; then no file is left behind
- Matroska tracks that are compressed or encrypted (header stripping works), and other containers than Matroska

Left out by `encode`, because raw frames do not say it: colour space, aspect ratio, sound. Pictures are marked as progressive, so interlaced films lose that mark, though no sample. If sound or colours matter, `ffmpeg -i new.mkv -i old.mov -map 0:v -map 1:a -c copy` and its options for
colours can add them without encoding again. `decode` gives the frames in order and does not use their times; a film with changing frame rate loses them.

## Sources

RFC 9043 (FFV1) and RFC 9559 (Matroska). FFmpeg's source was not read. ffmpeg, ffprobe, MediaInfo and mkvmerge were run to compare.
