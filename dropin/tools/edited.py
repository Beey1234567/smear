#!/usr/bin/env python3
"""Films that were cut before, cut again: edited.py SMEAR FOLDER COUNT [SEED]

Makes films with an edit list in FOLDER unless they are there (FILMS=NUMBER in the environment gives others): 23.976, 24, 25, 29.97 and 60 pictures in a second, with and without B-pictures, each cut by ffmpeg at uneven
moments between 0.1 and 5 s, and those cut once more. Then COUNT random commands (cuts, copies, -map of two files, HLS, joining, pictures, GIF, sound) go through both programs, and

    compare.py decides whether the outcome is the same as with ffmpeg;
    here the times of every copied packet are held against those that it has in the input: picture and sound have to be moved by the same amount, the start of the cut.

Both count the time of the input as ffprobe tells it. With another ffmpeg (FFMPEG, FFPROBE) the text on standard error is not compared: ours has the form of 6.1. sync.py measures with a flash and a beep what that is worth.
"""
import collections, json, os, random, shlex, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

tool, room, count, seed = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1
FF = os.environ.get("FFMPEG", "ffmpeg")
media = os.path.join(room, "films")
r = random.Random(int(os.environ.get("FILMS", "4711")))
SOUND = "aevalsrc='0.8*sin(2*PI*1000*t)*lt(mod(t,1),0.04)+0.1*sin(2*PI*330*t)':s={}:d=14"


def ff(*a):
    subprocess.run([FF, "-v", "error", "-nostdin", "-y", *a], check=True)


def make():
    os.makedirs(media)
    base = []
    for i, rate in enumerate(["24000/1001", "24", "25", "30000/1001", "60"]):
        for b in (0, 3):
            base.append((f"r{i}b{b}.mp4", rate, b, 44100 if i % 2 else 48000))
    films = os.path.join(room, "whole")
    os.makedirs(films, exist_ok=True)
    def whole(x):
        name, rate, b, hz = x
        ff("-f", "lavfi", "-i", f"testsrc2=s=192x108:r={rate}:d=14", "-f", "lavfi", "-i", SOUND.format(hz), "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-g", str(r.choice([25, 40, 75])), "-bf", str(b),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-aac_pns", "0", "-b:a", "64k", os.path.join(films, name))
    with ThreadPoolExecutor(4) as e:
        list(e.map(whole, base))
    cuts = []
    for name, *_ in base:
        for k in range(6):
            a, b = f"{0.1 + 4.9 * (k + r.random()) / 6:.3f}", f"{r.uniform(0.1, 3):.3f}"
            cuts.append((os.path.join(films, name), a, b, name[:-4] + f"c{k}"))
    def cut(x):
        src, a, b, name = x
        once, twice = os.path.join(media, name + "1.mp4"), os.path.join(media, name + "2.mp4")
        ff("-ss", a, "-i", src, "-c", "copy", once)
        ff(*(["-ss", b, "-i", once] if int(name[-1]) % 2 else ["-i", once, "-ss", b]), "-c", "copy", twice)
    with ThreadPoolExecutor(4) as e:
        list(e.map(cut, cuts))
    for n in range(12):
        x = r.sample(sorted(f for f in os.listdir(media) if f.startswith(f"r{n % 5}b{n % 2 * 3}")), 2)
        open(os.path.join(media, f"list{n}.txt"), "w").write("".join(f"file {f}\n" for f in x))


if not os.path.exists(media):
    make()
films = sorted(f for f in os.listdir(media) if f.endswith(".mp4"))
r = random.Random(seed)
moment = lambda most: r.choice([f"{r.uniform(0, most):.3f}", f"{r.uniform(0, most):.2f}", f"{r.uniform(0, most):.1f}", str(r.randint(0, int(most)))])


def ends(f, most=6):
    a, b = sorted((moment(most), moment(most)), key=float)
    return r.choice([["-i", f], ["-ss", a, "-i", f], ["-ss", a, "-i", f, "-t", b], ["-ss", a, "-to", b, "-i", f], ["-i", f, "-ss", a], ["-i", f, "-ss", a, "-to", b], ["-i", f, "-t", b], ["-ss", a, "-t", b, "-i", f]])


lines = []
for _ in range(count):
    f, g, way = r.choice(films), r.choice(films), r.random()
    if way < 0.6:
        w = [*ends(f), *r.choice([[], [], [], ["-an"], ["-vn"], ["-map", "0:v"], ["-movflags", "+faststart"]]), "-c", "copy", "o" + r.choice([".mp4", ".mp4", ".mp4", ".mov"])]
    elif way < 0.7:
        w = ["-i", f, "-i", g, "-map", "0:v", "-map", "1:a", "-c", "copy", "o.mp4"]
    elif way < 0.76:
        w = ["-i", f, "-c", "copy", "-f", "hls", "-hls_time", "2", "-hls_list_size", "0", "o.m3u8"]
    elif way < 0.8:
        w = ["-f", "concat", "-i", f"list{r.randint(0, 11)}.txt", "-c", "copy", "o.mp4"]
    elif way < 0.88:
        w = ["-ss", moment(6), "-i", f, "-frames:v", "1", "o.png"]
    elif way < 0.92:
        w = ["-i", f, "-vf", "fps=" + r.choice(["1", "2", "5"]), "o%d.png"]
    elif way < 0.95:
        w = ["-ss", moment(5), "-t", "1", "-i", f, "-vf", "fps=5", "o.gif"]
    else:
        w = [*ends(f), "-vn", "o.wav"]
    lines.append(shlex.join(["-y", *w]))


def begins(path):
    """What makes a time in the plain tables of each kind of track one of the presentation: the pause in front less where the edit list begins (ISO/IEC 14496-12, 8.6.6)."""
    d, out = open(path, "rb").read(), {}
    def walk(at, end, t):
        while at + 8 <= end:
            n, kind = struct.unpack(">I4s", d[at:at + 8])
            head = 8
            if n == 1:
                n, head = struct.unpack(">Q", d[at + 8:at + 16])[0], 16
            body = d[at + head:at + n] if kind not in (b"mdat", b"moov") else b""
            if kind == b"trak":
                t = dict(pause=0.0, start=0, scale=1)
            if kind in (b"moov", b"trak", b"mdia", b"edts"):
                walk(at + head, at + n, t)
            if kind == b"mdhd":
                t["scale"] = struct.unpack(">I", body[20:24] if body[0] else body[12:16])[0]
            if kind == b"hdlr" and t is not None:
                t.setdefault("kind", {b"vide": "video", b"soun": "audio"}.get(body[8:12]))
            if kind == b"elst":
                for i in range(struct.unpack(">I", body[4:8])[0]):
                    long, start = struct.unpack(">Ii", body[8 + 12 * i:16 + 12 * i])
                    if start < 0:
                        t["pause"] += long / 1000
                    else:
                        t["start"] = start
            if kind == b"trak":
                out[t.get("kind")] = t["pause"] - t["start"] / t["scale"]
            at += n or end
    walk(0, len(d), None)
    return out


def packets(path, plain=False):
    """The times of all packets by kind and contents: as ffprobe tells them, or from the plain tables."""
    add = begins(path) if plain else {}
    x = json.loads(subprocess.run(["ffprobe", "-v", "error", *(["-ignore_editlist", "1"] if plain else []), "-show_packets", "-show_data_hash", "md5", "-of", "json", path], capture_output=True, text=True).stdout or "{}")
    out = collections.defaultdict(list)
    for p in x.get("packets", []):
        if "pts_time" in p:
            out[p["codec_type"], p["data_hash"]].append(float(p["pts_time"]) + add.get(p["codec_type"], 0))
    return out


known = {}


def against_source(line):
    """How far the copied packets were moved, in seconds, for picture and sound; nothing when ffmpeg did the job."""
    w = shlex.split(line)
    if "copy" not in w or "concat" in w or not w[-1].endswith((".mp4", ".mov")):
        return None
    d = tempfile.mkdtemp(dir=room)
    x = subprocess.run([tool, "-v", "error", *w[:-1], os.path.join(d, w[-1])], cwd=media, capture_output=True, text=True, env={**os.environ, "SMEAR_SAY": "1"})
    new = packets(os.path.join(d, w[-1]), True) if "done by smear" in x.stderr else None
    shutil.rmtree(d)
    if new is None:
        return None
    names = [w[i + 1] for i in range(len(w)) if w[i] == "-i"]
    start = float(w[w.index("-ss") + 1]) if "-ss" in w else 0.0
    wrong = []
    for kind in ("video", "audio"):
        src = names[-1] if kind == "audio" else names[0]
        if src not in known:
            known[src] = packets(os.path.join(media, src))
        # Packets with the same bytes, such as silence, do not tell which one they are.
        by = [t[0] - known[src][k][0] + start for k, t in new.items() if k[0] == kind and len(t) == 1 and len(known[src].get(k, [])) == 1]
        if by and max(map(abs, by)) > 0.00151:
            wrong.append(f"{kind} is moved by {min(by) * 1000:.1f} to {max(by) * 1000:.1f} ms")
    return wrong


with tempfile.NamedTemporaryFile("w", suffix=".txt") as t:
    t.write("\n".join(lines) + "\n")
    t.flush()
    bad = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py"), tool, media, t.name, *(["--silent"] if "FFMPEG" in os.environ else [])]).returncode
with ThreadPoolExecutor(4) as e:
    rows = [(l, x) for l, x in zip(lines, e.map(against_source, lines)) if x is not None]
for l, x in rows:
    if x:
        print("source ", l, "->", "; ".join(x))
print(f"{len(rows)} copies of ours against the times of the source, {sum(bool(x) for _, x in rows)} with another time for picture or sound")
sys.exit(bool(bad) or any(x for _, x in rows))
