"""Makes the tables of docs/ffv1.md from the lines of speed.py: report.py SPEED.jsonl [SIZES.jsonl]"""
import collections, json, statistics, sys

runs = collections.OrderedDict()
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r["job"] != "sizes":
        runs.setdefault((r["job"], r["clip"]), collections.OrderedDict()).setdefault(r["name"], []).append(r)
KIND = {"8_420": "8 bit 4:2:0", "8_422": "8 bit 4:2:2", "10_420": "10 bit 4:2:0", "10_422": "10 bit 4:2:2"}


def cell(rows):
    w = [r["wall"] for r in rows]
    return f"{statistics.median(w):.2f} s ({min(w):.2f} to {max(w):.2f})"


def clip_name(clip):
    kind = next(k for k in KIND if clip.endswith("_" + k))
    return f"`{clip[:-len(kind) - 1]}`, {KIND[kind]}"


jobs = list(collections.OrderedDict.fromkeys(j for j, _ in runs))
for job in jobs:
    print(f"\n**{job[0].upper() + job[1:]}**\n")
    print("| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory |" + (" Size against that ffmpeg |" if job == "encode" else ""))
    print("|---|---|---|---|---|---|" + ("---|" if job == "encode" else ""))
    for (j, clip), names in runs.items():
        if j != job:
            continue
        ours = names["bbffv1"]
        assert all(len(v) == len(ours) for v in names.values())
        best = min((k for k in names if k != "bbffv1"), key=lambda k: statistics.median(r["wall"] for r in names[k]))
        f = names[best]
        ratio = statistics.median(r["wall"] for r in f) / statistics.median(r["wall"] for r in ours)
        cpu = lambda rows: f"{statistics.median(r['cpu'] for r in rows):.1f} s"
        mb = lambda rows: f"{max(r['mb'] for r in rows)} MB"
        size = f" {ours[0]['bytes'] / f[0]['bytes'] * 100 - 100:+.1f} % |" if job == "encode" else ""
        print(f"| {clip_name(clip)} | {cell(ours)} | {cell(f)}, `{best[7:]}` | **{ratio:.2f}** | {cpu(ours)}, {cpu(f)} | {mb(ours)}, {mb(f)} |{size}")

if len(sys.argv) > 2:
    print("\n**Sizes**\n")
    print("| Clip | Frames | bbffv1 | ffmpeg, default coder | | ffmpeg, range coder | | ffmpeg, context 1 | |\n|---|---|---|---|---|---|---|---|---|")
    for line in open(sys.argv[2]):
        r = json.loads(line)
        n = r["bbffv1"]
        cells = " | ".join(f"{r[k]:,} | {n / r[k] * 100 - 100:+.1f} %" for k in ("-slices 16", "-slices 16 -coder 1", "-slices 16 -context 1"))
        print(f"| {clip_name(r['clip'])} | {r['frames']} | {n:,} | {cells} |")
