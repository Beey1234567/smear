#!/bin/bash
# Makes the raw test clips in a directory in memory. Usage: clips.sh DIR [FRAMES]
#
# The sources are at https://media.xiph.org/video/derf/y4m/. crowd_run, park_joy and old_town_cross are from the SVT
# High Definition Multi Format Test Set (Sveriges Television). Only the first frames are fetched.
# The clips with 10 bits are made from the 2160p versions: four samples of 8 bits become one of 10.
set -eu
dir=$1 frames=${2:-96}
base=https://media.xiph.org/video/derf/y4m
mkdir -p "$dir"
fetch() { # NAME WIDTH HEIGHT BYTES_PER_FRAME FRAMES
  [ -s "$dir/$1.y4m" ] || curl -fsSL -r "0-$(($4 * $5 + 6 * $5 + 200))" "$base/$1.y4m" -o "$dir/$1.y4m"
}
raw() { # SOURCE NAME FORMAT [FILTER]
  [ -s "$dir/$2.yuv" ] || ffmpeg -v error -i "$dir/$1.y4m" -frames:v "$frames" ${4:+-vf "$4"} -pix_fmt "$3" -f rawvideo "$dir/$2.yuv"
  ls -l "$dir/$2.yuv" | awk '{ print $5, $9 }'
}
half="scale=1920:1080:flags=area+accurate_rnd+full_chroma_int"
for c in ${CLIPS:-crowd_run park_joy old_town_cross}; do
  fetch ${c}_1080p50 1920 1080 3110400 "$frames"
  raw ${c}_1080p50 ${c}_8_420 yuv420p
  rm "$dir/${c}_1080p50.y4m"
  fetch ${c}_2160p50 3840 2160 12441600 "$frames"
  raw ${c}_2160p50 ${c}_10_422 yuv422p10le "$half"
  rm "$dir/${c}_2160p50.y4m"
done
