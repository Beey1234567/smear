#!/bin/sh
# Builds the stand-in driver into libs/nvidia/build/stand-in. Needs PoCL, an OpenCL loader with headers, libavcodec with x264 and libffmpeg-nvenc-dev:
#   sudo apt-get install pocl-opencl-icd ocl-icd-opencl-dev libavcodec-dev libavutil-dev libffmpeg-nvenc-dev llvm-16
set -eu
cd "$(dirname "$0")"
out=../build/stand-in
mkdir -p "$out"
cc=${CC:-clang}
flags="-O2 -Wall -Wextra -Wno-missing-field-initializers -fPIC -shared -fvisibility=hidden"
$cc $flags cuda.c -o "$out/libcuda.so.1" -Wl,-soname,libcuda.so.1 -lOpenCL -lpthread
$cc $flags cuvid.c -o "$out/libnvcuvid.so.1" "$out/libcuda.so.1" -lavcodec -lavutil
$cc $flags encode.c -o "$out/libnvidia-encode.so.1" "$out/libcuda.so.1" -lavcodec -lavutil
echo "built $(cd "$out" && pwd)"
