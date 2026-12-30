"""The 16-bit files of bbvorbis, oggdec and ffmpeg with libvorbis, sample by sample: sixteen.py BBVORBIS OUT.json FILES ...
bbvorbis puts the channels in the order of WAV files. oggdec 1.4.2 does so for up to four channels; it leaves five as they are, has an
order of its own for six, and its files with seven and eight cannot be used. ffmpeg leaves the order of the stream when it uses
libvorbis. And there it multiplies by 32767 and cuts the rest off, so its numbers are compared with the 32 bit output of bbvorbis
rounded the same way."""
import collections, concurrent.futures, json, os, struct, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from against import ORDER, wav

OGGDEC = {5: [0, 1, 2, 3, 4], 6: [0, 2, 1, 4, 5, 3]}

tool, book = sys.argv[1:3]


def data(path):
    b = open(path, "rb").read()
    at = 12
    while at + 8 <= len(b):
        n = struct.unpack("<I", b[at + 4:at + 8])[0]
        if b[at:at + 4] == b"data":
            return np.frombuffer(b, "<i2", min(n, len(b) - at - 8) // 2, at + 8).astype(np.int32)
        at += 8 + n + n % 2


def one(f):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run([tool, "decode", f, "-o", t + "/a.wav"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["oggdec", "-Q", "-o", t + "/b.wav", f], check=True, stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-c:a", "libvorbis", "-i", f, "-map", "0:a:0", t + "/c.wav"], check=True)
        subprocess.run([tool, "decode", f, "--format", "f32", "-o", t + "/f.wav"], check=True, stdout=subprocess.DEVNULL)
        exact, ch, _ = wav(t + "/f.wav")
        order = ORDER[ch]
        # Back to the order of the stream.
        back = [order.index(c) for c in range(ch)]
        a = data(t + "/a.wav").reshape(-1, ch)[:, back]
        row = dict(file=os.path.basename(f), channels=ch)
        cut = np.clip(np.trunc(exact[:, back].astype(np.float64) * 32767), -32768, 32767).astype(np.int32)
        for name, k, ours in (("oggdec", "b", a), ("ffmpeg_libvorbis", "c", cut)):
            if name == "oggdec" and ch > 6:
                continue
            x = data(f"{t}/{k}.wav").reshape(-1, ch)
            if name == "oggdec":
                o = OGGDEC.get(ch, order)
                x = x[:, [o.index(c) for c in range(ch)]]
            n = min(len(a), len(x))
            d = np.abs(ours[:n] - x[:n])
            row[name] = dict(most=int(d.max()), differ_per_million=round(float((d > 0).mean() * 1e6), 2), length=len(x) - len(a))
        return row


with concurrent.futures.ThreadPoolExecutor(2) as pool:
    rows = list(pool.map(one, sys.argv[3:]))
json.dump(rows, open(book, "w"), indent=0)
for k in ("oggdec", "ffmpeg_libvorbis"):
    rows = [r for r in rows if k in r] if k == "oggdec" else json.load(open(book))
    print(k, len(rows), "files; largest difference by number of files:", dict(collections.Counter(r[k]["most"] for r in rows)), "; samples that differ, at most", max(r[k]["differ_per_million"] for r in rows), "in a million; other length:", [(r["file"], r[k]["length"]) for r in rows if r[k]["length"]][:6])
