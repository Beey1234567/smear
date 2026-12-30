"""Quick look at encoders: near.py CLIPS_DIR KBITS[,KBITS..] [-c CHANNELS] [-v] [-only CLIP,CLIP] NAME=COMMAND ...
In a command IN and OUT stand for the WAV and the new file, KBITS for the rate. For each clip: near_visqol (the quick copy of ViSQOL
in libs/aac/bench/near_visqol.c, built into ~/w, mean of left and right), PEAQ (GstPEAQ in ~/w/peaq), and the rate of the packets.
Results of commands without "bbopus" are kept in ~/w/near-opus.json. The first name is what the others are compared with."""
import concurrent.futures as cf, json, os, subprocess, sys, tempfile
import numpy as np

W = os.path.expanduser("~/w")
BOOK = W + "/near-opus.json"


def samples(path, ch):
    d = subprocess.run(["ffmpeg", "-v", "error", "-c:a", "libopus", "-i", path, "-ac", str(ch), "-f", "f32le", "-"] if path.endswith(".opus") else
                       ["ffmpeg", "-v", "error", "-i", path, "-ac", str(ch), "-f", "f32le", "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(d, "<f4").reshape(-1, ch)


def near(a, b):
    r = subprocess.run([W + "/near_visqol", W + "/visqol/model/libsvm_nu_svr_model.txt", str(len(a))], input=a.tobytes() + b.tobytes(), stdout=subprocess.PIPE, check=True)
    return float(r.stdout.split()[0])


def packet_bytes(path):
    """Bytes of all packets of an Ogg file without the two headers."""
    d, at, sizes, cur = open(path, "rb").read(), 0, [], 0
    while at < len(d):
        n = d[at + 26]
        for s in d[at + 27:at + 27 + n]:
            cur += s
            if s < 255:
                sizes.append(cur)
                cur = 0
        at += 27 + n + sum(d[at + 27:at + 27 + n])
    return sum(sizes[2:])


def one(src, cmd, kbits, ch):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        if ch == 1:
            subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-bitexact", t + "/in.wav"], check=True)
            src = t + "/in.wav"
        out = t + "/x.opus"
        r = subprocess.run(["bash", "-c", cmd.replace("KBITS", str(kbits)).replace("IN", src).replace("OUT", out)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout)
        a, b = samples(src, ch), samples(out, ch)
        if len(a) != len(b):
            print("length", src, len(a), len(b))
        n = min(len(a), len(b))
        a, b = a[:n], b[:n]
        v = [near(a[:, c].copy(), b[:, c].copy()) for c in range(ch)]
        for k, x in (("a", a), ("b", b)):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", str(ch), "-i", "-", f"{t}/{k}.wav"], input=x.tobytes(), check=True)
        p = subprocess.run([W + "/peaq/bin/peaq", t + "/a.wav", t + "/b.wav"], env=dict(os.environ, GST_PLUGIN_PATH=W + "/peaq/lib/gstreamer-1.0"), stdout=subprocess.PIPE, text=True).stdout
        return dict(v=sum(v) / len(v), odg=float(p.split("Grade:")[1].split()[0]), kbit=packet_bytes(out) * 8 / (n / 48))


def main():
    a, ch, full, only = sys.argv[1:], 2, False, None
    clips, rates, enc = a[0], [int(k) for k in a[1].split(",")], []
    i = 2
    while i < len(a):
        if a[i] == "-c": ch, i = int(a[i + 1]), i + 1
        elif a[i] == "-v": full = True
        elif a[i] == "-only": only, i = a[i + 1].split(","), i + 1
        else: enc.append(a[i].split("=", 1))
        i += 1
    names = only or sorted(f[:-4] for f in os.listdir(clips) if f.endswith(".wav"))
    book = json.load(open(BOOK)) if os.path.exists(BOOK) else {}
    got, jobs = {}, {}
    with cf.ThreadPoolExecutor(4) as pool:
        for k in rates:
            for n, cmd in enc:
                for c in names:
                    key = f"{clips}|{c}|{k}|{ch}|{cmd}"
                    if key in book: got[c, n, k] = book[key]
                    else: jobs[pool.submit(one, f"{clips}/{c}.wav", cmd, k, ch)] = (c, n, k, key)
        for f in cf.as_completed(jobs):
            c, n, k, key = jobs[f]
            got[c, n, k] = f.result()
            if "bbopus" not in key: book[key] = got[c, n, k]
    json.dump(book, open(BOOK, "w"))
    for k in rates:
        print(f"{k} kbit/s, {ch} channel(s)")
        if full:
            print(" " * 16 + "".join(f"{n:>21}" for n, _ in enc))
            for c in names:
                print(f"{c:16}" + "".join(f"{got[c, n, k]['v']:9.3f}{got[c, n, k]['odg']:6.2f}{got[c, n, k]['kbit']:6.1f}" for n, _ in enc))
        ref = enc[0][0]
        for n, _ in enc:
            v, o = (np.array([got[c, n, k][m] for c in names]) for m in ("v", "odg"))
            rv, ro = (np.array([got[c, ref, k][m] for c in names]) for m in ("v", "odg"))
            print(f"  {n:20} visqol median {np.median(v):.3f} mean {v.mean():.3f} worst diff {(v - rv).min():+.3f} {names[int((v - rv).argmin())]:15} | "
                  f"odg median {np.median(o):.2f} mean {o.mean():.2f} worst diff {(o - ro).min():+.2f} {names[int((o - ro).argmin())]:15} | kbit {np.mean([got[c, n, k]['kbit'] for c in names]):.1f}")


main()
