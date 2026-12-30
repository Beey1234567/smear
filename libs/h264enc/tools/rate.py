#!/usr/bin/env python3
"""How far the bit rate of whole files is from the one that was asked for.

    python3 rate.py BBH264ENC OUT.json CLIP.y4m...

For each clip the rates are those that it has at qualities 24, 28 and 33, so that they can be reached.
"""
import json
import os
import re
import sys
import subprocess

tool, path, clips = sys.argv[1], sys.argv[2], sys.argv[3:]
out, result, worst = "/dev/shm/bbh264enc-rate.h264", {}, []
for clip in clips:
    with open(clip, "rb") as f:
        head = f.readline().decode()
    w, h, a, b = (int(re.search(p, head)[1]) for p in (r" W(\d+)", r" H(\d+)", r" F(\d+):", r" F\d+:(\d+)"))
    seconds = (os.path.getsize(clip) - len(head)) // (w * h * 3 // 2 + 6) * b / a
    line = []
    for q in (24, 28, 33):
        subprocess.run([tool, clip, "--quality", str(q), "-o", out], check=True)
        asked = int(os.path.getsize(out) * 8 / seconds)
        subprocess.run([tool, clip, "--bitrate", str(asked), "-o", out], check=True)
        off = 100 * (os.path.getsize(out) * 8 / seconds / asked - 1)
        line.append({"asked": asked, "off_percent": round(off, 2)})
        worst.append(abs(off))
    name = os.path.basename(clip)[:-4]
    result[name] = line
    print("%-14s" % name, "  ".join("%5.1f Mbit/s: %+.1f %%" % (x["asked"] / 1e6, x["off_percent"]) for x in line), flush=True)
os.remove(out)
with open(path, "w") as f:
    json.dump(result, f, indent=1)
print("within 5 %%: %d of %d; median %.1f %%, largest %.1f %%" % (sum(x <= 5 for x in worst), len(worst), sorted(worst)[len(worst) // 2], max(worst)))
