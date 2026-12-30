"""Lost packets: lost.py VECTOR OPUS_DEMO CLIPS_DIR OUT.json
Codes clips in all modes, drops 10 % of the packets, and decodes with our decoder (opus.vector) and with the program of RFC 6716
(opus_demo, built with the changes of RFC 8251). The standard leaves the sound of a gap open, so the two need not be equal; both
are compared with the sound without losses: noise in dB below it, over the frames from a loss to 100 ms behind it."""
import json, os, random, subprocess, sys, tempfile
import numpy as np

vector, demo, clips, book = sys.argv[1:5]
rows = []
for clip, opt in [("speech_woman", "--speech --bitrate 16"), ("speech_two", "--speech --bitrate 24"), ("speech_two", "--speech --bitrate 32"), ("singing", "--speech --bitrate 12 --downmix-mono"),
                  ("speech_woman", "--speech --bitrate 20 --framesize 60"), ("piano", "--music --bitrate 96"), ("band", "--music --bitrate 64"), ("castanets", "--music --bitrate 96 --framesize 10"),
                  ("trumpet", "--music --bitrate 64 --framesize 5"), ("bells", "--music --bitrate 128 --framesize 2.5")]:
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        subprocess.run(f"opusenc --quiet {opt} {clips}/{clip}.wav {t}/x.opus", shell=True, check=True)
        d, at, packets, cur = open(t + "/x.opus", "rb").read(), 0, [], b""
        while at < len(d):
            n = d[at + 26]
            p = at + 27 + n
            for s in d[at + 27:at + 27 + n]:
                cur += d[p:p + s]
                p += s
                if s < 255:
                    packets.append(cur)
                    cur = b""
            at = p
        packets = packets[2:]
        rng = random.Random(5)
        gone = [i > 5 and rng.random() < .1 for i in range(len(packets))]
        for name, drop in (("all", False), ("lost", True)):
            with open(f"{t}/{name}.bit", "wb") as f:
                for p, g in zip(packets, gone):
                    p = b"" if g and drop else p
                    f.write(len(p).to_bytes(4, "big") + bytes(4) + p)
        size = {"60": 2880, "10": 480, "5": 240, "2.5": 120}.get(opt.split("--framesize ")[1].split()[0] if "framesize" in opt else "20", 960)
        subprocess.run([vector, t + "/all.bit", t + "/a", "2"], check=True, stderr=subprocess.DEVNULL)
        subprocess.run([vector, t + "/lost.bit", t + "/b", "2", str(size)], check=True, stderr=subprocess.DEVNULL)
        subprocess.run([demo, "-d", "48000", "2", t + "/lost.bit", t + "/c"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        a, b, c = (np.fromfile(f"{t}/{k}", "<i2").reshape(-1, 2).astype(float) for k in "abc")
    n = min(len(a), len(b), len(c))
    near = np.zeros(n, bool)
    for i, g in enumerate(gone):
        if g:
            near[i * size:i * size + size + 4800] = True
    e = lambda x: float((x[:n][near] ** 2).mean()) + 1e-9
    rows.append(dict(clip=clip, options=opt, lost=sum(gone), packets=len(packets), ours_db=round(10 * np.log10(e(b[:n] - a[:n]) / e(a)), 2), rfc_db=round(10 * np.log10(e(c[:n] - a[:n]) / e(a)), 2),
                     ours_against_rfc_db=round(10 * np.log10(e(b[:n] - c[:n]) / e(a)), 2), level_ours_db=round(10 * np.log10(e(b) / e(a)), 2), level_rfc_db=round(10 * np.log10(e(c) / e(a)), 2), lengths=[len(a), len(b), len(c)]))
    print(rows[-1])
json.dump(rows, open(book, "w"), indent=0)
