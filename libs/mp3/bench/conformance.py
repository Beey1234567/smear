"""The conformance streams: conformance.py BBMP3 DIR OUT.json

The reference samples have 16 bits. ISO/IEC 11172-4 allows a full accuracy decoder an RMS error of 2^-15 / sqrt(12), which is
0.289 steps of 16 bits, and a largest error of 2^-14, 2 steps. bbmp3's 16-bit output is compared with the reference, and its
32 bit floating-point output with that of mpg123, which is not rounded. ffmpeg and mpg123 are compared with the reference too."""
import json, os, subprocess, sys
import numpy as np

BB, D, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
T = "/dev/shm/conformance.wav"
RMS, TOP = 1 / 12**.5, 2

def heads(b):
    """Channels and samples of every frame, read without bbmp3."""
    k1, k2 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320], [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
    rates, i = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}, 0
    while i + 4 <= len(b):
        h = int.from_bytes(b[i:i + 4], "big"); v, k, s = h >> 19 & 3, h >> 12 & 15, h >> 10 & 3
        if h >> 21 != 0x7ff or v == 1 or h >> 17 & 3 != 1 or k in (0, 15) or s == 3: i += 1; continue
        yield (1 if h >> 6 & 3 == 3 else 2), (1152 if v == 3 else 576)
        i += (144000 * k1[k] if v == 3 else 72000 * k2[k]) // rates[v][s] + (h >> 9 & 1)

def score(x, ref):
    """Some decoders have a frame more at the start or the end; the best fit of whole granules counts."""
    best = None
    for o in range(-4608, 4609, 576):
        a, c = x[max(0, o):], ref[max(0, -o):]; n = min(len(a), len(c))
        if n < len(ref) * .6: continue
        e = a[:n] - c[:n]; r = float((e @ e / n)**.5)
        if best is None or r < best["rms"]: best = dict(rms=round(r, 4), top=float(abs(e).max()), offset=o, compared=n)
    return best

def own(f, kind, dtype, at, fr):
    subprocess.run([BB, "decode", f, "-o", T, "--format", kind], check=True, stdout=subprocess.DEVNULL)
    x = np.frombuffer(open(T, "rb").read()[at:], dtype).astype(float); os.remove(T)
    # The references have mono frames as mono; bbmp3 writes both channels when any frame has two.
    if len({c for c, _ in fr}) == 1: return x
    out, p = [], 0
    for c, n in fr: y = x[p:p + 2 * n]; p += 2 * n; out.append(y if c == 2 else y[::2])
    return np.concatenate(out)

rows = []
for f in sorted(x[:-4] for x in os.listdir(D) if x.endswith(".bit")):
    b, ref, fr = f"{D}/{f}.bit", np.fromfile(f"{D}/{f}.pcm", "<i2").astype(float), list(heads(open(f"{D}/{f}.bit", "rb").read()))
    r = dict(stream=f, bbmp3=score(own(b, "s16", "<i2", 44, fr), ref))
    run = lambda c, t: np.frombuffer(subprocess.run(c, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout, t).astype(float)
    r["mpg123"], r["ffmpeg"] = score(run(["mpg123", "-q", "--no-gapless", "-e", "s16", "-s", b], "<i2"), ref), score(run(["ffmpeg", "-v", "error", "-i", b, "-f", "s16le", "-"], "<i2"), ref)
    x, y = own(b, "f32", "<f4", 56, fr), run(["mpg123", "-q", "--no-gapless", "-e", "f32", "-s", b], "<f4")
    n = min(len(x), len(y)); e = (x[:n] - y[:n]) * 32768; r["float_against_mpg123"] = dict(rms=round(float((e @ e / n)**.5), 5), top=round(float(abs(e).max()), 4))
    r["inside"] = r["bbmp3"]["rms"] < RMS and r["bbmp3"]["top"] <= TOP; rows.append(r)
    g = lambda s: f"{s['rms']:8.3f} {s['top']:6.0f}" if s else "       -      -"
    print(f"{f:22s} {'inside ' if r['inside'] else 'OUTSIDE'} bbmp3 {g(r['bbmp3'])} | mpg123 {g(r['mpg123'])} | ffmpeg {g(r['ffmpeg'])} | bbmp3 - mpg123, not rounded: {r['float_against_mpg123']['rms']:.5f} {r['float_against_mpg123']['top']:.4f}")
open(OUT, "w").write("[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n")
