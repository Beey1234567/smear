#!/usr/bin/env python3
"""Many short recordings one after the other. None may end early.

    python3 many.py BBCAPTURE --count 120 --fps 60 --size 1920x1080 --display 61 [--json OUT]

Each lasts 2 to 5 s, every second one has sound, some have odd rates or lengths. The picture changes at the same rate as is recorded (screen.c), or at that of --source,
or not at all.
Status, length, number of frames and a complete decoding are checked.
"""
import argparse
import collections
import json
import os
import random
import re
import subprocess
import tempfile
import time

import ends
import goes_on

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("--count", type=int, default=100)
a.add_argument("--fps", default="60")
a.add_argument("--size", default="1920x1080")
a.add_argument("--display", type=int, default=61)
a.add_argument("--seed", type=int, default=1)
a.add_argument("--source", type=float, default=0, help="rate of the test picture; if it is higher than --fps, the recorder has to wait for the time of every single frame")
a.add_argument("--json")
o = a.parse_args()
random.seed(o.seed)
n, d = ([int(x) for x in o.fps.split("/")] + [1])[:2]
w, h = o.size.split("x")
bad, why, waits = [], collections.Counter(), 0
with tempfile.TemporaryDirectory(prefix="bbmany-", dir="/dev/shm") as folder:
    s = goes_on.Place(folder, o.display, draw=False, seconds=o.count * 9 + 60, x=("-screen", "0", o.size + "x24"))
    lost = total = 0
    try:
        for i in range(o.count):
            seconds = round(random.uniform(2, 5), 3)
            source = subprocess.Popen([goes_on.BIN + "/screen", w, h, str(o.source or n / d), str(seconds + 1.5)], env=s.env, stdout=subprocess.DEVNULL) if i % 8 != 7 else None
            time.sleep(0.4)
            out = folder + "/a.mp4"
            c = [o.tool, "screen", "--fps", o.fps, "--time", str(seconds), "-o", out] + (["--with-sound", "--sound-device", "bbtest.monitor"] if i % 2 else [])
            p = subprocess.run(c, env=s.env, capture_output=True, text=True, timeout=30)
            r = ends.probe(out)
            m = re.search(r", (\d+) pictures in (\d+) frames", p.stderr)
            want = -(-round(seconds * 1000) * n // (1000 * d))
            total += want
            if source:
                lost += want - int(m.group(1)) if m else want
            ok = p.returncode == 0 and "early" not in p.stderr and not r["decoder_says"] and m and abs(int(m.group(2)) - want) <= 1 and abs(r["v"] - seconds) < 0.05
            if not ok:
                bad.append({"run": i, "seconds": seconds, "said": p.stderr.strip().splitlines()[-1][-250:], **r})
                why[re.sub(r"[0-9.]+", "N", p.stderr.strip().splitlines()[-1])[:120]] += 1
                print("WRONG", bad[-1], flush=True)
            if source:
                source.wait()
    finally:
        s.close()
x = {"tool": os.path.basename(o.tool), "fps": o.fps, "source": o.source or o.fps, "size": o.size, "recordings": o.count, "wrong": len(bad), "why": dict(why), "frames": total, "frames without a picture of their own": lost, "bad": bad}
print({k: v for k, v in x.items() if k != "bad"}, flush=True)
if o.json:
    json.dump(x, open(o.json, "w"), indent=1)
