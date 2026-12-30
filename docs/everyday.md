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

Smear applies a phone clip’s quarter-turn rotation before evaluating the
scale expression. To save a half-size frame or transform a single RGB PNG,
use one filter per command.

```sh
smear -ss 1 -i phone.mp4 -frames:v 1 -vf 'scale=iw/2:-1' half.png
smear -i frame.png -vf crop=300:200:10:20 cropped.png
smear -i frame.png -vf transpose=1 turned.png
smear -i frame.png -vf hflip mirrored.png
smear -i frame.png -vf pad=800:600:20:20:white bordered.png
```

The crop and pad examples assume a 640×360 input. Plain grayscale and
4:4:4 JPEG files can also be converted to PNG, with optional scaling.

## Convert audio

```sh
smear -i song.wav song.flac
smear -i song.wav -c:a aac -b:a 128k song.m4a
smear -i song.wav -c:a libmp3lame -b:a 192k song.mp3
```

Add `SMEAR_SAY=1` to see [how smear chooses a backend](dropin.md).
Keep FFmpeg installed for commands the native implementation cannot handle.
