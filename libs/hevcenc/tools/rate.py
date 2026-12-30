#!/usr/bin/env python3
"""How close whole clips come to a bit rate.

    python3 rate.py BBHEVCENC OUT.json CLIP.y4m... [--rates 2M,5M,12M]
"""
import json
import os
import re
import subprocess
import sys

args = sys.argv[1:]
rates = "2M,5M,12M"
if "--rates" in args:
    i = args.index("--rates")
    rates = args[i + 1]
    del args[i:i + 2]
tool, result, clips = args[0], args[1], args[2:]
out = {}
for path in clips:
    with open(path, "rb") as f:
        head = f.readline()
    w, h = (int(re.search(rb" %s(\d+)" % k, head)[1]) for k in (b"W", b"H"))
    m = re.search(rb" F(\d+):(\d+)", head)
    frames = (os.path.getsize(path) - len(head)) // (w * h * 3 // 2 * (2 if b"p10" in head else 1) + 6)
    name = os.path.basename(path).replace(".y4m", "")
    for r in rates.split(","):
        # A clip can end inside a picture; what came before is encoded.
        subprocess.run([tool, path, "--bitrate", r, "-o", "/dev/shm/rate.hevc"], capture_output=True)
        got = os.path.getsize("/dev/shm/rate.hevc") * 8 * int(m[1]) / int(m[2]) / frames
        out["%s %s" % (name, r)] = got
        print("%-12s %5s %6.2f Mbit/s %+5.1f %%" % (name, r, got / 1e6, 100 * got / float(r[:-1]) / 1e6 - 100), flush=True)
os.remove("/dev/shm/rate.hevc")
off = sorted(abs(v / float(k.split()[1][:-1]) / 1e6 - 1) * 100 for k, v in out.items())
print("%d of %d within 5 %%, median %.1f %%, largest %.1f %%" % (sum(x <= 5 for x in off), len(off), off[len(off) // 2], off[-1]))
with open(result, "w") as f:
    json.dump(out, f, indent=0)
