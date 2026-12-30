"""Starts the real tool on damaged files and measures it: processes.py BBAAC FUZZ SEEDS_DIR FIRST SECONDS OUT.json
A run is a fault when the exit status is not 0 or 1, when it takes more than 5 s or more than 256 MB, or leaves a file behind
after refusing."""
import json, os, signal, subprocess, sys, tempfile, time

exe, fuzz, seeds, first, seconds, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), os.path.abspath(sys.argv[6])
end = time.time() + seconds
n = done = 0
slowest = largest = 0
faults = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    os.chdir(t)
    while time.time() < end:
        i = first + n
        n += 1
        if os.path.exists("fuzz-input"): os.remove("fuzz-input")
        r = subprocess.run([fuzz, seeds, str(i), "1"], capture_output=True, timeout=60)
        if r.returncode: faults.append(dict(input=i, why=f"in memory: {r.returncode} {r.stderr[-300:]!r}"))
        # Some numbers stand for single packets, which are no files.
        if not os.path.exists("fuzz-input"): continue
        wav = open("fuzz-input", "rb").read(4) in (b"RIFF", b"RF64", b"BW64")
        for cmd in ([exe, "encode", "fuzz-input", "-o", "out"], [exe, "decode", "fuzz-input", "-o", "out"])[0 if wav else 1:1 if wav else 2]:
            if os.path.exists("out"): os.remove("out")
            a = time.perf_counter()
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            signal.setitimer(signal.ITIMER_REAL, 0)
            text = p.stderr.read()
            _, status, u = os.wait4(p.pid, 0)
            p.returncode = 0
            s, mb = time.perf_counter() - a, u.ru_maxrss / 1024
            slowest, largest = max(slowest, s), max(largest, mb)
            code = os.waitstatus_to_exitcode(status)
            done += code == 0
            why = [w for w, x in ((f"exit {code}", code not in (0, 1)), (f"{s:.1f} s", s > 5), (f"{mb:.0f} MB", mb > 256), ("a file is left", code == 1 and os.path.exists("out")), ("no message", code == 1 and not text)) if x]
            if why:
                faults.append(dict(input=i, why=why, text=text[-300:].decode("latin1")))
        if n % 200 == 0:
            json.dump(dict(inputs=n, accepted=done, slowest_seconds=round(slowest, 3), largest_mb=round(largest, 1), faults=faults), open(out, "w"), indent=1)
json.dump(dict(inputs=n, accepted=done, slowest_seconds=round(slowest, 3), largest_mb=round(largest, 1), faults=faults), open(out, "w"), indent=1)
