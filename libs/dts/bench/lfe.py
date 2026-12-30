"""The same LFE samples in frames of 8, 16 and 32 time steps must give the same sound: lfe.py BBDTS SPEC.txt WORK_DIR
Shows that ffmpeg 6.1.1 is not consistent for frames of 256 samples, and that bbdts is."""
import os, random, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import near, write

tool, text, work = sys.argv[1:4]
os.makedirs(work, exist_ok=True)
books = write.Books(text)
for low in (1, 2):
    r = random.Random(low)
    numbers = [r.randrange(256) for _ in range(low * 2 * 32)]
    out = {}
    for steps in (8, 16, 32):
        frames, at = [], 0
        while at < len(numbers):
            b, c = write.Bits(), write.Channel()
            c.bands = c.vectors = 2
            write.header(b, 1, steps, 0, 48000, low, history=0)
            b.put(steps // 8 - 1, 4)
            b.put(0, 3)
            write.set_header(b, [c], 0)
            for _ in range(steps // 8):
                b.put(0, 5)
                s = dict(predicted=[False] * 2, predictor=[0] * 2, abits=[0] * 2, tmode=[0] * 2, scales=[[0, 0]] * 2)
                write.side(books, b, [c], [s], 1)
                for v in numbers[at:at + 2 * low]:
                    b.put(v, 8)
                b.put(90, 8)
                at += 2 * low
                b.put(0xFFFF, 16)
            b.v += 95 << b.n - 60
            frames.append(b.bytes(96))
        path = f"{work}/lfe.dts"
        open(path, "wb").write(b"".join(frames))
        subprocess.run([tool, "decode", path, "-o", f"{work}/lfe_a.wav", "--format", "f32"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "dts", "-i", path, "-c:a", "pcm_f32le", f"{work}/lfe_f.wav"], check=True)
        out[steps] = [near.read(f"{work}/lfe_{n}.wav")[0][:, 1] for n in "af"]
    for k, name in enumerate(("bbdts", "ffmpeg")):
        n = min(len(out[s][k]) for s in out)
        print("interpolation by", 128 // low, name, "loudest", round(float(np.abs(out[32][k]).max()), 1), "largest difference to frames of 32 steps:",
              {s: round(float(np.abs(out[s][k][:n] - out[32][k][:n]).max()), 4) for s in (8, 16)})
