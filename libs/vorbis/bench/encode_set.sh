#!/bin/bash
# Encodes clips with the encoders at hand, for the comparison with libvorbis: encode_set.sh CLIPS_DIR OUT_DIR
# All rates from 8 to 192 kHz, all qualities, 1 to 8 channels, bounded rates, ffmpeg's own encoder; six seconds each.
set -u
clips=$1 out=$2
mkdir -p "$out"
all=("$clips"/*.wav)
n=0
job() { while [ "$(jobs -rp | wc -l)" -ge 4 ]; do wait -n; done; "$@" & }
one() { # name, rate, channels, options of oggenc
  local name=$1 rate=$2 ch=$3 clip=$4; shift 4
  local w; w=$(mktemp /dev/shm/enc.XXXXXX)
  if [ "$ch" -gt 2 ]; then
    # Other channels are the same clip, later and softer.
    local f="" c; for ((c = 0; c < ch; c++)); do f+="${f:+|}c$c=$(awk "BEGIN{print 0.9 - 0.1 * $c}")*c$((c % 2))"; done
    ffmpeg -nostdin -v error -y -t 6 -i "$clip" -af "pan=${ch}c|$f" -ar "$rate" -bitexact -f wav "$w"
  else
    ffmpeg -nostdin -v error -y -t 6 -i "$clip" -ac "$ch" -ar "$rate" -bitexact -f wav "$w"
  fi
  oggenc -Q "$@" -o "$out/$name.ogg" "$w" 2> /dev/null || rm -f "$out/$name.ogg"
  rm -f "$w"
}
next() { n=$((n + 1)); clip=${all[$((n % ${#all[@]}))]}; }
for rate in 8000 11025 16000 22050 32000 44100 48000 96000 192000; do
  for ch in 1 2; do for q in 0 5 9; do next; job one "r$rate-c$ch-q$q" $rate $ch "$clip" -q $q; done; done
done
for q in -1 1 2 3 4 6 7 8 10; do next; job one "r44100-c2-q$q" 44100 2 "$clip" -q $q; done
for ch in 3 4 5 6 7 8; do for q in 1 6; do next; job one "r48000-c$ch-q$q" 48000 $ch "$clip" -q $q; done; done
next; job one bounded-64 44100 2 "$clip" --managed -b 64 -m 48 -M 80
next; job one bounded-128 44100 2 "$clip" --managed -b 128 -m 128 -M 128
next; job one bounded-256 48000 2 "$clip" --managed -b 256
for b in 64k 128k 320k; do
  next; job ffmpeg -nostdin -v error -y -t 6 -i "$clip" -ac 2 -ar 44100 -c:a vorbis -strict -2 -b:a $b "$out/ffmpeg-$b.ogg"
done
wait
ls "$out" | wc -l
