#!/usr/bin/env python3
"""Times bbconvert against ffmpeg: whole programs, from a file in memory to a file in memory.

    python3 -I bench.py BBCONVERT FFMPEG MATCH.json OUT.json CLIPS_DIR [--clips NAME,NAME] [--cases NAME,NAME] [--runs N]

MATCH.json comes from match.py and says with which QP ffmpeg's files are as large as ours. The cases of a clip take turns, once for warming up and
then N times (10); the old result is removed before each run. The table gives the median with the range, processor time and the most memory. CLIPS_DIR and both
programs should lie in /dev/shm. Nothing else may run on the machine.
"""
import argparse
import json
import math
import os
import platform
import statistics as st
import subprocess
import time

OUT = "/dev/shm/bbconvert-bench.mp4"
a = argparse.ArgumentParser()
for x in ("tool", "ffmpeg", "match", "result", "clips_dir"):
    a.add_argument(x)
a.add_argument("--clips", default="")
a.add_argument("--cases", default="bb,bicubic,area")
a.add_argument("--runs", type=int, default=10)
o = a.parse_args()
match = json.load(open(o.match))


def command(case, clip, name):
    m = match["clips"][name]
    if case.startswith("bb"):
        return [o.tool, clip, "--height", str(m["height"]), "--quality", match["quality"], *case.split()[1:], "-o", OUT]
    # "bicubic"; "bicubic usual" with the default way to choose a quality and to decode; "bicubic close" with the QP whose VMAF is at most one point below
    # ours, worked out from the two that match.py measured, so that its file may be larger.
    flags = case.split()[0]
    usual = "usual" in case
    x = m["scalers"][flags]
    qp = x["qp"]
    if "close" in case:
        (a, va), (b, vb) = sorted((int(k), v) for k, v in x["vmafs"].items())
        qp = min(qp, math.floor(a + (va - (m["vmaf"] - 1)) / (va - vb)))
    return [o.ffmpeg, "-v", "error", "-nostdin"] + ([] if usual else ["-skip_loop_filter", match["smoothing"]]) + ["-i", clip, "-map", "0:v:0", "-map", "0:a:0",
            "-vf", "scale=-2:%d:flags=%s" % (m["height"], flags), "-c:v", "libx264", "-preset", "ultrafast"] + (["-crf", "29"] if usual else ["-qp", str(qp)]) + ["-c:a", "copy", "-movflags", "+faststart", "-y", OUT]


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(cmd):
    # Nothing else may run; the sandbox now and then takes a snapshot of its disk.
    while subprocess.run(["pgrep", "-x", "ascii-capture|assembler"], capture_output=True).returncode == 0:
        time.sleep(0.3)
    if os.path.exists(OUT):
        os.remove(OUT)
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(cmd))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / 1024, "bytes": os.path.getsize(OUT), "steal": steal() - taken}


cases = o.cases.split(",")
names = o.clips.split(",") if o.clips else list(match["clips"])
result = {"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": subprocess.run([o.ffmpeg, "-version"], capture_output=True, text=True).stdout.split("\n")[0], "runs": o.runs, "clips": {}}
ratios = {c: [] for c in cases[1:]}
for name in names:
    clip = os.path.join(o.clips_dir, name + ".mp4")
    got = {c: [] for c in cases}
    for i in range(o.runs + 1):
        for c in cases:
            r = run(command(c, clip, name))
            if i:
                got[c].append(r)
    entry = {}
    for c in cases:
        w = [r["wall"] for r in got[c]]
        entry[c] = {"command": " ".join(command(c, "IN", name)).replace(o.tool, "bbconvert").replace(o.ffmpeg, "ffmpeg"), "median": st.median(w), "min": min(w), "max": max(w), "cpu": st.median(r["cpu"] for r in got[c]),
                    "rss_mb": max(r["rss_mb"] for r in got[c]), "bytes": got[c][0]["bytes"], "runs": got[c]}
    line = name.ljust(16)
    for c in cases:
        e = entry[c]
        times = ""
        if c != cases[0]:
            x = e["median"] / entry[cases[0]]["median"]
            ratios[c].append(x)
            times = " = %.2f times" % x
        line += " | %s %.3f s (%.3f to %.3f) cpu %.2f %d MB %.2f MB%s" % (c, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"], e["bytes"] / 1e6, times)
    print(line, flush=True)
    result["clips"][name] = entry
    json.dump(result, open(o.result, "w"), indent=1)
os.remove(OUT)
for c in cases[1:]:
    print("median over %d clips: %s takes %.2f times as long (%.2f to %.2f)" % (len(names), c, st.median(ratios[c]), min(ratios[c]), max(ratios[c])))
