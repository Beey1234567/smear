"""Times decoding of one MP3 file, or encoding of one WAV file: speed.py BBMP3 IN WORK_DIR OUT.json RUNS [CORES]

The commands run in turn; the first round only warms up. Input and output are in WORK_DIR, which should be in memory
(/dev/shm). The old output is removed before every run, outside the time. CORES (such as 0) binds everything to these.
"in N parts" is N ffmpeg processes side by side, each with its part of the file. They write into the places of one WAV file
whose header is there already, which is more help than a user would get."""
import json, os, resource, statistics, subprocess, sys, time

if sys.argv[1] == "compare":
    # In a process of its own, because the memory of this one would be counted for the programs it starts.
    import numpy as np
    x, y = np.memmap(sys.argv[2], "<i2", "r"), np.memmap(sys.argv[3], "<i2", "r")
    # The sound is at the end of both files. In small pieces to save memory.
    n = min(len(x), len(y)) - 40; off = 0
    for i in range(0, n, 1 << 22):
        e = x[len(x) - n + i:][:min(1 << 22, n - i)].astype(np.int32) - y[len(y) - n + i:][:min(1 << 22, n - i)]
        off += int((np.abs(e) > 1).sum())
    print(off); sys.exit()

BB, SRC, T, OUT, RUNS = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
if len(sys.argv) > 6: os.sched_setaffinity(0, {int(c) for c in sys.argv[6].split(",")})
N = len(os.sched_getaffinity(0))
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
if SRC.endswith(".wav"):
    # The encoder. LAME has ten settings between speed and quality; 128 kbit/s everywhere.
    o = f"{T}/speed_out.mp3"
    jobs = {"bbmp3": [BB, "encode", SRC, "-o", o]}
    if N > 1: jobs["bbmp3 --threads 1"] = [BB, "encode", SRC, "-o", o, "--threads", "1"]
    for q in (None, 5, 7, 9): jobs["ffmpeg libmp3lame" + (f" -compression_level {q}" if q else "")] = FF + ["-i", SRC, "-c:a", "libmp3lame", "-b:a", "128k", *(["-compression_level", str(q)] if q else []), o]
    jobs["lame -b 128"] = ["lame", "--quiet", "-b", "128", SRC, o]
    jobs["ffmpeg libshine"] = FF + ["-i", SRC, "-c:a", "libshine", "-b:a", "128k", o]
    jobs = {k: (lambda c=c: [(c, None)]) for k, c in jobs.items()}
    RIGHT = None
else:
    o = f"{T}/speed_out.wav"
    info = json.loads(subprocess.run([BB, "decode", SRC, "-o", o], check=True, capture_output=True, text=True).stdout)
    HEAD, FRAME, RATE, TOTAL = open(o, "rb").read(44), 2 * info["channels"], info["rate"], info["samples"]
    RIGHT = f"{T}/speed_right.wav"
    os.rename(o, RIGHT)

    def plain(cmd): return lambda: [(cmd, None)]

    def parts(n, extra=()):
        # Whole seconds, so that the parts meet.
        sec = -(-TOTAL // RATE); cut = [sec * k // n for k in range(n + 1)]
        def start():
            with open(o, "wb") as f: f.write(HEAD)
            return [(FF + ["-threads", "1", *extra, "-ss", str(cut[k])] + (["-t", str(cut[k + 1] - cut[k])] if k < n - 1 else []) + ["-i", SRC, "-f", "s16le", "-"], 44 + cut[k] * RATE * FRAME) for k in range(n)]
        return start

    jobs = {"bbmp3": plain([BB, "decode", SRC, "-o", o]), "ffmpeg": plain(FF + ["-i", SRC, o]), "ffmpeg -threads 1": plain(FF + ["-threads", "1", "-i", SRC, o]), "mpg123": plain(["mpg123", "-q", "-w", o, SRC])}
    if N > 1:
        jobs["bbmp3 --threads 1"] = plain([BB, "decode", SRC, "-o", o, "--threads", "1"])
        jobs[f"ffmpeg in {N} parts"] = parts(N)
        jobs[f"ffmpeg in {2 * N} parts"] = parts(2 * N)
rows, same = [], {}
for run in range(RUNS + 1):
    for name, make in jobs.items():
        if os.path.exists(o): os.remove(o)
        cmds = make()
        a, t = resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic()
        ps = []
        for cmd, at in cmds:
            f = subprocess.DEVNULL
            if at is not None: f = os.open(o, os.O_WRONLY); os.lseek(f, at, 0)
            ps.append(subprocess.Popen(cmd, stdout=f, stderr=subprocess.DEVNULL))
            if at is not None: os.close(f)
        peak = 0
        for p in ps:
            _, status, use = os.wait4(p.pid, 0); peak += use.ru_maxrss
            if status: raise SystemExit(f"{name} failed")
        t = time.monotonic() - t; b = resource.getrusage(resource.RUSAGE_CHILDREN)
        if run: rows.append(dict(name=name, wall=round(t, 4), cpu=round(b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime, 3), megabytes=round(peak / 1024, 1)))
        else:
            if not RIGHT: same[name] = dict(bytes=os.path.getsize(o)); continue
            r = subprocess.run([sys.executable, "-I", __file__, "compare", o, RIGHT], check=True, capture_output=True, text=True)
            same[name] = dict(bytes=os.path.getsize(o), samples_off_by_more_than_1=int(r.stdout))
os.remove(o)
if RIGHT: os.remove(RIGHT)
out = dict(file=os.path.basename(SRC), processors=N, commands={k: [" ".join(c) for c, _ in m()] for k, m in jobs.items()}, against_bbmp3=same, runs=rows)
json.dump(out, open(OUT, "w"), indent=0)
if os.path.exists(o): os.remove(o)
base = statistics.median(r["wall"] for r in rows if r["name"] == "bbmp3")
for name in jobs:
    w = [r["wall"] for r in rows if r["name"] == name]; c = [r["cpu"] for r in rows if r["name"] == name]
    print(f"{name:28s} {statistics.median(w):6.3f} s ({min(w):.3f} to {max(w):.3f})  {statistics.median(w) / base:5.2f} x  cpu {statistics.median(c):6.2f} s  {max(r['megabytes'] for r in rows if r['name'] == name):6.1f} MB  {same[name]}")
