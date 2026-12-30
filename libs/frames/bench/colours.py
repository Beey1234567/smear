"""Check bbframes against ffmpeg for all 2^24 YUV values and for many widths.
Only even heights use this converter. Run with python3 colours.py BBFRAMES.
"""
import platform
import random
import subprocess
import sys
import tempfile
from pathlib import Path

tool = sys.argv[1]
arm = platform.machine().lower() in ("arm64", "aarch64")
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error"]


def extend(raw, w, h, padded):
    """Replicate the last sample of each plane to a wider row."""
    result = bytearray()
    at = 0
    for width, height, stride in [(w, h, padded)] + [((w + 1) // 2, h // 2, padded // 2)] * 2:
        for _ in range(height):
            row = raw[at:at + width]
            result.extend(row)
            result.extend(row[-1:] * (stride - width))
            at += width
    assert at == len(raw)
    return result


def differ(root, raw, w, h, space, rng):
    # On AArch64 the scalar rgb24 converter processes pairs and can
    # leave the last odd pixel unwritten. Give it a partner, keeping
    # the same scalar path (width not divisible by 16), then crop RGB.
    width, source = w, raw
    if arm and w % 2:
        width = w + (3 if w % 16 == 15 else 1)
        source = extend(raw, w, h, width)
    want = subprocess.check_output(FF + ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{width}x{h}",
                                         "-i", "-", "-vf", f"setparams=colorspace={space}:range={rng},format=rgb24",
                                         "-f", "rawvideo", "-"], input=source)
    if width != w:
        want = b"".join(want[i:i + w * 3] for i in range(0, len(want), width * 3))
    subprocess.run([tool, "png", "--size", f"{w}x{h}", "--format", f"yuv420p:{space}:{rng}",
                    "-", "-o", root / "%d.png"], input=raw, check=True)
    png = root / "1.png"
    got = subprocess.check_output(FF + ["-i", png, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    png.unlink()
    if len(want) != w * h * 3 or len(got) != len(want):
        return -1
    return 0 if want == got else sum(x != y for x, y in zip(want, got))


def all_colours():
    # An odd multiplier permutes the 22-bit numbers. Four successive
    # luma levels in each 2x2 block then cover all 24-bit triples.
    n = 2048 * 2048
    y, u, v = bytearray(n * 4), bytearray(n), bytearray(n)
    for i in range(n):
        a = (i * 2654435761) & (n - 1)
        u[i], v[i], base = a >> 14, (a >> 6) & 255, (a & 63) * 4
        j = (i // 2048) * 8192 + (i % 2048) * 2
        y[j], y[j + 1], y[j + 4096], y[j + 4097] = base, base + 1, base + 2, base + 3
    return y + u + v


rng = random.Random(1)
bad = 0
with tempfile.TemporaryDirectory(prefix="bbframes-colours-") as temp:
    root = Path(temp)
    raw = all_colours()
    for width in ([4096, 4098] if arm else [4096]):
        src = raw if width == 4096 else extend(raw, 4096, 4096, width)
        for space in ("unknown", "bt470bg", "smpte170m", "bt709", "bt2020nc"):
            for r in ("tv", "pc"):
                d = differ(root, src, width, 4096, space, r)
                bad += d != 0
                print(f"all 16777216 inputs, width {width}, {space} {r}: {d} bytes differ", flush=True)
    sizes = [(w, h) for w in list(range(1, 70)) + [127, 640, 641, 853, 854, 1366, 1918, 1919, 1920] for h in (2, 4, 38)]
    wrong = []
    for w, h in sizes:
        raw = rng.randbytes(w * h + (w + 1) // 2 * (h // 2) * 2)
        d = differ(root, raw, w, h, "bt709", "tv")
        if d:
            wrong.append((w, h, d))
    print(f"{len(sizes)} sizes with random colours: {len(wrong)} differ {wrong[:40]}")
sys.exit(1 if bad or wrong else 0)
