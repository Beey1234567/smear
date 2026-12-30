#!/bin/bash
# Peak memory of bbffv1 for films of 1920x1080 with pure noise, whose packets are the largest: memory.sh BBFFV1 WORK_DIR
set -eu
b=$1 w=$2
[ $# -gt 2 ] && set -- "${@:3}" || set -- "yuv420p 3110400 8" "yuv422p 4147200 8" "yuv444p 6220800 8" "yuv420p10 6220800 10" "yuv422p10 8294400 10" "yuv444p10 12441600 10"
for x in "$@"; do
  read -r f size bits <<< "$x"
  python3 -c "
import os, sys
d = bytearray(os.urandom($size * 4))
if $bits > 8: d[1::2] = d[1::2].translate(bytes(i & 3 for i in range(256)))
open('$w/noise.yuv', 'wb').write(d)"
  pix=$f; [ "$bits" = 10 ] && pix=${f}le
  for how in "" "-g 1 -slices 16"; do
    ffmpeg -nostdin -v error -y -stream_loop 29 -f rawvideo -pix_fmt $pix -s 1920x1080 -r 25 -i "$w/noise.yuv" -c:v ffv1 $how "$w/noise.mkv"
    /usr/bin/time -f "$f, ffmpeg's file [${how:-default}], 120 frames: decode %e s, %M KB" "$b" decode "$w/noise.mkv" -o /dev/null
  done
done
rm "$w/noise.yuv" "$w/noise.mkv"
