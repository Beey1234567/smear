"""Measures the two vector tables that ETSI TS 102 114 leaves out ("due to its extensive size, this table is not included here"):
the 4096 sets of predictor coefficients (D.10.1) and the 1024 vectors for high subbands (D.10.2): probe.py SPEC.txt WORK_DIR

No table is read from any program. The script writes made-up frames, each with one vector in one subband of otherwise silent sound,
lets ffmpeg decode them as it decodes any file, takes the filter bank of the document apart by least squares and rounds the numbers
to the steps that the document names (1/8192 and 1/16). Writes ../vectors.blood; the largest distance from a whole step is printed."""
import os, random, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bench"))
sys.dont_write_bytecode = True
import write, spec

TEXT, WORK = sys.argv[1], sys.argv[2]
books = write.Books(TEXT)
fir = np.array(spec.tables(TEXT)["usual"])
BAND, STEPS = 9, 32
SCALE7 = spec.tables(TEXT)["scale7"]
GAIN = 1 / (32768 * 2 ** .5)


def response():
    """What 2048 samples of sound a one makes at each of 32 time steps of subband BAND."""
    v = 0.25 * np.cos((2 * BAND + 1) * (2 * np.arange(32) + 1) * np.pi / 128) * GAIN
    one = np.zeros((64, 32))
    for age in range(16):
        s = v - v[::-1] if age % 2 == 0 else -(v + v[::-1])
        one[age] = fir[32 * age:32 * age + 32] * s
    one = one.reshape(-1)
    return np.stack([np.concatenate([np.zeros(32 * t), one])[:2048] for t in range(STEPS)], axis=1)


def frame(vectors=None, predictors=None, scale=100):
    """Five channels with one vector each, or with one impulse and one predictor each."""
    b, n = write.Bits(), 5
    chans = [write.Channel() for _ in range(n)]
    for c in chans:
        c.bands, c.vectors = BAND + 1, BAND if vectors else BAND + 1
    write.header(b, 1, STEPS, 9, 48000, 0, perfect=0, history=0)
    # Predictors work for eight samples only, so that those which grow do not get far.
    parts = [4] if vectors else [1, 1, 1, 1]
    b.put(len(parts) - 1, 4)
    b.put(n - 1, 3)
    write.set_header(b, chans, 0)
    for k, p in enumerate(parts):
        b.put(p - 1, 2)
        b.put(0, 3)
        sides = []
        for i in range(n):
            s = dict(predicted=[False] * (BAND + 1), predictor=[0] * 32, abits=[0] * (BAND + 1), tmode=[0] * 32, scales=[[scale, scale]] * 32)
            if predictors and k == 0:
                s["predicted"][BAND], s["predictor"][BAND], s["abits"][BAND] = True, predictors[i], 16
            sides.append(s)
        write.side(books, b, chans, sides, p)
        if vectors:
            for i in range(n):
                b.put(vectors[i], 10)
        write.samples(books, b, None, chans, sides, p, 0, lambda c, band, part: [2000] + [0] * 7)
    size = max((b.n + 7) // 8, 96)
    size += -size % 4
    b.v += (size - 1) << b.n - 60
    return b.bytes(size)


def decode(frames, name):
    path = f"{WORK}/{name}.dts"
    open(path, "wb").write(b"".join(frames))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-channel_order", "coded", "-i", path, "-f", "f32le", "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64).reshape(-1, 5)


os.makedirs(WORK, exist_ok=True)
back = np.linalg.pinv(response())
quiet = frame(vectors=[0] * 5, scale=0)


def run(numbers, name, **o):
    """Subband samples, 32 for each number; every frame is followed by a silent one, so that the filter runs empty."""
    fs = []
    for i in range(0, len(numbers), 5):
        five = (numbers[i:i + 5] + [0] * 5)[:5]
        fs += [frame(**{o["what"]: five}, scale=o["scale"]), frame(predictors=[0] * 5, scale=0) if o["what"] == "vectors" else quiet]
    x = decode(fs, name)
    assert len(x) == len(fs) * STEPS * 32, (x.shape, len(fs))
    y = back @ x.reshape(-1, 2048, 5).transpose(1, 0, 2).reshape(2048, -1)
    return y.T[:len(numbers)]


v = run(list(range(1024)), "vectors", what="vectors", scale=100)
v = v / SCALE7[100] * 16
print("vectors: largest distance from a whole step", np.abs(v - np.rint(v)).max().round(4), "range", np.rint(v).min(), np.rint(v).max())
vectors = np.rint(v).astype(int)
x = run(list(range(4096)), "predictors", what="predictors", scale=84)
a, off = np.zeros((4096, 4)), 0
for k in range(4):
    # The numbers before are whole, so their rounding does not add up.
    y = (8192 * x[:, k + 1] - sum(a[:, m] * x[:, k - m] for m in range(k))) / x[:, 0]
    a[:, k], off = np.rint(y), max(off, np.abs(y - np.rint(y)).max())
left = 8192 * x[:, 5] - sum(a[:, m] * x[:, 4 - m] for m in range(4))
print("predictors: impulse", x[:, 0].min(), x[:, 0].max(), "largest distance", off.round(4), "range", a.min(), a.max())
print("largest error of the sample behind them, in steps", (np.abs(left) / 8192).max().round(3), "of", np.abs(x[:, 5]).max().round())
predictors = a.astype(int)
print("first entry (the document says that it begins with 9928):", predictors[0])
with open(os.path.join(HERE, "..", "vectors.blood"), "w") as f:
    f.write("""/// The two tables that ETSI TS 102 114 describes in clause D.10 and leaves out because of their size. tools/probe.py measured them by
/// having ffmpeg decode made-up frames; no program's source was read. docs/dts.md says more.
namespace dts

/// 4096 sets of four predictor coefficients, times 8192.
const PREDICT: [i16; 16384] = [
""")
    for i in range(0, 4096, 6):
        f.write("    " + ", ".join(str(t) for t in predictors[i:i + 6].reshape(-1)) + ",\n")
    f.write("]\n\n/// 1024 vectors of 32 samples, times 16.\nconst VECTORS: [i8; 32768] = [\n")
    for i in range(1024):
        f.write("    " + ", ".join(str(t) for t in vectors[i]) + ",\n")
    f.write("]\n")
