"""Running and timing commands. Used by the other scripts here."""
import os, statistics, subprocess, time


def quiet():
    """Waits while the sandbox takes a snapshot of its disk or looks through it."""
    while subprocess.run(["pgrep", "-x", "ascii-capture|assembler|find"], capture_output=True).returncode == 0:
        time.sleep(0.3)


def once(commands, out, ends=None):
    """Runs commands at the same time. `out` is removed first; commands get it as standard output from byte `ends[i]` on if
    `ends` is given. Returns wall time, processor time and the most memory of one of them."""
    quiet()
    if os.path.exists(out):
        os.remove(out)
    files = []
    if ends is not None:
        open(out, "wb").close()
        for at in ends:
            f = open(out, "r+b", buffering=0)
            f.seek(at)
            files.append(f)
    t = time.perf_counter()
    ps = [subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=files[i] if files else subprocess.DEVNULL, stderr=subprocess.PIPE) for i, c in enumerate(commands)]
    cpu = most = 0
    for p in ps:
        said = p.stderr.read()
        _, status, use = os.wait4(p.pid, 0)
        p.returncode = status
        if status:
            raise SystemExit(f"failed: {' '.join(p.args)}\n{said.decode(errors='replace')}")
        cpu += use.ru_utime + use.ru_stime
        most = max(most, use.ru_maxrss / 1024)
    t = time.perf_counter() - t
    for f in files:
        f.close()
    return {"wall": round(t, 4), "cpu": round(cpu, 3), "mb": round(most, 1)}


def turns(cases, runs):
    """Runs all cases in turn, once to warm up and then `runs` times. A case is (commands, out, ends)."""
    got = {k: [] for k in cases}
    for i in range(runs + 1):
        for k, c in cases.items():
            r = once(*c)
            if i:
                got[k].append(r)
    return got


def middle(rows, what="wall"):
    return statistics.median(r[what] for r in rows)


def line(rows):
    w = [r["wall"] for r in rows]
    return f"{middle(rows):.3f} s ({min(w):.3f} to {max(w):.3f}), processor {middle(rows, 'cpu'):.2f} s, {max(r['mb'] for r in rows):.0f} MB"
