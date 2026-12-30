#!/usr/bin/env python3
"""Times bbh264 against ffmpeg: whole programs, from a file in memory to raw pictures in memory.

    python3 -I bench.py BBH264 OUT.json CLIP... [--runs N] [--cases NAME,NAME] [--work DIR]

DIR (default /dev/shm/bbh264-bench) has to be in memory: clips and the program are copied there, and every run writes its pictures there
to a new file; the old one is removed first. All cases of a clip are run in turn, once for warming up and then N times (10). The
table gives the median with the range, processor time, and the most memory. Nothing else may run on the machine; before each run the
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

BEST = ["-an", "-sn", "-dn", "-filter_threads", "1"]


def ffmpeg(threads, before=(), more=()):
    return lambda bb, clip, out: ["ffmpeg", "-v", "error", "-nostdin"] + (["-threads", str(threads)] if threads else []) + list(before) + ["-i", clip, "-map", "0:v:0"] + list(more) + ["-fps_mode", "passthrough", "-f", "rawvideo", "-y", out]


def bbh264(*more):
    return lambda bb, clip, out: [bb, "decode", clip] + list(more) + ["-o", out]


CASES = {
    "ffmpeg": ffmpeg(8, more=BEST),
    "bbh264": bbh264(),
    "ffmpeg default": ffmpeg(0),
    "ffmpeg 4 threads": ffmpeg(4, more=BEST),
    "ffmpeg 6 threads": ffmpeg(6, more=BEST),
    "ffmpeg 12 threads": ffmpeg(12, more=BEST),
    "ffmpeg slices": ffmpeg(4, before=["-thread_type", "slice"], more=BEST),
    "ffmpeg 1 thread": ffmpeg(1, more=BEST),
    "bbh264 1 thread": bbh264("--threads", "1"),
    "bbh264 4 threads": bbh264("--threads", "4"),
    "ffmpeg key frames": ffmpeg(8, before=["-discard", "nokey"], more=BEST),
    "ffmpeg nokey": ffmpeg(8, before=["-skip_frame", "nokey"], more=BEST),
    "bbh264 key frames": bbh264("--keyframes"),
}


def steal():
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
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / 1024, "bytes": os.path.getsize(out), "steal": steal() - taken}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("clips", nargs="+")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--cases", default="ffmpeg,bbh264")
    a.add_argument("--work", default="/dev/shm/bbh264-bench")
    o = a.parse_args()
    os.makedirs(o.work, exist_ok=True)
    tool, out = os.path.join(o.work, "bbh264"), os.path.join(o.work, "out.yuv")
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
            entry[n] = {"command": " ".join(CASES[n]("bbh264", "IN", "OUT")), "median": st.median(walls), "min": min(walls), "max": max(walls), "cpu": st.median(r["cpu"] for r in got[n]), "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "runs": got[n]}
        result["clips"][os.path.basename(path)] = entry
        line = "%-22s" % os.path.basename(path)
        for n in names:
            e = entry[n]
            line += "  %s %.3f s (%.3f to %.3f), cpu %.2f s, %d MB" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"])
        if len(names) > 1:
            q = entry[names[1]]["median"] / entry[names[0]]["median"]
            ratios.append(q)
            line += "  ratio %.2f" % q
            if entry[names[1]]["bytes"] != entry[names[0]]["bytes"]:
                line += "  DIFFERENT SIZES"
        print(line, flush=True)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    if ratios:
        print("%s / %s: median of the clips' ratios %.2f (%.2f to %.2f)" % (names[1], names[0], st.median(ratios), min(ratios), max(ratios)))
        result["median_ratio"] = st.median(ratios)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    if os.path.exists(out):
        os.remove(out)


main()
