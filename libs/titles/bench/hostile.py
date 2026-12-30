"""Input made to hurt, given to the program itself: strange sizes, endless input, full disks, fonts and subtitles that ask
for hours of work or for all memory.   python3 hostile.py BBTITLES
Each case must end within 5 seconds, or go on at a steady pace if its input has no end, with a message where something is
wrong, and must stay below 400 MB."""
import os, shutil, signal, struct, subprocess, sys, time

tool = os.path.abspath(sys.argv[1])
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
D = "/dev/shm/titles_hostile"
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
failed = 0


def run(args, stdin=None, seconds=30):
    t = time.time()
    p = subprocess.Popen(["/usr/bin/time", "-f", "@%M %U", tool] + args, stdin=stdin or subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = p.communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        out, err = p.communicate()
    said = err.decode(errors="replace").strip().split("\n")
    usage = said[-1][1:].split()
    return p.returncode, "\n".join(x for x in said[:-1] if "Command exited" not in x and "Command terminated" not in x), time.time() - t, int(usage[0]) / 1024, out


def case(name, args, want, stdin=None, part=""):
    """`want` is the exit code, None if both 0 and 1 will do."""
    global failed
    code, said, took, mb, out = run(args, stdin)
    good = (code == want or want is None) and part in said and took < 5 and mb < 400 and "trap" not in said and (code == 0 or said.startswith("bbtitles: "))
    failed += not good
    print(f"{'ok   ' if good else 'WRONG'} {name}: exit {code}, {took:.2f} s, {mb:.0f} MB, '{said[:150]}'", flush=True)
    return out


def put(name, b):
    with open(f"{D}/{name}", "wb") as f:
        f.write(b if isinstance(b, bytes) else b.encode())
    return f"{D}/{name}"


def st(ms):
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def srt(rows):
    return "\n".join(f"{i + 1}\n{st(a)} --> {st(b)}\n{t}\n" for i, (a, b, t) in enumerate(rows))


def font(glyphs):
    """A font whose letter A is glyph 1. A glyph is a list of curves of points, or bytes."""
    data, loca = b"", [0]
    for g in glyphs:
        if not isinstance(g, bytes):
            pts = [p for c in g for p in c]
            b = struct.pack(">hhhhh", len(g), 0, 0, 1000, 1000)
            n = 0
            for c in g:
                n += len(c)
                b += struct.pack(">H", n - 1)
            b += struct.pack(">H", 0) + bytes([p[2] for p in pts])
            for k in (0, 1):
                last = 0
                for p in pts:
                    b += struct.pack(">h", p[k] - last)
                    last = p[k]
            g = b
        data += g + bytes(-len(g) % 4)
        loca.append(len(data))
    head = bytearray(54)
    head[18:20], head[50:52] = struct.pack(">H", 1000), b"\0\1"
    hhea = bytearray(36)
    hhea[4:8], hhea[34:36] = struct.pack(">hh", 800, -200), b"\0\1"
    cmap = struct.pack(">HHHHI", 0, 1, 3, 10, 12) + struct.pack(">HHIIIIII", 12, 0, 28, 0, 1, 65, 65, 1)
    t = {"cmap": cmap, "glyf": data, "head": bytes(head), "hhea": bytes(hhea), "hmtx": struct.pack(">Hh", 600, 0) + bytes(2 * len(glyphs)), "loca": struct.pack(f">{len(loca)}I", *loca), "maxp": struct.pack(">IH", 0x10000, len(glyphs))}
    at, table, body = 12 + 16 * len(t), b"", b""
    for k, v in sorted(t.items()):
        table += k.encode() + struct.pack(">III", 0, at + len(body), len(v))
        body += v + bytes(-len(v) % 4)
    return struct.pack(">IHHHH", 0x10000, len(t), 0, 0, 0) + table + body


W, H = 640, 360
SIZE = W * H * 3 // 2
raw = put("raw", bytes([128]) * SIZE * 10)
base = ["--size", f"{W}x{H}", "--fps", "25"]
good = base + ["--font", FONT]
end = [raw, "-o", D + "/out"]
square = [[(0, 0, 1), (0, 700, 1), (600, 700, 1), (600, 0, 1)]]

print("-- sizes")
for w, h in [(1, 1), (1, 2), (2, 1), (3, 3), (1, 1000), (1000, 1), (16384, 1), (1, 16384), (641, 359), (7680, 4320)]:
    n = w * h + (w + 1) // 2 * ((h + 1) // 2) * 2
    p = put("s", bytes([100]) * n * 2)
    out = case(f"{w}x{h}", ["--size", f"{w}x{h}", "--fps", "25", "--font", FONT, "--text", "Hello", "--box", p, "-o", "-"], 0)
    if len(out) != 2 * n:
        failed += 1
        print("WRONG length", len(out))
os.remove(D + "/s")
case("letters of 4096 pixels on 8K", ["--size", "7680x4320", "--fps", "25", "--font", FONT, "--text", "Wg@", "--font-size", "4096", "--outline", "256", "/dev/null", "-o", D + "/out"], 1)
big = put("big", bytes([100]) * (7680 * 4320 * 3 // 2))
case("the same with a picture", ["--size", "7680x4320", "--fps", "25", "--font", FONT, "--text", "Wg@", "--font-size", "4096", "--outline", "256", big, "-o", D + "/out"], 0)
os.remove(big)
for name, args in [("no size", ["--font", FONT, "--text", "x"] + end), ("size 0", ["--size", "0x5", "--fps", "25", "--font", FONT, "--text", "x"] + end), ("a huge size", ["--size", "99999999999999999999x5", "--fps", "25", "--font", FONT, "--text", "x"] + end), ("size that does not fit the file", ["--size", "641x360", "--fps", "25", "--font", FONT, "--text", "x"] + end),
                   ("fps 0", ["--size", "640x360", "--fps", "0", "--font", FONT, "--text", "x"] + end), ("no font", base + ["--text", "x"] + end), ("no text", good + end), ("letters of size nan", good + ["--text", "x", "--font-size", "nan"] + end), ("a strange colour", good + ["--text", "x", "--color", "bleen"] + end),
                   ("--to before --from", good + ["--text", "x", "--from", "5", "--to", "4"] + end), ("input is output", good + ["--text", "x", raw, "-o", raw]), ("the font is the output", base + ["--font", put("f.ttf", open(FONT, "rb").read()), "--text", "x", raw, "-o", D + "/f.ttf"]), ("input missing", good + ["--text", "x", D + "/none", "-o", D + "/out"]), ("output in no folder", good + ["--text", "x", raw, "-o", D + "/none/out"]),
                   ("output is a folder", good + ["--text", "x", raw, "-o", D]), ("the font is a folder", base + ["--font", D, "--text", "x"] + end), ("the font never ends", base + ["--font", "/dev/zero", "--text", "x"] + end), ("the font is text", base + ["--font", "/etc/passwd", "--text", "x"] + end), ("subtitles never end", good + ["--subs", "/dev/zero"] + end),
                   ("subtitles are a font", good + ["--subs", FONT] + end), ("subtitles are empty", good + ["--subs", put("empty", b"")] + end), ("Arabic", good + ["--text", "\u0633\u0644\u0627\u0645"] + end)]:
    case(name, args, 1)
assert os.path.getsize(raw) == SIZE * 10 and os.path.getsize(D + "/f.ttf") == os.path.getsize(FONT)
old = put("out", b"old")
case("a wrong size costs no old output", ["--size", "641x360", "--fps", "25", "--font", FONT, "--text", "x"] + end, 1)
assert open(old).read() == "old"

print("-- subtitles")
case("200,000 titles, one after another", good + ["--subs", put("a.srt", srt([(i, i + 1, "x") for i in range(200000)]))] + end, 0)
case("200,001 titles", good + ["--subs", put("a.srt", srt([(i, i + 1, "x") for i in range(200001)]))] + end, 1, part="more than")
case("150,000 titles at the same time", good + ["--subs", put("a.srt", srt([(0, 9000000, "x") for i in range(150000)]))] + end, 0)
case("2,000 titles at once in letters of 4 pixels", good + ["--font-size", "4", "--outline", "0", "--subs", put("a.srt", srt([(i % 7, 9000000, "x y") for i in range(2000)]))] + end, 0)
case("a title of 4,096 letters, each a line", good + ["--subs", put("a.srt", srt([(0, 9000, "\\N".join("x" * 2048))]))] + end, 0)
case("a title of 5,000 letters", good + ["--subs", put("a.srt", srt([(0, 9000, "x" * 5000)]))] + end, 1, part="letters")
case("16 MB in one title", good + ["--subs", put("a.srt", srt([(0, 9000, "x" * 16000000)]))] + end, 1, part="letters")
case("16 MB of marks for the start of a tag", good + ["--subs", put("a.srt", srt([(0, 9000, "<" * 16000000)]))] + end, 1, part="letters")
case("lines of 1 MB with a mark and no end of a tag", good + ["--subs", put("a.srt", srt([(0, 9000, "<b" * 1900 + " " * 1000000)]))] + end, 0)
case("16 MB of tags", good + ["--subs", put("a.srt", srt([(0, 9000, "<i></i>" * 2200000)]))] + end, 0)
case("16 MB of empty lines", good + ["--subs", put("a.srt", srt([(0, 9000, "x")]) + "\n" * 16000000)] + end, 0)
case("17 MB", good + ["--subs", put("a.srt", srt([(0, 9000, "x")]) + "\n" * 17000000)] + end, 1)
case("marks piled on a letter", good + ["--subs", put("a.srt", srt([(0, 9000, "a" + "\u0301" * 4000)]))] + end, 0)

print("-- fonts")
zig = [[(i % 2 * 30000 - 15000, i * 37 % 20000 - 10000, 1) for i in range(19999)]]
curve = [[(i * 7919 % 32000 - 16000, i * 6007 % 32000 - 16000, 0) for i in range(19999)]]
many = put("many.srt", srt([(0, 9000, "A" * 4000)]))
for name, g in (("a letter of 20,000 long lines", zig), ("a letter of 20,000 curves", curve)):
    f = put("h.ttf", font([square, g]))
    case(name, base + ["--font", f, "--text", "A"] + end, None)
    case(name + ", 64 titles", base + ["--font", f, "--font-size", "300", "--outline", "9", "--subs", put("a.srt", srt([(i, i + 1, "AA") for i in range(0, 6400, 100)]))] + end, None)
    case(name + ", 4,000 times", base + ["--font", f, "--subs", many] + end, 1, part="complicated")
    case(name + ", as large as can be", base + ["--font", f, "--text", "AAAA", "--font-size", "4096", "--outline", "200"] + end, None)
case("a letter of too many points", base + ["--font", put("h.ttf", font([square, [zig[0] * 2]])), "--text", "A"] + end, 1, part="points")
part = lambda g, more: struct.pack(">HHbb", 0x0022 if more else 0x0002, g, 0, 0)
box = struct.pack(">hhhhh", -1, 0, 0, 600, 700)
case("a letter made of itself", base + ["--font", put("h.ttf", font([square, box + part(1, False)])), "--text", "A"] + end, 1, part="deep")
layers = [square, box + b"".join(part(2, k < 99) for k in range(100))] + [box + b"".join(part(3 + n, k < 99) for k in range(100)) for n in range(3)] + [square]
case("a letter of parts of parts, 100 million", base + ["--font", put("h.ttf", font(layers)), "--text", "A"] + end, 1, part="parts")

print("-- pictures")
head = b"YUV4MPEG2 W64 H48 F25:1 C420jpeg\n"
one = b"FRAME\n" + bytes(64 * 48 * 3 // 2)
for name, b in [("no pictures", head), ("cut off in the line", head + one + b"FRA"), ("cut off in the picture", head + one + one[:-1]), ("a wrong line", head + one + b"FRUME\n" + bytes(9999)), ("a line without end", head + b"FRAME " + b"x" * 5000), ("a head without end", b"YUV4MPEG2 " + b"W64 " * 5000), ("nothing", b"")]:
    p = put("y", b)
    case("Y4M, " + name, ["--font", FONT, "--text", "x", p, "-o", D + "/out"], 1)
    case("the same through a pipe", ["--font", FONT, "--text", "x", "-", "-o", D + "/out"], 1, open(p, "rb"))
    if os.path.exists(D + "/out"):
        failed += 1
        print("WRONG: an output is left")
        os.remove(D + "/out")
case("a full device", good + ["--text", "x", raw, "-o", "/dev/full"], 1, part="No space")
full = D + "_full"
os.makedirs(full, exist_ok=True)
subprocess.run(["sudo", "mount", "-t", "tmpfs", "-o", "size=2m,mode=777", "tmpfs", full], check=True)
case("a full disk", good + ["--text", "x", raw, "-o", full + "/out"], 1, part="No space")
if os.listdir(full):
    failed += 1
    print("WRONG: a file is left on the full disk")
subprocess.run(["sudo", "umount", full], check=True)
os.rmdir(full)

print("-- input without end, stopped after 5 seconds")
for source in ("/dev/zero", "/dev/urandom"):
    p = subprocess.Popen(["/usr/bin/time", "-f", "%M", tool, "--size", "1920x1080", "--fps", "25", "--font", FONT, "--subs", put("a.srt", srt([(i * 100, i * 100 + 90, "title %d" % i) for i in range(100000)])), "-", "-o", "/dev/null"], stdin=open(source, "rb"), stderr=subprocess.PIPE, start_new_session=True)
    time.sleep(5)
    alive = p.poll() is None
    subprocess.run(["pkill", "-P", str(p.pid)])  # `time` itself has to live to tell the memory
    mb = int(p.stderr.read().split()[-1]) / 1024
    failed += not (alive and mb < 100)
    print(f"{'ok   ' if alive and mb < 100 else 'WRONG'} {source}: {mb:.0f} MB")
p = subprocess.Popen([tool] + good + ["--text", "x", raw, "-o", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
p.stdout.read(1000)
p.stdout.close()
code = p.wait(timeout=5)
print(f"ok    a reader that goes away: exit {code}, '{p.stderr.read().decode().strip()[:100]}'")
shutil.rmtree(D)
print("ALL AS EXPECTED" if not failed else f"{failed} WRONG")
