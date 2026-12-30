"""Compares bbaac's decoder with ffmpeg's: decoders.py BBAAC CLIPS_DIR OUT.json
Files come from ffmpeg, fdkaac, faac and bbaac at several rates. Noise substitution is random by design. Files without it
are compared sample by sample; files with it by the energy of short pieces in eight frequency bands."""
import concurrent.futures as cf, json, os, subprocess, sys, tempfile
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import look

EXE, CLIPS, OUT = sys.argv[1:4]
FF = "ffmpeg -v error -y -i {i} -ar {r} -ac {c} -c:a aac"
ENC = {
    "ffmpeg": FF + " -aac_pns 0 -b:a {b}k {o}",
    "ffmpeg fast": FF + " -aac_pns 0 -aac_coder fast -b:a {b}k {o}",
    "ffmpeg main tools off": FF + " -aac_pns 0 -aac_is 0 -aac_tns 0 -b:a {b}k {o}",
    "fdkaac": "fdkaac -S -G 1 -b {b}000 -o {o} {i}",
    "faac": "faac -b {b} -o {o} {i} 2>/dev/null; true",
    "bbaac, no noise": "BBAAC_KNOBS=nover=-100 " + EXE + " encode {i} --bitrate {b}k -o {o}",
    "faac, no noise": "faac --pns 0 -b {b} -o {o} {i} 2>/dev/null; true",
    "ffmpeg with noise": FF + " -b:a {b}k {o}",
    "bbaac": EXE + " encode {i} --bitrate {b}k -o {o}",
}


def sound(p, ch):
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-c:a", "pcm_s16le", "-f", "s16le", "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(d, "<i2").reshape(-1, ch).astype(np.float64)


def bands(x):
    n = len(x) // 1024 * 1024
    s = np.abs(np.fft.rfft(x[:n, 0].reshape(-1, 1024) * np.hanning(1024), axis=1)) ** 2
    return np.stack([s[:, i * 64:i * 64 + 64].sum(axis=1) for i in range(8)], 1)


def one(clip, name, rate, ch, kbit):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run(["ffmpeg", "-v", "error", "-i", f"{CLIPS}/{clip}", "-ar", str(rate), "-ac", str(ch), "-bitexact", t + "/i.wav"], check=True)
        subprocess.run(ENC[name].format(i=t + "/i.wav", o=t + "/x.m4a", r=rate, c=ch, b=kbit), shell=True, check=True)
        r = dict(clip=clip[:-4], encoder=name, rate=rate, channels=ch, kbit=kbit)
        p = subprocess.run([EXE, "decode", t + "/x.m4a", "-o", t + "/o.wav"], capture_output=True, text=True)
        if p.returncode or p.stderr:
            return dict(r, fault=p.stderr[-200:])
        a, b = sound(t + "/x.m4a", ch), sound(t + "/o.wav", ch)
        want = int(json.loads(subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_streams", t + "/x.m4a"], capture_output=True).stdout)["streams"][0]["duration_ts"])
        whole = len(b)
        # faac's files have no edit list. ffmpeg leaves out their first packet, bbaac does not.
        if name.startswith("faac"): b, want = b[1024:], len(a) + 1024
        n = min(len(a), len(b))
        e = a[:n] - b[:n]
        q = len(e) // 4
        # Looking into the packets is slow, and only files that differ can have noise in them.
        r["noise"] = look.look(t + "/x.m4a")[0]["#noise"] if np.sqrt((e ** 2).mean()) > 0.5 else 0
        A, B = bands(a[:n]), bands(b[:n])
        ok = A > 1e5
        return dict(r, length=whole, exact=whole == want, rms=round(float(np.sqrt((e ** 2).mean())), 4), highest=float(np.abs(e).max()),
                    first_quarter=round(float(np.sqrt((e[:q] ** 2).mean())), 4), last_quarter=round(float(np.sqrt((e[-q:] ** 2).mean())), 4),
                    band_db=round(float(10 * np.log10(B[ok].sum() / A[ok].sum())), 3))


def main():
    names = sorted(f for f in os.listdir(CLIPS) if f.endswith(".wav"))
    jobs = []
    for i, clip in enumerate(names):
        for name in ENC:
            jobs.append((clip, name, 48000, 2, 128))
            if name == "ffmpeg main tools off": continue
            rate, ch, kbit = [(44100, 2, 192), (44100, 1, 64), (48000, 1, 96), (32000, 2, 96), (24000, 1, 48), (22050, 2, 64), (16000, 1, 32), (48000, 2, 256)][i % 8]
            if "bbaac" in name and rate < 44100: rate, kbit = 44100, 96
            jobs.append((clip, name, rate, ch, kbit))
    with cf.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda j: one(*j), jobs))
    json.dump(rows, open(OUT, "w"), indent=0)
    for r in rows:
        if "fault" in r or not r["exact"] or (not r["noise"] and r["rms"] > 0.5): print("FAULT", r)
    for noisy in (False, True):
        print("with noise substitution" if noisy else "without noise substitution")
        for name in ENC:
            q = [r for r in rows if r["encoder"] == name and "fault" not in r and bool(r["noise"]) == noisy]
            if not q: continue
            print(f"  {name:24} {len(q):3} files, difference RMS: median {np.median([r['rms'] for r in q]):8.4f} highest {max(r['rms'] for r in q):8.4f}; "
                  f"first and last quarter {np.median([r['first_quarter'] for r in q]):.4f} {np.median([r['last_quarter'] for r in q]):.4f}; largest single {max(r['highest'] for r in q):6.0f}; "
                  f"band energy {min(r['band_db'] for r in q):+.3f} to {max(r['band_db'] for r in q):+.3f} dB")


main()
