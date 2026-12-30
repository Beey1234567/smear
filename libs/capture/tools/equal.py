#!/usr/bin/env python3
"""Quality of the encoder of bbcapture against the opponent's setting on the contents of the measurements, without a screen.

    python3 equal.py BBH264ENC FFMPEG OUT.json      # needs an ffmpeg with libvmaf

Each content is 120 pictures as screen.c shows them (forwards, then backwards), as Y4M in memory. Quality is VMAF and PSNR against that. Then the encoding alone is timed,
in turns, 10 times: x264 with -qp 26 against the quality of our encoder that is the first with at least the same VMAF.
"""
import json
import os
import re
import statistics as st
import subprocess
import sys

tool, ffmpeg, out = sys.argv[1:4]
media, tmp = os.path.expanduser("~/work/media"), "/dev/shm"


def cpu(c):
    p = subprocess.Popen(c, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, s, u = os.wait4(p.pid, 0)
    assert s == 0, c
    return u.ru_utime + u.ru_stime


def quality(f, clip):
    t = subprocess.run([ffmpeg, "-hide_banner", "-i", f, "-i", clip, "-lavfi", "[0:v]split[a][b];[1:v]split[c][d];[a][c]libvmaf=n_threads=4:n_subsample=5;[b][d]psnr", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.search(r"VMAF score: ([0-9.]+)", t).group(1)), float(re.search(r"PSNR y:([0-9.]+)", t).group(1))


r = {}
for clip in ("wiki", "debug", "worldcup", "walking"):
    y = f"{tmp}/equal.y4m"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", "1920x1080", "-r", "60", "-i", f"{media}/{clip}.bgrx", "-filter_complex", "[0:v]scale=out_color_matrix=bt709,format=yuv420p,split[a][b];[b]reverse[c];[a][c]concat=n=2[v]", "-map", "[v]", y], check=True)
    ff = lambda o: [ffmpeg, "-v", "error", "-i", y, "-c:v", "libx264", "-preset", "ultrafast", "-qp", "26", "-y", o]
    # Without a name for the colours, as the source has none either: otherwise ffmpeg converts them before it compares.
    bb = lambda q, o: [tool, y, "--quality", str(q), "--colour", "unknown", "-o", o]
    a, b = f"{tmp}/equal-a.mp4", f"{tmp}/equal-b.mp4"
    cpu(ff(a))
    x = {"x264 qp 26": (*quality(a, y), os.path.getsize(a))}
    even = None
    for q in (30, 29, 28, 27, 26, 25, 24):
        cpu(bb(q, b))
        x[f"bb {q}"] = (*quality(b, y), os.path.getsize(b))
        if x[f"bb {q}"][0] >= x["x264 qp 26"][0]:
            even = q
            break
    t = {"ff": [], "28": [], "even": []}
    for i in range(11):
        for k in list(t)[i % 3:] + list(t)[:i % 3]:
            v = cpu(ff(a) if k == "ff" else bb(28 if k == "28" else even or 24, b))
            if i:
                t[k].append(v)
    x["even"], x["cpu"] = even, {k: [st.median(v), min(v), max(v)] for k, v in t.items()}
    r[clip] = x
    print(clip, json.dumps(x), flush=True)
json.dump(r, open(out, "w"), indent=1)
