"""The same bytes for every number of threads: same.py BBSCALE CLIPS
Every job of the tables with 1, 2, 3 and 4 threads, from a file to a file, and with 1 and 4 threads through pipes."""
import hashlib, os, subprocess, sys, tempfile
from media import JOBS

tool, clips = os.path.abspath(sys.argv[1]), sys.argv[2]
count = wrong = 0
with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
    for fmt, a, b, names in JOBS:
        for clip in names:
            for name in ("bilinear", "bicubic", "lanczos"):
                c = [tool, "--in-size", f"{a[0]}x{a[1]}", "--size", f"{b[0]}x{b[1]}", "--format", fmt, "--filter", name]
                src = f"{clips}/{clip}.{fmt}"
                seen = set()
                for t in (1, 2, 3, 4):
                    subprocess.run(c + ["--threads", str(t), src, "-o", d + "/o"], check=True)
                    seen.add(hashlib.sha256(open(d + "/o", "rb").read()).hexdigest())
                for t in (1, 4):
                    with open(src, "rb") as f:
                        seen.add(hashlib.sha256(subprocess.run(c + ["--threads", str(t), "-", "-o", "-"], stdin=f, stdout=subprocess.PIPE, check=True).stdout).hexdigest())
                count += 1
                wrong += len(seen) != 1
                if len(seen) != 1:
                    print("DIFFERENT", fmt, clip, a, b, name)
print(f"{count} jobs, 6 runs each (1, 2, 3 and 4 threads; pipes with 1 and 4): {wrong} with different bytes")
