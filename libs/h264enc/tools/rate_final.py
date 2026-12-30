#!/usr/bin/env python3
"""How close `bbh264enc --final` comes to a bit rate, from a file and through a pipe, and to a size.

    python3 rate_final.py BBH264ENC OUT.json CLIP.y4m... [--jobs N]

Each clip is encoded with 1.5, 4 and 10 Mbit/s and with --max-size for 2 and 6 Mbit/s. A miss is told together with the number of bits that the best and the
worst quality would give, because what they cannot reach no control can.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

a, jobs = sys.argv[1:], 2
if "--jobs" in a:
    i = a.index("--jobs")
    jobs = int(a[i + 1])
    del a[i:i + 2]
tool, result, clips = a[0], a[1], a[2:]


def run(options, clip, out, pipe=False):
    if pipe:
        with open(clip, "rb") as f:
            r = subprocess.run([tool, "-", "--final", *options, "--threads", "2", "-o", out], stdin=f, capture_output=True, text=True)
    else:
        r = subprocess.run([tool, clip, "--final", *options, "--threads", "2", "-o", out], capture_output=True, text=True)
    return os.path.getsize(out) if r.returncode == 0 else r.stderr.strip()


def one(job):
    clip, kind, rate = job
    with open(clip, "rb") as f:
        head = f.readline()
    w, h = (int(re.search(rb" %s(\d+)" % k, head)[1]) for k in (b"W", b"H"))
    n, d = (int(x) for x in re.search(rb" F(\d+):(\d+)", head).groups())
    pictures = (os.path.getsize(clip) - len(head)) // (w * h * 3 // 2 + 6)
    want = rate * pictures * d / n / 8
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        if kind == "size":
            want = int(want)
            got = run(["--max-size", str(want)], clip, t + "/o.mp4")
        else:
            got = run(["--bitrate", str(rate)], clip, t + "/o.h264", kind == "pipe")
        r = {"clip": os.path.basename(clip)[:-4], "kind": kind, "rate": rate, "want": want, "got": got}
        if isinstance(got, int):
            r["off"] = 100 * (got / want - 1)
            if abs(r["off"]) > 3 and not (kind == "size" and got <= want and got > 0.97 * want):
                r["best"] = run(["--quality", "12"], clip, t + "/o.h264")
                r["worst"] = run(["--quality", "51"], clip, t + "/o.h264")
    return r


todo = [(c, k, r) for c in clips for k, rates in (("file", (1500000, 4000000, 10000000)), ("pipe", (1500000, 4000000, 10000000)), ("size", (2000000, 6000000))) for r in rates]
with ThreadPoolExecutor(jobs) as pool:
    rows = list(pool.map(one, todo))
with open(result, "w") as f:
    json.dump(rows, f, indent=0)
for kind in ("file", "pipe", "size"):
    off = [r for r in rows if r["kind"] == kind and "off" in r]
    # What could be reached at all.
    fair = [r for r in off if not ("best" in r and (r["got"] >= 0.97 * r["best"] or r["got"] <= 1.03 * r["worst"]))]
    print("%s: %d cases, %d within 3 %%, %d not reachable, largest miss of the others %.1f %%, too large %d" % (
        kind, len(off), sum(abs(r["off"]) <= 3 for r in off), len(off) - len(fair), max([abs(r["off"]) for r in fair] or [0]), sum(r["off"] > 0 for r in off)))
for r in rows:
    if "off" not in r or abs(r["off"]) > 3:
        print(r)
