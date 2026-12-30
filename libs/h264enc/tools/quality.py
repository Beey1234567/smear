#!/usr/bin/env python3
"""Size at equal quality: encodes clips at four qualities, measures VMAF and PSNR, and compares the curves (BD-rate, piecewise cubic).

    python3 quality.py BBH264ENC FFMPEG RESULT.json CLIP.y4m...     FFMPEG needs libvmaf and libx264
    python3 quality.py --show RESULT.json

Points that are in the file already are kept. VMAF (default model) looks at every third picture; PSNR is that of luma over all pictures. Both inputs get the
same colour tags first: without that, FFmpeg converts one of them, and the numbers are wrong by many dB.
"""
import json
import math
import os
import re
import statistics as st
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

POINTS = {"bbh264enc": [22, 26, 30, 35], "ultrafast": [20, 24, 28, 33], "ultrafast-qp": [22, 26, 30, 35], "superfast": [20, 24, 28, 33], "veryfast": [20, 24, 28, 33]}
TAGS = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def measure(job):
    tool, ffmpeg, name, clip, q = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        out, log = d + "/o.h264", d + "/v.json"
        if name == "bbh264enc":
            command = [tool, clip, "--quality", str(q), "-o", out]
        else:
            preset, _, constant = name.partition("-")
            command = [ffmpeg, "-v", "error", "-i", clip, "-c:v", "libx264", "-preset", preset, "-qp" if constant else "-crf", str(q), "-f", "h264", out]
        subprocess.run(command, check=True)
        graph = "[0:v]%s,split[a][b];[1:v]%s,split[c][e];[a][c]libvmaf=n_subsample=3:log_fmt=json:log_path=%s;[b][e]psnr" % (TAGS, TAGS, log)
        r = subprocess.run([ffmpeg, "-hide_banner", "-r", "25", "-i", out, "-r", "25", "-i", clip, "-lavfi", graph, "-f", "null", "-"], capture_output=True, text=True)
        with open(log) as f:
            vmaf = json.load(f)["pooled_metrics"]["vmaf"]["mean"]
        return "%s|%s|%d" % (name, os.path.basename(clip)[:-4], q), [os.path.getsize(out), vmaf, float(re.search(r"PSNR y:([\d.]+)", r.stderr).group(1))]


def cubic(points):
    x, y = [p[0] for p in points], [p[1] for p in points]
    n = len(x)
    h = [x[i + 1] - x[i] for i in range(n - 1)]
    d = [(y[i + 1] - y[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def end(h0, h1, d0, d1):
        v = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        return 0 if v * d0 <= 0 else 3 * d0 if d0 * d1 <= 0 and abs(v) > 3 * abs(d0) else v
    m[0], m[-1] = end(h[0], h[1], d[0], d[1]), end(h[-1], h[-2], d[-1], d[-2])

    def f(t):
        i = 0
        while i < n - 2 and t > x[i + 1]:
            i += 1
        s = (t - x[i]) / h[i]
        return y[i] * (1 + 2 * s) * (1 - s) ** 2 + m[i] * h[i] * s * (1 - s) ** 2 + y[i + 1] * s * s * (3 - 2 * s) + m[i + 1] * h[i] * s * s * (s - 1)
    return f, x[0], x[-1]


def rate(points, one, other, clip, column):
    """By how many percent files of `other` are larger than those of `one` at equal quality."""
    def curve(name):
        return sorted((v[column], math.log(v[0])) for k, v in points.items() if k.rsplit("|", 1)[0] == name + "|" + clip)
    (f, a, b), (g, c, d) = cubic(curve(one)), cubic(curve(other))
    low, high = max(a, c), min(b, d)
    if low >= high:
        return float("nan")
    steps = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
    return 100 * (math.exp(sum(g(t) - f(t) for t in steps) / 400) - 1)


def show(points):
    clips = list(dict.fromkeys(k.split("|")[1] for k in points))
    print("| Clip | " + " | ".join("%s, %s" % (n, m) for n in list(POINTS)[:1] + list(POINTS)[2:] for m in ("VMAF", "PSNR")) + " |")
    table = [[rate(points, "ultrafast", n, c, m) for n in list(POINTS)[:1] + list(POINTS)[2:] for m in (1, 2)] for c in clips]
    for c, r in zip(clips, table):
        print("| %s | " % c + " | ".join("%+.0f %%" % v for v in r) + " |")
    print("| **Median** | " + " | ".join("**%+.1f %%**" % st.median(v) for v in zip(*table)) + " |")


if sys.argv[1] == "--show":
    show(json.load(open(sys.argv[2])))
else:
    tool, ffmpeg, path, clips = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    points = json.load(open(path)) if os.path.exists(path) else {}
    jobs = [(tool, ffmpeg, n, c, q) for c in clips for n, qs in POINTS.items() for q in qs if "%s|%s|%d" % (n, os.path.basename(c)[:-4], q) not in points]
    with ThreadPoolExecutor(2) as pool:
        for k, v in pool.map(measure, jobs):
            points[k] = v
            with open(path, "w") as f:
                json.dump(points, f, indent=0)
    show(points)
