"""Puts Ogg files into WebM and Matroska with ffmpeg and mkvmerge and compares the sound: matroska.py BBVORBIS OUT.json FILES ...
The samples must be those of the Ogg file, bit for bit. The length is compared with that of ffmpeg for the same file."""
import concurrent.futures, json, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from against import wav

tool, book = sys.argv[1:3]


def ours(path, t):
    p = subprocess.run([tool, "decode", path, "--format", "f32", "-o", t], capture_output=True, text=True)
    return (wav(t)[0], json.loads(p.stdout)) if p.returncode == 0 else (None, p.stderr.strip())


def one(path):
    rows = []
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        a, _ = ours(path, t + "/a.wav")
        for name, cmd in dict(
            ffmpeg_webm=["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", path, "-c", "copy", t + "/x.webm"],
            ffmpeg_mkv=["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", path, "-c", "copy", t + "/x.mkv"],
            mkvmerge=["mkvmerge", "-q", "-o", t + "/m.mkv", path],
            mkvmerge_webm=["mkvmerge", "-q", "-w", "-o", t + "/m.webm", path],
        ).items():
            row = dict(file=os.path.basename(path), how=name, ogg=len(a))
            made = next(x for x in cmd if x.startswith(t + "/"))
            if subprocess.run(cmd, capture_output=True).returncode > 1:
                rows.append(dict(row, says="could not be made"))
                continue
            b, says = ours(made, t + "/b.wav")
            if b is None:
                rows.append(dict(row, says=says))
                continue
            f = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", made, "-c:a", "pcm_f32le", t + "/f.wav"], capture_output=True)
            n = min(len(a), len(b))
            rows.append(dict(row, samples=len(b), equal=bool(np.array_equal(a[:n], b[:n])), missing=says["missing_samples"], ffmpeg=len(wav(t + "/f.wav")[0]) if f.returncode == 0 else None))
    return rows


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    rows = [r for x in pool.map(one, sys.argv[3:]) for r in x]
json.dump(rows, open(book, "w"), indent=0)
for how in ("ffmpeg_webm", "ffmpeg_mkv", "mkvmerge", "mkvmerge_webm"):
    r = [x for x in rows if x["how"] == how]
    ok = [x for x in r if "samples" in x]
    print(how, len(r), "files,", len(ok), "read,", sum(x["equal"] for x in ok), "equal,", sum(x["samples"] == x["ogg"] for x in ok), "as long as the Ogg file,",
          sum(x["samples"] == x["ffmpeg"] for x in ok), "as long as with ffmpeg; samples more than the Ogg file at most", max([x["samples"] - x["ogg"] for x in ok] or [0]), "least", min([x["samples"] - x["ogg"] for x in ok] or [0]))
for x in rows:
    if "samples" not in x or not x["equal"] or x["missing"]:
        print(x)
