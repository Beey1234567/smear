"""Measures converters with sines: quality.py OUT.json.gz BBRESAMPLE|- [CASE ...]

One sine after the other goes through a converter, each 1 s long. The middle half of every sine is looked at:
  gain    dB, for sines the new rate can hold
  rest    dB under the input: everything in the output that is not the sine (noise, aliases, images, distortion)
  alias   dB under the input: what is left of a sine that the new rate cannot hold
  delay   in output samples, from the phase of the sine
After the sines comes a sweep from 0 Hz to half the input rate in 20 s, looked at in windows of 256 output samples in the
same way. The last table compares bbresample with ffmpeg's default at every sine and in every window of the sweep.
A case is named RATE-RATE-FORMAT, for example 48000-16000-s16; the input is stereo and becomes mono at 16000."""
import gzip, json, os, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

CASES = ["48000-16000-s16", "48000-16000-f32", "44100-16000-s16", "44100-16000-f32", "44100-48000-s16", "44100-48000-f32",
         "48000-44100-s16", "48000-44100-f32"]
CODEC = {"s16": "pcm_s16le", "s24": "pcm_s24le", "f32": "pcm_f32le"}
WAYS = {
    "ffmpeg default": "ffmpeg -v error -nostdin -y -i {i} -ar {r} -ac {n} -c:a {c} {o}",
    "ffmpeg fastest": "ffmpeg -v error -nostdin -y -i {i} -af 'pan=mono|c0=0.5*c0+0.5*c1,aresample={r}' -c:a {c} {o}",
    "ffmpeg float": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:internal_sample_fmt=fltp -c:a {c} {o}",
    "ffmpeg filter 64": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:filter_size=64 -c:a {c} {o}",
    "ffmpeg filter 64 float": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:filter_size=64:internal_sample_fmt=fltp -c:a {c} {o}",
    "ffmpeg filter 128 float": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:filter_size=128:internal_sample_fmt=fltp -c:a {c} {o}",
    "ffmpeg soxr": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:resampler=soxr -c:a {c} {o}",
    "ffmpeg soxr 28": "ffmpeg -v error -nostdin -y -i {i} -af aresample={r}:ochl={ch}:resampler=soxr:precision=28 -c:a {c} {o}",
    "sox": "sox {i} -c {n} -r {r} -D {o}",
}
LEVEL = 0.5


def write(path, x, kind, rate):
    n, ch = x.shape
    if kind == "s16":
        d, tag, size = np.round(x * 32768).clip(-32768, 32767).astype("<i2").tobytes(), 1, 2
    elif kind == "s24":
        v = np.round(x * 8388608).clip(-8388608, 8388607).astype("<i4")
        d, tag, size = v.reshape(-1).view("u1").reshape(-1, 4)[:, :3].tobytes(), 1, 3
    else:
        d, tag, size = x.astype("<f4").tobytes(), 3, 4
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, tag, ch, rate, rate * ch * size, ch * size, size * 8))
        f.write(b"data" + struct.pack("<I", len(d)) + d)


def read(path):
    b, at = open(path, "rb").read(), 12
    while True:
        name, n = b[at:at + 4], struct.unpack("<I", b[at + 4:at + 8])[0]
        at += 8
        if name == b"fmt ":
            tag, ch, rate, _, _, bits = struct.unpack("<HHIIHH", b[at:at + 16])
        if name == b"data":
            d = b[at:at + n]
            break
        at += n + n % 2
    if bits == 16:
        x = np.frombuffer(d, "<i2") / 32768.0
    elif bits == 24:
        u = np.frombuffer(d, "u1").reshape(-1, 3).astype("i4")
        x = ((u[:, 0] | u[:, 1] << 8 | u[:, 2] << 16) << 8 >> 8) / 8388608.0
    else:
        x = np.frombuffer(d, "<f4").astype("f8") if bits == 32 and tag != 1 else np.frombuffer(d, "<i4") / 2.0 ** 31
    return x.reshape(-1, ch), rate


def tones(a, b):
    """Frequencies in Hz that share no simple ratio with the rates; close together around the edge of the new band."""
    low = min(a, b) / 2
    part = [0.003, 0.01, 0.03, 0.07, 0.13, 0.2, 0.27, 0.35, 0.43, 0.5, 0.57, 0.63, 0.7, 0.75, 0.8, 0.83, 0.86, 0.88, 0.9, 0.91, 0.92, 0.93, 0.94, 0.95,
            0.96, 0.97, 0.98, 0.99, 0.997]
    up = [1.003, 1.01, 1.02, 1.03, 1.04, 1.05, 1.06, 1.07, 1.08, 1.1, 1.12, 1.15, 1.2, 1.3, 1.45, 1.6, 1.8, 2.05, 2.3, 2.55, 2.8, 2.97]
    f = [low * p for p in part] + [low * p for p in up if low * p < 0.995 * a / 2]
    return [round(x) + 0.37 for x in f]


def db(x):
    return 20 * np.log10(max(x, 1e-12))


def look(y, rate, fs, scale):
    out = []
    for k, f in enumerate(fs):
        i = np.arange(int((k + 0.25) * rate), int((k + 0.75) * rate))
        s = y[i, 0]
        if f < rate / 2:
            m = np.stack([np.sin(2 * np.pi * f * i / rate), np.cos(2 * np.pi * f * i / rate)], 1)
            c, *_ = np.linalg.lstsq(m, s, rcond=None)
            amp = np.hypot(*c)
            rest = np.sqrt(2 * np.mean((s - m @ c) ** 2))
            out.append(dict(f=f, gain=db(amp / scale), rest=db(rest / scale), delay=-np.arctan2(c[1], c[0]) / (2 * np.pi * f) * rate))
        else:
            out.append(dict(f=f, alias=db(np.sqrt(2 * np.mean(s ** 2)) / scale)))
    return out


SWEEP = 20


def look_sweep(y, start, a, rate, scale):
    """Windows of the sweep: frequency in the middle, gain or None, and what is not the sweep, both in dB."""
    out = []
    for k in range(int(start * rate) + 256, int((start + SWEEP) * rate) - 512, 256):
        t = np.arange(k, k + 256) / rate - start
        f = a / 2 / SWEEP * t
        s = y[k:k + 256, 0]
        mid = f[128]
        if f[-1] < rate / 2:
            # Near the edge of the filter the sweep changes its size and phase within a window; that is no noise.
            ph, u = np.pi * a / 2 / SWEEP * t * t, np.linspace(-1, 1, 256)
            m = np.concatenate([np.stack([np.sin(ph) * u ** e, np.cos(ph) * u ** e], 1) for e in range(7)], 1)
            c, *_ = np.linalg.lstsq(m, s, rcond=None)
            out.append([round(mid, 1), round(db(np.hypot(c[0], c[1]) / scale), 3), round(db(np.sqrt(2 * np.mean((s - m @ c) ** 2)) / scale), 1)])
        elif f[0] > rate / 2:
            out.append([round(mid, 1), None, round(db(np.sqrt(2 * np.mean(s ** 2)) / scale), 1)])
    return out


def compare(r, case, name):
    """Where a converter is worse than ffmpeg's default, in dB; negative numbers mean it is better everywhere."""
    d, o = r["ffmpeg default"], r[name]
    low = min(int(x) for x in case.split("-")[:2]) / 2
    base = [next(x["gain"] for x in y["tones"] if "gain" in x) for y in (d, o)]
    # In 16 bit nothing below the noise of rounding itself counts.
    floor = db(2 ** -15 / 12 ** 0.5 * 2 ** 0.5 / LEVEL) if case.endswith("s16") else -999
    over = lambda q, p: max(q, floor) - max(p, floor)
    noise = [(p["f"] / low, over(q.get("rest", q.get("alias")), p.get("rest", p.get("alias")))) for p, q in zip(d["tones"], o["tones"])]
    loss = [(p["f"] / low, abs(q["gain"] - base[1]) - abs(p["gain"] - base[0])) for p, q in zip(d["tones"], o["tones"]) if "gain" in p]
    sweep = [(p[0] / low, over(q[2], p[2])) for p, q in zip(d["sweep"], o["sweep"])]
    top = lambda v, lo=0, hi=99: max(((e, f) for f, e in v if lo <= f <= hi), default=(float("nan"), 0))
    show = lambda t: f"{t[0]:+7.2f} at {t[1]:5.3f}"
    return dict(tones=show(top(noise)), tones_below_90=show(top(noise, 0, .9)), sweep=show(top(sweep)), sweep_below_90=show(top(sweep, 0, .9)),
                gain_to_97=show(top(loss, 0, .97)), gain_above_97=show(top(loss, .97, 1)))


def run(case, bb, folder):
    a, b, kind = case.split("-")
    a, b = int(a), int(b)
    fs = tones(a, b)
    i = np.arange(a)
    fade = np.minimum(1, np.minimum(i, a - 1 - i) / (a * 0.02))
    x = np.concatenate([LEVEL * fade * np.sin(2 * np.pi * f * (i + k * a) / a) for k, f in enumerate(fs)])
    t = np.arange(SWEEP * a) / a
    x = np.concatenate([x, LEVEL * np.sin(np.pi * a / 2 / SWEEP * t * t)])
    # The sines run on one clock, so that the phase in the output needs no knowledge of the segment.
    src = f"{folder}/{case}.wav"
    write(src, np.stack([x, x], 1), kind, a)
    n = 1 if b == 16000 else 2
    ways = dict(WAYS)
    if n == 2:
        del ways["ffmpeg fastest"]
    if bb != "-":
        ways["bbresample"] = bb + " {i} --rate {r} --channels {n} -o {o} >/dev/null"

    def one(item):
        name, cmd = item
        o = f"{folder}/{case}-{name.replace(' ', '_')}.wav"
        cmd = cmd.format(i=src, o=o, r=b, n=n, ch="mono" if n == 1 else "stereo", c=CODEC[kind])
        subprocess.run(cmd, shell=True, check=True)
        y, rate = read(o)
        assert rate == b
        return name, dict(command=cmd, frames=len(y), wanted=-(-len(x) * b // a), tones=look(y, b, fs, LEVEL), sweep=look_sweep(y, len(fs), a, b, LEVEL))
    with ThreadPoolExecutor(4) as p:
        return dict(p.map(one, ways.items()))


def short(r, case):
    low = min(int(x) for x in case.split("-")[:2]) / 2
    t = [x for x in r["tones"] if "gain" in x]
    edge = lambda p: max(abs(x["gain"]) for x in t if x["f"] <= p * low + 1)
    al = [x for x in r["tones"] if "alias" in x]
    worst = lambda p: max((x["alias"] for x in al if x["f"] >= p * low), default=float("nan"))
    m3 = max((x["f"] / low for x in t if x["gain"] > -3), default=0)
    return (f"ripple to 80% {edge(.8):6.3f}  90% {edge(.9):6.3f}  95% {edge(.95):6.2f} dB, -3 dB at {m3:.3f}; rest worst below 90% {max(x['rest'] for x in t if x['f'] < .905 * low):7.1f}"
            f" median {np.median([x['rest'] for x in t]):7.1f}; alias from 100% {worst(1):6.1f} 105% {worst(1.05):6.1f} 110% {worst(1.1):6.1f} 120% {worst(1.2):6.1f};"
            f" frames {r['frames'] - r['wanted']:+d}; delay {max((x['delay'] for x in t if 100 < x['f'] < .9 * low), key=abs):+.4f}")


if __name__ == "__main__":
    out, bb, cases = sys.argv[1], sys.argv[2], sys.argv[3:] or CASES
    if bb != "-":
        bb = os.path.abspath(bb)
    all_ = {}
    with tempfile.TemporaryDirectory() as folder:
        for case in cases:
            all_[case] = run(case, bb, folder)
            print(case)
            for name, r in all_[case].items():
                print(f"  {name:24s} {short(r, case)}", flush=True)
    if bb != "-":
        # soxr in its best setting shows how far 16-bit rounding alone scatters.
        for name in ("bbresample", "ffmpeg soxr 28"):
            print(f"\n{name} minus ffmpeg default: dB, and the place as a part of half the lower rate")
            for case, r in all_.items():
                for k, v in compare(r, case, name).items():
                    print(f"  {case:18s} {k:16s} {v}")
    for r in all_.values():
        for name in r:
            if name not in ("ffmpeg default", "bbresample"):
                del r[name]["sweep"]
    with gzip.open(out, "wt") as f:
        json.dump(all_, f, separators=(",", ":"))
