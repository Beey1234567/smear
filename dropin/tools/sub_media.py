"""Small files with subtitles for lists/subtitles.txt, on top of the films of film_media.py. Nothing is loaded from outside."""
import os

WORDS = ["Good evening.", "We have been waiting\nfor you.", "<i>Is anybody there?</i>", "- Yes.\n- <b>No!</b>", "Zwölf Boxkämpfer jagen\nViktor quer über den Sylter Deich.", "いろはにほへと\nちりぬるを",
         "<u>Listen</u> to me & to her.", "It costs 5 € \"at most\".", "<i>a very</i> long <b>way</b>", "♪ la la ♪", "<font color=\"#ffff00\">Look, yellow</font> letters", "The end..."]


def at(ms, sep=",", hours=True):
    return (f"{ms // 3600000:02d}:" if hours or ms >= 3600000 else "") + f"{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def rows(n, step, long, start=0):
    return [(start + i * step + 37 * i % 100, start + i * step + 37 * i % 100 + long, WORDS[i % len(WORDS)]) for i in range(n)]


def srt(r, end="\n"):
    return "".join(f"{i + 1}{end}{at(a)} --> {at(b)}{end}{t.replace(chr(10), end)}{end}{end}" for i, (a, b, t) in enumerate(r))


def vtt(r, head="WEBVTT\n\n", more=""):
    return head + "\n\n".join(f"{at(a, '.')} --> {at(b, '.')}{more}\n{t}" for a, b, t in r) + "\n"


SHORT = rows(9, 510, 400, 120)
PLAIN = [r for r in SHORT if "font" not in r[2] and "&" not in r[2]]
FILES = {
    "words.srt": srt(SHORT), "long.srt": srt(rows(1500, 4100, 2900)), "crlf.srt": srt(SHORT, "\r\n"), "colour.srt": srt(rows(12, 400, 300)), "words.vtt": vtt(PLAIN), "one.srt": srt([(1000, 2500, "Hello")]),
    "zero.srt": srt([(0, 900, "At once"), (900, 1800, "and on"), (2000, 2100, "gap")]), "late.srt": srt(rows(4, 5000, 2000, 3600000 * 2)), "settings.vtt": vtt(PLAIN, more=" line:0 align:start"),
    # Left to ffmpeg
    "nested.srt": srt([(0, 900, "<i>a <b>very</b> long</i> way")]),
    "bom.srt": "\ufeff" + srt(SHORT), "places.srt": srt([(0, 900, "{\\an8}Above"), (1000, 1900, "<font face=\"Arial\">Other</font>")]), "over.srt": srt([(0, 2000, "One"), (1000, 3000, "Two")]),
    "classes.vtt": vtt([(0, 900, "<c.red>Red</c>"), (1000, 2000, "a &amp; b")]), "styles.vtt": vtt(PLAIN, "WEBVTT\n\nSTYLE\n::cue { color: red }\n\n"), "blank.srt": srt([(0, 900, " blank in front"), (1000, 1900, "x")]),
    "wrong.srt": "this is no\nfile with subtitles\n", "back.srt": srt([(3000, 4000, "Second"), (1000, 2000, "First")]),
}
LATIN = srt([(0, 900, "Zwölf")]).encode("latin-1")
C = ["-c", "copy"]


def write(out):
    for n, t in FILES.items():
        with open(os.path.join(out, n), "w", encoding="utf-8", newline="") as f:
            f.write(t)
    with open(os.path.join(out, "latin.srt"), "wb") as f:
        f.write(LATIN)


ROUNDS = [{
    "s1.mp4": ["-i", "{h_8.mp4}", "-i", "{words.srt}", "-map", "0", "-map", "1", *C, "-c:s", "mov_text", "-metadata:s:s:0", "language=eng"],
    "s2.mp4": ["-i", "{x_8.mp4}", "-i", "{words.srt}", "-i", "{zero.srt}", "-map", "0", "-map", "1", "-map", "2", *C, "-c:s", "mov_text", "-metadata:s:s:1", "language=fra"],
    "s1.mkv": ["-i", "{h_8.mp4}", "-i", "{words.srt}", "-map", "0", "-map", "1", *C, "-c:s", "srt", "-metadata:s:s:0", "language=ger"],
    "s2.mkv": ["-i", "{h_8.mp4}", "-i", "{words.srt}", "-i", "{colour.srt}", "-map", "0", "-map", "1", "-map", "2", *C, "-c:s", "srt", "-metadata:s:s:0", "language=eng", "-metadata:s:s:1", "language=spa"],
    "s3.webm": ["-i", "{v_8.webm}", "-i", "{words.vtt}", "-map", "0", "-map", "1", *C],
    "ass.mkv": ["-i", "{h_8.mp4}", "-i", "{words.srt}", "-map", "0", "-map", "1", *C, "-c:s", "ass"],
    "words.ass": ["-i", "{words.srt}"],
}]
