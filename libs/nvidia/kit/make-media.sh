#!/bin/sh
# Makes the clips for the test kit, so that no paid minute goes into it. Usage: make-media.sh FOLDER [FFMPEG]
#
# Only the parts that are needed are fetched. Sources and licences:
#   ride dancers coaster driving   Netflix Open Content, "Chimera", CC BY 4.0
#   tears                          "Tears of Steel", (CC) Blender Foundation, mango.blender.org, CC BY 3.0
#
# noisy-*.mp4   1080p, 8 bits, H.264, with artificial noise on top of the camera's own
# hdr-*.mp4     3840x2160, 10 bits, HEVC, BT.2020 with PQ, 45 Mbit/s
# clean-*.mp4   the noisy ones without the artificial noise, as a reference to judge the result
set -eu
out=$1
ff=${2:-ffmpeg}
net=http://download.opencontent.netflix.com.s3.amazonaws.com/Chimera/Chimera_DCI4k5994p_HDR_P3PQ.mp4
tos=https://download.blender.org/demo/movies/ToS/tears_of_steel_1080p.mov.zip
mkdir -p "$out"
cd "$out"
p3="crop=3840:2160,setparams=color_primaries=smpte432:color_trc=smpte2084:colorspace=bt709:range=tv"
sdr="$p3,zscale=w=1920:h=1080:t=linear:npl=200,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
hdr="$p3,zscale=p=bt2020:m=bt2020nc:t=smpte2084:r=tv,format=yuv420p10le"
noise="noise=c0s=14:c1s=8:c2s=8:allf=t"
tags="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"

noisy() { # name, second, source, filter, frames, bit rate in Mbit/s
  [ -s "noisy-$1.mp4" ] && return 0
  "$ff" -v error -nostdin -y -ss "$2" -i "$3" -map 0:v:0 -an -sn -vf "$4" -frames:v "$5" -c:v libx264 -preset veryfast -crf 4 -g 60 $tags "best.part.mp4"
  "$ff" -v error -nostdin -y -i best.part.mp4 -vf "$noise" -c:v libx264 -preset veryfast -b:v "$6M" -maxrate "$6M" -bufsize "$6M" -g 60 -bf 2 $tags "noisy-$1.part.mp4"
  "$ff" -v error -nostdin -y -i best.part.mp4 -c:v libx264 -preset medium -crf 12 -g 60 $tags "clean-$1.part.mp4"
  rm best.part.mp4
  mv "clean-$1.part.mp4" "clean-$1.mp4"; mv "noisy-$1.part.mp4" "noisy-$1.mp4"
}
hdr() { # name, second, frames
  [ -s "hdr-$1.mp4" ] && return 0
  "$ff" -v error -nostdin -y -ss "$2" -i "$net" -map 0:v:0 -an -sn -vf "$hdr" -frames:v "$3" -c:v libx265 -preset superfast -b:v 45M -tag:v hvc1 \
    -x265-params "log-level=error:keyint=60:min-keyint=60:scenecut=0:open-gop=0:bframes=3:hdr10=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:range=limited:max-cll=1000,400:master-display=G(8500,39850)B(6550,2300)R(35400,14600)WP(15635,16450)L(10000000,1)" \
    -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc -color_range tv "hdr-$1.part.mp4"
  mv "hdr-$1.part.mp4" "hdr-$1.mp4"
}
noisy ride 810 "$net" "$sdr" 480 40
noisy dancers 440 "$net" "$sdr" 480 40
if [ ! -s noisy-tears.mp4 ]; then
  curl -sSf -o tears.zip "$tos"
  unzip -p tears.zip '*.mov' > tears.mov
  rm tears.zip
fi
noisy tears 306 tears.mov "format=yuv420p" 480 16
rm -f tears.mov
hdr coaster 671 480
hdr driving 1457 480
sha256sum noisy-*.mp4 clean-*.mp4 hdr-*.mp4 > SHA256SUMS
