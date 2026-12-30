"""Sound quality with ViSQOL: quality.py CLIPS_DIR WORK_DIR OUT.json NAME=COMMAND ...

CLIPS_DIR has WAV files; ViSQOL wants 48000 Hz, other rates are converted by ffmpeg. A COMMAND has {i} for a WAV and {o} for the MP3 to make. mpg123 decodes. ViSQOL 3
in its mode for sound with the full bandwidth gives 1 (bad) to 4.73 (no difference); it listens to the sum of both channels.
With BOTH=1 in the environment, left and right are measured alone too. As a second look, "mid" and "side" are the noise in the sum and the difference of the channels in dB below the sound,
weighted by nothing."""
import concurrent.futures as cf, json, os, statistics, subprocess, sys, wave
import numpy as np

def read(p):
    w = wave.open(p); ch = w.getnchannels()
    if w.getframerate() != 48000:
        d = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ar", "48000", "-f", "f32le", "-"], check=True, capture_output=True).stdout
        return np.frombuffer(d, "<f4").reshape(-1, ch).astype(np.float64)
    return np.frombuffer(w.readframes(1 << 30), "<i2").reshape(-1, ch).astype(np.float64) / 32768

def one(job):
    from visqol import VisqolApi
    clip, name, cmd, clips, tmp = job
    global API
    if "API" not in globals():
        API = VisqolApi(); API.create(mode="audio")
    src, mp3, wav = f"{clips}/{clip}", f"{tmp}/{clip}.{name}.mp3", f"{tmp}/{clip}.{name}.wav"
    subprocess.run(cmd.format(i=src, o=mp3), shell=True, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["mpg123", "-q", "-w", wav, mp3], check=True)
    a, b = read(src), read(wav); size = os.path.getsize(mp3); os.remove(wav)
    r = dict(clip=clip[:-4], name=name, kbits=round(size * 8 / (len(a) / 48000) / 1000, 1), length=len(b) - len(a))
    n = min(len(a), len(b)); a, b = a[:n], b[:n]
    r["visqol"] = round(float(API.measure_from_arrays(a.mean(1), b.mean(1), 48000).moslqo), 4)
    # The same for the left and the right channel alone, because the sum hides noise that is only in the difference.
    if a.shape[1] == 2 and os.environ.get("BOTH"): r["visqol_left"], r["visqol_right"] = (round(float(API.measure_from_arrays(a[:, k].copy(), b[:, k].copy(), 48000).moslqo), 4) for k in (0, 1))
    d = lambda x, y: round(float(10 * np.log10(((x**2).sum() + 1e-9) / (((x - y)**2).sum() + 1e-9))), 1)
    r["snr_mid"] = d(a.mean(1), b.mean(1))
    if a.shape[1] == 2: r["snr_side"] = d(a[:, 0] - a[:, 1], b[:, 0] - b[:, 1])
    return r

if __name__ == "__main__":
    clips, tmp, out = sys.argv[1:4]; os.makedirs(tmp, exist_ok=True)
    names = [a.split("=", 1) for a in sys.argv[4:]]
    jobs = [(c, n, k, clips, tmp) for c in sorted(os.listdir(clips)) if c.endswith(".wav") for n, k in names]
    with cf.ProcessPoolExecutor(int(os.environ.get("JOBS", "4"))) as e: rows = list(e.map(one, jobs))
    open(out, "w").write("[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n")
    print(f"{'clip':26s}" + "".join(f"{n:>16s}" for n, _ in names))
    get = lambda n: {r["clip"]: r for r in rows if r["name"] == n}
    t = {n: get(n) for n, _ in names}
    for c in t[names[0][0]]: print(f"{c:26s}" + "".join(f"{t[n][c]['visqol']:9.3f} {t[n][c]['kbits']:6.1f}" for n, _ in names))
    print(f"{'median':26s}" + "".join(f"{statistics.median(x['visqol'] for x in t[n].values()):9.3f} {statistics.mean(x['kbits'] for x in t[n].values()):6.1f}" for n, _ in names))
    if any(r["length"] for r in rows): print("wrong length:", [(r["clip"], r["name"], r["length"]) for r in rows if r["length"]])
