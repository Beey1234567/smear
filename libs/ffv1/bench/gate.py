"""The first gate: one core against ffmpeg on one thread, interleaved.

gate.py TRIAL MEDIA_DIR WORK_DIR(in memory) RUNS CLIP... ; a clip is NAME_8_420 or NAME_10_422, 24 frames are used.
ffmpeg's times are its processor time without that of reading the raw frames; ours are taken inside the program."""
import json, re, resource, subprocess, sys

trial, media, work, runs, clips = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5:]


def cpu(cmd):
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    r = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime, r


for clip in clips:
    bits = 8 if "_8_" in clip else 10
    pix, sy = ("yuv420p", 1) if bits == 8 else ("yuv422p10le", 0)
    size = 3110400 if bits == 8 else 8294400
    y, m, o = f"{work}/g.yuv", f"{work}/g.mkv", f"{work}/o.mkv"
    subprocess.run(f"head -c {size * 24} {media}/{clip}.yuv > {y}", shell=True, check=True)
    raw = f"taskset -c 1 ffmpeg -v error -y -threads 1 -f rawvideo -pix_fmt {pix} -s 1920x1080 -r 50 -i {y} -threads 1"
    got = dict(clip=clip, ff_enc=[], ff_dec=[], enc=[], dec=[], plain=[])
    for i in range(runs + 1):
        read = cpu(f"{raw} -f null -")[0]
        e = cpu(f"{raw} -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 16 {m}")[0] - read
        d = cpu(f"taskset -c 1 ffmpeg -v error -threads 1 -i {m} -f null -")[0]
        t = cpu(f"taskset -c 1 {trial} {y} 1920 1080 {bits} 1 {sy} 4 4 {o}")[1].stderr
        ours = [int(x) / 1000 for x in re.findall(r"ms (\d+)", t)]
        assert t.count("exact true") == 2, t
        if i:
            for k, v in zip(("ff_enc", "ff_dec", "enc", "dec", "plain"), [e, d] + ours):
                got[k].append(round(v, 3))
    # Without passthrough ffmpeg can repeat or drop frames. Any message counts: it hides damaged slices with the last frame.
    r = subprocess.run(f"ffmpeg -v error -i {o} -fps_mode passthrough -f rawvideo -pix_fmt {pix} - | cmp - {y}", shell=True, capture_output=True, text=True)
    assert r.returncode == 0 and not r.stdout + r.stderr, (r.stdout + r.stderr)[:500]
    size_of = lambda f: int(subprocess.run(["stat", "-c", "%s", f], capture_output=True, text=True).stdout)
    got.update(ff_bytes=size_of(m), bytes=size_of(o), ffmpeg_decodes_ours=True)
    mid = lambda k: sorted(got[k])[len(got[k]) // 2]
    print(json.dumps(got), flush=True)
    print(f"  encode {mid('ff_enc') / mid('enc'):.2f} x, decode {mid('ff_dec') / mid('dec'):.2f} x (plain decoder {mid('ff_dec') / mid('plain'):.2f} x), size {got['bytes'] / got['ff_bytes']:.4f}", flush=True)
