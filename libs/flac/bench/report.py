"""Tables for docs/flac.md from the raw timings: report.py RESULTS_DIR"""
import collections, json, statistics, sys

D = sys.argv[1]


def load(name):
    rows = collections.defaultdict(lambda: collections.defaultdict(list))
    for l in open(f"{D}/{name}.jsonl"):
        r = json.loads(l)
        rows[r["label"]][r["name"]].append(r)
    return rows


def med(r, k="seconds"): return statistics.median(x[k] for x in r)
def span(r): return f"{med(r):.2f} ({min(x['seconds'] for x in r):.2f} to {max(x['seconds'] for x in r):.2f})"


def versus(rows, ours, others, title):
    """Our command against the quickest of the others whose file is at least 0.99 times as large as ours."""
    print(f"\n{title}\n\n| Sound | {ours} | Quickest other | Its time | Times faster | Size, ours to theirs |\n|---|---|---|---|---|---|")
    ratios = []
    for s, by in rows.items():
        o = by[ours]
        names = [n for n in by if others(n) and by[n][0]["size"] >= 0.99 * o[0]["size"]]
        n = min(names, key=lambda n: med(by[n]))
        ratios.append(med(by[n]) / med(o))
        print(f"| {s} | {span(o)} | `{n}` | {span(by[n])} | {ratios[-1]:.2f} | {o[0]['size'] / by[n][0]['size']:.3f} |")
    print(f"| **median** | | | | **{statistics.median(ratios):.2f}** | |")


def everything(rows, title):
    print(f"\n{title}\n")
    for s, by in rows.items():
        print(f"{s}\n\n| Command | Seconds | Processor | File, MB |\n|---|---|---|---|")
        for n, r in by.items(): print(f"| `{n}` | {span(r)} | {med(r, 'cpu'):.2f} | {r[0]['size'] / 1e6:.1f} |")
        print()


e = load("encode")
versus(e, "bbflac", lambda n: "md5" not in n and n != "bbflac", "Encode, with MD5")
versus(e, "bbflac --no-md5", lambda n: "--no-md5-sum" in n, "Encode, without MD5 on both sides")
versus(e, "bbflac", lambda n: "--no-md5-sum" in n, "Encode, ours with MD5 and the others without")
d = load("decode")
versus(d, "bbflac", lambda n: n != "bbflac", "Decode")
everything(e, "All encode")
everything(d, "All decode")
try: everything(load("one"), "Other settings")
except FileNotFoundError: pass
