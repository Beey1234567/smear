"""Quick look at encoders: near.py CLIPS_DIR KBITS[,KBITS..] [-c CHANNELS] [-v] NAME=COMMAND ...
Like quality.py, but with near_visqol (built from near_visqol.c into ~/w) in place of the real ViSQOL. Results of a command that
does not contain "bbaac" are kept in ~/w/near.json. -v shows every clip. The first name is what the others are compared with."""
import concurrent.futures as cf, json, os, shlex, subprocess, sys, tempfile
import numpy as np

W = os.path.expanduser("~/w")
BOOK = W + "/near.json"


def samples(path, ch=2):
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", str(ch), "-f", "f32le", "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(d, "<f4").reshape(-1, ch)


def near(a, b):
    r = subprocess.run([W + "/near_visqol", W + "/visqol/model/libsvm_nu_svr_model.txt", str(len(a))], input=a.tobytes() + b.tobytes(), stdout=subprocess.PIPE, check=True)
    v = [float(x) for x in r.stdout.split()]
    return v[0], v[1:]


def one(src, cmd, kbits, ch):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        if ch == 1:
            subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-bitexact", t + "/in.wav"], check=True)
            src = t + "/in.wav"
        out = t + "/x.m4a"
        c = cmd.replace("IN", shlex.quote(src)).replace("OUT", out).replace("BPS", str(kbits * 1000))
        r = subprocess.run(["bash", "-o", "pipefail", "-c", c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout)
        a, b = samples(src, ch), samples(out, ch)
        size = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=size", "-of", "csv=p=0", out], stdout=subprocess.PIPE, text=True).stdout
        size = sum(int(x) for x in size.replace(",", " ").split())
        b = b[:len(a)]
        v = [near(a[:, c].copy(), b[:, c].copy()) for c in range(ch if ch == 1 or not np.array_equal(a[:, 0], a[:, 1]) else 1)]
        for n, x in (("a", a), ("b", b)):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", str(ch), "-i", "-", f"{t}/{n}.wav"], input=x.tobytes(), check=True)
        p = subprocess.run([W + "/peaq/bin/peaq", t + "/a.wav", t + "/b.wav"], env=dict(os.environ, GST_PLUGIN_PATH=W + "/peaq/lib/gstreamer-1.0"), stdout=subprocess.PIPE, text=True).stdout
        odg = float(p.split("Grade:")[1].split()[0])
        return dict(v=float(np.mean([x[0] for x in v])), odg=odg, kbit=size * 8 / (len(a) / 48000) / 1000, bands=np.mean([x[1] for x in v], axis=0).round(4).tolist())


def main():
    argv = sys.argv[1:]
    full = "-v" in argv
    argv = [a for a in argv if a != "-v"]
    ch = 2
    if "-c" in argv:
        i = argv.index("-c")
        ch = int(argv[i + 1])
        del argv[i:i + 2]
    clips, rates = argv[0], [int(x) for x in argv[1].split(",")]
    enc = [a.split("=", 1) for a in argv[2:]]
    book = json.load(open(BOOK)) if os.path.exists(BOOK) else {}
    names = sorted(c[:-4] for c in os.listdir(clips) if c.endswith(".wav"))
    got = {}
    with cf.ThreadPoolExecutor(4) as pool:
        jobs = {}
        for k in rates:
            for n, cmd in enc:
                for c in names:
                    key = f"{c}|{k}|{ch}|{cmd}"
                    if key in book:
                        got[c, n, k] = book[key]
                    else:
                        jobs[pool.submit(one, f"{clips}/{c}.wav", cmd, k, ch)] = (c, n, k, key)
        for f in cf.as_completed(jobs):
            c, n, k, key = jobs[f]
            got[c, n, k] = f.result()
            if "bbaac" not in key:
                book[key] = got[c, n, k]
    json.dump(book, open(BOOK, "w"))
    for k in rates:
        print(f"{k} kbit/s, {ch} channel(s)")
        if full:
            print(" " * 16 + "".join(f"{n:>19}" for n, _ in enc))
            for c in names:
                print(f"{c:16}" + "".join(f"{got[c, n, k]['v']:8.3f}{got[c, n, k]['odg']:6.2f}{got[c, n, k]['kbit']:5.0f}" for n, _ in enc))
        ref = enc[0][0]
        for n, _ in enc:
            v, o = (np.array([got[c, n, k][m] for c in names]) for m in ("v", "odg"))
            rv, ro = (np.array([got[c, ref, k][m] for c in names]) for m in ("v", "odg"))
            print(f"  {n:22} visqol median {np.median(v):.3f} mean {v.mean():.3f} worst diff {(v - rv).min():+.3f} {names[int((v - rv).argmin())]:15} | "
                  f"odg median {np.median(o):.2f} mean {o.mean():.2f} worst diff {(o - ro).min():+.2f} {names[int((o - ro).argmin())]:15} | kbit {np.mean([got[c, n, k]['kbit'] for c in names]):.1f}")


main()
