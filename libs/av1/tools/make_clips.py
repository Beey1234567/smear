#!/usr/bin/env python3
"""Makes small AV1 files that use the tools of the main profile, with libaom (aomenc) and SVT-AV1 (SvtAv1EncApp).

    python3 -I make_clips.py DIR FILM FILM2 [--more] [--jobs N]

The films are any two videos that ffmpeg reads; pieces of a few frames of them are scaled down. compare.py then compares every file with
another decoder.
"""
import argparse
import concurrent.futures
import os
import subprocess

# name: size, frames, source (0, 1: film; 2: a drawn picture that looks like a screen), bits, options of aomenc
AOM = {
    "best": ("352x288", 12, 0, 8, "--cpu-used=1"),
    "fast": ("352x288", 30, 1, 8, "--cpu-used=8"),
    "real-time": ("640x360", 30, 0, 8, "--rt --cpu-used=8"),
    "ten": ("352x288", 12, 1, 10, "--cpu-used=2"),
    "ten-fast": ("640x360", 24, 0, 10, "--cpu-used=6"),
    "low-q": ("352x288", 10, 0, 8, "--cpu-used=3 --min-q=1 --max-q=6 --end-usage=q --cq-level=3"),
    "high-q": ("352x288", 20, 1, 8, "--cpu-used=3 --end-usage=q --cq-level=63"),
    "ten-low-q": ("352x288", 8, 0, 10, "--cpu-used=3 --min-q=1 --max-q=4 --end-usage=q --cq-level=2"),
    "lossless": ("176x144", 6, 0, 8, "--cpu-used=3 --lossless=1"),
    "ten-lossless": ("176x144", 6, 1, 10, "--cpu-used=3 --lossless=1 --enable-palette=0 --tune-content=film"),
    "intra": ("352x288", 6, 0, 8, "--cpu-used=2 --kf-max-dist=0"),
    "ten-intra": ("352x288", 6, 1, 10, "--cpu-used=2 --kf-max-dist=0"),
    "sb64": ("352x288", 12, 0, 8, "--cpu-used=2 --sb-size=64"),
    "sb128": ("416x240", 12, 1, 8, "--cpu-used=2 --sb-size=128"),
    "tiles": ("640x360", 16, 0, 8, "--cpu-used=4 --tile-columns=2 --tile-rows=1 --sb-size=64"),
    "tiles-uneven": ("640x360", 16, 1, 8, "--cpu-used=4 --tile-width=3,2,5 --tile-height=2,4 --sb-size=64"),
    "tile-groups": ("640x360", 12, 0, 8, "--cpu-used=4 --tile-columns=2 --tile-rows=2 --num-tile-groups=3 --sb-size=64"),
    "superres": ("640x360", 12, 0, 8, "--cpu-used=3 --superres-mode=1 --superres-denominator=13"),
    "superres-2": ("350x270", 12, 1, 8, "--cpu-used=3 --superres-mode=1 --superres-denominator=16 --superres-kf-denominator=9"),
    "superres-random": ("642x358", 16, 1, 8, "--cpu-used=4 --superres-mode=2"),
    "superres-ten": ("638x362", 10, 0, 10, "--cpu-used=4 --superres-mode=1 --superres-denominator=11"),
    "superres-tiles": ("640x360", 10, 0, 8, "--cpu-used=4 --superres-mode=1 --superres-denominator=12 --tile-columns=1 --sb-size=64"),
    "resize": ("640x360", 16, 0, 8, "--cpu-used=4 --resize-mode=1 --resize-denominator=12"),
    "resize-random": ("640x360", 24, 1, 8, "--cpu-used=4 --resize-mode=2"),
    "resize-ten": ("352x288", 16, 1, 10, "--cpu-used=4 --resize-mode=2"),
    "screen": ("640x360", 12, 2, 8, "--cpu-used=2 --tune-content=screen"),
    "screen-ten": ("640x360", 8, 2, 10, "--cpu-used=2 --tune-content=screen"),
    "screen-intra": ("642x362", 6, 2, 8, "--cpu-used=2 --tune-content=screen --kf-max-dist=0"),
    "screen-sb64": ("638x358", 8, 2, 8, "--cpu-used=3 --tune-content=screen --sb-size=64 --kf-max-dist=3"),
    "matrices": ("352x288", 12, 0, 8, "--cpu-used=3 --enable-qm=1 --qm-min=0 --qm-max=15"),
    "matrices-flat": ("352x288", 12, 1, 10, "--cpu-used=3 --enable-qm=1 --qm-min=2 --qm-max=6"),
    "segments-1": ("352x288", 16, 0, 8, "--cpu-used=4 --aq-mode=1"),
    "segments-2": ("352x288", 16, 1, 8, "--cpu-used=4 --aq-mode=2"),
    "segments-3": ("640x360", 24, 0, 8, "--rt --cpu-used=7 --aq-mode=3 --end-usage=cbr --target-bitrate=300"),
    "delta-q": ("352x288", 12, 0, 8, "--cpu-used=4 --deltaq-mode=1 --enable-tpl-model=1"),
    "delta-lf": ("352x288", 12, 1, 8, "--cpu-used=4 --deltaq-mode=1 --delta-lf-mode=1 --enable-tpl-model=1"),
    "delta-ten": ("352x288", 12, 1, 10, "--cpu-used=4 --deltaq-mode=2 --delta-lf-mode=1"),
    "resilient": ("352x288", 16, 0, 8, "--cpu-used=4 --error-resilient=1"),
    "s-frames": ("352x288", 30, 0, 8, "--cpu-used=5 --sframe-dist=5 --sframe-mode=1 --lag-in-frames=0"),
    "parallel": ("352x288", 16, 1, 8, "--cpu-used=4 --frame-parallel=1 --cdf-update-mode=0"),
    "cdf-some": ("352x288", 16, 1, 8, "--cpu-used=4 --cdf-update-mode=2"),
    "grain-1": ("352x288", 8, 0, 8, "--cpu-used=5 --film-grain-test=1"),
    "grain-5": ("354x286", 8, 1, 8, "--cpu-used=5 --film-grain-test=5"),
    "grain-9": ("353x287", 8, 1, 8, "--cpu-used=5 --film-grain-test=9"),
    "grain-13-ten": ("352x288", 8, 0, 10, "--cpu-used=5 --film-grain-test=13"),
    "grain-16-ten": ("355x289", 8, 0, 10, "--cpu-used=5 --film-grain-test=16"),
    "grey": ("354x290", 12, 0, 8, "--cpu-used=4 --monochrome"),
    "grey-ten": ("352x288", 10, 1, 10, "--cpu-used=4 --monochrome"),
    "odd": ("197x133", 12, 0, 8, "--cpu-used=2"),
    "odd-ten": ("131x203", 12, 1, 10, "--cpu-used=2"),
    "tiny": ("9x7", 8, 0, 8, "--cpu-used=2"),
    "narrow": ("34x500", 8, 1, 8, "--cpu-used=2"),
    "few-transforms": ("352x288", 12, 0, 8, "--cpu-used=3 --reduced-tx-type-set=1"),
    "few-references": ("352x288", 20, 1, 8, "--cpu-used=3 --reduced-reference-set=1"),
    "whole-pyramid": ("352x288", 40, 0, 8, "--cpu-used=4 --lag-in-frames=35"),
    "forward-key": ("352x288", 40, 0, 8, "--cpu-used=5 --enable-fwd-kf=1 --kf-max-dist=16 --lag-in-frames=25"),
    "annexb": ("352x288", 10, 0, 8, "--cpu-used=5 --annexb=1 --obu"),
    "section5": ("352x288", 10, 1, 8, "--cpu-used=5 --obu"),
    "still": ("353x289", 1, 0, 8, "--cpu-used=2 --full-still-picture-hdr"),
    "still-short": ("352x288", 1, 1, 10, "--cpu-used=2 --limit=1"),
}
# The same with options of SvtAv1EncApp.
SVT = {
    "2": ("352x288", 16, 0, 8, "--preset 2 --crf 30"),
    "4": ("352x288", 34, 1, 8, "--preset 4 --crf 35"),
    "4-ten": ("352x288", 34, 0, 10, "--preset 4 --crf 28"),
    "6": ("640x360", 40, 0, 8, "--preset 6 --crf 32"),
    "8-ten": ("640x360", 40, 1, 10, "--preset 8 --crf 40"),
    "10": ("640x360", 40, 1, 8, "--preset 10 --crf 45"),
    "12": ("640x360", 40, 0, 8, "--preset 12 --crf 50"),
    "tiles": ("640x360", 20, 0, 8, "--preset 8 --tile-columns 1 --tile-rows 1"),
    "grain": ("640x360", 20, 1, 8, "--preset 7 --film-grain 20"),
    "grain-ten": ("640x360", 20, 1, 10, "--preset 7 --film-grain 40 --film-grain-denoise 0"),
    "screen": ("640x360", 16, 2, 8, "--preset 5 --scm 1"),
    "screen-ten": ("640x360", 12, 2, 10, "--preset 6 --scm 1"),
    "low-delay": ("352x288", 30, 0, 8, "--preset 8 --pred-struct 1"),
    "superres": ("640x360", 16, 1, 8, "--preset 7 --superres-mode 1 --superres-denom 12"),
    "superres-random": ("640x360", 16, 0, 8, "--preset 7 --superres-mode 2"),
    "low-q": ("352x288", 8, 0, 8, "--preset 5 --crf 3"),
    "matrices": ("352x288", 20, 1, 8, "--preset 6 --enable-qm 1 --qm-min 0"),
    "segments": ("352x288", 20, 1, 8, "--preset 6 --aq-mode 1"),
    "odd": ("354x202", 20, 0, 8, "--preset 5"),
}

# Without palettes for 10 bits, because aomenc 3.8.2 stops with a failed assertion there now and then.
# Small pictures of all sizes around those of blocks, and quantizers from one end to the other. With --more.
MORE = {}
for w in (1, 8, 16, 18, 34, 64, 66, 130, 196, 226):
    for h in (2, 16, 18, 34, 64, 66, 196, 226):
        n = w + h
        MORE["size-%dx%d" % (w, h)] = ("%dx%d" % (w, h), 8, n // 2 % 2, 10 if n // 2 % 3 == 0 else 8, "--cpu-used=%d" % (1 + n % 4) + (" --enable-palette=0" if n // 2 % 3 == 0 else ""))
for q in range(0, 64, 3):
    for bits in (8, 10):
        o = "--cpu-used=%d --min-q=%d --max-q=%d" % (3 + q % 3, q, q) + (" --enable-palette=0 --tune-content=film" if bits == 10 else "")
        MORE["quantizer-%d-%d" % (q, bits)] = ("352x288", 6, q % 2, bits, o)


def source(films, spec, out):
    size, frames, which, bits, _ = spec
    w, h = size.split("x")
    pix = "yuv420p10le" if bits == 10 else "yuv420p"
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if which < 2:
        cmd += ["-ss", str(75 + 40 * which), "-i", films[which], "-vf", "scale=%s:%s:force_original_aspect_ratio=increase:flags=bicubic,crop=%s:%s:exact=1,format=%s" % (max(int(w), 32), max(int(h), 32), w, h, pix)]
    else:
        # Flat colours, sharp edges, text-like repetition, and something that moves by whole samples.
        draw = "color=white:s=%s:r=25,drawgrid=w=40:h=24:t=1:c=gray,drawbox=x=20:y=20:w=200:h=90:c=navy:t=fill,testsrc=s=160x120:r=25[t];[t]null" % size
        draw = ("color=white:s=%s:r=25[a];smptebars=s=200x120:r=25[b];testsrc=s=160x120:r=25[c];" % size
                + "[a]drawgrid=w=14:h=18:t=1:c=black,drawgrid=w=60:h=40:t=2:c=teal[d];[d][b]overlay=x=30+4*n:y=40[e];[e][c]overlay=x=300:y=150+2*n,format=%s" % pix)
        cmd += ["-filter_complex", draw]
    subprocess.run(cmd + ["-frames:v", str(frames), "-strict", "-1", "-y", out], check=True)


def make(job):
    kind, name, spec, folder, films = job
    ending = "obu" if "--obu" in spec[4] else "ivf"
    path = os.path.join(folder, "%s-%s.%s" % (kind, name, ending))
    if os.path.exists(path):
        return None
    y4m, part = path + ".y4m", path + ".part"
    source(films, spec, y4m)
    if kind == "aom":
        o = spec[4].split()
        cmd = ["aomenc", y4m, "-o", part, "--threads=1", "--passes=1", "--disable-warning-prompt", "--bit-depth=%d" % spec[3], "--limit=%d" % spec[1]] + ([] if "--obu" in o else ["--ivf"])
        if not any(x.startswith("--end-usage") or x.startswith("--lossless") for x in o):
            cmd += ["--end-usage=q", "--cq-level=30"]
        if spec[3] == 10:
            cmd += ["--input-bit-depth=10"]
        cmd += o
    else:
        cmd = ["SvtAv1EncApp", "-i", y4m, "-b", part, "--lp", "1"] + spec[4].split()
    p = subprocess.run(cmd, capture_output=True, text=True)
    os.remove(y4m)
    if p.returncode or not os.path.exists(part) or os.path.getsize(part) < 50:
        if os.path.exists(part):
            os.remove(part)
        return "%s-%s was not made: %s" % (kind, name, (p.stderr or p.stdout).strip()[-300:])
    os.rename(part, path)
    return None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("folder")
    a.add_argument("films", nargs=2)
    a.add_argument("--more", action="store_true")
    a.add_argument("--jobs", type=int, default=4)
    o = a.parse_args()
    os.makedirs(o.folder, exist_ok=True)
    jobs = [("aom", n, s, o.folder, o.films) for n, s in (MORE if o.more else AOM).items()] + [("svt", n, s, o.folder, o.films) for n, s in SVT.items() if not o.more]
    with concurrent.futures.ThreadPoolExecutor(o.jobs) as e:
        for r in e.map(make, jobs):
            if r:
                print(r, flush=True)
    print(len(os.listdir(o.folder)), "files")


main()
