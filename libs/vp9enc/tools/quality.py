#!/usr/bin/env python3
"""Size at equal quality: encodes clips at several qualities and measures VMAF, SSIM and PSNR.

    python3 quality.py TOOL FFMPEG RESULT.json NAMES CLIP.y4m... [--points 27,33,39,45] [--jobs 2] [--every 1]
    python3 quality.py --show RESULT.json BASE NAMES [--clips a,b]

NAMES are separated by commas, see commands.py. FFMPEG needs libvmaf and libvpx-vp9. The last number of a point is the processor time in seconds. Points that are in the file already are kept. All numbers are means over all pictures
(VMAF with its default model, SSIM and PSNR of luma). Both inputs get the same colour tags first, because FFmpeg otherwise converts one of them.
The table is the BD-rate: by how many percent the files of a command are larger than those of BASE at equal quality.
"""
import argparse
import json
import math
import os
import re
import statistics as st
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

from commands import commands

TAGS = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,setpts=N/25/TB"


def quality(ffmpeg, clip, out, threads=2, every=1):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        log = d + "/v.json"
        graph = "[0:v]%s[a];[1:v]%s[b];[a][b]libvmaf=n_threads=%d:n_subsample=%d:feature=name=psnr|name=float_ssim:log_fmt=json:log_path=%s" % (TAGS, TAGS, threads, every, log)
        subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", out, "-i", clip, "-lavfi", graph, "-f", "null", "-"], check=True)
        with open(log) as f:
            j = json.load(f)
        p = j["pooled_metrics"]
        return [p["vmaf"]["mean"], p["float_ssim"]["mean"], p["psnr_y"]["mean"], len(j["frames"])]


def size_of(path):
    """The bytes of the pictures alone, so that containers do not count."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=size", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return sum(int(x.strip(",")) for x in r.stdout.split() if x.strip(","))


def measure(job):
    tool, ffmpeg, name, clip, q, every = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        out = d + "/o.webm"
        took = 0
        for c in commands(tool, ffmpeg, name, clip, q, out, d + "/pass"):
            _, status, use = os.wait4(subprocess.Popen(c, stdin=subprocess.DEVNULL).pid, 0)
            if status:
                raise SystemExit("failed: " + " ".join(c))
            took += use.ru_utime + use.ru_stime
        v = quality(ffmpeg, clip, out, every=every)
        return "%s|%s|%d" % (name, os.path.basename(clip)[:-4], q), [size_of(out)] + v[:3] + [round(took, 2)]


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


# VMAF, SSIM in decibels, PSNR.
SCALES = {"VMAF": lambda v: v[1], "SSIM": lambda v: -10 * math.log10(max(1 - v[2], 1e-9)), "PSNR": lambda v: v[3]}


def rate(points, one, other, clip, scale):
    """By how many percent files of `other` are larger than those of `one` at equal quality."""
    def curve(name):
        c = sorted((scale(v), math.log(v[0])) for k, v in points.items() if k.rsplit("|", 1)[0] == name + "|" + clip)
        good = []
        for p in c:
            if not good or p[0] > good[-1][0] + 1e-6 and p[1] > good[-1][1]:
                good.append(p)
        return good
    a, b = curve(one), curve(other)
    if len(a) < 3 or len(b) < 3:
        return float("nan")
    (f, a, b), (g, c, d) = cubic(a), cubic(b)
    low, high = max(a, c), min(b, d)
    if low >= high:
        return float("nan")
    steps = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
    return 100 * (math.exp(sum(g(t) - f(t) for t in steps) / 400) - 1)


def show(points, base, names, clips=None, per_clip=True):
    clips = clips or sorted(set(k.split("|")[1] for k in points))
    for n in names:
        rows = [[rate(points, base, n, c, s) for s in SCALES.values()] for c in clips]
        if per_clip:
            for c, r in zip(clips, rows):
                print("  %-14s" % c + "  ".join("%s %+6.1f" % (s, x) for s, x in zip(SCALES, r)))
        print("%-24s against %-16s median " % (n, base) + "  ".join("%s %+6.1f %%" % (s, st.median([x for x in v if x == x] or [float("nan")])) for s, v in zip(SCALES, zip(*rows))), flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--show")
    a.add_argument("--points", default="27,33,39,45")
    a.add_argument("--jobs", type=int, default=2)
    a.add_argument("--clips")
    a.add_argument("--every", type=int, default=1, help="look at every n-th picture only, for quick trials")
    a.add_argument("--brief", action="store_true")
    a.add_argument("rest", nargs="*")
    o = a.parse_args()
    if o.show:
        with open(o.show) as f:
            points = json.load(f)
        show(points, o.rest[0], o.rest[1].split(","), o.clips and o.clips.split(","), not o.brief)
        return
    tool, ffmpeg, path, names, *clips = o.rest
    points = json.load(open(path)) if os.path.exists(path) else {}
    lock = threading.Lock()
    jobs = [(tool, ffmpeg, n, c, int(q), o.every) for c in clips for n in names.split(",") for q in o.points.split(",") if "%s|%s|%s" % (n, os.path.basename(c)[:-4], q) not in points]

    def one(job):
        k, v = measure(job)
        with lock:
            points[k] = v
            with open(path + ".new", "w") as f:
                json.dump(points, f, indent=0)
            os.replace(path + ".new", path)
            print(k, v, flush=True)
    with ThreadPoolExecutor(o.jobs) as pool:
        list(pool.map(one, jobs))


if __name__ == "__main__":
    main()
