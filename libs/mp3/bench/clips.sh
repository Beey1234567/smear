#!/bin/bash
# The ten-second clips for the quality tests: clips.sh RECORDINGS_DIR TUNING_DIR UNSEEN_DIR
# The recordings are those of results/recordings.json, under the names there.
r=$1 a=$2 b=$3; mkdir -p "$a" "$b"
cut() { ffmpeg -nostdin -v error -y -ss "$2" -t 10 -i "$r"/$1 -ar 48000 -ac "${5:-2}" -c:a pcm_s16le "$3/$4.wav"; }
while read -r file at_a at_b name channels; do
  [ "$at_a" = - ] || cut "$file" "$at_a" "$a" "$name" "$channels"
  [ "$at_b" = - ] || cut "$file" "$at_b" "$b" "$name" "$channels"
done <<'LIST'
Rep*.flac 5 22 speech_roby
Haley*.flac 30 150 speech_stevens
What_is*.flac 40 200 speech_vagrant_mono 1
Interview*.flac 20 120 speech_vex
Satie*.flac 20 60 guitar_satie
Satie*.flac 100 - guitar_satie_quiet
Digitally*.flac 8 21 percussion
Drozerix*.flac 40 90 electronic_drozerix
Drozerix*.flac - 10 electronic_drozerix_start
Legend*.flac 60 250 guitar_leyenda
Pop_Rock*.flac 60 120 pop_guitars_sax
01_last*.flac 90 210 song_last_ring
01_last*.flac - 20 song_last_ring_start
Swan*.flac 200 340 orchestra_swan
Swan*.flac - 60 orchestra_swan_early
C418*.flac 60 130 electronic_c418
Aisa*.flac 40 150 violin
LIST
