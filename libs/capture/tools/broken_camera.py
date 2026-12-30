#!/usr/bin/env python3
"""Errors of a camera that the kernel's test driver vivid can make, during a recording. All but the last must be survived.

    sudo modprobe vivid; sudo chmod 666 /dev/video0; python3 broken_camera.py BBCAPTURE [/dev/video0] [--json OUT]
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import ends

tool = sys.argv[1]
device = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].startswith("/") else "/dev/video0"


def control(name, value):
    return subprocess.run(["sudo", "v4l2-ctl", "-d", device, "-c", f"{name}={value}"], capture_output=True, text=True)


def shot(name, act, seconds=9, survive=True):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        out = d + "/a.mp4"
        p = subprocess.Popen([tool, "camera", "--device", device, "--size", "640x360", "--fps", "30", "--time", str(seconds), "-o", out], stderr=subprocess.PIPE, text=True)
        time.sleep(3)
        said = act()
        t = time.monotonic()
        words = p.communicate(timeout=seconds + 15)[1].strip().splitlines()[-1]
        r = ends.probe(out)
        if survive:
            ok = p.returncode == 0 and abs(r["v"] - seconds) < 0.1 and not r["decoder_says"]
        else:
            ok = p.returncode == 1 and time.monotonic() - t < 3 and r["v"] > 2.5 and not r["decoder_says"]
        print("ok   " if ok else "WRONG", name + ":", f"status {p.returncode}, {r['v']} s | {words[:330]}", said, flush=True)
        return {"name": name, "ok": ok, "said": words}


def once(*names, back=None, pause=0.0):
    def act():
        bad = [q.stderr.strip() for n in names for q in [control(n, 1)] if q.returncode]
        if back:
            time.sleep(pause)
            control(back, 0)
        return " ".join(bad)
    return act


def many(name, n):
    def act():
        for _ in range(n):
            control(name, 1)
            time.sleep(0.1)
        return ""
    return act


all_ = [
    shot("a picture marked as damaged, 10 times", many("inject_v4l2_buf_flag_error", 10)),
    shot("half of the pictures dropped", lambda: control("percentage_of_dropped_buffers", 50).stderr),
]
control("percentage_of_dropped_buffers", 0)
all_ += [
    shot("a buffer is not taken back", once("inject_vidioc_qbuf_error")),
    shot("the stream breaks with a fatal error", once("inject_fatal_streaming_error")),
    shot("the stream breaks, and does not start again at first", once("inject_vidioc_streamon_error", "inject_fatal_streaming_error")),
    shot("the camera is unplugged", once("disconnect"), survive=False),
]
print(f"{sum(x['ok'] for x in all_)} of {len(all_)}")
if "--json" in sys.argv:
    json.dump(all_, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
