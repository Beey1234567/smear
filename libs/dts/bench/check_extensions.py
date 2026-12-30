"""Random streams of our own with XCH, XXCH or X96 against ffmpeg: check_extensions.py BBDTS SPEC.txt WORK_DIR FIRST COUNT [OUT.json]
Every stream depends only on its number. No stream of another encoder was found that is free: this shows that the decoder follows the
document and agrees with ffmpeg, not that it reads every file there is."""
import json, os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import near, write

tool, text, work, first, count = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
os.makedirs(work, exist_ok=True)
books = write.Books(text)
# The loudspeakers of the core for each arrangement (table 6-22).
CORE = {5: 0x7, 6: 0x46, 7: 0x47, 8: 0x1E, 9: 0x1F}
rows = []
for number in range(first, first + count):
    r = random.Random(number)
    kind = ("xch", "xxch", "x96")[number % 3]
    mode = r.choice([8, 9]) if kind == "xch" else r.choice([5, 8, 9, 9]) if kind == "xxch" else r.randrange(10)
    # With interpolation by 128 or in frames of 8 steps ffmpeg's LFE channel is wrong; own.py measures that for the core.
    low, steps, quiet = r.choice([0, 2, 2]), 8 * r.choice([2, 2, 4, 8]), r.randint(8, 24)
    o = dict(crc=r.randrange(2) if kind != "xxch" else 0, checks=r.randrange(2), ranges=r.randrange(2), time=r.randrange(2), front=r.randrange(2), back=r.randrange(2),
             perfect=r.randrange(2), rate_code=r.choice([24, 29, 31]), depth=r.choice([0, 1, 2, 3, 5, 6]))
    how = r.choice(["be16", "le16", "be14", "le14"])
    rate = r.choice([48000, 48000, 44100, 32000])
    core = CORE.get(mode, 0) | (0x20 if low else 0)
    more = r.choice([m for m in (0x40, 0x180, 0x1800, 0xA000, 0x4000) if not m & core])
    mixed = None
    if r.random() < 0.6:
        n = bin(more).count("1")
        masks = [core & r.getrandbits(5) for _ in range(n)]
        mixed = (r.randrange(2), r.randint(35, 61), [(m, [r.choice([0, r.randint(1, 61)]) + 64 * r.randrange(2) for _ in range(bin(m).count("1"))]) for m in masks])
    x = dict(first=r.choice([0, 0, 12, 27]), revision=r.choice([1, 1, 5, 8]), fine=r.randrange(2), predict=r.choice([0, 0.2]))

    def behind(parts, chans):
        if kind == "xch":
            return write.xch(books, r, parts, quiet, crc=o["crc"], checks=o["checks"], low=True) or bytes(20000)
        if kind == "xxch":
            return write.xxch(books, r, parts, quiet, core, more, checks=o["checks"], mix=mixed)
        return write.x96(books, r, parts, len(chans), quiet, crc=o["crc"], checks=o["checks"], **x) or bytes(20000)

    frames, tries = [], 0
    while len(frames) < max(10, 512 // steps) and tries < 400:
        tries += 1
        f = write.random_frame(books, r, mode, rate, steps, low, 0, history=0 if not frames or r.random() < 0.2 else 1, quiet=quiet, top=10, behind=behind, ext=1,
                               ext_id={"xch": 0, "xxch": 6, "x96": 2}[kind], **o)
        if f:
            frames.append(f)
    if not frames:
        # The extension was always too long for its frame.
        continue
    name = f"{work}/{number}"
    open(name + ".dts", "wb").write(b"".join(write.pack(f, how) for f in frames))
    p = [subprocess.run([tool, "decode", name + ".dts", "-o", f"{name}_{i}.wav", "--extensions", "--format", "f32", *a], capture_output=True, text=True)
         for i, a in enumerate((["--threads", "1", "--cut", "1000000"], ["--cut", str(r.choice([8, 40, 100]))]))]
    f = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "dts", "-i", name + ".dts", "-c:a", "pcm_f32le", name + "_f.wav"], capture_output=True, text=True)
    out = dict(number=number, kind=kind, mode=mode, low=low, rate=rate, steps=steps, frames=len(frames), how=how, mixed=bool(mixed), options=o, x96=x if kind == "x96" else None)
    if p[0].returncode or p[1].returncode or f.returncode:
        out["failed"] = (p[0].stderr + p[1].stderr + f.stderr)[:300]
    else:
        a, b, said = near.read(name + "_0.wav")[0], near.read(name + "_f.wav")[0], json.loads(p[0].stdout)
        out.update(threads=open(name + "_0.wav", "rb").read() == open(name + "_1.wav", "rb").read(), channels=a.shape[1], shapes=a.shape == b.shape, decoded=said["decoded"],
                   bad=said["bad_frames"] + said["bad_extensions"], why=said.get("why"), loudest=round(float(np.abs(a).max()), 1))
        out["largest_steps"] = float(np.abs(a - b).max()) if a.shape == b.shape else None
        if f.stderr:
            out["ffmpeg"] = f.stderr[:200]
    rows.append(out)
    if "failed" in out or not out["threads"] or not out["shapes"] or out["largest_steps"] > 1 or out["bad"]:
        print({k: out.get(k) for k in ("number", "kind", "mode", "low", "largest_steps", "bad", "why", "threads", "failed")}, {k: o[k] for k in ("front", "back", "depth")})
    for e in (".dts", "_0.wav", "_1.wav", "_f.wav"):
        if os.path.exists(name + e):
            os.remove(name + e)
for kind in ("xch", "xxch", "x96"):
    k = [r for r in rows if r["kind"] == kind]
    d = [r["largest_steps"] for r in k if r.get("largest_steps") is not None]
    print(kind, "streams", len(k), "compared", len(d), "largest difference", round(max(d, default=-1), 5), "steps, same for 1 and more threads", sum(r.get("threads", False) for r in k))
if len(sys.argv) > 6:
    json.dump(rows, open(sys.argv[6], "w"), indent=1)
