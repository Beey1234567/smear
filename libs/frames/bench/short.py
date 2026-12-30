"""Whole jobs on short, simple clips, where starting the programs is a large part of the time. Files in memory, taking turns.
python3 short.py RUNS BBFRAMES [OTHER_BUILD...]
The clips are made here: ffmpeg's test pattern, slowly turning, 1280x720, 25 pictures per second, x264 crf 18."""
import os, shutil, statistics, subprocess, sys, time

runs, tools = int(sys.argv[1]), sys.argv[2:]
D = "/dev/shm/frames_short"
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
for pictures in (75, 25, 10):
    video, name = D + "/in.mp4", D + "/out/%05d.png"
    subprocess.run(FF + ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=25,rotate=0.1*t", "-frames:v", str(pictures), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", video], check=True)
    job = FF + ["-i", video, "-map", "0:v:0", "-fps_mode", "passthrough"]
    todo = {f"{t} {level}": [t, "png", "--level", level, video, "-o", name] for t in tools for level in ("fast", "small")}
    for level, pred in (("1", "up"), ("1", "none"), ("2", "none"), ("4", "up")):
        todo[f"ffmpeg -compression_level {level} -pred {pred}"] = job + ["-compression_level", level, "-pred", pred, name]
    todo["ffmpeg default"] = job + [name]
    parts = {
        "ffmpeg, decoding alone": job + ["-pix_fmt", "yuv420p", "-f", "rawvideo", "/dev/null"],
        "ffmpeg, first picture alone": job + ["-pix_fmt", "rgb24", "-frames:v", "1", "-c:v", "pam", "-f", "image2pipe", "-"],
        "ffprobe alone": ["ffprobe", "-v", "quiet", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt,color_space,color_range", video],
        "ffmpeg -version": ["ffmpeg", "-version"],
    }
    todo.update(parts)
    took, size, keys = {k: [] for k in todo}, {}, list(todo)
    for i in range(runs + 1):
        for k in keys[i % len(keys):] + keys[:i % len(keys)]:
            shutil.rmtree(D + "/out", ignore_errors=True)
            os.makedirs(D + "/out")
            t = time.perf_counter()
            subprocess.run(todo[k], check=True, stdout=subprocess.DEVNULL)
            t = time.perf_counter() - t
            files = [e.stat().st_size for e in os.scandir(D + "/out")]
            if len(files) != (0 if k in parts else pictures):
                sys.exit(f"{k}: {len(files)} files")
            size[k] = sum(files)
            if i:
                took[k].append(t)
    print(f"{pictures} pictures, {runs} runs, seconds, median (lowest to highest)")
    for k, v in took.items():
        print(f"  {k:38} {statistics.median(v):.3f} ({min(v):.3f} to {max(v):.3f})" + (f"  {size[k] / 1e6:.1f} MB" if size[k] else ""), flush=True)
shutil.rmtree(D)
