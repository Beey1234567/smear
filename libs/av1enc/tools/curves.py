#!/usr/bin/env python3
"""Size at equal quality: encodes clips at four or more qualities, measures VMAF, SSIM and PSNR, and compares the curves (BD-rate, piecewise cubic).

    python3 -I curves.py RESULT.json --names NAME,NAME CLIP.y4m... [--bb BBAV1ENC] [--svt SVTAV1ENCAPP] [--ffmpeg FFMPEG] [--jobs N] [--again]
    python3 -I curves.py RESULT.json --show ONE [--names ...]       how much larger the others are than ONE at equal quality

NAME is svt-P (preset P; svt-P:enable-cdef=0 with an option of the program), x264-PRESET, or bb-S (speed S; a tag may follow after a plus sign, bb-1+test). FFMPEG needs libvmaf and libx264.
Points that are in the file already are kept, unless --again asks for those of bb once more. VMAF (default model, and the one without enhancement gain, NEG) looks at every third picture; SSIM (as
decibels) and PSNR are those of luma over all pictures. Both inputs get the same colour tags first, because FFmpeg would convert one of them otherwise.
"""
import argparse
import json
import math
import os
import re
import statistics as st
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

QUALITIES = {"svt": [24, 32, 41, 52], "x264": [18, 23, 28, 34], "bb": [90, 125, 165, 210]}
TAGS = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
SUBSAMPLE = int(os.environ.get("SUBSAMPLE", "3"))
MEASURES = ("VMAF", "SSIM", "PSNR", "NEG")


def command(o, name, clip, q, out):
    kind, _, rest = name.partition("-")
    rest = rest.split("+")[0]
    rest, *extra = rest.split(":")
    if kind == "svt":
        return [o.svt, "--preset", rest, "--crf", str(q), "-i", clip, "-b", out, "--no-progress", "1"] + [y for e in extra for y in ("--" + e.split("=")[0], e.split("=")[1])]
    if kind == "x264":
        return [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libx264", "-preset", rest, "-crf", str(q), "-f", "mp4", "-y", out]
    return [o.bb, clip, "--quality", str(q), "--speed", rest, "-o", out] + o.more.split()


def score(ffmpeg, out, clip, folder, tags=TAGS):
    log = folder + "/v.json"
    graph = "[0:v]%s,split=3[a][b][c];[1:v]%s,split=3[d][e][f];[a][d]libvmaf=model='version=vmaf_v0.6.1\\:name=vmaf|version=vmaf_v0.6.1neg\\:name=neg':n_subsample=%d:n_threads=2:log_fmt=json:log_path=%s;[b][e]psnr;[c][f]ssim" % (tags, tags, SUBSAMPLE, log)
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-r", "25", "-i", out, "-r", "25", "-i", clip, "-lavfi", graph, "-f", "null", "-"], capture_output=True, text=True)
    with open(log) as f:
        pooled = json.load(f)["pooled_metrics"]
    ssim = float(re.search(r"SSIM Y:([\d.]+)", r.stderr).group(1))
    return [pooled["vmaf"]["mean"], -10 * math.log10(max(1 - ssim, 1e-6)), float(re.search(r"PSNR y:([\d.]+|inf)", r.stderr).group(1)), pooled["neg"]["mean"]]


def measure(job):
    o, name, clip, q = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        out = d + ("/o.mp4" if name.startswith("x264") else "/o.ivf")
        r = subprocess.run(command(o, name, clip, q, out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if r.returncode:
            raise SystemExit("failed: %s %s %d: %s" % (name, clip, q, r.stderr[-400:]))
        return "%s|%s|%d" % (name, os.path.basename(clip)[:-4], q), [os.path.getsize(out)] + score(o.ffmpeg, out, clip, d, "null" if o.no_tags else TAGS)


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
    """By how many percent files of `other` are larger than those of `one` at equal quality, over the range of quality that both have."""
    def curve(name):
        p = sorted((v[column], math.log(v[0])) for k, v in points.items() if len(v) > column and k.rsplit("|", 1)[0] == name + "|" + clip)
        # Only points that rise, as a curve needs them.
        r = p[:1]
        for x in p[1:]:
            if x[0] > r[-1][0] + 1e-6 and x[1] > r[-1][1]:
                r.append(x)
        return r
    a, b = curve(one), curve(other)
    if len(a) < 3 or len(b) < 3:
        return float("nan")
    (f, a0, a1), (g, b0, b1) = cubic(a), cubic(b)
    low, high = max(a0, b0), min(a1, b1)
    if low >= high:
        return float("nan")
    steps = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
    return 100 * (math.exp(sum(g(t) - f(t) for t in steps) / 400) - 1)


def show(points, one, names, clips):
    names = [n for n in names if n != one]
    print("Size against %s at equal quality: %s" % (one, ", ".join(MEASURES)))
    print("| Clip | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    rows = [[[rate(points, one, n, c, m) for m in (1, 2, 3, 4)] for n in names] for c in clips]
    for c, r in zip(clips, rows):
        print("| %s | " % c + " | ".join(", ".join("%+.0f" % v for v in n) for n in r) + " |")
    middle = lambda v: st.median(x for x in v if x == x) if any(x == x for x in v) else float("nan")
    print("| **Median** | " + " | ".join(", ".join("%+.1f" % middle([r[i][m] for r in rows]) for m in range(4)) for i in range(len(names))) + " |")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("result")
    a.add_argument("clips", nargs="*")
    a.add_argument("--names", default="")
    a.add_argument("--show", default="")
    a.add_argument("--bb", default="bbav1enc")
    a.add_argument("--svt", default="SvtAv1EncApp")
    a.add_argument("--ffmpeg", default="ffmpeg")
    a.add_argument("--jobs", type=int, default=2)
    a.add_argument("--again", action="store_true")
    a.add_argument("--more", default="")
    a.add_argument("--qualities", default="")
    a.add_argument("--crfs", default="")
    a.add_argument("--no-tags", action="store_true", help="compare without giving both sides the same colour tags; only to show what that does")
    o = a.parse_intermixed_args()
    points = json.load(open(o.result)) if os.path.exists(o.result) else {}
    names = [n for n in o.names.split(",") if n] or list(dict.fromkeys(k.split("|")[0] for k in points))
    clips = [os.path.basename(c).replace(".y4m", "") for c in o.clips] or list(dict.fromkeys(k.split("|")[1] for k in points))
    if any("/" in c for c in o.clips):
        jobs = []
        for c in o.clips:
            for n in names:
                qs = [int(q) for q in o.qualities.split(",")] if o.qualities and n.startswith("bb") else [int(q) for q in o.crfs.split(",")] if o.crfs and n.startswith("svt") else QUALITIES[n.split("-")[0]]
                jobs += [(o, n, c, q) for q in qs if (o.again and n.startswith("bb")) or "%s|%s|%d" % (n, os.path.basename(c)[:-4], q) not in points]
        with ThreadPoolExecutor(o.jobs) as pool:
            for k, v in pool.map(measure, jobs):
                points[k] = v
                with open(o.result + ".new", "w") as f:
                    json.dump(points, f, indent=0)
                os.replace(o.result + ".new", o.result)
    if o.show:
        show(points, o.show, names, clips)


main()
