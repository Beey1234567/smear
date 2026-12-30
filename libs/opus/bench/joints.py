"""The joints between blocks: joints.py BBOPUS CLIPS_DIR OUT.json [LONG.opus ...]
Decodes files in one piece and in blocks of 2 s that begin a given time early, and gives the difference in the 100 ms behind each
joint in steps of 16 bit (RMS). The long files are decoded as usual, and all their samples are compared as 16 bit."""
import concurrent.futures as cf, json, os, subprocess, sys, tempfile
import numpy as np

tool, clips, book = sys.argv[1:4]
BLOCK, WARM = 96000, [0, 3840, 9600, 19200, 48000]
KINDS = [("CELT 20 ms", "--music --bitrate 96"), ("CELT 2.5 ms", "--framesize 2.5 --bitrate 96"), ("CELT 60 ms packets", "--framesize 60 --bitrate 64 --music"),
         ("CELT mono", "--music --downmix-mono --bitrate 48"), ("hybrid", "--speech --bitrate 32"), ("SILK", "--speech --bitrate 16"), ("SILK mono 60 ms", "--speech --framesize 60 --downmix-mono --bitrate 12")]
CLIPS = {"CELT": ["piano", "bells", "trumpet", "band"], "SILK": ["speech_woman", "speech_two", "singing"], "hybr": ["speech_woman", "speech_two", "singing"]}


def samples(path):
    b = open(path, "rb").read()
    at = b.index(b"data") + 8
    return np.frombuffer(b[at:at + (len(b) - at) // 4 * 4], "<f4").reshape(-1, int.from_bytes(b[22:24], "little")).astype(float) * 32768


def one(job):
    kind, opt, clip = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run(f"opusenc --quiet {opt} {clips}/{clip}.wav {t}/x.opus", shell=True, check=True)
        got = {}
        for name, cut in [("one", "1000000000,0")] + [(w, f"{BLOCK},{w}") for w in WARM]:
            subprocess.run([tool, "decode", t + "/x.opus", "--format", "f32", "--cut", cut, "-o", t + "/o.wav"], check=True, stdout=subprocess.DEVNULL)
            got[name] = samples(t + "/o.wav")
    r = dict(kind=kind, clip=clip, options=opt)
    for w in WARM:
        d = got[w] - got["one"]
        at = [k * BLOCK - 312 for k in range(1, len(d) // BLOCK + 1) if k * BLOCK + 4800 < len(d)]
        r[f"{w // 48} ms"] = [float(np.sqrt((d[a:a + 4800] ** 2).mean())) for a in at]
        r[f"{w // 48} ms, all samples"] = float(np.sqrt((d ** 2).mean()))
    return r


with cf.ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(one, [(k, o, c) for k, o in KINDS for c in CLIPS[k[:4]]]))
print("| Kind | joints |" + "".join(f" {w // 48} ms |" for w in WARM) + "\n|---|---|" + "---|" * len(WARM))
for k, _ in KINDS:
    mine = [r for r in rows if r["kind"] == k]
    cell = [[x for r in mine for x in r[f"{w // 48} ms"]] for w in WARM]
    print(f"| {k} | {len(cell[0])} |" + "".join(f" {np.median(c):.4f} (highest {max(c):.4f}) |" for c in cell))
for path in sys.argv[4:]:
    out = []
    for name, cut in (("a", []), ("b", ["--cut", "1000000000,0"])):
        subprocess.run([tool, "decode", path, "-o", f"/dev/shm/joint_{name}.wav"] + cut, check=True, stdout=subprocess.DEVNULL)
        out.append(np.memmap(f"/dev/shm/joint_{name}.wav", "<i2", "r", 44))
    n = most = 0
    for i in range(0, len(out[0]), 1 << 24):
        d = np.abs(out[0][i:i + (1 << 24)].astype(np.int32) - out[1][i:i + (1 << 24)])
        n, most = n + int((d > 0).sum()), max(most, int(d.max()))
    rows.append(dict(kind="long file, usual blocks", file=os.path.basename(path), samples=len(out[0]), other_length=len(out[0]) != len(out[1]), different=n, largest=most))
    print(rows[-1])
    del out
    for name in "ab": os.remove(f"/dev/shm/joint_{name}.wav")
json.dump(rows, open(book, "w"), indent=0)
