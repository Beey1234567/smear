"""Looks for the quickest ffmpeg command that makes PNG files, with all files in memory.
python3 opponent.py BBFRAMES MEDIA OUT.json
First every level (1 to 9 and the default) with every -pred setting, once, on 60 raw pictures. The three quickest whose
files are at most 10 % larger than those of bbframes go on: with several thread counts and with the clip cut into parts
that run at once, on 120 raw pictures (three runs each) and as whole jobs from the video (two runs each)."""
import json, os, shutil, subprocess, sys, time

CLIPS = {"pattern": "1920x1080", "fractal": "1920x1080", "noise": "1920x1080", "screen": "1920x1080", "steel": "1920x800", "bunny": "1920x1080"}
PREDS = ["none", "sub", "up", "avg", "paeth", "mixed"]
SHM = "/dev/shm/frames_opponent"
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]


def clean():
    shutil.rmtree(SHM + "/out", ignore_errors=True)
    os.makedirs(SHM + "/out")


def size_of_files():
    return sum(e.stat().st_size for e in os.scandir(SHM + "/out"))


def commands(clip, frames, level, pred, threads=None, parts=1, video=None, rate=None, out=SHM + "/out"):
    """The ffmpeg commands for a clip in parts: from raw pictures, or from the video if it is given."""
    w, h = map(int, CLIPS[clip].split("x"))
    extra = ([] if level == "default" else ["-compression_level", level]) + (["-pred", pred] if pred else [])
    extra += ["-threads", str(threads)] if threads else []
    cmds = []
    for k in range(parts):
        a, b = frames * k // parts, frames * (k + 1) // parts
        if video:
            start = ["-ss", f"{(a - 0.5) / rate:.6f}"] if a else []
            source = start + ["-i", video, "-map", "0:v:0", "-fps_mode", "passthrough"]
        else:
            source = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", CLIPS[clip], "-skip_initial_bytes", str(a * w * h * 3), "-i", f"{SHM}/{clip}.rgb"]
        cmds.append(FF + source + (["-frames:v", str(b - a)] if parts > 1 or not video else []) + extra + ["-start_number", str(a + 1), out + "/%05d.png"])
    return cmds


def timed(cmds, frames):
    clean()
    t = time.perf_counter()
    ps = [subprocess.Popen(c) for c in cmds]
    if any([p.wait() for p in ps]):
        sys.exit("ffmpeg failed")
    t = time.perf_counter() - t
    if len(os.listdir(SHM + "/out")) != frames:
        sys.exit(f"{len(os.listdir(SHM + '/out'))} files instead of {frames}: {cmds}")
    return round(t, 4), size_of_files()


def middle(r):
    return sorted(r["seconds"])[len(r["seconds"]) // 2]


def rate_and_count(video):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", video], stdout=subprocess.PIPE, check=True).stdout.decode().strip().strip(",")
    n, d = map(int, p.split("/"))
    md5 = subprocess.run(FF + ["-i", video, "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "framecrc", "-"], stdout=subprocess.PIPE, check=True).stdout.decode()
    return n / d, sum(not l.startswith("#") for l in md5.splitlines())


def main(tool, media, out):
    os.makedirs(SHM, exist_ok=True)
    result = {}
    for clip, size in CLIPS.items():
        raw, video = f"{SHM}/{clip}.rgb", f"{SHM}/{clip}.mp4"
        shutil.copy(f"{media}/{clip}.mp4", video)
        subprocess.run(FF + ["-i", video, "-fps_mode", "passthrough", "-frames:v", "120", "-f", "rawvideo", "-pix_fmt", "rgb24", raw], check=True)
        clean()
        subprocess.run([tool, "png", "--size", size, raw, "-o", SHM + "/out/%05d.png"], check=True)
        ours120 = size_of_files()
        ours60 = sum(os.stat(f"{SHM}/out/{i:05d}.png").st_size for i in range(1, 61))
        rows = []
        for level, pred in [("default", None)] + [(str(l), p) for l in range(1, 10) for p in PREDS]:
            t, b = timed(commands(clip, 60, level, pred), 60)
            rows.append({"level": level, "pred": pred, "frames": 60, "seconds": [t], "bytes": b, "allowed": b <= 1.1 * ours60})
        best = sorted((r for r in rows if r["allowed"] and r["pred"]), key=middle)[:3]
        ways = []
        for b in best:
            for threads, parts in [(None, 1), (1, 1), (2, 1), (4, 1), (8, 1), (None, 2), (2, 2), (1, 4), (None, 4)]:
                r = [timed(commands(clip, 120, b["level"], b["pred"], threads, parts), 120) for _ in range(3)]
                ways.append({"level": b["level"], "pred": b["pred"], "threads": threads, "parts": parts, "frames": 120, "seconds": [x[0] for x in r], "bytes": r[0][1], "allowed": r[0][1] <= 1.1 * ours120})
        os.remove(raw)
        clean()
        subprocess.run([tool, "png", video, "-o", SHM + "/out/%05d.png"], check=True)
        rate, count = rate_and_count(video)
        ours = size_of_files()
        jobs = []
        for b in best:
            for threads, parts in [(None, 1), (2, 1), (4, 1), (None, 2), (1, 4), (None, 4)]:
                r = [timed(commands(clip, count, b["level"], b["pred"], threads, parts, video, rate), count) for _ in range(2)]
                jobs.append({"level": b["level"], "pred": b["pred"], "threads": threads, "parts": parts, "frames": count, "seconds": [x[0] for x in r], "bytes": r[0][1], "allowed": r[0][1] <= 1.1 * ours})
        os.remove(video)
        result[clip] = {"rate": rate, "count": count, "bbframes_bytes_60": ours60, "bbframes_bytes_120": ours120, "bbframes_bytes_job": ours, "settings": rows, "ways": ways, "jobs": jobs}
        print(f"{clip}: bbframes 60 pictures {ours60 / 1e6:.1f} MB; default {middle(rows[0]):.2f} s {rows[0]['bytes'] / 1e6:.1f} MB", flush=True)
        for r in sorted(rows, key=middle)[:5] + best:
            print(f"   {r['level']} {r['pred']}: {middle(r):.2f} s {r['bytes'] / 1e6:.1f} MB {'' if r['allowed'] else 'too large'}", flush=True)
        for what, rs in (("120 raw", ways), ("whole job", jobs)):
            for r in sorted((r for r in rs if r["allowed"]), key=middle)[:4]:
                print(f"      {what}, {r['level']} {r['pred']} threads {r['threads']} parts {r['parts']}: {middle(r):.3f} s", flush=True)
        json.dump(result, open(out, "w"), indent=0)
    shutil.rmtree(SHM, ignore_errors=True)
    print("OPPONENT DONE")


if __name__ == "__main__":
    main(*sys.argv[1:4])
