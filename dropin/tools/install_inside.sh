#!/bin/sh
# Runs inside of a clean container; see install_test.sh.
set -eu
. /etc/os-release; echo "$PRETTY_NAME"
useradd -m someone
cp /a.tar.gz /home/someone/ && mkdir /home/someone/w && cp /media/a.mp4 /media/a.mkv /media/a.mp3 /media/s16.wav /media/a.flac /media/a.m4a /media/p.png /media/x_8.mp4 /media/v_8.webm /media/words.srt /media/s1.mkv /home/someone/w/ && chown -R someone /home/someone
cat > /tmp/before.sh <<'X'
set -eu
cd ~ && tar xzf a.tar.gz && ./smear-linux-x86_64/install.sh
for f in LICENSE THIRD_PARTY_NOTICES.md; do
    cmp "smear-linux-x86_64/$f" "$HOME/.local/share/doc/smear/$f"
done
export PATH=$HOME/.local/bin:$PATH SMEAR_SAY=1
cd w
n=0
job() { n=$((n+1)); smear -v error -y "$@" 2>err || { echo "job $n failed: $*"; cat err; exit 1; }; grep -q "done by smear" err || { echo "job $n was not done by smear: $*"; cat err; exit 1; }; echo "job $n: $*: $(cat err)"; }
job -i a.mp4 -c copy o1.mp4
job -ss 1 -i a.mp4 -t 2 -c copy o2.mp4
job -i a.mkv -c copy o3.mp4
job -i a.mp3 o4.wav
job -i s16.wav o5.flac
job -i s16.wav -c:a aac -b:a 128k o6.m4a
job -i a.m4a -ar 16000 -ac 1 o7.wav
job -ss 1 -i a.mp4 -frames:v 1 o8.png
job -i a.mp4 -vf fps=5,scale=160:-1 o9.gif
job -i p.png -q:v 2 o10.jpg
job -ss 1 -i x_8.mp4 -frames:v 1 o11.png
job -i v_8.webm -vf fps=1 o12_%d.png
job -i x_8.mp4 -frames:v 5 -f rawvideo o13.yuv
job -i words.srt o14.vtt
job -i s1.mkv -map 0:s:0 o15.srt
job -i a.mp4 -i words.srt -c copy -c:s mov_text o16.mp4
for f in o11.png o12_1.png o13.yuv o14.vtt o15.srt o16.mp4 o1.mp4 o2.mp4 o3.mp4 o4.wav o5.flac o6.m4a o7.wav o8.png o9.gif o10.jpg; do [ -s $f ]; done
ln -s smear ~/.local/bin/smear-probe
[ "$(smear-probe -v error -show_entries format=duration -of csv=p=0 a.mp4 2>err)" = 8.000000 ] && grep -q "done by smear" err
rm ~/.local/bin/smear-probe
if smear -i a.mp4 o.avi 2>err; then echo "there should be no ffmpeg yet"; exit 1; fi
echo "without ffmpeg: $(cat err)"
if smear -i https://127.0.0.1:9/a.mp4 -c copy o.mp4 2>err; then echo "there is no such server"; exit 1; fi
echo "https: $(cat err)"
X
su someone -c "sh /tmp/before.sh"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq ffmpeg >/dev/null 2>&1
ffmpeg -version | head -1
cat > /tmp/after.sh <<'X'
set -eu
export PATH=$HOME/.local/bin:$PATH SMEAR_SAY=1
cd ~/w
smear -v error -y -i a.mp4 -t 1 o.avi 2>&1 && [ -s o.avi ]
ffmpeg -v error -i o1.mp4 -f null - 2>&1 | grep . && exit 1
ffmpeg -v error -i o9.gif -f null - 2>&1 | grep . && exit 1
~/smear-linux-x86_64/install.sh --link-ffmpeg
hash -r; ffmpeg -v error -y -i a.mp3 p.wav 2>&1; ffmpeg -v error -y -i a.mp4 -t 1 p.avi 2>&1
~/smear-linux-x86_64/install.sh --link-ffprobe
hash -r; ffprobe -v error -show_entries stream=codec_name -of csv=p=0 a.mp4 2>&1; ffprobe -v error -show_entries frame=pts -read_intervals %+#1 -of csv=p=0 a.mp4 2>&1
~/smear-linux-x86_64/install.sh --remove
hash -r; [ ! -e ~/.local/bin/smear ] && [ ! -e ~/.local/bin/ffmpeg ] && [ ! -e ~/.local/bin/ffprobe ] && find ~/.local -type f | grep . && exit 1
command -v ffmpeg
X
su someone -c "sh /tmp/after.sh"
echo "all done"
