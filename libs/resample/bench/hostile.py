"""Damaged WAV files: hostile.py BBRESAMPLE MINUTES OUT.json [SEED]

Bytes and whole numbers in the first part of small files are changed at random, or the file is cut, and the options are
drawn at random. bbresample must answer with exit code 0 or 1 within 5 s, use at most 256 MB, leave no output file after an
error, and write a file of the right length otherwise. Every fifth run gets the bytes as raw samples from a pipe."""
import json, os, random, resource, struct, subprocess, sys, tempfile, time

BB, MINUTES, OUT = os.path.abspath(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
SEED = int(sys.argv[4]) if len(sys.argv) > 4 else 1
T = tempfile.mkdtemp(dir="/dev/shm")
rnd = random.Random(SEED)
ODD = [0, 1, 2, 3, 7, 8, 9, 0x7F, 0x80, 0xFF, 0xFFFE, 0xFFFF, 7999, 8000, 192000, 192001, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF, 1 << 32, 1 << 40, 1 << 63,
       (1 << 64) - 1]
RATES = [8000, 8001, 11025, 16000, 22050, 44100, 44101, 48000, 96000, 191999, 192000]
KINDS = ["s16", "s24", "s32", "f32"]
SIZE = dict(s16=2, s24=3, s32=4, f32=4)


def chunk(n, d):
    return n + struct.pack("<I", len(d)) + d + b"\0" * (len(d) % 2)


def base():
    ch, bits, tag = rnd.choice([1, 2, 6, 8]), rnd.choice([16, 24, 32]), 1
    if bits == 32 and rnd.random() < 0.5:
        tag = 3
    rate = rnd.choice(RATES)
    f = struct.pack("<HHIIHH", tag, ch, rate, rate * ch * bits // 8, ch * bits // 8, bits)
    if rnd.random() < 0.5:
        f = struct.pack("<H", 0xFFFE) + f[2:] + struct.pack("<HHIH", 22, bits, rnd.choice([0, 3, 0x3F, 0x63F, rnd.getrandbits(32)]), tag) + bytes.fromhex("000000001000800000aa00389b71")
    n = rnd.choice([0, 1, 2, 100, 4000, 9000])
    d = rnd.randbytes(n * ch * bits // 8)
    parts = [chunk(b"fmt ", f)]
    if rnd.random() < 0.5:
        parts.insert(rnd.randrange(2), chunk(rnd.choice([b"LIST", b"bext", b"cue ", b"junk"]), rnd.randbytes(rnd.choice([0, 3, 602, 700]))))
    if rnd.random() < 0.3:
        body = b"".join(parts) + b"data" + struct.pack("<I", 0xFFFFFFFF) + d
        ds = b"ds64" + struct.pack("<IQQQI", 28, len(body) + 40, len(d), n, 0)
        return rnd.choice([b"RF64", b"BW64"]) + b"\xff" * 4 + b"WAVE" + ds + body
    body = b"WAVE" + b"".join(parts) + chunk(b"data", d)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def spoil(b):
    b = bytearray(b)
    for _ in range(rnd.choice([0, 1, 1, 1, 2, 4])):
        if len(b) < 2:
            break
        at = rnd.randrange(min(len(b), 200))
        how = rnd.random()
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


def options():
    o = []
    if rnd.random() < 0.8:
        o += ["--rate", str(rnd.choice(RATES + [rnd.randrange(8000, 192001)]))]
    if rnd.random() < 0.6:
        o += ["--channels", str(rnd.randrange(1, 9))]
    if rnd.random() < 0.5:
        o += ["--format", rnd.choice(KINDS)]
    if rnd.random() < 0.2:
        o += ["--dither"]
    return o


count, bad, answers = 0, [], {}
out, stop = f"{T}/o.wav", time.time() + MINUTES * 60
slowest = 0
while time.time() < stop:
    d = spoil(base())
    pipe = rnd.random() < 0.2
    if os.path.exists(out):
        os.remove(out)
    if pipe:
        cmd = [BB, "--in-rate", str(rnd.choice(RATES)), "--in-channels", str(rnd.randrange(1, 9)), "--in-format", rnd.choice(KINDS)] + options() + ["-", "-o", out]
    else:
        open(f"{T}/i.wav", "wb").write(d)
        cmd = [BB] + options() + [f"{T}/i.wav", "-o", out]
    why, e = None, b""
    t = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE if pipe else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        o, e = p.communicate(d if pipe else None, timeout=5)
        if p.returncode not in (0, 1):
            why = f"exit {p.returncode}"
        elif p.returncode == 0:
            a = json.loads(o)
            want = a["frames"] * a["channels"] * SIZE[a["format"]]
            head = os.path.getsize(out) - want - want % 2
            if not 44 <= head <= 120:
                why = f"output of {os.path.getsize(out)} bytes for {a}"
        elif not e.startswith(b"bbresample: "):
            why = "no message"
        if p.returncode == 1 and os.path.exists(out):
            why = "output left behind"
        k = ("pipe " if pipe else "") + ("ok" if p.returncode == 0 else "".join(c for c in e.decode(errors="replace").strip() if not c.isdigit())[:70])
        answers[k] = answers.get(k, 0) + 1
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        why = "over 5 s"
    slowest = max(slowest, time.time() - t)
    count += 1
    if why:
        name = f"bad{SEED}-{len(bad)}.wav"
        if len(bad) < 20:
            open(os.path.join(os.path.dirname(os.path.abspath(OUT)), name), "wb").write(d)
        bad.append(dict(why=why, cmd=cmd[1:], file=name, stderr=e.decode(errors="replace")[:300]))
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
order = sorted(answers.items(), key=lambda x: -x[1])
short = dict(order[:25])
short["all others"] = sum(n for _, n in order[25:])
json.dump(dict(seed=SEED, minutes=MINUTES, runs=count, bad=bad, highest_memory_mb=round(peak, 1), slowest_s=round(slowest, 3), answers=short), open(OUT, "w"), indent=0)
print(count, "runs,", len(bad), "bad, highest memory", round(peak, 1), "MB, slowest", round(slowest, 3), "s", bad[:5])
