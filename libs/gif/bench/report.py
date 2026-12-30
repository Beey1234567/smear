"""Prints the tables of docs/gif.md from the raw results: report.py RESULTS_DIR"""
import json, sys
from statistics import median

D = sys.argv[1]
CLIPS = ["camera", "screen", "gradient", "still", "fractal"]
KINDS = ["none", "ordered", "diffusion"]


def load(name):
    return json.load(open(f"{D}/{name}.json"))


def times(rows, clip, name):
    t = [r["wall"] for r in rows if r["clip"] == clip and r["name"] == name]
    return median(t), min(t), max(t), len(t)


def cell(t):
    return f"{t[0]:.2f} ({t[1]:.2f} to {t[2]:.2f})"


for what, title, usual in [("raw", "From raw frames, 4 processors", "ffmpeg default"), ("job", "Whole job from the 4K file, 4 processors", "ffmpeg usual"), ("one", "From raw frames, one processor", "ffmpeg default")]:
    rows = load("speed_" + what)
    print(f"\n### {title}: seconds, median (lowest to highest) of {times(rows, 'camera', 'bbgif none')[3]} runs\n")
    for kind in KINDS:
        print(f"| {kind} | ffmpeg | bbgif | ratio |\n|---|---|---|---|")
        ratios = []
        for c in CLIPS:
            a, b = times(rows, c, "ffmpeg " + kind), times(rows, c, "bbgif " + kind)
            ratios.append(a[0] / b[0])
            print(f"| {c} | {cell(a)} | {cell(b)} | {ratios[-1]:.2f} |")
        print(f"| median of the ratios | | | {median(ratios):.2f} |\n")
    print(f"| {usual} | seconds | against bbgif diffusion |\n|---|---|---|")
    ratios = []
    for c in CLIPS:
        a, b = times(rows, c, usual), times(rows, c, "bbgif diffusion")
        ratios.append(a[0] / b[0])
        print(f"| {c} | {cell(a)} | {ratios[-1]:.2f} |")
    print(f"| median | | {median(ratios):.2f} |")
    if what == "job":
        print("\nffmpeg decoding and scaling alone: " + ", ".join(f"{c} {times(rows, c, 'decode and scale only')[0]:.2f}" for c in CLIPS))
    print(f"\nload before the runs: median {median(r['load'] for r in rows):.2f}, highest {max(r['load'] for r in rows):.2f}")

rows = {(r["clip"], r["name"]): r for r in load("compare")}
for kind in KINDS + ["default"]:
    print(f"\n### {'ffmpeg default against bbgif diffusion' if kind == 'default' else kind}: ffmpeg / bbgif\n")
    print("| clip | PSNR dB | difference | MB | size | soft PSNR | OkLab error | after blur | flicker | peak MB |\n|---|---|---|---|---|---|---|---|---|---|")
    d, s = [], []
    for c in CLIPS:
        a, b = rows[c, "ffmpeg " + kind], rows[c, "bbgif " + ("diffusion" if kind == "default" else kind)]
        d.append(b["psnr"] - a["psnr"])
        s.append((b["size"] / a["size"] - 1) * 100)
        print(f"| {c} | {a['psnr']:.2f} / {b['psnr']:.2f} | {d[-1]:+.2f} | {a['size'] / 1e6:.2f} / {b['size'] / 1e6:.2f} | {s[-1]:+.0f} % | {a['soft']:.1f} / {b['soft']:.1f} | {a['oklab']:.2f} / {b['oklab']:.2f} | {a['oksoft']:.3f} / {b['oksoft']:.3f} | {a['flicker']:.2f} / {b['flicker']:.2f} | {a['rss_mb']} / {b['rss_mb']} |")
    print(f"| median | | {median(d):+.2f} | | {median(s):+.0f} % | | | | | |")
