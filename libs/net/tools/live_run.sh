#!/bin/bash
# Follows the senders of senders.sh at the same time, with bbnet and with ffmpeg, and keeps the recordings.
# Usage: live_run.sh BBNET OUT_DIR SECONDS
set -u
b=$1; o=$2; s=$3; h=http://10.77.0.1
mkdir -p "$o"
for x in "ffmpeg $h:8090/hls/live.m3u8" "nginx $h:8090/rtmphls/film.m3u8" "mediamtx $h:8888/film/index.m3u8"; do
  set -- $x
  for e in ts mp4; do "$b" follow "$2" --for "$s" -o "$o/$1.bbnet.$e" > "$o/$1.bbnet.$e.log" 2>&1 & done
  ffmpeg -hide_banner -v warning -nostdin -y -i "$2" -t "$s" -c copy "$o/$1.ffmpeg.mp4" > "$o/$1.ffmpeg.log" 2>&1 &
done
# MediaMTX as it is set up by default: MP4 parts, and the sound in a playlist of its own.
"$b" follow $h:8889/film/index.m3u8 --for "$s" -o "$o/mediamtx_default.bbnet.mp4" > "$o/mediamtx_default.bbnet.log" 2>&1 &
ffmpeg -hide_banner -v warning -nostdin -y -i $h:8889/film/index.m3u8 -t "$s" -c copy "$o/mediamtx_default.ffmpeg.mp4" > "$o/mediamtx_default.ffmpeg.log" 2>&1 &
wait
echo finished
