#!/usr/bin/env python3
"""Compares the speed of two versions of bbh264, with a second copy of the old one as a control.

    python3 -I before_after.py OLD NEW OUT.json CLIP... [--runs N] [--threads N] [--frames N] [--work DIR]

The three programs take turns, in an order drawn anew for every round, each writing its pictures to a new file in memory. For every
round the time of the copy and of the new version is divided by that of the old one; the table gives the medians of these ratios, for the whole time and for
processor time. What the copy differs from 1 is what this machine cannot tell. Without --threads the programs choose.
"""
import argparse
import json
import os
import random
import shutil
import statistics as st
import subprocess
import time


def run(cmd, out):
    if os.path.exists(out):
        os.remove(out)
    start = time.perf_counter()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(cmd))
    return took, use.ru_utime + use.ru_stime


def main():
    a = argparse.ArgumentParser()
    a.add_argument("old")
    a.add_argument("new")
    a.add_argument("result")
    a.add_argument("clips", nargs="+")
    a.add_argument("--runs", type=int, default=20)
    a.add_argument("--threads", type=int, default=0)
    a.add_argument("--frames", type=int, default=0)
    a.add_argument("--work", default="/dev/shm/bbh264-before-after")
    o = a.parse_args()
    os.makedirs(o.work, exist_ok=True)
    names = ["old", "copy", "new"]
    dice = random.Random(1)
    more = (["--threads", str(o.threads)] if o.threads else []) + (["--frames", str(o.frames)] if o.frames else [])
    source = {"old": o.old, "copy": o.old, "new": o.new}
    out = os.path.join(o.work, "out.yuv")
    result = {"runs": o.runs, "threads": o.threads, "frames": o.frames, "clips": {}}
    everything = {"copy": ([], []), "new": ([], [])}
    for path in o.clips:
        clip = os.path.join(o.work, os.path.basename(path))
        shutil.copy(path, clip)
        got = {n: [] for n in names}
        for i in range(o.runs + 1):
            # Where a program lies in memory changes its speed by more than a percent, so every round gets fresh copies.
            for n in dice.sample(names, 3):
                if os.path.exists(os.path.join(o.work, n)):
                    os.remove(os.path.join(o.work, n))
                shutil.copy(source[n], os.path.join(o.work, n))
            for n in dice.sample(names, 3):
                r = run([os.path.join(o.work, n), "decode", clip] + more + ["-o", out], out)
                if i:
                    got[n].append(r)
        os.remove(clip)
        line = "%-24s old %.3f s" % (os.path.basename(path), st.median(r[0] for r in got["old"]))
        for n in ("copy", "new"):
            q = [[x[k] / y[k] for x, y in zip(got[n], got["old"])] for k in (0, 1)]
            for k in (0, 1):
                everything[n][k].extend(q[k])
            line += "  %s: time %.3f, processor %.3f" % (n, st.median(q[0]), st.median(q[1]))
        print(line, flush=True)
        result["clips"][os.path.basename(path)] = got
        with open(o.result, "w") as f:
            json.dump(result, f)
    for n in ("copy", "new"):
        t, c = everything[n]
        print("%-5s all rounds of all clips: time %.3f, processor %.3f" % (n, st.median(t), st.median(c)))
    os.remove(out)


main()
