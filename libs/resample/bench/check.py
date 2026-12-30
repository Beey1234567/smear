"""Whole-program checks: check.py BBRESAMPLE

1. The same sound as a WAV file and as raw samples from a pipe gives the same samples, for 1 to 4 threads.
2. Length: the number of output frames follows from the rates, and ffmpeg reads the same number.
3. Mixing: with one channel at a time, the gains are those of ffmpeg for 16 bit, for every pair of 1 to 8 channels, except
   from 4, 5, 6 and 8 channels to 7: ffmpeg brings the two surround channels to the single one at the back of 6.1,
   bbresample keeps left and right apart at the sides."""
import json, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from quality import read, write

BB = os.path.abspath(sys.argv[1])
SIZE = dict(s16=2, s24=3, f32=4)
LAYOUT = {1: "mono", 2: "stereo", 3: "3.0", 4: "quad", 5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1"}
RATES = [8000, 11025, 16000, 22050, 32000, 44100, 48000, 88200, 96000, 176400, 192000]


def sh(cmd, **k):
    return subprocess.run(cmd, check=True, capture_output=True, **k).stdout


def one(n):
    """Random conversion number n; returns how many comparisons it took."""
    rnd, rng = random.Random(n), np.random.default_rng(n)
    a, b = (rnd.choice(RATES) if rnd.random() < 0.8 else rnd.randrange(8000, 192001) for _ in range(2))
    ci, co, kind, to = rnd.randrange(1, 9), rnd.randrange(1, 9), rnd.choice(list(SIZE)), rnd.choice(["s16", "s24", "s32", "f32"])
    frames = rnd.choice([1, 100, 5000, 200000, 700001])
    opt = ["--rate", str(b), "--channels", str(co), "--format", to] + (["--dither"] if n % 3 == 0 else [])
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        write(f"{d}/i.wav", rng.uniform(-0.9, 0.9, (frames, ci)), kind, a)
        got = json.loads(sh([BB, *opt, f"{d}/i.wav", "-o", f"{d}/0.wav"]))
        want = -(-frames * b // a)
        assert got["frames"] == want, (a, b, frames, got)
        s = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels,duration_ts", "-of", "json", f"{d}/0.wav"]))["streams"][0]
        assert (int(s["sample_rate"]), s["channels"], s["duration_ts"]) == (b, co, want), s
        size = want * co * dict(SIZE, s32=4)[to]
        body = lambda p: (lambda z: z[z.index(b"data") + 8:][:size])(open(p, "rb").read())
        first, raw = body(f"{d}/0.wav"), open(f"{d}/i.wav", "rb").read()[44:]
        assert len(first) == size
        for t in range(1, 5):
            sh([BB, *opt, "--threads", str(t), f"{d}/i.wav", "-o", f"{d}/1.wav"])
            sh([BB, "--in-rate", str(a), "--in-channels", str(ci), "--in-format", kind, *opt, "--threads", str(t), "-", "-o", f"{d}/2.wav"], input=raw)
            assert body(f"{d}/1.wav") == first and body(f"{d}/2.wav") == first, (a, b, ci, co, kind, to, frames, t)
    return 8


with ThreadPoolExecutor(3) as pool:
    runs = sum(pool.map(one, range(150)))
print(f"150 random conversions: file, pipe and 1 to 4 threads give the same samples ({runs} comparisons), lengths right")
with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
    worst = 0
    for ci in range(1, 9):
        x = np.zeros((ci * 4800, ci))
        for c in range(ci):
            x[c * 4800:(c + 1) * 4800, c] = 0.5
        raw = np.round(x * 32768).astype("<i2").tobytes()
        for co in range(1, 9):
            y = np.frombuffer(sh(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", "48000", "-ch_layout", LAYOUT[ci], "-i", "-", "-af", f"aresample=48000:ochl={LAYOUT[co]}",
                                  "-f", "s16le", "-"], input=raw), "<i2").reshape(-1, co) / 32768
            sh([BB, "--in-rate", "48000", "--in-channels", str(ci), "--in-format", "s16", "--channels", str(co), "-", "-o", f"{d}/m.wav"], input=raw)
            z, _ = read(f"{d}/m.wav")
            at = np.arange(ci) * 4800 + 2400
            e = np.abs(y[at] - z[at]).max() * 2
            if co == 7 and ci in (4, 5, 6, 8):
                continue
            if e > 0.0002:
                print(f"  {ci} to {co} channels differs from ffmpeg by {e:.4f}\n  ffmpeg {np.round(y[at].T * 2, 3).tolist()}\n  ours   {np.round(z[at].T * 2, 3).tolist()}")
            worst = max(worst, e)
    print(f"mixing: 60 pairs of channel numbers, largest difference of a gain from ffmpeg {worst:.5f}")
