#!/usr/bin/env python3
"""BD-rates and times from the points that curve.py wrote.

    python3 bd.py POINTS.json --base CASE [--frames N] [--cases A,B] [--clips A,B]

Prints for each case how much larger (+) or smaller (-) its files are than those of the base at equal quality, by VMAF, SSIM (in dB) and PSNR, and its time as a
share of the base's at equal quality. Between the points runs a monotone curve through the logarithm of the sizes (pieces of cubic, Fritsch and Carlson 1980); the
mean is taken over the range of quality that both have.
"""
import argparse
import json
import math
import statistics


def slopes(x, y):
    n = len(x)
    d = [(y[i + 1] - y[i]) / (x[i + 1] - x[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0] * (n - 2) + [d[-1]]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            a, b = x[i] - x[i - 1], x[i + 1] - x[i]
            m[i] = 3 * (a + b) / ((2 * b + a) / d[i - 1] + (b + 2 * a) / d[i])
    return m


def value(x, y, m, at):
    i = 0
    while i < len(x) - 2 and at > x[i + 1]:
        i += 1
    h = x[i + 1] - x[i]
    t = (at - x[i]) / h
    return (y[i] * (1 + 2 * t) * (1 - t) ** 2 + h * m[i] * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + h * m[i + 1] * t * t * (t - 1))


def curve(points, key, what):
    p = sorted((q[key], math.log(q[what])) for q in points)
    p = [a for i, a in enumerate(p) if i == 0 or a[0] > p[i - 1][0] + 1e-6]
    return [a[0] for a in p], [a[1] for a in p]


def ratio(base, other, key, what="bytes"):
    """The mean ratio of what at equal quality, or None when the ranges do not meet or nobody took the time."""
    if any(what not in q for q in base + other):
        return None
    (x, y), (u, v) = curve(base, key, what), curve(other, key, what)
    if len(x) < 2 or len(u) < 2:
        return None
    low, high = max(x[0], u[0]), min(x[-1], u[-1])
    if high <= low:
        return None
    m, n = slopes(x, y), slopes(u, v)
    k = 200
    s = sum(value(u, v, n, low + (high - low) * (i + 0.5) / k) - value(x, y, m, low + (high - low) * (i + 0.5) / k) for i in range(k)) / k
    return math.exp(s)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("points", nargs="+")
    a.add_argument("--base", required=True)
    a.add_argument("--frames", type=int, default=60)
    a.add_argument("--cases", default="")
    a.add_argument("--clips", default="")
    a.add_argument("--short", action="store_true")
    o = a.parse_args()
    all_points = {}
    for f in o.points:
        all_points.update(json.load(open(f)))
    clips, cases = {}, []
    for k, q in all_points.items():
        clip, case, point, frames = k.split("|")
        if int(frames) != o.frames or (o.clips and clip not in o.clips.split(",")):
            continue
        clips.setdefault(clip, {}).setdefault(case, []).append(q)
        if case not in cases:
            cases.append(case)
    for case in (o.cases.split(",") if o.cases else cases):
        rows = []
        for clip in sorted(clips):
            c = clips[clip]
            if o.base not in c or case not in c:
                continue
            r = [ratio(c[o.base], c[case], key) for key in ("vmaf", "ssim_db", "psnr")]
            t = [ratio(c[o.base], c[case], key, w) for key, w in (("vmaf", "wall"), ("vmaf", "cpu"))]
            rows.append((clip, r + t))
        if not rows:
            continue
        show = lambda r: " ".join("%7s" % ("-" if x is None else "%+.1f%%" % (100 * x - 100)) for x in r[:3]) + "   " + " ".join("-" if x is None else "%.2f" % x for x in r[3:])
        if not o.short:
            for clip, r in rows:
                print("  %-12s %-26s %s" % (clip, case, show(r)))
        mid = [statistics.median(v for v in (r[i] for _, r in rows) if v is not None) if any(r[i] is not None for _, r in rows) else None for i in range(5)]
        print("%-41s %s   (%d clips; vmaf ssim psnr, wall cpu)" % (case, show(mid), len(rows)))


main()
