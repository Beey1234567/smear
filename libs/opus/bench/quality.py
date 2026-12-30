"""Quality of encoders with the real meters: quality.py CLIPS_DIR OUT.json KBITS[,KBITS..] [--mono] NAME=COMMAND ...
In a command IN and OUT stand for the WAV and the new Ogg file, KBITS for the rate. Everything is decoded with libopus. A name
that is in OUT.json for the same clip and rate is not measured again. For each clip:
visqol  Google's ViSQOL v3 in audio mode, 1 to 5, mean of left and right, each measured alone
odg     PEAQ, basic version, from GstPEAQ, 0 (no difference) to -4
real    kilobits in a second, packets only
Needs ~/w/visqol (built; read "Licences of what was downloaded" in docs/opus.md first) and ~/w/peaq (installed). Prints a table, medians, and the worst clip against the first name."""
import concurrent.futures as cf, importlib.util, json, os, re, statistics, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
argv, sys.argv = sys.argv, [HERE + "/near.py"]
near = {}
exec(open(HERE + "/near.py").read().rsplit("\nmain()", 1)[0], near)
W, np = near["W"], near["np"]
MONO = "--mono" in argv
argv = [a for a in argv if a != "--mono"]


def wav(path, x):
    d = np.clip(np.rint(x * 32768), -32768, 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", str(x.shape[1]), "-i", "-", path], input=d, check=True)


def visqol(a, b):
    out = subprocess.run([W + "/visqol/bazel-bin/visqol", "--reference_file", a, "--degraded_file", b, "--similarity_to_quality_model", W + "/visqol/model/libsvm_nu_svr_model.txt"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=True).stdout
    return float(re.search(r"MOS-LQO:\s+(\S+)", out).group(1))


def one(clip, name, cmd, kbits):
    ch = 1 if MONO else 2
    src = f"{argv[1]}/{clip}.wav"
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        if MONO:
            subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-bitexact", t + "/in.wav"], check=True)
            src = t + "/in.wav"
        out = t + "/x.opus"
        subprocess.run(["bash", "-c", cmd.replace("KBITS", str(kbits)).replace("IN", src).replace("OUT", out)], check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        a, b = near["samples"](src, ch), near["samples"](out, ch)
        length = len(b) - len(a)
        n = min(len(a), len(b))
        a, b = a[:n], b[:n]
        v = []
        for c in range(ch):
            wav(f"{t}/a{c}.wav", a[:, c:c + 1])
            wav(f"{t}/b{c}.wav", b[:, c:c + 1])
            v.append(visqol(f"{t}/a{c}.wav", f"{t}/b{c}.wav"))
        wav(t + "/a.wav", a)
        wav(t + "/b.wav", b)
        p = subprocess.run([W + "/peaq/bin/peaq", t + "/a.wav", t + "/b.wav"], env=dict(os.environ, GST_PLUGIN_PATH=W + "/peaq/lib/gstreamer-1.0"), stdout=subprocess.PIPE, text=True).stdout
        return dict(clip=clip, name=name, kbits=kbits, visqol=round(sum(v) / len(v), 4), odg=float(p.split("Grade:")[1].split()[0]),
                    real=round(near["packet_bytes"](out) * 8 / (n / 48), 1), length=length, command=cmd)


clips, book, rates = argv[1], argv[2], [int(k) for k in argv[3].split(",")]
enc = [a.split("=", 1) for a in argv[4:]]
rows = json.load(open(book)) if os.path.exists(book) else []
done = {(r["clip"], r["name"], r["kbits"]) for r in rows}
names = sorted(f[:-4] for f in os.listdir(clips) if f.endswith(".wav"))
with cf.ThreadPoolExecutor(4) as pool:
    jobs = [pool.submit(one, c, n, cmd, k) for k in rates for n, cmd in enc for c in names if (c, n, k) not in done]
    for j in cf.as_completed(jobs):
        rows.append(j.result())
        json.dump(sorted(rows, key=lambda r: (r["kbits"], r["name"], r["clip"])), open(book, "w"), indent=0)
for k in rates:
    got = {(r["clip"], r["name"]): r for r in rows if r["kbits"] == k}
    print(f"\n{k} kbit/s: ViSQOL / PEAQ / real rate")
    print("| Clip |" + "".join(f" {n} |" for n, _ in enc) + "\n|---|" + "---|" * len(enc))
    for c in names:
        print(f"| {c} |" + "".join(" {visqol:.2f} / {odg:.2f} / {real:.0f} |".format(**got[c, n]) for n, _ in enc))
    for what, f in (("median", statistics.median), ("mean", statistics.mean), ("lowest", min)):
        print(f"| **{what}** |" + "".join(f" {f([got[c, n]['visqol'] for c in names]):.3f} / {f([got[c, n]['odg'] for c in names]):.2f} / {f([got[c, n]['real'] for c in names]):.1f} |" for n, _ in enc))
    for n, _ in enc[1:]:
        for m in ("visqol", "odg"):
            d = [(got[c, n][m] - got[c, enc[0][0]][m], c) for c in names]
            print(f"{n} against {enc[0][0]}, {m}: worst {min(d)[0]:+.3f} ({min(d)[1]}), median of the differences {statistics.median(x for x, _ in d):+.3f}, best {max(d)[0]:+.3f} ({max(d)[1]})")
    print("other lengths:", [(r["clip"], r["name"], r["length"]) for r in got.values() if r["length"]])
