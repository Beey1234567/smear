"""The test files of the IETF working group: ietf.py BBFLAC FLAC DIR OUT.json

Every file is decoded with bbflac, the reference program and ffmpeg. Files that bbflac takes must give the same sound as both
(as whole numbers in their own depth), and once more after they went through `bbflac encode`; for 1, 2 and 4 threads the
result must be the same. Files that are refused are listed with the message."""
import glob, hashlib, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

BB, FLAC, DIR, OUT = [os.path.abspath(a) if os.path.exists(a) else a for a in sys.argv[1:5]]


def run(*c):
    p = subprocess.run(c, capture_output=True)
    return p.returncode, p.stderr.decode(errors="replace").strip()


def raw(path, kind):
    """The samples of any file through ffmpeg, as md5 of 32 bit numbers."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-f", "s32le", "-c:a", "pcm_s32le", "-"], capture_output=True)
    return hashlib.md5(p.stdout).hexdigest(), len(p.stdout), p.stderr.decode(errors="replace").strip()[:200]


def digest(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def one(f):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        r = dict(file=os.path.relpath(f, DIR))
        a = f"{d}/a.wav"
        code, said = run(BB, "decode", f, "-o", a)
        r["said"] = said
        r["taken"] = code == 0
        same = [digest(a)]
        for t in "1", "2":
            c, s = run(BB, "decode", f, "--threads", t, "-o", f"{d}/t.wav")
            same.append(digest(f"{d}/t.wav"))
            if (c, s) != (code, said):
                same.append("another message: " + s)
            if os.path.exists(f"{d}/t.wav"):
                os.remove(f"{d}/t.wav")
        r["threads"] = len(set(same)) == 1
        c, s = run(FLAC, "-d", "-s", "-f", "-o", f"{d}/f.wav", f)
        r["flac"] = c == 0
        if c:
            r["flac_said"] = s.splitlines()[-1][-160:] if s else ""
        ours, theirs, direct = raw(a, 0) if code == 0 else None, raw(f"{d}/f.wav", 0) if c == 0 else None, raw(f, 0)
        r["ffmpeg_said"] = direct[2]
        if code == 0:
            r["as_flac"] = theirs is not None and ours[:2] == theirs[:2]
            r["as_ffmpeg"] = ours[:2] == direct[:2]
            c, s = run(BB, "encode", a, "-o", f"{d}/b.flac")
            r["encoded"] = c == 0
            c1, s1 = run(FLAC, "-t", "-s", f"{d}/b.flac")
            c2, _ = run(BB, "decode", f"{d}/b.flac", "-o", f"{d}/b.wav")
            r["again"] = c1 == 0 and not s1 and c2 == 0 and raw(f"{d}/b.wav", 0)[:2] == ours[:2] and raw(f"{d}/b.flac", 0)[:2] == ours[:2]
            if s1:
                r["test_said"] = s1[-200:]
        return r


files = sorted(glob.glob(f"{glob.escape(DIR)}/*/*.flac"))
with ThreadPoolExecutor(4) as ex:
    rows = list(ex.map(one, files))
json.dump(rows, open(OUT, "w"), indent=1)
for r in rows:
    if r["taken"]:
        bad = [k for k in ("as_flac", "as_ffmpeg", "encoded", "again", "threads") if not r[k]]
        if bad or r["said"]:
            print(r["file"], "| NOT EQUAL:" if bad else "", " ".join(bad), "|", r["said"].replace("\n", "; ")[:300], "|", r["ffmpeg_said"][:80])
    else:
        print(r["file"], "| REFUSED:", r["said"], "| flac:", r.get("flac_said", "takes it"), "| threads", r["threads"])
print(len(rows), "files,", sum(r["taken"] for r in rows), "taken,", sum(r["taken"] and r["as_flac"] and r["as_ffmpeg"] and r["again"] and r["threads"] for r in rows), "of them equal everywhere")
