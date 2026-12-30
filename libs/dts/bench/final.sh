#!/bin/bash
# The times in docs/dts.md: final.sh BBDTS NEW_FFMPEG HOUR.dts HOUR_768.dts OUT_DIR screen|final [HOUR_WITH_PREDICTION.dts]
# Needs 2.8 GB of room in /dev/shm and nothing else running. The input is read from memory and the output written there.
set -eu
tool=$1 new=$2 out=$5 here=$(cd "$(dirname "$0")" && pwd)
speed="python3 $here/../../flac/bench/speed.py"
mkdir -p "$out"
if [ "$6" = screen ]; then
  cp "$3" /dev/shm/in.dts
  for f in ffmpeg "$new"; do
    $speed 2 "$out/screen.jsonl" "screen $(basename "$(dirname "$f")")" --ext .wav --in /dev/shm/in.dts \
      plain="$f -y -v error -i IN -c:a pcm_s16le OUT" \
      dts="$f -y -v error -f dts -i IN -c:a pcm_s16le OUT" \
      single="$f -y -v error -threads 1 -filter_threads 1 -core_only 1 -f dts -i IN -map 0:a:0 -c:a pcm_s16le OUT" \
      noflags="$f -y -v error -core_only 1 -f dts -i IN -c:a pcm_s16le -bitexact OUT"
  done
else
  for x in "$3" "$4"; do
    cp "$x" /dev/shm/in.dts
    $speed 10 "$out/decode.jsonl" "$(basename "$x")" --ext .wav --in /dev/shm/in.dts \
      bbdts="$tool decode IN -o OUT" bbdts-2="$tool decode IN --threads 2 -o OUT" bbdts-1="$tool decode IN --threads 1 -o OUT" \
      ffmpeg="ffmpeg -y -v error $BEST -i IN -c:a pcm_s16le OUT" ffmpeg-new="$new -y -v error $BEST -i IN -c:a pcm_s16le OUT"
    $speed 3 "$out/four.jsonl" "$(basename "$x"), four at once" --ext .wav --in /dev/shm/in.dts bbdts="$tool decode IN -o OUT" four="$here/four.sh ffmpeg IN OUT" four-new="$here/four.sh $new IN OUT"
    $speed 5 "$out/stereo.jsonl" "$(basename "$x"), to stereo" --ext .wav --in /dev/shm/in.dts bbdts="$tool decode IN --channels 2 -o OUT" ffmpeg="ffmpeg -y -v error $BEST -i IN -ac 2 -c:a pcm_s16le OUT"
  done
  if [ -n "${7:-}" ]; then
    cp "$7" /dev/shm/in.dts
    $speed 5 "$out/prediction.jsonl" "$(basename "$7")" --ext .wav --in /dev/shm/in.dts bbdts="$tool decode IN -o OUT" bbdts-1="$tool decode IN --threads 1 -o OUT" ffmpeg="ffmpeg -y -v error $BEST -i IN -c:a pcm_s16le OUT"
  fi
fi
rm -f /dev/shm/in.dts
