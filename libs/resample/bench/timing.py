"""Runs commands in turn and keeps every run: timing.py OUT.json ROUNDS < COMMANDS

COMMANDS has one line per command: NAME <tab> FILE TO REMOVE BEFORE THE RUN <tab> COMMAND. The first round only warms up.
Wall time, processor time of all processes together, and the resident memory of the largest single process."""
import json, os, statistics as st, subprocess, sys, time

OUT, ROUNDS = sys.argv[1], int(sys.argv[2])
cmds = [l.rstrip("\n").split("\t") for l in sys.stdin if l.strip() and not l.startswith("#")]
rows = []
for r in range(ROUNDS + 1):
    for name, out, cmd in cmds:
        for p in out.split():
            if os.path.exists(p):
                os.remove(p)
        t = time.monotonic()
        p = subprocess.Popen(["bash", "-o", "pipefail", "-c", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        err = p.stderr.read()
        _, code, u = os.wait4(p.pid, 0)
        t = time.monotonic() - t
        if code:
            raise SystemExit(f"{name}: status {code}: {err.decode()[-500:]}")
        if r:
            rows.append(dict(name=name, run=r, wall=round(t, 4), cpu=round(u.ru_utime + u.ru_stime, 4), mb=round(u.ru_maxrss / 1024, 1)))
json.dump(dict(commands={n: c for n, _, c in cmds}, runs=rows), open(OUT, "w"), indent=0)
for name, _, _ in cmds:
    w, c, m = ([x[k] for x in rows if x["name"] == name] for k in ("wall", "cpu", "mb"))
    print(f"{name:34s} {st.median(w):7.3f} s ({min(w):.3f} to {max(w):.3f})  cpu {st.median(c):7.3f}  {max(m):6.1f} MB")
