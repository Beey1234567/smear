"""Prints the tables of docs/edit.md from speed.json. python3 report.py SPEED.json"""
import json, statistics, sys
from common import middle

d = json.load(open(sys.argv[1]))
clips = list(dict.fromkeys(v["clip"] for v in d.values()))
for c in clips:
    print(f"\n**{c}**\n\n| Edit | ffmpeg, fastest | `bbedit`, 4 cores | Times faster | `bbedit`, one core | Processor time, ffmpeg / `bbedit` |\n|---|---|---|---|---|---|")
    for v in d.values():
        if v["clip"] != c:
            continue
        r = v["runs"]
        f, b, o = r[v["rival"]], r["bbedit 4"], r["bbedit 1"]
        span = lambda x: f"{middle(x):.3f} s ({min(x)[0]:.3f} to {max(x)[0]:.3f})"
        print(f"| {v['edit']} | {span(f)} | {span(b)} | {v['ratio']:.2f} | {middle(o):.3f} s ({v['ratio_one']:.2f}) | {middle(f, 1):.2f} / {middle(b, 1):.2f} s |")
a = [v["ratio"] for v in d.values()]
print(f"\nall {len(a)}: median {statistics.median(a):.2f}, from {min(a):.2f} to {max(a):.2f}; 2 or more: {sum(x >= 2 for x in a)}; below 1.2: {sum(x < 1.2 for x in a)}; one core: median {statistics.median(v['ratio_one'] for v in d.values()):.2f}")
for e in dict.fromkeys(v["edit"] for v in d.values()):
    print(e, " ".join(f"{v['clip']} {v['ratio']:.2f} [{v['rival']}]" for v in d.values() if v["edit"] == e))
