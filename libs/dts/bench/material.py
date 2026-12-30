"""Makes the sound for the tests: material.py CLIPS_DIR OUT_DIR SECONDS
CLIPS_DIR is what libs/aac/bench/clips.py writes (sources and licences are in its clips.json). Writes six.wav: 5.1 at 48 kHz, 16 bit, every
channel with its own order of the clips and its own level, the LFE channel from the lowest octaves. Nothing here is random."""
import glob, os, subprocess, sys

clips, out, seconds = sorted(glob.glob(sys.argv[1] + "/*.wav")), sys.argv[2], int(sys.argv[3])
os.makedirs(out, exist_ok=True)
if not clips:
    sys.exit("no clips")
gains = [0.9, 0.9, 0.7, 0.8, 0.5, 0.5]
parts, graph = [], []
for ch in range(6):
    n = len(clips)
    order = [clips[(k * (2 * ch + 1) + 3 * ch) % n] for k in range(n)]
    name = f"{out}/list{ch}.txt"
    with open(name, "w") as f:
        f.writelines(f"file '{os.path.abspath(c)}'\n" for c in order)
    parts += ["-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", name]
    low = "lowpass=f=80:poles=2," if ch == 3 else ""
    graph.append(f"[{ch}:a]pan=mono|c0={'c0' if ch % 2 else 'c1'},{low}volume={gains[ch]}[c{ch}]")
graph.append("".join(f"[c{ch}]" for ch in range(6)) + "join=inputs=6:channel_layout=5.1(side):map=0.0-FL|1.0-FR|2.0-FC|3.0-LFE|4.0-SL|5.0-SR[o]")
subprocess.run(["ffmpeg", "-y", "-v", "error", *parts, "-filter_complex", ";".join(graph), "-map", "[o]", "-t", str(seconds), "-rf64", "auto", "-c:a", "pcm_s16le", f"{out}/six.wav"], check=True)
