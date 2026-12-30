"""Whether encoded files are right: valid.py BBMP3 OUT.json WORK_DIR SOUND.wav ...

Parts of the sounds with odd lengths, in every sampling rate, bit rate and sample format, are encoded, once with one thread
and once with all. The two files must be equal. ffmpeg and mpg123 must decode them without any message to exactly the length
of the sound, and the samples must fit (the noise at least 3 dB below the sound, for sounds that are long enough)."""
import concurrent.futures as cf, itertools, json, os, subprocess, sys
import numpy as np
from lame_tag import check_lame_crc

BB, OUT, T, SOUNDS = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
os.makedirs(T, exist_ok=True)
LENGTHS = [0, 1, 575, 576, 1151, 1152, 1153, 94, 95, 96, 50000, 131072, 300001]
FORMATS = ["pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le"]

def one(job):
    k, (src, rate, ch, kbits, n) = job
    form = FORMATS[k % 4]; w, m, m2 = f"{T}/{k}.wav", f"{T}/{k}.mp3", f"{T}/{k}b.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ar", str(rate), "-ac", str(ch), "-af", f"aresample={rate},atrim=end_sample={n}", "-c:a", form, w], check=True)
    r = dict(file=os.path.basename(src), rate=rate, channels=ch, kbits=kbits, samples=n, format=form, wrong=[])
    p = [subprocess.run([BB, "encode", w, "--bitrate", str(kbits), "-o", o, "--threads", t], capture_output=True, text=True) for o, t in ((m, "1"), (m2, "4"))]
    if p[0].returncode or p[1].returncode: r["wrong"].append(p[0].stderr); return r
    raw = open(m, "rb").read()
    if raw != open(m2, "rb").read(): r["wrong"].append("one thread and four differ")
    check_lame_crc(raw)
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", w, "-f", "f32le", "-"], capture_output=True).stdout, "<f4").astype(float)
    if len(a) != n * ch: r["short_source"] = len(a) // ch
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=bit_rate,sample_rate,channels", "-of", "csv=p=0", m], capture_output=True, text=True).stdout.strip()
    if probe != f"{rate},{ch},{kbits * 1000}": r["wrong"].append("ffprobe: " + probe)
    for name, cmd in (("ffmpeg", ["ffmpeg", "-v", "warning", "-i", m, "-f", "f32le", "-"]), ("mpg123", ["mpg123", "-q", "-e", "f32", "-s", m])):
        q = subprocess.run(cmd, capture_output=True); b = np.frombuffer(q.stdout, "<f4").astype(float)
        # ffmpeg says this of any MP3 file with only a few frames, also of those from LAME.
        said = "\n".join(x for x in q.stderr.decode().split("\n") if x and "detected only with low score" not in x)
        if said and n: r["wrong"].append(name + ": " + said[:200])
        if len(b) != len(a): r["wrong"].append(f"{name}: {len(b) // ch} samples, not {len(a) // ch}")
        elif n >= 50000:
            snr = 10 * np.log10((a @ a + 1e-9) / ((a - b) @ (a - b) + 1e-9)); r["snr_" + name] = round(float(snr), 1)
            if snr < 3: r["wrong"].append(f"{name}: noise only {snr:.1f} dB below the sound")
    for f in (w, m, m2): os.remove(f)
    return r

jobs = [(s, r, c, k, n) for i, (s, r, c, k) in enumerate(itertools.product(SOUNDS, (32000, 44100, 48000), (1, 2), (128, 160, 192, 224, 256, 320))) for n in (LENGTHS[i % len(LENGTHS)], LENGTHS[10 + i % 3])]
# The 64 kbit/s mode is mono only. Include the delay and padding boundaries at each supported rate.
jobs += [(s, r, 1, 64, n) for s, r, n in itertools.product(SOUNDS, (32000, 44100, 48000), LENGTHS)]
with cf.ThreadPoolExecutor(4) as e: rows = list(e.map(one, enumerate(jobs)))
open(OUT, "w").write("[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n")
bad = [r for r in rows if r["wrong"]]
for r in bad[:20]: print(r)
print(len(rows), "files,", len(bad), "wrong; lowest signal to noise", min(r["snr_mpg123"] for r in rows if "snr_mpg123" in r), "dB")
