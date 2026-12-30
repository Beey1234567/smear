"""Fetches the clips for the quality test and cuts them: clips.py OUT_DIR
Every clip becomes 16 bit, 48 kHz, two channels. Sources and licences are in SOURCES and are written to OUT_DIR/clips.json.
The sounds are not in the repository; their checksums are in results/clips.json."""
import hashlib, html, io, json, os, re, subprocess, sys, tempfile, urllib.parse, urllib.request, zipfile
import numpy as np

OUT = sys.argv[1]
AGENT = {"User-Agent": "smear-test-fetch/1.0"}
RATE = 48000
IOWA = "https://theremin.music.uiowa.edu/"
IA = "https://archive.org/download/"
TSP = "http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip"
VOCAL = "https://zenodo.org/api/records/1193957/files/VocalSet.zip/content"
GROOVE = "https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0.zip"
FREE = "free for any project, without restrictions (University of Iowa Electronic Music Studios)"


class Remote(io.RawIOBase):
    """A file on a web server, read in pieces, so that single files can be taken out of large archives."""
    def __init__(self, url):
        r = urllib.request.urlopen(urllib.request.Request(url, headers=dict(AGENT, Range="bytes=0-0")))
        self.url, self.size, self.at = url, int(r.headers["Content-Range"].split("/")[1]), 0
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.at
    def seek(self, n, how=0):
        self.at = n if how == 0 else self.at + n if how == 1 else self.size + n
        return self.at
    def readinto(self, b):
        n = min(len(b), self.size - self.at)
        if n <= 0:
            return 0
        r = urllib.request.Request(self.url, headers=dict(AGENT, Range=f"bytes={self.at}-{self.at + n - 1}"))
        d = urllib.request.urlopen(r).read()
        b[:len(d)] = d
        self.at += len(d)
        return len(d)


def archive(url):
    return zipfile.ZipFile(io.BufferedReader(Remote(url), 1 << 20))


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT)).read()


def decode(src, start=0, length=None, data=None):
    """Any file as an array (samples, 2) at 48 kHz."""
    data = get(src) if data is None else data
    with tempfile.NamedTemporaryFile() as f:
        f.write(data)
        f.flush()
        cmd = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-t", str(length)] if length else []) + ["-i", f.name, "-map", "0:a:0"]
        cmd += ["-af", "aresample=48000:resampler=soxr:precision=28", "-ac", "2", "-f", "f32le", "-"]
        d = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(d, "<f4").reshape(-1, 2).astype(np.float64)


def commons(name):
    q = "https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url&titles=" + urllib.parse.quote("File:" + name)
    return next(iter(json.loads(get(q))["query"]["pages"].values()))["imageinfo"][0]["url"]


def pan(x, p):
    """A mono sound between left (-1) and right (1), equal power."""
    a = (p + 1) * np.pi / 4
    m = x.mean(axis=1)
    return np.stack([m * np.cos(a), m * np.sin(a)], 1) * 2 ** .5


def place(events, seconds):
    out = np.zeros((int(seconds * RATE), 2))
    for at, x in events:
        a = int(at * RATE)
        n = min(len(x), len(out) - a)
        if n > 0:
            out[a:a + n] += x[:n]
    return out


def trim(x):
    m = np.abs(x).max(axis=1)
    k = np.nonzero(m > m.max() * 0.003)[0]
    return x[max(0, k[0] - 200):k[-1] + 2000]


def talkers(z, who):
    names = sorted(n for n in z.namelist() if re.search(rf"/{who}[A-Z]\d+_\d+\.wav$", n))
    return names


def speech_woman():
    z = archive(TSP)
    n = talkers(z, "F")
    n = n[120:128]
    return np.concatenate([decode("", data=z.read(k)) for k in n])[:20 * RATE], n


def speech_two():
    """A man on the left and a woman on the right, in turns, with the ends overlapping."""
    z = archive(TSP)
    m, f = talkers(z, "M"), talkers(z, "F")
    at, ev, used = 0.0, [], []
    for i in range(8):
        k = (m if i % 2 == 0 else f)[70 + i]
        x = trim(decode("", data=z.read(k)))
        ev.append((at, pan(x, -0.5 if i % 2 == 0 else 0.6)))
        used.append(k)
        at += len(x) / RATE - 0.25
    return place(ev, min(at, 20)), used


def singing():
    z = archive(VOCAL)
    n = [k for k in z.namelist() if "MACOSX" not in k and k.endswith(".wav") and "/female1/" in k and "excerpts/vibrato" in k]
    n.sort()
    x = np.concatenate([decode("", data=z.read(k)) for k in n[:3]])
    return x[:20 * RATE], n[:3]


def castanets():
    """Single strokes from an anechoic room, put together to a rhythm."""
    page = get(IOWA + "MIShandpercussion.html").decode("latin1")
    names = sorted(set(re.findall(r'href="(sound files/[^"]*castanets/[^"]*\.(?:ff|mf)[^"]*\.aif)"', page)))
    hits = [trim(decode("", data=get(IOWA + urllib.parse.quote(k)))) for k in names]
    hits = [h[:int(.35 * RATE)] for h in hits if np.abs(h).max() > .02]
    rng = np.random.default_rng(7)
    ev, t = [], 0.3
    while t < 14:
        for d, v in ((0, 1.0), (.25, .5), (.375, .5), (.5, .8), (.625, .45), (.6875, .45), (.75, .7), (.875, .5)):
            h = hits[rng.integers(len(hits))]
            ev.append((t + d * 1.1, pan(h / np.abs(h).max() * v * .7, rng.uniform(-.6, .6))))
        t += 1.1
    return place(ev, 14.5), names


def bells():
    page = get(IOWA + "MISbells.html").decode("latin1")
    names = sorted(set(re.findall(r'href="([^"]*\.aif)"', page)))
    names = [k for k in names if ".ff." in k][:3]
    x = np.concatenate([decode("", data=get(IOWA + urllib.parse.quote(k)))[:9 * RATE] for k in names])
    return x[:20 * RATE], names


def trumpet():
    page = get(IOWA + "MISBbtrumpet.html").decode("latin1")
    names = sorted(set(re.findall(r'href="([^"]*\.aiff)"', page)))
    names = [k for k in names if ".vib.ff.C4B4" in k or ".vib.ff.C5B5" in k]
    x = np.concatenate([decode("", data=get(IOWA + urllib.parse.quote(k)))[:10 * RATE] for k in names])
    return x, names


def drums():
    z = archive(GROOVE)
    n = sorted(k for k in z.namelist() if k.endswith(".wav") and "_beat_" in k and "rock" in k and z.getinfo(k).file_size > 5_000_000)
    return decode("", data=z.read(n[0]))[8 * RATE:24 * RATE], n[:1]


def cut(url, start, length):
    return lambda: (decode(url() if callable(url) else url, start, length), [f"{start} s to {start + length} s"])


def item(name, path):
    return IA + name + "/" + urllib.parse.quote(path)


PD = "public domain mark"
SOURCES = {
    "speech_woman": (speech_woman, TSP, "Simplified BSD (TSP speech database, P. Kabal, McGill University)"),
    "speech_two": (speech_two, TSP, "Simplified BSD (TSP speech database, P. Kabal, McGill University)"),
    "singing": (singing, VOCAL, "CC BY 4.0 (VocalSet, J. Wilkins and others)"),
    "castanets": (castanets, IOWA + "MIShandpercussion.html", FREE),
    "bells": (bells, IOWA + "MISbells.html", FREE),
    "trumpet": (trumpet, IOWA + "MISBbtrumpet.html", FREE),
    "drums": (drums, GROOVE, "CC BY 4.0 (Groove MIDI Dataset, Google)"),
    "applause": (cut(lambda: commons("F1-Race-Crowd-Applause-Air-Horns.wav"), 2, 20), "Wikimedia Commons, F1-Race-Crowd-Applause-Air-Horns.wav", "CC BY 4.0 (WebbFilmsUK)"),
    "guitar": (cut(lambda: commons("Legend (Leyenda) performed by Michael Laucke.flac"), 20, 20), "Wikimedia Commons, Legend (Leyenda) performed by Michael Laucke.flac", "public domain (Michael Laucke)"),
    "piano": (cut(item("MusopenCollectionAsFlac", "Bach_GoldbergVariations/JohannSebastianBach-06-GoldbergVariationsBwv.988-Variation5.flac"), 5, 20), "archive.org, MusopenCollectionAsFlac", PD + " (Musopen)"),
    "orchestra_loud": (cut(item("musopen-dvd-in-lossless-flac-format", "Beethoven - Symphony No 3 Eroica/Symphony No. 3 in E Flat Major Eroica, Op. 55 - IV. Finale Allegro molto.flac"), 0, 20), "archive.org, musopen-dvd-in-lossless-flac-format", PD + " (Musopen)"),
    "orchestra_quiet": (cut(item("musopen-dvd-in-lossless-flac-format", "Borodin - In The Steppes Of Central Asia/In The Steppes of Central Asia.flac"), 5, 20), "archive.org, musopen-dvd-in-lossless-flac-format", PD + " (Musopen)"),
    "string_quartet": (cut(item("MusopenCollectionAsFlac", "Beethoven_StringQuartetNo.6inBFlatMajorOp.18/LudwigVanBeethoven-StringQuartetNo.6InBFlatMajorOp.18No.6-01-AllegroConBrio.flac"), 30, 20), "archive.org, MusopenCollectionAsFlac", PD + " (Musopen)"),
    "electronic": (cut(item("yarn014", "02-Chump_Change-East_feat._Deserved.wav"), 90, 20), "archive.org, yarn014", "CC BY 4.0 (Chump Change)"),
    "band": (cut(lambda: commons("Pop RockBrit (exploration guitares et sax).flac"), 60, 20), "Wikimedia Commons, Pop RockBrit (exploration guitares et sax).flac", "CC BY-SA 4.0 (Claude Reid)"),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    book = OUT + "/clips.json"
    notes = json.load(open(book)) if os.path.exists(book) else {}
    for name, (make, source, licence) in SOURCES.items():
        path = f"{OUT}/{name}.wav"
        if name in notes and os.path.exists(path):
            continue
        try:
            x, parts = make()
        except Exception as e:
            print(name, "FAILED", repr(e)[:300], flush=True)
            continue
        n = int(.01 * RATE)
        ramp = np.linspace(0, 1, n)[:, None]
        x = x.copy()
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
        # Single notes and voices were recorded with much room above them.
        top = np.abs(x).max()
        if top > .99 or name in ("singing", "bells", "trumpet", "castanets", "speech_woman", "speech_two"):
            x *= .7 / top
        d = np.rint(x * 32767).astype("<i2").tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-bitexact", path], input=d, check=True)
        s = np.abs(np.fft.rfft(x[:len(x) // 4096 * 4096].mean(axis=1).reshape(-1, 4096) * np.hanning(4096), axis=1)) ** 2
        s = 10 * np.log10(s.mean(axis=0) + 1e-12)
        top = int(np.nonzero(s > s.max() - 90)[0][-1] * RATE / 4096)
        notes[name] = dict(source=source, licence=licence, parts=parts, seconds=round(len(x) / RATE, 2), highest_hz=top,
                           rms_db=round(float(10 * np.log10((x ** 2).mean() + 1e-12)), 1), sha256=hashlib.sha256(open(path, "rb").read()).hexdigest())
        print(name, {k: notes[name][k] for k in ("seconds", "highest_hz", "rms_db", "parts")}, flush=True)
        json.dump(notes, open(book, "w"), indent=1)


main()
