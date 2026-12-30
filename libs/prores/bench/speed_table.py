"""Prints the speed tables of docs/prores.md from the files that speed.py wrote: speed_table.py DIR"""
import glob, json, statistics, sys

d = sorted((json.load(open(f)) for f in glob.glob(sys.argv[1] + "/*.json")), key=lambda r: (r["size"] != "1920x1080", r["clip"]))


def cell(x):
    return f"{x['median']:.3f} ({x['least']:.3f} to {x['most']:.3f})"


def ratios(part, a, b):
    return [r[part][a]["median"] / r[part][b]["median"] for r in d]


def median_row(name, v):
    hd = [x for x, r in zip(v, d) if r["size"] == "1920x1080"]
    big = [x for x, r in zip(v, d) if r["size"] != "1920x1080"]
    return f"| {name} | {statistics.median(v):.2f} | {statistics.median(hd):.2f} | {statistics.median(big):.2f} | {min(v):.2f} to {max(v):.2f} |"


print("### Times faster than ffmpeg, medians over the clips\n")
print("| | all clips | 1080p | 4K | lowest to highest clip |\n|---|---|---|---|---|")
rows = [("Encode, 4 cores, against `prores_ks -q:v 2`", "encode", "ffmpeg ks_q2", "ours at ks_q2"), ("Encode, 4 cores, against `prores_ks -q:v 4`", "encode", "ffmpeg ks_q4", "ours at ks_q4"),
        ("Encode, 4 cores, against `prores_aw`", "encode", "ffmpeg aw", "ours at aw"), ("Encode, one thread each, against `prores_ks -q:v 2`", "encode", "ffmpeg ks_q2, 1 thread", "ours at ks_q2, 1 thread")]
for n, p, a, b in rows:
    print(median_row(n, ratios(p, a, b)))
best = []
for r in d:
    x = min(r["decode"][k]["median"] for k in ("ffmpeg auto", "ffmpeg 4 slices", "ffmpeg 4 frames"))
    best.append(x / r["decode"]["ours"]["median"])
print(median_row("Decode, 4 cores, against ffmpeg's best setting for each clip", best))
print(median_row("Decode, 4 cores, frames written to a file", ratios("decode", "ffmpeg auto, to a file", "ours, to a file")))
print(median_row("Decode, one thread each", ratios("decode", "ffmpeg 1 thread", "ours 1 thread")))
for part, pairs in [("encode", ["ks_q2", "ks_q4", "aw"])]:
    print("\n### Encoding on 4 cores: seconds, size and quality\n")
    print("| clip | ffmpeg | seconds | MB | PSNR | ours | MB | size | PSNR |\n|---|---|---|---|---|---|---|---|---|")
    for r in d:
        for k in pairs:
            a, b = r[part][f"ffmpeg {k}"], r[part][f"ours at {k}"]
            print(f"| {r['clip']} | {k} | {cell(a)} | {a['bytes']/1e6:.1f} | {a['psnr'][3]:.2f} | {cell(b)} | {b['bytes']/1e6:.1f} | {100*(b['bytes']/a['bytes']-1):+.1f} % | {b['psnr'][3]-a['psnr'][3]:+.2f} dB |")
print("\n### Decoding: seconds\n")
print("| clip | ffmpeg auto | 4 slices | 4 frames | ours | ffmpeg, 1 thread | ours, 1 thread | ffmpeg to a file | ours to a file |\n|---|---|---|---|---|---|---|---|---|")
for r in d:
    x = r["decode"]
    print(f"| {r['clip']} | " + " | ".join(cell(x[k]) for k in ["ffmpeg auto", "ffmpeg 4 slices", "ffmpeg 4 frames", "ours", "ffmpeg 1 thread", "ours 1 thread", "ffmpeg auto, to a file", "ours, to a file"]) + " |")
print("\n### Processor time and memory, medians over the clips\n")
print("| | processor seconds, 1080p | 4K | peak memory in MB, 1080p | 4K |\n|---|---|---|---|---|")
for part, keys in [("encode", ["ffmpeg ks_q2", "ours at ks_q2", "ffmpeg aw", "ours at aw"]), ("decode", ["ffmpeg auto", "ours", "ffmpeg auto, to a file", "ours, to a file"])]:
    for k in keys:
        c = []
        for f in (lambda x: x["cpu"], lambda x: x["rss"] / 1e6):
            for big in (False, True):
                v = [f(r[part][k]) for r in d if (r["size"] != "1920x1080") == big]
                c.append(statistics.median(v) if v else 0)
        print(f"| {part}, {k} | {c[0]:.2f} | {c[1]:.2f} | {c[2]:.0f} | {c[3]:.0f} |")
