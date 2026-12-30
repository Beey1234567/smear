"""Prints the tables of docs/frames.md and compares them with the fixed numbers.
python3 report.py OPPONENT.json SPEED.json [SPEED.json]   (raw pictures and whole jobs may be in two files)"""
import json, statistics, sys

found, speed = json.load(open(sys.argv[1])), {}
for name in sys.argv[2:]:
    speed.update(json.load(open(name)))
mid = lambda r: statistics.median(r["seconds"])
span = lambda r: f"{mid(r):.2f} ({min(r['seconds']):.2f} to {max(r['seconds']):.2f})"
mb = lambda b: f"{b / 1e6:.0f}"
CLIPS = list(found)


def table(name):
    rows = speed[name]
    small = "bbframes small" in rows[CLIPS[0]]
    default = "ffmpeg default" in rows[CLIPS[0]]
    print(f"\n### {name}\n")
    print("| clip | bbframes | ffmpeg, best | ratio |" + (" bbframes small |" if small else "") + (" ffmpeg default | ratio |" if default else ""))
    print("|---|---|---|---|" + ("---|" if small else "") + ("---|---|" if default else ""))
    best, plain = [], []
    for c in CLIPS:
        r = rows[c]
        a, b = r["bbframes"], r["ffmpeg best"]
        best.append(mid(b) / mid(a))
        line = f"| {c} | {span(a)} | {span(b)} | {best[-1]:.2f} |"
        if small:
            line += f" {span(r['bbframes small'])} |"
        if default:
            d = r["ffmpeg default"]
            plain.append(mid(d) / mid(a))
            line += f" {span(d)} | {plain[-1]:.2f} |"
        print(line)
    print(f"| median | | | **{statistics.median(best):.2f}** |" + (" |" if small else "") + (f" | {statistics.median(plain):.2f} |" if default else ""))
    return statistics.median(best), min(best)


marks = {t: table(t) for t in speed}
print("\n### Commands of the opponent\n")
print("| clip | raw pictures | whole job |\n|---|---|---|")


def way(table, clip):
    parts = speed[table][clip]["ffmpeg best"]["command"].split(" & ")
    words = parts[0].split()
    said = [f"{a} {b}" for a, b in zip(words, words[1:]) if a in ("-compression_level", "-pred", "-threads")]
    return " ".join(said) + (f", {len(parts)} parts at once" if len(parts) > 1 else "")


for c in CLIPS:
    print(f"| {c} | {way('raw, 4 processors, memory', c)} | {way('job, 4 processors, memory', c)} |")
print("\n### Sizes, whole clips, MB\n")
job = speed["job, 4 processors, memory"]
print("| clip | pictures | fast | small | ffmpeg default | ffmpeg, best |\n|---|---|---|---|---|---|")
total = [0, 0, 0, 0]
for c in CLIPS:
    b = [job[c][k]["bytes"] for k in ("bbframes", "bbframes small", "ffmpeg default", "ffmpeg best")]
    total = [x + y for x, y in zip(total, b)]
    print(f"| {c} | {job[c]['pictures']} | " + " | ".join(mb(x) for x in b) + " |")
print("| sum | | " + " | ".join(mb(x) for x in total) + " |")
print(f"\nfast against ffmpeg's default: {100 * (total[0] / total[2] - 1):+.1f} %, small: {100 * (total[1] / total[2] - 1):+.1f} %")
a, b = marks["raw, 4 processors, memory"], marks["job, 4 processors, memory"]
print(f"\nPNG making alone: {a[0]:.2f} (pass 4, stop below 2), lowest {a[1]:.2f}\nwhole job: {b[0]:.2f} (pass 2, stop below 1.4), lowest {b[1]:.2f}")
