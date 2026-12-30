"""Looks for the fastest command of the opponents for raw 1080p frames: opponents.py TURBO WORKDIR CLIP.yuv WxH RUNS
Prints the middle time, size and SSIM of each; the sides take turns."""
import os, shutil, statistics, sys
sys.argv, own = [sys.argv[0], "-", "-", "/nonexistent", "-", "0", "4"], sys.argv[1:]
from encode_speed import once, ssim
turbo, work, clip, size, runs = own[0], own[1], own[2], own[3], int(own[4])
raw = work + "/x.yuv"
shutil.copy(clip, raw)
w, h = size.split("x")
bytes_, frame = os.path.getsize(raw), int(w) * int(h) * 3 // 2
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", size]
sides = {}
for q in ("1", "2", "3"):
    for huff in ("default", "optimal"):
        for t in ("1", "4", "8", None):
            if t != "8" and (q != "2"): continue
            sides[f"ffmpeg -q:v {q} -huffman {huff}" + (f" -threads {t}" if t else "")] = FF + ["-i", raw, "-c:v", "mjpeg", "-qmin", "1", "-q:v", q, "-huffman", huff] + (["-threads", t] if t else []) + [work + "/o/%05d.jpg"]
part = bytes_ // frame // 4
sides["ffmpeg -q:v 2 -huffman default, 4 processes for a quarter each"] = ["sh", "-c", " & ".join(" ".join(FF + ["-skip_initial_bytes", str(i * part * frame), "-i", raw, "-frames:v", str(part), "-c:v", "mjpeg", "-qmin", "1", "-q:v", "2", "-huffman", "default", "-threads", "1", "-start_number", str(1 + i * part), work + "/o/%05d.jpg"]) for i in range(4)) + " & wait"]
for t in ("4", "8"):
    for o in ("0", "1"):
        sides[f"libjpeg-turbo, {t} threads, " + ("fitted" if o == "1" else "standard") + " Huffman tables"] = [turbo, "encode", w, h, "yuv420p", "85", "420", t, o, raw, work + "/o"]
times = {k: [] for k in sides}
for i in range(runs + 1):
    for k, c in sides.items():
        t = once(c, work + "/o", None)[0]
        if i: times[k].append(t)
        else: times[k] = []
for k, c in sides.items():
    once(c, work + "/o", None)
    n = os.listdir(work + "/o")
    s = ssim(work + "/o", raw, size)
    print(f"{k}: {statistics.median(times[k]):.3f} s ({min(times[k]):.3f} to {max(times[k]):.3f}), {len(n)} files, {sum(os.path.getsize(work + '/o/' + f) for f in n) / 1e6:.1f} MB, SSIM {s[0]:.5f} {s[1]:.5f}", flush=True)
shutil.rmtree(work)
