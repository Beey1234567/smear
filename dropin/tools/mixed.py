#!/usr/bin/env python3
"""Pictures, GIF and sound with random parts, rates and sizes, by both programs: mixed.py SMEAR MEDIA COUNT SEED [--fps | --kinds]. compare.py's rules decide.
With --fps only small pictures at another rate out of random parts, which is where the two programs could count differently. With --kinds the films are those of `media.py films`: fields, 10 bits, 4:2:2, HEVC, VP9 and AV1, in MP4, MOV and Matroska, and raw video is made as well; all of it here
(SMEAR_USE=ours), whatever the rules say."""
import os, random, subprocess, sys, tempfile

tool, media, count, r = sys.argv[1], sys.argv[2], int(sys.argv[3]), random.Random(int(sys.argv[4]))
films = ["a.mp4", "b.mp4", "nob.mp4", "silent.mp4", "vfr.mp4", "cut.mp4", "wide.mp4", "full.mp4"]
sounds = ["a.mp3", "vbr.mp3", "mono.mp3", "low.mp3", "a.m4a", "mono.m4a", "a.mp4", "cut.mp4", "a.flac", "s24.flac", "a.opus", "s16.wav", "mono.wav", "s24.wav", "low.wav", "a.ogg", "one.ogg", "a.ac3", "one.ac3", "a.dts"]
time = lambda most: r.choice([f"{r.uniform(0, most):.3f}", f"{r.uniform(0, most):.1f}", str(r.randint(0, int(most)))])


def part(f, most):
    way = r.randint(0, 8)
    a, b = sorted((time(most), time(most)), key=float)
    return {0: ["-ss", a, "-i", f], 1: ["-ss", a, "-i", f, "-t", b], 2: ["-ss", a, "-to", b, "-i", f], 3: ["-i", f, "-ss", a], 4: ["-i", f, "-ss", a, "-to", b], 5: ["-i", f, "-t", b], 6: ["-t", b, "-i", f]}.get(way, ["-i", f])


KINDS = ["h_tff.mp4", "h_bff.mp4", "h_10.mp4", "h_422.mp4", "h_42210.mov", "x_8.mp4", "x_10.mp4", "x_709.mov", "v_8.mp4", "v_10.mp4", "a_8.mp4", "a_709.mp4", "v_8.webm", "v_10.webm", "v_709.webm", "a_10.mkv", "a_8.webm", "h_8.mkv", "h_10.mkv", "h_tff.mkv", "x_8.mkv", "x_10.mkv",
         "cut.mp4", "cut.mkv", "s1.mkv"]
lines = []
for _ in range(count):
    kind = r.random()
    if "--fps" in sys.argv:
        t = lambda m: r.choice([f"{r.uniform(0, m):.3f}", f"{r.uniform(0, m):.1f}", str(r.randint(0, int(m))), f"{r.randint(0, int(m * 25)) * .04:.2f}"])
        f = r.choice(["a.mp4", "b.mp4", "nob.mp4", "silent.mp4", "cut.mp4"])
        a, b = sorted((t(3), t(3)), key=float)
        p = r.choice([["-i", f, "-t", b], ["-t", b, "-i", f], ["-ss", a, "-i", f, "-t", b], ["-ss", a, "-to", b, "-i", f], ["-ss", a, "-i", f]])
        x = [*p, "-vf", "fps=" + r.choice(["1", "2", "5", "12", "25", "30", "30000/1001", "0.4", "7/3"]) + ",scale=48:-2", "o%d.png" if r.random() < 0.6 else "o.gif"]
    elif "--kinds" in sys.argv:
        f = r.choice(KINDS)
        rate = r.choice([[], [], ["fps=" + r.choice(["1", "2", "3", "7", "1/2", "10", "24", "30"])]])
        v = rate + r.choice([[], [], ["scale=" + r.choice(["100:-2", "-2:60", "64:64", "640:-2"])]])
        few = r.choice([[], [], ["-frames:v", str(r.randint(1, 30))]])
        out = r.choice([["o%d.png"], ["o%d.png"], ["-q:v", "3", "o%d.jpg"], ["o.yuv"], ["-f", "rawvideo", "-pix_fmt", r.choice(["rgb24", "bgra", "gray"]), "-"], ["o.gif"]])
        if out == ["o.gif"]:
            v, few = ["fps=" + r.choice(["5", "8", "12"]), "scale=80:-2"], []
        x = [*part(f, 4), *(["-vf", ",".join(v)] if v else []), *few, *out]
    elif kind < 0.45:
        f = r.choice(films)
        v = r.choice([[], [], ["fps=" + r.choice(["1", "2", "3", "7", "1/2", "0.4", "10", "24", "30", "30000/1001"])]]) + r.choice([[], [], ["scale=" + r.choice(["100:-1", "-2:60", "64:64", "640:-2"])]])
        r.shuffle(v)
        x = [*part(f, 4), *(["-vf", ",".join(v)] if v else []), *r.choice([[], [], ["-frames:v", str(r.randint(1, 5))]]), "o%d.png"]
    elif kind < 0.55:
        x = [*part(r.choice(films), 4), "-vf", "fps=" + r.choice(["5", "8", "12", "15"]) + ",scale=80:-2", "o.gif"]
    else:
        x = [*part(r.choice(sounds), 5), *r.choice([[], [], ["-ar", r.choice(["16000", "22050", "44100", "48000", "8000"])]]), *r.choice([[], [], ["-ac", r.choice("12")]]), *r.choice([[], [], [], ["-af", "volume=" + r.choice(["0.5", "2", "-3dB", "1.7"])]]),
             *r.choice([["o.wav"], ["o.wav"], ["-c:a", "pcm_s24le", "o.wav"], ["-vn", "o.flac"], ["-c:a", "pcm_f32le", "o.wav"]])]
    lines.append("-y " + " ".join(x))
with tempfile.NamedTemporaryFile("w", suffix=".txt") as t:
    t.write("\n".join(lines) + "\n")
    t.flush()
    sys.exit(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py"), tool, media, t.name, "--jobs", "3", *(["--ours"] if "--kinds" in sys.argv else [])]).returncode)
