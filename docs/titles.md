# Text and subtitles on video in Blood: `bbtitles`

## Usage

```
bbtitles --size 1920x1080 --fps 25 --subs film.srt --font DejaVuSans.ttf in.yuv -o out.yuv
bbtitles --text "Hello" --place top --from 2 --to 0:00:05.5 --font DejaVuSans.ttf in.y4m -o out.y4m
ffmpeg -v error -i film.mp4 -f yuv4mpegpipe - | bbtitles --subs film.srt --font DejaVuSans.ttf - -o - | ffmpeg -i - -i film.mp4 -map 0:v -map 1:a? -c:a copy out.mp4
```

Pictures are yuv420p with 8 bit, raw or as Y4M, from a file or a pipe. A Y4M file knows its size and rate itself. `bbtitles` without arguments lists all options. The exit status is 0, 1 with a message for anything that is wrong, 2 for the help. After an error no output file is left.

| Option | Meaning |
|---|---|
| `--subs FILE` | SubRip or WebVTT, in UTF-8 or UTF-16; or a film (MKV, WebM, MP4, MOV) with a track of text |
| `--track N` | which track of that film, as `bbsubs list` numbers them |
| `--text T`, `--from T`, `--to T` | one text; `\N` begins a new line |
| `--place bottom\|top\|center`, `--at X:Y` | where |
| `--font FILE` | can be given more than once: letters that one font lacks are taken from the next |
| `--font-bold FILE`, `--font-italic FILE` | fonts for `<b>` and `<i>`; without them letters are thickened and leaned |
| `--font-size N`, `--margin X:Y` | in pixels; the defaults look as in ffmpeg: lines 1/18 of the picture high |
| `--color C`, `--outline N`, `--outline-color C` | a name or RRGGBB; `yellow@0.5` is half seen through (outline colours always as solid as the text) |
| `--box`, `--box-color C` | a box behind the text, black and half seen through |
| `--matrix`, `--range` | what the colours of the pictures mean; default BT.709 from 720 lines up, else BT.601, limited range |
| `--no-kerning` | pairs such as "AV" do not move together |
| `--threads N`, `--stats` | |

**From other packages**, one picture and a time in milliseconds:

```blood
let fonts = titles.Fonts { plain: [titles.Font.open("DejaVuSans.ttf", bytes)?] }
let look = titles.Look { size: 46.0, outline: 3.75, side: 50.0, level: 37.5 }
let show = titles.Show { fonts: move fonts, look: move look, space: titles.BT709, w: 1920, h: 1080, cues: titles.read_cues(srt)? }
let _ = show.check()?                          // refuses scripts it cannot draw; returns characters no font has
let b = titles.Burner.new(move show)
b.picture(mut yuv, ms)?                        // draws what is seen at that time; times go forward
```

`titles.burn` does the same for a whole file or pipe on all cores.

## What is read, and what is refused

**Fonts:** TrueType outlines (`glyf`, simple and composite), also in collections (the first font). Letters by `cmap` formats 4, 6 and 12, widths by `hmtx`, pairs by `GPOS` (pair lists and classes of the feature `kern`) or else by `kern`. PostScript outlines (CFF, as in most `.otf` files and Noto Sans CJK), bitmap and colour fonts are refused with a message. Variable fonts are drawn in their default form. No hinting.

**Scripts:** Latin, Greek, Cyrillic, Armenian, Georgian and others that need no joining, Chinese, Japanese, Korean in whole syllables. A letter with a separate mark is joined to one character where Unicode has one; otherwise the mark is drawn where the font puts it. Refused by name, with the number and time of the title, before anything is written: Hebrew, Arabic, Syriac and all others from right to left; Devanagari, Bengali, Tamil and all other Indic scripts; Thai, Lao, Khmer, Myanmar, Tibetan, Mongolian; Hangul in single letters. Checked on real files in Arabic, Persian, Kurdish, Hebrew, Bengali, Malayalam, Punjabi and Thai.

**Characters that no font has** are drawn as the font's box, and a warning names them.

**Markup:** `<b>`, `<i>`, `<u>`, `<s>`, `<font color>` and `{\an1}` to `{\an9}` are followed; all other tags and `{\...}` are dropped, and so are places in WebVTT and the small text of `<ruby>`. `\N` and `\h` in SubRip are a line end and a hard space.

**Colours:** a colour sample is the mean of its four pixels. Pictures with other layouts than 4:2:0 with 8 bit are refused.

**ASS styles and animation** are left out. They would take: a reader for styles and override tags with their own arithmetic of sizes, borders and layers; moving, turning and scaling (the outlines are there as curves, so drawing is the smaller part); fades and karaoke, which change the stamp from picture to picture, so titles could no longer be drawn once; vector clips; blur; and fonts found by name or taken from the file.

## Limitations

- Times are close to that of copying the file, so the ratios say much about this machine's memory and little about drawing.
- The comparison with ffmpeg used subtitles in its default style. Other fonts, very narrow pictures and other versions of libass may break lines elsewhere.
- A pixel that two overlapping parts of a letter cover in part is not exact, see above.
- Pairs of letters use only the way to the next letter; ligatures and marks placed by the font (`liga`, `mark`) are not used.
- Chinese and Japanese lines may end between any two letters except at brackets and points; ffmpeg does so only with `wrap_unicode`. The files compared had short lines.
- Interlaced Y4M is drawn on as if it were progressive.
- A letter that no font has is only reported by its number.
