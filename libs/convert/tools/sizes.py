#!/usr/bin/env python3
"""Asks bbconvert for files of a certain size and says how large they are: python3 -I sizes.py BBCONVERT OUT.json CLIP..."""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

tool, result, clips = sys.argv[1], sys.argv[2], sys.argv[3:]


def one(job):
    clip, height, most = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        p = subprocess.run([tool, clip, "--height", str(height), "--max-size", str(most), "--threads", "1", "-o", d + "/o.mp4"], capture_output=True, text=True)
        size = os.path.getsize(d + "/o.mp4") if p.returncode == 0 else None
        least = None
        if size is None:
            # A refusal is right only when the coarsest quality is too large as well.
            subprocess.run([tool, clip, "--height", str(height), "--quality", "51", "--threads", "1", "-o", d + "/l.mp4"], check=True, stderr=subprocess.DEVNULL)
            least = os.path.getsize(d + "/l.mp4")
    return {"clip": os.path.basename(clip), "height": height, "most": int(most * 1e6), "size": size, "least": least, "message": p.stderr.strip()}


rows = []
with ThreadPoolExecutor(int(os.environ.get("JOBS", "2"))) as pool:
    for r in pool.map(one, [(c, h, m) for c in clips for h, m in ((720, 3), (720, 8), (480, 1.5), (360, 0.8), (240, 0.6))]):
        rows.append(r)
        part = r["size"] / r["most"] if r["size"] else 0
        print("%-18s %d lines, at most %.1f MB: %s" % (r["clip"], r["height"], r["most"] / 1e6, "%.1f %%%s" % (100 * part, "  LARGER" if part > 1 else "  more than 8 % smaller" if part < 0.92 else "") if r["size"] else "refused; with QP 51 it has %.2f MB%s" % (r["least"] / 1e6, "" if r["least"] > r["most"] else "  WRONG")), flush=True)
json.dump(rows, open(result, "w"), indent=1)
