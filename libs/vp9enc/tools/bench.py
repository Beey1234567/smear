#!/usr/bin/env python3
"""Times encoders: whole programs, from raw pictures in memory to a file in memory, at the same quality.

    python3 bench.py BBVP9ENC FFMPEG OUT.json NAMES CLIP.y4m... --curves CURVES.json [--anchor own-5|32] [--runs 10] [--pictures N]
    python3 bench.py --show OUT.json [NAMES]

NAMES are separated by commas, see commands.py. CURVES.json comes from quality.py and has every name for every clip. For each clip every name gets the quality setting that comes nearest to the
VMAF that the anchor has there, by straight lines between the points of its curve. The clip lies in /dev/shm, and so does every new file; the old one is removed before each run. All names take turns, once
for warming up and then --runs times. The result has the median with the range, processor time, and the most memory. Nothing else may run on the machine. In a virtual machine the host may take processors away; a run in which it took more
than --steal of them is repeated at once, at most three times, and the least disturbed one counts, whatever the times were.
"""
import argparse
import json
import os
import platform
import shutil
import statistics as st
import subprocess
import time

from commands import commands

WORK = "/dev/shm/bbvp9enc-bench"


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(steps, out):
    if os.path.exists(out):
        os.remove(out)
    taken, start = steal(), time.perf_counter()
    cpu, rss = 0, 0
    for c in steps:
        p = subprocess.Popen(c, stdin=subprocess.DEVNULL)
        _, status, use = os.wait4(p.pid, 0)
        if status:
            raise SystemExit("failed: " + " ".join(c))
        cpu, rss = cpu + use.ru_utime + use.ru_stime, max(rss, use.ru_maxrss / 1024)
    return {"wall": round(time.perf_counter() - start, 4), "cpu": round(cpu, 3), "rss_mb": round(rss, 1), "bytes": os.path.getsize(out), "steal": round(steal() - taken, 3)}


def setting(points, name, clip, vmaf):
    c = sorted((int(k.rsplit("|", 1)[1]), v[1]) for k, v in points.items() if k.rsplit("|", 1)[0] == name + "|" + clip)
    if not c:
        raise SystemExit("no curve for %s and %s" % (name, clip))
    # Qualities fall while the setting rises.
    if vmaf >= c[0][1]:
        return c[0][0]
    for (a, x), (b, y) in zip(c, c[1:]):
        if y <= vmaf <= x and x > y:
            return round(a + (b - a) * (x - vmaf) / (x - y))
    return c[-1][0]


def show(result, names=None):
    names = names or list(next(iter(result["clips"].values())))
    print("| Clip | " + " | ".join(names) + " |")
    print("|---" * (len(names) + 1) + "|")
    for c, e in result["clips"].items():
        print("| %s | " % c + " | ".join("%.2f (%.2f to %.2f)" % (e[n]["median"], e[n]["min"], e[n]["max"]) if n in e else "" for n in names) + " |")
    for n in names:
        v = [e[n] for e in result["clips"].values() if n in e]
        print("%-16s median %.2f s, %.1f pictures/s, processor %.2f s, memory %d to %d MB" % (n, st.median(x["median"] for x in v), st.median(x["pictures"] / x["median"] for x in v), st.median(x["cpu"] for x in v), min(x["rss_mb"] for x in v), max(x["rss_mb"] for x in v)))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--show")
    a.add_argument("--curves")
    a.add_argument("--anchor", default="own-5|32")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--steal", type=float, default=0.05, help="the largest part of the processors that the host of a virtual machine may take in a run")
    a.add_argument("--pictures", type=int, default=0)
    a.add_argument("rest", nargs="*")
    o = a.parse_args()
    if o.show:
        with open(o.show) as f:
            show(json.load(f), o.rest[0].split(",") if o.rest else None)
        return
    tool, ffmpeg, path, names, *clips = o.rest
    names = names.split(",")
    with open(o.curves) as f:
        points = json.load(f)
    result = {"clips": {}}
    if os.path.exists(path):
        with open(path) as f:
            result = json.load(f)
    version = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    result.update({"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": version, "runs": o.runs, "anchor": o.anchor})
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    clip, out = WORK + "/in.y4m", WORK + "/out.webm"
    for source in clips:
        name = os.path.basename(source)[:-4]
        subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", source] + (["-frames:v", str(o.pictures)] if o.pictures else []) + ["-y", clip], check=True)
        pictures = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", clip], capture_output=True, text=True).stdout.strip().strip(","))
        base, at = o.anchor.split("|")
        vmaf = points["%s|%s|%s" % (base, name, at)][1]
        steps = {n: (setting(points, n, name, vmaf), None) for n in names}
        got = {n: [] for n in names}
        repeated = {n: 0 for n in names}
        for i in range(o.runs + 1):
            for n in names:
                tries = []
                while not tries or tries[-1]["stolen"] > o.steal and len(tries) < 4:
                    r = run(commands(tool, ffmpeg, n, clip, steps[n][0], out, WORK + "/pass"), out)
                    tries.append(dict(r, stolen=round(r["steal"] / r["wall"] / os.cpu_count(), 3)))
                if i:
                    got[n].append(min(tries, key=lambda r: r["stolen"]))
                    repeated[n] += len(tries) - 1
        entry = result["clips"].setdefault(name, {})
        for n in names:
            w = [r["wall"] for r in got[n]]
            entry[n] = {"quality": steps[n][0], "vmaf": vmaf, "pictures": pictures, "median": st.median(w), "min": min(w), "max": max(w), "cpu": st.median(r["cpu"] for r in got[n]),
                        "rss_mb": max(r["rss_mb"] for r in got[n]), "repeated": repeated[n], "stolen": st.median(r["stolen"] for r in got[n]), "bytes": got[n][0]["bytes"], "command": " ; ".join(" ".join(c) for c in commands("bbvp9enc", "ffmpeg", n, "IN.y4m", steps[n][0], "OUT.webm", "PASS")), "runs": got[n]}
        print("%-14s" % name + "  ".join("%s@%d %.2f" % (n, entry[n]["quality"], entry[n]["median"]) for n in names) + "  %d repeated" % sum(repeated.values()), flush=True)
        with open(path, "w") as f:
            json.dump(result, f, indent=1)
    shutil.rmtree(WORK)


if __name__ == "__main__":
    main()
