"""Damaged WAV files and odd commands: hostile.py BBSOUND MINUTES OUT.json [SEED]

Bytes and whole numbers in the first part of small files are changed at random, or the files are cut, and command and
options are drawn at random, some of them nonsense. bbsound must answer with exit code 0 or 1 within 5 s, use at most
256 MB, leave no output or other file after an error, and write a file of the right length otherwise. Every fifth run gets
its first input as raw samples from a pipe."""
import json, os, random, resource, struct, subprocess, sys, tempfile, time

BB, MINUTES, OUT = os.path.abspath(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
SEED = int(sys.argv[4]) if len(sys.argv) > 4 else 1
T = tempfile.mkdtemp(dir="/dev/shm")
rnd = random.Random(SEED)
ODD = [0, 1, 2, 3, 7, 8, 9, 0x7F, 0x80, 0xFF, 0xFFFE, 0xFFFF, 7999, 8000, 192000, 192001, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF, 1 << 32, 1 << 40, 1 << 63,
       (1 << 64) - 1]
RATES = [8000, 44100, 48000, 192000]
KINDS = ["s16", "s24", "s32", "f32"]
SIZE = dict(s16=2, s24=3, s32=4, f32=4)
TIMES = ["0", "0.001", "0.01", "0.1", "0.5", "0.02", "1", "0.000005", "1:00", "999999999", "1000000000", "1000000001", "-1", "1e9", "", "1:2:3:4", "0.0000000001", "nan", "4"]
LEVELS = ["-6", "0", "6", "30", "60", "-200", "-50", "-3dB", "61", "nan", "", "-0.0001", "12", "1e5", "-90"]
FLAGS = ["--gain", "--in", "--out", "--curve", "--silence", "--keep", "--min", "--inside", "--crossfade", "--from", "--to", "--length", "--duck", "--duck-level", "--over", "--format",
         "--threads", "--in-rate", "--what"]


def chunk(n, d):
    return n + struct.pack("<I", len(d)) + d + b"\0" * (len(d) % 2)


def samples(n, ch, bits, tag):
    """Noise, silence and extremes, so that there is something to trim and to limit."""
    out = b""
    while len(out) < n * ch * bits // 8:
        k = rnd.randrange(1, 3000) * bits // 8
        out += rnd.choice([rnd.randbytes(k), bytes(k), bytes(k), b"\x00\x00\xc0\x7f" * (k // 4 + 1), b"\xff\x7f" * (k // 2 + 1), b"\x00\x00\x80\x3f" * (k // 4 + 1)])
    return out[:n * ch * bits // 8]


def base(rate, ch):
    if rnd.random() < 0.1:
        rate, ch = rnd.choice(RATES), rnd.choice([1, 2, 3, 6, 8])
    bits, tag = rnd.choice([16, 24, 32]), 1
    if bits == 32 and rnd.random() < 0.5:
        tag = 3
    f = struct.pack("<HHIIHH", tag, ch, rate, rate * ch * bits // 8, ch * bits // 8, bits)
    if rnd.random() < 0.5:
        f = struct.pack("<H", 0xFFFE) + f[2:] + struct.pack("<HHIH", 22, bits, rnd.choice([0, 3, 0x3F, 0x63F, rnd.getrandbits(32)]), tag) + bytes.fromhex("000000001000800000aa00389b71")
    n = rnd.choice([0, 1, 2, 100, 4000, 9000, 40000])
    d = samples(n, ch, bits, tag)
    parts = [chunk(b"fmt ", f)]
    if rnd.random() < 0.3:
        parts.insert(rnd.randrange(2), chunk(rnd.choice([b"LIST", b"bext", b"cue ", b"junk"]), rnd.randbytes(rnd.choice([0, 3, 602, 700]))))
    if rnd.random() < 0.3:
        b = b"".join(parts) + b"data" + struct.pack("<I", 0xFFFFFFFF) + d
        return rnd.choice([b"RF64", b"BW64"]) + b"\xff" * 4 + b"WAVE" + b"ds64" + struct.pack("<IQQQI", 28, len(b) + 40, len(d), n, 0) + b
    b = b"WAVE" + b"".join(parts) + chunk(b"data", d)
    return b"RIFF" + struct.pack("<I", len(b)) + b


def spoil(b):
    b = bytearray(b)
    for _ in range(rnd.choice([0, 0, 0, 1, 1, 2, 4])):
        if len(b) < 2:
            break
        at, how = rnd.randrange(min(len(b), 200)), rnd.random()
        if how < 0.4:
            b[at] = rnd.randrange(256)
        elif how < 0.8:
            w = rnd.choice([2, 4, 8])
            b[at:at + w] = (rnd.choice(ODD) & ((1 << 8 * w) - 1)).to_bytes(w, "little")
        elif how < 0.9:
            del b[at:at + rnd.randrange(1, 9)]
        else:
            del b[rnd.randrange(len(b)):]
            if not b:
                return b"R"
    return bytes(b)


def value(f):
    if f in ("--gain", "--silence", "--duck", "--duck-level"):
        return rnd.choice(LEVELS)
    if f == "--curve":
        return rnd.choice(["linear", "power", "smooth", "square", "x"])
    if f == "--length":
        return rnd.choice(["longest", "first", "shortest", "1"])
    if f == "--over":
        return rnd.choice(["limit", "clip", ""])
    if f == "--format":
        return rnd.choice(KINDS + ["s8"])
    if f in ("--threads", "--in-rate"):
        return rnd.choice(["1", "2", "3", "0", "48000", "x", "99999999999999999999"])
    return rnd.choice(TIMES)


def options(job):
    """Mostly what the command needs."""
    small, level = TIMES[:7], LEVELS[:8]
    o = dict(volume=lambda: ["--gain", rnd.choice(level)], fade=lambda: ["--in", rnd.choice(small), "--out", rnd.choice(small)], cut=lambda: ["--from", rnd.choice(small)],
             trim=lambda: ["--silence", rnd.choice(["-50", "-3", "-90"])] + (["--inside", "--min", rnd.choice(["0.01", "0.02", "0.1"])] if rnd.random() < 0.6 else []),
             join=lambda: ["--crossfade", rnd.choice(small)] if rnd.random() < 0.7 else [], mix=lambda: ["--duck", "12"] if rnd.random() < 0.4 else [])[job]()
    for _ in range(rnd.choice([0, 0, 1, 1, 3])):
        f = rnd.choice(FLAGS)
        o += [f] if f == "--inside" else [f, value(f)]
    return o


count, bad, answers = 0, [], {}
stop, slowest = time.time() + MINUTES * 60, 0
os.mkdir(f"{T}/out")
out = f"{T}/out/o.wav"
while time.time() < stop:
    job = rnd.choice(["mix", "volume", "fade", "trim", "join", "cut"])
    rate, ch = rnd.choice(RATES), rnd.choice([1, 2, 2, 6, 8])
    m = rnd.choice([1, 2, 2, 3]) if job in ("mix", "join") else 1
    data = [spoil(base(rate, ch)) for _ in range(m)]
    names = []
    for i, d in enumerate(data):
        with open(f"{T}/{i}.wav", "wb") as f:
            f.write(d)
        names.append(f"{T}/{i}.wav")
    pipe = rnd.random() < 0.2
    if pipe:
        names[0] = "-"
    if job == "mix":
        names = [n + rnd.choice(["", ":" + rnd.choice(LEVELS), ":" + rnd.choice(LEVELS) + ":" + rnd.choice(TIMES), "::" + rnd.choice(TIMES[:7])]) for n in names]
    cmd = [BB, job] + names + options(job) + (["--in-rate", str(rate), "--in-channels", str(ch), "--in-format", rnd.choice(KINDS)] if pipe else []) + ["-o", out]
    why, e = None, b""
    t = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE if pipe else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        o, e = p.communicate(data[0] if pipe else None, timeout=5)
        if p.returncode not in (0, 1):
            why = f"exit {p.returncode}"
        elif p.returncode == 0:
            a = json.loads(o)
            want = a["frames"] * a["channels"] * SIZE[a["format"]]
            head = os.path.getsize(out) - want - want % 2
            if not 44 <= head <= 120:
                why = f"output of {os.path.getsize(out)} bytes for {a}"
        elif not e.startswith(b"bbsound: "):
            why = "no message"
        left = os.listdir(f"{T}/out")
        if left != (["o.wav"] if p.returncode == 0 else []):
            why = f"left behind: {left}"
        k = f"{job}{' from a pipe' if pipe else ''}: " + ("ok" if p.returncode == 0 else "".join(c for c in e.decode(errors="replace").replace(T, "").strip() if not c.isdigit())[:70])
        answers[k] = answers.get(k, 0) + 1
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        why = "over 5 s"
    slowest = max(slowest, time.time() - t)
    count += 1
    for x in os.listdir(f"{T}/out"):
        os.remove(f"{T}/out/{x}")
    if why:
        if len(bad) < 20:
            for i, d in enumerate(data):
                with open(os.path.join(os.path.dirname(os.path.abspath(OUT)), f"bad{SEED}-{len(bad)}-{i}.wav"), "wb") as f:
                    f.write(d)
        bad.append(dict(why=why, cmd=cmd[1:], stderr=e.decode(errors="replace")[:300]))
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
order = sorted(answers.items(), key=lambda x: -x[1])
short = dict(order[:40])
short["all others"] = sum(n for _, n in order[40:])
good = sum(n for k, n in answers.items() if k.endswith(": ok"))
with open(OUT, "w") as f:
    json.dump(dict(seed=SEED, minutes=MINUTES, runs=count, finished_with_a_file=good, bad=bad, highest_memory_mb=round(peak, 1), slowest_s=round(slowest, 3), answers=short), f, indent=0)
subprocess.run(["rm", "-r", T])
print(count, "runs,", good, "with a file,", len(bad), "bad, highest memory", round(peak, 1), "MB, slowest", round(slowest, 3), "s", bad[:5])
