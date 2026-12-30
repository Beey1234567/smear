#!/usr/bin/env python3
"""Checks what smear does to the colours of tagged, partly tagged and untagged files.

  check-colour.py        makes small files, converts them, compares with what the tags ask for

"same" means that the samples must come out as they went in, "601" that they must be converted from
BT.601 to BT.709 (ffmpeg's scale filter does it for the comparison). Every output must also be far
from the other of the two, so that a wrong decision cannot pass. Each line is a JSON object with
"ok"; the exit status is 1 if one is false.
"""
import json, os, re, subprocess, sys
import bench
from bench import FF, OURS, OUT

DIR = f"{OUT}/colour"
MATRIX = "scale=in_color_matrix=bt601:out_color_matrix=bt709:in_range=tv:out_range=tv:flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic"
# name: size, tags of the stream (primaries, transfer, matrix; 2 is unknown), 10 bit, what must happen
CASES = [
    ("hd-untagged", "1920x1080", (2, 2, 2), False, "same"),
    ("hd-tagged", "1920x1080", (1, 1, 1), False, "same"),
    ("hd-matrix-only", "1920x1080", (2, 2, 1), False, "same"),
    ("hd-without-matrix", "1920x1080", (1, 1, 2), False, "same"),
    ("hd-601-matrix-only", "1920x1080", (2, 2, 6), False, "601"),
    ("hd-untagged-10-bit", "1920x1080", (2, 2, 2), True, "same"),
    ("720-untagged", "1280x720", (2, 2, 2), False, "same"),
    ("cropped-untagged", "1280x536", (2, 2, 2), False, "same"),
    ("cropped-601", "1280x536", (2, 2, 6), False, "601"),
    ("below-both-untagged", "1278x718", (2, 2, 2), False, "601"),
    ("sd-untagged", "720x576", (2, 2, 2), False, "601"),
    ("sd-matrix-only", "720x576", (2, 2, 6), False, "601"),
    ("sd-without-matrix", "720x576", (1, 1, 2), False, "601"),
    ("sd-709", "720x576", (1, 1, 1), False, "same"),
]


def make(path, size, tags, deep):
    # saturated areas and a test pattern
    picture = f"testsrc2=s={size}:r=30:d=0.5,format=yuv444p,scale=out_color_matrix=bt709:out_range=tv,format={'p010le' if deep else 'yuv420p'}"
    meta = "colour_primaries={}:transfer_characteristics={}:matrix_coefficients={}".format(*tags)
    codec = "-c:v hevc_videotoolbox -profile:v main10 -b:v 60M -tag:v hvc1" if deep else "-c:v libx264 -preset veryfast -crf 6"
    plain = f"{path}.plain.mp4"
    subprocess.run([FF, "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", picture + ",setparams=color_primaries=unknown:color_trc=unknown:colorspace=unknown",
                    *codec.split(), plain], check=True)
    # without tags the stream stays as it is, with no place for them at all
    change = ["-bsf:v", f"{'hevc' if deep else 'h264'}_metadata={meta}"] if set(tags) != {2} else []
    subprocess.run([FF, "-v", "error", "-nostdin", "-y", "-i", plain, "-c", "copy", *change, path], check=True)
    os.remove(plain)


def lowest(src, out, change, step):
    every = f"select=not(mod(n\\,{step}))," if step > 1 else ""
    said = bench.score(FF, "-i", src, "-i", out, "-lavfi", f"[0:v]{change},format=yuv420p,{bench.alike(30)}[a];[1:v]{every}{bench.alike(30)}[b];[a][b]psnr=stats_file=-")
    return min(float(v) for v in re.findall(r"psnr_avg:(\S+)", said))


def main():
    os.makedirs(DIR, exist_ok=True)
    good = True
    for name, size, tags, deep, want in CASES:
        src, out = f"{DIR}/{name}.mp4", f"{DIR}/{name}-out.mp4"
        make(src, size, tags, deep)
        seen = re.search(r"matrix (\d+), transfer (\d+), primaries (\d+)", bench.sh(OURS, "probe", src))
        for args, step in ((["--bitrate", "60M"], 1), (["--bitrate", "120M", "--fps", "60"], 2)):
            subprocess.run([OURS, "-q", "-y", *args, src, out], check=True)
            db = {"same": lowest(src, out, "null", step), "601": lowest(src, out, MATRIX, step)}
            other = "601" if want == "same" else "same"
            ok = db[want] >= 40 and db[other] < 35 and (int(seen[3]), int(seen[2]), int(seen[1])) == tags
            good = good and ok
            print(json.dumps(dict(input=name, args=" ".join(args), probe=seen[0], want=want, lowest_same=round(db["same"], 1), lowest_601=round(db["601"], 1), ok=ok)), flush=True)
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    main()
