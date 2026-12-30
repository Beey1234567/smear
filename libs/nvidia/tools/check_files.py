#!/usr/bin/env python3
"""Whole files through bbnvidia with the stand-in driver: pictures, times, sound and headers, for files of many kinds.

    python3 -I check_files.py BBNVIDIA FFMPEG FFPROBE [--work DIR]

The environment has to name the stand-in driver (LD_LIBRARY_PATH, BBN_KERNELS), see stand-in/build.sh. For every file the result in several
parts is compared with that in one part, the times with those that ffprobe finds in the source, sound packets by their sums, and the
pictures with ffmpeg's own nlmeans. The stand-in encoder is set to nearly lossless for this.
"""
import argparse
import os
import re
import subprocess
import tempfile

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("ffmpeg")
a.add_argument("ffprobe")
a.add_argument("--work")
o = a.parse_args()
work = o.work or tempfile.mkdtemp(prefix="check-files-")
os.makedirs(work, exist_ok=True)
os.environ["BBN_LOSSLESS"] = "1"
Q = [o.ffmpeg, "-v", "error", "-nostdin", "-y"]
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p"]
X265 = ["-pix_fmt", "yuv420p10le", "-c:v", "libx265", "-preset", "ultrafast", "-tag:v", "hvc1", "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc", "-x265-params"]
HDR = "log-level=none:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:"
SRC = ["-f", "lavfi", "-i", "testsrc2=s=192x108:r=30:d=7,noise=alls=10:allf=t"]
BIG = ["-f", "lavfi", "-i", "testsrc2=s=384x216:r=25:d=8,format=yuv420p10le"]
TONE = ["-f", "lavfi", "-i", "sine=440:d=7"]

FILES = {
    "closed gop, sound": ("denoise", SRC + TONE + X264 + ["-g", "50", "-bf", "3", "-c:a", "aac"]),
    "open gop h264": ("denoise", SRC + X264 + ["-g", "50", "-bf", "3", "-x264-params", "open-gop=1"]),
    "no b-frames, one key frame": ("denoise", SRC + X264 + ["-g", "999", "-bf", "0"]),
    "variable frame rate": ("denoise", SRC + ["-vf", "select='not(eq(mod(n,7),3))'", "-fps_mode", "vfr"] + X264 + ["-g", "50"]),
    "wide pixels": ("denoise", SRC + ["-vf", "setsar=4/3"] + X264 + ["-g", "50"]),
    "quicktime, two sounds": ("denoise", SRC + TONE + TONE + ["-map", "0", "-map", "1", "-map", "2"] + X264 + ["-g", "60", "-c:a", "aac", "-f", "mov"]),
    "fragments": ("denoise", SRC + TONE + X264 + ["-g", "50", "-c:a", "aac", "-movflags", "frag_keyframe+empty_moov"]),
    "hdr open gop": ("sdr", BIG + X265 + [HDR + "keyint=50:open-gop=1:bframes=4:max-cll=1000,400"]),
    "hdr closed gop, sound": ("sdr", BIG + TONE + X265 + [HDR + "keyint=50:open-gop=0:bframes=3", "-c:a", "aac"]),
}


def run(*c, env=None):
    r = subprocess.run(list(c), capture_output=True, text=True, errors="replace", timeout=110)
    if r.returncode:
        raise SystemExit("failed: %s\n%s" % (" ".join(c), r.stderr[-1500:]))
    return r.stdout + r.stderr


def times(path):
    # Times of the pictures as they are shown, after the edit list.
    out = run(o.ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", path)
    return [round(float(l.strip(",")), 4) for l in out.split() if l.strip(",")]


def psnr(one, two):
    out = run(o.ffmpeg, "-hide_banner", "-nostdin", "-i", one, "-i", two, "-lavfi", "[0:v]setpts=N[a];[1:v]setpts=N[b];[a][b]psnr", "-f", "null", "-")
    m = re.search(r"average:(\S+) min:(\S+)", out)
    return float(m[1]), float(m[2])


def sound(path):
    """Time, size and sum of every sound packet, track by track."""
    out = []
    for i in range(run(o.ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path).count("\n")):
        text = run(o.ffprobe, "-v", "error", "-select_streams", "a:%d" % i, "-show_data_hash", "md5", "-show_entries", "packet=pts_time,size,data_hash", "-of", "csv=p=0", path)
        out.append([(round(float(l.split(",")[0]), 3),) + tuple(l.strip(",").split(",")[1:]) for l in text.split()])
    return out


def same_sound(a, b, shift):
    """Whether b has the packets of a, all earlier by `shift`; only packets that end before the first picture may be missing."""
    return len(a) == len(b) and all(
        y and all(p[1:] == q[1:] and abs(p[0] - shift - q[0]) < 0.0025 for p, q in zip(x[-len(y):], y)) and all(p[0] < shift for p in x[:-len(y)])
        for x, y in zip(a, b))


def about(path):
    return run(o.ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,sample_aspect_ratio,color_transfer,start_time,duration", "-of", "csv=p=0", path).strip()


bad = 0
for name, (job, make) in FILES.items():
    stem = os.path.join(work, re.sub(r"\W+", "-", name))
    source = stem + (".mov" if "quicktime" in name else ".mp4")
    run(*Q, *make, source)
    if name == "closed gop, sound":
        # Cut without encoding, so that the file starts with hidden pictures and an edit list.
        run(*Q, "-ss", "0.7", "-i", source, "-c", "copy", stem + "-cut.mp4")
        source = stem + "-cut.mp4"
    options = ["denoise"] if job == "denoise" else ["sdr", "--size", "192x108", "--peak", "1000"]
    one, many = stem + "-one.mp4", stem + "-many.mp4"
    run(o.tool, *options, "--parts", "1", source, one)
    said = run(o.tool, *options, "--parts", "4", source, many).strip().split("\n")[-1]
    t, u, v = times(source), times(one), times(many)
    faults = []
    # A file whose pictures start later than time zero starts with its first picture afterwards, sound included.
    shift = t[0]
    t = [round(x - shift, 4) for x in t]
    if len(t) != len(u) or any(abs(x - y) > 0.0002 for x, y in zip(t, u)):
        faults.append("times differ: %d and %d pictures, first difference %s" % (len(t), len(u), next(((x, y) for x, y in zip(t, u) if abs(x - y) > 0.0002), "at the end")))
    if u != v:
        faults.append("times differ between one part and many")
    if not same_sound(sound(source), sound(many), shift):
        faults.append("the sound differs")
    same = psnr(one, many)
    if same[1] < 48:
        faults.append("one part and many differ: %.1f dB" % same[1])
    line = "one part against many %.1f dB (least %.1f)" % same
    if job == "denoise":
        reference = stem + "-reference.mp4"
        run(*Q, "-i", source, "-map", "0:v:0", "-vf", "nlmeans=s=4:p=5:r=9", "-fps_mode", "passthrough", "-c:v", "libx264", "-crf", "1", "-preset", "ultrafast", reference)
        against = psnr(many, reference)
        line += ", against ffmpeg's nlmeans %.1f dB (least %.1f)" % against
        if against[1] < 45:
            faults.append("the pictures differ from ffmpeg's")
    print("%-28s %s: %s; %s | %s%s" % (name, "WRONG" if faults else "ok", line, said, about(many), "".join("\n    " + f for f in faults)), flush=True)
    bad += bool(faults)
print("%d of %d files wrong" % (bad, len(FILES)))
raise SystemExit(bad > 0)
