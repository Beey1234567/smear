"""Tables for docs/resample.md from the raw results: report.py RESULTS_DIR"""
import glob, gzip, json, os, statistics as st, sys
import numpy as np

D = sys.argv[1]
for p in sorted(glob.glob(f"{D}/time-*.json")):
    r = json.load(open(p))
    ours = {}
    rows = []
    for name in r["commands"]:
        x = [y for y in r["runs"] if y["name"] == name]
        w = [y["wall"] for y in x]
        rows.append((name, st.median(w), min(w), max(w), st.median(y["cpu"] for y in x), max(y["mb"] for y in x)))
    base = next((y[1] for y in rows if y[0] == "bbresample" or y[0] == "ffmpeg alone"), None)
    print(f"\n### {os.path.basename(p)}, {len(w)} runs\n\n| | seconds, median (range) | processor seconds | memory MB | times {rows[0][0] if base else ''} |\n|---|---|---|---|---|")
    for n, m, lo, hi, c, mb in rows:
        print(f"| {n} | {m:.3f} ({lo:.3f} to {hi:.3f}) | {c:.2f} | {mb:.0f} | {m / base:.2f} |" if base else f"| {n} | {m:.3f} ({lo:.3f} to {hi:.3f}) | {c:.2f} | {mb:.0f} | |")

q = json.load(gzip.open(f"{D}/quality.json.gz", "rt"))
for case, ways in q.items():
    a, b, _ = case.split("-")
    low = min(int(a), int(b)) / 2
    print(f"\n### {case}\n\n| | loss at 80 % | 90 % | 95 % | 97 % | 99 % | noise under the input, worst below 90 % | sine at 100.3 % | 103 % | 105 % | 110 % | 120 % and above | time offset, samples |\n" + "|---" * 13 + "|")
    for n, r in ways.items():
        t = r["tones"]
        first = t[0]["gain"]
        at = lambda p: next(f"{abs(round(first - x['gain'], 2)):.2f}" for x in t if abs(x["f"] / low - p) < 0.002)
        al = lambda p: next((f"{x['alias']:.0f}" for x in t if abs(x["f"] / low - p) < 0.002), "") if a > b or int(a) > int(b) else ""
        up = [x["alias"] for x in t if "alias" in x and x["f"] > 1.19 * low]
        print(f"| {n} | {at(.8)} | {at(.9)} | {at(.95)} | {at(.97)} | {at(.99)} | {max(x['rest'] for x in t if 'rest' in x and x['f'] < .905 * low):.0f} | {al(1.003)} | {al(1.03)} | {al(1.05)} | {al(1.1)} | {max(up):.0f} |" if up else
              f"| {n} | {at(.8)} | {at(.9)} | {at(.95)} | {at(.97)} | {at(.99)} | {max(x['rest'] for x in t if 'rest' in x and x['f'] < .905 * low):.0f} | {al(1.003)} | {al(1.03)} | {al(1.05)} | {al(1.1)} | |",
              f"{max(abs(x['delay']) for x in t if 'delay' in x and 100 < x['f'] < .9 * low):.4f} |")
