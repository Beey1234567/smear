"""Reads every PNG of bbframes back and compares it with what ffmpeg decodes from the video.
python3 check.py BBFRAMES MEDIA [CLIP,CLIP... | kinds]
Without the last word everything is checked. The parts can run at the same time.
Readers: ffmpeg, pngtopnm (libpng) and pngcheck. Besides the clips, short videos of other kinds are made: other pixel
formats, colour spaces, ranges, sizes, a rotated one, one with transparency, and --fps, --start, gray and rgba output."""
import glob, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

tool, media = os.path.abspath(sys.argv[1]), sys.argv[2]
PART = sys.argv[3] if len(sys.argv) > 3 else ""
D = "/dev/shm/frames_check" + PART
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
BPP = {"rgb24": 3, "rgba": 4, "gray": 1}
wrong = 0


def libpng(path):
    alpha = subprocess.run(["pngtopnm", "-alpha", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p = subprocess.run(["pngtopnm", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout
    return p, alpha.stdout if alpha.returncode == 0 else b""


def check(name, video, fmt="rgb24", fps=None, start=1, level="fast"):
    global wrong
    shutil.rmtree(D + "/o", ignore_errors=True)
    os.makedirs(D + "/o")
    subprocess.run([tool, "png", video, "--format", fmt, "--level", level, "--start", str(start)] + (["--fps", fps] if fps else []) + ["-o", D + "/o/%06d.png"], check=True)
    files = sorted(glob.glob(D + "/o/*"))
    want = subprocess.Popen(FF + ["-i", video] + (["-vf", "fps=" + fps] if fps else []) + ["-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", fmt, "-"], stdout=subprocess.PIPE)
    back = subprocess.Popen(FF + ["-start_number", str(start), "-i", D + "/o/%06d.png", "-f", "rawvideo", "-pix_fmt", fmt, "-"], stdout=subprocess.PIPE)
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", files[0]], stdout=subprocess.PIPE, check=True).stdout.decode().strip().split(","))
    size = w * h * BPP[fmt]
    n = bad = 0
    names = files[0].endswith(f"/{start:06d}.png") and files[-1].endswith(f"/{start + len(files) - 1:06d}.png")
    with ThreadPoolExecutor(4) as pool:
        for path, (pnm, alpha) in zip(files, pool.map(libpng, files)):
            a, b = want.stdout.read(size), back.stdout.read(size)
            tail = pnm[-(w * h * (1 if fmt == "gray" else 3)):]
            if fmt == "rgba":
                other = b"".join([a[k::4] for k in range(3)]) == b"".join([tail[k::3] for k in range(3)]) and alpha[-w * h:] == a[3::4]
            else:
                other = tail == a
            bad += not (len(a) == size and a == b and other)
            n += 1
    more = len(want.stdout.read()) + len(back.stdout.read())
    want.wait(), back.wait()
    said = subprocess.run("pngcheck -q " + D + "/o/*.png 2>&1 | grep -v 'zlib warning' | grep -v '^$' | head -3", shell=True, stdout=subprocess.PIPE).stdout.decode().strip()
    ok = bad == 0 and more == 0 and names and not said
    wrong += not ok
    print(f"{'ok   ' if ok else 'WRONG'} {name} {level}: {n} pictures {w}x{h} {fmt}, {bad} differ, {more} bytes left over, pngcheck {'says ' + said if said else 'finds nothing'}", flush=True)


os.makedirs(D, exist_ok=True)
for clip in () if PART == "kinds" else PART.split(",") if PART else ("pattern", "fractal", "noise", "screen", "steel", "bunny"):
    for level in ("fast", "small"):
        check(clip, f"{media}/{clip}.mp4", level=level)
if PART not in ("", "kinds"):
    shutil.rmtree(D, ignore_errors=True)
    print("ALL SAME" if wrong == 0 else f"{wrong} WRONG")
    sys.exit(wrong != 0)
SRC = ["-f", "lavfi", "-i", "testsrc2=s=642x362:r=25:d=1,noise=alls=6:allf=t"]
X = ["-c:v", "libx264", "-qp", "12"]
KINDS = {
    "yuv420p, no colour space named": ["-pix_fmt", "yuv420p"] + X,
    "bt709 limited range": ["-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_range", "tv"] + X,
    "bt709 full range": ["-vf", "scale=out_color_matrix=bt709:out_range=pc,format=yuv420p", "-colorspace", "bt709", "-color_range", "pc"] + X,
    "bt2020nc": ["-pix_fmt", "yuv420p", "-colorspace", "bt2020nc"] + X,
    "smpte240m (left to ffmpeg)": ["-pix_fmt", "yuv420p", "-colorspace", "smpte240m"] + X,
    "yuv420p10": ["-pix_fmt", "yuv420p10le"] + X,
    "yuv422p": ["-pix_fmt", "yuv422p"] + X,
    "yuv444p": ["-pix_fmt", "yuv444p"] + X,
    "yuvj420p in Motion JPEG": ["-pix_fmt", "yuvj420p", "-c:v", "mjpeg", "-q:v", "2"],
    "width not a multiple of 16, odd height": ["-vf", "crop=321:181:0:0:exact=1,format=yuv420p", "-c:v", "ffv1"],
    "odd width, even height": ["-vf", "crop=321:180:0:0:exact=1,format=yuv420p", "-c:v", "ffv1"],
    "one pixel high": ["-vf", "format=yuv444p,crop=300:1:0:0", "-c:v", "ffv1"],
    "gray": ["-pix_fmt", "gray", "-c:v", "ffv1"],
}
for name, args in KINDS.items():
    subprocess.run(FF + SRC + args + [D + "/t.mkv"], check=True)
    check(name, D + "/t.mkv")
subprocess.run(FF + SRC + ["-pix_fmt", "yuv420p"] + X + [D + "/t.mp4"], check=True)
subprocess.run(FF + ["-display_rotation", "90", "-i", D + "/t.mp4", "-c", "copy", D + "/r.mp4"], check=True)
check("rotated by 90 degrees", D + "/r.mp4")
check("--fps 10", D + "/t.mp4", fps="10")
check("--fps 30000/1001 --start 0", D + "/t.mp4", fps="30000/1001", start=0)
check("gray output", D + "/t.mp4", fmt="gray", start=990)
check("rgba output of an opaque video", D + "/t.mp4", fmt="rgba")
subprocess.run(FF + ["-f", "lavfi", "-i", "testsrc2=s=322x200:r=25:d=1:alpha=128,format=rgba", "-c:v", "ffv1", D + "/a.mkv"], check=True)
check("rgba output of a transparent video", D + "/a.mkv", fmt="rgba")
# Two streams joined, so that something changes in the middle.
BT709 = ["-pix_fmt", "yuv420p", "-colorspace", "bt709"]
for name, other, size in (
    ("nothing", BT709, "642x362"),
    ("the colour space", ["-pix_fmt", "yuv420p", "-colorspace", "smpte170m"], "642x362"),
    ("the range", BT709 + ["-color_range", "pc"], "642x362"),
    ("the pixel format", ["-pix_fmt", "yuv444p", "-colorspace", "bt709"], "642x362"),
    ("the size", BT709, "320x180"),
):
    with open(D + "/j.ts", "wb") as joined:
        for k, (args, s) in enumerate(((BT709, "642x362"), (other, size))):
            joined.write(subprocess.run(FF + ["-f", "lavfi", "-i", f"testsrc2=s={s}:r=25:d=1"] + args + X + ["-output_ts_offset", str(k), "-f", "mpegts", "-"], stdout=subprocess.PIPE, check=True).stdout)
    check(f"{name} changes in the middle", D + "/j.ts")
shutil.rmtree(D, ignore_errors=True)
print("ALL SAME" if wrong == 0 else f"{wrong} WRONG")
sys.exit(wrong != 0)
