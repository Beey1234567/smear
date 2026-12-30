"""The timing of docs/prores.md for one clip: speed.py BBPRORES CLIPS_DIR NAME WxH RATE OUT.json [RUNS]

Every command runs once to warm up and then RUNS times (10), all in turn. Input and output are in /dev/shm, and an old output is removed before
every run. For every ffmpeg encoder our files get the size of its file through --bitrate, so that quality is compared at equal size."""
import json, os, re, shutil, subprocess, sys
from run import interleaved

tool, folder, name, size, rate, out = sys.argv[1:7]
runs = int(sys.argv[7]) if len(sys.argv) > 7 else 10
mem = "/dev/shm/speed"
shutil.rmtree(mem, ignore_errors=True)
os.makedirs(mem)
raw = f"{mem}/in.yuv"
shutil.copyfile(f"{folder}/{name}.yuv", raw)
source = ["-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-s", size, "-r", rate, "-i", raw]
w, h = map(int, size.split("x"))
frames = os.path.getsize(raw) // (w * h * 4)
a, b = map(int, (rate + "/1").split("/")[:2])
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]


def psnr(mov):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", mov, *source, "-lavfi", "psnr", "-f", "null", "-"], stdin=subprocess.DEVNULL, capture_output=True, text=True).stderr
    return [float(x) for x in re.search(r"PSNR y:([\d.inf]+) u:([\d.inf]+) v:([\d.inf]+) average:([\d.inf]+)", e).groups()]


def theirs(key, *args):
    f = f"{mem}/{key}.mov"
    return ([*FF, *source, *args, f], [f])


def ours(key, *args):
    f = f"{mem}/{key}.mov"
    return ([tool, "encode", "--size", size, "--fps", rate, *args, raw, "-o", f], [f])


KS = ["-c:v", "prores_ks", "-profile:v", "3"]
opponents = {"ks_q2": [*KS, "-q:v", "2"], "ks_q4": [*KS, "-q:v", "4"], "aw": ["-c:v", "prores_aw", "-profile:v", "3"]}
encode, sizes = {}, {}
for k, args in opponents.items():
    encode[f"ffmpeg {k}"] = theirs(k, *args)
    subprocess.run(encode[f"ffmpeg {k}"][0], check=True)
    sizes[k] = os.path.getsize(f"{mem}/{k}.mov")
    encode[f"ours at {k}"] = ours(f"our_{k}", "--bitrate", str(round(sizes[k] * 8 / frames * a / b / 1e6)))
encode["ffmpeg ks_q2, 1 thread"] = theirs("ks_q2_1", *opponents["ks_q2"], "-threads", "1")
encode["ours at ks_q2, 1 thread"] = ours("our_ks_q2_1", *encode["ours at ks_q2"][0][6:8], "--threads", "1")

r = {"clip": name, "size": size, "frames": frames, "encode": interleaved(encode, runs)}
for k, (_, f) in encode.items():
    r["encode"][k]["bytes"] = os.path.getsize(f[0])
    r["encode"][k]["psnr"] = psnr(f[0])

mov = f"{mem}/aw.mov"
decode = {}
for k, flags in {"auto": [], "4 slices": ["-threads", "4", "-thread_type", "slice"], "4 frames": ["-threads", "4", "-thread_type", "frame"], "1 thread": ["-threads", "1"]}.items():
    decode[f"ffmpeg {k}"] = ([*FF, *flags, "-i", mov, "-f", "rawvideo", "/dev/null"], [])
decode["ours"] = ([tool, "decode", mov, "-o", "/dev/null"], [])
decode["ours 1 thread"] = ([tool, "decode", mov, "--threads", "1", "-o", "/dev/null"], [])
f = f"{mem}/out.yuv"
decode["ffmpeg auto, to a file"] = ([*FF, "-i", mov, "-f", "rawvideo", f], [f])
decode["ours, to a file"] = ([tool, "decode", mov, "-o", f], [f])
for x in list(encode.values()):
    if x[1][0] != mov and os.path.exists(x[1][0]):
        os.remove(x[1][0])
r["decode"] = interleaved(decode, runs)
shutil.rmtree(mem)
json.dump(r, open(out, "w"), indent=1)
print(name)
for part in ("encode", "decode"):
    for k, x in r[part].items():
        more = f" {x['bytes']/1e6:7.1f} MB {x['psnr'][3]:.2f} dB" if part == "encode" else ""
        print(f"  {k:26} {x['median']:.3f} s ({x['least']:.3f} to {x['most']:.3f}) {frames/x['median']:6.1f} fps cpu {x['cpu']:.2f} mem {x['rss']/1e6:.0f} MB{more}")
