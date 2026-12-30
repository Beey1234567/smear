"""bbmkv mp4 --sound aac against the sound it came from: to_aac.py BBMKV OUT.json FILES ...
FILES are Matroska or WebM files with Vorbis. ffmpeg decodes both files with the sound put at its time (silence before it), and the
lag between them is looked for; the packets of the pictures must be the same; 1, 2 and 4 threads must give the same bytes."""
import hashlib, json, os, subprocess, sys, tempfile
import numpy as np

tool, book = os.path.abspath(sys.argv[1]), sys.argv[2]


def sound(path):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:a:0", "-af", "aresample=48000:first_pts=0", "-ac", "1", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, "<f4"), r.stderr.decode()


def begin(path):
    """When the picture begins, or the sound if there is none, in samples at 48 kHz: a new file starts with that."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=codec_type,pts_time", "-of", "csv=p=0", "-read_intervals", "%+#30", path], capture_output=True, text=True)
    p = [l.split(",") for l in r.stdout.split()]
    v = [float(x[1]) for x in p if x[0] == "video"]
    return round(48000 * min(v)) if v else None


def pictures(path):
    if begin(path) is None:
        return []
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:v:0?", "-c", "copy", "-f", "framehash", "-"], capture_output=True, text=True)
    return [l.split(",")[-1].strip() for l in r.stdout.splitlines() if l and l[0] != "#"]


rows = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    for f in sys.argv[3:]:
        sums = []
        for n in ("1", "2", "4"):
            r = subprocess.run([tool, "mp4", f, "--sound", "aac", "-o", t + "/o.mp4"], capture_output=True, text=True, env=dict(os.environ, BLOOD_THREADS=n))
            sums.append(hashlib.sha256(open(t + "/o.mp4", "rb").read()).hexdigest() if r.returncode == 0 else r.stderr)
        row = dict(file=os.path.basename(f), says=r.stderr.strip(), threads_equal=len(set(sums)) == 1)
        if r.returncode == 0:
            (a, e1), (b, e2) = sound(f), sound(t + "/o.mp4")
            u, v = begin(f), begin(t + "/o.mp4")
            if u is None:
                # Only sound: it begins with the first sample.
                first = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts_time", "-of", "csv=p=0", "-read_intervals", "%+#2", f], capture_output=True, text=True).stdout.split()
                u, v = round(48000 * float(first[1].strip(","))), 0
            a, b = a[u:], b[v:]
            n = 1 << 18
            at = max(0, min(len(a), len(b)) // 2 - n // 2)
            x, y = a[at:at + n], b[at:at + n]
            m = min(len(x), len(y))
            c = np.fft.irfft(np.fft.rfft(y[:m], 2 * m) * np.conj(np.fft.rfft(x[:m], 2 * m)))
            lag = int(np.argmax(c))
            lag = lag - 2 * m if lag > m else lag
            k = min(len(a), len(b))
            noise = float(10 * np.log10(np.sum(a[:k] ** 2) / max(np.sum((a[:k] - b[:k]) ** 2), 1e-20)))
            row.update(lag=lag, seconds=round(len(a) / 48000, 4), longer=len(b) - len(a), signal_to_noise_db=round(noise, 1), errors=e2, pictures=len(pictures(f)), pictures_equal=pictures(f) == pictures(t + "/o.mp4"))
        rows.append(row)
        print(row, flush=True)
json.dump(rows, open(book, "w"), indent=0)
