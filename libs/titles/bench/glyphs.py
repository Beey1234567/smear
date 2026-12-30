"""Compares the coverage of glyphs with FreeType, without hinting.
python3 glyphs.py PROBE [SEED] [FONT...]
Without fonts: six fonts, 334 glyphs of each (a random choice of those with a character, by SEED), in five sizes.
Two comparisons: with FreeType's picture at the same size, and with its picture at 8 times the size, where each square of
8 x 8 pixels is averaged. The second is closer to the true coverage, because FreeType rounds points to 1/64 pixel and cuts
curves into few pieces. The last column compares FreeType with itself in the same way.
Build PROBE with: blood build titles.probe.main --release -o probe"""
import ctypes, random, struct, subprocess, sys
from multiprocessing import Pool
import freetype as ft
import numpy as np

F = "/usr/share/fonts/truetype/"
FONTS = [F + "dejavu/DejaVuSans.ttf", F + "dejavu/DejaVuSerif-Bold.ttf", F + "liberation/LiberationSans-Regular.ttf", F + "liberation/LiberationSerif-Italic.ttf", F + "noto/NotoSans-Regular.ttf", F + "droid/DroidSansFallbackFull.ttf"]
SIZES = [13, 24, 47, 80, 160]
K = 8


def drawn(face, g, size, k):
    """Left, top and coverage of FreeType."""
    face.set_pixel_sizes(0, size * k)
    face.load_glyph(g, ft.FT_LOAD_NO_HINTING | ft.FT_LOAD_NO_BITMAP | ft.FT_LOAD_RENDER)
    s = face.glyph
    b = s.bitmap
    if not b.rows or not b.width:
        return None
    a = np.frombuffer(ctypes.string_at(b._FT_Bitmap.buffer, b.rows * b.pitch), np.uint8).reshape(b.rows, b.pitch)[:, :b.width].astype(float)
    l, t = s.bitmap_left, -s.bitmap_top
    if k == 1:
        return l, t, a
    x0, y0, x1, y1 = l // k, t // k, -(-(l + b.width) // k), -(-(t + b.rows) // k)
    q = np.zeros(((y1 - y0) * k, (x1 - x0) * k))
    q[t - y0 * k:t - y0 * k + b.rows, l - x0 * k:l - x0 * k + b.width] = a
    return x0, y0, q.reshape(y1 - y0, k, x1 - x0, k).mean((1, 3))


def differ(a, b):
    """Sum, count and largest of the differences on one sheet that holds both boxes."""
    both = [p for p in (a, b) if p is not None and p[2].size]
    if not both:
        return 0, 0, 0
    x0, y0 = min(p[0] for p in both), min(p[1] for p in both)
    d = np.zeros((max(p[1] + p[2].shape[0] for p in both) - y0, max(p[0] + p[2].shape[1] for p in both) - x0))
    for p in both:
        d[p[1] - y0:p[1] - y0 + p[2].shape[0], p[0] - x0:p[0] - x0 + p[2].shape[1]] += p[2] if p is a else -p[2]
    d = np.abs(d) / 2.55
    return d.sum(), d.size, d.max()


def work(job):
    probe, path, size, chosen = job
    face = ft.Face(path)
    raw = subprocess.run([probe, path, str(size)] + [str(g) for g in chosen], stdout=subprocess.PIPE, check=True).stdout
    at, rows = 0, []
    for g in chosen:
        l, t, w, h = struct.unpack_from("<iiII", raw, at)
        mine = (l, t, np.frombuffer(raw, np.uint8, w * h, at + 16).reshape(h, w).astype(float))
        at += 16 + w * h
        one, fine = drawn(face, g, size, 1), drawn(face, g, size, K)
        rows.append((path.split("/")[-1], g, size, differ(mine, one), differ(mine, fine), differ(one, fine)))
    assert at == len(raw)
    return rows


def main():
    probe, seed = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1
    fonts = sys.argv[3:] or FONTS
    random.seed(seed)
    jobs = []
    for path in fonts:
        have = sorted({g for _, g in ft.Face(path).get_chars() if g})
        chosen = sorted(random.sample(have, min(len(have), -(-2000 // len(fonts)))))
        jobs += [(probe, path, s, chosen) for s in SIZES]
    with Pool(4) as p:
        rows = [r for part in p.map(work, jobs, chunksize=1) for r in part]

    def tell(name, rows):
        texts = []
        for k, what in ((3, "FreeType"), (4, f"FreeType x{K}"), (5, f"FreeType against its x{K}")):
            v = [r[k] for r in rows]
            texts.append(f"{what}: mean {sum(x[0] for x in v) / sum(x[1] for x in v):.3f} %, largest {max(x[2] for x in v):.1f} %, above 8 %: {sum(x[2] > 8 for x in v)}")
        print(f"{name}, {len(rows)} pictures. " + "; ".join(texts), flush=True)

    for path in fonts:
        n = path.split("/")[-1]
        tell(n, [r for r in rows if r[0] == n])
    tell("all", rows)
    for r in sorted(rows, key=lambda r: -r[4][2])[:5]:
        print(f"  furthest from x{K}: {r[0]} glyph {r[1]} at {r[2]} pixels, {r[4][2]:.1f} %")


main()
