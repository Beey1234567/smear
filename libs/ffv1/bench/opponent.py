"""Looks for the quickest ffmpeg commands: opponent.py MEDIA_DIR WORK_DIR(in memory) CLIP:FRAMES ...

Each command runs three times after one run to warm up; the median counts. The three quickest for each kind of picture
are the opponents in speed.py."""
import os, statistics, subprocess, sys, time

M, W = sys.argv[1], sys.argv[2]
KIND = {"8_420": ("yuv420p", 3110400), "10_422": ("yuv422p10le", 8294400)}
ENCODE = ["", "-slices 4 -threads 4", "-slices 4 -threads 8", "-slices 9 -threads 8", "-slices 16", "-slices 16 -threads 4", "-slices 16 -threads 5", "-slices 16 -threads 8",
          "-slices 16 -threads 4 -thread_type slice", "-slices 24", "-slices 24 -threads 8", "-slices 30", "-slices 64", "-slices 16 -context 1", "-slices 16 -coder 1", "-slices 16 -coder 2"]
DECODE = ["", "-threads 4 -thread_type frame", "-threads 4 -thread_type slice", "-threads 5", "-threads 8", "-threads 16"]


def median(cmd, out=None):
    t = []
    for i in range(4):
        if out and os.path.exists(out):
            os.remove(out)
        a = time.perf_counter()
        subprocess.run(cmd, shell=True, check=True, capture_output=True)
        t.append(time.perf_counter() - a)
    return statistics.median(t[1:])


for a in sys.argv[3:]:
    clip, frames = a.split(":")
    pix, size = next(v for k, v in KIND.items() if clip.endswith(k))
    y, o = f"{W}/opponent.yuv", f"{W}/opponent.mkv"
    subprocess.run(f"head -c {size * int(frames)} {M}/{clip}.yuv > {y}", shell=True, check=True)
    raw = f"ffmpeg -nostdin -v error -y -f rawvideo -pix_fmt {pix} -s 1920x1080 -r 50 -i {y} -c:v ffv1 -level 3 -g 1 -slicecrc 1"
    print(f"{clip}, {frames} frames", flush=True)
    for s in ENCODE:
        t = median(f"{raw} {s} {o}", o)
        print(f"  encode {s or 'as it is':44s} {t:.3f} s  {os.path.getsize(o)} bytes", flush=True)
    subprocess.run(f"{raw} -slices 16 {o}", shell=True, check=True)
    for s in DECODE:
        print(f"  decode {s or 'as it is':44s} {median(f'ffmpeg -nostdin -v error {s} -i {o} -f null -'):.3f} s", flush=True)
    os.remove(y), os.remove(o)
