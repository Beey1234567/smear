"""Quality of a GIF against the raw frames it was made from. Used by the other scripts; also: quality.py OUT.gif SRC.rgb W H

psnr    all pixels of all frames, one mean square error for the clip
worst   lowest PSNR of a single frame
soft    PSNR after a 5x5 binomial blur of both sides: what remains when the eye averages the dither pattern away (shows banding)
luma    PSNR of brightness alone (0.299 0.587 0.114)
oklab   mean square error in OkLab times 10000 (lower is better): the colour space ffmpeg's palette filters work in
oksoft  the same after the blur
ssim    ffmpeg's ssim filter, All
flicker mean change between neighbouring frames of the GIF at places where the source changes by at most 2 per channel (0 = calm)
"""
import re, subprocess, sys
import numpy as np

def frames(gif, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", gif, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)

def blur(x):
    x = x.astype(np.float32)
    for axis in (0, 1):
        p = np.pad(x, [(2, 2) if a == axis else (0, 0) for a in range(3)], mode="edge")
        n = x.shape[axis]
        t = [np.take(p, range(k, k + n), axis=axis) for k in range(5)]
        x = (t[0] + 4 * t[1] + 6 * t[2] + 4 * t[3] + t[4]) / 16
    return x

def oklab(x):
    x = x.astype(np.float32) / 255
    x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]], np.float32)
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]], np.float32)
    return np.cbrt(np.maximum(x @ m1.T, 0)) @ m2.T

def db(mse):
    return 99.0 if mse == 0 else float(10 * np.log10(255 * 255 / mse))

def measure(gif, src, w, h):
    s = np.fromfile(src, np.uint8).reshape(-1, h, w, 3)
    g = frames(gif, w, h)
    if len(g) != len(s):
        return dict(frames=len(g), expected=len(s), psnr=float("nan"), luma=float("nan"), oklab=float("nan"), oksoft=float("nan"), worst=float("nan"), soft=float("nan"), ssim=float("nan"), flicker=float("nan"))
    mse, soft, lum, ok, oks, flick, calm = [], [], [], [], [], 0.0, 0
    for i in range(len(s)):
        d = s[i].astype(np.int32) - g[i]
        mse.append(float((d * d).mean()))
        if i % 4 == 0:
            sb, gb = blur(s[i]), blur(g[i]); e = sb - gb; soft.append(float((e * e).mean()))
            y = d @ np.array([0.299, 0.587, 0.114]); lum.append(float((y * y).mean()))
            e = oklab(s[i]) - oklab(g[i]); ok.append(float((e * e).sum(axis=2).mean()) * 1e4)
            e = oklab(sb) - oklab(gb); oks.append(float((e * e).sum(axis=2).mean()) * 1e4)
        if i:
            still = (np.abs(s[i].astype(np.int16) - s[i - 1]).max(axis=2) <= 2)
            flick += float(np.abs(g[i].astype(np.int16) - g[i - 1])[still].sum()); calm += int(still.sum()) * 3
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "12", "-i", src,
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "12", "-i", "-", "-filter_complex", "[0][1]ssim", "-f", "null", "-"],
                       input=g.tobytes(), capture_output=True)
    ssim = float(re.search(rb"All:([0-9.]+)", r.stderr).group(1))
    return dict(frames=len(g), expected=len(s), psnr=db(np.mean(mse)), worst=db(max(mse)), soft=db(np.mean(soft)), luma=db(np.mean(lum)), oklab=float(np.mean(ok)), oksoft=float(np.mean(oks)), ssim=ssim,
                flicker=flick / calm if calm else 0.0)

if __name__ == "__main__":
    print(measure(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
