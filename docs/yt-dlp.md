# Use smear with yt-dlp

Install [smear](../README.md#install), yt-dlp, FFmpeg and ffprobe. Set `URL`
to the video you want to download. Give yt-dlp its own temporary tools
directory to leave the rest of your shell unchanged.

```sh
(
  set -eu
  tools=$(mktemp -d)
  trap 'rm -rf "$tools"' EXIT
  ln -s "$(command -v smear)" "$tools/ffmpeg"
  ln -s "$(command -v ffprobe)" "$tools/ffprobe"
  SMEAR_SAY=1 SMEAR_FFMPEG="$(command -v ffmpeg)" \
    yt-dlp --ffmpeg-location "$tools" "$URL"
)
```

The FFmpeg-compatible command handles supported merges. Other processing
steps can still require FFmpeg. A separate ffprobe handles inspection.

To merge downloaded video and audio directly, select a compatible container.

```sh
smear -i video.mp4 -i audio.m4a -map 0:v -map 1:a -c copy movie.mp4
smear -i video.webm -i audio.webm -map 0:v -map 1:a -c copy movie.webm
```
