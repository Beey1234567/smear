#!/usr/bin/env python3
"""Makes the tables of docs/convert.md out of the raw results: python3 -I report.py MATCH.json SPEED.json

The opponent of a clip is the fastest ffmpeg command whose VMAF at our size is at most one point below ours. If there is none, it is the one with the best
VMAF, and the clip is marked."""
import json
import statistics as st
import sys

match, speed = (json.load(open(x))["clips"] for x in sys.argv[1:3])
ratios = {"rule": [], "fastest": [], "close": []}
print("| Clip | `bbconvert` | ffmpeg by the rule | Times as fast | Fastest ffmpeg | Times as fast | ffmpeg within 1 point | Times as fast | Processor time | Memory |")
print("|---|---|---|---|---|---|---|---|---|---|")
quality = []
for name, e in speed.items():
    m, bb = match[name], e["bb"]
    others = {k: v for k, v in e.items() if k not in ("bb", "bicubic close") and "usual" not in k}
    good = {k: v for k, v in others.items() if m["scalers"][k]["vmaf"] >= m["vmaf"] - 1}
    rule = min(good, key=lambda k: good[k]["median"]) if good else max(others, key=lambda k: m["scalers"][k]["vmaf"])
    fast = min(others, key=lambda k: others[k]["median"])

    def show(x):
        return "%.3f s (%.3f to %.3f)" % (x["median"], x["min"], x["max"])
    r = [e[k]["median"] / bb["median"] for k in (rule, fast)]
    ratios["rule"].append((name, r[0]))
    ratios["fastest"].append((name, r[1]))
    line = "| `%s` | %s | %s, %s%s | %.2f | %s, %.3f s | %.2f |" % (name, show(bb), rule, show(e[rule]), "" if good else " *", r[0], fast, e[fast]["median"], r[1])
    if "bicubic close" in e:
        c = e["bicubic close"]
        ratios["close"].append((name, c["median"] / bb["median"]))
        line += " %.3f s, %.2f MB | %.2f |" % (c["median"], c["bytes"] / 1e6, c["median"] / bb["median"])
    else:
        line += " | |"
    print(line + " %.2f s, %.2f s | %d MB, %d MB |" % (bb["cpu"], e[rule]["cpu"], bb["rss_mb"], e[rule]["rss_mb"]))
    s = m["scalers"]
    quality.append("| `%s` | %.2f MB | %.1f | %s |" % (name, m["size"] / 1e6, m["vmaf"], " | ".join("%.1f (QP %d, %.2f MB)" % (x["vmaf"], x["qp"], e[k]["bytes"] / 1e6) for k, x in s.items())))
print()
for part, start in (("1080p to 720p", "hd"), ("4K to 1080p", "uhd"), ("all", "")):
    print(part + ":", ", ".join("%s %.2f (%.2f to %.2f)" % (k, st.median(x), min(x), max(x)) for k, v in ratios.items() if v for x in [[r for n, r in v if n.startswith(start)]] if x))
print()
print("| Clip | Size | VMAF of `bbconvert` | " + " | ".join("ffmpeg, " + k for k in next(iter(match.values()))["scalers"]) + " |")
print("|---|---|---|" + "---|" * len(next(iter(match.values()))["scalers"]))
print("\n".join(quality))
steal = [r["steal"] / r["wall"] / 4 for e in speed.values() for c in e.values() for r in c["runs"]]
print("\nTime taken by the host: %.1f %% on average" % (100 * sum(steal) / len(steal)))
