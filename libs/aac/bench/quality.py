"""Quality of encoders on the clips: quality.py CLIPS_DIR OUT.json KBITS[,KBITS..] [--mono] NAME=COMMAND ...
In a command IN, OUT and BPS stand for the WAV, the new file and the bit rate. A name that is in OUT.json for the same clip and
rate is not measured again, except with --again NAME. Three numbers per clip:
visqol  Google's ViSQOL v3 in audio mode, 1 to 5, mean of the left and right channel, each measured alone (it mixes to mono otherwise)
odg     PEAQ, basic version, from GstPEAQ, 0 (no difference) to -4; it listens to both channels
nmr     total noise-to-mask ratio in dB from the same program
Needs ~/w/visqol (built) and ~/w/peaq (installed), or VISQOL and PEAQ."""
import concurrent.futures as cf, json, os, re, shlex, subprocess, sys, tempfile
import numpy as np

HOME = os.path.expanduser("~/w")
VISQOL = os.environ.get("VISQOL", HOME + "/visqol")
PEAQ = os.environ.get("PEAQ", HOME + "/peaq")


def sh(cmd, **k):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **k).stdout


MONO = "--mono" in sys.argv


def samples(path):
    """Always two channels; mono twice the same."""
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", path] + (["-af", "pan=stereo|c0=c0|c1=c0"] if MONO else []) + ["-f", "f32le", "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(d, "<f4").reshape(-1, 2)


def wav(path, x, channels):
    d = np.clip(np.rint(x * 32768), -32768, 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", str(channels), "-i", "-", path], input=d, check=True)


def visqol(ref, deg):
    out = sh([VISQOL + "/bazel-bin/visqol", "--reference_file", ref, "--degraded_file", deg, "--similarity_to_quality_model",
              VISQOL + "/model/libsvm_nu_svr_model.txt"])
    return float(re.search(r"MOS-LQO:\s+(\S+)", out).group(1))


def peaq(ref, deg):
    env = dict(os.environ, GST_PLUGIN_PATH=PEAQ + "/lib/gstreamer-1.0")
    out = sh(["gst-launch-1.0", "-q", "filesrc", "location=" + ref, "!", "wavparse", "!", "audioconvert", "!", "peaq.ref", "filesrc", "location=" + deg, "!",
              "wavparse", "!", "audioconvert", "!", "peaq.test", "peaq", "name=peaq", "console-output=true"], env=env)
    m = {k.strip(): float(v) for k, v in re.findall(r"^\s*([A-Za-z_ 0-9]+?)B?:\s+(-?[0-9.]+)\s*$", out, re.M)}
    if "Objective Difference Grade" not in m:
        raise RuntimeError(out)
    return m


def one(clip, src, name, cmd, kbits):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        out = f"{t}/x.m4a"
        if MONO:
            sh(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-bitexact", t + "/in.wav"])
            src = t + "/in.wav"
        c = cmd.replace("IN", shlex.quote(src)).replace("OUT", out).replace("BPS", str(kbits * 1000))
        sh(["bash", "-o", "pipefail", "-c", c])
        a, b = samples(src), samples(out)
        # The bits of the sound itself, without the container.
        size = sum(int(x) for x in sh(["ffprobe", "-v", "error", "-show_entries", "packet=size", "-of", "csv=p=0", out]).replace(",", " ").split())
        r = dict(clip=clip, name=name, kbits=kbits, real=round(size * 8 / (len(a) / 48000) / 1000, 1), length=len(b) - len(a))
        # Where the best match is, in samples: 0 unless the file or its reader has the delay wrong.
        n = min(len(a), len(b), 1 << 19)
        f = np.fft.irfft(np.fft.rfft(b[:n].sum(axis=1), 2 * n) * np.conj(np.fft.rfft(a[:n].sum(axis=1), 2 * n)))
        at = int(np.argmax(f))
        r["shift"] = at if at < n else at - 2 * n
        y = np.zeros_like(a)
        k = max(0, -r["shift"])
        s = max(0, r["shift"])
        m = min(len(a) - k, len(b) - s)
        y[k:k + m] = b[s:s + m]
        r["snr"] = round(float(10 * np.log10((a.astype(float) ** 2).sum() / (((a - y).astype(float)) ** 2).sum())), 2)
        v = []
        for ch in (0, 1):
            wav(f"{t}/a{ch}.wav", a[:, ch], 1)
            wav(f"{t}/b{ch}.wav", y[:, ch], 1)
            if ch == 0 or not np.array_equal(a[:, 0], a[:, 1]):
                v.append(visqol(f"{t}/a{ch}.wav", f"{t}/b{ch}.wav"))
        r["visqol"] = round(sum(v) / len(v), 4)
        wav(f"{t}/a.wav", a, 2)
        wav(f"{t}/b.wav", y, 2)
        p = peaq(f"{t}/a.wav", f"{t}/b.wav")
        r["odg"] = p["Objective Difference Grade"]
        r["nmr"] = p.get("Total NMR")
        r["command"] = cmd
        return r


def main():
    argv = [a for a in sys.argv[1:] if a != "--mono"]
    again = set()
    while "--again" in argv:
        i = argv.index("--again")
        again.add(argv[i + 1])
        del argv[i:i + 2]
    clips, book, rates = argv[0], argv[1], [int(k) for k in argv[2].split(",")]
    encoders = [a.split("=", 1) for a in argv[3:]]
    rows = [r for r in (json.load(open(book)) if os.path.exists(book) else []) if r["name"] not in again]
    done = {(r["clip"], r["name"], r["kbits"]) for r in rows}
    jobs = [(c[:-4], f"{clips}/{c}", n, cmd, k) for k in rates for n, cmd in encoders for c in sorted(os.listdir(clips))
            if c.endswith(".wav") and (c[:-4], n, k) not in done]
    with cf.ThreadPoolExecutor(4) as pool:
        for f in cf.as_completed([pool.submit(one, *j) for j in jobs]):
            rows.append(f.result())
            json.dump(sorted(rows, key=lambda r: (r["kbits"], r["name"], r["clip"])), open(book, "w"), indent=0)
    show(rows, [n for n, _ in encoders], rates)


def show(rows, names, rates):
    at = {(r["clip"], r["name"], r["kbits"]): r for r in rows}
    clips = sorted({r["clip"] for r in rows})
    for k in rates:
        print(f"\n{k} kbit/s: visqol / odg / nmr")
        print(f"{'':16}" + "".join(f"{n:>24}" for n in names))
        cols = {n: [] for n in names}
        for c in clips:
            line = f"{c:16}"
            for n in names:
                r = at.get((c, n, k))
                line += f"{r['visqol']:10.3f}{r['odg']:7.2f}{r['nmr']:7.1f}" if r else " " * 24
                if r:
                    cols[n].append((r["visqol"], r["odg"], r["nmr"], r["real"]))
            print(line)
        for what, f in (("median", np.median), ("worst", np.min)):
            print(f"{what:16}" + "".join("{:10.3f}{:7.2f}{:7.1f}".format(*f(np.array(cols[n]), axis=0)[:3]) if cols[n] else " " * 24 for n in names))
        print(f"{'real kbit/s':16}" + "".join(f"{np.mean([x[3] for x in cols[n]]):24.1f}" if cols[n] else " " * 24 for n in names))


main()
