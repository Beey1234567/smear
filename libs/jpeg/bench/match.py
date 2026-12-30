"""The lowest quality of bbjpeg whose SSIM, for luma and for all planes, is not below that of libjpeg-turbo at a given quality, over a whole clip.
match.py BBJPEG TURBO WORKDIR TURBO_QUALITY CLIP.yuv:WxH ...     prints CLIP.yuv:WxH:TURBO_QUALITY:BB_QUALITY for encode_speed.py"""
import os, re, shutil, subprocess, sys
bb, turbo, work, tq = sys.argv[1:5]
def ssim(folder, raw, size):
    r = subprocess.run(["ffmpeg", "-nostdin", "-framerate", "25", "-i", folder + "/%05d.jpg", "-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", size, "-framerate", "25", "-i", raw, "-lavfi", "[0][1]ssim", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"SSIM Y:([\d.]+).*All:([\d.]+)", r)
    return float(m[1]), float(m[2])
for item in sys.argv[5:]:
    raw, size = item.split(":")
    w, h = size.split("x")
    d = f"{work}/{os.path.basename(raw)}"
    os.makedirs(d + "/t"); os.makedirs(d + "/b")
    subprocess.run([turbo, "encode", w, h, "yuv420p", tq, "420", "4", "0", raw, d + "/t"], check=True)
    want, best = ssim(d + "/t", raw, size), None
    for q in range(int(tq) + 3, 0, -1):
        subprocess.run([bb, "encode", "--size", size, "--format", "yuv420p", "--quality", str(q), raw, "-o", d + "/b/%05d.jpg"], check=True)
        got = ssim(d + "/b", raw, size)
        if got[0] < want[0] or got[1] < want[1]: break
        best = q
    print(f"{raw}:{size}:{tq}:{best}", flush=True)
    shutil.rmtree(d)
