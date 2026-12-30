#!/usr/bin/env python3
"""Puts curves and times together: for each speed of bbvp9enc the setting of libvpx that takes the most similar time, and how much smaller or larger the files are at equal quality.

    python3 report.py CURVES.json TIMES.json [--markdown]

CURVES.json is from quality.py, TIMES.json from bench.py.
"""
import json
import statistics as st
import sys

from quality import SCALES, rate

curves, times = (json.load(open(p)) for p in sys.argv[1:3])
clips = [c for c in times["clips"]]
names = list(times["clips"][clips[0]])
own, other = [n for n in names if n.startswith("own")], [n for n in names if not n.startswith("own")]


def pace(a, b):
    """How many times as long b takes as a, median over the clips."""
    return st.median(times["clips"][c][b]["median"] / times["clips"][c][a]["median"] for c in clips)


for a in own:
    near = min(other, key=lambda b: abs(__import__("math").log(pace(a, b))))
    print("\n%s: nearest by time is %s, which takes %.2f times as long" % (a, near, pace(a, near)))
    for b in other:
        rows = [[rate(curves, b, a, c, s) for s in SCALES.values()] for c in clips]
        good = [[x for x in col if x == x] for col in zip(*rows)]
        print("  against %-12s time x %5.2f   " % (b, pace(a, b)) + "  ".join("%s %+6.1f (%+.0f to %+.0f)" % (s, st.median(v), min(v), max(v)) for s, v in zip(SCALES, good) if v) + ("   <-- nearest" if b == near else ""))
    print("  | Clip | time, %s | time, %s | VMAF | SSIM | PSNR |" % (a, near))
    for c in clips:
        e = times["clips"][c]
        print("  | %s | %.2f (%.2f to %.2f) | %.2f (%.2f to %.2f) | " % (c, e[a]["median"], e[a]["min"], e[a]["max"], e[near]["median"], e[near]["min"], e[near]["max"]) + " | ".join("%+.0f %%" % rate(curves, near, a, c, s) for s in SCALES.values()) + " |")
