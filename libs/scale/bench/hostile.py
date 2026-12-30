"""Damaged and hostile input for the program: hostile.py BBSCALE SEED MINUTES
Random sizes, formats, options and ways in and out (file, pipe, standard input), with whole, cut off, damaged and
senseless input. Wanted every time: an end within 5 seconds, exit code 0 or 1, a message with 1, no file left behind
with 1, the right number of bytes with 0, the same bytes for other numbers of threads, and at most 1.6 GB of memory."""
import hashlib, os, random, shutil, subprocess, sys, tempfile, time

tool, seed, minutes = os.path.abspath(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
r = random.Random(seed)
D = tempfile.mkdtemp(dir="/dev/shm")
FORMATS = {"yuv420p": (1, 2, 2, "420mpeg2"), "yuv422p": (1, 2, 1, "422"), "yuv444p": (1, 1, 1, "444"), "yuv420p10le": (2, 2, 2, "420p10"), "yuv422p10le": (2, 2, 1, "422p10"), "yuv444p10le": (2, 1, 1, "444p10"), "rgb24": (3, 0, 0, None), "gray": (1, 0, 0, "mono"), "gray10le": (2, 0, 0, "mono10")}


def size_of(f, w, h):
    b, dw, dh, _ = FORMATS[f]
    return w * h * b + (2 * ((w + dw - 1) // dw) * ((h + dh - 1) // dh) * b if dw else 0)


def side():
    k = r.randrange(12)
    return 1 if k == 0 else r.choice([65535, 65534, 8192]) if k == 1 else r.randint(1, 3000) if k < 4 else r.randint(1, 300)


def noise(n):
    k = r.randrange(3)
    if k == 0:
        return r.randbytes(n)
    piece = r.randbytes(r.randint(1, 5000)) if k == 1 else bytes([r.randrange(256)])
    return (piece * (n // len(piece) + 1))[:n]


def run(args, data, way):
    out = f"{D}/out"
    if os.path.exists(out):
        os.remove(out)
    to = "-" if way[1] else out
    with open(D + "/in", "wb") as f:
        f.write(data)
    src = open(D + "/in", "rb") if way[0] == "stdin" else None
    c = [tool] + args + ["-" if way[0] != "file" else D + "/in", "-o", to]
    t = time.time()
    feeder = subprocess.Popen(["cat", D + "/in"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) if way[0] == "pipe" else None
    p = subprocess.Popen(c, stdin=feeder.stdout if feeder else src or subprocess.DEVNULL, stdout=open(D + "/std", "wb"), stderr=open(D + "/err", "wb"))
    if feeder:
        feeder.stdout.close()
    end = time.time() + 30
    while True:
        pid, status, use = os.wait4(p.pid, os.WNOHANG)
        if pid:
            break
        if time.time() > end:
            p.kill()
            os.wait4(p.pid, 0)
            return None, "hang", b"", 30, 0
        time.sleep(0.001)
    t = time.time() - t
    p.returncode = 0
    if feeder:
        feeder.wait()
    code = os.waitstatus_to_exitcode(status)
    made = open(D + "/std", "rb").read() if way[1] else open(out, "rb").read() if os.path.exists(out) else None
    return code, open(D + "/err", "rb").read().decode(errors="replace"), made, t, use.ru_maxrss // 1024


runs = good = refused = 0
slowest = most = 0
end = time.time() + 60 * minutes
while time.time() < end:
    f = r.choice(list(FORMATS))
    w, h, x, y = side(), side(), side(), side()
    n, m = size_of(f, w, h), size_of(f, x, y)
    # Work that takes longer than 5 seconds by its nature is left out; so is what does not fit into the memory of the test.
    if n > 30000000 or m > 30000000 or w * y > 20000000 or x * h > 20000000:
        continue
    frames = r.choice([0, 1, 1, 2, 3, 5, 9])
    if n * frames > 60000000 or m * frames > 60000000:
        frames = 1
    y4m = FORMATS[f][3] is not None and r.random() < 0.6
    whole = r.random() < 0.5
    args = ["--size", f"{x}x{y}", "--filter", r.choice(["bilinear", "bicubic", "lanczos"])]
    if r.random() < 0.3:
        args += ["--chroma", r.choice(["left", "centre", "topleft"])]
    if y4m:
        head = f"YUV4MPEG2 W{w} H{h} F25:1 Ip A1:1 C{FORMATS[f][3]}\n".encode()
        lines = [r.choice([b"FRAME\n"] * 5 + [b"FRAME Xnote\n", b"FRAME X" + b"a" * r.randint(1, 900) + b"\n"]) for _ in range(frames)]
        data = head + b"".join(line + noise(n) for line in lines)
    else:
        args += ["--in-size", f"{w}x{h}", "--format", f]
        data = noise(n * frames)
        if data[:10] == b"YUV4MPEG2 ":
            continue
    if not whole:
        data = bytearray(data)
        for _ in range(r.randint(1, 3)):
            k = r.randrange(6)
            if k == 0:
                data = data[: r.randrange(len(data) + 1)]
            elif k == 1 and data:
                for _ in range(r.randint(1, 5)):
                    data[r.randrange(min(len(data), r.choice([100, len(data)])))] = r.randrange(256)
            elif k == 2:
                at = r.randrange(min(len(data), 200) + 1)
                data[at:at] = r.randbytes(r.choice([1, 10, 3000]))
            elif k == 3:
                data += r.randbytes(r.choice([1, 5, 6, 7, 1000]))
            elif k == 4:
                data = bytearray(bytes(data).replace(b"H", r.choice([b"H9", b"H-", b"W", b"H99999999999999999999"]), 1))
            elif k == 5 and r.random() < 0.3:
                args[1] = r.choice(["0x5", "x", "-2x-2", "-2x100", "100x-2", "-1x5", "99999x5", "5x5x5", "1e3x7", "18446744073709551617x5", ""])
        data = bytes(data)
        # Added bytes can be thousands of tiny frames, each of which is rightly made into a large one.
        if len(data) // n * m > 200000000:
            continue
    ways = [(r.choice(["file", "pipe", "stdin"]), r.random() < 0.5) for _ in range(2)]
    seen = []
    for way, threads in zip(ways, r.sample([1, 2, 3, 4], 2)):
        code, said, made, t, mb = run(args + ["--threads", str(threads)], data, way)
        runs += 1
        slowest, most = max(slowest, t), max(most, mb)
        wrong = None
        if code not in (0, 1):
            wrong = f"exit code {code}"
        elif t > 5:
            wrong = f"{t:.1f} s"
        elif mb > 1600:
            wrong = f"{mb} MB"
        elif code == 1 and not said.startswith("bbscale: "):
            wrong = "no message"
        elif code == 1 and not way[1] and (made is not None or os.path.exists(D + "/out.part")):
            wrong = "a file was left behind"
        elif code == 0 and whole and len(made) - (made.index(b"\n") + 1 if y4m else 0) != frames * (m + 6 * y4m):
            wrong = f"{len(made)} bytes"
        elif code == 1 and whole and frames and "tim" not in said and "too much at once" not in said and "memory" not in said and "too large" not in said:
            wrong = "good input was refused"
        elif code == 0:
            seen.append(hashlib.sha256(made).digest())
        if code == 0:
            good += 1
        else:
            refused += 1
        if len(seen) == 2 and seen[0] != seen[1]:
            wrong = "other bytes with another number of threads"
        if wrong:
            keep = f"/tmp/hostile_{seed}_{runs}"
            shutil.move(D + "/in", keep)
            print(f"WRONG {wrong}: {args} threads {threads} {way} input {keep}: {said[:300]}", flush=True)
            sys.exit(1)
subprocess.run(["rm", "-rf", D])
print(f"seed {seed}: {runs} runs in {minutes:g} minutes, {good} scaled, {refused} refused with a message; slowest {slowest:.2f} s, most memory {most} MB")
