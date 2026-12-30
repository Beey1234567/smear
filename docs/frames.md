# Video frames as PNG files in Blood: `bbframes`

## Usage

```
bbframes png IN.mp4 -o DIR/%05d.png
bbframes png IN.mp4 --fps 2 --format gray --start 0 -o DIR/%d.png
ffmpeg -i IN.mp4 -f rawvideo -pix_fmt rgb24 - | bbframes png --size 1920x1080 - -o DIR/%05d.png
```

`bbframes` without arguments lists all options. The folder must exist.

**Number of pictures.** Without `--fps` every picture of the video is saved exactly once. ffmpeg's plain `out/%05d.png` keeps a constant rate instead and may repeat or drop pictures: it wrote 290 and 275 files for the two films, which have 289 and 273 pictures. With `-fps_mode passthrough` it saves the same pictures as `bbframes`; all ffmpeg commands here use that.

## Limitations

- One picture is not split over the cores, so a single 8K picture uses one.
- A video that changes its kind on the way is worked on twice, up to the change. Files of the first try are written over.
- ffmpeg's reports are read from its messages. If another version writes them differently, `bbframes` finds none and makes all files again with ffmpeg's conversion: right, but slower. Only ffmpeg 6.1.1 was tried.
- If the video itself is cut off in the middle, ffmpeg shows a message but ends with exit code 0, and so does `bbframes`; the pictures up to there are saved.
- A run that is killed can leave `.part` files.
- Left out on purpose: JPEG, WebP, 16-bit, palette and animated PNG, reading PNG, scaling, and a GPU version.
