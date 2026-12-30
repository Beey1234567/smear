"""Times bbffv1 against ffmpeg, interleaved: speed.py BBFFV1 MEDIA_DIR WORK_DIR(in memory) OUT.jsonl RUNS JOB:CLIP ...

Jobs: encode; decode (each of three files of the clip by both programs); long (ffmpeg's default file of the clip four
times in a row); sizes (no times).
A round runs every command once, in an order that moves on by one each time; the first round only warms up. Raw frames and
files are in memory, old output is removed first, and decoded frames go to nothing on both sides. Each run is a line in
OUT.jsonl with its time, processor time and peak memory; the summary has median and range."""
import json, os, statistics, subprocess, sys, time

BB, M, W, OUT, RUNS = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]), sys.argv[4], int(sys.argv[5])
FF = "ffmpeg -nostdin -v error -y"
KIND = {"8_420": ("yuv420p", "yuv420p", 3110400, 96, 50), "8_422": ("yuv422p", "yuv422p", 4147200, 48, 30), "10_422": ("yuv422p10le", "yuv422p10", 8294400, 48, 50), "10_420": ("yuv420p10le", "yuv420p10", 6220800, 23, 60)}
# The quickest of the commands that opponent.py tries.
ENCODE = {8: ["-slices 4 -threads 4", "-slices 4 -threads 8", "-slices 9 -threads 8"], 10: ["-slices 30", "-slices 16 -coder 2", "-slices 16 -threads 4"]}
DECODE = ["-threads 5", "-threads 8", "-threads 4 -thread_type slice"]


def run(cmd, out=None):
    if out and os.path.exists(out):
        os.remove(out)
    t = time.perf_counter()
    r = subprocess.run(f"/usr/bin/time -q -f '%U %S %M' {cmd}", shell=True, capture_output=True, text=True)
    t = time.perf_counter() - t
    assert r.returncode == 0, (cmd, r.stderr[-500:])
    u, s, m = r.stderr.split()[-3:]
    return dict(wall=round(t, 4), cpu=round(float(u) + float(s), 2), mb=int(m) // 1024)


def compare(job, clip, commands):
    names, runs = list(commands), {k: [] for k in commands}
    for i in range(RUNS + 1):
        for j in range(len(names)):
            k = names[(i + j) % len(names)]
            r = run(*commands[k])
            if i:
                if commands[k][1:]:
                    r["bytes"] = os.path.getsize(commands[k][1])
                runs[k].append(r)
                with open(OUT, "a") as f:
                    f.write(json.dumps(dict(job=job, clip=clip, name=k, run=i, **r)) + "\n")
    ours = [k for k in names if k.startswith("bbffv1")][0]
    mid = {k: statistics.median(r["wall"] for r in runs[k]) for k in names}
    best = min((k for k in names if k != ours), key=mid.get)
    print(f"{job} {clip}: {mid[best] / mid[ours]:.2f} times as fast as [{best}]")
    for k in names:
        w = [r["wall"] for r in runs[k]]
        size = f", {runs[k][0]['bytes']} bytes" if "bytes" in runs[k][0] else ""
        print(f"  {k:44s} {mid[k]:.3f} s ({min(w):.3f} to {max(w):.3f}), cpu {statistics.median(r['cpu'] for r in runs[k]):.2f} s, {max(r['mb'] for r in runs[k])} MB{size}", flush=True)


for a in sys.argv[6:]:
    job, clip = a.split(":")
    name, kind = clip.split("_8_")[0].split("_10_")[0], clip[-6:] if "_10_" in clip else clip[-5:]
    pix, fmt, size, frames, rate = KIND[kind]
    bits = 10 if "10" in kind else 8
    frames = min(frames, os.path.getsize(f"{M}/{clip}.yuv") // size)
    y = f"{W}/{clip}.yuv"
    if not os.path.exists(y):
        for old in os.listdir(W):
            os.remove(f"{W}/{old}")
        subprocess.run(f"head -c {size * frames} {M}/{clip}.yuv > {y}", shell=True, check=True)
        assert os.path.getsize(y) == size * frames
    raw = f"-f rawvideo -pix_fmt {pix} -s 1920x1080 -r {rate} -i {y}"
    archive = "-c:v ffv1 -level 3 -g 1 -slicecrc 1"
    o = f"{W}/o.mkv"
    encode = lambda out: f"{BB} encode --size 1920x1080 --rate {rate} --format {fmt} {y} -o {out}"
    if job == "encode":
        c = {"bbffv1": (encode(o), o)}
        for s in ENCODE[bits]:
            c["ffmpeg " + s] = (f"{FF} {raw} {archive} {s} {o}", o)
        compare("encode", clip, c)
    elif job == "decode":
        a, b, d = f"{W}/ours.mkv", f"{W}/archive.mkv", f"{W}/default.mkv"
        run(encode(a), a)
        run(f"{FF} {raw} {archive} -slices 16 {b}", b)
        run(f"{FF} {raw} -c:v ffv1 {d}", d)
        for what, f in (("own file", a), ("ffmpeg's archive file", b), ("ffmpeg's default file", d)):
            assert subprocess.run(f"{BB} decode {f} -o - | cmp - {y}", shell=True).returncode == 0
            assert subprocess.run(f"{FF} -i {f} -fps_mode passthrough -f rawvideo - | cmp - {y}", shell=True).returncode == 0
            c = {"bbffv1": (f"{BB} decode {f} -o /dev/null",)}
            for s in DECODE:
                c["ffmpeg " + (s or "as it is")] = (f"{FF} {s} -i {f} -f null -",)
            compare(f"decode {what}", clip, c)
    elif job == "long":
        f = f"{W}/long.mkv"
        run(f"{FF} -stream_loop 3 {raw} -c:v ffv1 {f}", f)
        assert subprocess.run(f"{BB} decode {f} -o - | cmp - <(cat {y} {y} {y} {y})", shell=True, executable="/bin/bash").returncode == 0
        c = {"bbffv1": (f"{BB} decode {f} -o /dev/null",)}
        for s in DECODE:
            c["ffmpeg " + s] = (f"{FF} {s} -i {f} -f null -",)
        compare("decode ffmpeg's default file, 192 frames", clip, c)
        os.remove(f)
    elif job == "sizes":
        run(encode(o), o)
        n = os.path.getsize(o)
        r = dict(job="sizes", clip=clip, frames=frames, bbffv1=n)
        for s in ("-slices 16", "-slices 16 -coder 1", "-slices 16 -context 1", "-slices 4"):
            run(f"{FF} {raw} {archive} {s} {o}", o)
            r[s] = os.path.getsize(o)
        with open(OUT, "a") as f:
            f.write(json.dumps(r) + "\n")
        print(f"sizes {clip}: " + ", ".join(f"{k} {v} ({n / v:.4f})" for k, v in r.items() if k not in ("job", "clip", "frames")), flush=True)
