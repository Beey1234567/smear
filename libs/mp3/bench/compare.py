"""Accuracy and length on LAME files: compare.py BBMP3 OUT.json WORK_DIR SOUND.wav ...

Every sound is encoded by LAME in many settings. bbmp3 decodes to 32 bit floating point and is compared with ffmpeg and
mpg123. ISO/IEC 11172-4 asks a full accuracy decoder for an RMS error below 2^-15 / sqrt(12) and no error above 2^-14."""
import concurrent.futures as cf, itertools, json, os, subprocess, sys
import numpy as np

BB, OUT, T, SOUNDS = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
RMS, TOP = 2**-15 / 12**.5, 2**-14
os.makedirs(T, exist_ok=True)

def settings():
    for r in (32, 44.1, 48):
        for m in "sjm": yield f"--resample {r} -m {m} -b 128"
    for b in (32, 40, 56, 64, 96, 160, 192, 256, 320): yield f"--resample 44.1 -m j -b {b}"
    for r in (16, 22.05, 24):
        for m, b in (("j", 64), ("s", 160), ("m", 8), ("m", 32)): yield f"--resample {r} -m {m} -b {b}"
    for r in (8, 11.025, 12):
        for m, b in (("j", 16), ("s", 64), ("m", 8)): yield f"--resample {r} -m {m} -b {b}"
    for v in (0, 2, 4, 6, 9): yield f"-V {v}"
    yield "--abr 140"; yield "--preset insane"; yield "-m f -b 128"; yield "-m d -b 192"; yield "-b 128 -p"; yield "-b 128 --nores"; yield "-b 128 -t"
    yield "-b 128 --short" if False else "-b 128 --allshort"; yield "-b 128 --noshort"; yield "-q 0 -b 128"; yield "-q 9 -b 320"

def read(cmd, ch):
    return np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout, "<f4").reshape(-1, ch).astype(float)

def one(job):
    k, (src, opt) = job
    f, w = f"{T}/{k}.mp3", f"{T}/{k}.wav"
    r = subprocess.run(["lame", "--quiet", *opt.split(), src, f], capture_output=True, text=True)
    if r.returncode or not os.path.exists(f): return dict(file=os.path.basename(src), options=opt, skipped="LAME refuses these options")
    p = subprocess.run([BB, "decode", f, "-o", w, "--format", "f32", "--threads", "1"], capture_output=True, text=True)
    if p.returncode: return dict(file=os.path.basename(src), options=opt, error=p.stderr)
    j = json.loads(p.stdout); ch = j["channels"]
    a = np.frombuffer(open(w, "rb").read()[56:], "<f4").reshape(-1, ch).astype(float)
    o = dict(file=os.path.basename(src), options=opt, rate=j["rate"], channels=ch, samples=len(a), lost=j["lost_granules"], skipped=[j["skipped_start"], j["skipped_end"]])
    for name, cmd in (("ffmpeg", ["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-"]), ("mpg123", ["mpg123", "-q", "-e", "f32", "-s", f])):
        b = read(cmd, ch); n = min(len(a), len(b)); e = a[:n] - b[:n]
        o[name] = dict(length=len(b) - len(a), rms=float((e**2).mean()**.5) if n else None, top=float(abs(e).max()) if n else None)
        o[name]["good"] = o[name]["length"] == 0 and o[name]["rms"] < RMS and o[name]["top"] <= TOP
    os.remove(f); os.remove(w)
    return o

with cf.ThreadPoolExecutor(4) as e: rows = list(e.map(one, enumerate(itertools.product(SOUNDS, settings()))))
open(OUT, "w").write("[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n")
done = [r for r in rows if "ffmpeg" in r]
for r in rows:
    if "error" in r or ("ffmpeg" in r and not (r["ffmpeg"]["good"] and r["mpg123"]["good"])) or r.get("lost"): print(r)
print(len(done), "files,", len(rows) - len(done), "not made")
for n in ("ffmpeg", "mpg123"):
    print(n, "inside:", sum(r[n]["good"] for r in done), "lengths equal:", sum(r[n]["length"] == 0 for r in done), "largest rms %.2e of %.2e, largest error %.2e of %.2e" % (max(r[n]["rms"] for r in done), RMS, max(r[n]["top"] for r in done), TOP))
