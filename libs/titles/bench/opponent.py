"""The search for the fastest ffmpeg command that burns subtitles into raw pictures.
python3 opponent.py MEDIA OUT.json CLIP [RUNS]
Input and output are in /dev/shm. Prints all commands, the fastest first."""
import json, os, shutil, sys
from run import line, middle, turns

SHM = "/dev/shm/titles"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FF = ["ffmpeg", "-v", "error", "-nostdin"]
SIZES = {"pattern-1080": (1920, 1080), "fractal-1080": (1920, 1080), "pattern-2160": (3840, 2160), "fractal-2160": (3840, 2160)}


def entries(srt):
    """Start, end and lines of the titles of our own files."""
    r = []
    for part in open(srt).read().strip().split("\n\n"):
        a = part.split("\n")
        t = [sum(float(x) * y for x, y in zip(s.replace(",", ".").split(":"), (3600, 60, 1))) for s in a[1].split(" --> ")]
        r.append((t[0], t[1], a[2:]))
    return r


def filter_of(kind, clip, before=0):
    w, h = SIZES[clip]
    srt = f"{SHM}/{clip}.srt"
    if kind == "subtitles":
        return f"setpts=PTS+{before}/30/TB,subtitles={srt}" if before else f"subtitles={srt}"
    if kind == "ass":
        return f"setpts=PTS+{before}/30/TB,ass={SHM}/{clip}.ass" if before else f"ass={SHM}/{clip}.ass"
    # drawtext: one filter for each title, active for its time only; size as `subtitles` has it.
    size, one = h * 18 // 288, []
    for i, (a, b, lines) in enumerate(entries(srt)):
        for k, l in enumerate(lines):
            y = h - 20 - (len(lines) - k) * size * 6 // 5
            one.append(f"drawtext=fontfile={FONT}:text='{l}':fontsize={size}:fontcolor=white:borderw={h // 288}:x=(w-text_w)/2:y={y}:enable='between(t,{a - before / 30},{b - before / 30})'")
    return ",".join(one)


def command(clip, kind="subtitles", before=(), after=(), y4m=False, parts=1, separate=False):
    """The commands, the output file, and where in it each begins."""
    w, h = SIZES[clip]
    size = w * h * 3 // 2
    n = os.path.getsize(f"{SHM}/{clip}.yuv") // size
    raw = ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", "30"]
    out = f"{SHM}/out"
    if parts == 1:
        i = ["-i", f"{SHM}/{clip}.y4m"] if y4m else raw + ["-i", f"{SHM}/{clip}.yuv"]
        return [FF + list(before) + i + ["-vf", filter_of(kind, clip)] + list(after) + ["-f", "yuv4mpegpipe" if y4m else "rawvideo", "-y", out]], out, None
    cuts = [n * k // parts for k in range(parts + 1)]
    cs = [FF + list(before) + ["-skip_initial_bytes", str(a * size)] + raw + ["-i", f"{SHM}/{clip}.yuv", "-frames:v", str(b - a), "-vf", filter_of(kind, clip, a)] + list(after) + ["-f", "rawvideo", "pipe:1"] for a, b in zip(cuts, cuts[1:])]
    return cs, out, [a * size for a in cuts[:-1]]


def ways(clip):
    c = lambda **k: command(clip, **k)
    r = {}
    for kind in ("subtitles", "drawtext"):
        r[kind] = c(kind=kind)
        r[kind + ", filter_threads 1"] = c(kind=kind, after=["-filter_threads", "1"])
        r[kind + ", threads 1"] = c(kind=kind, before=["-threads", "1"], after=["-threads", "1"])
        r[kind + ", passthrough"] = c(kind=kind, after=["-fps_mode", "passthrough", "-an", "-sn"])
        r[kind + ", y4m"] = c(kind=kind, y4m=True)
        r[kind + ", blocks of 1 MiB"] = c(kind=kind, before=["-blocksize", "1048576"], after=["-blocksize", "1048576"])
        r[kind + ", 2 at once"] = c(kind=kind, parts=2)
        r[kind + ", 3 at once"] = c(kind=kind, parts=3)
        r[kind + ", 4 at once"] = c(kind=kind, parts=4)
    r["ass, 4 at once"] = c(kind="ass", parts=4)
    return r


def place(media, clip):
    os.makedirs(SHM, exist_ok=True)
    for e in (".yuv", ".srt"):
        shutil.copy(f"{media}/{clip}{e}", f"{SHM}/{clip}{e}")


def main():
    import subprocess
    media, result, clip = sys.argv[1:4]
    runs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    place(media, clip)
    w, h = SIZES[clip]
    subprocess.run(FF + ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", "30", "-i", f"{SHM}/{clip}.yuv", "-f", "yuv4mpegpipe", "-y", f"{SHM}/{clip}.y4m"], check=True)
    subprocess.run(FF + ["-i", f"{SHM}/{clip}.srt", "-y", f"{SHM}/{clip}.ass"], check=True)
    todo = ways(clip)
    got = turns(todo, runs)
    for k in sorted(got, key=lambda k: middle(got[k])):
        print(f"{clip} {k}: {line(got[k])}", flush=True)
    old = json.load(open(result)) if os.path.exists(result) else {}
    old[clip] = {k: {"command": " & ".join(" ".join(c) for c in todo[k][0]), "runs": got[k]} for k in got}
    json.dump(old, open(result, "w"), indent=0)
    shutil.rmtree(SHM)


if __name__ == "__main__":
    main()
