#!/bin/bash
# Makes the small files that aac.fuzz damages: seeds.sh BBAAC CLIPS_DIR OUT_DIR
set -eu
exe=$1 clips=$2 out=$3
mkdir -p "$out"
cut() { ffmpeg -v error -y -ss 3 -t "$2" -i "$clips/$1.wav" -ar "$3" -ac "$4" -c:a "$5" -bitexact "$6"; }
t=$(mktemp -d)
n=0
for c in castanets speech_two guitar electronic; do
  for f in "48000 2" "44100 1" "24000 2" "16000 1"; do
    set -- $f; n=$((n + 1))
    cut "$c" 0.7 "$1" "$2" pcm_s16le "$t/i.wav"
    ffmpeg -v error -y -i "$t/i.wav" -c:a aac -b:a $((40000 * $2)) -bitexact "$out/ffmpeg$n.m4a"
    ffmpeg -v error -y -i "$t/i.wav" -c:a aac -aac_coder fast -b:a $((60000 * $2)) -movflags +faststart -bitexact "$out/fast$n.m4a"
    fdkaac -S -G $((n % 3)) -b $((48000 * $2)) -o "$out/fdkaac$n.m4a" "$t/i.wav"
    faac -b $((48 * $2)) -o "$out/faac$n.m4a" "$t/i.wav" 2> /dev/null || true
    [ "$1" -lt 44100 ] || "$exe" encode "$t/i.wav" --bitrate $((56000 * $2)) -o "$out/bbaac$n.m4a"
  done
done
# The delay as the item iTunSMPB, alone and with an edit list.
for f in "piano 48000 2 0" "piano 48000 2 2" "bells 44100 1 0" "bells 44100 1 2" "guitar 32000 2 0" "guitar 22050 1 2"; do
  set -- $f
  cut "$1" 0.3 "$2" "$3" pcm_s16le "$t/i.wav"
  fdkaac -S -G "$4" -b $((40000 * $3)) -o "$out/item-$1-$2-$4.m4a" "$t/i.wav"
done
# Sorts that are refused, a file with pictures, one in fragments and one that was cut.
cut guitar 1 44100 2 pcm_s16le "$t/i.wav"
# HE-AAC comes from the FATE samples (fate.sh); the free encoders here do not make it.
ffmpeg -v error -y -i "$t/i.wav" -ac 6 -c:a aac -b:a 200k -bitexact "$out/six.m4a"
ffmpeg -v error -y -f lavfi -i testsrc2=s=64x48:d=1 -i "$t/i.wav" -c:v mpeg4 -c:a aac -b:a 96k -bitexact "$out/pictures.mp4"
ffmpeg -v error -y -i "$t/i.wav" -c:a aac -b:a 96k -movflags frag_keyframe+empty_moov -frag_duration 200000 -bitexact "$out/pieces.mp4"
ffmpeg -v error -y -ss 0.3 -i "$out/pictures.mp4" -c copy -bitexact "$out/cut.mp4"
cut castanets 0.15 48000 2 pcm_s16le "$out/a.wav"
cut speech_two 0.15 44100 1 pcm_s24le "$out/b.wav"
cut electronic 0.15 48000 2 pcm_f32le "$out/c.wav"
cut electronic 0.05 48000 1 pcm_s32le "$out/d.wav"
rm -r "$t"
