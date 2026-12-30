#!/usr/bin/env python3
"""Tables for docs/capture.md from the raw results: python3 report.py time.json [ten.json]"""
import json
import statistics as st
import sys

NAMES = {"drawn": "drawn (tuned)", "wiki": "Wikipedia (tuned)", "debug": "Debugging", "worldcup": "World Cup", "walking": "Walking"}


def span(v, f="{:.2f}"):
    return f"{f.format(st.median(v))} ({f.format(min(v))} to {f.format(max(v))})"


r = json.load(open(sys.argv[1]))
at = lambda case, clip: [x for x in r if x["case"] == case and x["clip"] == clip]
print("| Content | `bbcapture` | ffmpeg, 4:2:0 | Times its processor time | ffmpeg, RGB | Times its processor time |\n|---|---|---|---|---|---|")
ratios = {"ff qp nv12 fast": [], "ff qp rgb": []}
for clip, name in NAMES.items():
    b = [x["cpu_per_second"] for x in at("bb", clip)]
    row = [name, span(b)]
    for case in ratios:
        f = [x["cpu_per_second"] for x in at(case, clip)]
        ratios[case].append(st.median(b) / st.median(f))
        row += [span(f), f"{ratios[case][-1]:.2f}"]
    print("| " + " | ".join(row) + " |")
print("| **Median** | | | **%.2f** | | **%.2f** |" % tuple(st.median(v) for v in ratios.values()))
print("\n| Content | Lost, `bbcapture` | Lost, ffmpeg 4:2:0 | Lost, ffmpeg RGB | Memory in MB | KB for a picture | X server, s for a second |\n|---|---|---|---|---|---|---|")
for clip, name in NAMES.items():
    cases = ["bb", "ff qp nv12 fast", "ff qp rgb"]
    print(f"| {name} | " + " | ".join(span([x["count"].get("lost_percent", 100) for x in at(c, clip)]) + " %" for c in cases) + " | " + ", ".join("%.0f" % st.median(x["rss_mb"] for x in at(c, clip)) for c in cases)
          + " | " + ", ".join("%.0f" % st.median(x["bytes"] / x["count"].get("pictures", 480) / 1000 for x in at(c, clip)) for c in cases) + " | " + ", ".join("%.2f" % st.median(x["server_cpu"] / 8 for x in at(c, clip)) for c in cases) + " |")
if len(sys.argv) > 2:
    print("\n| Content | Program | Lost of 36,000 | Longest gap | Twice | Processor time | Memory | Sound minus picture, first and last minute |\n|---|---|---|---|---|---|---|---|")
    for x in json.load(open(sys.argv[2])):
        c = x["count"]
        s = c.get("sound_minus_picture_ms", {})
        print(f"| {NAMES[x['clip']]} | {'`bbcapture`' if x['case'] == 'bb' else 'ffmpeg'} | {c['lost']} ({c['lost_percent']:.3f} %) | {c['longest_gap']} | {c['doubled']} | {x['cpu']:.0f} s | {x['rss_mb']} MB | {s.get('first minute')}, {s.get('last minute')} ms |")
