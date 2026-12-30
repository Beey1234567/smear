"""Real recordings: recordings.py BBRESAMPLE FOLDER OUT.json

A minute from the middle of every recording in FOLDER is converted in 16 bit and in floating point. The measure is a very
long filter worked out in 64 bit (scipy, 1200 samples of the lower rate, -200 dB). The difference from it is given in dB
under the loudness of the sound itself, over all and below 90 % of the new band only."""
import glob, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from math import gcd
import numpy as np
from scipy.signal import fftconvolve, firwin, resample_poly
from quality import CODEC, WAYS, db, read

BB, FOLDER, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
USE = {k: WAYS[k] for k in ("ffmpeg default", "ffmpeg soxr 28")}
USE["bbresample"] = BB + " {i} --rate {r} --channels {n} --format {k} -o {o} >/dev/null"


def reference(x, a, b):
    g = gcd(a, b)
    up, down = b // g, a // g
    most = max(up, down)
    h = firwin(1200 * most + 1, 0.97 / most, window=("kaiser", 21.0))
    return resample_poly(x, up, down, axis=0, window=h)


def rms(x):
    return np.sqrt(np.mean(x ** 2))


def one(job):
    path, to, n, kind, d = job
    name = os.path.splitext(os.path.basename(path))[0]
    src = f"{d}/{name}-{to}-{kind}.wav"
    long = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, check=True).stdout)
    at = max(0, long / 2 - 30)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-t", "60", "-i", path, "-c:a", CODEC[kind], src], check=True)
    x, rate = read(src)
    want = reference(x.mean(axis=1, keepdims=True) if n == 1 else x, rate, to)
    low = firwin(4001, 0.9 * min(rate, to) / to, window=("kaiser", 14.0))
    out = {}
    for way, cmd in USE.items():
        o = f"{src}-{way.replace(' ', '_')}.wav"
        subprocess.run(cmd.format(i=src, o=o, r=to, n=n, ch="mono" if n == 1 else "stereo", c=CODEC[kind], k=kind), shell=True, check=True)
        y, _ = read(o)
        if n == 1 and kind == "f32" and way != "bbresample":
            y = y / 2 ** 0.5  # ffmpeg does not lower the sum of two channels in floating point
        m = min(len(y), len(want))
        e = (y[:m] - want[:m])[4000:-4000]
        out[way] = dict(all=round(db(rms(e) / rms(want)), 1), below_90=round(db(rms(fftconvolve(e[:, 0], low, "same")) / rms(want[:, 0])), 1), frames=len(y) - -(-len(x) * to // rate))
    return dict(recording=name, rate=rate, to=to, channels=n, format=kind, results=out)


with tempfile.TemporaryDirectory(dir="/dev/shm") as d, ThreadPoolExecutor(2) as pool:
    files = sorted(p for p in glob.glob(f"{FOLDER}/*") if p.endswith((".wav", ".flac")))
    rows = list(pool.map(one, [(p, to, n, k, d) for p in files for to, n in ((16000, 1), (44100 if p.endswith(".flac") else 48000, 2)) for k in ("s16", "f32")]))
json.dump(rows, open(OUT, "w"), indent=0)
print("recording  rates          format | " + " | ".join(f"{w}: all, below 90 %" for w in USE))
for r in rows:
    print(f"{r['recording']:10s} {r['rate']}-{r['to']} {r['channels']} {r['format']} | " + " | ".join(f"{v['all']:7.1f} {v['below_90']:7.1f} {v['frames']:+d}" for v in r["results"].values()))
