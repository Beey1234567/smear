#!/bin/bash
# Peak memory of single runs, started from a small program so that nothing else is counted: memory.sh OUT.txt FILE.wav
# Needs BBFLAC and FLAC in the environment.
set -eu
out=$1 in=$2
one() { local n=$1; shift; /usr/bin/time -f "%M" -o /dev/shm/mem.txt "$@" 2> /dev/null; echo "$n: $(awk '{ printf "%.1f MB", $1 / 1024 }' /dev/shm/mem.txt)" | tee -a "$out"; }
cp "$in" /dev/shm/m.wav
one "bbflac encode" "$BBFLAC" encode /dev/shm/m.wav -o /dev/shm/m.flac
one "bbflac encode --level 8" "$BBFLAC" encode /dev/shm/m.wav --level 8 -o /dev/shm/m.flac
one "bbflac encode --threads 1" "$BBFLAC" encode /dev/shm/m.wav --threads 1 -o /dev/shm/m.flac
one "bbflac decode" "$BBFLAC" decode /dev/shm/m.flac -o /dev/shm/n.wav
one "bbflac decode --threads 1" "$BBFLAC" decode /dev/shm/m.flac --threads 1 -o /dev/shm/n.wav
one "flac -5 -j4" "$FLAC" -s -f -5 -j4 /dev/shm/m.wav -o /dev/shm/o.flac
one "flac -d" "$FLAC" -s -f -d /dev/shm/m.flac -o /dev/shm/n.wav
one "ffmpeg encode" ffmpeg -v error -y -i /dev/shm/m.wav /dev/shm/o.flac
one "ffmpeg decode, 8 threads" ffmpeg -v error -y -threads 8 -i /dev/shm/m.flac /dev/shm/n.wav
rm -f /dev/shm/m.wav /dev/shm/m.flac /dev/shm/n.wav /dev/shm/o.flac /dev/shm/mem.txt
