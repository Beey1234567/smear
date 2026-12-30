#!/bin/bash
# Six short clips to listen to: listen.sh BBAAC CLIPS_DIR OUT_DIR [KBITS]
# For each one: the source, and the same through bbaac and through ffmpeg's encoder, decoded by ffmpeg.
set -eu
exe=$1 clips=$2 out=$3 kbits=${4:-128}
mkdir -p "$out"
t=$(mktemp -d)
for c in castanets:0 speech_two:2 singing:3 band:4 applause:5 guitar:2; do
  n=${c%:*} at=${c#*:}
  ffmpeg -v error -y -i "$clips/$n.wav" -bitexact "$t/in.wav"
  "$exe" encode "$t/in.wav" --bitrate "${kbits}k" -o "$t/ours.m4a"
  ffmpeg -v error -y -i "$t/in.wav" -c:a aac -b:a "${kbits}k" "$t/ffmpeg.m4a"
  # The whole clip is encoded and a piece of 10 s is kept, at the same place each time.
  ffmpeg -v error -y -i "$t/in.wav" -af "atrim=$at:$((at + 10)),asetpts=N/SR/TB" -bitexact "$out/$n-1-source.wav"
  ffmpeg -v error -y -i "$t/ours.m4a" -af "atrim=$at:$((at + 10)),asetpts=N/SR/TB" -c:a pcm_s16le -bitexact "$out/$n-2-ours.wav"
  ffmpeg -v error -y -i "$t/ffmpeg.m4a" -af "atrim=$at:$((at + 10)),asetpts=N/SR/TB" -c:a pcm_s16le -bitexact "$out/$n-3-ffmpeg.wav"
done
rm -r "$t"
