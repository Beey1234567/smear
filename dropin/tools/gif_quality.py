#!/usr/bin/env python3
"""GIF files of smear and ffmpeg against the pictures of the film: gif_quality.py SMEAR FILM START [FILM START ...]

The film is taken at 10 pictures a second for 3 s, as PNG with colour in full size; numbers are PSNR in dB, the mean and the worst picture, and bytes.
"""
import os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image

FF = os.environ.get("FFMPEG", "ffmpeg")
TABLE = ",split[a][b];[a]palettegen[p];[b][p]paletteuse"


def look(path, refs):
    g, v = Image.open(path), []
    for i, r in enumerate(refs):
        g.seek(i)
        m = np.mean((np.asarray(g.convert("RGB")).astype(float) - r) ** 2)
        v.append(99.0 if m == 0 else 10 * np.log10(65025 / m))
    return f"{np.mean(v):5.1f} {min(v):5.1f} dB {os.path.getsize(path):8d}"


print("film, start, size, way | smear | ffmpeg")
for film, t in zip(sys.argv[2::2], sys.argv[3::2]):
    for w in ("320", "480"):
        d = tempfile.mkdtemp(dir="/dev/shm")
        a = ["-v", "error", "-y", *([] if t == "0" else ["-ss", t]), "-t", "3", "-i", film]
        chain = f"fps=10,scale={w}:-2:flags=lanczos"
        subprocess.run([FF, *a, "-vf", chain + "+full_chroma_int+full_chroma_inp", f"{d}/%03d.png"], check=True)
        refs = [np.asarray(Image.open(f"{d}/{f}").convert("RGB")).astype(float) for f in sorted(os.listdir(d)) if f.endswith(".png")]
        for name, tail in (("plain", ""), ("palette", TABLE)):
            r = []
            for i, tool in enumerate((sys.argv[1], FF)):
                q = subprocess.run([tool, *a, "-vf", chain + tail, f"{d}/{i}.gif"], check=True, stderr=subprocess.PIPE, text=True, env={**os.environ, "SMEAR_SAY": "1"})
                if i == 0 and "done by smear" not in q.stderr:
                    sys.exit(f"{film} at {t} s is not done by smear: {q.stderr}")
                r.append(look(f"{d}/{i}.gif", refs))
            print(f"{os.path.basename(film)} {t:>3} {w} {name:8}| {r[0]} | {r[1]}")
        shutil.rmtree(d)
