"""Raw 1080p frames to JPEG files: bbjpeg against libjpeg-turbo and ffmpeg, input and output in memory (tmpfs).
encode_speed.py BBJPEG TURBO OUT.json WORKDIR RUNS THREADS CLIP.yuv:WxH[:TURBO_QUALITY:BB_QUALITY:FFMPEG_Q] ...
After one warm-up round every command runs RUNS times, taking turns; old files are removed before each run and nothing else may run.
Reported: middle, least and most wall time, middle processor time and peak memory. Sizes and SSIM (ffmpeg's filter) are taken
from the files of the last round. TURBO is turbo.c, built against the libjpeg-turbo to compare with."""
import json, os, re, shutil, statistics, subprocess, sys, time

bb, turbo, out, work, runs, threads = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6]
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]


def once(cmd, folder, pin):
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    t = time.perf_counter()
    p = subprocess.Popen(cmd, stderr=subprocess.DEVNULL, preexec_fn=(lambda: os.sched_setaffinity(0, pin)) if pin else None)
    _, status, use = os.wait4(p.pid, 0)
    t = time.perf_counter() - t
    if status:
        sys.exit(f"failed: {cmd}")
    return t, use.ru_utime + use.ru_stime, use.ru_maxrss / 1024


def ssim(folder, raw, size):
    r = subprocess.run(["ffmpeg", "-nostdin", "-framerate", "25", "-i", folder + "/%05d.jpg", "-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", size,
                        "-framerate", "25", "-i", raw, "-lavfi", "[0][1]ssim", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"SSIM Y:([\d.]+).*All:([\d.]+)", r)
    return [float(m[1]), float(m[2])]


result = json.load(open(out)) if os.path.exists(out) else {}
pin = {0} if threads == "1" else None
for item in sys.argv[7:]:
    path, size, *q = item.split(":")
    tq, bq, fq = q or ("85", "85", "3")
    name = os.path.basename(path)[:-4]
    w, h = size.split("x")
    raw = f"{work}/{name}.yuv"
    shutil.copy(path, raw)
    raw_in = ["-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", size, "-i", raw, "-c:v", "mjpeg", "-q:v", fq, "-qmin", "1"]
    sides = {
        "bbjpeg": [bb, "encode", "--size", size, "--format", "yuv420p", "--quality", bq, "--threads", threads, raw, "-o", work + "/bb/%05d.jpg"],
        "libjpeg-turbo": [turbo, "encode", w, h, "yuv420p", tq, "420", threads, "0", raw, work + "/turbo"],
        "ffmpeg": FF + raw_in + ["-threads", threads if threads == "1" else "8", "-huffman", "default", work + "/ff/%05d.jpg"],
    }
    where = {"bbjpeg": "bb", "libjpeg-turbo": "turbo", "ffmpeg": "ff"}
    rows = {k: [] for k in sides}
    for i in range(runs + 1):
        for k, cmd in sides.items():
            r = once(cmd, f"{work}/{where[k]}", pin)
            if i:
                rows[k].append(r)
    entry = {}
    for k in sides:
        folder = f"{work}/{where[k]}"
        files = os.listdir(folder)
        entry[k] = {"command": " ".join(sides[k]), "wall": [round(r[0], 4) for r in rows[k]], "cpu": [round(r[1], 3) for r in rows[k]],
                    "peak_mb": round(max(r[2] for r in rows[k]), 1), "files": len(files), "bytes": sum(os.path.getsize(f"{folder}/{f}") for f in files), "ssim": ssim(folder, raw, size)}
        shutil.rmtree(folder)
    os.remove(raw)
    result.setdefault(f"threads {threads}", {})[name] = entry
    json.dump(result, open(out, "w"), indent=1)
    mid = {k: statistics.median(e["wall"]) for k, e in entry.items()}
    for k, e in entry.items():
        print(f"{name} t{threads} {k:14} {mid[k]:.3f} s ({min(e['wall']):.3f} to {max(e['wall']):.3f}), processor {statistics.median(e['cpu']):.2f} s, {e['peak_mb']:.0f} MB, "
              f"{e['bytes'] / 1e6:.2f} MB in {e['files']} files, SSIM {e['ssim'][0]:.5f} {e['ssim'][1]:.5f}, time against bbjpeg {mid[k] / mid['bbjpeg']:.2f}", flush=True)
