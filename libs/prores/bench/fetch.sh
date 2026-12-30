#!/bin/bash
# fetch.sh URL FRAME_BYTES FIRST COUNT OUT.yuv : COUNT frames from number FIRST on of a Y4M file on a server, as yuv422p10le.
# FRAME_BYTES is the size of a frame in that file without its FRAME line. Needs ffmpeg.
set -e
head=$(curl -sSL -r 0-300 "$1" | head -1 | wc -c)
from=$((head + $3 * ($2 + 6)))
part=$(mktemp)
trap 'rm -f "$part"' EXIT
{ curl -sSL -r 0-$((head - 1)) "$1"; curl -sSL --retry 3 -r $from-$((from + $4 * ($2 + 6) - 1)) "$1"; } > "$part"
ffmpeg -v error -nostdin -y -f yuv4mpegpipe -i "$part" -vf scale=flags=bicubic -pix_fmt yuv422p10le -f rawvideo "$5"
echo "$(basename "$5" .yuv) $4 frames $(sha256sum "$5" | cut -d' ' -f1) $1 from frame $3"
