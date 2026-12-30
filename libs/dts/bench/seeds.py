"""Small files for the fuzzer: seeds.py SPEC.txt CLIPS_DIR OUT_DIR. ffmpeg makes some of them, the writers beside this script the others."""
import glob, os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lossless, near, write

books, clips, out = write.Books(sys.argv[1]), sorted(glob.glob(sys.argv[2] + "/*.wav")), sys.argv[3]
os.makedirs(out, exist_ok=True)


def save(name, frames, how="be16"):
    open(f"{out}/{name}", "wb").write(b"".join(write.pack(f, how) for f in frames if f))


r = random.Random(1)
for k, how in enumerate(("be16", "le16", "be14", "le14", "be16", "be16")):
    mode, steps = (9, 2, 7, 3, 8, 0)[k], (16, 32, 8, 16, 128, 40)[k]
    o = dict(crc=k % 2, checks=k // 2 % 2, ranges=k % 3 % 2, time=k % 2, front=k // 3, perfect=k % 2, quiet=20, predict=(0.2, 0.9)[k == 4])
    save(f"core{k}.dts", [write.random_frame(books, r, mode, 48000, steps, k % 3, 0, history=int(i > 0), **o) for i in range(256 // steps)], how)
# Predicted without end, so that blocks have to be compared and decoded again.
for k in range(2):
    save(f"chain{k}.dts", [write.random_frame(books, r, 2 * k, 48000, 16, 0, 0, history=int(i > 0), quiet=12, top=10, predict=1) for i in range(60)])
for k in range(3):
    save(f"xch{k}.dts", [write.random_frame(books, r, 9 - k % 2, 48000, 16, 2, 0, history=int(i > 0), quiet=18, top=10, ext=1, ext_id=0, depth=5,
                                            behind=lambda p, c: write.xch(books, r, p, 18, low=True) or bytes(20000)) for i in range(12)], ("be16", "le14", "be16")[k])
    m = (None, (1, 40, [(0x8, [50]), (0x10, [70])]), None)[k]
    save(f"xxch{k}.dts", [write.random_frame(books, r, 9, 48000, 16, 2, 0, history=int(i > 0), quiet=18, top=10, ext=1, ext_id=6,
                                             behind=lambda p, c: write.xxch(books, r, p, 18, 0x3F, 0x180, mix=m)) for i in range(10)])
    save(f"x96{k}.dts", [write.random_frame(books, r, (9, 2, 0)[k], 48000, 16, 2, 0, history=int(i > 0), quiet=18, top=10, ext=1, ext_id=2,
                                            behind=lambda p, c: write.x96(books, r, p, len(c), 18, fine=k % 2, noise=k == 2) or bytes(20000)) for i in range(10)])
clip = near.read(clips[0])[0].astype(np.int64)
for k in range(5):
    ch, bits = (2, 6, 1, 8, 3)[k], (16, 24, 20, 16, 24)[k]
    width = 16 if bits == 16 else 24
    fs = []
    for i in range(6):
        x = [(clip[90000 + 512 * i + 700 * c:90000 + 512 * i + 512 + 700 * c, c % 2] << width - 16) >> width - bits << width - bits for c in range(ch)]
        a = lossless.lossless_frame(r, [dict(x=x, bits=bits, width=width, rate=48000, mask=lossless.SPEAKERS[ch], per=1)], 7, 2)
        fs.append(lossless.substream(a, ch, 48000, bits, 512, mask=lossless.PAIRS[ch]))
    save(f"exact{k}.dts", fs)
# A core with a substream behind each frame: further channels, and lossless data that need the core.
fs = []
for i in range(8):
    parts = []
    f = write.random_frame(books, r, 9, 48000, 16, 2, 0, history=int(i > 0), quiet=18, top=10, behind=lambda p, c: parts.append(p) or b"")
    x = write.xxch(books, r, parts[-1], 18, 0x3F, 0x180)
    fs.append(f + bytes(-len(f) % 4) + lossless.substream(x, 8, 48000, 24, 512, mask=lossless.PAIRS[8], core=True, extension=0x041, sizes=[(len(x) - 1, 14)]))
save("sub.dts", fs)
for name, a in (("five.dts", ["-ac", "6", "-b:a", "768k"]), ("two.dts", ["-ac", "2", "-b:a", "384k", "-dca_adpcm", "1"]), ("five.mkv", ["-ac", "6", "-b:a", "768k"]), ("two.mp4", ["-ac", "2", "-b:a", "384k"])):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3", "-t", "0.35", "-i", clips[-1], *a, "-strict", "experimental", "-c:a", "dca", f"{out}/{name}"], check=True)
print(len(os.listdir(out)), "seeds,", sum(os.path.getsize(f"{out}/{f}") for f in os.listdir(out)), "bytes")
