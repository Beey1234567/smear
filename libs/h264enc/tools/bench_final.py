#!/usr/bin/env python3
"""Times `bbh264enc --final` against x264: whole programs, from raw pictures in memory to an MP4 file in memory.

    python3 bench_final.py BBH264ENC FFMPEG OUT.json CLIP.y4m... [--runs N] [--cases NAME,NAME] [--curves CURVES.json --name NAME] [--crf N]

All cases take turns, once for warming up and then N times (10); the old file is removed before each run. The table gives the median with the range, processor
time and the most memory. With --curves (from curves.py) the quality of bbh264enc is the largest number at which both VMAF and SSIM are not below those of
x264 `medium` with the CRF (23). Nothing else may run on the machine.
"""
import argparse
import json
import os
import statistics as st
import subprocess
import time

WORK = "/dev/shm/bb-final"
a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("ffmpeg")
a.add_argument("result")
a.add_argument("clips", nargs="+")
a.add_argument("--runs", type=int, default=10)
a.add_argument("--cases", default="medium,bb")
a.add_argument("--curves")
a.add_argument("--name", default="bb")
a.add_argument("--crf", type=int, default=23)
o = a.parse_args()


def between(points, q, column):
    """The value at quality q on straight lines between the measured ones."""
    p = sorted((int(k), v[column]) for k, v in points.items())
    for (x, u), (y, w) in zip(p, p[1:]):
        if q <= y:
            return u + (w - u) * (q - x) / (y - x)
    return p[-1][1]


def quality(clip):
    if not o.curves:
        return o.crf
    with open(o.curves) as f:
        points = json.load(f)
    x, own = points["medium"][clip], points[o.name][clip]
    want = [between(x, o.crf, c) for c in (1, 2)]
    return max([q for q in range(20, 34) if all(between(own, q, c) >= w for c, w in zip((1, 2), want))] or [20])


def command(case, clip, q, out):
    name, _, threads = case.partition(":")
    if name.startswith("bb"):
        effort = ["--quick"] if name == "bb-quick" else []
        return [o.tool, clip, "--final", *effort, "--quality", str(q)] + (["--threads", threads] if threads else []) + ["-o", out]
    preset, _, tune = name.partition("+")
    return [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libx264", "-preset", preset, "-crf", str(o.crf)] + (["-tune", tune] if tune else []) + (["-threads", threads] if threads else []) + ["-y", out]


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(c, out):
    if os.path.exists(out):
        os.remove(out)
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(c, stdin=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(c))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / 1024, "bytes": os.path.getsize(out), "steal": steal() - taken}


os.makedirs(WORK, exist_ok=True)
names = o.cases.split(",")
result = {}
if os.path.exists(o.result):
    with open(o.result) as f:
        result = json.load(f)
for path in o.clips:
    clip = os.path.basename(path)[:-4]
    q = quality(clip)
    subprocess.run(["cp", path, WORK + "/in.y4m"], check=True)
    got = {n: [] for n in names}
    for i in range(o.runs + 1):
        for n in names:
            r = run(command(n, WORK + "/in.y4m", q, WORK + "/out.mp4"), WORK + "/out.mp4")
            if i:
                got[n].append(r)
    entry = result.setdefault(clip, {})
    line = "%-11s Q%d" % (clip, q)
    for n in names:
        w = [r["wall"] for r in got[n]]
        entry[n] = {"command": " ".join(command(n, "IN.y4m", q, "OUT.mp4")[1:]), "median": st.median(w), "min": min(w), "max": max(w), "cpu": st.median(r["cpu"] for r in got[n]),
                    "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "steal": sum(r["steal"] for r in got[n]), "runs": w}
        e = entry[n]
        line += " | %s %.2f s (%.2f to %.2f) cpu %.1f %d MB %.2f MB" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"], e["bytes"] / 1e6)
    print(line, flush=True)
    with open(o.result, "w") as f:
        json.dump(result, f, indent=1)
subprocess.run(["rm", "-r", WORK])
