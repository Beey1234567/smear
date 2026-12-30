"""Lossless streams of our own (lossless.py) against their source and against ffmpeg: check_lossless.py BBDTS CLIPS_DIR WORK_DIR FIRST COUNT [OUT.json]
Every stream depends only on its number. No stream of another encoder was found that is free, so this shows that the decoder follows the
document and agrees with ffmpeg, not that it reads every file there is."""
import glob, json, os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lossless, near

tool, clips, work, first, count = sys.argv[1], sorted(glob.glob(sys.argv[2] + "/*.wav")), sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
os.makedirs(work, exist_ok=True)
ORDER = [2, 0, 1, 9, 10, 3, 8, 4, 5]
# WAV places of the speakers C, L, R, Ls, Rs, LFE, Cs, Lsr, Rsr.
PLACE = [2, 0, 1, 9, 10, 3, 8, 4, 5]
sound = {}
rows = []
for number in range(first, first + count):
    r = random.Random(number)
    ch, bits, rate = r.randint(1, 8), r.choice([16, 16, 20, 24, 24, 12]), r.choice([44100, 48000, 96000, 88200, 32000])
    width, seg_log, segs_log = 16 if bits <= 16 else 24, r.choice([6, 7, 8, 9]), 0
    # Whole frames of 512 samples at the clock of the rate.
    clock = {96000: 1024, 88200: 1024}.get(rate, 512)
    total = clock * r.choice([1, 2, 4, 8])
    while seg_log + segs_log < total.bit_length() - 1:
        segs_log += 1
    seg_log = total.bit_length() - 1 - segs_log
    path = clips[r.randrange(len(clips))]
    if path not in sound:
        sound[path] = near.read(path)[0].astype(np.int64)
    clip, frames, src = sound[path], [], []
    n = max(2, min(12, 16384 // total))
    at = r.randrange(len(clip) // 2 - n * total - 8 * 3000) if len(clip) // 2 > n * total + 24000 else 0
    whole = np.stack([clip[at + 3000 * c:at + 3000 * c + n * total, c % 2] for c in range(ch)], 1)
    noise = np.random.default_rng(number).integers(0, 256, whole.shape) if width == 24 else 0
    whole = ((whole << width - 16) + noise) >> width - bits << width - bits
    loud = r.random() < 0.15
    if loud:
        # Full scale noise, the worst case for every sum.
        whole = np.random.default_rng(number).integers(-(1 << width - 1), 1 << width - 1, whole.shape) >> width - bits << width - bits
    masks = [i for i in range(9) if lossless.SPEAKERS[ch] >> i & 1]
    cut = r.randint(1, ch - 1) if ch > 1 and r.random() < 0.3 else ch
    try:
        for k in range(n):
            x = whole[k * total:(k + 1) * total]
            sets, at_ch = [], 0
            for size in (cut, ch - cut):
                if size:
                    mask = sum(1 << m for m in masks[at_ch:at_ch + size])
                    sets.append(dict(x=[x[:, c] for c in range(at_ch, at_ch + size)], bits=bits, width=width, rate=rate, mask=mask, per=1, primary=at_ch == 0))
                    at_ch += size
            a = lossless.lossless_frame(r, sets, seg_log, segs_log)
            frames.append(lossless.substream(a, ch, rate, bits, total, mask=lossless.PAIRS[ch]))
    except AssertionError as e:
        # A number that does not fit into the syntax, with noise of full scale.
        rows.append(dict(number=number, skipped=str(e)))
        continue
    name = f"{work}/{number}"
    open(name + ".dts", "wb").write(b"".join(frames))
    fmt = "s16" if width == 16 else "s24"
    out = dict(number=number, channels=ch, sets=1 + (cut < ch), bits=bits, rate=rate, segments=1 << segs_log, samples=total, noise=loud, frames=n)
    p = [subprocess.run([tool, "decode", name + ".dts", "-o", f"{name}_{i}.wav", "--extensions", "--format", fmt, *more], capture_output=True, text=True)
         for i, more in enumerate((["--threads", "1"], ["--cut", "16"]))]
    f = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "dts", "-i", name + ".dts", "-c:a", "pcm_" + fmt + "le", name + "_f.wav"], capture_output=True, text=True)
    want = whole[:, np.argsort([PLACE[m] for m in masks])] / (1 if width == 16 else 256)
    if p[0].returncode or p[1].returncode:
        out["failed"] = (p[0].stderr + p[1].stderr)[:200]
    else:
        x = near.read(name + "_0.wav")[0]
        out.update(equal_source=bool(x.shape == want.shape and (x == want).all()), threads=open(name + "_0.wav", "rb").read() == open(name + "_1.wav", "rb").read(),
                   bad=json.loads(p[0].stdout)["bad_frames"], why=json.loads(p[0].stdout).get("why"))
    if not f.returncode:
        y = near.read(name + "_f.wav")[0]
        out["ffmpeg_equal_source"] = bool(y.shape == want.shape and (y == want).all())
    if f.stderr:
        out["ffmpeg"] = f.stderr[:200]
    rows.append(out)
    if not out.get("equal_source") or not out.get("threads") or not out.get("ffmpeg_equal_source"):
        print(out)
    for e in (".dts", "_0.wav", "_1.wav", "_f.wav"):
        if os.path.exists(name + e):
            os.remove(name + e)
done = [r for r in rows if "skipped" not in r]
import collections
print(collections.Counter(r["skipped"][:30] for r in rows if "skipped" in r).most_common(5))
print("streams", len(done), "skipped", len(rows) - len(done), "bbdts equal to the source", sum(r.get("equal_source", False) for r in done), "same for 1 and more threads",
      sum(r.get("threads", False) for r in done), "ffmpeg equal to the source", sum(r.get("ffmpeg_equal_source", False) for r in done))
if len(sys.argv) > 6:
    json.dump(rows, open(sys.argv[6], "w"), indent=1)
