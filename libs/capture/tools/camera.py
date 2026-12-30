#!/usr/bin/env python3
"""Checks bbcapture camera on a virtual camera of the kernel module v4l2loopback.

    sudo modprobe v4l2loopback devices=1 video_nr=10 exclusive_caps=1; sudo chmod 666 /dev/video10
    python3 camera.py BBCAPTURE [--device /dev/video10] [--formats YUYV,...] [--seconds 3] [--sizes 1280x720,...] [--json OUT]

This script makes pictures with a number, as screen.c does, ffmpeg writes them to the device in one format after the other, and bbcapture records. For each format
it tells lost and doubled pictures, and how close the recorded pictures are to those that were sent (PSNR of the pictures as RGB; H.264 at quality 16).
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import count

FORMATS = {"YUYV": ["-pix_fmt", "yuyv422"], "UYVY": ["-pix_fmt", "uyvy422"], "NV12": ["-pix_fmt", "nv12"], "YU12": ["-pix_fmt", "yuv420p"], "YV12": None, "NV21": ["-pix_fmt", "nv21"],
           "XR24": None, "BGR4": ["-pix_fmt", "bgr0"], "RGB3": ["-pix_fmt", "rgb24"], "BGR3": ["-pix_fmt", "bgr24"], "GREY": ["-pix_fmt", "gray"],
           "MJPG": ["-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj422p"], "MJPG 4:2:0": ["-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj420p"]}


def picture(n, w, h):
    y, x = np.mgrid[0:h, 0:w]
    a = np.zeros((h, w, 3), np.uint8)
    a[..., 0] = (x // 8 * 3 + n * 2) % 200 + 20
    a[..., 1] = (y // 8 * 4 + n) % 200 + 20
    a[..., 2] = ((x + y) // 16 * 5) % 200 + 20
    for b in range(48):
        bit = (n >> b) & 1 if b < 24 else 1 - ((n >> (b - 24)) & 1)
        a[:16, b * 16:b * 16 + 16] = a[-16:, b * 16:b * 16 + 16] = 255 if bit else 0
    a[:128, -128:] = 0
    return a


def run(o, name, w, h):
    rate = 30
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(rate), "-i", "-", "-vf", "scale=out_color_matrix=bt601:flags=accurate_rnd+area", *FORMATS[name], "-f", "v4l2", o.device],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    made = [picture(n, w, h).tobytes() for n in range(60)]
    stop = threading.Event()

    def feed():
        n = 0
        while not stop.is_set():
            a = made[n % 60] if n < 60 else picture(n, w, h).tobytes()
            try:
                p.stdin.write(a)
            except OSError:
                return
            n += 1

    t = threading.Thread(target=feed, daemon=True)
    t.start()
    time.sleep(1.5)
    out = "/dev/shm/bbcapture-camera.mp4"
    q = subprocess.run([o.tool, "camera", "--device", o.device, "--size", f"{w}x{h}", "--fps", str(rate), "--time", str(o.seconds), "--quality", "16", "-o", out], capture_output=True, text=True, timeout=30)
    stop.set()
    p.kill()
    t.join(3)
    r = {"format": name, "size": f"{w}x{h}", "status": q.returncode, "said": q.stderr.strip().splitlines()}
    if q.returncode:
        r["ffmpeg"] = p.stderr.read().decode()[-300:]
        return r
    above, below, _ = [np.concatenate(x) for x in zip(*count.strips(out, "ffmpeg", w, h))]
    a, b = count.numbers(above), count.numbers(below)
    seen = a[(a >= 0) & (a == b)]
    u = np.unique(seen)
    r.update({"pictures": len(a), "unread": int(((a < 0) | (a != b)).sum()), "lost": int(u[-1] - u[0] + 1 - len(u)) if len(u) else None, "doubled": int((np.diff(seen) == 0).sum())})
    matrix = "bt601"
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-vf", "scale=flags=accurate_rnd+area", "-frames:v", "20", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    err = []
    for i in range(min(20, len(d) // (w * h * 3))):
        got = np.frombuffer(d[i * w * h * 3:(i + 1) * w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float64)
        if a[i] < 0:
            continue
        want = picture(int(a[i]), w, h).astype(np.float64)
        if name == "GREY":
            got, want = got @ [0.299, 0.587, 0.114], want @ [0.299, 0.587, 0.114]
        # The coloured squares have hard edges that 4:2:0 cannot keep; the middle of each is compared.
        m = np.zeros((h, w), bool)
        m[3:h:8, 3:w:8] = m[4:h:8, 4:w:8] = True
        err.append(((got - want)[m] ** 2).mean())
    r["psnr"] = round(float(10 * np.log10(255 ** 2 / np.mean(err))), 1) if err else None
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("--device", default="/dev/video10")
    a.add_argument("--formats", default=",".join(k for k, v in FORMATS.items() if v))
    a.add_argument("--sizes", default="1280x720")
    a.add_argument("--seconds", type=int, default=3)
    a.add_argument("--json")
    o = a.parse_args()
    all_ = []
    for s in o.sizes.split(","):
        w, h = [int(x) for x in s.split("x")]
        for name in o.formats.split(","):
            r = run(o, name, w, h)
            all_.append(r)
            print(json.dumps(r), flush=True)
            time.sleep(0.5)
    if o.json:
        json.dump(all_, open(o.json, "w"), indent=1)


if __name__ == "__main__":
    main()
