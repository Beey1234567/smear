#!/usr/bin/env python3
"""Times bbav1 against dav1d and libaom: whole programs, from a file in memory to raw pictures in memory.

    python3 -I bench.py BBAV1 OUT.json CLIP.mp4... [--runs N] [--cases NAME,NAME] [--work DIR] [--cpus LIST]

DIR (default /dev/shm/bbav1-bench) has to be in memory: clips and the program are copied there, and every run writes its pictures there to
a new file; the old one is removed first. The programs dav1d and aomdec do not read MP4 and get the same packets as IVF. All cases of a
clip are run in turn, once for warming up and then N times (10). Nothing else may run on the machine; before each run the script waits
while a snapshot of the sandbox (ascii-capture) is being taken, and it notes the time that the host took away (steal).
"""
import argparse
import json
import os
import platform
import shutil
import statistics as st
import subprocess
import time


def ffmpeg(threads, codec="libdav1d", before=(), pix=None):
    def make(bb, clip, out):
        t = ["-threads", str(threads)] if threads else []
        p = ["-pix_fmt", pix] if pix else []
        return ["ffmpeg", "-v", "error", "-nostdin"] + t + ["-c:v", codec] + list(before) + ["-i", clip + ".mp4", "-map", "0:v:0", "-an", "-sn", "-dn", "-filter_threads", "1", "-fps_mode", "passthrough"] + p + ["-f", "rawvideo", "-y", out]
    return make


def dav1d(*more):
    return lambda bb, clip, out: ["dav1d", "-q", "-i", clip + ".ivf", "--muxer", "yuv", "-o", out] + list(more)


def aomdec(threads):
    return lambda bb, clip, out: ["aomdec", "--rawvideo", "--threads=%d" % threads, "-o", out, clip + ".ivf"]


def bbav1(*more):
    return lambda bb, clip, out: [bb, "decode", clip + ".mp4"] + list(more) + ["-o", out]


CASES = {
    "ffmpeg": ffmpeg(0),
    "bbav1": bbav1(),
    "ffmpeg 4": ffmpeg(4),
    "ffmpeg 8": ffmpeg(8),
    "ffmpeg delay 1": ffmpeg(4, before=["-max_frame_delay", "1"]),
    "ffmpeg aom": ffmpeg(4, "libaom-av1"),
    "ffmpeg 1 thread": ffmpeg(1),
    "ffmpeg aom 1 thread": ffmpeg(1, "libaom-av1"),
    "dav1d": dav1d(),
    "dav1d 4": dav1d("--threads", "4"),
    "dav1d 8": dav1d("--threads", "8"),
    "dav1d 1 thread": dav1d("--threads", "1"),
    "dav1d 1 thread avx2": dav1d("--threads", "1", "--cpumask", "avx2"),
    "dav1d 1 thread plain": dav1d("--threads", "1", "--cpumask", "0"),
    "aomdec": aomdec(4),
    "aomdec 1 thread": aomdec(1),
    "bbav1 1 thread": bbav1("--threads", "1"),
    "bbav1 4 threads": bbav1("--threads", "4"),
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
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
    a.add_argument("--cases", default="ffmpeg,bbav1")
    a.add_argument("--work", default="/dev/shm/bbav1-bench")
    a.add_argument("--cpus", default="")
    o = a.parse_args()
    if o.cpus:
        os.sched_setaffinity(0, {int(c) for c in o.cpus.split(",")})
    os.makedirs(o.work, exist_ok=True)
    tool, out = os.path.join(o.work, "bbav1"), os.path.join(o.work, "out.yuv")
    names = o.cases.split(",")
    if any(n.startswith("bbav1") for n in names):
        shutil.copy(o.tool, tool)
    say = lambda c: subprocess.run(c, capture_output=True, text=True)
    result = {"machine": platform.platform(), "cores": os.cpu_count(), "cpus": o.cpus, "ffmpeg": say(["ffmpeg", "-version"]).stdout.split("\n")[0], "dav1d": say(["dav1d", "--version"]).stdout.strip(), "runs": o.runs, "clips": {}}
    ratios = []
    for path in o.clips:
        name = os.path.basename(path)[:-4]
        clip = os.path.join(o.work, name)
        shutil.copy(path, clip + ".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-c", "copy", "-y", clip + ".ivf"], check=True)
        got = {n: [] for n in names}
        for i in range(o.runs + 1):
            for n in names:
                r = run(CASES[n](tool, clip, out), out)
                if i:
                    got[n].append(r)
        os.remove(clip + ".mp4")
        os.remove(clip + ".ivf")
        entry = {}
        for n in names:
            walls = [r["wall"] for r in got[n]]
            entry[n] = {"command": " ".join(CASES[n]("bbav1", "IN", "OUT")), "median": st.median(walls), "min": min(walls), "max": max(walls), "cpu": st.median(r["cpu"] for r in got[n]), "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "runs": got[n]}
        result["clips"][name] = entry
        line = "%-16s" % name
        for n in names:
            e = entry[n]
            line += " | %s %.3f s (%.3f to %.3f), cpu %.2f s, %d MB" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"])
        if len(names) > 1:
            q = entry[names[1]]["median"] / entry[names[0]]["median"]
            ratios.append(q)
            line += " | ratio %.2f" % q
            if len({entry[n]["bytes"] for n in names}) > 1:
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
