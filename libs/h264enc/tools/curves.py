#!/usr/bin/env python3
"""Size at equal quality of `bbh264enc --final` and x264: VMAF, VMAF NEG, SSIM and PSNR of luma, and PSNR of chroma, at four qualities, and the curves between them (BD-rate, piecewise cubic).

    python3 curves.py run RESULT.json FFMPEG NAME COMMAND QUALITIES CLIP.y4m... [--jobs N]
    python3 curves.py show RESULT.json BASE NAME...

FFMPEG needs libvmaf. COMMAND is a shell command with {clip}, {q} and {out}; {out} is a raw H.264 stream. NAME is what the points are kept under.
Points that are in the file already are not made again. VMAF (default model, and the one without gain from enhancement) looks at every third picture, SSIM and PSNR (luma) at all.
SSIM is compared as -10 log10(1 - SSIM). Both sides get the same colour tags, or FFmpeg would convert one of them.
"""
import fcntl
import json
import math
import os
import re
import statistics as st
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

TAGS = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def measure(ffmpeg, command, clip, q):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        out, log = d + "/o.h264", d + "/v.json"
        subprocess.run(command.format(clip=clip, q=q, out=out), shell=True, check=True)
        graph = "[0:v]%s,split=3[a][b][x];[1:v]%s,split=3[c][e][y];[a][c]libvmaf=model=version=vmaf_v0.6.1\\\\:name=vmaf|version=vmaf_v0.6.1neg\\\\:name=neg:n_subsample=3:n_threads=2:log_fmt=json:log_path=%s;[b][e]psnr;[x][y]ssim" % (TAGS, TAGS, log)
        r = subprocess.run([ffmpeg, "-hide_banner", "-r", "25", "-i", out, "-r", "25", "-i", clip, "-lavfi", graph, "-f", "null", "-"], capture_output=True, text=True)
        with open(log) as f:
            pooled = json.load(f)["pooled_metrics"]
        ssim = float(re.search(r"SSIM Y:([\d.]+)", r.stderr).group(1))
        noise = re.search(r"PSNR y:([\d.]+|inf) u:([\d.]+|inf) v:([\d.]+|inf)", r.stderr)
        y, u, v = (min(100.0, float(noise.group(i))) for i in (1, 2, 3))
        return [os.path.getsize(out), pooled["vmaf"]["mean"], -10 * math.log10(1 - ssim), y, pooled["neg"]["mean"], (u + v) / 2]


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
        return sorted((v[column], math.log(v[0])) for v in points[name][clip].values())
    (f, a, b), (g, c, d) = cubic(curve(one)), cubic(curve(other))
    low, high = max(a, c), min(b, d)
    if low >= high:
        return float("nan")
    steps = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
    return 100 * (math.exp(sum(g(t) - f(t) for t in steps) / 400) - 1)


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def keep(path, name, clip, q, value):
    with open(path + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        points = load(path)
        points.setdefault(name, {}).setdefault(clip, {})[q] = value
        with open(path + ".new", "w") as f:
            json.dump(points, f, indent=0)
        os.replace(path + ".new", path)


def show(points, base, names):
    # Results of earlier versions have no NEG and no chroma.
    columns = [("VMAF", 1), ("NEG", 4), ("SSIM", 2), ("PSNR", 3), ("chroma", 5)]
    old = any(len(v) < 6 for n in [base] + names for c in points[n].values() for v in c.values())
    columns = [c for c in columns if c[1] < 4 or not old]
    print("| Clip | " + " | ".join("%s, %s" % (n, m) for n in names for m, _ in columns) + " |")
    clips = [c for c in points[base] if all(len(points[n].get(c, {})) > 2 for n in names)]
    table = [[rate(points, base, n, c, m) for n in names for _, m in columns] for c in clips]
    for c, r in zip(clips, table):
        print("| %-11s | " % c + " | ".join("%+6.1f" % v for v in r) + " |")
    print("| **Median** | " + " | ".join("%+6.1f" % st.median(v) for v in zip(*table)) + " |")
    print("| Mean | " + " | ".join("%+6.1f" % st.mean(v) for v in zip(*table)) + " |")


def main():
    a = sys.argv[1:]
    if a[0] == "show":
        show(load(a[1]), a[2], a[3:])
        return
    jobs = 2
    if "--jobs" in a:
        i = a.index("--jobs")
        jobs = int(a[i + 1])
        del a[i:i + 2]
    _, path, ffmpeg, name, command, qualities = a[:6]
    points = load(path)
    todo = [(c, q) for c in a[6:] for q in qualities.split(",") if q not in points.get(name, {}).get(os.path.basename(c)[:-4], {})]

    def one(job):
        clip, q = job
        keep(path, name, os.path.basename(clip)[:-4], q, measure(ffmpeg, command, clip, q))
    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(one, todo))


main()
