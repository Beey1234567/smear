"""The delay of the encoder, given as an edit list, as the item iTunSMPB, or both: delay.py BBAAC CLIPS_DIR OUT.json
fdkaac writes all three ways. The decoded sound is compared with ffmpeg's decoder without any shift, its length with the source,
and its place in time with the source. Then the item and the edit list are changed by hand; what ffmpeg does there is printed too."""
import concurrent.futures as cf, json, os, struct, subprocess, sys, tempfile
import numpy as np

EXE, CLIPS, OUT = sys.argv[1:4]
WAYS = {0: "iTunSMPB only", 1: "edit list only", 2: "both"}


def sound(p, ch):
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(d, "<i2").reshape(-1, ch).astype(np.float64)


def shift(a, b):
    """How many samples b comes after a."""
    n = min(len(a), len(b), 1 << 18)
    f = np.fft.irfft(np.fft.rfft(b[:n, 0], 2 * n) * np.conj(np.fft.rfft(a[:n, 0], 2 * n)))
    k = int(np.argmax(f))
    return k if k < n else k - 2 * n


def one(clip, rate, ch, kbit, way):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run(["ffmpeg", "-v", "error", "-i", f"{CLIPS}/{clip}", "-ar", str(rate), "-ac", str(ch), "-bitexact", t + "/i.wav"], check=True)
        subprocess.run(["fdkaac", "-S", "-G", str(way), "-b", str(kbit * 1000), "-o", t + "/x.m4a", t + "/i.wav"], check=True)
        p = subprocess.run([EXE, "decode", t + "/x.m4a", "-o", t + "/o.wav"], capture_output=True, text=True)
        if p.returncode: return dict(clip=clip, rate=rate, way=WAYS[way], fault=p.stderr[-200:])
        src, a, b = sound(t + "/i.wav", ch), sound(t + "/x.m4a", ch), sound(t + "/o.wav", ch)
        n = min(len(a), len(b))
        e = a[:n] - b[:n]
        return dict(clip=clip[:-4], rate=rate, channels=ch, kbit=kbit, way=WAYS[way], source=len(src), length=len(b), ffmpeg=len(a), after_source=shift(src, b),
                    rms=round(float(np.sqrt((e ** 2).mean())), 4), highest=float(np.abs(e).max()))


def text(delay, padding, length): return b" 00000000 %08X %08X %016X" % (delay, padding, length)


def item(d, t):
    j = d.find(b" 00000000 ", d.find(b"iTunSMPB"))
    return d[:j] + t + d[j + len(t):]


def edit(d, length, start):
    i = d.find(b"elst")
    return d[:i + 12] + struct.pack(">Ii", length, start) + d[i + 20:]


def by_hand():
    rows = []
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        for g in (0, 2):
            subprocess.run(["fdkaac", "-S", "-G", str(g), "-b", "128000", "-o", f"{t}/{g}.m4a", f"{CLIPS}/piano.wav"], check=True)
        g0, g2 = (open(f"{t}/{g}.m4a", "rb").read() for g in (0, 2))
        # The whole sound, to find places in it: the item is made unreadable.
        open(t + "/w.m4a", "wb").write(g0.replace(b"iTunSMPB", b"iTunNORM"))
        subprocess.run([EXE, "decode", t + "/w.m4a", "-o", t + "/w.wav"], check=True)
        whole = sound(t + "/w.wav", 2)
        cases = [
            ("item 2048 + 960000 + 512", g0),
            ("the same, and edit list 2048 + 960000", g2),
            ("item, padding 0", item(g0, text(2048, 0, 960000))),
            ("item, length 2^63", item(g0, text(2048, 512, 1 << 63))),
            ("item, length 0", item(g0, text(2048, 512, 0))),
            ("item, delay 526336", item(g0, text(0x80800, 512, 960000))),
            ("item, delay 2^32 - 1", item(g0, text(0xFFFFFFFF, 512, 960000))),
            ("item with letters", item(g0, b" 00000000 0000xyz0 ")),
            ("item 1024, edit list 2048", item(g2, text(1024, 1536, 960000))),
            ("item 2048, edit list 1024", edit(g2, 960000, 1024)),
            ("item 2048, edit list from 0 to 960000", edit(g2, 960000, 0)),
            ("item 2048, edit list from 0 to the end", edit(g2, 962560, 0)),
            ("item 2048, edit list from 0 to 192000", edit(g2, 192000, 0)),
        ]
        def place(x):
            k = 60000
            for o in list(range(0, 5000)):
                if np.abs(x[k:k + 256] - whole[k + o:k + o + 256]).max() <= 1: return o
            return None
        for name, d in cases:
            open(t + "/x.m4a", "wb").write(d)
            r = subprocess.run([EXE, "decode", t + "/x.m4a", "-o", t + "/o.wav"], capture_output=True, text=True)
            if r.returncode: rows.append(dict(case=name, fault=r.stderr)); continue
            b, a = sound(t + "/o.wav", 2), sound(t + "/x.m4a", 2)
            rows.append(dict(case=name, starts=place(b), length=len(b), ffmpeg_starts=place(a), ffmpeg_length=len(a)))
    return rows


jobs = [(c + ".wav", r, ch, k, w) for c, r, ch, k in (("piano", 48000, 2, 128), ("speech_two", 44100, 2, 128), ("trumpet", 44100, 1, 96), ("castanets", 32000, 2, 128), ("guitar", 24000, 2, 128), ("bells", 16000, 1, 64)) for w in WAYS]
with cf.ThreadPoolExecutor(4) as pool: rows = list(pool.map(lambda j: one(*j), jobs))
for r in rows: print(r)
hand = by_hand()
for r in hand: print(r)
bad = [r for r in rows if "fault" in r or r["length"] != r["source"] or r["after_source"] != 0 or r["rms"] > 0.5]
print(len(rows), "files,", len(bad), "wrong")
json.dump(dict(files=rows, by_hand=hand), open(OUT, "w"), indent=0)
