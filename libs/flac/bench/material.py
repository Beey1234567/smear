"""Fetches the sounds for the measurements: material.py OUT_DIR [NAME ...]

Each name in SETS becomes OUT_DIR/NAME.wav of exactly the length given there, by joining recordings. Sources and terms are in
SETS and SOURCES. The sets for tuning and for the final numbers have no recording in common. Nothing is stored in the repository."""
import http.client, io, os, re, struct, subprocess, sys, urllib.parse, urllib.request, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor

AGENT = {"User-Agent": "smear-test-fetch/1.0"}
IA = "https://archive.org/download/"
MUSOPEN = "MusopenCollectionAsFlac/"
VCTK = "https://datashare.ed.ac.uk/download/DS_10283_3443.zip"
TSP = "http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip"
SOURCES = {
    "MusopenCollectionAsFlac": "archive.org, Musopen, public domain mark 1.0",
    "gt427PureCamomileJam-PureCamomileJam": "archive.org, Pure Camomile Jam, CC0 1.0",
    "PS-ACIDplanetCollection": "archive.org, Tobias Peterson, CC BY 3.0",
    "GSP-AP_Collection_V1-4": "archive.org, George P. Peterson, CC BY 3.0",
    VCTK: "University of Edinburgh, CSTR VCTK Corpus 0.92, CC BY 4.0",
    TSP: "McGill University, TSP speech database, P. Kabal, Simplified BSD",
}
S784 = MUSOPEN + "Schubert_SonataInAMinorD.784/FranzSchubert-SonataInAMinorD.784-0"
S845 = MUSOPEN + "Schubert_SonataInAMinorD.845/FranzSchubert-SonataInAMinorD.845-0"
S850 = MUSOPEN + "Schubert_SonataInDMajorD.850/FranzSchubert-SonataInDMajorD.850-0"
BRAHMS = MUSOPEN + "Brahms_SymphonyNo.1inCMinor/JohannesBrahms-SymphonyNo.1InCMinorOp.68-0"
MOZART = MUSOPEN + "Mozart_SymphonyNo.40inGMinor/WolfgangAmadeusMozart-SymphonyNo.40InGMinorK.550-0"
GOLD = MUSOPEN + "Bach_GoldbergVariations/JohannSebastianBach-0"
JAM = "gt427PureCamomileJam-PureCamomileJam/"
ACID = "PS-ACIDplanetCollection/"
GSP = "GSP-AP_Collection_V1-4/"

# name: (seconds, rate, channels, bits, list of files)
SETS = {
    # For tuning.
    "tune-band": (600, 44100, 2, 16, [GSP + n + ".flac" for n in ("02-Rock_Beating-v1", "10-Night_Runners-v1")]),
    "tune-harpsichord": (600, 44100, 2, 24, [GOLD + n for n in ("1-GoldbergVariationsBwv.988-Aria.flac", "2-GoldbergVariationsBwv.988-Variation1.flac", "3-GoldbergVariationsBwv.988-Variation2.flac", "4-GoldbergVariationsBwv.988-Variation3.CanonOnTheUnison.flac")]),
    "tune-orchestra": (600, 44100, 2, 24, [MOZART + n for n in ("1-MoltoAllegro.flac", "3-MenuettoAllegretto.flac")]),
    "tune-speech": (600, 48000, 1, 16, "vctk 0"),
    # For the final numbers, an hour each.
    "rock": (3600, 44100, 2, 16, [JAM + n + ".flac" for n in ("01Rebellion", "02AnotherQueen", "03YouDontUnderstand", "04TwilightTime", "05Grass", "06BornToFight", "07Unity", "08Beast", "09VampireGirl", "10PureCamomileJam")]
             + [ACID + n + ".flac" for n in ("DayDreamer", "IPlayMusic", "LIT", "LonelyKnight", "PsychoThump", "RockTheBeat")]),
    "piano": (3600, 44100, 2, 16, [S784 + "1-AllegroGiusto.flac", S784 + "2-Andante.flac", S784 + "3-AllegroVivace.flac", S845 + "1-Moderato.flac", S845 + "2-AndantePocoMosso.flac",
             S845 + "3-Scherzo.AllegroVivace-Trio.UnPocoPiuLento.flac", S845 + "4-Rondo.AllegroVivace.flac", S850 + "1-AllegroVivace.flac"]),
    "orchestra24": (3600, 48000, 2, 24, [BRAHMS + "1-UnPocoSostenuto-Allegro.flac", BRAHMS + "2-AndanteSostenuto.flac", BRAHMS + "3-UnPocoAllegrettoEGrazioso.flac", BRAHMS + "4-Adagio-PiAndante-AllegroNonTroppoMaConBrio.flac",
                    MUSOPEN + "Brahms_TragicOverture/JohannesBrahms-TragicOverture.flac", MUSOPEN + "Beethoven_CoriolanOverture/LudwigVanBeethoven-CoriolanOverture.flac"]),
    "speech-tsp": (3600, 48000, 1, 16, "tsp"),
    "speech-vctk": (3600, 48000, 1, 16, "vctk 1"),
}


def get(url, span=None):
    h = dict(AGENT, **({"Range": "bytes=%d-%d" % span} if span else {}))
    for left in (3, 2, 1, 0):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120).read()
        except (OSError, http.client.HTTPException):
            if not left:
                raise


def pcm(data, rate, channels, bits, cache=None):
    """Any sound file as raw samples; the rate must be right already, except where the source is a mix of rates."""
    cmd = ["ffmpeg", "-v", "error", "-i", "-", "-map", "0:a:0", "-ar", str(rate), "-ac", str(channels), "-f", f"s{bits}le", "-"]
    return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, check=True).stdout


def vctk(part, need, rate):
    """The corpus is a zip in a zip, so it can only be read from its start. Part 0 takes the first speakers, part 1 later ones."""
    raw = zlib.decompressobj(-15)
    start = 5297
    head = get(VCTK, (start, start + 29))
    n, e = struct.unpack("<HH", head[26:30])
    start += 30 + n + e
    out, have, buf, at, who = [], 0, b"", start, []
    while have < need:
        buf += raw.decompress(get(VCTK, (at, at + (64 << 20) - 1)))
        at += 64 << 20
        p = 0
        while p + 30 < len(buf):
            assert buf[p:p + 4] == b"PK\3\4"
            cs, us, nl, el = struct.unpack("<IIHH", buf[p + 18:p + 30])
            name = buf[p + 30:p + 30 + nl].decode()
            end = p + 30 + nl + el + cs
            if end > len(buf):
                break
            m = re.search(r"wav48.*/(\w+)_\d+_mic1\.flac$", name)
            if m:
                if m[1] not in who:
                    who.append(m[1])
                # Three speakers for tuning, the others for the final numbers.
                if (who.index(m[1]) < 3) == (part == 0) and have < need:
                    d = buf[p + 30 + nl + el:end]
                    d = zlib.decompress(d, -15) if struct.unpack("<H", buf[p + 8:p + 10])[0] else d
                    out.append(pcm(d, rate, 1, 16))
                    have += len(out[-1])
            p = end
        buf = buf[p:]
        if part == 0 and len(who) > 3:
            break
    return b"".join(out)


def tsp(rate):
    z = zipfile.ZipFile(io.BytesIO(get(TSP)))
    out = []
    for n in sorted(z.namelist()):
        if n.lower().endswith(".wav"):
            out.append(pcm(z.read(n), rate, 1, 16))
    return b"".join(out)


def make(name, out):
    seconds, rate, channels, bits, src = SETS[name]
    need = seconds * rate * channels * bits // 8
    if src == "tsp":
        d = tsp(rate)
    elif isinstance(src, str):
        d = vctk(int(src.split()[1]), need, rate)
    else:
        with ThreadPoolExecutor(4) as ex:
            d = b"".join(ex.map(lambda f: pcm(get(IA + urllib.parse.quote(f)), rate, channels, bits), src))
    whole = len(d)
    while len(d) < need:            # a set that is a little short starts again
        d += d[:need - len(d)]
    tmp = f"{out}/{name}.part.wav"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", f"s{bits}le", "-ar", str(rate), "-ac", str(channels), "-i", "-", "-c:a", f"pcm_s{bits}le", "-bitexact", tmp]
    subprocess.run(cmd, input=d[:need], check=True)
    os.rename(tmp, f"{out}/{name}.wav")
    print(name, "ok", f"{min(whole, need) / need * seconds:.0f} s of sound, no repeat" if whole >= need else f"{whole / need * seconds:.0f} s, then from the start again", flush=True)


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    for n in sys.argv[2:] or SETS:
        make(n, sys.argv[1])
