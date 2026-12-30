#!/bin/bash
# Makes the small files that vorbis.fuzz damages: seeds.sh CLIPS_DIR OUT_DIR
set -eu
clips=$1 out=$2 here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
t=$(mktemp -d)
n=0
for c in castanets speech_two guitar singing; do
  for f in "8000 1 0" "22050 1 3" "44100 2 -1" "44100 2 5" "48000 2 9" "48000 6 2" "96000 2 4"; do
    set -- $f; n=$((n + 1))
    ffmpeg -v error -y -ss 3 -t 0.5 -i "$clips/$c.wav" -ar "$1" -ac "$2" -bitexact "$t/i.wav"
    oggenc -Q -q "$3" -o "$out/oggenc$n.ogg" "$t/i.wav" 2> /dev/null
  done
  ffmpeg -v error -y -ss 3 -t 0.4 -i "$clips/$c.wav" -ac 2 -c:a vorbis -strict -2 -bitexact "$out/ffmpeg$n.ogg"
  ffmpeg -v error -y -i "$out/oggenc$n.ogg" -c copy -bitexact "$out/a$n.webm"
  mkvmerge -q -o "$out/b$n.mkv" "$out/oggenc$((n - 3)).ogg"
done
cat "$out/oggenc3.ogg" "$out/oggenc4.ogg" > "$out/two.ogg"
ffmpeg -v error -y -f lavfi -i testsrc2=s=64x48:d=1 -i "$out/oggenc3.ogg" -c:v libvpx -b:v 50k -c:a copy -bitexact "$out/pictures.webm"
rm -r "$t"
# Made-up streams, the small ones.
for k in any floor0 floor1 trim chain paged; do python3 "$here/make_streams.py" "$out" 9000 24 $k; done
find "$out" -name '*-0*.ogg' -size +12k -delete
ls "$out" | wc -l
