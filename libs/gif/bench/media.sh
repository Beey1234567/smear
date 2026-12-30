#!/bin/bash
# Makes the test clips with ffmpeg only. bash media.sh DIR
# Every clip is 12 s of 3840x2160 at 30 fps, H.264. Media is not kept in the repository.
set -e
mkdir -p "$1"; cd "$1"
FF="ffmpeg -hide_banner -loglevel error -nostdin -y"
X="-an -c:v libx264 -preset fast -g 60 -pix_fmt yuv420p"
FONT=$(fc-match -f '%{file}' 'DejaVu Sans Mono')

# A still picture with soft areas and fine detail: sums of sines for light and colour, a fractal for texture.
P='geq=r=clip(118+52*sin(X/271+1.3*sin(Y/190))+30*sin(Y/97+X/613)+14*sin(X/23+2*sin(Y/31))\,8\,247)'
P="$P:g=clip(112+44*sin(X/311+Y/420)+34*sin(Y/143)+12*sin(X/19-Y/27)\,8\,247)"
P="$P:b=clip(96+60*sin(Y/233+0.7)+26*sin(X/157-Y/510)+9*sin(X/29+Y/17)\,8\,247)"
$FF -f lavfi -i "color=black:s=2400x1350,format=rgb24,$P" -f lavfi -i "mandelbrot=s=2400x1350:start_x=-0.7436:start_y=0.1318:start_scale=0.006" \
  -filter_complex "[1]format=rgb24[m];[0][m]blend=all_mode=softlight:all_opacity=0.7" -frames:v 1 still.png

# 1. Camera: slow pan with hand shake over the still, noise made at 1080p so that it survives the reduction to 640.
$FF -loop 1 -r 30 -i still.png -t 12 -vf "rotate=0.01*sin(2*PI*t/3.1):c=gray,crop=1920:1080:x='100+22*t+9*sin(5.1*t)':y='130+7*t+8*sin(3.7*t)',noise=alls=22:allf=t:all_seed=11,gblur=sigma=0.6,scale=3840:2160" $X -b:v 50M -maxrate 60M -bufsize 100M camera.mp4

# 2. Screen recording: flat panels, text that scrolls in steps, a typed line, a window that opens.
for i in $(seq 1 90); do printf 'fn step_%02d(state: u64, input: [u8]) -> u64 { state + %d }\n' $i $((i*37%101)); done > code.txt
for i in $(seq 1 40); do printf 'src/module_%02d.txt\n' $i; done > files.txt
D="drawtext=fontfile=$FONT"
$FF -f lavfi -i "color=0x1e2030:s=3840x2160:r=30" -t 12 -vf "$D:textfile=code.txt:fontsize=44:line_spacing=18:fontcolor=0xd5daf0:x=900:y='140-62*floor(t*2)',drawbox=x=0:y=0:w=760:h=ih:color=0x282c40:t=fill,drawbox=x=0:y=0:w=iw:h=96:color=0x3a5fcd:t=fill,$D:text='project - editor':fontsize=48:fontcolor=white:x=40:y=22,$D:textfile=files.txt:fontsize=36:line_spacing=14:fontcolor=0x9aa5ce:x=60:y=140,drawbox=x=0:y='160+50*floor(t)':w=760:h=50:color=0x5fd38d@0.35:t=fill,drawbox=x=2100:y=700:w=1300:h=760:color=0xf5f5f5:t=fill:enable='between(t,4,9)',drawbox=x=2100:y=700:w=1300:h=80:color=0xe0563f:t=fill:enable='between(t,4,9)',$D:text='Save changes?':fontsize=64:fontcolor=0x222222:x=2200:y=900:enable='between(t,4,9)',$D:text='%{n}':fontsize=40:fontcolor=white:x=3600:y=26" $X -crf 16 screen.mp4

# 3. Saturated colours with moving gradients.
$FF -f lavfi -i "gradients=s=1920x1080:r=30:nb_colors=6:c0=0xff0040:c1=0xffd000:c2=0x00e060:c3=0x00b0ff:c4=0x6000ff:c5=0xff00c0:x0=100:y0=100:x1=1800:y1=1000:speed=0.012:type=linear:seed=5" \
  -f lavfi -i "gradients=s=1920x1080:r=30:nb_colors=3:c0=0x101060:c1=0xf0f0ff:c2=0x802000:speed=0.008:type=radial:seed=9" -t 12 \
  -filter_complex "[0]format=gbrp[a];[1]format=gbrp[b];[a][b]blend=all_mode=normal:all_opacity=0.75,scale=3840:2160" $X -crf 14 gradient.mp4

# 4. Mostly still: a fixed view with weak noise, one small thing that moves, a clock.
$FF -loop 1 -r 30 -i still.png -t 12 -filter_complex "color=0xf03020:s=90x90:r=30[c];[0]crop=1920:1080:240:135,noise=alls=3:allf=t:all_seed=3[b];[b][c]overlay=x='300+90*t':y='700+60*sin(3*t)':shortest=1,$D:text='%{pts\\:hms}':fontsize=40:fontcolor=white:x=1500:y=60,scale=3840:2160" $X -crf 20 still.mp4

# 5. The source of the 28 December measurement (same commands, without sound).
$FF -f lavfi -i mandelbrot=s=1920x1080:r=30:start_scale=0.8:end_pts=400 -f lavfi -i testsrc2=s=1920x1080:r=30 \
  -filter_complex "[0]format=yuv420p[a];[1]format=yuv420p[b];[a][b]blend=all_mode=average,scale=3840:2160,noise=alls=6:allf=t:all_seed=7" -t 12 $X -b:v 50M -maxrate 60M -bufsize 100M fractal.mp4

# Raw frames as both sides receive them.
for c in camera screen gradient still fractal; do
  $FF -i $c.mp4 -vf "fps=12,scale=640:360:flags=lanczos" -f rawvideo -pix_fmt rgb24 $c.rgb
  ls -l $c.mp4 $c.rgb
done
