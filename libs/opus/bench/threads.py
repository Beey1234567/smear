"""The same bytes for 1, 2, 3 and 4 threads: threads.py BBOPUS CLIPS_DIR OUT.json [LONG.wav|LONG.opus ...]
Every clip is encoded at two rates and decoded, and files of libopus in three kinds are decoded."""
import concurrent.futures as cf, hashlib, json, os, subprocess, sys, tempfile

tool, clips, book = sys.argv[1:4]


def runs(kind, source, name):
    sums = set()
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        for n in (1, 2, 3, 4):
            subprocess.run([tool] + kind + [source, "--threads", str(n), "-o", t + "/o"], check=True, stdout=subprocess.DEVNULL)
            h = hashlib.sha256()
            with open(t + "/o", "rb") as f:
                while b := f.read(1 << 24): h.update(b)
            sums.add(h.hexdigest())
    return dict(name=name, equal=len(sums) == 1)


def clip(c):
    out = []
    src = f"{clips}/{c}"
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        for rate in ("48k", "128k"):
            out.append(runs(["encode", "--bitrate", rate], src, f"{c} encode {rate}"))
            subprocess.run([tool, "encode", src, "--bitrate", rate, "-o", t + "/a.opus"], check=True, stdout=subprocess.DEVNULL)
            out.append(runs(["decode"], t + "/a.opus", f"{c} decode {rate}"))
        for opt in ("--speech --bitrate 14", "--speech --bitrate 32", "--music --bitrate 64 --framesize 5"):
            subprocess.run(f"opusenc --quiet {opt} {src} {t}/b.opus", shell=True, check=True)
            out.append(runs(["decode"], t + "/b.opus", f"{c} opusenc {opt}"))
    return out


with cf.ThreadPoolExecutor(3) as pool:
    rows = [r for x in pool.map(clip, sorted(f for f in os.listdir(clips) if f.endswith(".wav"))) for r in x]
for p in sys.argv[4:]:
    rows.append(runs(["encode" if p.endswith(".wav") else "decode"], p, os.path.basename(p)))
json.dump(rows, open(book, "w"), indent=0)
print(sum(r["equal"] for r in rows), "of", len(rows), "equal", [r["name"] for r in rows if not r["equal"]])
