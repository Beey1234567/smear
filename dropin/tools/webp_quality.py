#!/usr/bin/env python3
"""Check default lossy WebP routing and compare both encoders to the original RGB PNG.

Run webp_quality.py SMEAR [PNG ...] with an FFmpeg that has libwebp on PATH.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-xerror", *args],
                          capture_output=True, text=True, check=True, timeout=30).stderr


def metrics(src, encoded):
    graph = ("[0:v]split[ref][rgb];[1:v]split[yuv][test];"
             "[ref]format=yuv420p,split[y][s];[yuv]split[p][t];"
             "[p][y]psnr;[t][s]ssim;[rgb]format=gbrp[r];[test]format=gbrp[g];[g][r]psnr")
    log = ffmpeg("-i", src, "-i", encoded, "-filter_complex", graph, "-f", "null", "-")
    y, yuv = re.search(r"PSNR y:(\S+) .* average:(\S+)", log).groups()
    rgb = re.search(r"PSNR r:.* average:(\S+)", log)[1]
    ssim = re.search(r"SSIM .* All:(\S+)", log)[1]
    return tuple(map(float, [y, yuv, rgb, ssim]))


def check(tool, folder, extra):
    empty = folder / "empty"
    empty.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("SMEAR_") and k != "FFREPORT"}
    env.update(PATH=str(empty), SMEAR_SAY="1")
    out = folder / "out.webp"

    # Keep the reference encoder out of negative routing tests. The build marker
    # distinguishes a normal installation from one missing the codec. Status 42
    # proves the job reached the installed executable instead of failing locally.
    def stub(name, flags):
        path = folder / name
        path.write_text(f"#!/bin/sh\n# {flags}\nexit 42\n")
        path.chmod(0o700)
        return path

    installed = stub("ffmpeg", "--enable-libwebp")
    missing = stub("limited", "")

    def local(src, *args, backend=installed, **settings):
        out.unlink(missing_ok=True)
        if backend is not None:
            settings["SMEAR_FFMPEG"] = str(backend)
        p = subprocess.run([tool, "-y", "-i", src, *args, out], env={**env, **settings},
                           capture_output=True, timeout=30)
        assert b"unexpectedly" not in p.stderr, p.stderr
        assert out.exists() == (p.returncode == 0) == (b"done by smear" in p.stderr), p.stderr
        if backend is None:
            assert p.returncode in (0, 127) and b"ffmpeg does it" not in p.stderr, p.stderr
        else:
            assert p.returncode in (0, 42) and (p.returncode == 42) == (b"ffmpeg does it" in p.stderr), p.stderr
        return out.exists()

    tests = [
        ("pattern", "testsrc2=s=640x360", True),
        ("animation", "testsrc2=s=896x504,trim=start_frame=50", True),
        ("blur", "testsrc2=s=960x512,trim=start_frame=38,gblur=sigma=1.45", True),
        ("resized", "testsrc2=s=842x468,trim=start_frame=138,scale=640:360", True),
        ("large", "testsrc2=s=1520x860,trim=start_frame=100", True),
        ("rotated", "testsrc2=s=896x504,trim=start_frame=40,rotate=PI/8", True),
        ("panel", "testsrc2=s=736x414,trim=start_frame=4,drawgrid=w=97:h=86:t=2:c=gray", True),
        ("inset", "mandelbrot=s=384x216,pad=800:450:72:40:color=0x364768", True),
        ("frame", "mandelbrot=s=332x274,trim=start_frame=24,pad=764:444:32:10:color=0x994511", True),
        ("grain", "testsrc2=s=320x180,noise=alls=25:all_seed=1,pad=768:432:24:18:color=0x984230", True),
        ("noise", "testsrc2=s=640x360,noise=alls=25:all_seed=1", False),
        ("gradient", "gradients=s=640x360:seed=3", False),
        ("bars", "smptebars=s=640x360", False),
        ("fractal", "mandelbrot=s=640x360", False),
        ("grid", "color=white:s=640x360,drawgrid=w=60:h=30:c=0xbbbbcc:t=1", False),
    ]
    print("native minus libwebp    bytes ratio  PSNR Y    YUV    RGB      SSIM")
    for name, spec, expected in tests + [(Path(p).name, Path(p), None) for p in extra]:
        src = folder / (name + ".png")
        if expected is not None:
            ffmpeg("-f", "lavfi", "-i", spec, "-vf", "format=rgb24,setsar=1", "-frames:v", "1", src)
        else:
            src = spec
        native = local(src)
        if expected is not None:
            assert native == expected, name
            # Every generated RGB image is supported without ffmpeg. Only the
            # graphics profile is measured for parity with an installed libwebp.
            original = out.read_bytes() if native else None
            assert local(src, backend=None), name
            if native:
                assert original == out.read_bytes(), name
            else:
                ffmpeg("-i", out, "-f", "null", "-")
        if not native:
            print(f"{name:<24}delegated")
            continue
        ref = folder / "ref.webp"
        ffmpeg("-y", "-i", src, ref)
        ratio = out.stat().st_size / ref.stat().st_size
        y, yuv, rgb, ssim = [a - b for a, b in zip(metrics(src, out), metrics(src, ref))]
        print(f"{name:<24}{ratio:11.3f} {y:+6.2f} {yuv:+6.2f} {rgb:+6.2f} {ssim:+9.6f}")
        if expected:
            assert ratio <= 1.10 and min(y, yuv, rgb) >= -0.2 and ssim >= -0.0001, name

    src = folder / "pattern.png"
    assert local(src, backend=shutil.which("ffmpeg"))
    assert not local(src, backend=missing)
    assert local(src, backend=missing, SMEAR_USE="ours")
    for option in [("-q:v", "75"), ("-vf", "scale=320:180")]:
        assert not local(src, *option)
        assert local(src, *option, backend=None)
    for option in [("-lossless", "invalid"), ("-crf", "23")]:
        assert not local(src, *option)
        assert not local(src, *option, backend=None)
    rgba = folder / "alpha.png"
    ffmpeg("-i", src, "-vf", "format=rgba,colorchannelmixer=aa=0.5", rgba)
    assert not local(rgba)
    assert local(rgba, backend=None)
    assert local(src, "-lossless", "1")
    # Check that routing the RGB PNG through the direct reader preserved every sample.
    def rgb(path):
        return subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", path,
                                       "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], timeout=30)

    assert rgb(out) == rgb(src)
    assert local(src, "-q:v", "75", SMEAR_USE="ours")
    assert local(folder / "noise.png", SMEAR_USE="ours")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(sys.argv[1]).resolve(), Path(directory), sys.argv[2:])
