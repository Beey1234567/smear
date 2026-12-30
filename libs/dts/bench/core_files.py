"""Files of ffmpeg's encoder, decoded by bbdts and by ffmpeg: core_files.py BBDTS CLIPS_DIR WORK_DIR OUT.json [PART OF]
Every layout, sampling rate and a range of bit rates that the encoder takes, with and without prediction, each from another clip and in
turn as raw stream, 14 bit words, Matroska and MP4. Compares floating point samples in steps of 16 bits, and the output of 1, 2 and 4
threads, whole and in small blocks."""
import glob, hashlib, json, os, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import near, write

tool, clips, work, out = sys.argv[1], sorted(glob.glob(sys.argv[2] + "/*.wav")), sys.argv[3], sys.argv[4]
part, of = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (0, 1)
os.makedirs(work, exist_ok=True)
LAYOUTS = {"mono": 1, "stereo": 2, "quad(side)": 4, "5.0(side)": 5, "5.1(side)": 6}
RATES = [8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000]
jobs = [(layout, rate, k) for k in range(3) for layout in LAYOUTS for rate in RATES if k == 0 or rate >= 32000]
rows = []
for n, (layout, rate, k) in enumerate(jobs):
    if n % of != part:
        continue
    ch = LAYOUTS[layout]
    # Bits for a sample: little, usual and much, within what a frame of 512 samples can hold.
    kbit = [192, 320, 384, 448, 640, 768, 960, 1152, 1408, 1536]
    want = [2.6, 4.2, 6.5][k] * ch * rate / 1000
    allowed = [b for b in kbit if b * 1000 * 512 / 8 / rate < 16000] or [192]
    rates = sorted(allowed, key=lambda b: abs(b - want))
    clip = clips[(n * 7 + k) % len(clips)]
    base = f"{work}/{part}"
    pads = "|".join(f"c{c}={'c0' if c % 2 == 0 else 'c1'}" for c in range(ch))
    done = None
    for b in rates:
        e = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-t", "6", "-i", clip, "-af", f"aresample={rate},pan={layout}|{pads}", "-strict", "experimental", "-c:a", "dca",
                            "-dca_adpcm", str(n % 2), "-b:a", f"{b}k", "-f", "dts", base + ".dts"], capture_output=True, text=True)
        if e.returncode == 0 and os.path.getsize(base + ".dts") > 1000:
            done = b
            break
    if not done:
        rows.append(dict(layout=layout, rate=rate, failed=e.stderr[-200:]))
        print(rows[-1])
        continue
    how = ("raw", "14 bits", "matroska", "mp4")[n % 4]
    src = base + ".dts"
    if how == "14 bits":
        d, at, fs = open(src, "rb").read(), 0, []
        while at + 96 < len(d):
            size = (int.from_bytes(d[at + 5:at + 8], "big") >> 4 & 0x3FFF) + 1
            fs.append(write.pack(d[at:at + size], "le14" if n % 8 == 1 else "be14"))
            at += size
        src = base + "_14.dts"
        open(src, "wb").write(b"".join(fs))
    elif how != "raw":
        src = base + (".mkv" if how == "matroska" else ".mp4")
        if subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base + ".dts", "-c", "copy", src], capture_output=True).returncode:
            how, src = "raw", base + ".dts"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-c:a", "pcm_f32le", base + "_f.wav"], check=True)
    same, said = set(), None
    for more in (["--threads", "1"], ["--threads", "2"], ["--threads", "4"], ["--threads", "4", "--cut", "100"], ["--threads", "3", "--cut", "17"]):
        p = subprocess.run([tool, "decode", src, "-o", base + "_a.wav", "--format", "f32", *more], check=True, capture_output=True, text=True)
        said = said or json.loads(p.stdout)
        same.add(hashlib.sha256(open(base + "_a.wav", "rb").read()).hexdigest())
    x, y = near.read(base + "_a.wav")[0], near.read(base + "_f.wav")[0]
    rows.append(dict(clip=os.path.basename(clip), layout=layout, rate=rate, kbit=done, prediction=bool(n % 2), how=how, seconds=round(len(x) / rate, 2), lengths=[len(x), len(y)], bad=said["bad_frames"],
                     one_result=len(same) == 1, largest_steps=float(np.abs(x[:len(y)] - y[:len(x)]).max()) if x.shape[1] == y.shape[1] else None,
                     rms_steps=float(np.sqrt(np.mean((x[:len(y)] - y[:len(x)]) ** 2))) if x.shape[1] == y.shape[1] else None))
    r = rows[-1]
    if r["largest_steps"] is None or r["largest_steps"] > 1 or r["bad"] or not r["one_result"] or len(x) != len(y):
        print(r)
json.dump(rows, open(out, "w"), indent=1)
d = [r["largest_steps"] for r in rows if r.get("largest_steps") is not None]
print("files", len(rows), "compared", len(d), "largest difference", max(d), "median", sorted(d)[len(d) // 2], "same for all threads", sum(r.get("one_result", False) for r in rows))
