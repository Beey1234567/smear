#!/usr/bin/env bash
# Collects small files for the fuzzer: MP4 files, transport streams and playlists with their segments.
# Usage: make_seeds.sh BBHLS GEN_DIR FATE_DIR FATE_TS_DIR OUT_DIR
set -euo pipefail
tool=$1 gen=$2 fate=$3 fate_ts=$4 out=$5
mkdir -p "$out"
for f in "$gen"/* "$fate"/*; do
    if [ "$(stat -c %s "$f")" -lt 200000 ]; then cp "$f" "$out/m_$(basename "$f").mp4"; fi
done
for f in "$fate_ts"/*; do
    if [ "$(stat -c %s "$f")" -lt 300000 ]; then cp "$f" "$out/f_$(basename "$f").ts"; fi
done
a=$gen/h264_aac_front.mp4 h=$gen/hevc_aac_hvc1.mp4
ff() { ffmpeg -hide_banner -v error -nostdin -y "$@"; }
ff -i "$a" -t 1 -c copy "$out/a.ts"
ff -i "$h" -t 1 -c copy "$out/h.ts"
ff -i "$a" -t 1 -c copy -output_ts_offset 95443 "$out/wrap.ts"
ff -i "$a" -t 1 -c copy -muxrate 3M "$out/rate.ts"
ff -i "$a" -t 1 -c copy -pes_payload_size 0 "$out/pes.ts"
ff -i "$a" -t 1 -map 0:a -c copy "$out/sound.ts"
ff -i "$a" -t 0.6 -c copy "$out/part.ts"
cat "$out/part.ts" "$out/part.ts" > "$out/two.ts"
rm "$out/part.ts"
hls="-c copy -f hls -hls_time 1 -hls_playlist_type vod"
mkdir -p "$out/p_ts" "$out/p_fmp4" "$out/b_ts"
ff -i "$a" -t 2 $hls "$out/p_ts/index.m3u8"
ff -i "$a" -t 2 $hls -hls_segment_type fmp4 "$out/p_fmp4/index.m3u8"
ff -i "$a" -t 2 $hls -hls_flags single_file "$out/b_ts/index.m3u8"
"$tool" make "$a" --seconds 2 --ts -o "$out/o_ts"
"$tool" make "$a" --seconds 2 --fmp4 -o "$out/o_fmp4"
ls "$out" | wc -l
