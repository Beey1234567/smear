"""Own test files: own.py BBFLAC FLAC SOUNDS_DIR OUT.json [COUNT]

Makes COUNT (300) sounds of all kinds: 8, 16, 24 and 32 bits, 1 to 8 channels, many rates and lengths, cut out of recordings or
generated to be difficult. For each one:
- `bbflac encode` at a random level gives the same bytes with 1, 2 and 4 threads;
- the file passes `flac -t` without a message, and flac, ffmpeg and bbflac decode it to exactly the samples that went in;
- a file made by flac or ffmpeg with random settings from the same sound is decoded by bbflac to the same samples."""
import glob, hashlib, json, os, random, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

BB, FLAC, SND, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3], sys.argv[4]
COUNT = int(sys.argv[5]) if len(sys.argv) > 5 else 300
RATES = [1, 800, 8000, 11025, 16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000, 176400, 192000, 35467, 134560, 384000, 655350, 768000, 1048575]
LENGTHS = [0, 1, 2, 7, 8, 9, 15, 16, 17, 33, 100, 192, 576, 4095, 4096, 4097, 8192, 65535, 65536, 65537, 100000, 131072, 262145, 700001]
KINDS = ["recording"] * 6 + ["silence", "constant", "noise", "quiet noise", "sine", "square", "extremes", "impulses", "wasted", "one side", "same sides", "opposite sides", "steps", "ramp"]
RECORDINGS = sorted(glob.glob(f"{SND}/*.wav"))
MASK = {1: 4, 2: 3, 3: 7, 4: 0x33, 5: 0x37, 6: 0x3F, 7: 0x70F, 8: 0x63F}


def recording(rnd, n, ch, bits):
    p = rnd.choice(RECORDINGS)
    size, k = os.path.getsize(p), 3 if "orchestra" in p or "harpsichord" in p else 2
    out = []
    with open(p, "rb") as f:
        for _ in range(ch):
            f.seek(80 + 6 * rnd.randrange(0, max(1, (size - 200 - 2 * n * k) // 6)))
            b = np.frombuffer(f.read(2 * n * k), "u1")
            b = np.concatenate([b, np.zeros(2 * n * k - len(b), "u1")]).reshape(-1, k)[::2]
            v = sum(b[:, j].astype("i8") << (8 * j) for j in range(k))
            v = np.where(v >= 1 << (8 * k - 1), v - (1 << 8 * k), v)
            out.append(v << (bits - 8 * k) if bits >= 8 * k else v >> (8 * k - bits))
    if ch == 2 and rnd.random() < 0.7:
        out[1] = (out[0] + out[1] // 4) * 3 // 4
    return np.stack(out, 1) if n else np.zeros((0, ch), "i8")


def sound(kind, rnd, rng, n, ch, bits):
    top, low = (1 << (bits - 1)) - 1, -(1 << (bits - 1))
    t = np.arange(n)[:, None]
    if kind == "recording": x = recording(rnd, n, ch, bits)
    elif kind == "silence": x = np.zeros((n, ch), "i8")
    elif kind == "constant": x = np.zeros((n, ch), "i8") + rng.integers(low, top + 1, ch)
    elif kind == "noise": x = rng.integers(low, top + 1, (n, ch))
    elif kind == "quiet noise": x = rng.integers(-3, 4, (n, ch))
    elif kind == "sine": x = np.round(np.sin(t * rng.uniform(0.001, 3, ch)) * top * rnd.random()).astype("i8")
    elif kind == "square": x = np.where((t // rnd.randrange(1, 200)) % 2 == 0, top, low) + np.zeros((1, ch), "i8")
    elif kind == "extremes": x = rng.choice([low, top, 0, -1, low + 1], (n, ch))
    elif kind == "impulses": x = np.where(rng.random((n, ch)) < 0.001, rng.choice([low, top], (n, ch)), 0)
    elif kind == "wasted": x = (recording(rnd, n, ch, bits) >> rnd.randrange(1, bits - 1))
    elif kind == "one side": x = recording(rnd, n, ch, bits) * (np.arange(ch) == 0)
    elif kind == "same sides": x = np.repeat(recording(rnd, n, 1, bits), ch, 1)
    elif kind == "opposite sides": x = np.repeat(recording(rnd, n, 1, bits), ch, 1) * np.where(np.arange(ch) % 2, -1, 1)
    elif kind == "steps": x = np.repeat(rng.integers(low, top + 1, (n // 1000 + 1, ch)), 1000, 0)[:n]
    else: x = (t * rnd.randrange(1, 9) + low) % (top + 1) + np.zeros((1, ch), "i8")
    if kind == "wasted": x = x << rnd.randrange(1, bits - 1)
    x = np.asarray(x, "i8")
    return np.where(x > top, top, np.where(x < low, low, x))


def pack(x, bits):
    if bits == 8: return (x + 128).astype("u1").tobytes()
    if bits == 24: return x.astype("<i4").reshape(-1, 1).view("u1")[:, :3].tobytes()
    return x.astype(f"<i{bits // 8}").tobytes()


def write(path, x, bits, rate):
    d, ch, by = pack(x, bits), x.shape[1], bits // 8
    if ch > 2 or bits > 16:
        fmt = struct.pack("<HHIIHHHHIH", 0xFFFE, ch, rate, rate * ch * by & 0xFFFFFFFF, ch * by, bits, 22, bits, MASK[ch], 1) + bytes.fromhex("000000001000800000aa00389b71")
    else:
        fmt = struct.pack("<HHIIHH", 1, ch, rate, rate * ch * by, ch * by, bits)
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(d) + len(d) % 2) + b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(d)) + d + b"\0" * (len(d) % 2))
    return d


def samples(path):
    """The bytes of the data chunk of a WAV file."""
    b, at = open(path, "rb").read(), 12
    while b[at:at + 4] != b"data":
        at += 8 + struct.unpack("<I", b[at + 4:at + 8])[0]
        at += at % 2
    return b[at + 8:at + 8 + struct.unpack("<I", b[at + 4:at + 8])[0]]


def seek_points(path):
    """Whether every seek point leads to a frame with the right number. Returns how many there are, or None."""
    b, at, points = open(path, "rb").read(), 4, []
    while True:
        kind, size = b[at], int.from_bytes(b[at + 1:at + 4], "big")
        if kind & 127 == 3: points = [struct.unpack(">QQH", b[k:k + 18]) for k in range(at + 4, at + 4 + size, 18)]
        at += 4 + size
        if kind & 128: break
    for sample, place, n in points:
        h = b[at + place:at + place + 12]
        if h[:2] != b"\xff\xf8": return None
        v = h[4]
        if v >= 128:
            more = 8 - (v ^ 255).bit_length()
            v &= (1 << 7 - more) - 1
            for x in h[5:4 + more]: v = v << 6 | x & 63
        if v * 4096 != sample or n > 4096: return None
    return len(points)


def run(*c):
    p = subprocess.run(c, capture_output=True)
    return p.returncode, p.stderr.decode(errors="replace").strip()


def ffmpeg(path, bits):
    kind = "u8" if bits == 8 else f"s{bits}le"
    return subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", kind, "-c:a", f"pcm_{kind}", "-"], capture_output=True).stdout


def one(k):
    rnd, rng = random.Random(k), np.random.default_rng(k)
    bits, ch = rnd.choice([8, 16, 16, 16, 24, 24, 32]), rnd.choice([1, 1, 2, 2, 2, 2, 3, 4, 5, 6, 7, 8])
    kind, rate, level = rnd.choice(KINDS), rnd.choice(RATES), rnd.randrange(9)
    n = rnd.choice(LENGTHS) if k % 3 else rnd.randrange(1, 400000)
    r = dict(k=k, kind=kind, bits=bits, channels=ch, rate=rate, samples=n, level=level, bad=[])
    x = sound(kind, rnd, rng, n, ch, bits)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        want = write(f"{d}/a.wav", x, bits, rate)
        sums = set()
        for t in "1", "2", "4":
            c, s = run(BB, "encode", f"{d}/a.wav", "--level", str(level), "--threads", t, "-o", f"{d}/{t}.flac")
            if c or s: r["bad"].append(f"encode: {s}")
            else: sums.add(hashlib.md5(open(f"{d}/{t}.flac", "rb").read()).hexdigest())
        if len(sums) != 1: r["bad"].append("threads")
        if r["bad"]: return r
        r["size"], r["raw"] = os.path.getsize(f"{d}/4.flac"), len(want)
        r["points"] = seek_points(f"{d}/4.flac")
        if r["points"] is None: r["bad"].append("seek table")
        c, s = run(FLAC, "-t", "-s", f"{d}/4.flac")
        # A length of 0 means "not known" in FLAC, and flac says so.
        if c or s and not (n == 0 and "cannot check total number of samples" in s): r["bad"].append(f"flac -t: {s[-200:]}")
        c, s = run(FLAC, "-d", "-s", "-f", "-o", f"{d}/f.wav", f"{d}/4.flac")
        if c or samples(f"{d}/f.wav") != want: r["bad"].append("flac -d")
        # ffmpeg does not open files with such rates or without sound.
        if n and rate <= 655350:
            if ffmpeg(f"{d}/4.flac", bits) != want: r["bad"].append("ffmpeg")
        for t in "1", "4":
            c, s = run(BB, "decode", f"{d}/4.flac", "--threads", t, "-o", f"{d}/b.wav")
            if c or s or samples(f"{d}/b.wav") != want: r["bad"].append(f"decode: {s}")
        # The other way: files of other programs.
        if n == 0: return r
        if rnd.random() < 0.7 or bits in (8, 32) or rate > 655350:
            o = [f"-{rnd.randrange(9)}", "-j", str(rnd.randrange(1, 5))]
            if rnd.random() < 0.5: o += ["--lax", "-b", str(rnd.choice([16, 17, 100, 192, 576, 1000, 4608, 16384, 65535])), "-r", str(rnd.choice([0, 3, 8, 15]))]
            if rnd.random() < 0.3 and "-b" not in o: o += ["--lax", "-l", str(rnd.choice([1, 2, 13, 20, 32]))]
            if rnd.random() < 0.2: o += ["-q", str(rnd.choice([5, 8, 15]))]
            cmd = [FLAC, "-s", "-f", "--lax", *o, "-o", f"{d}/o.flac", f"{d}/a.wav"]
        else:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", f"{d}/a.wav", "-compression_level", str(rnd.randrange(13)), "-strict", "-2"]
            if rnd.random() < 0.3: cmd += ["-frame_size", str(rnd.choice([16, 100, 1152, 9999, 65535]))]
            cmd += [f"{d}/o.flac"]
        c, s = run(*cmd)
        r["other"] = " ".join(os.path.basename(w) for w in cmd)
        if c:
            r["other_refused"] = s[-200:]
            return r
        c, s = run(BB, "decode", f"{d}/o.flac", "-o", f"{d}/o.wav")
        if c or samples(f"{d}/o.wav") != want: r["bad"].append(f"decode of another: {s}")
    return r


with ThreadPoolExecutor(4) as ex:
    rows = list(ex.map(one, range(COUNT)))
json.dump(rows, open(OUT, "w"), indent=0)
for r in rows:
    if r["bad"]: print(r)
print(len(rows), "sounds,", sum(not r["bad"] for r in rows), "equal everywhere;", sum("other" in r and "other_refused" not in r for r in rows), "files of other programs decoded,", sum(r.get("points") or 0 for r in rows), "seek points right,", sum("other_refused" in r for r in rows), "not made by the other program")
