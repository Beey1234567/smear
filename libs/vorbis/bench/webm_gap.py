"""A cluster of a WebM or Matroska file is damaged: is there silence of the right length? webm_gap.py BBVORBIS FILES ...
Each cluster but the first and the last is damaged in turn. Behind it the sound must be that of the whole file, in its place."""
import os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from against import wav

tool = sys.argv[1]
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    def run(f):
        subprocess.run([tool, "decode", f, "--format", "f32", "-o", t + "/x.wav"], check=True, stdout=subprocess.DEVNULL)
        return wav(t + "/x.wav")

    for f in sys.argv[2:]:
        d = open(f, "rb").read()
        whole, _, rate = run(f)
        at, p = [], 0
        while (p := d.find(b"\x1f\x43\xb6\x75", p)) >= 0:
            at.append(p)
            p += 4
        lags, lost = [], []
        for c in at[1:-1]:
            open(t + "/d", "wb").write(d[:c] + b"\0" + d[c + 1:])
            got, _, _ = run(t + "/d")
            # From the end: how far the rest is out of its place.
            n = min(len(whole), len(got))
            first = int(np.argmax(np.any(whole[:n] != got[:n], axis=1)))
            quiet = got[first:first + rate // 10]
            tail = 20000
            k = [(float(np.abs(whole[-tail:] - got[len(got) - tail - j:len(got) - j]).sum()), j) for j in (0,)]
            lags.append(len(got) - len(whole))
            lost.append(bool(k[0][0] == 0 and not quiet.any()))
        print(os.path.basename(f), len(at), "clusters; sound behind the gap equal, silence in it:", sum(lost), "of", len(lost), "; samples out of place, least and most:", min(lags), max(lags))
