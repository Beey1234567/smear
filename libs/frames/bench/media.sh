#!/bin/bash
# Makes the test clips: 1920x1080, H.264, up to 300 frames. bash media.sh DIR
# Four are generated with ffmpeg, two are cut without re-encoding from open films:
#   steel:  Tears of Steel, live action with effects, (CC) Blender Foundation, mango.blender.org, CC BY 3.0
#   bunny:  Big Buck Bunny, animation, (CC) Blender Foundation, www.bigbuckbunny.org, CC BY 3.0
# Media is not kept in the repository; the checksums are.
set -e
mkdir -p "$1"; cd "$1"
FF="ffmpeg -hide_banner -loglevel error -nostdin -y"
X="-an -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p -frames:v 300"
FONT=$(fc-match -f '%{file}' 'DejaVu Sans Mono')
S="s=1920x1080:r=30"

$FF -f lavfi -i "testsrc2=$S" $X pattern.mp4
$FF -f lavfi -i "mandelbrot=$S" $X fractal.mp4
$FF -f lavfi -i "testsrc2=$S" -vf "noise=alls=20:allf=t:all_seed=7" $X noise.mp4

# Screen recording: flat panels, text that scrolls in steps, a window that opens, a frame counter.
for i in $(seq 1 90); do printf 'fn step_%02d(state: u64, input: [u8]) -> u64 { state + %d }\n' $i $((i*37%101)); done > code.txt
for i in $(seq 1 40); do printf 'src/module_%02d.txt\n' $i; done > files.txt
D="drawtext=fontfile=$FONT"
$FF -f lavfi -i "color=0x1e2030:$S" -vf "$D:textfile=code.txt:fontsize=22:line_spacing=9:fontcolor=0xd5daf0:x=450:y='70-31*floor(t*2)',drawbox=x=0:y=0:w=380:h=ih:color=0x282c40:t=fill,drawbox=x=0:y=0:w=iw:h=48:color=0x3a5fcd:t=fill,$D:text='project - editor':fontsize=24:fontcolor=white:x=20:y=11,$D:textfile=files.txt:fontsize=18:line_spacing=7:fontcolor=0x9aa5ce:x=30:y=70,drawbox=x=0:y='80+25*floor(t)':w=380:h=25:color=0x5fd38d@0.35:t=fill,drawbox=x=1050:y=350:w=650:h=380:color=0xf5f5f5:t=fill:enable='between(t,4,9)',drawbox=x=1050:y=350:w=650:h=40:color=0xe0563f:t=fill:enable='between(t,4,9)',$D:text='Save changes?':fontsize=32:fontcolor=0x222222:x=1100:y=450:enable='between(t,4,9)',$D:text='%{n}':fontsize=20:fontcolor=white:x=1800:y=13" $X screen.mp4

# The films. The archives are fetched once; the cut starts at a key frame and copies 300 frames.
get() { [ -f "$2" ] || { curl -sSfL -o "$2.zip" "$1"; unzip -p "$2.zip" > "$2.part"; mv "$2.part" "$2"; rm "$2.zip"; }; }
get https://download.blender.org/demo/movies/ToS/tears_of_steel_1080p.mov.zip steel_film.mov
get https://download.blender.org/demo/movies/BBB/bbb_sunflower_1080p_30fps_normal.mp4.zip bunny_film.mp4
$FF -ss 150 -i steel_film.mov -map 0:v:0 -c copy -frames:v 300 steel.mp4
$FF -ss 200 -i bunny_film.mp4 -map 0:v:0 -c copy -frames:v 300 bunny.mp4
for c in pattern fractal noise screen steel bunny; do ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=codec_name,width,height,pix_fmt,nb_read_frames -of csv=p=0 $c.mp4; done
sha256sum pattern.mp4 fractal.mp4 noise.mp4 screen.mp4 steel.mp4 bunny.mp4 > media-sha256.txt
echo MEDIA DONE
