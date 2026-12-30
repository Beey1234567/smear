#!/usr/bin/env python3
"""Times the whole job of making a 1080p preview from a 4K MP4 file: ffmpeg alone, and ffmpeg that decodes and scales for bbh264enc.

    python3 preview.py BBH264ENC OUT.json CLIP_4K.y4m... [--runs N] [--ffmpeg PATH]

Each clip is first made into an MP4 file of 144 pictures with x264 (preset fast, CRF 20). Everything lies in /dev/shm. The commands take turns; the first round
only warms up.
"""
import argparse
import json
import os
import shlex
import shutil
import statistics as st
import subprocess
import time

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("result")
a.add_argument("clips", nargs="+")
a.add_argument("--runs", type=int, default=10)
a.add_argument("--ffmpeg", default="ffmpeg")
o = a.parse_args()
WORK = "/dev/shm/bbh264enc-preview"
shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)
F, T = shlex.quote(o.ffmpeg), shlex.quote(o.tool)
SCALE = "-vf scale=1920:1080:flags=bilinear"
CASES = {
    "ffmpeg ultrafast": "%s -v error -nostdin -i IN %s -c:v libx264 -preset ultrafast -y OUT" % (F, SCALE),
    "ffmpeg superfast": "%s -v error -nostdin -i IN %s -c:v libx264 -preset superfast -y OUT" % (F, SCALE),
    "ffmpeg and bbh264enc": "%s -v error -nostdin -i IN %s -f yuv4mpegpipe -strict -1 - | %s - -o OUT" % (F, SCALE, T),
    "ffmpeg without encoding": "%s -v error -nostdin -i IN %s -f null -" % (F, SCALE),
}
result = {"runs": o.runs, "clips": {}}
for path in o.clips:
    source, out = WORK + "/in.mp4", WORK + "/out.mp4"
    subprocess.run([o.ffmpeg, "-v", "error", "-nostdin", "-stream_loop", "2", "-i", path, "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-y", source], check=True)
    got = {n: [] for n in CASES}
    sizes = {}
    for i in range(o.runs + 1):
        for n, c in CASES.items():
            if os.path.exists(out):
                os.remove(out)
            start = time.perf_counter()
            subprocess.run(["bash", "-o", "pipefail", "-c", c.replace("IN", source).replace("OUT", out)], check=True)
            if i:
                got[n].append(time.perf_counter() - start)
            sizes[n] = os.path.getsize(out) if os.path.exists(out) else 0
    entry = {n: {"command": CASES[n].replace(F, "ffmpeg").replace(T, "bbh264enc"), "median": st.median(v), "min": min(v), "max": max(v), "bytes": sizes[n], "runs": v} for n, v in got.items()}
    result["clips"][os.path.basename(path).replace(".y4m", "")] = entry
    print(os.path.basename(path), "; ".join("%s %.2f s (%.2f to %.2f) %.1f MB" % (n, e["median"], e["min"], e["max"], e["bytes"] / 1e6) for n, e in entry.items()), flush=True)
    with open(o.result, "w") as f:
        json.dump(result, f, indent=1)
shutil.rmtree(WORK)
