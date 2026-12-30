"""Starts the real tools on damaged files and measures them: processes.py BBVORBIS BBMKV FUZZ SEEDS_DIR FIRST SECONDS OUT.json
A run is a fault when the exit status is not 0 or 1, when it takes more than 5 s or more than 256 MB, says nothing, or leaves a
file behind after refusing. Numbers of the fuzzer that stand for single packets are no files; they are passed over."""
import json, os, subprocess, sys, tempfile, time

tool, bbmkv, fuzz, seeds = (os.path.abspath(sys.argv[i]) for i in (1, 2, 3, 4))
out = os.path.abspath(sys.argv[7])
first, end = int(sys.argv[5]), time.time() + float(sys.argv[6])
n = files = 0
done, slowest, largest = [0, 0], 0.0, 0.0
faults = []


def save():
    json.dump(dict(numbers=n, files=files, decoded=done[0], converted=done[1], slowest_seconds=round(slowest, 3), largest_mb=round(largest, 1), faults=faults), open(out, "w"), indent=1)


with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    os.chdir(t)
    while time.time() < end:
        i = first + n
        n += 1
        if os.path.exists("fuzz-input"):
            os.remove("fuzz-input")
        r = subprocess.run([fuzz, seeds, str(i), "1"], capture_output=True, timeout=60)
        if r.returncode:
            faults.append(dict(input=i, why=f"in memory: {r.returncode} {r.stderr[-300:]!r}"))
        if not os.path.exists("fuzz-input"):
            continue
        files += 1
        for k, cmd in enumerate(([tool, "decode", "fuzz-input", "-o", "out"], [bbmkv, "mp4", "fuzz-input", "--sound", "aac", "-o", "out"])):
            if os.path.exists("out"):
                os.remove("out")
            a = time.perf_counter()
            p = subprocess.run(["/usr/bin/time", "-q", "-f", "%M", "-o", "mb"] + cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            s, mb = time.perf_counter() - a, int(open("mb").read().split()[-1]) / 1024
            slowest, largest = max(slowest, s), max(largest, mb)
            done[k] += p.returncode == 0
            why = [w for w, x in ((f"exit {p.returncode}", p.returncode not in (0, 1)), (f"{s:.1f} s", s > 5), (f"{mb:.0f} MB", mb > 256), ("a file is left", p.returncode == 1 and os.path.exists("out")), ("no message", p.returncode == 1 and not p.stderr)) if x]
            if why:
                faults.append(dict(input=i, tool=os.path.basename(cmd[0]), why=why, text=p.stderr[-300:].decode("latin1")))
        if files % 100 == 0:
            save()
save()
