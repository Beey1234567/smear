"""Looks for the quickest ffmpeg command for one edit. Nothing else may run at the same time.
python3 opponent.py FOLDER OUT.json SIZE EDIT[,EDIT...] SECONDS FFMPEG [FFMPEG...]
FOLDER has the clip pattern_SIZE.yuv and the logos. Every way takes turns until the seconds for the edit are over."""
import hashlib, json, os, shutil, sys, time
from common import *

folder, out, size, names, seconds, tools = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(","), float(sys.argv[5]), sys.argv[6:]
os.makedirs(SHM, exist_ok=True)
for f in (f"pattern_{size}.yuv", "logo_hd.png", "logo_uhd.png"):
    if not os.path.exists(f"{SHM}/{f}"):
        shutil.copy(f"{folder}/{f}", SHM)
clip = f"{SHM}/pattern_{size}.yuv"
w, h = SIZES[size]
frames = os.path.getsize(clip) // picture(w, h)
found = json.load(open(out)) if os.path.exists(out) else {}
for name in names:
    ways = {}
    for i, tool in enumerate(tools):
        for c in range(len(edits(w, h, frames)[name][1])):
            ways[f"{i} chain{c}"] = dict(ffmpeg=tool, chain=c)
        ways[f"{i} threads1"] = dict(ffmpeg=tool, threads=1, more=["-threads", "1"])
        ways[f"{i} threads2"] = dict(ffmpeg=tool, threads=2)
        ways[f"{i} passthrough"] = dict(ffmpeg=tool, more=["-fps_mode", "passthrough"])
        ways[f"{i} parts2"] = dict(ffmpeg=tool, threads=1, parts=2)
        ways[f"{i} parts4"] = dict(ffmpeg=tool, threads=1, parts=4)
    rows = {k: [] for k in ways}
    same = {}
    end = time.time() + seconds
    first = True
    while time.time() < end:
        for k, v in ways.items():
            r = run(theirs(size=size, clip=clip, name=name, frames=frames, **v))
            if first:
                # Only commands with the same pictures compete; a chain may differ where it rounds in another way.
                same[k] = hashlib.md5(open(OUT, "rb").read(1 << 26)).hexdigest()[:8]
            else:
                rows[k].append(r)
        first = False
    order = sorted(rows, key=lambda k: middle(rows[k]))
    found[f"{size} {name}"] = [dict(way=k, time=middle(rows[k]), rows=rows[k], picture=same[k], **ways[k]) for k in order]
    print(size, name, len(rows[order[0]]), "runs:", ", ".join(f"{k} {middle(rows[k]):.3f}" for k in order[:6]), "| last", f"{order[-1]} {middle(rows[order[-1]]):.3f}", "| kinds of output", len(set(same.values())), flush=True)
    json.dump(found, open(out, "w"))
