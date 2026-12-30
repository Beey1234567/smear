"""Runs the real `bbprores decode` on damaged files: hostile.py BBPRORES SEEDS_DIR SECONDS SEED OUT.json

A run must end with status 0, or with 1 and a message, within five seconds. Everything else is kept beside OUT.json."""
import json, os, random, resource, shutil, subprocess, sys, tempfile, time

tool, seeds, seconds, seed, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
files = {n: open(os.path.join(seeds, n), "rb").read() for n in sorted(os.listdir(seeds))}
r = random.Random(seed)
t = tempfile.mkdtemp(dir="/dev/shm")
count = {"runs": 0, "whole": 0, "refused": 0, "wrong": 0}
slowest, most, began = 0.0, 0, time.time()
while time.time() - began < seconds:
    name = r.choice(list(files))
    d = bytearray(files[name])
    frame = [i - 4 for i in range(4, len(d) - 4) if d[i] == 0x69 and d[i:i + 4] == b"icpf"]
    moov = d.find(b"moov")
    for _ in range(r.randint(1, 4)):
        k = r.random()
        at = r.choice(frame) + r.randrange(400) if k < 0.5 else moov + r.randrange(700) if k < 0.8 else r.randrange(len(d))
        if at >= len(d):
            continue
        k = r.random()
        if k < 0.5:
            d[at] ^= 1 << r.randrange(8)
        elif k < 0.8:
            d[at] = r.randrange(256)
        elif k < 0.9:
            del d[at:at + r.randrange(1, 300)]
        else:
            d[at:at] = bytes(r.randrange(256) for _ in range(r.randrange(1, 60)))
    open(f"{t}/in.mov", "wb").write(d)
    start = time.time()
    try:
        p = subprocess.run([tool, "decode", f"{t}/in.mov", "--threads", str(r.choice([1, 2, 4])), "-o", r.choice([f"{t}/out.yuv", "/dev/null"])],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
        status, said = p.returncode, p.stderr
    except subprocess.TimeoutExpired:
        status, said = "timeout", b""
    slowest = max(slowest, time.time() - start)
    count["runs"] += 1
    if status == 0:
        count["whole"] += 1
    elif status == 1 and said.startswith(b"bbprores: "):
        count["refused"] += 1
    else:
        count["wrong"] += 1
        if count["wrong"] < 20:
            shutil.copyfile(f"{t}/in.mov", f"{out}.{count['wrong']}.mov")
            print(name, status, said[-300:], flush=True)
    if count["runs"] % 2000 == 0:
        most = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024
        json.dump({**count, "seconds": time.time() - began, "slowest": slowest, "peak_memory": most}, open(out, "w"), indent=1)
most = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024
json.dump({**count, "seconds": time.time() - began, "slowest": slowest, "peak_memory": most}, open(out, "w"), indent=1)
print(json.dumps(count), "slowest", round(slowest, 3), "memory", most // 10**6, "MB")
shutil.rmtree(t)
