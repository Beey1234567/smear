"""The comparison: ten runs of each command after a warm-up, taking turns, old output removed before each run.
python3 speed.py BBEDIT FOLDER OPPONENT.json OUT.json CLIP EDIT[,EDIT...] [RUNS]
CLIP is a name such as pattern_hd. The opponents are the two quickest commands of OPPONENT.json for the same edit and size.
Nothing else may run at the same time."""
import json, os, shutil, sys
from common import *

tool, folder, opponent, out, clip, names = sys.argv[1:7]
runs = int(sys.argv[7]) if len(sys.argv) > 7 else 10
size = clip.split("_")[1]
os.makedirs(SHM, exist_ok=True)
for f in os.listdir(SHM):
    if f.endswith(".yuv") and f != clip + ".yuv":
        os.remove(f"{SHM}/{f}")
for f in (clip + ".yuv", "logo_hd.png", "logo_uhd.png"):
    if not os.path.exists(f"{SHM}/{f}"):
        shutil.copy(f"{folder}/{f}", SHM)
path = f"{SHM}/{clip}.yuv"
frames = os.path.getsize(path) // picture(*SIZES[size])
best = json.load(open(opponent))
for name in names.split(","):
    ways = {}
    for i, r in enumerate(best[f"{size} {name}"][:2]):
        keep = {k: v for k, v in r.items() if k in ("ffmpeg", "chain", "threads", "parts", "more")}
        ways[f"ffmpeg {i + 1}: {r['way']}"] = theirs(size=size, clip=path, name=name, frames=frames, **keep)
    for t in (4, 1):
        ways[f"bbedit {t}"] = ours(tool, size, path, name, frames, t)
    rows = {k: [] for k in ways}
    for n in range(runs + 1):
        for k, c in ways.items():
            r = run(c)
            if n:
                rows[k].append(r)
    os.remove(OUT)
    t = {k: middle(v) for k, v in rows.items()}
    rival = min((k for k in ways if k[0] == "f"), key=t.get)
    line = dict(clip=clip, edit=name, runs=rows, rival=rival, ratio=round(t[rival] / t["bbedit 4"], 3), ratio_one=round(t[rival] / t["bbedit 1"], 3))
    done = json.load(open(out)) if os.path.exists(out) else {}
    done[f"{clip} {name}"] = line
    json.dump(done, open(out, "w"))
    span = lambda k: f"{t[k]:.3f} ({min(rows[k])[0]:.3f}-{max(rows[k])[0]:.3f}) cpu {middle(rows[k], 1):.2f} {middle(rows[k], 2):.0f}M"
    print(clip, name, f"{line['ratio']:.2f}x |", rival, span(rival), "| bbedit", span("bbedit 4"), "| one core", span("bbedit 1"), flush=True)
