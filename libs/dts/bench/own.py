"""Random streams of our own against ffmpeg: own.py BBDTS SPEC.txt WORK_DIR FIRST COUNT [OUT.json] [name=value ...]
Every stream depends only on its number. Decodes with 1 thread in one piece and with 4 threads in small blocks, which must give the
same bytes, and compares with ffmpeg's floating point output. The LFE channel is counted apart, because ffmpeg makes two mistakes with it
(see lfe.py): in frames of 256 samples, and with interpolation by 128 unless its vector code is off (CPUFLAGS=0 in the environment)."""
import json, os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import near, write

tool, text, work, first, count = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
book = sys.argv[6] if len(sys.argv) > 6 and "=" not in sys.argv[6] else None
force = {k: json.loads(v) for k, v in (a.split("=", 1) for a in sys.argv[6:] if "=" in a)}
os.makedirs(work, exist_ok=True)
books = write.Books(text)
flags = ["-cpuflags", os.environ["CPUFLAGS"]] if "CPUFLAGS" in os.environ else []
rows, worst = [], 0
for number in range(first, first + count):
    r = random.Random(number)
    o = dict(mode=r.randrange(10), low=r.randrange(3), rate=r.choice(list(write.RATES)), steps=8 * r.choice([1, 2, 4, 8, 16, 3, 5]), perfect=r.randrange(2),
             crc=r.randrange(2), checks=r.randrange(2), ranges=r.randrange(2), time=r.randrange(2), front=r.randrange(2), back=r.randrange(2),
             rate_code=r.choice([24, 29, 31]), version=r.choice([5, 6, 7]), quiet=r.randint(5, 30), how=r.choice(["be16", "le16", "be14", "le14"]))
    o.update(force)
    label = dict(o)
    restart, count = o.pop("restart", 0.2), o.pop("count", 0)
    how = o.pop("how")
    mode, rate, steps, low = o.pop("mode"), o.pop("rate"), o.pop("steps"), o.pop("low")
    # The first frame begins without a past.
    frames = [write.random_frame(books, r, mode, rate, steps, low, 0, history=0 if i == 0 or r.random() < restart else 1, **o) for i in range(count or max(12, 640 // steps))]
    frames = [f for f in frames if f]
    if len(frames) < 4:
        continue
    path = f"{work}/own.dts"
    open(path, "wb").write(b"".join(write.pack(f, how) for f in frames))
    a = subprocess.run([tool, "decode", path, "-o", f"{work}/a.wav", "--format", "f32", "--threads", "1", "--cut", "1000000"], capture_output=True, text=True)
    b = subprocess.run([tool, "decode", path, "-o", f"{work}/b.wav", "--format", "f32", "--cut", str(r.choice([8, 40, 200]))], capture_output=True, text=True)
    f = subprocess.run(["ffmpeg", *flags, "-y", "-v", "error", "-f", "dts", "-i", path, "-c:a", "pcm_f32le", f"{work}/f.wav"], capture_output=True, text=True)
    if a.returncode or b.returncode or f.returncode:
        rows.append(dict(number=number, options=label, failed=(a.stderr + b.stderr + f.stderr)[-300:]))
        print(rows[-1])
        continue
    same = open(f"{work}/a.wav", "rb").read() == open(f"{work}/b.wav", "rb").read()
    x, y = near.read(f"{work}/a.wav")[0], near.read(f"{work}/f.wav")[0]
    said = json.loads(a.stdout)
    if x.shape != y.shape:
        n = min(len(x), len(y))
        d = float(np.abs(x[:n] - y[:n]).max()) if x.shape[1] == y.shape[1] else None
    else:
        d = float(np.abs(x - y).max())
    rows.append(dict(number=number, options=label, frames=len(frames), shape=[x.shape, y.shape], loudest=round(float(np.abs(x).max()), 1), largest_steps=d, bad=said["bad_frames"],
                     why=said.get("why"), same=same, waited=json.loads(b.stdout)["blocks_compared"], ffmpeg=f.stderr[:200]))
    if d is not None:
        k = {0: 1, 5: 3, 7: 3, 9: 3}.get(mode, 2) if low else None
        n = min(len(x), len(y))
        each = np.abs(x[:n] - y[:n]).max(axis=0)
        rows[-1]["main_steps"] = float(max(v for c, v in enumerate(each) if c != k))
        rows[-1]["low_steps"] = float(each[k]) if low else None
        rows[-1]["low_known_wrong"] = bool(low and (steps == 8 or (low == 1 and not flags)))
        d = max(rows[-1]["main_steps"], 0 if rows[-1]["low_known_wrong"] or not low else rows[-1]["low_steps"])
    if not same or d is None or d > 1 or x.shape != y.shape or said["bad_frames"] or f.stderr:
        print({k: v for k, v in rows[-1].items()})
ok = [r for r in rows if "main_steps" in r]
main, low = [r["main_steps"] for r in ok], [r["low_steps"] for r in ok if r["low_steps"] is not None and not r["low_known_wrong"]]
known = [r["low_steps"] for r in ok if r["low_known_wrong"]]
print("streams", len(rows), "compared", len(ok), "main channels: largest", round(max(main), 5), "median", round(sorted(main)[len(main) // 2], 5), "| LFE:", len(low), "largest", round(max(low, default=0), 5),
      "| LFE where ffmpeg is wrong:", len(known), "largest", round(max(known, default=0), 3), "| threads equal", all(r.get("same", False) for r in rows), "blocks that waited", sum(r.get("waited", 0) for r in rows))
if book:
    json.dump(rows, open(book, "w"), indent=1)
