#!/usr/bin/env python3
"""Records the colour bars of the kernel's test driver vivid in every format and compares them.

    sudo modprobe vivid; sudo chmod 666 /dev/video0; python3 bars.py BBCAPTURE [/dev/video0]
"""
import subprocess
import sys

import numpy as np

tool, device = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "/dev/video0"
W, H, out, all_ = 640, 480, "/dev/shm/bbcapture-bars.mp4", {}
for f in "YU12 NV12 YV12 NV21 YUYV UYVY XR24 AR24 BGR4 RGB3 BGR3".split():
    p = subprocess.run([tool, "camera", "--device", device, "--size", f"{W}x{H}", "--format", f, "--quality", "12", "--time", "0.3", "-o", out], capture_output=True, text=True)
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "1", "-pix_fmt", "rgb24", "-sws_flags", "accurate_rnd+full_chroma_int", "-f", "rawvideo", "-"], capture_output=True).stdout
    if p.returncode or len(d) != W * H * 3:
        print(f, "failed:", p.stderr.strip().splitlines()[-1])
        continue
    a = np.frombuffer(d, np.uint8).reshape(H, W, 3)
    all_[f] = np.array([np.median(a[380:440, i * 80 + 30:i * 80 + 50], axis=(0, 1)) for i in range(8)]).astype(int)
mid = np.median(list(all_.values()), axis=0)
print("bars:", mid.astype(int).tolist())
for f, x in all_.items():
    print(f, "largest difference from the median of all formats:", int(np.abs(x - mid).max()))
