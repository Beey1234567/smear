#!/bin/zsh
# Builds an ffmpeg with SVT-AV1 for docs/encoders-mac.md in ~/smear/tools/ff3.
# The sources of ffmpeg 9.0.2 are already in tools/src; SVT-AV1 and CMake are fetched. Nothing is installed.
set -e
T=$HOME/smear/tools
P=$T/ff3
S=$T/src/svt
mkdir -p $S $P
cd $S
[ -d cmake ] || {
  curl -sSfLO https://github.com/Kitware/CMake/releases/download/v4.5.2/cmake-4.5.2-macos-universal.tar.gz
  curl -sSfLO https://github.com/Kitware/CMake/releases/download/v4.5.2/cmake-4.5.2-SHA-256.txt
  grep ' cmake-4.5.2-macos-universal.tar.gz$' cmake-4.5.2-SHA-256.txt | shasum -a 256 -c
  mkdir cmake && tar xzf cmake-4.5.2-macos-universal.tar.gz -C cmake --strip-components 1
}
[ -d svt-av1 ] || {
  curl -sSfLo svt.tar.gz https://gitlab.com/AOMediaCodec/SVT-AV1/-/archive/v4.3.0/SVT-AV1-v4.3.0.tar.gz
  shasum -a 256 svt.tar.gz
  mkdir svt-av1 && tar xzf svt.tar.gz -C svt-av1 --strip-components 1
}
[ -f $P/lib/libSvtAv1Enc.a ] || {
  cmake/CMake.app/Contents/bin/cmake -S svt-av1 -B obj -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DBUILD_APPS=OFF \
    -DBUILD_TESTING=OFF -DCMAKE_INSTALL_PREFIX=$P -DCMAKE_INSTALL_LIBDIR=lib
  cmake/CMake.app/Contents/bin/cmake --build obj -j 8
  cmake/CMake.app/Contents/bin/cmake --install obj
}
[ -d ffmpeg ] || { rsync -a --exclude '*.o' --exclude '*.a' --exclude '*.d' $T/src/ffmpeg-9.0.2/ ffmpeg; make -C ffmpeg distclean > /dev/null 2>&1 || true; }
cd ffmpeg
# in a shell without a profile Homebrew's pkg-config is not on the PATH
PC=${PKG_CONFIG:-$(command -v pkg-config || command -v pkgconf || echo /opt/homebrew/bin/pkg-config)}
PKG_CONFIG_PATH=$P/lib/pkgconfig:$T/ff2/lib/pkgconfig:/opt/homebrew/lib/pkgconfig ./configure --prefix=$P --cc=clang --pkg-config=$PC \
  --disable-doc --disable-ffplay --disable-shared --enable-static --enable-gpl --enable-version3 --enable-libx264 --enable-libvmaf \
  --enable-libsvtav1 --enable-videotoolbox --enable-neon --disable-autodetect --enable-zlib > configure.log 2>&1 || { tail -30 configure.log ffbuild/config.log; exit 1; }
make -j8 > make.log 2>&1 || { tail -30 make.log; exit 1; }
make install > /dev/null
$P/bin/ffmpeg -hide_banner -encoders 2>/dev/null | grep -E 'svt|x264|videotoolbox'
