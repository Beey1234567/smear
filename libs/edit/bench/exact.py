"""Logo and fade against exact arithmetic in double precision, whole pictures through the tool.
python3 exact.py BBEDIT FOLDER          needs numpy; ffmpeg reads the logo, so that the PNG reader is checked too
The reference blends every pixel at full resolution, without any rounding; a colour sample is the mean of its four pixels."""
import subprocess, sys
import numpy as np

tool, folder = sys.argv[1:3]
bad = 0


def matrix(red, blue, full):
    ys, cs, low = (1, 1, 0) if full else (219 / 255, 224 / 255, 16)

    def f(rgb):
        r, g, b = (rgb[..., i].astype(np.float64) for i in range(3))
        y = red * r + (1 - red - blue) * g + blue * b
        return low + y * ys, 128 + (b - y) / (2 - 2 * blue) * cs, 128 + (r - y) / (2 - 2 * red) * cs

    return f


def logo_pixels(name):
    head = open(name, "rb").read(24)
    w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", name, "-pix_fmt", "rgba", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 4)


def split(b, w, h):
    c, d = (w + 1) // 2, (h + 1) // 2
    return b[: w * h].reshape(h, w), b[w * h : w * h + c * d].reshape(d, c), b[w * h + c * d :].reshape(d, c)


def judge(name, got, want):
    global bad
    far = max(float(np.abs(g - w).max()) for g, w in zip(got, want))
    steps = max(int(np.abs(g.astype(int) - np.floor(w + 0.5).astype(int)).max()) for g, w in zip(got, want))
    n = sum(int((g != np.floor(w + 0.5)).sum()) for g, w in zip(got, want))
    bad += steps > 1
    print(f"{name:52} most from exact {far:.4f}   from rounded {steps} step, in {n} of {sum(g.size for g in got)} samples", flush=True)


def edit(pic, w, h, *args):
    r = subprocess.run([tool, "--size", f"{w}x{h}", "--fps", "25", *args, "-", "-o", "-"], input=pic.tobytes(), capture_output=True)
    if r.returncode:
        sys.exit(r.stderr.decode())
    return np.frombuffer(r.stdout, np.uint8)


rng = np.random.default_rng(1)
for w, h, logo in [(1920, 1080, "logo_hd.png"), (3840, 2160, "logo_uhd.png"), (640, 360, "logo_hd.png"), (641, 361, "logo_hd.png")]:
    size = w * h + (w + 1) // 2 * ((h + 1) // 2) * 2
    clips = {"noise": rng.integers(0, 256, size, dtype=np.uint8), "black": np.zeros(size, np.uint8), "white": np.full(size, 255, np.uint8)}
    if (w, h) in [(1920, 1080), (3840, 2160)]:
        clips["bunny"] = np.fromfile(f"{folder}/bunny_{'hd' if w == 1920 else 'uhd'}.yuv", np.uint8, size)
    g = logo_pixels(f"{folder}/{logo}")
    for kind, full, space in [("bt709" if w >= 1280 else "bt601", False, []), ("bt2020", True, ["--matrix", "bt2020", "--range", "full"])]:
        m = matrix(*{"bt709": (0.2126, 0.0722), "bt601": (0.299, 0.114), "bt2020": (0.2627, 0.0593)}[kind], full)
        for clip, pic in clips.items():
            for x, y, op in [(w - g.shape[1] - 40, 40, 1.0), (33, 17, 0.63), (-51, h - 90, 0.8)]:
                # The logo on a canvas of the picture's size, opacity 0 around it.
                a = np.zeros((h + h % 2, w + w % 2))
                c = np.zeros((h + h % 2, w + w % 2, 3))
                y0, x0, y1, x1 = max(y, 0), max(x, 0), min(y + g.shape[0], h), min(x + g.shape[1], w)
                a[y0:y1, x0:x1] = g[y0 - y : y1 - y, x0 - x : x1 - x, 3] / 255 * op
                c[y0:y1, x0:x1] = g[y0 - y : y1 - y, x0 - x : x1 - x, :3]
                lay = m(c)
                there = np.zeros_like(a)
                there[:h, :w] = 1
                mean = lambda v: v.reshape(v.shape[0] // 2, 2, v.shape[1] // 2, 2).sum((1, 3))
                planes = split(pic, w, h)
                want = [((1 - a) * np.pad(planes[0], ((0, h % 2), (0, w % 2))) + a * lay[0])[:h, :w]]
                for i in (1, 2):
                    want.append(((mean(there) - mean(a)) * planes[i] + mean(a * lay[i])) / mean(there))
                got = split(edit(pic, w, h, *space, "--logo", f"{folder}/{logo}:{x}:{y}:{op}"), w, h)
                judge(f"logo {w}x{h} {kind} {clip} at {x},{y} opacity {op}", got, want)
            low = 0 if full else 16
            for spec, f in [("in:0:7f", 0.0), ("in:-", None), ("out:0:100f", 1.0)]:
                if f is None:
                    # The first picture of a clip is at time 0, so the later steps of a fade are looked at with three pictures.
                    three = np.concatenate([pic, pic, pic]) if w < 3840 else np.concatenate([pic, pic])
                    out = edit(three, w, h, *space, "--fade", "in:0:7f")
                    k = len(three) // size - 1
                    out, f, spec = out[k * size :], k / 7, f"in:0:7f picture {k}"
                else:
                    out = edit(pic, w, h, *space, "--fade", spec)
                want = [b + (p - float(b)) * f for p, b in zip(split(pic, w, h), (low, 128, 128))]
                judge(f"fade {w}x{h} {kind} {clip} {spec}", split(out, w, h), want)
print("WRONG" if bad else "all within 1 step")
sys.exit(bad > 0)
