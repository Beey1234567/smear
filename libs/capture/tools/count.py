#!/usr/bin/env python3
"""Counts lost, doubled and torn pictures in recordings of screen.c, and how far sound and picture are apart.

    python3 count.py RECORDING... [--sound] [--start NS] [--rate 60] [--ffmpeg PATH]

Only a strip of each picture is decoded to numbers. "lost" are numbers between the first and the last one seen that never appear; "doubled" are
pictures with the number of the one before; "gaps" are places where numbers are missing, with the longest. With --sound, the start of each
beep is compared with the first picture whose square is white, and the difference (sound minus picture, in ms) is given for the first and the
last minute and at most. The square can only turn white with a picture, so it is up to one picture late; with --start, which screen.c prints, the
number of the picture says how late, and that is taken out.
"""
import argparse
import json
import statistics as st
import subprocess
import sys

import numpy as np


def size(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    return [int(x) for x in p.stdout.strip().strip(",").split(",")[:2]]


def times(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", path], capture_output=True, text=True)
    return np.array(sorted(float(x.strip(",")) for x in p.stdout.split() if x.strip(",") not in ("", "N/A")))


def strips(path, ffmpeg, w, h):
    """For each picture: the row of squares above, the one below, and the square on the right, as means."""
    graph = (f"[0:v]split=3[a][b][c];[a]crop=768:16:0:0,format=gray,crop=768:8:0:4[x];[b]crop=768:16:0:{h - 16},format=gray,crop=768:8:0:4[y];"
             f"[c]crop=128:128:{w - 128}:0,format=gray,scale=768:8:flags=area[z];[x][y][z]vstack=3[o]")
    p = subprocess.Popen([ffmpeg, "-v", "error", "-nostdin", "-i", path, "-filter_complex", graph, "-map", "[o]", "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    n = 768 * 24
    while True:
        d = p.stdout.read(n * 512)
        if not d:
            break
        a = np.frombuffer(d[:len(d) // n * n], np.uint8).reshape(-1, 24, 768)
        cells = a.reshape(-1, 24, 48, 16)[:, :, :, 4:12].mean(axis=3)
        yield cells[:, 2:6].mean(axis=1), cells[:, 10:14].mean(axis=1), a[:, 18:22].mean(axis=(1, 2))
    p.wait()


def numbers(cells):
    bits = cells > 128
    good = (bits[:, :24] != bits[:, 24:]).all(axis=1)
    return np.where(good, (bits[:, :24] * (1 << np.arange(24))).sum(axis=1), -1)


def beeps(path, ffmpeg):
    p = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", path, "-map", "0:a", "-af", "aresample=async=0,bandpass=f=1000:t=h:w=800", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], capture_output=True)
    a = np.abs(np.frombuffer(p.stdout, np.int16).astype(np.float32))
    a = a[:len(a) // 24 * 24].reshape(-1, 24).max(axis=1)
    on = a > 4000
    start = np.flatnonzero(on & ~np.concatenate([[True], on[:-1]]))
    out = []
    for s in start:
        if not out or s * 0.0005 - out[-1] > 0.5:
            out.append(s * 0.0005)
    first = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "frame=pts_time", "-read_intervals", "%+#1", "-of", "csv=p=0", path], capture_output=True, text=True)
    shift = float(first.stdout.split()[0].strip(",") or 0) if first.stdout.strip() else 0
    return np.array(out) + shift


def look(path, o):
    w, h = size(path)
    above, below, light = [np.concatenate(x) for x in zip(*strips(path, o.ffmpeg, w, h))]
    t = times(path)
    a, b = numbers(above), numbers(below)
    ok = (a >= 0) & (a == b)
    seen = a[ok]
    r = {"file": path, "pictures": len(a), "torn or unread": int((~ok).sum())}
    if len(seen):
        u = np.unique(seen)
        whole = int(u[-1] - u[0] + 1)
        gaps = np.diff(u) - 1
        r.update({"numbers": whole, "lost": whole - len(u), "lost_percent": round(100 * (whole - len(u)) / whole, 4), "doubled": int((np.diff(seen) == 0).sum()),
                  "backwards": int((np.diff(seen) < 0).sum()), "gaps": int((gaps > 0).sum()), "longest_gap": int(gaps.max(initial=0))})
        if len(t) == len(a):
            # Where each picture stands in the file against where its number says it should; the median offset is taken out.
            e = (t[ok] - seen / o.rate) * 1000
            r["time_error_ms"] = {"p99": round(float(np.percentile(np.abs(e - np.median(e)), 99)), 1), "most": round(float(np.abs(e - np.median(e)).max()), 1)}
    if o.sound:
        s = beeps(path, o.ffmpeg)
        white = light > 128
        at = np.flatnonzero(white[1:] & ~white[:-1]) + 1
        at = at[ok[at]]
        f = t[at]
        if o.start:
            due = o.start * 1e-9 + a[at] / o.rate
            f = f - (due - np.floor(due + 1e-6))
        d = [(x, float((s[np.argmin(np.abs(s - x))] - x) * 1000)) for x in f if len(s) and np.min(np.abs(s - x)) < 0.4]
        if d:
            end = d[-1][0]
            r["beeps"], r["flashes"] = len(s), len(f)
            r["sound_minus_picture_ms"] = {"first minute": round(st.median(v for x, v in d if x < 60), 1), "last minute": round(st.median(v for x, v in d if x > end - 60), 1),
                                           "median": round(st.median(v for _, v in d), 1), "least": round(min(v for _, v in d), 1), "most": round(max(v for _, v in d), 1)}
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+")
    p.add_argument("--sound", action="store_true")
    p.add_argument("--rate", type=float, default=60)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--ffmpeg", default="ffmpeg")
    o = p.parse_args()
    for f in o.files:
        print(json.dumps(look(f, o)))
        sys.stdout.flush()
