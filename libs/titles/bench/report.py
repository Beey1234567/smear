"""Prints the tables of docs/titles.md from speed.json.   python3 report.py speed.json"""
import json, statistics, sys

d = json.load(open(sys.argv[1]))
m = lambda r, k="wall": statistics.median(x[k] for x in r)


def cell(r):
    w = [x["wall"] for x in r]
    return f"{m(r):.3f} ({min(w):.3f} to {max(w):.3f})"


TITLES = {"files": "4 processors, file to file, both in memory", "one": "One processor, file to file, both in memory", "away": "4 processors, file in memory to nowhere (`-o - > /dev/null`)"}
for t in ("files", "one", "away"):
    names = [k for k in next(iter(d[t].values()))["cases"]]
    print(f"\n### {TITLES[t]}\n\n| clip | " + " | ".join(names) + " |\n|---" * 1 + "|---" * len(names) + "|")
    for c, e in d[t].items():
        print(f"| {c} | " + " | ".join(cell(e["cases"][k]["runs"]) for k in names) + " |")
    print("\n| clip | fastest single command | ratio | fastest of all | ratio | processor time, bbtitles and single command | memory |\n|---|---|---|---|---|---|---|")
    one, any_ = [], []
    for c, e in d[t].items():
        me, a, b = (e["cases"][k]["runs"] for k in ("bbtitles", e["best alone"], e["best"]))
        one.append(m(a) / m(me))
        any_.append(m(b) / m(me))
        print(f"| {c} | {e['best alone'][7:]} | {one[-1]:.2f} | {e['best'][7:]} | {any_[-1]:.2f} | {m(me, 'cpu'):.2f} s, {m(a, 'cpu'):.2f} s | {max(x['mb'] for x in me):.0f} MB, {max(x['mb'] for x in a):.0f} MB |")
    print(f"| median | | **{statistics.median(one):.2f}** | | **{statistics.median(any_):.2f}** | | |")
