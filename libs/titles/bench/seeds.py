"""Makes the seeds for the program in fuzz/: small parts of free fonts, and subtitles.   python3 seeds.py DIR"""
import os, subprocess, sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
F = "/usr/share/fonts/truetype/"
LETTERS = "U+0020-007E,U+00C0-017F,U+0301,U+0391-03C9,U+0410-044F,U+2026"
for name, path, letters in [("dejavu", "dejavu/DejaVuSans.ttf", LETTERS), ("liberation", "liberation/LiberationSerif-Italic.ttf", LETTERS), ("noto", "noto/NotoSans-Regular.ttf", LETTERS), ("wqy", "wqy/wqy-microhei.ttc", "U+0020-007E,U+3001-30FF,U+4E00-4E80,U+6587"), ("nanum", "nanum/NanumGothic.ttf", "U+0020-007E,U+AC00-AC80")]:
    subprocess.run([sys.executable, "-m", "fontTools.subset", F + path, "--unicodes=" + letters, "--layout-features=kern", "--legacy-kern", "--no-hinting", "--notdef-outline", "--font-number=0", f"--output-file={out}/{name}.ttf"], check=True)
# A collection with the tables of one font: head of 16 bytes, then the font with its offsets moved.
b = bytearray(open(f"{out}/liberation.ttf", "rb").read())
for i in range(int.from_bytes(b[4:6], "big")):
    e = 12 + 16 * i + 8
    b[e:e + 4] = (int.from_bytes(b[e:e + 4], "big") + 16).to_bytes(4, "big")
open(f"{out}/collection.ttc", "wb").write(b"ttcf" + bytes([0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 16]) + b)


def at(ms, sep):
    return "%02d:%02d:%02d%s%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, sep, ms % 1000)


TEXTS = ["One line", "Two <i>lines</i> <b>of</b> text\nand AVATAR To", "<font color=\"#ff0000\">red</font> <u>under</u> <s>gone</s>", "Ελληνικά и русский", "中文。「ァ」一丂丄", "가각 e\u0301 Ä…", "{\\an8}above", "a long line of many words that has to be broken into some more lines than one"]
for sep, name, head in ((",", "a.srt", ""), (".", "b.vtt", "WEBVTT\n\nNOTE x\n\n")):
    s = head
    for i in range(16):
        s += f"{i + 1}\n{at(i * 60, sep)} --> {at(i * 60 + 50 + i * 13 % 90, sep)}\n{TEXTS[i % len(TEXTS)]}\n\n"
    open(f"{out}/{name}", "w").write(s)
print(sorted(os.listdir(out)))
