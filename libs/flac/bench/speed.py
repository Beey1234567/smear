"""Times commands in turn: speed.py RUNS OUT.jsonl LABEL [--shell-free] NAME=COMMAND ...

IN and OUT in a command stand for the files; IN is given by --in FILE and should lie in memory (/dev/shm), as OUT does. OUT is
removed before each run. One round of warm-up is not counted, and each round starts with another command. Prints median (lowest
to highest) of the seconds, the processor time, the peak memory and the size of the output, and how long each command takes
compared with the first."""
import json, os, shlex, statistics, sys, time


def once(argv, out):
    if os.path.exists(out):
        os.remove(out)
    null = os.open("/dev/null", os.O_RDWR)
    a = time.perf_counter()
    p = os.posix_spawnp(argv[0], argv, os.environ, file_actions=[(os.POSIX_SPAWN_DUP2, null, i) for i in range(3)])
    _, status, u = os.wait4(p, 0)
    s = time.perf_counter() - a
    os.close(null)
    if status or not os.path.getsize(out):
        sys.exit(f"failed: {argv}")
    return dict(seconds=round(s, 4), cpu=round(u.ru_utime + u.ru_stime, 3), mb=round(u.ru_maxrss / 1024, 1), size=os.path.getsize(out))


def main():
    a = sys.argv[1:]
    runs, book, label = int(a[0]), a[1], a[2]
    src, cmds, ext = "", [], ".flac"
    i = 3
    while i < len(a):
        if a[i] == "--in":
            src = a[i + 1]
            i += 1
        elif a[i] == "--ext":
            ext = a[i + 1]
            i += 1
        else:
            cmds.append(a[i].split("=", 1))
        i += 1
    out = f"/dev/shm/speed_out{ext}"
    rows = {n: [] for n, _ in cmds}
    with open(book, "a") as f:
        for r in range(runs + 1):
            for k in range(len(cmds)):
                n, c = cmds[(k + r) % len(cmds)]
                x = once([w.replace("IN", src) if w == "IN" else out if w == "OUT" else w for w in shlex.split(c)], out)
                if r or not runs:
                    rows[n].append(x)
                    f.write(json.dumps(dict(x, label=label, name=n, run=r, command=c)) + "\n")
    if os.path.exists(out):
        os.remove(out)
    base = statistics.median(r["seconds"] for r in rows[cmds[0][0]])
    size = rows[cmds[0][0]][0]["size"]
    print(label)
    for n, _ in cmds:
        s = [r["seconds"] for r in rows[n]]
        m = statistics.median(s)
        print(f"  {n:26} {m:7.3f} s ({min(s):.3f} to {max(s):.3f})  cpu {statistics.median(r['cpu'] for r in rows[n]):6.2f}  {max(r['mb'] for r in rows[n]):6.1f} MB  "
              f"{rows[n][0]['size'] / 1e6:9.2f} MB file ({rows[n][0]['size'] / size:.4f})  {m / base:6.2f} times the first", flush=True)


main()
