#!/usr/bin/env python3
"""Damaged files and strange command lines: fuzz.py SMEAR MEDIA SECONDS SEED LOG [--keep DIR]

Takes a small file of MEDIA, damages it in one to four places (bytes, numbers of 32 and 64 bits, pieces cut out, doubled, the end cut off), and gives it to a command that smear does itself.
One time in four the file comes from a server on this machine, whose answers are damaged as well. One time in five the file is whole and the command line is made of random words instead. /bin/true stands for ffmpeg. A run is a fault when it ends by a signal or with a status that is
neither 0 nor 1, when its working process ends by a fault, takes longer than 5 s (15 with a server: this one keeps silent for 3 s when it has promised more than it sends, and it may do so several times), needs more than 1 GB, or leaves a file behind that is not a result. Runs in one process, one input at a time. ONLY=g_ in the environment takes the files of the merges alone.
"""
import os, random, resource, shutil, signal, socket, struct, sys, tempfile, threading, time

tool, media, seconds, seed, log = os.path.abspath(sys.argv[1]), sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
keep = sys.argv[7] if len(sys.argv) > 7 else None
r = random.Random(seed)
JOBS = {
    "mp4": ["-i @ -c copy o.mp4", "-ss 1 -i @ -t 2 -c copy o.mp4", "-i @ -ss 1 -to 3 -c copy o.mov", "-i @ -vn -c:a copy o.m4a", "-i @ -vn -c:a copy o.aac", "-i @ o.wav", "-i @ -ar 16000 -ac 1 o.wav",
            "-i @ -vf fps=1,scale=64:-2 o%d.png", "-ss 1 -i @ -frames:v 1 o.jpg", "-i @ -t 1 -vf fps=5,scale=64:-2 o.gif", "-i @ -c copy -hls_time 2 -hls_list_size 0 o.m3u8", "-i @ -i s.m4a -map 0:v -map 1:a -c copy o.mp4", "-f concat -i list.txt -c copy o.mp4",
            "-i @ -t 1 -f rawvideo -pix_fmt rgb24 -", "-i @ -frames:v 9 o.y4m", "-i @ -vf fps=3,scale=64:-2 -f rawvideo -pix_fmt gray o.raw", "-i @ -map 0:s:0 o.srt", "-i @ o.vtt", "-i @ -i words.srt -c copy -c:s mov_text o.mp4", "-i @ -map 0 -c copy o.mp4"],
    "mkv": ["-i @ -c copy o.mp4", "-i @ -vf fps=2,scale=64:-2 o%d.png", "-ss 1 -i @ -frames:v 1 o.jpg", "-i @ -t 1 -f rawvideo -", "-i @ -map 0:s:0 o.srt", "-i @ o.ass", "-i @ -c copy -c:s mov_text o.mp4", "-i @ -t 1 -vf fps=5,scale=64:-2 o.gif"],
    "srt": ["-i @ o.vtt", "-i @ o.srt", "-i @ o.ass", "-i a.mp4 -i @ -c copy -c:s mov_text o.mp4"], "vtt": ["-i @ o.srt", "-i @ o.vtt", "-i a.mp4 -i @ -c copy -c:s mov_text o.mp4"], "ts": ["-i @ -c copy o.mp4"], "m3u8": ["-i @ -c copy o.mp4"],
    "m4a": ["-i @ o.wav", "-i @ -c copy o.m4a", "-i @ -af volume=0.5 o.wav", "-ss 1 -i @ -t 1 o.wav"],
    "mp3": ["-i @ o.wav", "-i @ o.flac", "-i @ -f s16le -ac 1 -ar 16000 -", "-i @ -c:a aac -b:a 128k o.m4a", "-i @ -af volumedetect -f null -"],
    "flac": ["-i @ o.wav", "-i @ -c:a aac -b:a 128k o.m4a", "-i @ o.flac"], "opus": ["-i @ o.wav"],
    "ogg": ["-i @ o.wav", "-i @ -ar 16000 -ac 1 o.wav", "-i @ o.flac"], "ac3": ["-i @ o.wav", "-ss 1 -i @ -t 1 o.wav", "-i @ -c:a aac -b:a 128k o.m4a"], "dts": ["-i @ o.wav", "-i @ -af volume=0.5 o.flac"],
    "wav": ["-i @ o.flac", "-i @ -ar 22050 o.wav", "-i @ -b:a 128k o.m4a", "-i @ -af volume=2 o.wav"],
    "png": ["-i @ o.jpg", "-i @ -vf scale=50:-1 o.png", "-i @ -lossless 1 o.webp"], "jpg": ["-i @ o.png", "-i @ -vf scale=50:-1 o.jpg"], "webp": ["-i @ o.png", "-i @ o.jpg"],
}
# Files of merge_media.py with g_ in front of their names, for the merges that yt-dlp asks for; g_s.webm and g_s.m4a are whole.
WEB, PARTS = ["-i @ -i g_s.webm -c copy -map 0:v:0 -map 1:a:0 -movflags +faststart o.webm"], ["-i @ -i g_s.m4a -c copy -map 0:v:0 -map 1:a:0 -movflags +faststart o.mp4"]
MERGES = {"g_v.webm": WEB, "g_av1.webm": WEB, "g_low.webm": WEB, "g_vp9.mp4": WEB, "g_av1.mp4": WEB, "g_dash.mp4": PARTS, "g_dash.m4a": ["-i @ -map 0 -dn -ignore_unknown -c copy -f mp4 -movflags +faststart o.m4a", "-i g_dash.mp4 -i @ -c copy -map 0:v:0 -map 1:a:0 o.mp4"],
          "g_mono.webm": ["-i g_low.webm -i @ -c copy -map 0:v:0 -map 1:a:0 o.webm"], "g_short.webm": ["-i g_low.webm -i @ -c copy -map 0:v:0 -map 1:a:0 o.webm"]}
FILES = [*MERGES, "a.mp4", "b.mp4", "nob.mp4", "vfr.mp4", "cut.mp4", "hevc.mp4", "a.mov", "place.mp4", "a.mkv", "b.mkv", "vp9.webm", "a.ts", "a.m3u8", "a.m4a", "mono.m4a", "a.mp3", "vbr.mp3", "mono.mp3", "a.flac", "s24.flac", "a.opus", "a.ogg", "one.ogg", "a.ac3", "one.ac3", "a.dts",
         "s16.wav", "s24.wav", "f32.wav", "p.png", "rgba.png", "p.jpg", "p.webp", "less.webp",
         "h_10.mp4", "h_422.mp4", "h_tff.mp4", "x_8.mp4", "x_10.mp4", "v_8.mp4", "a_8.mp4", "v_8.webm", "v_10.webm", "a_8.webm", "h_10.mkv", "x_8.mkv", "s1.mp4", "s2.mp4", "s1.mkv", "s2.mkv", "s3.webm", "words.srt", "colour.srt", "words.vtt"]
FILES = [f for f in FILES if os.path.exists(os.path.join(media, f)) and f.startswith(os.environ.get("ONLY", ""))]
FAR = {"mp4", "m4a", "mp3", "flac", "wav", "m3u8", "ogg"}
data = {f: open(os.path.join(media, f), "rb").read() for f in FILES}
WORDS = ["-i", "a.mp4", "s.mp3", "o.wav", "o.mp4", "o%d.png", "o.gif", "-c", "copy", "-c:v", "-c:a", "aac", "-ss", "1", "-t", "-to", "-map", "0", "0:a", "0:v:0", "1:a", "-vf", "fps=1", "scale=10:-1", "scale=-1:-1", "fps=1/0", "-af", "volume=0.5",
         "volume=", "-ar", "-ac", "2", "0", "99999999999999999999", "-1", "-b:a", "128k", "-q:v", "-frames:v", "-f", "s16le", "null", "-", "-an", "-vn", "-y", "-n", "-stats", "-progress", "pipe:2", "-loglevel", "error", "", "%", "o%0d.png", ":", "=", ",", "\u00e4", "-filter_complex",
         "[0:v]split[a][b];[a]palettegen[p];[b][p]paletteuse", "o.m3u8", "-hls_time", "1e9", "1:1:1:1", "00:00:01", "-start_number", "-loop", "file:a.mp4", "concat", "-safe", "words.srt", "o.srt", "o.vtt", "-c:s", "mov_text", "0:s:0", "-metadata:s:s:0", "language=eng", "rawvideo", "yuv4mpegpipe", "-pix_fmt", "rgb24", "x11grab", ":99", "-video_size", "64x64", "http://127.0.0.1:1/a.mp4", "https://127.0.0.1:1/a.mp4", "http://", "http://[::1"]


def hurt(d):
    b = bytearray(d)
    for _ in range(r.randint(1, 4)):
        # Half of the damage goes to the first and the last 4 KB, where the headers are.
        n = len(b)
        if n < 16:
            break
        at = r.choice([r.randrange(min(n, 4096)), max(0, n - 1 - r.randrange(min(n, 4096))), r.randrange(n), r.randrange(n)])
        way = r.randrange(9)
        if way < 3:
            b[at] = r.randrange(256)
        elif way == 3 and at + 4 <= n:
            b[at:at + 4] = struct.pack(">I", r.choice([0, 1, 0xFFFFFFFF, 0x7FFFFFFF, 0x80000000, n, r.getrandbits(32)]))
        elif way == 4 and at + 4 <= n:
            b[at:at + 4] = struct.pack("<I", r.choice([0, 1, 0xFFFFFFFF, 0x7FFFFFFF, n, r.getrandbits(32)]))
        elif way == 8 and at + 8 <= n:
            b[at:at + 8] = r.choice([b"\xff" * 8, b"\x7f" + b"\xff" * 7, b"\x80" + bytes(7), bytes(8), struct.pack(">d", r.choice([1e300, -1.0, 1e18, float("nan"), float("inf")])), r.randbytes(8)])
        elif way == 5:
            del b[at:at + r.randint(1, 2000)]
        elif way == 6:
            b[at:at] = b[at:at + r.randint(1, 2000)]
        else:
            del b[max(at, 16):]
    return bytes(b)


room = tempfile.mkdtemp(dir="/dev/shm")
os.chdir(room)
for a, b in (("a.mp4", "a.mp4"), ("a.m4a", "s.m4a"), ("mono.mp3", "s.mp3"), ("a0.ts", "a0.ts"), ("a1.ts", "a1.ts"), ("a2.ts", "a2.ts"), ("a3.ts", "a3.ts"), ("words.srt", "words.srt"), ("g_mono.webm", "g_s.webm"), ("g_dash.m4a", "g_s.m4a"), ("g_low.webm", "g_low.webm"), ("g_dash.mp4", "g_dash.mp4")):
    if os.path.exists(os.path.join(media, a)):
        shutil.copy(os.path.join(media, a), b)
always = set(os.listdir("."))
env = {**os.environ, "SMEAR_FFMPEG": "/bin/true", "SMEAR_SAY": "1", "TMPDIR": room}
null = os.open("/dev/null", os.O_RDWR)
port, dice = 0, random.Random(seed + 1)


def answer(c):
    """Several questions on one connection, about files of the room; every third answer is wrong in some way."""
    c.settimeout(3)
    try:
        for _ in range(200):
            q = b""
            while b"\r\n\r\n" not in q:
                b = c.recv(4096)
                if not b:
                    return
                q += b
            path = os.path.basename(q.split()[1].decode(errors="replace").split("?")[0])
            try:
                d = open(os.path.join(room, path), "rb").read()
            except OSError:
                c.sendall(b"HTTP/1.1 404 No\r\nContent-Length: 0\r\n\r\n")
                continue
            m = __import__("re").search(rb"[Rr]ange: bytes=(\d+)-(\d*)", q)
            lo, hi = (int(m[1]), min(int(m[2] or len(d)), len(d) - 1)) if m else (0, len(d) - 1)
            b = d[lo:hi + 1]
            head = {"Content-Length": str(len(b)), "Content-Range": f"bytes {lo}-{hi}/{len(d)}"}
            code, way = ("206 Part" if m else "200 OK"), dice.randrange(36)
            if way == 0: head["Content-Length"] = dice.choice(["0", "-1", "99999999999999999999", str(len(b) + 9), str(len(b) // 2), "x"])
            elif way == 1: head["Content-Range"] = dice.choice([f"bytes {lo + 1}-{hi}/{len(d)}", f"bytes {lo}-{hi}/{2 ** 63}", "bytes */*", "x", f"bytes {hi}-{lo}/{len(d)}", f"bytes {lo}-{hi}/5"])
            elif way == 2: code = dice.choice(["500 No", "503 Later", "404 No", "416 No", "200 OK", "999 ?", "x"])
            elif way == 3: b = b[:dice.randrange(len(b) + 1)]
            elif way == 4: b = dice.randbytes(len(b))
            elif way == 5: b = hurt(b) if len(b) > 16 else b
            elif way == 6: head = {"Transfer-Encoding": "chunked"}; b = b"%x\r\n" % dice.choice([len(b), len(b) + 5, 2 ** 40]) + b + b"\r\n0\r\n\r\n"
            elif way == 7: code, head = "302 There", {"Location": dice.choice(["/" + path, "http://127.0.0.1:1/", "", "file:///etc/passwd", "//"]), "Content-Length": "0"}; b = b""
            elif way == 8: head["Content-Encoding"] = "gzip"
            elif way == 9: c.sendall(dice.randbytes(dice.randrange(1, 3000))); return
            elif way == 10: head["X"] = "y" * dice.choice([100, 70000])
            elif way == 11: return
            c.sendall(f"HTTP/1.1 {code}\r\n".encode() + b"".join(f"{k}: {v}\r\n".encode() for k, v in head.items()) + b"\r\n" + b)
            if way in (0, 3, 6):
                return
    except OSError:
        pass
    finally:
        c.close()


def serve(s):
    while True:
        threading.Thread(target=answer, args=(s.accept()[0],), daemon=True).start()


listener = socket.create_server(("127.0.0.1", 0))
port = listener.getsockname()[1]
threading.Thread(target=serve, args=(listener,), daemon=True).start()
count, ours, faults, slowest, most = 0, 0, 0, 0.0, 0
begun = said = time.time()


def tell(line):
    with open(log, "a") as f:
        f.write(line + "\n")


while time.time() - begun < seconds:
    count += 1
    env["SMEAR_USE"] = r.choice(["ours", "best"])
    if r.random() < 0.2:
        name, words = "", [r.choice(WORDS) for _ in range(r.randint(1, 14))]
        words = r.choice([[], ["-y", "-i", "a.mp4"], ["-y", "-i", "s.mp3"]]) + words
    else:
        f = r.choice(FILES)
        name = "x." + f.split(".")[1]
        kind = {"mov": "mp4", "webm": "mkv"}.get(f.split(".")[1], f.split(".")[1])
        kind = "webp" if f.endswith(".webp") else kind
        open(name, "wb").write(hurt(data[f]))
        open("list.txt", "w").write(f"file '{name}'\nfile 'a.mp4'\n")
        given = name
        if f.split(".")[1] in FAR and r.random() < 0.4:
            given = f"http://127.0.0.1:{port}/{name}"
            if r.random() < 0.5:
                # Then only the server is at fault.
                open(name, "wb").write(data[f])
        words = ["-y", *[given if w == "@" else w for w in r.choice(MERGES.get(f) or JOBS[kind]).split()]]
    # Mostly with the description of input and output, which has to read damaged headers too.
    words = r.choice([[], [], [], ["-v", "error"]]) + words
    t = time.time()
    err = os.open("err", os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    pid = os.posix_spawn(tool, [tool, *words], env, file_actions=[(os.POSIX_SPAWN_DUP2, null, 0), (os.POSIX_SPAWN_DUP2, null, 1), (os.POSIX_SPAWN_DUP2, err, 2)])
    signal.signal(signal.SIGALRM, lambda *_: os.kill(pid, signal.SIGTERM))
    signal.alarm(20)
    _, status, use = os.wait4(pid, 0)
    signal.alarm(0)
    t = time.time() - t
    os.lseek(err, 0, 0)
    text = os.read(err, 1 << 20).decode(errors="replace")
    os.close(err)
    ours += "done by smear" in text
    slowest, most = max(slowest, t), max(most, use.ru_maxrss)
    left = [f for f in os.listdir(".") if f.startswith(".") or f.startswith("smear-")]
    why = ""
    # A playlist that has lost its end mark is a live one: it is recorded until somebody stops it, which is this program after 20 s.
    live = "done by smear: recorded" in text or (os.WIFEXITED(status) and os.WEXITSTATUS(status) == 255 and any("http://" in w and ".m3u8" in w for w in words))
    if live:
        slowest = min(slowest, 5.0)
    if os.WIFSIGNALED(status):
        why = f"signal {os.WTERMSIG(status)}"
    elif "ended unexpectedly" in text:
        why = "the working process ended by a fault"
    elif live:
        pass
    elif os.WEXITSTATUS(status) not in (0, 1):
        why = f"status {os.WEXITSTATUS(status)}"
    elif t > (15 if "http://127.0.0.1" in " ".join(words) else 5):
        why = f"{t:.1f} s"
    elif use.ru_maxrss > 1 << 20:
        why = f"{use.ru_maxrss >> 10} MB"
    elif left:
        why = f"left behind: {left}"
    if why:
        faults += 1
        tell(f"FAULT {count} {why} | {' '.join(words)} | {text.strip()[-300:]!r}")
        if keep and name and faults < 200:
            os.makedirs(keep, exist_ok=True)
            shutil.copy(name, os.path.join(keep, f"{seed}-{count}-{name}"))
    for f in os.listdir("."):
        if f not in always:
            shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
    if time.time() - said > 60:
        said = time.time()
        tell(f"{said - begun:.0f} s: {count} inputs, {ours} done by smear, {faults} faults, slowest {slowest:.2f} s, most memory {most >> 10} MB")
tell(f"end after {time.time() - begun:.0f} s: {count} inputs, {ours} done by smear, {faults} faults, slowest {slowest:.2f} s, most memory {most >> 10} MB")
os.chdir("/")
shutil.rmtree(room)
