#!/bin/zsh
# Builds ./build/smear. Needs Xcode with the Metal toolchain and Blood 0.0.25.
set -e
cd "${0:A:h}/.."
BLOOD=${BLOOD:-blood}
mkdir -p build
xcrun metal -O2 -Wall -std=metal3.2 -mmacosx-version-min=15.0 -c native/kernels.metal -o build/kernels.air
xcrun metallib build/kernels.air -o build/kernels.metallib
xxd -i < build/kernels.metallib > native/kernels_metallib.inc
[ "$1" = kernels ] || $BLOOD build smear.main -o build/smear
