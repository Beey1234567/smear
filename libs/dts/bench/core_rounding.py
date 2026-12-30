"""How often a rounded core misses the whole number that ffmpeg's own arithmetic gives: core_rounding.py BBDTS SPEC.txt WORK_DIR IN.dts
Puts an empty lossless extension on every core frame of a real 5.1 stream, so that ffmpeg gives out its core as it uses it under
lossless data, and compares with the core of bbdts, rounded. A lossless decoder would have to hit every sample."""
import json, os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lossless, near

tool, work, src = sys.argv[1], sys.argv[3], open(sys.argv[4], "rb").read()
os.makedirs(work, exist_ok=True)
for bits in (24, 16):
    r, out, at = random.Random(1), [], 0
    zero = [np.zeros(512, dtype=np.int64)] * 6
    width = 24 if bits > 16 else 16
    a = lossless.lossless_frame(r, [dict(x=zero, bits=bits, width=width, rate=48000, mask=0x3F, per=1, on_core=True)], 8, 1, split=False)
    sub = lossless.substream(a, 6, 48000, bits, 512, mask=lossless.PAIRS[6], core=True, extension=0x201, sizes=[(len(a) - 1, 20), (1, 1), (0, 4), (0, 5), (0, 1), (0, 20)])
    while at + 96 < len(src) and len(out) < 6000:
        size = (int.from_bytes(src[at + 5:at + 8], "big") >> 4 & 0x3FFF) + 1
        f = src[at:at + size]
        out.append(f + bytes(-len(f) % 4) + sub)
        at += size
    open(f"{work}/on.dts", "wb").write(b"".join(out))
    e = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", f"{work}/on.dts", "-c:a", "pcm_s32le", f"{work}/on_f.wav"], capture_output=True, text=True).stderr
    said = json.loads(subprocess.run([tool, "decode", f"{work}/on.dts", "-o", f"{work}/on_a.wav", "--format", "f32"], check=True, capture_output=True, text=True).stdout)
    y = np.rint(near.read(f"{work}/on_f.wav")[0] * 65536 / (1 << 32 - width)).astype(np.int64)
    x = np.rint(near.read(f"{work}/on_a.wav")[0] / 32768 * (1 << width - 1)).astype(np.int64)
    d = np.abs(x - y)
    print("  each channel: not equal %", (100 * (d > 0).mean(axis=0)).round(2), "largest", d.max(axis=0))
    print(f"{bits} bits: frames {len(out)}, extensions seen {said.get('extensions')}, samples {d.size}, not equal {100 * (d > 0).mean():.3f} %, largest difference {d.max()} steps", e[:200])
