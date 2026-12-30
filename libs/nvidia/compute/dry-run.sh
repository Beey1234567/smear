#!/bin/sh
# Runs the second kit without a card: as it is, which has to stop with a clear message; then with a stand-in for CUDA only, so that the
# decoder and encoder libraries do not exist, with PoCL for OpenCL and small pictures; then the mode for checks only; then with kernels that
# stop, and with kernels that are wrong.
#
#   sh libs/nvidia/compute/dry-run.sh       after make.sh and libs/nvidia/stand-in/build.sh
set -eu
cd "$(dirname "$0")/.."
build=$(pwd)/build
dry=$build/dry-compute
rm -rf "$dry"
cp -r "$build/compute-kit" "$dry"
echo "== as it is"
status=0
sh "$dry/compute.sh" || status=$?
echo "exit status $status"
[ $status = 3 ] || { echo "WRONG: 3 was expected" >&2; exit 1; }

mkdir "$dry/only-cuda"
cp "$build/stand-in/libcuda.so.1" "$dry/only-cuda/"
ff=$build/pack/ffmpeg
for c in ride dancers; do "$ff" -v error -y -i "$dry/clips/$c.mp4" -vf scale=320:184 -c:v libx264 -crf 10 -pix_fmt yuv420p "$dry/t.mp4"; mv "$dry/t.mp4" "$dry/clips/$c.mp4"; done
for c in coaster driving; do "$ff" -v error -y -i "$dry/clips/$c.mp4" -vf scale=640:368 -c:v libx265 -x265-params log-level=none -crf 10 -pix_fmt yuv420p10le "$dry/t.mp4"; mv "$dry/t.mp4" "$dry/clips/$c.mp4"; done
(cd "$dry/clips" && sha256sum *.mp4 > SHA256SUMS)
export LD_LIBRARY_PATH="$dry/only-cuda" BBN_KERNELS="$build/kernels.bc" POCL_CACHE_DIR=/tmp/pocl BBN_DRY=1
echo "== CUDA without decoder and encoder"
"$dry/bbnvidia" card
"$dry/bbnvidia" denoise "$dry/clips/ride.mp4" "$dry/x.mp4" && exit 1
sh "$dry/compute.sh" 5
echo "== only the checks"
sh "$dry/compute.sh" check
echo "== a kernel stops, and a new context helps"
expect() { [ $status = "$1" ] || { echo "WRONG: status $1 was expected, not $status" >&2; exit 1; }; echo "exit status $status"; }
status=0
BBN_FAULT=bbn_denoise7:2 sh "$dry/compute.sh" check || status=$?
expect 4
echo "== a kernel stops, and only a new process helps"
status=0
BBN_SPOILT=1 BBN_FAULT=bbn_denoise3:9 sh "$dry/compute.sh" 5 || status=$?
expect 4
echo "== wrong kernels"
status=0
BBN_WRONG=1 sh "$dry/compute.sh" 5 || status=$?
expect 4
