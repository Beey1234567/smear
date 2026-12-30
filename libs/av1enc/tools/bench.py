#!/usr/bin/env python3
"""Times bbav1enc against SVT-AV1 and x264: whole programs, from raw pictures in memory to a file in memory.

    python3 -I bench.py BBAV1ENC OUT.json CLIP.y4m... [--runs N] [--cases NAME,NAME] [--svt PATH] [--ffmpeg PATH] [--frames N] [--quality Q] [--crf Q] [--match CURVES.json]

Each clip is made longer by repeating it if it has fewer than --frames pictures (120, or 48 for 4K).
It lies in /dev/shm, and so does every new file; the old one is removed before each run. All cases of a clip take turns, once for warming up and then
N times (10). The table gives the median with the range, processor time, and the most memory. Nothing else may run on the machine.
With --match the CRF of the others is chosen for each clip, so that their VMAF is that of bbav1enc at --quality: from a file of curves.py, by straight lines between its points.
"""
import argparse
import json
import os
import platform
import re
import shutil
import statistics as st
import subprocess
import time

WORK = "/dev/shm/bbav1enc-bench"


def svt(preset, *more):
    return lambda o, clip, out: [o.svt, "--preset", str(preset), "--crf", o.crf_of("svt-%s" % preset), "-i", clip, "-b", out + ".ivf", "--no-progress", "1"] + list(more)


def x264(preset, *more):
    return lambda o, clip, out: [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libx264", "-preset", preset, "-crf", o.crf_of("x264-" + preset), "-f", "mp4"] + list(more) + ["-y", out + ".ivf"]


def own(threads, *more):
    return lambda o, clip, out: [o.tool, clip, "--quality", str(o.quality), "--threads", str(threads), "-o", out + ".ivf"] + list(more) + o.more.split()


CASES = {"bb": own(0), "bb 1 thread": own(1), "bb 2 threads": own(2), "bb 4 threads": own(4), "bb 6 threads": own(6), "bb 8 threads": own(8),
         "bb slow": own(0, "--speed", "1"), "bb slow 1 thread": own(1, "--speed", "1"), "bb slow 4 threads": own(4, "--speed", "1"),
         "x264 medium": x264("medium"), "x264 medium 1 thread": x264("medium", "-threads", "1")}
for p in range(4, 14):
    CASES["svt %d" % p] = svt(p)
    CASES["svt %d 1 thread" % p] = svt(p, "--lp", "1")
    for n in range(2, 7):
        CASES["svt %d lp %d" % (p, n)] = svt(p, "--lp", str(n))
    CASES["svt %d lp 5 ffmpeg" % p] = lambda o, clip, out, p=p: [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libsvtav1", "-preset", str(p), "-crf", o.crf_of("svt-%d" % p), "-svtav1-params", "lp=5", "-y", out + ".ivf"]
    CASES["svt %d ffmpeg" % p] = lambda o, clip, out, p=p: [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libsvtav1", "-preset", str(p), "-crf", o.crf_of("svt-%d" % p), "-y", out + ".ivf"]


def between(points, x):
    """The value at x on straight lines through points."""
    points = sorted(points)
    for (a, b), (c, d) in zip(points, points[1:]):
        if x <= c or (c, d) == points[-1]:
            return b + (d - b) * (x - a) / (c - a)


def matched(curves, clip, quality):
    """For a name as in curves.py: the CRF that gives the VMAF of bb-2 at a quality."""
    of = lambda name: [(int(k.split("|")[2]), v[1]) for k, v in curves.items() if k.startswith("%s|%s|" % (name, clip))]
    want = between(of("bb-2"), quality)
    return lambda name: str(max(1, round(between([(v, q) for q, v in of(name)], want)))), want


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(command, out):
    if os.path.exists(out):
        os.remove(out)
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(command))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / 1024, "bytes": os.path.getsize(out), "steal": steal() - taken}


def longer(source, target, least):
    """Repeats a Y4M clip; returns how many pictures the result has."""
    with open(source, "rb") as f, open(target, "wb") as o:
        head = f.readline()
        w, h = (int(re.search(rb" %s(\d+)" % k, head)[1]) for k in (b"W", b"H"))
        o.write(head)
        size = w * h * 3 // 2 + 6
        count = (os.path.getsize(source) - len(head)) // size
        least = least or (48 if w * h > 4000000 else 120)
        done = 0
        while done < least:
            f.seek(len(head))
            for _ in range(count):
                o.write(f.read(size))
            done += count
    return done


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("clips", nargs="+")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--cases", default="svt 13,svt 10,svt 8,bb")
    a.add_argument("--ffmpeg", default="ffmpeg")
    a.add_argument("--frames", type=int, default=0)
    a.add_argument("--svt", default="SvtAv1EncApp")
    a.add_argument("--more", default="")
    a.add_argument("--quality", type=int, default=140)
    a.add_argument("--crf", type=int, default=35)
    a.add_argument("--match")
    o = a.parse_args()
    names = o.cases.split(",")
    o.crf_of = lambda name: "24" if name.startswith("x264") else str(o.crf)
    curves = {}
    if o.match:
        with open(o.match) as f:
            curves = json.load(f)
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    clip = WORK + "/in.y4m"
    result = {"clips": {}}
    if os.path.exists(o.result):
        with open(o.result) as f:
            result = json.load(f)
    version = subprocess.run([o.ffmpeg, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    result.update({"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": version, "runs": o.runs, "quality": o.quality, "crf": o.crf})
    for path in o.clips:
        name = os.path.basename(path).replace(".y4m", "")
        want = None
        if o.match:
            o.crf_of, want = matched(curves, name, o.quality)
        frames = longer(path, clip, o.frames)
        got = {n: [] for n in names}
        for i in range(o.runs + 1):
            for n in names:
                r = run(CASES[n](o, clip, WORK + "/out"), WORK + "/out.ivf")
                if i:
                    got[n].append(r)
        entry = {"frames": frames, "vmaf": want}
        line = "%-14s" % name
        for n in names:
            walls = [r["wall"] for r in got[n]]
            command = " ".join(CASES[n](o, "IN.y4m", "OUT")).replace(o.tool, "bbav1enc").replace(o.ffmpeg, "ffmpeg")
            e = {"command": command, "median": st.median(walls), "min": min(walls), "max": max(walls), "cpu": st.median(r["cpu"] for r in got[n]), "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "runs": got[n]}
            entry[n] = e
            line += "  | %s %.3f s (%.3f to %.3f) cpu %.2f, %d MB, %.2f MB file" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"], e["bytes"] / 1e6)
        for n in names[:-1]:
            line += "  | %s takes %.2f times as long as %s" % (n, entry[n]["median"] / entry[names[-1]]["median"], names[-1])
        print(line, flush=True)
        result["clips"].setdefault(name, {}).update(entry)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    shutil.rmtree(WORK)


main()
