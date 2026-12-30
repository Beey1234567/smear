# Everyday commands

[Install smear](../README.md#install) and choose an output path that doesn’t
already exist. The examples assume an MP4 input with H.264 video and AAC audio.

## Trim a clip

```sh
smear -ss 10 -i input.mp4 -t 10 -c copy clip.mp4
```

Stream copy preserves the compressed packets. Video can start at a nearby
keyframe. For a cut that needs to start on a specific frame, re-encode and
inspect the first frame.

## Change containers or select tracks

```sh
smear -i input.mp4 -c copy movie.mkv
smear -i input.mp4 -vn -c:a copy audio.m4a
smear -i input.mp4 -i soundtrack.m4a -map 0:v -map 1:a -c copy paired.mp4
```

Use [smear-probe](ffprobe.md) to identify the input streams. When copying,
make sure the output container supports the codecs you select.

## Save an image or resize a video

```sh
smear -ss 5 -i input.mp4 -frames:v 1 -q:v 2 frame.jpg
smear -i input.mp4 -vf scale=-2:480 -c:v libx264 -crf 28 -c:a copy small.mp4
```

`-2` lets the scaler choose an even width that preserves the aspect ratio.

## Convert audio

```sh
smear -i song.wav song.flac
smear -i song.wav -c:a aac -b:a 128k song.m4a
smear -i song.wav -c:a libmp3lame -b:a 192k song.mp3
```

Add `SMEAR_SAY=1` to see [how smear chooses a backend](dropin.md).
Keep FFmpeg installed for commands the native implementation cannot handle.
