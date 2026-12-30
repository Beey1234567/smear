#!/bin/sh
# seeds.sh BBPRORES DIR: small files of all kinds for prores.fuzz
set -e
mkdir -p "$2"
F="ffmpeg -v error -nostdin -y -f lavfi -i"
P="testsrc2=s=150x70:r=25,format"
$F "$P=yuv422p10le" -frames:v 2 -c:v prores_ks -profile:v 3 "$2/ks_hq.mov"
$F "$P=yuv422p10le" -frames:v 3 -c:v prores_ks -profile:v 0 -mbs_per_slice 2 "$2/ks_proxy.mov"
$F "$P=yuv422p10le" -frames:v 2 -c:v prores_ks -profile:v 2 -flags +ildct -top 1 "$2/ks_fields.mov"
$F "$P=yuv422p10le" -frames:v 2 -c:v prores_aw -profile:v 1 "$2/aw_lt.mov"
$F "$P=yuva444p10le,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='mod(X*7+Y,1023)'" -frames:v 2 -c:v prores_ks -profile:v 4 -alpha_bits 16 "$2/ks_4444_alpha16.mov"
$F "$P=yuva444p10le" -frames:v 2 -c:v prores_ks -profile:v 5 -alpha_bits 8 -flags +ildct -top 0 "$2/ks_xq_alpha8_fields.mov"
for p in proxy hq 4444; do
    f=yuv422p10le; [ $p = 4444 ] && f=yuv444p10le
    $F "$P=$f" -frames:v 3 -f rawvideo "$2/in.raw"
    "$1" encode --size 150x70 --fps 25 --profile $p "$2/in.raw" -o "$2/our_$p.mov" 2>/dev/null
done
rm "$2/in.raw"
