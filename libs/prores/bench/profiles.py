"""Size and quality of every profile against ffmpeg's encoders at the same size: profiles.py BBPRORES CLIPS_DIR OUT.txt
12 frames of six 1080p clips; ours gets the size of ffmpeg's file through --bitrate. PSNR is the average over the components, SSIM that of ffmpeg's filter in dB."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

tool, folder, out = sys.argv[1:4]
N = 12


def measure(mov, src):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", mov, *src, "-lavfi", "[0:v]split[a][b];[1:v]split[c][d];[a][c]psnr;[b][d]ssim", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.search(r"PSNR .*average:([\d.]+)", e).group(1)), float(re.search(r"SSIM .*All:[\d.]+ \(([\d.]+)\)", e).group(1))


def one(c):
    clip, name, number, enc = c
    t = tempfile.mkdtemp(dir="/dev/shm")
    raw = f"{t}/in.yuv"
    with open(f"{folder}/{clip}.yuv", "rb") as f, open(raw, "wb") as g:
        g.write(f.read(N * 1920 * 1080 * 4))
    src = ["-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-s", "1920x1080", "-r", "30", "-i", raw]
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *src, "-c:v", enc, "-profile:v", str(number), f"{t}/a.mov"], check=True)
    size = os.path.getsize(f"{t}/a.mov")
    subprocess.run([tool, "encode", "--size", "1920x1080", "--fps", "30", "--profile", name, "--threads", "1", "--bitrate", str(max(1, round(size * 8 / N * 30 / 1e6))), raw, "-o", f"{t}/b.mov"], check=True, capture_output=True)
    a, b = measure(f"{t}/a.mov", src), measure(f"{t}/b.mov", src)
    r = f"{name:6} {enc:10} {clip:10} {size / N / 1000:7.0f} kB a frame, ours {100 * (os.path.getsize(f'{t}/b.mov') / size - 1):+5.1f} %, PSNR {a[0]:.2f} {b[0] - a[0]:+.2f}, SSIM {a[1]:.2f} {b[1] - a[1]:+.2f}"
    shutil.rmtree(t)
    return r


jobs = [(c, n, k, e) for k, n in enumerate(["proxy", "lt", "422", "hq"]) for e in ("prores_ks", "prores_aw") for c in ("aspen", "kayak", "skater", "touchdown", "riverbed", "tractor")]
with ThreadPoolExecutor(3) as pool:
    lines = list(pool.map(one, jobs))
open(out, "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
