#!/usr/bin/env python3
"""Times many ffmpeg commands to find the fastest one with x264 `ultrafast`, and slower presets beside them.

    python3 opponent.py BBH264ENC FFMPEG FFMPEG_OLD RUNS CLIP.y4m...

Clips are used as they are, without repeating them, so starting a program counts more here than in bench.py. The commands take turns.
"""
import os
import shutil
import statistics as st
import subprocess
import sys
import time

tool, new, old, runs, clips = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5:]
W = "/dev/shm/bbh264enc-opponent"


def x264(*more, exe=new, preset="ultrafast", out="o.mp4"):
    return [exe, "-v", "error", "-nostdin", "-y", "-i", W + "/in.y4m", "-c:v", "libx264", "-preset", preset, *more, W + "/" + out]


C = {"ultrafast": x264(), "ultrafast, old ffmpeg": x264(exe=old)}
for n in ("4", "6", "8", "12"):
    C["%s threads" % n] = x264("-threads", n)
C.update({
    "zerolatency": x264("-tune", "zerolatency"), "fastdecode": x264("-tune", "fastdecode"), "qp 26": x264("-qp", "26"),
    "no look-ahead": x264("-x264-params", "rc-lookahead=0:sync-lookahead=0"), "slices as threads": x264("-x264-params", "sliced-threads=1"),
    "H.264 as output": x264("-f", "h264", out="o.h264"), "superfast": x264(preset="superfast"), "veryfast": x264(preset="veryfast"),
    "OpenH264": [new, "-v", "error", "-nostdin", "-y", "-i", W + "/in.y4m", "-c:v", "libopenh264", "-b:v", "20M", "-threads", "4", W + "/o.mp4"],
    "bbh264enc": [tool, W + "/in.y4m", "-o", W + "/o.mp4"],
})
os.makedirs(W, exist_ok=True)
for clip in clips:
    shutil.copy(clip, W + "/in.y4m")
    took, size = {n: [] for n in C}, {}
    for i in range(runs + 1):
        for n, c in C.items():
            if os.path.exists(c[-1]):
                os.remove(c[-1])
            t = time.perf_counter()
            subprocess.run(c, check=True)
            if i:
                took[n].append(time.perf_counter() - t)
            size[n] = os.path.getsize(c[-1])
    for n in sorted(C, key=lambda n: st.median(took[n])):
        print("%-14s %-22s %.3f s (%.3f to %.3f) %7d kB" % (os.path.basename(clip)[:-4], n, st.median(took[n]), min(took[n]), max(took[n]), size[n] // 1000), flush=True)
shutil.rmtree(W)
