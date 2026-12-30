#!/bin/bash
# Makes the small files that opus.fuzz damages: seeds.sh BBOPUS CLIPS_DIR OUT_DIR
set -eu
exe=$1 clips=$2 out=$3
mkdir -p "$out"
t=$(mktemp -d)
cut() { ffmpeg -v error -y -ss "${7:-3}" -t "$2" -i "$clips/$1.wav" -ar "$3" -ac "$4" -c:a "$5" -bitexact "$6"; }
n=0
for c in castanets speech_two guitar singing; do
  for ch in 1 2; do
    cut "$c" 0.6 48000 $ch pcm_s16le "$t/i.wav"
    for f in "2.5 64" "5 48" "10 24" "20 12" "20 16" "20 24" "20 32" "20 96" "40 20" "60 14" "60 28"; do
      set -- $f; n=$((n + 1))
      opusenc --quiet $([ $((n % 2)) = 0 ] && echo --speech || echo --music) --framesize "$1" --bitrate "$2" $([ $((n % 5)) = 0 ] && echo --expect-loss 20 || true) "$t/i.wav" "$out/opusenc$n.opus"
    done
    "$exe" encode "$t/i.wav" --bitrate 64k -o "$out/bbopus$n.opus" > /dev/null
    ffmpeg -v error -y -i "$t/i.wav" -c:a libopus -b:a 24k -application voip -fec 1 -packet_loss 20 -frame_duration 20 -bitexact "$out/fec$n.opus"
    ffmpeg -v error -y -i "$t/i.wav" -c:a libopus -b:a 48k -bitexact "$out/webm$n.webm"
    ffmpeg -v error -y -i "$t/i.wav" -c:a libopus -b:a 20k -frame_duration 60 -bitexact "$out/mka$n.mka"
  done
done
# A file with a gain, two streams one after another, one with pictures, and sorts that are refused.
cut piano 0.4 48000 2 pcm_s16le "$t/i.wav"
cut drums 0.3 48000 1 pcm_s16le "$t/j.wav"
opusenc --quiet "$t/i.wav" "$t/a.opus"; opusenc --quiet --speech --bitrate 16 "$t/j.wav" "$t/b.opus"
cat "$t/a.opus" "$t/b.opus" > "$out/two.opus"
ffmpeg -v error -y -f lavfi -i testsrc2=s=64x48:d=1 -i "$t/i.wav" -c:v libvpx -b:v 50k -c:a libopus -bitexact "$out/pictures.webm"
ffmpeg -v error -y -i "$t/i.wav" -ac 6 -c:a libopus -b:a 128k -bitexact "$out/six.opus"
cut castanets 0.15 48000 2 pcm_s16le "$out/a.wav"
cut speech_two 0.15 48000 1 pcm_s24le "$out/b.wav"
cut electronic 0.15 48000 2 pcm_f32le "$out/c.wav"
cut electronic 0.05 48000 1 pcm_s32le "$out/d.wav"
rm -r "$t"
