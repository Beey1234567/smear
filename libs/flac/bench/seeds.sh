#!/bin/bash
# Makes the small files that flac.fuzz damages: seeds.sh BBFLAC FLAC SOUNDS_DIR OUT_DIR
set -eu
exe=$1 flac=$2 sounds=$3 out=$4
mkdir -p "$out"
t=$(mktemp -d)
# cut SOUND START SECONDS RATE CHANNELS BITS
cut() { ffmpeg -v error -y -ss "$2" -t "$3" -i "$sounds/$1.wav" -ar "$4" -ac "$5" -c:a "pcm_$([ "$6" = 8 ] && echo u8 || echo s"$6"le)" -bitexact "$t/i.wav"; }
n=0
for f in "tune-band 60 0.3 44100 2 16" "tune-speech 30 0.6 16000 1 16" "tune-orchestra 90 0.15 48000 2 24" "tune-harpsichord 70 0.2 32000 1 24" \
         "tune-band 200 0.3 11025 2 8" "tune-orchestra 200 0.05 48000 2 32" "tune-band 100 0.1 48000 6 16" "tune-band 120 0.05 96000 8 24" "tune-speech 100 0.2 8000 1 8"; do
  set -- $f; n=$((n + 1))
  cut "$@"
  cp "$t/i.wav" "$out/sound$n.wav"
  "$exe" encode "$t/i.wav" --level $((n % 9)) -o "$out/bbflac$n.flac"
  "$flac" -s -f -8 --lax -b $((500 * n)) -o "$out/flac$n.flac" "$t/i.wav"
  "$flac" -s -f --lax -l 32 -b 1152 -r 0,8 -T TITLE=a -T "COMMENT=some text" -o "$out/long$n.flac" "$t/i.wav"
  "$flac" -s -f -0 --lax -b 64 -S 0.05s -P 100 -o "$out/short$n.flac" "$t/i.wav"
  [ "$6" = 8 ] || [ "$6" = 32 ] || ffmpeg -v error -y -i "$t/i.wav" -metadata title=b -frame_size $((300 * n)) -strict -2 -bitexact "$out/ffmpeg$n.flac"
done
# Silence, a tag in front, and no length.
ffmpeg -v error -y -f lavfi -i anullsrc=r=48000:cl=stereo -t 2 -c:a pcm_s16le -bitexact "$t/i.wav"
"$exe" encode "$t/i.wav" -o "$out/silence.flac"
"$flac" -s -c --endian=little --sign=signed --channels=2 --bps=16 --sample-rate=48000 --force-raw-format - < <(head -c 60000 "$out/sound1.wav") 2> /dev/null > "$out/pipe.flac"
rm -r "$t"
