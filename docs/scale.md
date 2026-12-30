# Resizing video frames (`bbscale`)

## Usage

```
bbscale --size WxH [options] IN.y4m -o OUT.y4m
bbscale --in-size WxH --size WxH [--format KIND] [options] IN.raw -o OUT.raw
```

`-` is standard input or output. Options: `--filter lanczos|bicubic|bilinear` (default Lanczos), `--chroma left|centre|topleft`, `--threads N`, `--stats`. A width or height of -2 keeps the shape with an even number. Formats: `yuv420p`, `yuv422p10le`, `rgb24`, `gray`, and also `yuv422p`, `yuv444p`, `yuv420p10le`, `yuv444p10le`, `gray10le`.

For Y4M the places of chroma come from the header: `C420mpeg2` and 4:2:2 are left, `C420paldv` is upper left, `C420jpeg` and plain `C420` are centre. ffmpeg writes `C420mpeg2` for H.264, but `C420jpeg` whenever it does not know; then `--chroma left` is needed. The aspect of a pixel is changed so that the shape on the screen stays.

## Limitations

Always with a message and exit code 1. A file gets its name only when it is complete.

- Sides of 0 or above 65535, pictures above 512 MB, more than 4096 taps (about 680 times smaller with Lanczos), and work that needs more than 1.5 GB.
- Input that ends in the middle of a frame, and input without a frame. Into a pipe, the whole frames before that are still written.
- Interlaced Y4M, Y4M frames with fields of their own, other colour formats, headers and frame lines above 1024 bytes.
- `-2` for both sides, Y4M given as raw frames, and raw frames without `--in-size`.

10 bit samples above 1023 count as 1023.
