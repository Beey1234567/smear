"""Runs commands and measures them: wall time, processor time and peak memory. Used by the other scripts here."""
import os, statistics, subprocess, time


def once(cmd, clean=()):
    """One run. The files in `clean` are removed before it."""
    for f in clean:
        if os.path.exists(f):
            os.remove(f)
    null = open(os.devnull, "r+b")
    t = time.perf_counter()
    p = subprocess.Popen(cmd, stdin=null, stdout=null, stderr=subprocess.PIPE)
    err = p.stderr.read()
    _, status, use = os.wait4(p.pid, 0)
    wall = time.perf_counter() - t
    p.returncode = os.waitstatus_to_exitcode(status)
    if p.returncode != 0:
        raise SystemExit("failed: " + " ".join(cmd) + "\n" + err.decode(errors="replace")[-2000:])
    return {"wall": wall, "cpu": use.ru_utime + use.ru_stime, "rss": use.ru_maxrss * 1024}


def interleaved(jobs, runs, warm=1):
    """`jobs` is a dict of name: (command, files to remove before). Every round runs each job once, in turning order."""
    names = list(jobs)
    out = {n: [] for n in names}
    for r in range(runs + warm):
        for k in range(len(names)):
            n = names[(k + r) % len(names)]
            x = once(*jobs[n])
            if r >= warm:
                out[n].append(x)
    return {n: summary(v) for n, v in out.items()}


def summary(v):
    w = [x["wall"] for x in v]
    return {
        "median": statistics.median(w), "least": min(w), "most": max(w), "runs": len(w),
        "cpu": statistics.median(x["cpu"] for x in v), "rss": max(x["rss"] for x in v), "all": w,
    }
