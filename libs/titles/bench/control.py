"""Shows that subtitles.py would see a wrong line end: 150 titles of two lines against the same titles with one word in the
other line, both drawn by bbtitles.   python3 control.py BBTITLES"""
import os, random, sys, tempfile
import subtitles as s

random.seed(3)
WORDS = "a I we of to in is it no so the and was for but his her not you all one out day get has him how man new now old see have this will your from they know want been good much some time very when come here just like long make many over such take than them well".split()
FONT = "liberation/LiberationSans-Regular.ttf"


def draw(rows, folder):
    path = folder + "/x.srt"
    with open(path, "w") as f:
        for i, r in enumerate(rows):
            f.write(f"{i + 1}\n00:{i // 60:02d}:{i % 60:02d},000 --> 00:{i // 60:02d}:{i % 60:02d},900\n{r}\n\n")
    got, said = s.runs([os.path.abspath(sys.argv[1]), "--size", f"{s.W}x{s.H}", "--fps", "1", "--subs", path, "--font", s.F + FONT, "--no-kerning", "-", "-o", "-"], len(rows))
    assert len(got) == len(rows), said
    return [g[1] for g in got]


a, b = [], []
while len(a) < 150:
    t = [random.choice(WORDS) for _ in range(random.randint(8, 16))]
    k = len(t) // 2
    a.append(" ".join(t[:k]) + "\n" + " ".join(t[k:]))
    b.append(" ".join(t[:k - 1]) + "\n" + " ".join(t[k - 1:]))
with tempfile.TemporaryDirectory() as d:
    x, y = draw(a, d), draw(b, d)
r = [s.differ(p, q) for p, q in zip(x, y)]
print(f"{sum(bool(e) for e, _ in r)} of {len(r)} wrong line ends seen; by their borders alone {sum('lies' in e for e, _ in r)}; smallest difference of samples among the others {min(p for e, p in r if 'lies' not in e):.2f}")
