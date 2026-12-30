"""Peak memory of the largest process and of all processes of a command together, for the commands that speed.py compared.
python3 memory.py BBEDIT FOLDER SPEED.json OPPONENT.json CLIP
This is apart from speed.py because a child begins with the peak of its parent, and speed.py touches 900 MiB before a run.
Pages of the output that a process has mapped count as its memory; a pipe at both ends is measured too."""
import json, os, re, shutil, subprocess, sys, time
from common import *

tool, folder, speed, opponent, clip = sys.argv[1:6]
size = clip.split("_")[1]
os.makedirs(SHM, exist_ok=True)
for f in (clip + ".yuv", "logo_hd.png", "logo_uhd.png"):
    shutil.copy(f"{folder}/{f}", SHM)
path = f"{SHM}/{clip}.yuv"
frames = os.path.getsize(path) // picture(*SIZES[size])
done, best = json.load(open(speed)), json.load(open(opponent))


def peak(cmds):
    if os.path.exists(OUT):
        os.remove(OUT)
    ps = []
    for c, at in cmds:
        fd = os.open(OUT, os.O_RDWR | os.O_CREAT, 0o644) if at is not None else None
        if fd is not None:
            os.lseek(fd, at, 0)
        ps.append(subprocess.Popen(["/usr/bin/time", "-f", "%M"] + c, stdout=fd, stderr=subprocess.PIPE))
        if fd is not None:
            os.close(fd)
    m = [int(p.communicate()[1].split()[-1]) / 1024 for p in ps]
    return sum(m)


for name in EDITS:
    way = done[f"{clip} {name}"]["rival"].split(": ")[1]
    r = next(r for r in best[f"{size} {name}"] if r["way"] == way)
    keep = {k: v for k, v in r.items() if k in ("ffmpeg", "chain", "threads", "parts", "more")}
    f = max(peak(theirs(size=size, clip=path, name=name, frames=frames, **keep)) for _ in range(3))
    b = max(peak(ours(tool, size, path, name, frames, 4)) for _ in range(3))
    c = " ".join(ours(tool, size, "-", name, frames, 4, "-")[0][0])
    e = subprocess.run(["sh", "-c", f"cat {path} | /usr/bin/time -f %M {c} | cat > /dev/null"], stderr=subprocess.PIPE)
    print(f"{clip} {name}: ffmpeg ({way}) {f:.0f} MiB, bbedit {b:.0f} MiB, bbedit between pipes {int(e.stderr.split()[-1]) / 1024:.0f} MiB", flush=True)
