#!/usr/bin/env python3
"""Turns raw results into the tables of docs/hevcenc.md.

    python3 tables.py SIZES.json SPEED.json
"""
import importlib.util
import json
import os
import statistics
import sys

here = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("bd", os.path.join(here, "bd.py"))
bd = importlib.util.module_from_spec(s)
with open(s.origin) as f:
    exec(compile(f.read().rsplit("\nmain()", 1)[0], s.origin, "exec"), bd.__dict__)

ONE, TWO, THREE = "bb/--speed/1", "bb/--speed/2", "bb/--speed/3"
NAMES = {ONE: "speed 1", TWO: "speed 2", THREE: "speed 3", "ultrafast/ssim": "`ultrafast`", "superfast/ssim": "`superfast`", "veryfast/ssim": "`veryfast`", "medium/ssim": "`medium`", "x264-medium": "x264 `medium`"}
TUNED = ["crowd_run", "pedestrian", "tractor", "worldcup"]
SVT = ["crowd_run", "old_town", "in_to_tree", "ducks", "park_joy"]
DRAWN = ["glasshalf"]
clips = {}
for k, q in json.load(open(sys.argv[1])).items():
    clip, case, point, frames = k.split("|")
    clips.setdefault(clip, {}).setdefault(case, []).append(q)


def pair(clip, case, base):
    c = clips[clip]
    return [100 * bd.ratio(c[base], c[case], key) - 100 for key in ("vmaf", "ssim_db")]


def show(v):
    return "%+.0f %%" % v if abs(v) >= 0.5 else "0 %"


order = sorted(clips, key=lambda c: (c in DRAWN, c in SVT, c in TUNED, c))
groups = [("All real clips (%d)", [c for c in order if c not in DRAWN]), ("Without those from SVT (%d)", [c for c in order if c not in DRAWN + SVT]), ("Never used for tuning (%d)", [c for c in order if c not in DRAWN + TUNED])]


def table(columns):
    print("| Clip | " + " | ".join("%s against %s, VMAF | SSIM" % (NAMES[a], NAMES[b]) for a, b in columns) + " |")
    print("|---|" + "---|" * (2 * len(columns)))
    for c in order:
        print("| %s%s%s | " % (c, " (t)" if c in TUNED else "", " (S)" if c in SVT else "") + " | ".join(" | ".join(show(v) for v in pair(c, a, b)) for a, b in columns) + " |")
    for title, group in groups:
        print("| **%s** | " % (title % len(group)) + " | ".join(" | ".join("**%s**" % show(statistics.median(pair(c, a, b)[i] for c in group)) for i in (0, 1)) for a, b in columns) + " |")
    print()


table([(ONE, "superfast/ssim"), (ONE, "veryfast/ssim"), (ONE, "medium/ssim"), (ONE, "x264-medium")])
table([(TWO, "ultrafast/ssim"), (TWO, "superfast/ssim"), (THREE, "ultrafast/ssim"), (THREE, "superfast/ssim")])
if len(sys.argv) > 2:
    speed = json.load(open(sys.argv[2]))["clips"]
    cases = [ONE, "superfast/ssim", "veryfast/ssim", "medium/ssim", TWO, THREE, "ultrafast/ssim"]
    timed = [c for c in order if c in speed]
    cases = [k for k in cases if all(k in speed[c] for c in timed)]
    print("| Clip | " + " | ".join(NAMES[c] for c in cases) + " |\n|---|" + "---|" * len(cases))
    for c in timed:
        print("| %s | " % c + " | ".join("%.2f (%.2f to %.2f)" % (speed[c][k]["wall"], speed[c][k]["least"], speed[c][k]["most"]) for k in cases) + " |")
    print("| **Median share of the time of `superfast`** | " + " | ".join("**%.2f**" % statistics.median(speed[c][k]["wall"] / speed[c]["superfast/ssim"]["wall"] for c in timed) for k in cases) + " |")
    print("| Processor time, the same | " + " | ".join("%.2f" % statistics.median(speed[c][k]["cpu"] / speed[c]["superfast/ssim"]["cpu"] for c in timed) for k in cases) + " |")
    print("| Most memory, MB, median | " + " | ".join("%.0f" % statistics.median(speed[c][k]["rss_mb"] for c in timed) for k in cases) + " |\n")
    print("| Clip | Time of speed 1 | Nearest preset | Its time | Size against it, VMAF | SSIM |\n|---|---|---|---|---|---|")
    rows = []
    for c in timed:
        t = speed[c][ONE]["wall"]
        near = min((k for k in cases if not k.startswith("bb")), key=lambda k: abs(speed[c][k]["wall"] / t - 1))
        rows.append((c, pair(c, ONE, near)))
        print("| %s | %.2f | %s | %.2f | %s | %s |" % (c, t, NAMES[near], speed[c][near]["wall"], *(show(v) for v in rows[-1][1])))
    for title, group in groups:
        g = [r for c, r in rows if c in group]
        print("| **%s** | | | | **%s** | **%s** |" % (title % len(g), *(show(statistics.median(r[i] for r in g)) for i in (0, 1))))
