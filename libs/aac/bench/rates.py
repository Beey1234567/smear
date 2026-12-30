"""The rarer sampling rates: rates.py BBAAC CLIPS_DIR. Files with noise shaping against ffmpeg's decoder."""
import concurrent.futures as cf, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import look

exe, clips = sys.argv[1:3]
sound = lambda p: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-"], stdout=subprocess.PIPE).stdout, "<i2").astype(float)


def one(j):
    rate, clip, name, cmd = j
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run(["ffmpeg", "-v", "error", "-i", f"{clips}/{clip}.wav", "-t", "6", "-ar", str(rate), "-bitexact", t + "/i.wav"], check=True)
        subprocess.run(cmd.format(i=t + "/i.wav", o=t + "/x.m4a", b=max(32, min(rate // 400, 160))), shell=True)
        r = subprocess.run([exe, "decode", t + "/x.m4a", "-o", t + "/o.wav"], capture_output=True, text=True)
        if r.returncode: return f"{rate:6} {clip:12} {name:7} {r.stderr.strip()[:120]}"
        n, _ = look.look(t + "/x.m4a")
        a, b = sound(t + "/x.m4a"), sound(t + "/o.wav")
        # ffmpeg leaves out the first packet of faac's files.
        b = b[len(b) - len(a):] if name == "faac" else b
        m = min(len(a), len(b))
        return f"{rate:6} {clip:12} {name:7} shaped {n['#tns']:4} of {n['#channels']:4}, short {n['#seq2']:4}, noise bands {n['#noise']:4}: RMS {np.sqrt(((a[:m] - b[:m]) ** 2).mean()):.4f}, largest {np.abs(a[:m] - b[:m]).max():.0f}"


jobs = [(r, c, n, cmd) for r in (96000, 88200, 64000, 32000, 24000, 22050, 16000, 12000, 11025, 8000) for c in ("speech_two", "castanets")
        for n, cmd in (("ffmpeg", "ffmpeg -v error -y -i {i} -c:a aac -aac_pns 0 -b:a {b}k {o}"), ("faac", "faac --tns --pns 0 -b {b} -o {o} {i} 2>/dev/null"))]
with cf.ThreadPoolExecutor(4) as pool:
    for line in pool.map(one, jobs): print(line, flush=True)
