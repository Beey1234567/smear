#!/usr/bin/env python3
"""Tables from the results of curves.py and bench.py.

    python3 -I report.py CURVES.json TIMING.json

For each clip the SVT-AV1 preset whose time (4 processors, --lp 5) is nearest to that of bbav1enc is found, and the sizes at equal quality (BD-rate) are compared with it.
"""
import json
import os
import statistics as st
import subprocess
import sys

curves, timing = sys.argv[1], json.load(open(sys.argv[2]))
folder = os.path.dirname(os.path.abspath(__file__))
rates = {}
for name in ["svt-%d" % p for p in range(8, 14)] + ["x264-medium"]:
    out = subprocess.run([sys.executable, "-I", folder + "/curves.py", curves, "--show", name, "--names", name + ",bb-1,bb-2"], capture_output=True, text=True, check=True).stdout
    for line in out.split("\n")[3:]:
        c = [x.strip() for x in line.split("|")[1:-1]]
        if c and not c[0].startswith("*"):
            rates[name, c[0]] = {"bb": [float(x) for x in c[-1].split(",")], "bb slow": [float(x) for x in c[-2].split(",")]}
clips = [c for c in timing["clips"] if ("svt-9", c) in rates]
for own in ("bb", "bb slow"):
    print("\n| Clip | %s | SVT 13 | 10 | 9 | 8 | nearest | size: VMAF, SSIM, PSNR | file at equal VMAF, --quality 140 |\n|---|---|---|---|---|---|---|---|---|" % own)
    all_ = []
    points = []
    for c in clips:
        t = timing["clips"][c]
        s = {p: t["svt %d lp 5" % p]["median"] for p in (13, 10, 9, 8)}
        mine = t[own]["median"]
        near = min(s, key=lambda p: abs(s[p] - mine))
        r = rates["svt-%d" % near, c][own]
        all_.append(r)
        points.append(100 * (t[own]["bytes"] / t["svt %d lp 5" % near]["bytes"] - 1))
        print("| %s | %.2f (%.2f to %.2f) | %s | %d | %s | %s |" % (c, mine, t[own]["min"], t[own]["max"], " | ".join("%.2f" % s[p] for p in (13, 10, 9, 8)), near, ", ".join("%+.0f" % x for x in r), "%+.0f" % points[-1] if own == "bb" else ""))
    print("Median: %s; files %+.1f" % (", ".join("%+.1f" % st.median(r[k] for r in all_) for k in range(3)), st.median(points)))
print("\n| Clip | bb 1 thread | SVT 13 | 10 | 9 | 8 | speed against 13, 10, 9, 8 | size against 13, 10, 9, 8 (VMAF/SSIM) |\n|---|---|---|---|---|---|---|---|")
speeds = []
for c in clips:
    t = timing["clips"][c]
    mine = t["bb 1 thread"]["median"]
    s = [t["svt %d 1 thread" % p]["median"] for p in (13, 10, 9, 8)]
    speeds.append([x / mine for x in s])
    print("| %s | %.2f (%.2f to %.2f) | %s | %s | %s |" % (c, mine, t["bb 1 thread"]["min"], t["bb 1 thread"]["max"], " | ".join("%.2f" % x for x in s), ", ".join("%.2f" % x for x in speeds[-1]), ", ".join("%+.0f/%+.0f" % tuple(rates["svt-%d" % p, c]["bb"][:2]) for p in (13, 10, 9, 8))))
print("Median speed: " + ", ".join("%.2f" % st.median(x[k] for x in speeds) for k in range(4)))
print("\n| Clip | 1 thread | 2 | 4 | memory with 1 and 4 threads | SVT 10 | SVT 10 lp 5 | x264 medium |\n|---|---|---|---|---|---|---|---|")
for c in clips:
    t = timing["clips"][c]
    print("| %s | %s | %s | %s | %s | %s |" % (c, " | ".join("%.2f" % t[k]["median"] for k in ("bb 1 thread", "bb 2 threads", "bb")), "%d, %d MB" % tuple(t[k]["rss_mb"] for k in ("bb 1 thread", "bb")), "%.2f s, %d MB" % (t["svt 10"]["median"], t["svt 10"]["rss_mb"]), "%.2f s, %d MB" % (t["svt 10 lp 5"]["median"], t["svt 10 lp 5"]["rss_mb"]), "%.2f s, %d MB" % (t["x264 medium"]["median"], t["x264 medium"]["rss_mb"])))
f = lambda k: st.median(timing["clips"][c][k]["median"] for c in clips)
g = lambda a, b: st.median(timing["clips"][c][a]["median"] / timing["clips"][c][b]["median"] for c in clips)
h = lambda a, b: st.median(timing["clips"][c][a]["cpu"] / timing["clips"][c][b]["cpu"] for c in clips)
for b in ("svt 13 lp 5", "svt 10 lp 5", "svt 9 lp 5", "svt 8 lp 5", "svt 10", "x264 medium", "bb 4 threads", "bb 1 thread"):
    print("time of bb against %s: %.2f, processor time %.2f; bb slow: %.2f" % (b, g("bb", b), h("bb", b), g("bb slow", b)))
r = [x for c in clips for k in ("bb", "svt 10 lp 5") for x in timing["clips"][c][k]["runs"]]
print("taken by the host: %.1f %% of the processors' time" % (100 * sum(x["steal"] for x in r) / sum(x["wall"] for x in r) / 4))
