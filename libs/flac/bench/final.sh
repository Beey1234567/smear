#!/bin/bash
# The timings of the report: final.sh screen|encode|decode RUNS OUT_DIR SOUND ...
# Needs in the environment: BBFLAC, SOUNDS (a folder with the files of material.py), FLAC (version 1.5), FLACB (the same built with
# another compiler), FLAC143 (the version of Ubuntu) and FFNEW (a new ffmpeg). Nothing else may run. Files lie in /dev/shm.
set -eu
what=$1 runs=$2 out=$3
shift 3
here=$(cd "$(dirname "$0")" && pwd)
B=$BBFLAC F=$FLAC G=$FLAC143 N=$FFNEW
mkdir -p "$out"
for s in "$@"; do
  cp "$SOUNDS/$s.wav" /dev/shm/in.wav
  if [ "$what" = screen ]; then
    # Which settings of the others are the quickest?
    a=()
    for o in "-0 -b 4096" "-0 -b 16384 --lax" "-1 -b 4096" "-1 -b 4096 -r 0" "-1 -b 8192 --lax" "-1 -b 16384 --lax" "-1 -b 4096 --no-seektable --no-padding" "-2 -b 4096" "-0" "-3" "-4" "-5" "-6"; do
      a+=("flac $o -j4=$F -s -f $o -j4 IN -o OUT")
    done
    for o in "-1 -b 4096" "-3" "-4" "-5"; do a+=("flac $o -j4 without MD5=$F -s -f $o -j4 --no-md5-sum IN -o OUT"); done
    for j in 2 3 5 8; do a+=("flac -1 -b 4096 -j$j=$F -s -f -1 -b 4096 -j$j IN -o OUT"); done
    a+=("other build, -1 -b 4096 -j4=$FLACB -s -f -1 -b 4096 -j4 IN -o OUT" "other build, -4 -j4=$FLACB -s -f -4 -j4 IN -o OUT")
    python3 "$here/speed.py" "$runs" "$out/screen.jsonl" "$s" --in /dev/shm/in.wav "${a[@]}" | tee -a "$out/screen.txt"
  elif [ "$what" = encode ]; then
    python3 "$here/speed.py" "$runs" "$out/encode.jsonl" "$s" --in /dev/shm/in.wav \
      "bbflac=$B encode IN -o OUT" \
      "flac -0 -b 16384 --lax -j4=$F -s -f -0 -b 16384 --lax -j4 IN -o OUT" "flac -1 -b 4096 -j4=$F -s -f -1 -b 4096 -j4 IN -o OUT" \
      "flac -2 -b 4096 -j4=$F -s -f -2 -b 4096 -j4 IN -o OUT" "flac -4 -j4=$F -s -f -4 -j4 IN -o OUT" "flac -5 -j4=$F -s -f -5 -j4 IN -o OUT" \
      "flac (clang) -4 -j4=$FLACB -s -f -4 -j4 IN -o OUT" \
      "bbflac --no-md5=$B encode IN --no-md5 -o OUT" \
      "flac -1 -b 4096 -j4 --no-md5-sum=$F -s -f -1 -b 4096 -j4 --no-md5-sum IN -o OUT" "flac -3 -j4 --no-md5-sum=$F -s -f -3 -j4 --no-md5-sum IN -o OUT" \
      "flac -4 -j4 --no-md5-sum=$F -s -f -4 -j4 --no-md5-sum IN -o OUT" "flac -5 -j4 --no-md5-sum=$F -s -f -5 -j4 --no-md5-sum IN -o OUT" | tee -a "$out/encode.txt"
  elif [ "$what" = one ]; then
    # Programs and settings with one thread, and other levels of ours.
    python3 "$here/speed.py" "$runs" "$out/one.jsonl" "$s" --in /dev/shm/in.wav \
      "bbflac --threads 1=$B encode IN --threads 1 -o OUT" "bbflac --threads 2=$B encode IN --threads 2 -o OUT" "bbflac --threads 3=$B encode IN --threads 3 -o OUT" \
      "bbflac --level 0=$B encode IN --level 0 -o OUT" "bbflac --level 8=$B encode IN --level 8 -o OUT" "flac -8 -j4=$F -s -f -8 -j4 IN -o OUT" \
      "flac 1.4.3 -5=$G -s -f -5 IN -o OUT" "ffmpeg level 0=ffmpeg -v error -y -i IN -compression_level 0 OUT" "ffmpeg=ffmpeg -v error -y -i IN OUT" | tee -a "$out/one.txt"
  else
    # ffmpeg writes 16 bits if it is not told otherwise.
    C=pcm_s16le
    [ "$s" = orchestra24 ] && C=pcm_s24le
    # The same file for all: made by flac at its usual level.
    "$F" -s -f -5 -j4 /dev/shm/in.wav -o /dev/shm/in.flac
    rm /dev/shm/in.wav
    python3 "$here/speed.py" "$runs" "$out/decode.jsonl" "$s" --ext .wav --in /dev/shm/in.flac \
      "bbflac=$B decode IN -o OUT" "flac -d=$F -d -s -f IN -o OUT" "ffmpeg 8 threads=ffmpeg -v error -y -threads 8 -i IN -c:a $C OUT" "ffmpeg 16 threads=ffmpeg -v error -y -threads 16 -i IN -c:a $C OUT" \
      "new ffmpeg 8 threads=$N -v error -y -threads 8 -i IN -c:a $C OUT" "new ffmpeg 16 threads=$N -v error -y -threads 16 -i IN -c:a $C OUT" | tee -a "$out/decode.txt"
    rm /dev/shm/in.flac
  fi
  rm -f /dev/shm/in.wav
done
