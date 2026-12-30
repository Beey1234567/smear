"""Fetches a second set of clips, which was not used for tuning: more_clips.py OUT_DIR
Uses the functions and the archives of libs/aac/bench/clips.py, other recordings from them. Sources and licences are written to
OUT_DIR/clips.json; the sounds are not in the repository, their checksums are in results/more-clips.json."""
import os, re, sys, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(HERE + "/../../aac/bench/clips.py").read().rsplit("\nmain()", 1)[0])


def talk(who, start):
    def f():
        z = archive(TSP)
        n = talkers(z, who)[start:start + 8]
        return np.concatenate([decode("", data=z.read(k)) for k in n])[:20 * RATE], n
    return f


def sing_man():
    z = archive(VOCAL)
    n = sorted(k for k in z.namelist() if "MACOSX" not in k and k.endswith(".wav") and "/male3/" in k and "excerpts" in k)[:4]
    return np.concatenate([decode("", data=z.read(k)) for k in n])[:20 * RATE], n


def notes(page, want):
    def f():
        text = get(IOWA + page).decode("latin1")
        names = [k for k in sorted(set(re.findall(r'href="([^"]*\.aiff?)"', text))) if re.search(want, k)][:3]
        return np.concatenate([decode("", data=get(IOWA + urllib.parse.quote(k)))[:8 * RATE] for k in names])[:20 * RATE], names
    return f


def funk():
    z = archive(GROOVE)
    n = sorted(k for k in z.namelist() if k.endswith(".wav") and "_beat_" in k and "funk" in k and z.getinfo(k).file_size > 5_000_000)
    return decode("", data=z.read(n[3]))[10 * RATE:30 * RATE], n[3:4]


A, D = "MusopenCollectionAsFlac", "musopen-dvd-in-lossless-flac-format"
VOICE = "Simplified BSD (TSP speech database, P. Kabal, McGill University)"
SOURCES = {
    "speech_man": (talk("M", 40), TSP, VOICE),
    "speech_woman2": (talk("F", 300), TSP, VOICE),
    "singing_man": (sing_man, VOCAL, "CC BY 4.0 (VocalSet, J. Wilkins and others)"),
    "flute": (notes("MISflute.html", r"vib\.ff"), IOWA + "MISflute.html", FREE),
    "marimba": (notes("MISmarimba.html", r"\.ff\."), IOWA + "MISmarimba.html", FREE),
    "drums_funk": (funk, GROOVE, "CC BY 4.0 (Groove MIDI Dataset, Google)"),
    "piano_sonata": (cut(item(A, "Schubert_SonataInAMinorD.959/FranzSchubert-SonataInAMinorD.959-03-Scherzo.AllegroVivace.flac"), 10, 20), "archive.org, " + A, PD + " (Musopen)"),
    "quartet2": (cut(item(A, "Dvorak_StringQuartetNo.12inFMajorOp.96/AntonnDvorak-StringQuartetNo.12InFMajorOp.96American-03-MoltoVivace.flac"), 5, 20), "archive.org, " + A, PD + " (Musopen)"),
    "orchestra_mountain": (cut(item(D, "Grieg - Peer Gynt/Peer Gynt Suite No. 1, Op. 46 - IV. In the Hall Of The Mountain King.flac"), 110, 20), "archive.org, " + D, PD + " (Musopen)"),
    "orchestra_slow": (cut(item(D, "Brahms - Symphony No 3/Symphony No. 3 in F Major, Op. 90 - II. Andante.flac"), 20, 20), "archive.org, " + D, PD + " (Musopen)"),
    "electronic2": (cut(item("yarn014", "02-Chump_Change-East_feat._Deserved.wav"), 20, 20), "archive.org, yarn014", "CC BY 4.0 (Chump Change)"),
    "band2": (cut(lambda: commons("Pop RockBrit (exploration guitares et sax).flac"), 140, 20), "Wikimedia Commons, Pop RockBrit (exploration guitares et sax).flac", "CC BY-SA 4.0 (Claude Reid)"),
}
main()
