# ProRes in Blood: `bbprores`

## Commands

```
bbprores encode --size WxH --fps N[/D] [--profile proxy|lt|422|hq|4444] [--bitrate MBIT | --quant N]
                [--color bt709|bt601-525|bt601-625|bt2020|pq|hlg] [--threads N] IN.yuv|- -o OUT.mov
bbprores decode IN.mov [--bits 10|12] [--no-alpha] [--threads N] -o OUT.yuv|-
```

`encode` reads raw frames, yuv422p10le, or yuv444p10le for 4444, and writes progressive frames. Without `--bitrate` a frame gets about the size that Apple's white paper names for the profile, less when the picture needs less. `--bitrate` sets another target in Mbit/s, `--quant` one quantization index for everything. Without `--color` the colours are BT.709, or BT.601 up to 768x576.

`decode` reads all six kinds of ProRes 422 and 4444, progressive and interlaced (the fields are woven into frames). Frames come out as yuv422p10le or yuv444p10le, with `--bits 12` as the 12 bit formats. If there is transparency, it follows as a fourth plane; `--no-alpha` leaves it out. Both commands print one line of JSON to the standard error output.

## Limitations

- ProRes RAW, other codecs, bitstream versions above 1.
- MOV files through a pipe, in both directions.
- For writing: interlaced frames, transparency, 4444 XQ, raw input that is not a whole number of frames. After a cut in a pipe the complete frames are kept and the status is 1.
- A damaged slice ends the decoding with a message and status 1. The frames before it are written. ffmpeg goes on in that case.
