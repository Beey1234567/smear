#!/bin/bash
# The timings of docs/vorbis.md: speed.sh BBVORBIS BBMKV DIR OUT.jsonl WHAT
# DIR is in memory and holds q4.ogg, q8.ogg, voice.ogg, q4.webm (an hour each) and ten.mkv (ten
# minutes of the same sound with H.264 pictures).
# WHAT: q4, q8, voice, webm, usual, side or aac. Ten runs in turn after one to warm up. Nothing else may run.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
tool=$(realpath "$1") bbmkv=$(realpath "$2") book=$(realpath -m "$4") what=$5
cd "$3"
ff="ffmpeg -nostdin -v error -y"
# Large steps from filter to encoder and to the file: the quickest setting of ffmpeg that was found.
large="-af asetnsamples=n=8192:p=0 -blocksize 4194304"
run() { python3 "$here/../../opus/bench/speed.py" 10 "$book" "$@"; }
case $what in
  q4) run "bbvorbis q4=$tool decode q4.ogg -o NEW.wav" "bbvorbis 1 thread q4=$tool decode q4.ogg --threads 1 -o NEW.wav" "oggdec q4=oggdec -Q -o NEW.wav q4.ogg" "ffmpeg q4=$ff -i q4.ogg $large NEW.wav" ;;
  q8) run "bbvorbis q8=$tool decode q8.ogg -o NEW.wav" "oggdec q8=oggdec -Q -o NEW.wav q8.ogg" "ffmpeg q8=$ff -i q8.ogg $large NEW.wav" ;;
  voice) run "bbvorbis voice=$tool decode voice.ogg -o NEW.wav" "oggdec voice=oggdec -Q -o NEW.wav voice.ogg" "ffmpeg voice=$ff -i voice.ogg $large NEW.wav" ;;
  webm) run "bbvorbis webm=$tool decode q4.webm -o NEW.wav" "ffmpeg webm=$ff -i q4.webm $large NEW.wav" ;;
  usual) run "bbvorbis q4=$tool decode q4.ogg -o NEW.wav" "ffmpeg usual q4=$ff -i q4.ogg NEW.wav" ;;
  # Four ffmpeg at once, a quarter of an hour each; the pieces are not joined.
  side) run "bbvorbis q4=$tool decode q4.ogg -o NEW.wav" "four ffmpeg q4=bash -c 'for i in 0 1 2 3; do $ff -ss \$((i * 900)) -t 900 -i q4.ogg $large /dev/shm/speed_part\$i.wav & done; wait; mv /dev/shm/speed_part0.wav NEW.wav; rm /dev/shm/speed_part?.wav'" ;;
  aac) run "bbmkv aac=$bbmkv mp4 ten.mkv --sound aac -o NEW.mp4" "ffmpeg aac fast=$ff -i ten.mkv -c:v copy -c:a aac -aac_coder fast -b:a 128k NEW.mp4" ;;
esac
