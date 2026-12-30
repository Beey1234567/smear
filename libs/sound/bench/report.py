"""Prints the timing tables of docs/sound.md from the raw results: report.py RESULTS_DIR

"Times" is the time of a command divided by that of bbsound for the same job in the same table."""
import json, os, statistics as st, sys

R = sys.argv[1]
for t in ("four", "four-again", "trim", "inside", "one", "talk", "formats", "extra", "mp4", "s-volume", "s-mix", "s-fade", "s-cut", "s-join", "s-trim", "s-inside"):
    p = os.path.join(R, f"time-{t}.json")
    if not os.path.exists(p):
        continue
    d = json.load(open(p))
    print(f"\n#### {t}, {max(r['run'] for r in d['runs'])} runs\n\n| | seconds | times bbsound | processor seconds | memory MB |\n|---|---|---|---|---|")
    base = None
    for name in d["commands"]:
        w, c, m = ([r[k] for r in d["runs"] if r["name"] == name] for k in ("wall", "cpu", "mb"))
        if name.endswith("bbsound") and "|" not in name:
            base = st.median(w)
        ratio = f"{st.median(w) / base:.2f}" if base and not t.startswith(("s-", "mp4")) else ""
        print(f"| {name.replace('|', 'and')} | {st.median(w):.3f} ({min(w):.3f} to {max(w):.3f}) | {ratio} | {st.median(c):.2f} | {max(m):.0f} |")
