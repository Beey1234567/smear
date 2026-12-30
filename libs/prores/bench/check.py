"""Compares bbprores with ffmpeg on many small files, four at a time.

check.py decode BBPRORES OUT.txt [CLIPS]   files that ffmpeg's encoders make: our samples against those of ffmpeg's decoder
check.py encode BBPRORES OUT.txt [CLIPS]   our files: ffmpeg decodes them without a message, with the right number of frames, length,
                                           size and colours, and to the same samples as our decoder

CLIPS is a folder with skater.yuv and riverbed.yuv (1920x1080, yuv422p10le); parts of them are used as real pictures."""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

mode, tool, out = sys.argv[1:4]
clips = sys.argv[4] if len(sys.argv) > 4 else None
FRAMES = 4
FF = ["ffmpeg", "-hide_banner", "-nostdin", "-y"]


def run(cmd):
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    return p.returncode, p.stderr.strip()


def must(cmd):
    code, err = run(cmd)
    if code:
        raise RuntimeError(f"status {code}: " + " ".join(cmd) + ": " + err[-300:])


def source(content, w, h, fmt):
    """ffmpeg's arguments for FRAMES pictures of one kind."""
    if content in ("skater", "riverbed"):
        x, y = min(700, 1920 - w), min(400, 1080 - h)
        return ["-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-s", "1920x1080", "-r", "25", "-i", f"{clips}/{content}.yuv", "-vf", f"crop={w}:{h}:{x}:{y}:exact=1,format={fmt}" if w % 2 == 0 else f"scale=in_range=tv,format=yuv444p10le,crop={w}:{h}:{x}:{y}:exact=1,format={fmt}"]
    # The sources cannot make all sizes, so a part of a larger picture is cut out.
    W, H = max(w + w % 2, 16), max(h + h % 2, 16)
    kinds = {
        "pattern": f"testsrc2=s={W}x{H}:r=25,format=yuv444p10le",
        "noise": f"nullsrc=s={W}x{H}:r=25,format=yuv444p10le,geq=lum='random(1)*1023':cb='random(2)*1023':cr='random(3)*1023'",
        "edges": f"nullsrc=s={W}x{H}:r=25,format=yuv444p10le,geq=lum='1023*mod(floor(X/3)+floor(Y/5)+N,2)':cb='1023*mod(floor(X/2)+floor(Y/7),2)':cr='1023*mod(floor(Y/3),2)'",
        "black": f"color=black:s={W}x{H}:r=25,format=yuv444p10le",
        "slope": f"nullsrc=s={W}x{H}:r=25,format=yuv444p10le,geq=lum='64+876*X/W':cb='64+896*Y/H':cr='64+896*(X+Y)/(W+H)'",
    }
    return ["-f", "lavfi", "-i", f"{kinds[content]},crop={w}:{h}:0:0:exact=1,format={fmt}"]


def apart(a, b, scale):
    """The largest difference in steps of 10 bit, and how many samples are more than one step apart."""
    x, y = np.fromfile(a, "<u2").astype(np.int32), np.fromfile(b, "<u2").astype(np.int32)
    if x.size != y.size:
        return f"{x.size} samples against {y.size}", 0
    d = np.abs(x - y)
    return int(d.max()) / scale, float((d > scale).mean())


def decode_case(c):
    name, content, w, h, fmt, args = c
    t = tempfile.mkdtemp(dir="/dev/shm")
    try:
        must([*FF, "-v", "error", *source(content, w, h, fmt), "-frames:v", str(FRAMES), *args, f"{t}/a.mov"])
        fmt2 = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=pix_fmt", "-of", "csv=p=0", f"{t}/a.mov"], capture_output=True, text=True).stdout.strip()
        must([*FF, "-v", "error", "-i", f"{t}/a.mov", "-f", "rawvideo", "-pix_fmt", fmt2, f"{t}/ff.yuv"])
        bits = "12" if "12" in fmt2 else "10"
        code, err = run([tool, "decode", f"{t}/a.mov", "--bits", bits, "-o", f"{t}/our.yuv"])
        if code:
            return name, "WRONG " + err[-200:]
        most, share = apart(f"{t}/ff.yuv", f"{t}/our.yuv", 4 if bits == "12" else 1)
        if isinstance(most, str):
            return name, "WRONG " + most + " " + fmt2
        return name, f"{'ok' if most <= 2 else 'WRONG'} {fmt2} largest difference {most:g}, more than one step {share:.2e}"
    except RuntimeError as e:
        return name, "NO FILE " + str(e).split(": ffmpeg")[0].replace("\n", " ")
    finally:
        shutil.rmtree(t)


TAGS = {"bt709": ("bt709", "bt709", "bt709"), "bt601-525": ("smpte170m", "bt709", "smpte170m"), "bt601-625": ("smpte170m", "bt709", "bt470bg"),
        "bt2020": ("bt2020nc", "bt709", "bt2020"), "pq": ("bt2020nc", "smpte2084", "bt2020"), "hlg": ("bt2020nc", "arib-std-b67", "bt2020")}


def encode_case(c):
    name, content, w, h, profile, colour, fps, extra = c
    t = tempfile.mkdtemp(dir="/dev/shm")
    fmt = "yuv444p10le" if profile == "4444" else "yuv422p10le"
    try:
        must([*FF, "-v", "error", *source(content, w, h, fmt), "-frames:v", str(FRAMES), "-f", "rawvideo", f"{t}/in.yuv"])
        code, err = run([tool, "encode", "--size", f"{w}x{h}", "--fps", fps, "--profile", profile, "--color", colour, *extra, f"{t}/in.yuv", "-o", f"{t}/a.mov"])
        if code:
            return name, "WRONG " + err[-200:]
        faults = []
        s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", f"{t}/a.mov"], capture_output=True, text=True).stdout)["streams"][0]
        want = {"width": w, "height": h, "nb_read_frames": str(FRAMES), "nb_frames": str(FRAMES), "field_order": "progressive", "codec_name": "prores",
                "codec_tag_string": {"proxy": "apco", "lt": "apcs", "422": "apcn", "hq": "apch", "4444": "ap4h"}[profile],
                "color_space": TAGS[colour][0], "color_transfer": TAGS[colour][1], "color_primaries": TAGS[colour][2]}
        for k, v in want.items():
            if s.get(k) != v:
                faults.append(f"{k} is {s.get(k)}, not {v}")
        a, b = (fps.split("/") + ["1"])[:2]
        if abs(float(s["duration"]) - FRAMES * int(b) / int(a)) > 0.001:
            faults.append(f"duration {s['duration']}")
        if s["r_frame_rate"] != f"{a}/{b}":
            faults.append(f"rate {s['r_frame_rate']}")
        bits = "12" if "12" in s["pix_fmt"] else "10"
        code, err = run([*FF, "-v", "warning", "-i", f"{t}/a.mov", "-f", "null", "-"])
        must([*FF, "-v", "error", "-i", f"{t}/a.mov", "-f", "rawvideo", "-pix_fmt", s["pix_fmt"], f"{t}/ff.yuv"])
        if code or err:
            faults.append("ffmpeg says: " + err[-200:].replace("\n", " "))
        must([tool, "decode", f"{t}/a.mov", "--bits", bits, "-o", f"{t}/our.yuv"])
        most, _ = apart(f"{t}/ff.yuv", f"{t}/our.yuv", 4 if bits == "12" else 1)
        if isinstance(most, str) or most > 2:
            faults.append(f"difference to ffmpeg's samples: {most}")
        x = np.fromfile(f"{t}/in.yuv", "<u2").astype(np.float64)
        must([tool, "decode", f"{t}/a.mov", "-o", f"{t}/our.yuv"])
        y = np.fromfile(f"{t}/our.yuv", "<u2").astype(np.float64)
        e = ((x - y) ** 2).mean()
        psnr = 10 * np.log10(1023 ** 2 / e) if e > 0 else 99
        size = os.path.getsize(f"{t}/a.mov") // FRAMES
        return name, ("WRONG " + "; ".join(faults) if faults else "ok") + f" difference {most} psnr {psnr:.1f} dB, {size} bytes for a frame"
    except RuntimeError as e:
        return name, "WRONG " + str(e).replace("\n", " ")
    finally:
        shutil.rmtree(t)


real = ["skater", "riverbed"] if clips else []
cases = []
if mode == "decode":
    sizes = [(128, 64), (176, 144), (720, 486), (1280, 720), (1920, 1080), (130, 66), (98, 50), (16, 16), (854, 480), (17, 19), (355, 113)]
    kinds = ["pattern", "noise", "edges", "slope"] + real
    # Every encoder and profile, with sizes and pictures in turn.
    k = 0
    for enc, profiles, fmt in [("prores_ks", ["proxy", "lt", "standard", "hq"], "yuv422p10le"), ("prores_aw", ["0", "1", "2", "3"], "yuv422p10le"),
                               ("prores_ks", ["4444", "4444xq"], "yuv444p10le"), ("prores_aw", ["4", "5"], "yuv444p10le"),
                               ("prores_ks", ["4444", "4444xq"], "yuva444p10le"), ("prores_aw", ["4"], "yuva444p10le")]:
        for p in profiles:
            for field in ["", "tff", "bff"]:
                for i in range(4):
                    w, h = sizes[k % len(sizes)]
                    # prores_aw takes no odd sizes.
                    if enc == "prores_aw":
                        w, h = w + w % 2, h + h % 2
                    content = kinds[(k + k // len(sizes)) % len(kinds)]
                    k += 1
                    args = ["-c:v", enc, "-profile:v", p]
                    if field:
                        args += ["-flags", "+ildct", "-top", "1" if field == "tff" else "0"]
                    if fmt.startswith("yuva") and enc == "prores_ks":
                        args += ["-alpha_bits", ["8", "16"][i % 2]]
                    if enc == "prores_ks" and i == 1:
                        args += ["-mbs_per_slice", ["1", "2", "4"][k % 3]]
                    if i == 3:
                        args += ["-q:v", str([1, 2, 8, 30][k % 4])]
                    cases.append((f"{enc} {p} {fmt} {field or 'progressive'} {w}x{h} {content} {' '.join(args[4:])}", content, w, h, fmt, args))
    work = decode_case
else:
    sizes = [(16, 16), (1, 1), (2, 2), (17, 19), (98, 50), (130, 66), (176, 144), (355, 113), (720, 486), (720, 576), (854, 480), (1280, 720), (1920, 1080), (2048, 1080), (1919, 1079), (33, 1080), (1920, 8)]
    kinds = ["pattern", "noise", "edges", "slope", "black"] + real
    colours, rates = list(TAGS), ["24", "25", "30", "24000/1001", "30000/1001", "60000/1001", "50", "15"]
    k = 0
    for w, h in sizes:
        for p in ["proxy", "lt", "422", "hq", "4444"]:
            for i in range(3):
                content = kinds[(k + k // len(kinds)) % len(kinds)]
                if content in real and (w > 1900 or h > 1000 or w < 8):
                    content = "noise"
                extra = [[], ["--quant", str([1, 2, 5, 40, 224][k % 5])], ["--threads", "1"]][i]
                cases.append((f"{w}x{h} {p} {content} {colours[k % 6]} {rates[k % 8]} {' '.join(extra)}", content, w, h, p, colours[k % 6], rates[k % 8], extra))
                k += 1
    work = encode_case

with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(work, cases))
wrong = [r for r in results if r[1].startswith("WRONG")]
crashed = [r for r in results if r[1].startswith("NO FILE status -11")]
none = [r for r in results if r[1].startswith("NO FILE") and r not in crashed]
summary = f"{len(results)} files, {len(wrong)} not right" + (f"; ffmpeg's encoder crashed for {len(crashed)} and refused {len(none)}" if crashed or none else "")
with open(out, "w") as f:
    for n, r in results:
        print(f"{n}: {r}", file=f)
    print(summary, file=f)
for n, r in wrong[:15]:
    print(n, r)
print(summary)
