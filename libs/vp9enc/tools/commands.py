"""The commands that are compared, by name. Used by quality.py and bench.py.

Names of libvpx: MODE-SPEED, such as rt-7 or good-4, two passes with a 2 at the end of the mode (good2-4); behind a + follow further
settings: t1 (one thread), t4, t8, c2 (four columns of tiles), aq3 and so on. Names of this encoder: own-SPEED, with t1, t2, t4.
"""
import os

MORE = {
    "c0": ["-tile-columns", "0"], "c1": ["-tile-columns", "1"], "c2": ["-tile-columns", "2"], "c3": ["-tile-columns", "3"], "r1": ["-tile-rows", "1"], "r2": ["-tile-rows", "2"],
    "aq0": ["-aq-mode", "0"], "aq1": ["-aq-mode", "1"], "aq2": ["-aq-mode", "2"], "aq3": ["-aq-mode", "3"],
    "lag0": ["-lag-in-frames", "0"], "lag25": ["-lag-in-frames", "25"], "arf0": ["-auto-alt-ref", "0"], "arf1": ["-auto-alt-ref", "1"], "arf6": ["-auto-alt-ref", "6"],
    "tpl0": ["-enable-tpl", "0"], "tpl1": ["-enable-tpl", "1"], "fp1": ["-frame-parallel", "1"], "fp0": ["-frame-parallel", "0"], "mt0": ["-row-mt", "0"], "ssim": ["-tune", "ssim"],
}


def commands(tool, ffmpeg, name, clip, q, out, log="/dev/shm/bbvp9enc-pass"):
    """One command, or two for two passes."""
    base, *more = name.split("+")
    mode, speed = base.rsplit("-", 1)
    threads = next((m[1:] for m in more if m[0] == "t" and m[1:].isdigit()), "4")
    if mode == "own":
        extra = [x for m in more if m.startswith("-") for x in m.split("=", 1)]
        return [[tool, clip, "--speed", speed, "--quality", str(q), "--threads", threads] + extra + ["-o", out]]
    settings = [] if "mt0" in more else ["-row-mt", "1"]
    if not any(m[0] == "c" and m[1:].isdigit() for m in more):
        settings += ["-tile-columns", "0" if threads == "1" else "2"]
    for m in more:
        settings += MORE.get(m, [])
    one = [ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libvpx-vp9", "-deadline", "realtime" if mode == "rt" else "good", "-speed" if int(speed) > 8 else "-cpu-used", speed,
           "-threads", threads, "-crf", str(q), "-b:v", "0"] + settings
    if mode.endswith("2"):
        first = [x for x in one]
        first[first.index("-cpu-used") + 1] = "5"
        return [first + ["-pass", "1", "-passlogfile", log, "-f", "null", os.devnull], one + ["-pass", "2", "-passlogfile", log, "-y", out]]
    return [one + ["-y", out]]
