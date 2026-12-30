#!/bin/sh
# Runs the kit for the whole job on a machine without a card, as far as that goes: first as it is, which has to stop with a clear message,
# then with the stand-in driver and tiny clips. The pictures are checked for real; the times mean nothing.
#
#   sh libs/nvidia/kit/dry-run.sh       after make.sh and libs/nvidia/stand-in/build.sh
set -eu
cd "$(dirname "$0")/.."
build=$(pwd)/build
real=$build/full-kit
echo "== as it is"
status=0
sh "$real/run.sh" check || status=$?
echo "exit status $status"
[ $status = 3 ] || { echo "WRONG: 3 was expected" >&2; exit 1; }

dry=$build/dry-kit
rm -rf "$dry"
# Links to files: Blood refuses links between folders inside a package.
cp -rl "$real" "$dry"
rm -f "$dry"/media/* "$dry"/results.*
ff=$real/bin/ffmpeg
"$ff" -v error -y -f lavfi -i testsrc2=s=320x180:r=30:d=4,noise=alls=12:allf=t -c:v libx264 -preset veryfast -crf 14 -pix_fmt yuv420p -g 30 -bf 2 "$dry/media/noisy-a.mp4"
"$ff" -v error -y -f lavfi -i mandelbrot=s=320x180:r=25,noise=alls=9:allf=t -t 4 -c:v libx264 -preset veryfast -crf 14 -pix_fmt yuv420p -g 25 -bf 2 "$dry/media/noisy-b.mp4"
"$ff" -v error -y -f lavfi -i testsrc2=s=640x360:r=25:d=6,format=yuv420p10le -c:v libx265 -preset ultrafast -tag:v hvc1 -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc \
  -x265-params log-level=none:keyint=25:open-gop=1:bframes=3:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc "$dry/media/hdr-a.mp4"
(cd "$dry/media" && sha256sum *.mp4 > SHA256SUMS)
export BBN_KERNELS="$build/kernels.bc" POCL_CACHE_DIR=/tmp/pocl BBN_ANY_MACHINE=1
expect() { [ $status = "$1" ] || { echo "WRONG: status $1 was expected, not $status" >&2; exit 1; }; echo "exit status $status"; }
echo "== without an encoder library"
mkdir -p "$build/no-encoder"
cp "$build/stand-in/libcuda.so.1" "$build/stand-in/libnvcuvid.so.1" "$build/no-encoder/"
status=0
LD_LIBRARY_PATH="$build/no-encoder" sh "$dry/run.sh" check || status=$?
expect 3
export LD_LIBRARY_PATH="$build/stand-in"
echo "== only the checks, with the stand-in driver"
sh "$dry/run.sh" check
echo "== checks and race, with the stand-in driver"
sh "$dry/run.sh" 10
echo "== a time limit that is too short"
sh "$dry/run.sh" 2
echo "== a kernel that stops"
status=0
BBN_FAULT=bbn_tone:2 sh "$dry/run.sh" 5 || status=$?
expect 4
