#!/usr/bin/env python3
"""How far smaller pictures of smear are from those of ffmpeg, as it is and with colour in full size: scaled.py SMEAR FILM TIME [FILM TIME ...]"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

FF = os.environ.get("FFMPEG", "ffmpeg")
d = tempfile.mkdtemp()


def db(a, b):
    a, b = (np.asarray(Image.open(x).convert("RGB")).astype(float) for x in (a, b))
    m = np.mean((a - b) ** 2)
    return 99.0 if m == 0 else 10 * np.log10(65025 / m)


for film, t in zip(sys.argv[2::2], sys.argv[3::2]):
    for size in ("320:180", "640:360", "854:480"):
        names = []
        for i, (tool, flags) in enumerate(((sys.argv[1], ""), (FF, ""), (FF, ":flags=bicubic+full_chroma_int+full_chroma_inp"))):
            names.append(f"{d}/{i}.png")
            subprocess.run([tool, "-v", "error", "-y", "-ss", t, "-i", film, "-frames:v", "1", "-vf", f"scale={size}{flags}", names[-1]], check=True)
        print(f"{os.path.basename(film)} {t} s {size}: ours to ffmpeg {db(names[0], names[1]):.1f} dB, ours to ffmpeg with full colour {db(names[0], names[2]):.1f}, ffmpeg to itself with full colour {db(names[1], names[2]):.1f}")
