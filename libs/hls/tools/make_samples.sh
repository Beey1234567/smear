#!/bin/bash
# Makes transport streams and playlists from the MP4 files that libs/mp4/tools/make_samples.sh writes.
# Usage: make_samples.sh DIR_WITH_MP4 OUT_DIR
set -eu
gen=$1
out=$2
mkdir -p "$out"
ff() { ffmpeg -hide_banner -v error -y "$@"; }
for f in "$gen"/*; do
  name=$(basename "$f"); name=${name%.*}
  video=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$f" | tr -d ,)
  audio=$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$f" | tr -d ,)
  maps=()
  [ "$video" = h264 ] || [ "$video" = hevc ] && maps+=(-map 0:v:0)
  [ "$audio" = aac ] && maps+=(-map 0:a:0)
  [ ${#maps[@]} -eq 0 ] && continue
  ff -i "$f" "${maps[@]}" -c copy "$out/$name.ts" || rm -f "$out/$name.ts"
done
A="$gen/h264_aac_front.mp4"
H="$gen/hevc_aac_hvc1.mp4"
# Other packet sizes and other ways to place the times.
ff -i "$A" -c copy -mpegts_m2ts_mode 1 "$out/blu_ray.m2ts"
ff -i "$A" -c copy -pes_payload_size 0 "$out/one_frame_per_pes.ts"
ff -i "$A" -c copy -muxrate 3M "$out/constant_rate.ts"
ff -i "$A" -c copy -output_ts_offset 95440 "$out/clock_wraps.ts"
ff -i "$H" -c copy -output_ts_offset 95440 "$out/clock_wraps_hevc.ts"
ff -i "$A" -map 0:v -map 0:a -map 0:v -map 0:a -c copy -program program_num=5:st=0:st=1 -program program_num=9:st=2:st=3 "$out/two_programs.ts"
ff -i "$A" -map 0:a -map 0:v -c copy "$out/sound_first.ts"
ff -i "$A" -c:v copy -c:a ac3 "$out/other_sound.ts"
# A packet of 204 bytes has 16 bytes of parity behind it.
python3 -I - "$out/h264_aac_front.ts" "$out/parity.ts" <<'E'
import sys
d = open(sys.argv[1], "rb").read()
open(sys.argv[2], "wb").write(b"".join(d[i:i + 188] + bytes(16) for i in range(0, len(d), 188)))
E
# Recordings put together without a mark: the clock starts anew.
cat "$out/h264_aac_front.ts" "$out/h264_aac_front.ts" > "$out/two_in_one.ts"
cat "$out/clock_wraps.ts" "$out/ntsc_44100.ts" > "$out/two_kinds.ts"
hls() { mkdir -p "$out/$1"; shift; }
for kind in h264_aac_front h264_no_b ntsc_44100 audio_only hevc_aac_hvc1 all_key; do
  f=$(ls "$gen/$kind".*)
  for form in ts fmp4; do
    d="$out/$kind.$form.hls"; mkdir -p "$d"
    [ $form = ts ] && [ $kind = hevc_aac_hvc1 ] && continue
    more=(); [ $form = fmp4 ] && more=(-hls_segment_type fmp4)
    ff -i "$f" -map 0:v:0? -map 0:a:0? -c copy -f hls -hls_time 1 -hls_playlist_type vod "${more[@]}" "$d/index.m3u8"
  done
done
rmdir "$out"/*.hls 2>/dev/null || true
for form in ts fmp4; do
  d="$out/one_file.$form.hls"; mkdir -p "$d"
  more=(); [ $form = fmp4 ] && more=(-hls_segment_type fmp4)
  ff -i "$A" -c copy -f hls -hls_time 1 -hls_playlist_type vod -hls_flags single_file "${more[@]}" "$d/index.m3u8"
done
# Two streams behind each other with a mark between them, as with advertisements.
for form in ts fmp4; do
  d="$out/break.$form.hls"; mkdir -p "$d/a" "$d/b"
  more=(); [ $form = fmp4 ] && more=(-hls_segment_type fmp4)
  ff -i "$A" -c copy -f hls -hls_time 1 -hls_playlist_type vod "${more[@]}" "$d/a/index.m3u8"
  ff -i "$gen/h264_aac_back.mp4" -c copy -f hls -hls_time 2 -hls_playlist_type vod "${more[@]}" "$d/b/index.m3u8"
  python3 -I - "$d" <<'E'
import re, sys
d = sys.argv[1]
def body(x):
    out = []
    for l in open("%s/%s/index.m3u8" % (d, x)):
        if l.startswith("#EXT-X-MAP"):
            out.append(l.replace('URI="', 'URI="%s/' % x))
        elif l.startswith("#EXTINF"):
            out.append(l)
        elif not l.startswith("#"):
            out.append(x + "/" + l)
    return "".join(out)
open(d + "/index.m3u8", "w").write("#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:3\n" + body("a") +
                                   "#EXT-X-DISCONTINUITY\n" + body("b") + "#EXT-X-ENDLIST\n")
E
done
