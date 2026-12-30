"""Compares bbvorbis with libvorbis and ffmpeg as 32 bit floating point: against.py BBVORBIS REFERENCE OUT.json FILES ...
Differences are given in steps of 16 bit; `fair` is the largest one divided by the
loudest sample, if that is beyond full scale (only made-up streams are). The samples of libvorbis come from reference.c, those of ffmpeg from its own decoder.
Runs four files at a time."""
import concurrent.futures, json, os, struct, subprocess, sys, tempfile
import numpy as np

ORDER = {1: [0], 2: [0, 1], 3: [0, 2, 1], 4: [0, 1, 2, 3], 5: [0, 2, 1, 3, 4], 6: [0, 2, 1, 5, 3, 4], 7: [0, 2, 1, 6, 5, 3, 4], 8: [0, 2, 1, 7, 5, 6, 3, 4]}


def wav(path):
    """The samples, channels and rate of a WAV file of 32 bit floating point."""
    b = open(path, "rb").read()
    at, ch, rate = 12, 0, 0
    while at + 8 <= len(b):
        n = struct.unpack("<I", b[at + 4:at + 8])[0]
        if b[at:at + 4] == b"fmt ":
            ch, rate = struct.unpack("<HI", b[at + 10:at + 16])
        if b[at:at + 4] == b"data":
            k = min(n, len(b) - at - 8)
            return np.frombuffer(b, "<f4", k // 4, at + 8).reshape(-1, ch), ch, rate
        at += 8 + n + n % 2
    raise ValueError("no sound")


def steps(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return dict(rms=0.0, most=0.0, fair=0.0, at=0)
    d = np.abs(a[:n].astype(np.float64) - b[:n]) * 32768
    return dict(rms=float(np.sqrt(np.mean(d * d))), most=float(d.max()), fair=float(d.max() / max(1.0, float(np.abs(b[:n]).max()))), at=int(d.max(axis=1).argmax()))


def one(path, tool, reference):
    row = dict(file=os.path.basename(path))
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        p = subprocess.run([tool, "decode", path, "--format", "f32", "-o", t + "/a.wav"], capture_output=True, text=True)
        if p.returncode:
            row["refused"] = p.stderr.strip()
        r = subprocess.run([reference, path, t + "/r.f32"], capture_output=True, text=True)
        row["libvorbis"] = " ".join(r.stdout.split())
        if p.returncode:
            return row
        ours, ch, rate = wav(t + "/a.wav")
        row.update(channels=ch, rate=rate, samples=len(ours), loudest=float(np.abs(ours).max()) if len(ours) else 0.0)
        if r.returncode == 0:
            x = np.fromfile(t + "/r.f32", "<f4")
            if len(x) % ch == 0:
                x = x.reshape(-1, ch)[:, ORDER[ch]]
                row["lib"] = dict(steps(ours, x), samples=len(x))
        q = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:a:0", "-c:a", "pcm_f32le", "-bitexact", t + "/f.wav"], capture_output=True, text=True)
        if q.returncode == 0:
            y, c2, _ = wav(t + "/f.wav")
            if c2 == ch:
                row["ffmpeg"] = dict(steps(ours, y), samples=len(y))
    return row


def main():
    tool, reference, book = sys.argv[1:4]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda f: one(f, tool, reference), sys.argv[4:]))
    json.dump(rows, open(book, "w"), indent=0)
    worst, fair = dict(lib=0.0, ffmpeg=0.0), 0.0
    for r in rows:
        text = r["file"][:44].ljust(45)
        if "refused" in r:
            print(text, "REFUSED", r["refused"], "| libvorbis:", r["libvorbis"])
            continue
        text += f"{r['channels']} ch {r['rate']:6} Hz {r['samples']:9}"
        for k in ("lib", "ffmpeg"):
            if k in r:
                x = r[k]
                worst[k] = max(worst[k], x["most"])
                if k == "lib":
                    fair = max(fair, x["fair"])
                text += f" | {k} rms {x['rms']:.5f} most {x['most']:.4f}" + (f" fair {x['fair']:.4f}" if x["fair"] != x["most"] else "") + ("" if x["samples"] == r["samples"] else f" LENGTH {x['samples']}")
            else:
                text += f" | {k}: none"
        print(text)
    both = [r for r in rows if "lib" in r]
    print(len(rows), "files,", len(both), "compared with libvorbis; largest difference", worst, "fair to libvorbis", round(fair, 4), "; other length:", sum(r["lib"]["samples"] != r["samples"] for r in both))


if __name__ == "__main__":
    main()
