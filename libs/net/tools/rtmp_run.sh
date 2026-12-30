#!/bin/bash
# Sends FILE from start to end over every way at the same time, in real time, and keeps what arrives.
# Needs lab.sh and senders.sh for nginx-rtmp and MediaMTX. Usage: rtmp_run.sh BBNET FILE OUT_DIR
set -u
b=$1; f=$2; o=$3; ff="ffmpeg -hide_banner -v error -nostdin -y"
mkdir -p "$o"
$b receive rtmp://127.0.0.1:2101/in/a -o "$o/ffmpeg_to_bbnet.mp4" --wait 5 > "$o/a.receive.log" 2>&1 &
$ff -listen 1 -i rtmp://127.0.0.1:2102/in/b -c copy "$o/bbnet_to_ffmpeg.mp4" > "$o/b.receive.log" 2>&1 &
$b receive rtmp://10.77.0.2:1950/in/relayed -o "$o/nginx_to_bbnet.mp4" --wait 5 > "$o/c.receive.log" 2>&1 &
$b receive udp://127.0.0.1:3101 -o "$o/ffmpeg_to_bbnet_udp.mp4" --wait 4 > "$o/d.receive.log" 2>&1 &
$ff -i "udp://127.0.0.1:3102?timeout=6000000" -c copy "$o/bbnet_to_ffmpeg_udp.mp4" > "$o/e.receive.log" 2>&1 &
sleep 1
$ff -re -i "$f" -c copy -f flv rtmp://127.0.0.1:2101/in/a > "$o/a.send.log" 2>&1 &
$b send "$f" rtmp://127.0.0.1:2102/in/b > "$o/b.send.log" 2>&1 &
$ff -re -i "$f" -c copy -f flv rtmp://10.77.0.1:1945/relay/long > "$o/c.send.log" 2>&1 &
$ff -re -i "$f" -c copy -f mpegts "udp://127.0.0.1:3101?pkt_size=1316" > "$o/d.send.log" 2>&1 &
$b send "$f" udp://127.0.0.1:3102 > "$o/e.send.log" 2>&1 &
# Through MediaMTX and nginx: readers can only come when the stream is there, so they miss its start.
# nginx-rtmp keeps its readers when the sender has gone; the last one ends when nginx is stopped (senders.sh down).
$b send "$f" rtmp://10.77.0.1:1935/long/f > "$o/f.send.log" 2>&1 &
$b send "$f" rtmp://10.77.0.1:1945/live/g > "$o/g.send.log" 2>&1 &
# A growing file becomes a live playlist, which both programs follow.
$ff -re -i "$f" -c copy -flush_packets 1 "$o/growing.ts" > "$o/h.send.log" 2>&1 &
sleep 3
$ff -i rtmp://10.77.0.1:1935/long/f -c copy "$o/bbnet_to_mediamtx.mp4" > "$o/f.receive.log" 2>&1 &
$ff -i rtmp://10.77.0.1:1945/live/g -c copy "$o/bbnet_to_nginx.mp4" > "$o/g.receive.log" 2>&1 &
$b live "$o/growing.ts" -o "$o/list/live.m3u8" --seconds 2 --wait 5 > "$o/h.live.log" 2>&1 &
sleep 10
(cd "$o/list" && exec python3 -I -m http.server 8111 --bind 127.0.0.1 > /dev/null 2>&1) & web=$!
sleep 1
$b follow http://127.0.0.1:8111/live.m3u8 --all -o "$o/list_by_bbnet.mp4" > "$o/h.follow.log" 2>&1 &
$ff -live_start_index 0 -i http://127.0.0.1:8111/live.m3u8 -c copy "$o/list_by_ffmpeg.mp4" > "$o/h.ffmpeg.log" 2>&1 &
wait $(jobs -p | grep -v "^$web$")
kill $web
echo finished
