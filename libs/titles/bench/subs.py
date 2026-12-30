"""Collects the subtitle files for subtitles.py.   python3 subs.py DIR [FOLDER_WITH_DOWNLOADS [SEED]]
With SEED only random titles are made, by that seed and with other fonts; they were not used while the program was written.
Real ones: the translations of the open films Sintel and Tears of Steel, (CC) Blender Foundation, CC BY 3.0, from
https://download.blender.org/durian/subs/ and https://download.blender.org/demo/movies/ToS/subtitles/, turned into UTF-8.
Left out: sintel_fr, which begins with an empty line before its byte order mark; ffmpeg does not open it.
Made ones: long lines, titles that overlap, touch or last no time, odd line ends and stamps, markup, WebVTT."""
import os, random, sys, time, urllib.request

out = sys.argv[1]
have = sys.argv[2] if len(sys.argv) > 2 else out + "/raw"
os.makedirs(out, exist_ok=True)
os.makedirs(have, exist_ok=True)
SANS, SERIF, DEJAVU, CHINESE, KOREAN = "liberation/LiberationSans-Regular.ttf", "liberation/LiberationSerif-Regular.ttf", "dejavu/DejaVuSans.ttf", "wqy/wqy-microhei.ttc", "nanum/NanumGothic.ttf"
SINTEL, TOS = "https://download.blender.org/durian/subs/", "https://download.blender.org/demo/movies/ToS/subtitles/"
REAL = [
    ("sintel_afr", "cp1252", "25", SANS), ("sintel_bg", "cp1251", "24", SANS), ("sintel_cz", "", "24", DEJAVU), ("sintel_da", "cp1252", "10", SERIF),
    ("sintel_eo", "", "12", SANS), ("sintel_fi_ps", "", "24000/1001", SANS), ("sintel_gl", "", "10", DEJAVU),
    ("sintel_gr", "", "12", SANS), ("sintel_hr", "", "10", SANS), ("sintel_hu", "cp1250", "12", DEJAVU), ("sintel_id", "", "10", SERIF),
    ("sintel_jp", "", "12", CHINESE), ("sintel_ko", "", "12", KOREAN), ("sintel_la", "", "10", SANS), ("sintel_lv", "cp1257", "10", SANS),
    ("sintel_mk", "", "12", DEJAVU), ("sintel_nb_NO", "", "10", SANS), ("sintel_nl", "", "24", SANS), ("sintel_pl", "cp1250", "12", SANS),
    ("sintel_ro", "", "10", DEJAVU), ("sintel_ru", "", "15", SANS), ("sintel_sk", "", "10", SANS), ("sintel_sr", "", "10", SERIF),
    ("sintel_swe", "cp1252", "12", SANS), ("sintel_tr", "", "10", SANS), ("sintel_uk", "", "10", DEJAVU), ("sintel_vi", "", "12", DEJAVU),
    ("sintel_chs", "gb18030", "10", CHINESE), ("sintel_zh", "", "10", CHINESE),
    ("TOS-CZ", "", "12", SANS), ("TOS-Dansk", "", "10", SANS), ("TOS-GK", "", "10", DEJAVU), ("TOS-HU", "", "10", SANS), ("TOS-de", "", "25", SANS),
    ("TOS-en", "", "24", SANS), ("TOS-es", "", "10", SERIF), ("TOS-fr-Goofy", "", "12", SANS), ("TOS-it", "", "10", SANS), ("TOS-nl", "", "10", DEJAVU),
    ("TOS-no", "utf-16", "10", SANS), ("TOS-ru", "", "12", SANS), ("TOS-JP", "", "10", CHINESE), ("TOS-PL-please-review", "", "10", SANS),
]
listed = []
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 0
for name, code, fps, font in REAL if not seed else []:
    raw = f"{have}/{name}.srt"
    if not os.path.exists(raw):
        urllib.request.urlretrieve((TOS if name.startswith("TOS") else SINTEL) + name + ".srt", raw)
        time.sleep(1)
    b = open(raw, "rb").read()
    open(f"{out}/{name}.srt", "wb").write(b.decode(code).encode() if code else b)
    listed.append((name + ".srt", fps, font))

random.seed(seed or 4)
WORDS = "a I we of to in is it no so the and was for but his her not you all one out day get has him how man new now old see two way who boy did its let put say she too use that with have this will your from they know want been good much some time very when come here just like long make many over such take than them well were always because children different important government nothing everything".split()


def at(ms, sep=","):
    return "%02d:%02d:%02d%s%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, sep, ms % 1000)


def text(n):
    return " ".join(random.choice(WORDS) for _ in range(n)).capitalize()


def save(name, body, fps="25", font=SANS, code="utf-8"):
    with open(f"{out}/{name}", "wb") as f:
        f.write(body.encode(code))
    listed.append((name, fps, font))


def srt(rows, end="\n"):
    return end.join(f"{i + 1}{end}{at(a)} --> {at(b)}{end}{t}{end}" for i, (a, b, t) in enumerate(rows))


if seed:
    fresh = ["noto/NotoSans-Regular.ttf", "noto/NotoSerif-Regular.ttf", "liberation/LiberationMono-Regular.ttf", "dejavu/DejaVuSerif-Bold.ttf", "liberation/LiberationSansNarrow-Italic.ttf"]
    for k, font in enumerate(fresh):
        t, rows = 0, []
        for i in range(150):
            t += random.randint(0, 1200)
            rows.append((t, t + random.randint(1, 1500), "\n".join(text(random.randint(1, 30)) for _ in range(random.randint(1, 2)))))
        save(f"fresh{seed}_{k}.srt", srt(rows), random.choice(["24", "25", "30", "50", "24000/1001"]), font)
    open(f"{out}/LIST", "w").write("".join(" ".join(r) + "\n" for r in listed))
    sys.exit()

for k, (font, fps) in enumerate([(SANS, "25"), (DEJAVU, "30"), (SERIF, "30000/1001")]):
    save(f"long{k}.srt", srt([(i * 400, i * 400 + 360, text(random.randint(3, 40))) for i in range(120)]), fps, font)
save("two_long.srt", srt([(i * 400, i * 400 + 360, text(random.randint(8, 16)) + "\n" + text(random.randint(1, 16))) for i in range(100)]))
rows, t = [], 0
for i in range(120):
    t += random.randint(0, 900)
    rows.append((t, t + random.randint(1, 1500), text(random.randint(1, 5))))
save("overlap.srt", srt(rows), "25")
save("touch.srt", srt([(i * 40, i * 40 + 40, str(i)) for i in range(500)]), "25")
save("touch30.srt", srt([(i * 100, i * 100 + 100, str(i)) for i in range(300)]), "30")
save("random_times.srt", srt([(i * 170 + (r := random.randint(0, 60)), i * 170 + r + random.randint(1, 100), str(i)) for i in range(300)]), "60")
save("short.srt", srt([(i * 100, i * 100 + random.choice([0, 0, 1, 20, 40, 60]), str(i)) for i in range(200)]), "25")
save("backwards.srt", srt([(1000, 2000, "one"), (6000, 5000, "ends before it begins"), (7000, 8000, "three"), (3000, 4000, "earlier")]), "25")
save("crlf.srt", srt([(1000, 2000, "one\r\ntwo"), (3000, 4000, "42"), (5000, 6000, "end")], "\r\n"), "25")
save("cr.srt", srt([(1000, 2000, "one\rtwo"), (3000, 4000, "42"), (5000, 6000, "end")], "\r"), "25")
save("utf16.srt", srt([(1000, 2000, "Füße, Žluťoučký kůň"), (3000, 4000, "Ελληνικά и русский")]), "25", DEJAVU, "utf-16")
save("bom.srt", "\ufeff" + srt([(1000, 2000, "one"), (3000, 4000, "two")]), "25")
save("empty_lines.srt", "\n\n1\n00:00:01,000 --> 00:00:02,000\nfirst\n\nsecond after a gap\n\n\n\n\n2\n00:00:03,000 --> 00:00:04,000\n\n\nafter gaps\n77\n00:00:05,000 --> 00:00:06,000\nx\n\n3\n00:00:07,000 --> 00:00:08,000\n\n4\n00:00:09,000 --> 00:00:10,000\n   led by blanks   \n\tand a tab\n", "25")
save("no_numbers.srt", "1\n00:00:01,000 --> 00:00:02,000\nfirst\n\n00:00:03,000 --> 00:00:04,000\nsecond\n00:00:05.500 --> 00:00:06.250\nthird with points\n\n0:0:7,5 --> 0:0:8,50\nshort stamps\n", "25")
save("tags.srt", srt([(1000, 2000, "plain <i>leaned</i> <u>under</u> <s>struck</s> end"), (3000, 4000, '<font color="#ff0000">red</font> <font color=blue>blue</font> white'), (5000, 6000, "I <3 you & me &amp; you"),
    (7000, 8000, "an <unknown>odd</unknown> tag<br>after"), (9000, 10000, "<i>open to the end\nnext line"), (11000, 12000, "{\\an8}above"), (13000, 14000, "one\\Ntwo\\hthree"), (15000, 16000, "{\\an1}left {\\an3}not right"), (17000, 18000, "{\\an6}right middle\nx")]), "25", DEJAVU)
save("places.srt", srt([(i * 1000, i * 1000 + 900, "{\\an%d}place %d\nsecond line" % (i, i)) for i in range(1, 10)]), "25")
save("plain.vtt", "WEBVTT\n\n" + "\n".join(f"{at(i * 2000, '.')} --> {at(i * 2000 + 1500, '.')}\n{text(4)}\n{text(3)}\n" for i in range(1, 12)))
save("marked.vtt", "WEBVTT\n\nNOTE a remark\nin two lines\n\nname\n00:01.000 --> 00:02.000 align:start line:0\n<v Bob>Hi <c.red>there</c> <i>you</i> &amp; &lt;x&gt;&nbsp;y <00:01.500>sing\n\n00:00:03.000 --> 00:00:04.000\n- one\n- two\n")
open(f"{out}/LIST", "w").write("".join(" ".join(r) + "\n" for r in listed))
print(len(listed), "files")
