"""Compares the decoder with libopus: against.py BBOPUS CLIPS_DIR OUT.json
Makes files with opusenc and with ffmpeg's libopus in many settings, decodes them with bbopus and with opusdec, both to 32-bit
floating point, and gives the difference in steps of 16 bit: over all, in the first and last quarter, and the largest one."""
import concurrent.futures as cf, json, os, subprocess, sys, tempfile
import numpy as np

TOOL, CLIPS, BOOK = sys.argv[1:4]
E = "opusenc --quiet"
F = "ffmpeg -v error -y -i IN -c:a libopus"
SPEECH, MUSIC, MIXED = ["speech_woman", "speech_two", "singing"], ["band", "castanets", "piano", "bells"], ["applause", "electronic", "drums"]
JOBS = []


def add(clip, name, cmd):
    JOBS.append((f"{clip} {name}", clip, cmd))


for k, rate in enumerate((6, 8, 10, 12, 14, 16, 20, 24, 28, 32, 40, 48)):
    add(SPEECH[k % 3], f"speech {rate}k", f"{E} --speech --bitrate {rate} IN OUT")
    add(SPEECH[(k + 1) % 3], f"speech mono {rate}k", f"{E} --speech --downmix-mono --bitrate {rate} IN OUT")
for k, rate in enumerate((24, 32, 48, 64, 80, 96, 128, 160, 192, 256, 320, 510)):
    add((MUSIC + MIXED)[k % 7], f"music {rate}k", f"{E} --music --bitrate {rate} IN OUT")
for k, ms in enumerate((2.5, 5, 10, 20, 40, 60)):
    add(MUSIC[k % 4], f"{ms} ms 96k", f"{E} --framesize {ms} --bitrate 96 IN OUT")
    add(SPEECH[k % 3], f"{ms} ms 20k", f"{E} --framesize {ms} --bitrate 20 --speech IN OUT")
    add(MIXED[k % 3], f"{ms} ms 64k cbr mono", f"{E} --framesize {ms} --hard-cbr --downmix-mono --bitrate 64 IN OUT")
for k, ms in enumerate((2.5, 5, 10, 20, 40, 60, 80, 100, 120)):
    add(SPEECH[k % 3], f"ffmpeg voip {ms} ms 24k", f"{F} -application voip -frame_duration {ms} -b:a 24k OUT")
for k, cut in enumerate((4000, 6000, 8000, 12000, 20000)):
    add(SPEECH[k % 3], f"ffmpeg cutoff {cut} 24k", f"{F} -application voip -cutoff {cut} -b:a 24k OUT")
    add(MUSIC[k % 4], f"ffmpeg cutoff {cut} 64k", f"{F} -application audio -cutoff {cut} -b:a 64k OUT")
for k, rate in enumerate((16, 32, 64, 128)):
    add(MIXED[k % 3], f"ffmpeg lowdelay {rate}k", f"{F} -application lowdelay -b:a {rate}k OUT")
for k, loss in enumerate((5, 20, 50)):
    add(SPEECH[k], f"loss {loss} 24k", f"{E} --speech --expect-loss {loss} --bitrate 24 IN OUT")
    add(SPEECH[k], f"ffmpeg fec {loss} 20k mono", f"{F} -application voip -fec 1 -packet_loss {loss} -ac 1 -b:a 20k OUT")
for k, rate in enumerate((8000, 16000, 24000, 44100)):
    add(SPEECH[k % 3], f"{rate} Hz input", f"ffmpeg -v error -y -i IN -ar {rate} T.wav && {E} --bitrate 24 T.wav OUT")


def samples(path):
    b = open(path, "rb").read()
    at = b.index(b"data") + 8
    channels = int.from_bytes(b[22:24], "little")
    return np.frombuffer(b[at:at + (len(b) - at) // 4 * 4], "<f4").reshape(-1, channels).astype(float) * 32768


def rms(x):
    return float(np.sqrt((x ** 2).mean())) if x.size else 0.0


def one(job):
    name, clip, cmd = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        out = f"{t}/x.opus"
        subprocess.run(["bash", "-c", cmd.replace("IN", f"{CLIPS}/{clip}.wav").replace("OUT", out).replace("T.wav", f"{t}/t.wav")], check=True, stderr=subprocess.PIPE)
        line = json.loads(subprocess.run([TOOL, "decode", out, "--format", "f32", "-o", f"{t}/a.wav"], check=True, stdout=subprocess.PIPE).stdout)
        subprocess.run(["opusdec", "--quiet", "--float", "--rate", "48000", out, f"{t}/b.wav"], check=True, stderr=subprocess.PIPE)
        a, b = samples(f"{t}/a.wav"), samples(f"{t}/b.wav")
    n = min(len(a), len(b))
    d = a[:n] - b[:n]
    q = n // 4
    return dict(name=name, command=cmd, samples=len(a), other=len(b), packets=line["packets"], bad=line["bad_packets"], rms=round(rms(d), 5),
                first=round(rms(d[:q]), 5), last=round(rms(d[-q:]), 5), largest=round(float(np.abs(d).max()), 4), loud=round(rms(b), 1))


with cf.ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(one, JOBS))
json.dump(rows, open(BOOK, "w"), indent=0)
rows.sort(key=lambda r: -r["rms"])
for r in rows[:12]:
    print(f"{r['name']:36} rms {r['rms']:9.5f}  first {r['first']:9.5f}  last {r['last']:9.5f}  largest {r['largest']:9.4f}  length {r['samples']} {r['other']}")
print(len(rows), "files; rms: median", sorted(r["rms"] for r in rows)[len(rows) // 2], "highest", rows[0]["rms"], "; largest single difference", max(r["largest"] for r in rows),
      "; other length:", sum(r["samples"] != r["other"] for r in rows), "; bad packets:", sum(r["bad"] for r in rows))
