#!/bin/bash
# Four ffmpeg at once, each with a quarter of the hour and a file of its own: four.sh FFMPEG IN OUT. Nothing joins the files, and a raw
# stream cannot be cut exactly this way, so this is a limit for what several ffmpeg could do and not a command that does the job.
for i in 1 2 3; do "$1" -y -v error -f dts -ss $((i * 900)) -t 900 -i "$2" -c:a pcm_s16le "$3.$i.wav" & done
"$1" -y -v error -f dts -t 900 -i "$2" -c:a pcm_s16le "$3"
wait
rm -f "$3".[123].wav
