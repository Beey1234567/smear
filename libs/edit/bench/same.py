"""The same bytes for 1, 2, 3 and 4 threads, from a file and a pipe, to a file and a pipe.
python3 same.py BBEDIT FOLDER CLIP"""
import hashlib, os, subprocess, sys
from common import *

tool, folder, clip = sys.argv[1:4]
size = clip.split("_")[1]
w, h = SIZES[size]
os.makedirs(SHM, exist_ok=True)
frames = 24 if size == "hd" else 7
path, out = f"{SHM}/same_{clip}.yuv", f"{SHM}/same_{clip}.out"
with open(f"{folder}/{clip}.yuv", "rb") as f, open(path, "wb") as g:
    g.write(f.read(frames * picture(w, h)))
for n in ("logo_hd.png", "logo_uhd.png"):
    open(f"{SHM}/{n}", "wb").write(open(f"{folder}/{n}", "rb").read())
wrong = 0
for name in EDITS + ["all"]:
    sums = set()
    if name == "all":
        os.truncate(path, 6 * picture(w, h))
    extra = ["--flip", "h", "--rotate", "90", "--pad", "4000x5000:navy", "--logo", f"{SHM}/logo_hd.png:-7:301:0.5:0.1-0.5", "--fade", "out:3f:9f"]
    for t in (1, 2, 3, 4):
        for a, b in ((path, out), ("-", out), (path, "-"), ("-", "-")):
            c = ours(tool, size, a, "three" if name == "all" else name, frames, t, b)[0][0]
            i = c.index("--threads")
            c = c[:i] + (extra if name == "all" else []) + c[i:]
            p = subprocess.run(c, stdin=open(path, "rb") if a == "-" else None, capture_output=True)
            if p.returncode:
                sys.exit(f"{c} {p.stderr}")
            sums.add(hashlib.sha256(p.stdout if b == "-" else open(out, "rb").read()).hexdigest())
    wrong += len(sums) != 1
    print(clip, name, "equal" if len(sums) == 1 else "DIFFERENT", "16 ways", min(sums)[:16], flush=True)
os.remove(path), os.remove(out)
sys.exit(wrong > 0)
