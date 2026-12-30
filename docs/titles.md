# Text and subtitles on video in Blood: `bbtitles`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 with libass 0.17.1 and FreeType 2.13.2 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/titles/` draws subtitles or a text into raw video pictures, in plain Blood: its own reader for TrueType fonts, its own drawing of letters, line breaking, outline and box. It uses no other library.

## Answer

1. **It works, and the speed mark is met narrowly.** On 4 processors, from file to file in memory, `bbtitles` is 2.06 times faster than the fastest single ffmpeg command (median over four clips; 1.96 to 2.37). The mark was 2.
2. **It is missed against a cleverer use of ffmpeg.** If a script starts several ffmpeg at once that write to their own places in one file, `bbtitles` is 1.83 times faster (1.81 to 2.00). ffmpeg itself does not offer this.
3. Nearly all the time is the system's writing of the output, which only one thread can do at a time. Without a file to write it is 5.3 to 8.7 times faster than ffmpeg. On one processor it is 2.6 times faster.
4. **Titles and lines are the same as with ffmpeg and libass:** 73 subtitle files, 384,553 pictures, no difference. 43 of the files are real ones in 33 languages. For 4 titles in 2 of them ffmpeg's copy had to be repaired: it loses text that stands on the line of the times.
5. **No letter is wrong or missing.** The mean difference to FreeType is 0.07 % (mark: 1 %).
6. **One mark for letters is missed as it was set:** in 3.2 % of the glyph pictures one pixel or more differs from FreeType by more than 8 %, at most by 11.8 %. FreeType differs as much from its own finer drawing; `bbtitles` is five times closer to that.
7. The output is the same for 1, 2, 3 and 4 threads, in files and in pipes.
8. Damaged input for an hour on three processors: 7,970,182 inputs, no crash, no hang. A test with input made by hand found one hang before that, which is repaired.
9. It takes 13 MB of memory for files of any size and length, up to 61 MB in 4K pipes; ffmpeg takes 97 MB and more at 1080p, 230 MB and more at 4K.
10. Arabic, Hebrew, Indic scripts, Thai and others that join, stack or reorder letters are refused by name. So are fonts with PostScript outlines, among them Noto Sans CJK. ASS styles are left out.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Letters against FreeType without hinting, 2,000 glyphs of 6 fonts in 5 sizes: mean difference | below 1 % | | 0.071 % | pass |
| the same: no pixel further off than | 8 % | a glyph wrong or missing | 11.8 %; 324 of 10,020 pictures have a pixel above 8 %; none wrong or missing | **missed** |
| 30 subtitle files against ffmpeg with libass: the same title and lines on every picture | all | any left wrong | 73 of 73 files | pass |
| Subtitles into raw 1080p and 4K in memory, 4 processors, median, against the fastest single ffmpeg command | 2 times faster | below 1.1 | 2.06 (1.96 to 2.37) | pass |
| the same against several ffmpeg at once, put together by a script | 2 times faster | below 1.1 | 1.83 (1.81 to 2.00) | **missed** |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | none in 7,970,182 inputs | pass |

## Use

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

## Speed

Seconds, median (lowest to highest) of ten runs after one to warm up. The programs take turns, the input lies in memory, the old output is removed before each run, nothing else runs. Processor time is the sum over all processors, memory the most that one process took.

The opponent is searched for (`libs/titles/bench/opponent.py`, 19 ways, all in `libs/titles/results/opponent.txt`): `subtitles`, `ass` and `drawtext`, raw and Y4M, thread and block settings, and the job cut into 2 to 4 parts that run at the same time and write to their own places in one file. The last is no command that ffmpeg offers: a script has to open the output at the right places. It is therefore listed apart. The best few ran again in the tables.

### 4 processors, file to file, both in memory

| clip | bbtitles | `subtitles` | `drawtext` | ffmpeg drawtext, y4m | ffmpeg drawtext, 2 at once | ffmpeg subtitles, 3 at once |
|---|---|---|---|---|---|---|
| pattern-1080 | 0.216 (0.197 to 0.257) | 0.552 (0.480 to 0.696) | 0.498 (0.420 to 0.604) | 0.460 (0.410 to 0.613) | 0.395 (0.367 to 0.505) | 0.411 (0.368 to 0.461) |
| fractal-1080 | 0.223 (0.195 to 0.239) | 0.601 (0.510 to 0.680) | 0.564 (0.503 to 0.682) | 0.529 (0.444 to 0.697) | 0.404 (0.366 to 0.560) | 0.417 (0.387 to 0.549) |
| pattern-2160 | 0.283 (0.250 to 0.323) | 0.611 (0.565 to 0.680) | 0.617 (0.536 to 0.647) | 0.564 (0.517 to 0.704) | 0.671 (0.532 to 0.782) | 0.650 (0.574 to 0.837) |
| fractal-2160 | 0.295 (0.261 to 0.354) | 0.666 (0.624 to 0.773) | 0.632 (0.549 to 0.683) | 0.581 (0.521 to 0.645) | 0.543 (0.504 to 0.605) | 0.625 (0.563 to 0.733) |

| clip | fastest single command | ratio | fastest of all | ratio | processor time, bbtitles and single command | memory |
|---|---|---|---|---|---|---|
| pattern-1080 | drawtext, y4m | 2.13 | drawtext, 2 at once | 1.83 | 0.43 s, 0.90 s | 13 MB, 97 MB |
| fractal-1080 | drawtext, y4m | 2.37 | drawtext, 2 at once | 1.81 | 0.45 s, 1.01 s | 13 MB, 100 MB |
| pattern-2160 | drawtext, y4m | 2.00 | drawtext, y4m | 2.00 | 0.56 s, 1.13 s | 13 MB, 230 MB |
| fractal-2160 | drawtext, y4m | 1.96 | drawtext, 2 at once | 1.84 | 0.60 s, 1.14 s | 14 MB, 232 MB |
| median | | **2.06** | | **1.83** | | |

### One processor, file to file, both in memory

| clip | bbtitles | `subtitles` | `drawtext` |
|---|---|---|---|
| pattern-1080 | 0.352 (0.332 to 0.451) | 0.940 (0.863 to 1.101) | 0.892 (0.864 to 1.174) |
| fractal-1080 | 0.345 (0.326 to 0.370) | 0.981 (0.917 to 1.019) | 0.904 (0.872 to 1.057) |
| pattern-2160 | 0.401 (0.384 to 0.487) | 1.237 (1.160 to 1.319) | 1.072 (0.997 to 1.139) |
| fractal-2160 | 0.505 (0.458 to 0.578) | 1.332 (1.178 to 1.535) | 1.372 (1.123 to 1.681) |

| clip | fastest single command | ratio | fastest of all | ratio | processor time, bbtitles and single command | memory |
|---|---|---|---|---|---|---|
| pattern-1080 | drawtext | 2.53 | drawtext | 2.53 | 0.35 s, 0.89 s | 13 MB, 84 MB |
| fractal-1080 | drawtext | 2.62 | drawtext | 2.62 | 0.34 s, 0.90 s | 13 MB, 84 MB |
| pattern-2160 | drawtext | 2.67 | drawtext | 2.67 | 0.40 s, 1.07 s | 13 MB, 176 MB |
| fractal-2160 | subtitles | 2.64 | subtitles | 2.64 | 0.50 s, 1.33 s | 13 MB, 185 MB |
| median | | **2.63** | | **2.63** | | |

### 4 processors, file in memory to nowhere (`-o - > /dev/null`)

| clip | bbtitles | `subtitles` | `drawtext` |
|---|---|---|---|
| pattern-1080 | 0.061 (0.052 to 0.074) | 0.580 (0.482 to 0.688) | 0.528 (0.385 to 0.567) |
| fractal-1080 | 0.075 (0.061 to 0.082) | 0.614 (0.543 to 0.677) | 0.614 (0.527 to 0.661) |
| pattern-2160 | 0.105 (0.088 to 0.107) | 0.601 (0.546 to 0.636) | 0.556 (0.524 to 0.626) |
| fractal-2160 | 0.110 (0.093 to 0.128) | 0.628 (0.594 to 0.714) | 0.619 (0.590 to 0.706) |

| clip | fastest single command | ratio | fastest of all | ratio | processor time, bbtitles and single command | memory |
|---|---|---|---|---|---|---|
| pattern-1080 | drawtext | 8.72 | drawtext | 8.72 | 0.20 s, 0.98 s | 17 MB, 110 MB |
| fractal-1080 | drawtext | 8.20 | drawtext | 8.20 | 0.24 s, 1.07 s | 20 MB, 113 MB |
| pattern-2160 | drawtext | 5.31 | drawtext | 5.31 | 0.32 s, 1.14 s | 55 MB, 264 MB |
| fractal-2160 | drawtext | 5.63 | drawtext | 5.63 | 0.34 s, 1.20 s | 61 MB, 278 MB |
| median | | **6.92** | | **6.92** | | |

**Where the time goes.** On one processor the 240 pictures of 1080p take 0.3 s, of which reading them takes 0.08 s and writing 0.2 s. Drawing the titles into them is hardly to be seen. Linux lets only one thread at a time write to a file, so writing 746 MB takes about 0.2 s with any number of threads: a test program in C that only copies the file needs 0.20 to 0.21 s at best (two threads; one thread 0.25 to 0.3, four threads 0.22 to 0.27). `bbtitles` needs hardly more than this copy. So files are handled by two threads, whatever `--threads` says above that; three and four were slower. All threads are used to draw titles and for pipes. Mapping the output into memory gave the same time at best, and a full disk would kill the program.

**Exact commands** of the tables, for `pattern-1080`:

```
bbtitles --size 1920x1080 --fps 30 --subs pattern-1080.srt --font DejaVuSans.ttf pattern-1080.yuv -o out
ffmpeg -v error -nostdin -f rawvideo -pix_fmt yuv420p -s 1920x1080 -r 30 -i pattern-1080.yuv -vf subtitles=pattern-1080.srt -f rawvideo -y out
ffmpeg -v error -nostdin -f rawvideo -pix_fmt yuv420p -s 1920x1080 -r 30 -i pattern-1080.yuv -vf "drawtext=fontfile=DejaVuSans.ttf:text='...':fontsize=67:fontcolor=white:borderw=3:x=(w-text_w)/2:y=...:enable='between(t,0.2,1.7)',..." -f rawvideo -y out
```

`drawtext` gets one filter for each line of each title. The full commands with every single run are in `libs/titles/results/speed.json`.

**Anyone who stays with ffmpeg:** for few titles a chain of `drawtext` filters is a little faster than `subtitles`, and Y4M a little faster than raw pictures at 1080p.

## Letters against FreeType

FreeType draws without hinting, at the same size; the difference is counted for each pixel of the box around both drawings (`libs/titles/bench/glyphs.py`, `libs/titles/results/glyphs.txt`). 334 glyphs of each font, chosen at random, at 13, 24, 47, 80 and 160 pixels to the em.

| | mean difference | largest | pictures with a pixel above 8 % |
|---|---|---|---|
| Six fonts, 10,020 pictures: `bbtitles` against FreeType | 0.071 % | 11.8 % | **324 (3.2 %)** |
| the same against FreeType at 8 times the size, averaged | 0.015 % | 34.4 % | 73 |
| FreeType against itself at 8 times the size | 0.078 % | 32.5 % | 625 |
| Six other fonts: `bbtitles` against FreeType | 0.079 % | 11.4 % | 442 |
| the same against FreeType at 8 times the size | 0.016 % | 44.9 % | 306 |
| FreeType against itself at 8 times the size | 0.086 % | 44.9 % | 960 |

No glyph is wrong or missing. **The limit of 8 % for every single pixel is missed as it was set.** The cause looks to be in FreeType's drawing: it differs from its own finer drawing about as much as from `bbtitles`, while `bbtitles` is five times closer to that finer drawing in the mean. FreeType documents that it rounds points to 1/64 of a pixel; that it also cuts curves into few pieces is a guess from the numbers. With coarser curves here, only 37 pictures instead of 324 stay above 8 %. That was not done, because it makes the letters worse to get closer to the number.

The few large differences against the finer drawing are pixels in which two edges of one letter cross, as in letters drawn from overlapping strokes. Both programs count such a pixel by adding areas, which is not exact there.

A fault found this way: some fonts mean a glyph to be moved to where the table of widths says its left edge is. Before that was followed, 68 % showed up in some Chinese letters.

## Times and lines against ffmpeg

`libs/titles/bench/subtitles.py` lets both programs draw a file on the same gray pictures of 768x432 and compares every picture. A stretch of equal pictures must begin and end at the same picture in both; the text must have the same borders within 3 pixels and, after lining up to a quarter pixel, the same samples but for a rest. That rest was at most 0.22 in all files; the limit is 0.25. As a control, 150 titles were compared with the same titles with one word in the wrong line: all were seen, 144 by their borders alone, the others with a rest of 0.48 or more (`libs/titles/bench/control.py`).

| Files | equal | pictures | stretches |
|---|---|---|---|
| Real files, translations of *Sintel* and *Tears of Steel* | 43 of 43 | 342,397 | 3,582 |
| Made files | 20 of 20 | 14,517 | 2,808 |
| Fresh random files | 10 of 10 | 27,639 | 2,864 |

The 43 real files are translations of two open films in 33 languages, at 10 to 25 pictures per second. The made ones have long lines, overlapping and touching titles, titles without duration or with the end before the beginning, odd line ends, stamps and numbers, markup, places, UTF-16 and WebVTT. The last row was made after the program was finished for the others, with other fonts and random numbers; it found one fault, in the distance between stacked titles.

To get there, some habits of ffmpeg had to be learnt by trying, and are followed:

- **When a title begins.** ffmpeg computes the time of a picture in seconds with rounding and cuts it to milliseconds. At 30 pictures per second, picture 111 is then at 3,699 ms and not at 3,700. A title that begins at 3.7 s comes one picture later. `bbtitles` does the same.
- **Where lines end.** As few lines as fit; then the last word of a line goes down if that makes two lines more alike. ffmpeg measures from the first ink to the last, and counts a forced line end as if the font's box for missing letters stood there. Found with 1,200 random texts, no exception left.
- **Stacked titles.** A title that begins while another is seen stands above it and stays there.
- **A title that ends before it begins** is shown until the next one.

Where `bbtitles` differs on purpose:

- Text on the same line as the times (`--> 00:02:31,750Een gevaarlijke ...`) is a mistake in 2 of the 43 real files. **ffmpeg loses these 4 titles; `bbtitles` shows them.** For the comparison they were repaired in ffmpeg's copy.
- `a < b` is text and not a tag. Text in braces without a backslash is shown. `->` counts as an arrow. A `STYLE` block in WebVTT does not make the file empty, as it does in ffmpeg 6.1. A file that begins with an empty line before its byte order mark is read (one real file; ffmpeg does not open it, so it is not in the table).
- Pairs such as "AV" stand closer, as the font asks; ffmpeg does not do this for subtitles. Line ends are the same either way. The comparison used `--no-kerning`.
- ffmpeg's outline is about 1.2 times as wide as its style says.

## What is read, and what is refused

**Fonts:** TrueType outlines (`glyf`, simple and composite), also in collections (the first font). Letters by `cmap` formats 4, 6 and 12, widths by `hmtx`, pairs by `GPOS` (pair lists and classes of the feature `kern`) or else by `kern`. PostScript outlines (CFF, as in most `.otf` files and Noto Sans CJK), bitmap and colour fonts are refused with a message. Variable fonts are drawn in their default form. No hinting.

**Scripts:** Latin, Greek, Cyrillic, Armenian, Georgian and others that need no joining, Chinese, Japanese, Korean in whole syllables. A letter with a separate mark is joined to one character where Unicode has one; otherwise the mark is drawn where the font puts it. Refused by name, with the number and time of the title, before anything is written: Hebrew, Arabic, Syriac and all others from right to left; Devanagari, Bengali, Tamil and all other Indic scripts; Thai, Lao, Khmer, Myanmar, Tibetan, Mongolian; Hangul in single letters. Checked on real files in Arabic, Persian, Kurdish, Hebrew, Bengali, Malayalam, Punjabi and Thai.

**Characters that no font has** are drawn as the font's box, and a warning names them.

**Markup:** `<b>`, `<i>`, `<u>`, `<s>`, `<font color>` and `{\an1}` to `{\an9}` are followed; all other tags and `{\...}` are dropped, and so are places in WebVTT and the small text of `<ruby>`. `\N` and `\h` in SubRip are a line end and a hard space.

**Colours:** a colour sample is the mean of its four pixels. Pictures with other layouts than 4:2:0 with 8 bit are refused.

**ASS styles and animation** are left out. They would take: a reader for styles and override tags with their own arithmetic of sizes, borders and layers; moving, turning and scaling (the outlines are there as curves, so drawing is the smaller part); fades and karaoke, which change the stamp from picture to picture, so titles could no longer be drawn once; vector clips; blur; and fonts found by name or taken from the file.

## Damaged and hostile input

- **One hour of random damage** (`libs/titles/fuzz`, `libs/titles/results/fuzz.txt`): fonts, subtitles and pictures were damaged and went through the whole program in memory, with random sizes, colours and options, on three processors. 7,970,182 inputs, 52,988,451 pictures: no crash, at most 380 MB for the test program with its files in memory. Every fourth input ran again with other numbers of threads and as a pipe: no difference. 1,933,745 more inputs in ten minutes with the final version: the same.
- One input took 4.7 s by the clock, just below the limit of 5 s. Repeated alone it takes less than 0.06 s; the machine was overloaded with other tests at that moment. Every other input took at most 1.0 s.
- **78 cases made by hand** (`libs/titles/bench/hostile.py`, `libs/titles/results/hostile.txt`): sizes from 1x1 to 8K, 200,000 titles, 150,000 titles at the same time, a title of 16 MB, glyphs of 20,000 points and of parts of parts, Y4M files cut off everywhere, endless input, a full disk. All as wanted: a message and exit code 1, or the right output, at most 1.04 s and 278 MB, and no broken output file is left.
- **Found and repaired that way:** 16 MB of `<` without an end made the program search the same line again and again, which never ended. Letters of 20,000 huge curves took 855 MB.

Limits: fonts 64 MB, subtitles 16 MB and 200,000 titles, 4,096 letters in a title, 20,000 points and 200 parts in a glyph, one million straight pieces in a title, about two seconds of drawing work for a group of titles, pictures 16,384 pixels each way.

## How it works

1. **Font.** Every read checks its place. Offsets are sums of numbers of 32 bits in 64, so they cannot overflow.
2. **Letters.** Curves are cut into straight pieces no further than 1/100 of a pixel from the curve. Each piece adds the exact area to its right to the pixels it crosses, and one running sum per row gives the coverage. The outline comes from the distance between the middle of a pixel and the nearest piece, which gives round corners.
3. **Titles.** Titles are drawn once, in groups of up to 64 on all cores, into stamps: opacity and colour for Y, U and V. Only the present group is in memory.
4. **Pictures.** A stamp is laid over a picture with whole numbers of 16 bit, only where it has something to show. The functions without overflow checks say why their numbers fit.
5. **Files and pipes.** In a file every piece of a picture has a known place. In a pipe a thread reads the next picture and writes it when its turn has come.

Written from the OpenType specification 1.9.1, the W3C document on WebVTT, the Unicode Standard and Rec. ITU-R BT.601 and BT.709. No source of FFmpeg, libass, FreeType or HarfBuzz was read; their behaviour was found by comparing outputs.

## Character composition

The table in [compose.blood](../libs/titles/compose.blood) uses Unicode Character Database 15.0.0. See the [Unicode notice](../THIRD_PARTY_NOTICES.md#unicode).

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build titles.main --release -o bbtitles
blood test libs/titles --release
```

Measuring needs ffmpeg, python3 with numpy, freetype-py and fontTools, the Ubuntu packages fonts-dejavu, fonts-liberation, fonts-liberation-sans-narrow, fonts-noto-core, fonts-droid-fallback, fonts-wqy-microhei and fonts-nanum, and 2.5 GB of memory for files:

```
python3 libs/titles/bench/media.py media                                             # raw pictures, 3.3 GB on the disk
python3 libs/titles/bench/opponent.py media opponent.json pattern-1080               # the search for ffmpeg's best command
python3 libs/titles/bench/speed.py ./bbtitles media speed.json files pattern-1080    # also: one, away; other clips
blood build titles.probe.main --release -o probe
python3 libs/titles/bench/glyphs.py ./probe
python3 libs/titles/bench/subs.py set                                                # downloads and makes subtitle files
python3 libs/titles/bench/subtitles.py ./bbtitles set
python3 libs/titles/bench/subs.py fresh set/raw 11 ; python3 libs/titles/bench/subtitles.py ./bbtitles fresh
python3 libs/titles/bench/threads.py ./bbtitles media
python3 libs/titles/bench/hostile.py ./bbtitles                                      # needs sudo for a small file system
blood build titles.fuzz.main --release -o fuzz
python3 libs/titles/bench/seeds.py seeds ; ./fuzz seeds 0 1000000000 3600
```

**Material.** Pictures: ffmpeg's own generators (test pattern and Mandelbrot fractal). What they show does not matter for the speed; only their size does. Subtitles: the translations of *Sintel* and *Tears of Steel*, (CC) Blender Foundation, CC BY 3.0 (<https://durian.blender.org/sharing/>, <https://mango.blender.org/sharing/>), from <https://download.blender.org/durian/subs/> and <https://download.blender.org/demo/movies/ToS/subtitles/>, and made ones. Nothing of this is in the repository.

## Faults found in Blood

- No wrong result and no memory fault was traced to the compiler or the standard library.
- `std.SharedReadWriteMap` can only be written in pieces of 8 bytes at most; there is no call to copy a slice into it.
- In a default value of a struct field a tuple is refused ("must be a closed value"), although its parts are literals.

## What is not known, and limits

- Only x86-64 Linux on a virtual machine with 4 processors was measured, files in memory only. Disks were not measured.
- Times are close to that of copying the file, so the ratios say much about this machine's memory and little about drawing.
- The comparison with ffmpeg used subtitles in its default style. Other fonts, very narrow pictures and other versions of libass may break lines elsewhere.
- A pixel that two overlapping parts of a letter cover in part is not exact, see above.
- Pairs of letters use only the way to the next letter; ligatures and marks placed by the font (`liga`, `mark`) are not used.
- Chinese and Japanese lines may end between any two letters except at brackets and points; ffmpeg does so only with `wrap_unicode`. The files compared had short lines.
- Interlaced Y4M is drawn on as if it were progressive.
- A letter that no font has is only reported by its number.
