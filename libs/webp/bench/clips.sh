#!/bin/bash
# Makes the raw clips for bench.py: every fifth picture, 60 of each (55 of bunny), as RAW/CLIP.yuv and RAW/CLIP.rgb.
#   bash clips.sh MEDIA RAW     MEDIA is a folder filled by libs/frames/bench/media.sh
# Films: Tears of Steel (mango.blender.org), Big Buck Bunny (www.bigbuckbunny.org), Sintel (durian.blender.org), all
# (CC) Blender Foundation, CC BY 3.0. The first 260 MB of the packed Sintel are loaded.
set -e
M=$1; R=$2; mkdir -p "$R"
FF="ffmpeg -v error -nostdin -y"
OUT="-map 0:v:0 -vf select='not(mod(n\,5))' -fps_mode passthrough -frames:v 60"
RAWYUV="-pix_fmt yuv420p -f rawvideo"
for c in pattern fractal noise screen steel bunny; do
  $FF -i $M/$c.mp4 $OUT $RAWYUV $R/$c.yuv
  $FF -i $M/$c.mp4 $OUT -pix_fmt rgb24 -f rawvideo $R/$c.rgb
done
[ -f $M/sintel_part.mkv ] || curl -s -r 0-260000000 https://download.blender.org/durian/movies/Sintel.2010.1080p.mkv.zip | funzip > $M/sintel_part.mkv || true
$FF -ss 400 -i $M/steel_film.mov $OUT $RAWYUV $R/steel2.yuv
$FF -ss 480 -i $M/bunny_film.mp4 $OUT $RAWYUV $R/bunny2.yuv
$FF -ss 100 -i $M/sintel_part.mkv $OUT $RAWYUV $R/sintel.yuv
# A desktop with text that scrolls and a film in a window.
FONT=$(fc-match -f '%{file}' 'DejaVu Sans')
$FF -f lavfi -i "color=0xf3f4f6:s=1920x1080:r=25" -ss 480 -i $M/bunny_film.mp4 -filter_complex "[1:v]scale=960:540[v];[0:v]drawbox=x=0:y=0:w=iw:h=64:color=0x202124:t=fill,drawtext=fontfile=$FONT:text='Release notes and other things to read':fontsize=30:fontcolor=white:x=24:y=16,drawtext=fontfile=$FONT:textfile=$M/code.txt:fontsize=19:line_spacing=8:fontcolor=0x222222:x=40:y='100-20*floor(t*3)'[b];[b][v]overlay=900:260,select='not(mod(n,5))'[o]" -map "[o]" -fps_mode passthrough -frames:v 60 $RAWYUV $R/desk.yuv
for c in steel2:1920x800 bunny2:1920x1080 sintel:1920x818 desk:1920x1080; do
  $FF -f rawvideo -pix_fmt yuv420p -s ${c#*:} -i $R/${c%:*}.yuv -pix_fmt rgb24 -f rawvideo $R/${c%:*}.rgb
done
