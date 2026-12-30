"""The exact filters in double precision, written from the formulas alone, and PSNR and SSIM against them.

A picture is scaled as V * picture * transposed(H), with one row of weights per output sample. The weights of a sample
are the filter at the distances to its neighbours, divided by their sum; for a smaller picture the filter is widened by
the ratio; beyond the edge the last sample repeats. Nothing is rounded: results are compared as they are, so even the
best possible 8 bit picture has only about 58.9 dB."""
import math
import numpy as np
from scipy import sparse
from scipy.ndimage import correlate1d


def sinc(x):
    return 1.0 if x == 0 else math.sin(math.pi * x) / (math.pi * x)


def keys(b, c):
    def f(x):
        x = abs(x)
        if x < 1:
            return ((12 - 9 * b - 6 * c) * x**3 + (-18 + 12 * b + 6 * c) * x**2 + 6 - 2 * b) / 6
        if x < 2:
            return ((-b - 6 * c) * x**3 + (6 * b + 30 * c) * x**2 + (-12 * b - 48 * c) * x + 8 * b + 24 * c) / 6
        return 0.0
    return f


FILTERS = {
    "bilinear": (1, lambda x: max(0.0, 1 - abs(x))),
    "bicubic": (2, keys(0, 0.5)),
    "lanczos": (3, lambda x: sinc(x) * sinc(x / 3) if abs(x) < 3 else 0.0),
}


def matrix(n_in, n_out, ratio, shift, name):
    """Weights for samples whose places are out: j + shift, in: i + shift (0.5: centre), on grids with this ratio."""
    reach, f = FILTERS[name]
    wide = max(1.0, ratio)
    rows, cols, vals = [], [], []
    for j in range(n_out):
        at = (j + shift) * ratio - shift
        lo, hi = math.ceil(at - reach * wide), math.floor(at + reach * wide)
        w = [f((i - at) / wide) for i in range(lo, hi + 1)]
        s = sum(w)
        for i, x in zip(range(lo, hi + 1), w):
            rows.append(j)
            cols.append(min(max(i, 0), n_in - 1))
            vals.append(x / s)
    return sparse.csr_matrix((vals, (rows, cols)), shape=(n_out, n_in))


# name: (bytes per sample, chroma divided by w, h, samples per pixel in the first plane, highest value)
FORMATS = {"yuv420p": (1, 2, 2, 1, 255), "yuv422p10le": (2, 2, 1, 1, 1023), "rgb24": (1, 0, 0, 3, 255), "gray": (1, 0, 0, 1, 255)}


def planes(fmt, w, h):
    """(width, height, samples per pixel, is chroma) of each plane."""
    _, dw, dh, n, _ = FORMATS[fmt]
    return [(w, h, n, False)] + ([((w + dw - 1) // dw, (h + dh - 1) // dh, 1, True)] * 2 if dw else [])


def frame_bytes(fmt, w, h):
    return sum(a * b * n for a, b, n, _ in planes(fmt, w, h)) * FORMATS[fmt][0]


class Exact:
    def __init__(self, fmt, size_in, size_out, name, place="left"):
        self.fmt, self.a, self.b = fmt, size_in, size_out
        self.m = []
        _, dw, dh, _, _ = FORMATS[fmt]
        rx, ry = size_in[0] / size_out[0], size_in[1] / size_out[1]
        for (wi, hi, _, c), (wo, ho, _, _) in zip(planes(fmt, *size_in), planes(fmt, *size_out)):
            sx = 0.25 if c and dw == 2 and place == "left" else 0.5
            self.m.append((matrix(wi, wo, rx, sx, name), matrix(hi, ho, ry, 0.5, name)))

    def read(self, raw, size):
        t = np.uint8 if FORMATS[self.fmt][0] == 1 else np.dtype("<u2")
        out, at = [], 0
        for w, h, n, _ in planes(self.fmt, *size):
            k = w * h * n * FORMATS[self.fmt][0]
            p = np.frombuffer(raw[at:at + k], t).reshape(h, w, n).astype(np.float64)
            out += [p[:, :, c] for c in range(n)]
            at += k
        return out

    def scale(self, raw):
        ps = self.read(raw, self.a)
        out = []
        for i, p in enumerate(ps):
            h, v = self.m[0 if self.fmt == "rgb24" else i]
            out.append((h @ (v @ p).T).T)
        # Values outside the range cannot be shown by any output.
        return [np.clip(p, 0, FORMATS[self.fmt][4]) for p in out]


G = np.exp(-np.arange(-5, 6) ** 2 / (2 * 1.5**2))
G /= G.sum()


def blur(x):
    return correlate1d(correlate1d(x, G, 0, mode="reflect"), G, 1, mode="reflect")[5:-5, 5:-5]


def ssim(a, b, top):
    """Wang and others 2004: Gaussian window of 11 samples, sigma 1.5, K1 0.01, K2 0.03."""
    c1, c2 = (0.01 * top) ** 2, (0.03 * top) ** 2
    ma, mb = blur(a), blur(b)
    va, vb, ab = blur(a * a) - ma * ma, blur(b * b) - mb * mb, blur(a * b) - ma * mb
    return float((((2 * ma * mb + c1) * (2 * ab + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))).mean())


def psnr(se, count, top):
    return 99.0 if se == 0 else 10 * math.log10(top * top * count / se)
