#!/usr/bin/env python3
"""The whole program with a clock given by hand (clock.c): python3 clock.py BBCAPTURE [CLOCK.so] [--seconds 3] [--json OUT]"""
import argparse
import concurrent.futures as f
import json
import os
import subprocess
import tempfile
import time

import ends

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("clock", nargs="?", default=os.path.expanduser("~/work/bin/clock.so"))
a.add_argument("--seconds", type=float, default=3)
a.add_argument("--display", type=int, default=66)
a.add_argument("--json")
o = a.parse_args()
x = subprocess.Popen(["Xvfb", f":{o.display}", "-screen", "0", "1280x720x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL)
time.sleep(1)
env = dict(os.environ, DISPLAY=f":{o.display}")
# Faster than most of the rates, so that the recorder has to wait for the time of each frame.
s = subprocess.Popen([os.path.expanduser("~/work/bin/screen"), "1024", "200", "170", "100"], env=env, stdout=subprocess.DEVNULL)
time.sleep(0.7)


def one(job):
    (rate, per), shift = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        e = dict(env, LD_PRELOAD=o.clock, CLOCK_RATE=str(rate), CLOCK_PER=str(per), CLOCK_SHIFT=str(shift))
        p = subprocess.run([o.tool, "screen", "--fps", f"{rate}/{per}", "--time", str(o.seconds), "-o", d + "/a.mp4"], env=e, capture_output=True, text=True, timeout=30)
        r = ends.probe(d + "/a.mp4")
        ok = p.returncode == 0 and not r["decoder_says"] and abs(r["v"] - o.seconds) < 0.05
        return {"rate": f"{rate}/{per}", "shift": shift, "ok": ok, "length": r["v"], "said": p.stderr.strip().splitlines()[-1][-150:]}


jobs = [(r, k) for r in ((24, 1), (25, 1), (30000, 1001), (50, 1), (60, 1), (60000, 1001), (144, 1)) for k in (-1, 0, 1)]
try:
    with f.ThreadPoolExecutor(4) as pool:
        out = list(pool.map(one, jobs))
finally:
    s.kill()
    x.kill()
for r in out:
    print("ok   " if r["ok"] else "ENDED", r["rate"], f"{r['shift']:+d} ns", r["length"], "s", "" if r["ok"] else r["said"])
print(f"{sum(r['ok'] for r in out)} of {len(out)}")
if o.json:
    json.dump(out, open(o.json, "w"), indent=1)
