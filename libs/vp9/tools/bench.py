#!/usr/bin/env python3
"""Times bbvp9 against ffmpeg and libvpx: whole programs, from a file in memory to raw pictures in memory.

    python3 -I bench.py BBVP9 OUT.json CLIP... [--runs N] [--cases NAME,NAME] [--work DIR]

All three decoders write samples at the source bit depth, including 10- and 12-bit Profile 2.
DIR (default /dev/shm/bbvp9-bench) has to be in memory: clips and the program are copied there, and every run writes its pictures there
to a new file; the old one is removed first. All cases of a clip are run in turn, once for warming up and then N times (10). The
table gives the median with the range, processor time, and the most memory; the ratio is against the fastest of the other programs on that clip. Nothing else may run on the machine; before each run the
script waits while a snapshot of the sandbox (ascii-capture) is being taken, and it notes the time that the host took away (steal).
"""
import argparse
import json
import os
import platform
import resource
import shutil
import statistics as st
import subprocess
import time

RSS_UNIT = 1024 * 1024 if platform.system() == "Darwin" else 1024
BEST = ["-an", "-sn", "-dn", "-filter_threads", "1"]


def ffmpeg(threads, before=(), more=()):
    return lambda bb, clip, out: ["ffmpeg", "-v", "error", "-nostdin"] + (["-threads", str(threads)] if threads else []) + list(before) + ["-i", clip, "-map", "0:v:0"] + list(more) + ["-fps_mode", "passthrough", "-f", "rawvideo", "-y", out]


def bbvp9(*more):
    return lambda bb, clip, out: [bb, "decode", clip] + list(more) + ["-o", out]


def vpxdec(threads, *more):
    return lambda bb, clip, out: ["vpxdec", "--codec=vp9", "--rawvideo", "-t", str(threads)] + list(more) + ["-o", out, clip]


CASES = {
    "ffmpeg": ffmpeg(8, more=BEST),
    "bbvp9": bbvp9(),
    "ffmpeg default": ffmpeg(0),
    "ffmpeg 4 threads": ffmpeg(4, more=BEST),
    "ffmpeg 5 threads": ffmpeg(5, more=BEST),
    "ffmpeg 6 threads": ffmpeg(6, more=BEST),
    "ffmpeg 12 threads": ffmpeg(12, more=BEST),
    "ffmpeg slices": ffmpeg(4, before=["-thread_type", "slice"], more=BEST),
    "ffmpeg 1 thread": ffmpeg(1, more=BEST),
    "libvpx": vpxdec(4, "--row-mt=1"),
    "libvpx tiles": vpxdec(4),
    "libvpx rows": vpxdec(4, "--row-mt=1", "--lpf-opt=1"),
    "libvpx 8 threads": vpxdec(8, "--row-mt=1"),
    "libvpx 1 thread": vpxdec(1),
    "bbvp9 1 thread": bbvp9("--threads", "1"),
    "bbvp9 4 threads": bbvp9("--threads", "4"),
    "bbvp9 6 threads": bbvp9("--threads", "6"),
}


def steal():
    if not os.path.exists("/proc/stat"):
        return 0
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(cmd, out):
    while subprocess.run(["pgrep", "-x", "ascii-capture|assembler"], capture_output=True).returncode == 0:
        time.sleep(0.3)
    if os.path.exists(out):
        os.remove(out)
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(cmd))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / RSS_UNIT, "bytes": os.path.getsize(out), "steal": steal() - taken}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("clips", nargs="+")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--cases", default="ffmpeg,bbvp9")
    a.add_argument("--work", default="/dev/shm/bbvp9-bench")
    o = a.parse_args()
    os.makedirs(o.work, exist_ok=True)
    tool, out = os.path.join(o.work, "bbvp9"), os.path.join(o.work, "out.yuv")
    shutil.copy(o.tool, tool)
    names = o.cases.split(",")
    result = {"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0], "runs": o.runs, "clips": {}}
    ratios = []
    for path in o.clips:
        clip = os.path.join(o.work, os.path.basename(path))
        shutil.copy(path, clip)
        got = {n: [] for n in names}
        for i in range(o.runs + 1):
            for n in names:
                r = run(CASES[n](tool, clip, out), out)
                if i:
                    got[n].append(r)
        os.remove(clip)
        entry = {}
        for n in names:
            walls = [r["wall"] for r in got[n]]
            entry[n] = {"command": " ".join(CASES[n]("bbvp9", "IN", "OUT")), "median": st.median(walls), "min": min(walls), "max": max(walls), "cpu": st.median(r["cpu"] for r in got[n]), "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "runs": got[n]}
        result["clips"][os.path.basename(path)] = entry
        line = "%-22s" % os.path.basename(path)
        for n in names:
            e = entry[n]
            line += "  %s %.3f s (%.3f to %.3f), cpu %.2f s, %d MB" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"])
        mine = [n for n in names if n.startswith("bbvp9")][-1:]
        others = [n for n in names if not n.startswith("bbvp9")]
        if mine and others:
            best = min(others, key=lambda n: entry[n]["median"])
            q = entry[mine[0]]["median"] / entry[best]["median"]
            entry["ratio"] = {"against": best, "time": q}
            ratios.append(q)
            line += "  ratio %.2f against %s" % (q, best)
            if len(set(entry[n]["bytes"] for n in names)) > 1:
                line += "  DIFFERENT SIZES"
        print(line, flush=True)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    if ratios:
        print("bbvp9 against the fastest other: median of the clips' ratios %.2f (%.2f to %.2f)" % (st.median(ratios), min(ratios), max(ratios)))
        result["median_ratio"] = st.median(ratios)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    if os.path.exists(out):
        os.remove(out)


main()
