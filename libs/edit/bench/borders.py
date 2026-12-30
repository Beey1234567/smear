"""Border colours against ffmpeg: python3 borders.py BBEDIT FFMPEG COUNT       random colours, as the pad filter makes them
ffmpeg is told the matrix of the picture; versions that do not look at it always use BT.601, and that shows here."""
import random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

tool, ff, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
r = random.Random(4)
colours = [(0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255)] + [tuple(r.randrange(256) for _ in range(3)) for _ in range(count)]
pic = bytes(16 * 16 * 3 // 2)


def one(job):
    c, name, space = job
    h = "%02x%02x%02x" % c
    a = subprocess.run([tool, "--size", "16x16", "--fps", "1", "--matrix", name, "--pad", f"32x16+0+0:#{h}", "-", "-o", "-"], input=pic, capture_output=True).stdout
    b = subprocess.run([ff, "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "16x16", "-i", "-", "-vf", f"setparams=colorspace={space}:range=tv,pad=32:16:0:0:0x{h}", "-f", "rawvideo", "-"], input=pic, capture_output=True).stdout
    t = lambda x: (x[31], x[32 * 16 + 15], x[32 * 16 + 16 * 8 + 15])
    return name, h, t(a), t(b)


with ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(one, [(c, *m) for m in [("bt601", "smpte170m"), ("bt709", "bt709")] for c in colours]))
for name in ("bt601", "bt709"):
    mine = [x for x in rows if x[0] == name]
    off = [x for x in mine if x[2] != x[3]]
    far = max(abs(p - q) for x in mine for p, q in zip(x[2], x[3]))
    print(f"{name}: {len(mine) - len(off)} of {len(mine)} colours equal, largest difference {far}", *(f"#{h}: {p}, ffmpeg {q};" for _, h, p, q in off[:4]))
