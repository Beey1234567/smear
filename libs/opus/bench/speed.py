"""Times commands in turn: speed.py RUNS OUT.jsonl NAME=COMMAND ...
In a command NEW.wav, NEW.opus or NEW.raw stands for the new file in /dev/shm, which is removed before each run. One round of
warm-up is not counted. Prints the median (lowest to highest) of the seconds, the processor time and the peak memory of the
largest process. Nothing else should run meanwhile; the load before the start is printed and written down."""
import json, os, re, statistics, subprocess, sys, time


def once(cmd):
    out = "/dev/shm/speed_new" + re.search(r"NEW(\.\w+)", cmd).group(1)
    if os.path.exists(out):
        os.remove(out)
    a = time.perf_counter()
    p = subprocess.Popen(["bash", "-c", "exec " + cmd.replace("NEW", "/dev/shm/speed_new")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, u = os.wait4(p.pid, 0)
    s = time.perf_counter() - a
    if status or not os.path.getsize(out):
        sys.exit(f"failed: {cmd}")
    size = os.path.getsize(out)
    os.remove(out)
    return dict(seconds=round(s, 4), cpu=round(u.ru_utime + u.ru_stime, 3), mb=round(u.ru_maxrss / 1024, 1), bytes=size)


def main():
    runs, book = int(sys.argv[1]), sys.argv[2]
    cmds = [a.split("=", 1) for a in sys.argv[3:]]
    rows = {n: [] for n, _ in cmds}
    load = os.getloadavg()[0]
    print(f"load before: {load:.2f}")
    with open(book, "a") as f:
        for i in range(runs + 1):
            for n, c in cmds:
                r = once(c)
                if i:
                    rows[n].append(r)
                    f.write(json.dumps(dict(r, name=n, run=i, load=round(load, 2), command=c)) + "\n")
    base = statistics.median(r["seconds"] for r in rows[cmds[0][0]])
    for n, _ in cmds:
        s = [r["seconds"] for r in rows[n]]
        m = statistics.median(s)
        print(f"{n:34} {m:7.3f} s ({min(s):.3f} to {max(s):.3f})  cpu {statistics.median(r['cpu'] for r in rows[n]):6.2f}  {max(r['mb'] for r in rows[n]):6.1f} MB  {m / base:6.2f} times the first")


main()
