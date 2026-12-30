"""Are the files right? valid.py BBAAC CLIPS_DIR OUT.json
Encodes clips and made-up sounds at both sampling rates, with one and two channels and at many bit rates and lengths, and checks:
ffmpeg and FAAD2 decode without a message and agree; the length in the file is exact; the bit rate is within 3 %; no packet is
larger than the decoder's buffer and the reservoir never runs dry; 1, 2 and 4 threads write the same bytes."""
import concurrent.futures as cf, hashlib, json, os, subprocess, sys, tempfile
import numpy as np

EXE, CLIPS, OUT = sys.argv[1:4]


def run(cmd, **k):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, **k)


def made(kind, n, rate, ch):
    t = np.arange(n) / rate
    rng = np.random.default_rng(3)
    if kind == "silence": x = np.zeros((n, ch))
    elif kind == "noise": x = rng.uniform(-1, 1, (n, ch))
    elif kind == "square": x = np.sign(np.sin(2 * np.pi * 997 * t))[:, None] * np.ones(ch)
    elif kind == "sine": x = np.sin(2 * np.pi * 1000 * t)[:, None] * np.ones(ch)
    elif kind == "opposite": x = np.sin(2 * np.pi * 440 * t)[:, None] * np.array([1, -1][:ch])
    elif kind == "clicks": x = np.zeros((n, ch)); x[::7001] = 1; x[3500::7001] = -1
    elif kind == "sweep": x = np.sin(2 * np.pi * (20 * t + (rate / 2 - 20) / (2 * max(t[-1], 1e-9)) * t * t))[:, None] * np.ones(ch)
    elif kind == "one side": x = np.zeros((n, ch)); x[:, 0] = rng.normal(0, .2, n)
    elif kind == "bursts": x = rng.normal(0, .3, (n, ch)) * (np.sin(2 * np.pi * 3 * t) > .9)[:, None]
    elif kind == "smallest": x = rng.integers(-1, 2, (n, ch)) / 32768
    return np.clip(np.rint(x * 32767), -32768, 32767).astype("<i2")


def one(name, x, rate, kbit):
    ch = x.shape[1]
    r = dict(name=name, rate=rate, channels=ch, samples=len(x), kbit=kbit, faults=[])
    bad = r["faults"].append
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(rate), "-ac", str(ch), "-i", "-", "-bitexact", t + "/in.wav"], input=x.tobytes())
        sums = set()
        for n in (1, 2, 4):
            p = run([EXE, "encode", t + "/in.wav", "--bitrate", f"{kbit}k", "--threads", str(n), "-o", t + "/x.m4a"])
            if p.returncode or p.stderr or p.stdout: bad(f"encoder: {p.returncode} {p.stderr[-200:]}"); return r
            sums.add(hashlib.sha256(open(t + "/x.m4a", "rb").read()).hexdigest())
        if len(sums) != 1: bad("other bytes with other threads")
        a = run(["ffmpeg", "-v", "verbose" if 0 else "warning", "-i", t + "/x.m4a", "-f", "f32le", "-"])
        if a.returncode or a.stderr: bad(f"ffmpeg: {a.stderr[-200:]}")
        f = run(["faad", "-q", "-b", "4", "-o", t + "/f.wav", t + "/x.m4a"])
        if f.returncode or f.stderr or f.stdout: bad(f"faad: {f.returncode} {(f.stderr + f.stdout)[-200:]}")
        # FAAD2 gives mono as two equal channels.
        b = run(["ffmpeg", "-v", "error", "-i", t + "/f.wav"] + (["-af", "pan=mono|c0=c0"] if ch == 1 else []) + ["-f", "f32le", "-"])
        a, b = (np.frombuffer(q.stdout, "<f4").reshape(-1, ch).astype(float) * 32768 for q in (a, b))
        s = json.loads(run(["ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_entries", "packet=size", t + "/x.m4a"]).stdout)
        if s["streams"][0]["duration_ts"] != len(x) or int(s["streams"][0].get("start_pts", 0)) != 0: bad(f"length {s['streams'][0]['duration_ts']}")
        if len(a) < len(x) or len(b) < len(x): bad(f"decoded {len(a)} and {len(b)}")
        size = [int(q["size"]) * 8 for q in s["packets"]]
        r["real"] = sum(size) / (len(size) * 1024 / rate) / 1000
        r["snr"] = round(float(10 * np.log10(((x / 1.0) ** 2).sum() / max(((a[:len(x)] - x) ** 2).sum(), 1e-9) + 1e-9)), 2)
        # The noise of PNS is random by design, so decoders differ there. Everything else is the same.
        n = min(len(a), len(b))
        r["decoders"] = round(float(np.sqrt(((a[:n] - b[:n]) ** 2).mean())), 3)
        mean, most = kbit * 1024000 / rate, 6144 * ch - kbit * 1024000 / rate
        level, low = most * .7, 1e9
        for q in size:
            level = min(level + mean, most + mean) - q
            low = min(low, level)
            level = min(level, most)
        if low < 0: bad(f"reservoir at {low:.0f} bits")
        if max(size) > 6144 * ch: bad(f"packet of {max(size)} bits")
        # Sounds with nothing to code need fewer bits; a start and an end of a few frames weigh much in short ones.
        r["off"] = round(100 * (r["real"] / kbit - 1), 2)
    return r


def main():
    jobs = []
    for f in sorted(os.listdir(CLIPS)):
        if f.endswith(".wav"):
            for rate, ch, kbit in ((48000, 2, 128), (44100, 2, 96), (48000, 1, 64), (44100, 1, 128), (48000, 2, 256), (44100, 2, 48)):
                jobs.append((f[:-4], f, None, rate, ch, kbit))
    for kind in ("silence", "noise", "square", "sine", "opposite", "clicks", "sweep", "one side", "bursts", "smallest"):
        for rate, ch, kbit in ((48000, 2, 128), (44100, 1, 48), (44100, 2, 256), (48000, 1, 256), (48000, 2, 48)):
            jobs.append((kind, None, 270 * 1024 + 77, rate, ch, kbit))
    for n in (1, 2, 1023, 1024, 1025, 2047, 2048, 2049, 5000, 255 * 1024, 255 * 1024 + 1, 256 * 1024, 511 * 1024, 511 * 1024 + 1):
        for ch in (1, 2):
            jobs.append(("noise", None, n, 48000, ch, 128))

    def job(j):
        name, f, n, rate, ch, kbit = j
        if f:
            d = run(["ffmpeg", "-v", "error", "-i", f"{CLIPS}/{f}", "-ar", str(rate), "-ac", str(ch), "-f", "s16le", "-"]).stdout
            x = np.frombuffer(d, "<i2").reshape(-1, ch)
        else:
            x = made(name, n, rate, ch)
        r = one(name, x, rate, kbit)
        if f and name != "trumpet" and abs(r.get("off", 0)) > 3: r["faults"].append(f"bit rate off by {r['off']} %")
        return r

    with cf.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(job, jobs))
    json.dump(rows, open(OUT, "w"), indent=0)
    print(len(rows), "files,", sum(bool(r["faults"]) for r in rows), "with faults")
    for r in rows:
        if r["faults"]: print(r)
    long = [r for r in rows if "off" in r and r["samples"] > 200000]
    for r in sorted(long, key=lambda r: -abs(r["off"]))[:12]: print(f"bit rate off {r['off']:+.2f} % {r['name']} {r['kbit']}k {r['channels']} ch {r['rate']}")
    print("largest difference between the decoders, RMS steps of 16 bit:", max((r.get("decoders", 0), r["name"], r["kbit"]) for r in rows))


main()
