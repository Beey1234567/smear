"""Smaller comparisons, ten runs each after a warm-up, taking turns: RGB frames, one large picture, and a whole video.
others.py BBJPEG TURBO DJPEG WORKDIR CLIP.yuv(1920x1080) FILM START"""
import os, resource, shutil, statistics, subprocess, sys, time
bb, turbo, djpeg, work, clip, film, start = sys.argv[1:8]
shutil.rmtree(work, ignore_errors=True); os.makedirs(work + "/o")
ff = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
subprocess.run(ff + ["-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", "1920x1080", "-i", clip, "-frames:v", "120", "-pix_fmt", "rgb24", "-f", "rawvideo", work + "/x.rgb"], check=True)
subprocess.run(ff + ["-ss", start, "-i", film, "-map", "0:v:0", "-an", "-c", "copy", "-frames:v", "360", work + "/x.mp4"], check=True)
subprocess.run(ff + ["-f", "rawvideo", "-pix_fmt", "yuvj420p", "-s", "1920x1080", "-i", clip, "-frames:v", "1", "-vf", "scale=6000:4000", "-pix_fmt", "rgb24", "-f", "rawvideo", work + "/big.rgb"], check=True)
subprocess.run([bb, "encode", "--size", "6000x4000", "--format", "rgb24", work + "/big.rgb", "-o", work + "/big.jpg"], check=True)
o = work + "/o/%05d.jpg"
raw = lambda s, *more: [bb, "encode", "--size", "1920x1080", "--format", "rgb24", "--subsampling", s, work + "/x.rgb", "-o", o]
groups = {
    "120 RGB frames of 1080p, 4:2:0": {"bbjpeg": raw("420"), "libjpeg-turbo": [turbo, "encode", "1920", "1080", "rgb24", "85", "420", "4", "0", work + "/x.rgb", work + "/o"]},
    "120 RGB frames of 1080p, 4:4:4": {"bbjpeg": raw("444"), "libjpeg-turbo": [turbo, "encode", "1920", "1080", "rgb24", "85", "444", "4", "0", work + "/x.rgb", work + "/o"]},
    "one RGB picture of 24 megapixels to JPEG": {"bbjpeg": [bb, "encode", "--size", "6000x4000", "--format", "rgb24", work + "/big.rgb", "-o", o], "libjpeg-turbo, one thread": [turbo, "encode", "6000", "4000", "rgb24", "85", "420", "1", "0", work + "/big.rgb", work + "/o"]},
    "that JPEG, with restart markers, to PPM": {"bbjpeg": [bb, "decode", work + "/big.jpg", "-o", work + "/o"], "djpeg": [djpeg, "-outfile", work + "/o/x.ppm", work + "/big.jpg"]},
    "360 frames from an H.264 film to JPEG files": {
        "ffmpeg | bbjpeg": ["sh", "-c", f"ffmpeg -v error -nostdin -i {work}/x.mp4 -fps_mode passthrough -pix_fmt yuv420p -f rawvideo - | {bb} encode --size 1920x1080 --format yuv420p - -o {o}"],
        "ffmpeg alone": ff + ["-i", work + "/x.mp4", "-fps_mode", "passthrough", "-c:v", "mjpeg", "-strict", "unofficial", "-pix_fmt", "yuv420p", "-qmin", "1", "-q:v", "2", "-huffman", "default", o]},
}
for name, sides in groups.items():
    t = {s: [] for s in sides}
    for i in range(11):
        for s, c in sides.items():
            shutil.rmtree(work + "/o"); os.makedirs(work + "/o")
            a = time.perf_counter(); subprocess.run(c, check=True, stderr=subprocess.DEVNULL); a = time.perf_counter() - a
            if i: t[s].append(a)
    own = statistics.median(list(t.values())[0])
    for s, v in t.items(): print(f"{name}: {s} {statistics.median(v):.3f} s ({min(v):.3f} to {max(v):.3f}), {statistics.median(v) / own:.2f}", flush=True)
shutil.rmtree(work)
