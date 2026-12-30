# An HEVC decoder in Blood: `bbhevc`

## Limitations

Always with a message and exit status 1:

- 4:0:0, 4:2:2 and 4:4:4; more than 10 bits; pictures with more than 35,651,584 samples (level 6.2).
- Streams with several layers: scalable, multiview and 3D video. Also their base layer, which this decoder could show.
- The tools of the range extensions and of the screen content extensions.
- **Streams that name only profiles 4 and above, even if they use nothing of them.** The rule for this work was that every stream outside the three profiles is refused. Two streams of the suite (GENERAL_8b_420 and GENERAL_10b_420) and files from x265 with `keyint=1` fall under it, although their pictures came out right when the check was left out. To accept them, remove the line with `foreign > 0` in `libs/hevc/params.blood`.
- Damaged streams, from the first damaged picture on; pictures that refer to missing ones.

Pictures of interlaced video are decoded as they are in the stream, one field after the other.

## Usage

```
blood build hevc.cli.main -o bbhevc
bbhevc decode IN.mp4 [--frames N] [--keyframes] [--threads N] -o OUT      (- is the standard output)
```

IN is an MP4 or MOV file, of which the edit list is respected, or a stream with start codes. With 8 bits the output is yuv420p, with 10 bits yuv420p10le, cropped as the stream says. When either luma or chroma has more than 8 bits, both take two bytes a sample and keep their own depth.

Other packages get pictures one after the other from `hevc.Video.next`; the head of `libs/hevc/decoder.blood` shows how. The output never depends on the number of threads.
