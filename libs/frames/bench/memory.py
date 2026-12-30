"""The most memory that whole jobs take: bbframes and every ffmpeg it starts, added up (PSS from /proc, every 10 ms).
python3 memory.py BBFRAMES MEDIA"""
import os, shutil, subprocess, sys, time

tool, media = sys.argv[1:3]
D = "/dev/shm/frames_memory"


def pss(pid):
    try:
        with open(f"/proc/{pid}/smaps_rollup") as f:
            return next(int(l.split()[1]) for l in f if l.startswith("Pss:"))
    except (OSError, StopIteration):
        return 0


def children(pid):
    try:
        with open(f"/proc/{pid}/task/{pid}/children") as f:
            direct = [int(x) for x in f.read().split()]
        return direct + [y for x in direct for y in children(x)]
    except OSError:
        return []


def tree(pid):
    kids = set(children(pid))
    for t in os.listdir(f"/proc/{pid}/task") if os.path.isdir(f"/proc/{pid}/task") else []:
        try:
            with open(f"/proc/{pid}/task/{t}/children") as f:
                kids |= {int(x) for x in f.read().split()}
        except OSError:
            pass
    return pss(pid), sum(map(pss, kids))


for clip in ("pattern", "fractal", "noise", "screen", "steel", "bunny"):
    for level in ("fast", "small"):
        shutil.rmtree(D, ignore_errors=True)
        os.makedirs(D)
        p = subprocess.Popen([tool, "png", f"{media}/{clip}.mp4", "--level", level, "-o", D + "/%05d.png"])
        most = (0, 0, 0)
        while p.poll() is None:
            a, b = tree(p.pid)
            most = max(most, (a + b, a, b))
            time.sleep(0.01)
        print(f"{clip} {level}: {most[0] / 1024:.0f} MiB at most, of which bbframes {most[1] / 1024:.0f} and ffmpeg {most[2] / 1024:.0f}; exit {p.returncode}", flush=True)
shutil.rmtree(D, ignore_errors=True)
