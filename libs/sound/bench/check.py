"""Whole-program checks: check.py BBSOUND [PART] [CASES] [FOLDER]

ffmpeg     every command, all formats, 1 to 8 channels, against ffmpeg: at most one step of 16 bit, lengths exact
exact      the same against the formulas in 64 bit (numpy): lengths and places exact, at most one step of the format
ride       limiter and ducking against their definition, worked out here in another way
threads    random commands: the same bytes for 1 to 4 threads, and from a pipe
All sounds come from fixed seeds, or are random pieces of the recordings in FOLDER."""
import json, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.ndimage import minimum_filter1d

BB = os.path.abspath(sys.argv[1])
PARTS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["ffmpeg", "exact", "ride", "threads"]
CASES = int(sys.argv[3]) if len(sys.argv) > 3 else 100
SIZE = dict(s16=2, s24=3, s32=4, f32=4)
LAYOUT = {1: "mono", 2: "stereo", 3: "3.0", 4: "quad", 5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1"}
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
CURVE = dict(linear="tri", power="qsin", smooth="hsin", square="qua")
SHAPE = dict(linear=lambda x: x, power=lambda x: np.sin(x * np.pi / 2), smooth=lambda x: (1 - np.cos(x * np.pi)) / 2, square=lambda x: x * x)
GAINS = {1: lambda x, ch: np.repeat(x, ch, 1) * (np.sqrt(0.5) if ch == 2 else 1)}


def run(cmd, **k):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, **k)
    if p.returncode:
        raise SystemExit(f"{' '.join(str(c) for c in cmd)}\n{p.stderr.decode()[-600:]}")
    return p.stdout


def to_bytes(x, kind):
    if kind == "f32":
        return x.astype("<f4").tobytes()
    full = 2.0 ** (SIZE[kind] * 8 - 1)
    v = np.clip(np.floor(x * full + 0.5), -full, full - 1).astype("<i4")
    return v.astype("<i2").tobytes() if kind == "s16" else v.tobytes() if kind == "s32" else v.reshape(-1).view("u1").reshape(-1, 4)[:, :3].tobytes()


def to_numbers(b, kind, ch):
    if kind == "f32":
        v = np.frombuffer(b, "<f4").astype("f8")
    elif kind == "s16":
        v = np.frombuffer(b, "<i2") / 2.0 ** 15
    elif kind == "s32":
        v = np.frombuffer(b, "<i4") / 2.0 ** 31
    else:
        q = np.zeros((len(b) // 3, 4), "u1")
        q[:, 1:] = np.frombuffer(b, "u1").reshape(-1, 3)
        v = (q.reshape(-1).view("<i4") >> 8) / 2.0 ** 23
    return v.reshape(-1, ch)


def write(path, x, kind, rate):
    """Writes the sound and returns it as the file holds it."""
    ch, b = x.shape[1], to_bytes(x, kind)
    f = np.array([3 if kind == "f32" else 1, ch], "<u2").tobytes() + np.array([rate, rate * ch * SIZE[kind]], "<u4").tobytes() + np.array([ch * SIZE[kind], 8 * SIZE[kind]], "<u2").tobytes()
    with open(path, "wb") as o:
        o.write(b"RIFF" + np.array([36 + len(b)], "<u4").tobytes() + b"WAVEfmt " + np.array([16], "<u4").tobytes() + f + b"data" + np.array([len(b)], "<u4").tobytes() + b)
    return to_numbers(b, kind, ch)


def body(path, frames, ch, kind):
    b = open(path, "rb").read()
    at = b.index(b"data") + 8
    n = frames * ch * SIZE[kind]
    assert len(b) - at in (n, n + n % 2), (len(b) - at, n)
    return b[at:at + n]


def recordings(folder):
    """A minute from the middle of each, as numbers."""
    out = []
    for name in sorted(os.listdir(folder)):
        p = os.path.join(folder, name)
        long = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]))
        b = run(FF + ["-ss", max(0, long / 2 - 30), "-t", 60, "-i", p, "-map", "0:a:0", "-ac", 2, "-c:a", "pcm_f32le", "-f", "f32le", "-"])
        out.append(np.frombuffer(b, "<f4").reshape(-1, 2).astype("f8"))
    return out


REAL = recordings(sys.argv[4]) if len(sys.argv) > 4 else []


def sound(rng, n, ch, top):
    """Noise that swells, with pauses of real silence and of faint hiss, or a piece of a recording."""
    if REAL:
        r = REAL[rng.integers(len(REAL))]
        a = int(rng.integers(0, len(r) - n))
        x = np.stack([r[a:a + n, c % 2] / (1 + c // 2) for c in range(ch)], 1)
        return x * min(top / max(np.abs(x).max(), 1e-9), 1.0)
    x = rng.uniform(-1, 1, (n, ch)) * np.interp(np.arange(n), np.linspace(0, n, 12), rng.uniform(0.1, 1, 12))[:, None]
    for _ in range(rng.integers(1, 5)):
        a = int(rng.integers(0, n))
        x[a:a + int(rng.integers(1, n // 3 + 2))] *= rng.choice([0, 0.0004, 0.001])
    x[:int(rng.integers(0, n // 10 + 1))] *= 0.0005
    x[n - int(rng.integers(0, n // 10 + 1)):] *= 0.0005
    return x * top


def bb(args, out):
    p = subprocess.run([BB, *[str(a) for a in args], "-o", out], capture_output=True)
    if p.returncode:
        raise SystemExit(f"{args}: {p.stderr.decode()}")
    return json.loads(p.stdout)


def silence(x, level, least, keep, inside):
    """The kept stretches, frame by frame as the help text says it."""
    loud = np.flatnonzero((np.abs(x) > level).any(1))
    a, b = max(0, loud[0] - keep), min(len(x), loud[-1] + 1 + keep)
    out = []
    if inside:
        for i in np.flatnonzero(np.diff(loud) - 1 >= least):
            n = loud[i + 1] - loud[i] - 1
            if n > keep:
                out.append((a, loud[i] + 1 + (keep + 1) // 2))
                a = loud[i + 1] - keep // 2
    return out + [(a, b)]


def fades(n, a, b, curve):
    g, k = np.ones(n), np.arange(n)
    if a:
        g[:a] *= SHAPE[curve](k[:a] / a)
    if b:
        g[n - b:] *= SHAPE[curve]((n - k[n - b:]) / b)
    return g[:, None]


def case(seed):
    """A random job: the arguments, the exact result, ffmpeg's arguments, and what it is made of."""
    rnd, rng = random.Random(seed), np.random.default_rng(seed)
    job = ["volume", "mix", "fade", "cut", "trim", "join"][seed % 6]
    kind, ch, rate = rnd.choice(list(SIZE)), rnd.randrange(1, 9), rnd.choice([8000, 22050, 44100, 48000, 96000])
    n = rnd.choice([700, 30000, 100001, 200000])
    d = tempfile.mkdtemp(dir=TMP)
    x = write(f"{d}/a.wav", sound(rng, n, ch, 0.45), kind, rate)
    sec = lambda k: f"{k / rate:.9f}"
    if job == "volume":
        db = rnd.choice([-6, -20.5, 0, 3, 5.9])
        # Raw f64 output of ffmpeg would hide nothing: its result is written in the same format as ours.
        return d, job, kind, ch, rate, ["volume", f"{d}/a.wav", "--gain", db], x * 10 ** (db / 20), ["-i", f"{d}/a.wav", "-af", f"volume={db}dB:precision=double"], n
    if job == "mix":
        m = rnd.randrange(2, 4)
        args, ff, graph, parts = ["mix"], [], "", []
        for i in range(m):
            k = rnd.choice(list(SIZE)) if i else kind
            y = write(f"{d}/{i}.wav", sound(rng, rnd.randrange(500, n + 1), ch, 0.3), k, rate)
            db, at = rnd.choice([0, -3, -10.25]), rnd.choice([0, 0, rnd.randrange(0, n)])
            args.append(f"{d}/{i}.wav:{db}:{sec(at)}")
            parts.append((y * 10 ** (db / 20), at))
            ff += ["-i", f"{d}/{i}.wav"]
            graph += f"[{i}]aformat=sample_fmts=dblp,volume={db}dB:precision=double,adelay={at}S:all=1[v{i}];"
        want = np.zeros((max(len(y) + at for y, at in parts), ch))
        for y, at in parts:
            want[at:at + len(y)] += y
        return d, job, kind, ch, rate, args, want, ff + ["-filter_complex", graph + "".join(f"[v{i}]" for i in range(m)) + f"amix=inputs={m}:normalize=0"], len(want)
    if job == "fade":
        a, b, c = rnd.randrange(0, n // 2), rnd.randrange(1, n // 2), rnd.choice(list(CURVE))
        af = f"afade=t=out:ss={n - b}:ns={b}:curve={CURVE[c]}" + (f",afade=t=in:ss=0:ns={a}:curve={CURVE[c]}" if a else "")
        return d, job, kind, ch, rate, ["fade", f"{d}/a.wav", "--in", sec(a), "--out", sec(b), "--curve", c], x * fades(n, a, b, c), ["-i", f"{d}/a.wav", "-af", f"aformat=sample_fmts=dblp,{af}"], n
    if job == "cut":
        a = rnd.randrange(0, n - 1)
        b = rnd.randrange(a + 1, n + 1)
        return d, job, kind, ch, rate, ["cut", f"{d}/a.wav", "--from", sec(a), "--to", sec(b)], x[a:b], ["-i", f"{d}/a.wav", "-af", f"atrim=start_sample={a}:end_sample={b}"], b - a
    if job == "trim":
        inside, db = rnd.random() < 0.5, rnd.choice([-50, -40, -61.5])
        keep, least = rnd.choice([0, 0, 7, rate // 10]), rnd.choice([rate // 100, rate // 10, rate // 2])
        if not (np.abs(x) > 10 ** (db / 20)).any():
            x = write(f"{d}/a.wav", np.concatenate([x[1:], np.full((1, ch), 0.5)]), kind, rate)
        s = silence(x, 10 ** (db / 20), least, keep, inside)
        want = np.concatenate([x[a:b] for a, b in s])
        # ffmpeg by the same rule at both ends; inside it has other rules for what stays.
        one = f"silenceremove=start_periods=1:start_threshold={10 ** (db / 20):.17g}:detection=peak:start_silence={keep / rate:.9f}"
        ff = None if inside or keep else ["-i", f"{d}/a.wav", "-af", f"{one},areverse,{one},areverse"]
        return d, job, kind, ch, rate, ["trim", f"{d}/a.wav", "--silence", db, "--keep", sec(keep)] + (["--inside", "--min", sec(least)] if inside else []), want, ff, len(want)
    m, c = rnd.randrange(2, 4), rnd.choice(["linear", "smooth", "power"])
    f = rnd.choice([0, rnd.randrange(1, 200)])
    args, ff, want, graph = ["join"], [], None, ""
    for i in range(m):
        y = write(f"{d}/{i}.wav", sound(rng, rnd.randrange(500, n + 1), ch, 0.45), kind, rate)
        args.append(f"{d}/{i}.wav")
        ff += ["-i", f"{d}/{i}.wav"]
        # ffmpeg's acrossfade lets the two gains add up to 1 - 1/n; afade, adelay and amix give the exact sum.
        at = 0 if want is None else len(want) - f
        graph += f"[{i}]aformat=sample_fmts=dblp" + (f",afade=t=in:ss=0:ns={f}:curve={CURVE[c]}" if i and f else "")
        graph += (f",afade=t=out:ss={len(y) - f}:ns={f}:curve={CURVE[c]}" if i + 1 < m and f else "") + f",adelay={at}S:all=1[v{i}];"
        y = y * fades(len(y), f if i else 0, f if i + 1 < m else 0, c)
        if want is None:
            want = y
        else:
            want = np.concatenate([want[:len(want) - f], want[len(want) - f:] + y[:f], y[f:]])
    if f:
        args += ["--crossfade", sec(f), "--curve", c]
        graph += "".join(f"[v{i}]" for i in range(m)) + f"amix=inputs={m}:normalize=0"
    else:
        graph = "".join(f"[{i}]" for i in range(m)) + f"concat=n={m}:v=0:a=1"
    return d, job, kind, ch, rate, args, want, ff + ["-filter_complex", graph], len(want)


CODEC = dict(s16="s16le", s24="s24le", s32="s32le", f32="f32le")


def one(seed):
    d, job, kind, ch, rate, args, want, ff, n = case(seed)
    got = bb(args, f"{d}/o.wav")
    assert (got["rate"], got["channels"], got["format"], got["frames"]) == (rate, ch, kind, len(want)), (args, got, len(want))
    assert got["limited_db"] == 0 and got["clipped"] == 0, (args, got)
    y = to_numbers(body(f"{d}/o.wav", len(want), ch, kind), kind, ch)
    own = 2.0 ** 23 if kind == "f32" else 2.0 ** (SIZE[kind] * 8 - 1)
    exact = np.abs(y - to_numbers(to_bytes(want, kind), kind, ch)).max() * own
    theirs = None
    if ff and "ffmpeg" in PARTS:
        z = to_numbers(run(FF + ff + ["-c:a", "pcm_" + CODEC[kind], "-f", CODEC[kind], "-"]), kind, ch)
        assert len(z) == len(y), f"length: {args}: ffmpeg {len(z)}, ours {len(y)}"
        theirs = np.abs(y - z).max() * 32768
    run(["rm", "-r", d])
    return job, kind, exact, theirs


def same(seed):
    d, job, kind, ch, rate, args, want, _, n = case(seed + 5000)
    rnd = random.Random(seed)
    if job == "mix" and rnd.random() < 0.6:
        args = [a.replace(":0:", ":9:").replace(":-3:", ":15:") if isinstance(a, str) else a for a in args]
        if rnd.random() < 0.5:
            args += ["--duck", "15", "--duck-level", "-30"]
    if job == "volume":
        args[-1] = rnd.choice([-6, 12, 30])
    if rnd.random() < 0.3:
        args += ["--format", rnd.choice(list(SIZE))]
    f = open
    bb(args + ["--threads", 1], f"{d}/t1.wav")
    first = f(f"{d}/t1.wav", "rb").read()
    for t in (2, 3, 4):
        bb(args + ["--threads", t], f"{d}/t2.wav")
        assert f(f"{d}/t2.wav", "rb").read() == first, (args, t)
    name = next(a for a in args[1:] if isinstance(a, str) and a.startswith(d)).split(".wav")[0] + ".wav"
    p = [str(a).replace(name, "-") for a in args]
    if sum(a.startswith("-:") or a == "-" for a in p) == 1:
        raw = f(name, "rb").read()[44:]
        run([BB, *p, "--in-rate", rate, "--in-channels", ch, "--in-format", kind if name.endswith(("a.wav", "0.wav")) else "s16", "-o", f"{d}/t3.wav"], input=raw)
        assert f(f"{d}/t3.wav", "rb").read() == first, (p, "pipe")
        assert not [x for x in os.listdir(d) if "raw" in x]
    run(["rm", "-r", d])
    return 1


def curve(need, ahead, hold, rise):
    """The gain curve by its definition: lowest around, straight rise, mean."""
    n = len(need)
    p = np.concatenate([np.ones(hold), need, np.ones(ahead)])
    low = np.array([p[i:i + hold + ahead + 1].min() for i in range(n)]) if n < 3000 else minimum_filter1d(p, hold + ahead + 1, origin=0, mode="nearest")[(hold + ahead + 1) // 2:][:n]
    k = np.arange(n)
    # The straight rise: lowest of low[j] + (i - j) / rise.
    up = np.minimum(1, np.minimum.accumulate(low - k / rise) + k / rise)
    s = np.concatenate([np.full(ahead + 1, up[0]), up]).cumsum()
    return (s[ahead + 1:] - s[:-ahead - 1]) / (ahead + 1)


def ride(seed):
    rnd, rng = random.Random(seed), np.random.default_rng(seed)
    kind, ch, rate = rnd.choice(["s16", "s24", "s32"]), rnd.choice([1, 2, 6]), rnd.choice([8000, 44100, 48000])
    d = tempfile.mkdtemp(dir=TMP)
    n = rnd.choice([3000, 100000, 400000])
    x = sound(rng, n, ch, 0.35)
    for _ in range(rnd.randrange(1, 9)):
        a = rnd.choice([0, n - 1, rnd.randrange(n)])
        x[a:a + rnd.choice([1, 40, 3000])] *= 2.5
    x = write(f"{d}/a.wav", x, kind, rate)
    if seed % 2:
        db = rnd.choice([1.5, 6, 14])
        got = bb(["volume", f"{d}/a.wav", "--gain", db], f"{d}/o.wav")
        v = x * 10 ** (db / 20)
        g = curve(1 / np.maximum(1, np.abs(v).max(1)), rate // 200, rate // 100, rate // 2)
        want = v * g[:, None]
        assert abs(got["limited_db"] + 20 * np.log10(g.min())) < 0.02, (got, g.min())
        assert np.abs(want).max() <= 1 + 1e-9  # the running sum above is not exact
    else:
        z = write(f"{d}/b.wav", sound(rng, n + 5000, ch, 0.3), kind, rate)
        at = rnd.randrange(0, n)
        got = bb(["mix", f"{d}/a.wav:-3:{at / rate:.9f}", f"{d}/b.wav", "--duck", 12, "--duck-level", -20, "--format", "f32"], f"{d}/o.wav")
        total = max(n + at, n + 5000)
        v = np.zeros((total, ch))
        v[at:at + n] = x * 10 ** (-3 / 20)
        loud = (np.abs(v) > 0.1).any(1)
        cells = np.concatenate([loud, np.zeros(-total % 64 + 64 * 200, bool)]).reshape(-1, 64).any(1)
        c = curve(np.where(cells, 10 ** (-12 / 20), 1.0), rate // 20 // 64, rate * 2 // 5 // 64, rate // 64)
        g = np.interp(np.arange(total) / 64, np.arange(len(c)), c)[:, None]
        v[:n + 5000] += z * g[:n + 5000]
        want, kind = v, "f32"
    y = to_numbers(body(f"{d}/o.wav", len(want), ch, kind), kind, ch)
    e = np.abs(y - np.clip(want, -1, 1) if kind != "f32" else y - want).max() * 32768
    assert e <= 1, (seed, kind, e, got)
    run(["rm", "-r", d])
    return e


with tempfile.TemporaryDirectory(dir="/dev/shm") as TMP, ThreadPoolExecutor(4) as pool:
    if "ffmpeg" in PARTS or "exact" in PARTS:
        rows = list(pool.map(one, range(CASES)))
        for job in ["volume", "mix", "fade", "cut", "trim", "join"]:
            for kind in SIZE:
                r = [x for x in rows if x[0] == job and x[1] == kind]
                t = [x[3] for x in r if x[3] is not None]
                if r:
                    print(f"{job:7s}{kind}  {len(r):4d} cases: at most {max(x[2] for x in r):.2f} steps of its own format from exact; "
                          f"{len(t):3d} against ffmpeg, at most {max(t, default=0):.4f} steps of 16 bit" + ("   TOO MUCH" if max(t, default=0) > 1 else ""))
    if "ride" in PARTS:
        e = list(pool.map(ride, range(CASES)))
        print(f"limiter and ducking: {len(e)} cases, at most {max(e):.4f} steps of 16 bit from the definition")
    if "threads" in PARTS:
        print(f"threads: {sum(pool.map(same, range(CASES)))} random commands give the same file with 1, 2, 3 and 4 threads, and from a pipe")
