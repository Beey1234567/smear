#!/usr/bin/env bash
# Makes the clips for the speed tables of docs/h264more.md:
#
#     bash speed_clips.sh FILMS CONFORMANCE OUT
#
# FILMS holds big_buck_bunny_1080p_h264.mov, tears_of_steel_1080p.mov, Sintel.2010.1080p.mkv, bbb_sunflower_1080p_60fps_normal.mp4 and
# bbb_sunflower_2160p_30fps_normal.mp4 from https://download.blender.org, all under CC BY 3.0 by the Blender Foundation. CONFORMANCE holds unpacked archives
# of the JVT suite. Needs ffmpeg with libx264.
set -euo pipefail
films="$1"
suite="$2"
mkdir -p "$3"
cd "$3"

make() { ffmpeg -v error -nostdin -y "$@"; }
bunny="$films/big_buck_bunny_1080p_h264.mov"
steel="$films/tears_of_steel_1080p.mov"
sintel="$films/Sintel.2010.1080p.mkv"
sunflower="$films/bbb_sunflower_1080p_60fps_normal.mp4"
large="$films/bbb_sunflower_2160p_30fps_normal.mp4"

# Two pictures of the film become the two fields of one frame.
weave="tinterlace=interleave_top,setfield=tff"
interlaced=(-flags +ilme+ildct -x264-params tff=1)
x264=(-an -c:v libx264 -preset medium)

make -ss 60 -i "$sunflower" -frames:v 300 -vf "$weave" "${x264[@]}" -crf 20 "${interlaced[@]}" hdi-sunflower.mp4
make -ss 100 -i "$bunny" -frames:v 300 -vf "$weave" "${x264[@]}" -crf 20 "${interlaced[@]}" hdi-bunny.mp4
make -ss 300 -i "$steel" -frames:v 300 -vf "crop=1920:800,pad=1920:1088,crop=1920:1080,$weave" "${x264[@]}" -b:v 15M "${interlaced[@]}" hdi-steel.mp4
make -ss 400 -i "$sintel" -frames:v 300 -vf "crop=1920:816,$weave" "${x264[@]}" -crf 19 "${interlaced[@]}" hdi-sintel.mp4

make -ss 60 -i "$large" -frames:v 300 -vf "scale=1920:1080:flags=lanczos,format=yuv420p10le" "${x264[@]}" -crf 19 hd10-sunflower.mp4
make -ss 500 -i "$steel" -frames:v 300 -vf format=yuv420p10le "${x264[@]}" -crf 17 hd10-steel.mp4
make -ss 200 -i "$bunny" -frames:v 300 -vf format=yuv420p10le "${x264[@]}" -crf 18 hd10-bunny.mp4
make -ss 30 -i "$large" -frames:v 100 -vf format=yuv420p10le "${x264[@]}" -crf 19 uhd10-sunflower.mp4

make -ss 90 -i "$large" -frames:v 300 -vf "scale=1920:1080:flags=lanczos,format=yuv422p" "${x264[@]}" -crf 19 hd422-sunflower.mp4
make -ss 600 -i "$steel" -frames:v 300 -vf format=yuv422p "${x264[@]}" -crf 18 hd422-steel.mp4
make -ss 120 -i "$large" -frames:v 300 -vf "scale=1920:1080:flags=lanczos,format=yuv422p10le" "${x264[@]}" -crf 19 hd422x10-sunflower.mp4
make -ss 500 -i "$sintel" -frames:v 300 -vf format=yuv422p10le "${x264[@]}" -crf 18 hd422x10-sintel.mp4

# Every picture intra, as many cameras write them.
make -ss 60 -i "$sunflower" -frames:v 120 -vf "$weave,format=yuv422p10le" "${x264[@]}" -g 1 -b:v 100M "${interlaced[@]}" cam-sunflower.mp4
make -ss 500 -i "$steel" -frames:v 120 -vf format=yuv422p10le "${x264[@]}" -g 1 -b:v 100M cam-steel.mp4

repeat() { for _ in $(seq "$2"); do cat "$3"; done > "$1"; }
repeat sdf-weights.h264 25 "$suite/AVCv1/cabac_mot_fld0_full/camp_mot_fld0_full.26l"
repeat sdf-cavlc.h264 25 "$suite/AVCv1/CVMP_MOT_FLD_L30_B/CVMP_MOT_FLD_L30_B.26l"
repeat sdf-both.h264 25 "$suite/AVCv1/cabac_mot_picaff0_full/camp_mot_picaff0_full.26l"
repeat cif-field.h264 5 "$suite/FRExt/HPCAFL_BRCM_C/HPCAFL_BRCM_C.264"
