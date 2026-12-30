"""What ffmpeg's ProRes encoders and decoder do with one clip and many settings.
opponent.py CLIPS_DIR NAME WxH RATE OUT.json [RUNS]; the raw clip is CLIPS_DIR/NAME.yuv (yuv422p10le)."""
import json, os, re, shutil, subprocess, sys
from run import interleaved

folder, name, size, rate, out = sys.argv[1:6]
runs = int(sys.argv[6]) if len(sys.argv) > 6 else 3
mem = "/dev/shm/opponent"
os.makedirs(mem, exist_ok=True)
raw = f"{mem}/in.yuv"
shutil.copyfile(f"{folder}/{name}.yuv", raw)
source = ["-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-s", size, "-r", rate, "-i", raw]
w, h = map(int, size.split("x"))
frames = os.path.getsize(raw) // (w * h * 4)

HQ = ["-profile:v", "3"]
# The slow search of prores_ks is run once only: it is three to five times slower than the others.
settings = {
    "aw t1": ["-c:v", "prores_aw", *HQ, "-threads", "1"],
    "aw auto": ["-c:v", "prores_aw", *HQ],
    "ks q1 t1": ["-c:v", "prores_ks", *HQ, "-q:v", "1", "-threads", "1"],
    "ks q1 auto": ["-c:v", "prores_ks", *HQ, "-q:v", "1"],
    "ks q2 t1": ["-c:v", "prores_ks", *HQ, "-q:v", "2", "-threads", "1"],
    "ks q2 auto": ["-c:v", "prores_ks", *HQ, "-q:v", "2"],
    "ks q2 slice": ["-c:v", "prores_ks", *HQ, "-q:v", "2", "-threads", "4", "-thread_type", "slice"],
    "ks q4 auto": ["-c:v", "prores_ks", *HQ, "-q:v", "4"],
}
slow = {"ks auto": ["-c:v", "prores_ks", *HQ]}


def psnr(mov):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", mov, *source, "-lavfi", "psnr", "-f", "null", "-"], stdin=subprocess.DEVNULL, capture_output=True, text=True).stderr
    m = re.search(r"PSNR y:([\d.inf]+) u:([\d.inf]+) v:([\d.inf]+) average:([\d.inf]+)", e)
    return [float(x) for x in m.groups()]


jobs = {}
for k, s in {**settings, **slow}.items():
    mov = f"{mem}/{k.replace(' ', '_')}.mov"
    jobs[k] = (["ffmpeg", "-v", "error", "-nostdin", "-y", *source, *s, mov], [mov])
r = {"clip": name, "size": size, "frames": frames, "encode": {**interleaved({k: jobs[k] for k in settings}, runs), **interleaved({k: jobs[k] for k in slow}, 1, 0)}}
for k in jobs:
    mov = jobs[k][1][0]
    r["encode"][k]["bytes"] = os.path.getsize(mov)
    r["encode"][k]["psnr"] = psnr(mov)

mov = f"{mem}/aw_t1.mov"
dec = {}
for t in [["1"], ["4", "slice"], ["4", "frame"], []]:
    flags = (["-threads", t[0]] if t else []) + (["-thread_type", t[1]] if len(t) > 1 else [])
    label = " ".join(t) if t else "auto"
    dec[label] = (["ffmpeg", "-v", "error", "-nostdin", "-y", *flags, "-i", mov, "-f", "rawvideo", "/dev/null"], [])
    dec[label + " null"] = (["ffmpeg", "-v", "error", "-nostdin", "-y", *flags, "-i", mov, "-f", "null", "-"], [])
r["decode"] = interleaved(dec, runs)
shutil.rmtree(mem)
json.dump(r, open(out, "w"), indent=1)
print(f"{name} {size} {frames} frames")
for k, x in r["encode"].items():
    print(f"  enc {k:14} {frames/x['median']:7.1f} fps  cpu {x['cpu']:6.2f} s  {x['bytes']/1e6:7.1f} MB  y {x['psnr'][0]:.2f} avg {x['psnr'][3]:.2f}  {x['rss']/1e6:.0f} MB mem  [{x['least']:.2f}-{x['most']:.2f}]")
for k, x in r["decode"].items():
    print(f"  dec {k:20} {frames/x['median']:7.1f} fps  cpu {x['cpu']:6.2f} s  {x['rss']/1e6:.0f} MB mem  [{x['least']:.2f}-{x['most']:.2f}]")
