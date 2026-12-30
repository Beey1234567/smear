#!/bin/bash
# Starts senders of live HLS in the name space of lab.sh, all from the same file, in real time:
#   ffmpeg's own HLS writer       http://10.77.0.1:8090/hls/live.m3u8
#   nginx-rtmp's HLS writer       http://10.77.0.1:8090/rtmphls/film.m3u8
#   MediaMTX's HLS writer         http://10.77.0.1:8888/film/index.m3u8 with transport streams
#   the same as it is by default  http://10.77.0.1:8889/film/index.m3u8 with MP4 and separate sound
# Usage: senders.sh up FILE LIVE_DIR MEDIAMTX_DIR   or   senders.sh down LIVE_DIR
set -eu
here=$(cd "$(dirname "$0")" && pwd)
in_lab() { sudo ip netns exec bbsrv sudo -u "$(id -un)" "$@"; }
case $1 in
up)
  file=$(realpath "$2"); mkdir -p "$3/hls" "$3/rtmphls"; live=$(realpath "$3"); mtx=$(realpath "$4")
  sed -e "s|@LIVE@|$live|g" -e "s|@USER@|$(id -un)|g" "$here/senders.nginx.conf" > "$live/nginx.conf"
  sed -e 's/^rtsp: true/rtsp: false/; s/^srt: true/srt: false/; s/^webrtc: true/webrtc: false/; s/^moq: true/moq: false/' \
      -e 's/^hlsVariant: .*/hlsVariant: mpegts/; s/^hlsAlwaysRemux: false/hlsAlwaysRemux: true/; s/^hlsSegmentDuration: .*/hlsSegmentDuration: 2s/' \
      "$mtx/mediamtx.yml" > "$live/mediamtx.yml"
  sed -e 's/^rtmpAddress: .*/rtmpAddress: :1936/; s/^hlsAddress: .*/hlsAddress: :8889/; s/^hlsVariant: .*/hlsVariant: lowLatency/; s/^hlsSegmentDuration: .*/hlsSegmentDuration: 1s/; s/^rtmpsAddress: .*/rtmpsAddress: :1937/' \
      "$live/mediamtx.yml" > "$live/mediamtx2.yml"
  sudo ip netns exec bbsrv nginx -c "$live/nginx.conf"
  nohup sudo ip netns exec bbsrv sudo -u "$(id -un)" "$mtx/mediamtx" "$live/mediamtx.yml" > "$live/mediamtx.log" 2>&1 < /dev/null &
  nohup sudo ip netns exec bbsrv sudo -u "$(id -un)" "$mtx/mediamtx" "$live/mediamtx2.yml" > "$live/mediamtx2.log" 2>&1 < /dev/null &
  sleep 2
  send() { nohup sudo ip netns exec bbsrv sudo -u "$(id -un)" ffmpeg -hide_banner -v warning -nostdin -re -i "$file" -c copy "$@" > "$live/send_$RANDOM.log" 2>&1 < /dev/null & }
  send -f hls -hls_time 2 -hls_list_size 7 -hls_flags delete_segments+temp_file "$live/hls/live.m3u8"
  send -f flv rtmp://127.0.0.1:1945/hls/film
  send -f flv rtmp://127.0.0.1:1935/film
  send -f flv rtmp://127.0.0.1:1936/film
  ;;
down)
  live=$(realpath "$2")
  sudo pkill -f "$live/" || true
  sudo pkill -f rtmp://127.0.0.1:19 || true
  ;;
esac
