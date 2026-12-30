# Subtitles in files and films in Blood: `bbsubs`

29 December 2026. Blood v0.0.25, ffmpeg 6.1.1, mkvtoolnix 82.0, GPAC (MP4Box) 2.2.1, mpv 0.37.0 (all as Ubuntu 24.04 ships them), Google Chrome 151; 4 processors, 8 GB, virtual machine.

`libs/subs/` reads and writes subtitles, in plain Blood: SRT, WebVTT and ASS/SSA files, and the tracks inside Matroska, WebM, MP4 and MOV. Its tool is `bbsubs`.

## Answer

1. **It works, and every mark set before the work is met.** Text subtitles come out of films, go into MP4 and change between SRT, WebVTT and ASS.
2. **Nothing wrong is left in 335 files** against ffmpeg, mkvtoolnix, MP4Box, mpv and a browser. Where programs differ, the reason is written down and tested.
3. **Taking a track out of a 5 GB film** takes 0.05 to 0.11 s from MKV and 0.004 to 0.008 s from MP4 when it is in memory, 6 to 15 times faster than ffmpeg. From the disk it is 1.5 to 2.8 s and 0.01 to 0.03 s, 4 to 46 times faster.
4. **Adding a track to 5 GB** takes 0.78 of ffmpeg's time if a new file is written. With `--in-place` it takes 0.04 to 0.10 s; none of 250 sudden stops damaged a film for good, but after some of them the command has to be run once more.
5. Language, name, default and forced marks arrive, also longer languages such as `pt-BR`. Picture and sound are the same bytes afterwards.
6. Old files are read as UTF-8, UTF-16, Windows-1252 or Latin-1, and it is said which. This is a guess: Hungarian, Polish and Latvian files in their old sets are taken for Western ones. Cyrillic, Chinese and the like are refused.
7. What a conversion loses is said by kind, with the number of titles. Pictures (PGS, VobSub) can be copied to files, not read as text.
8. `bbmkv` puts text subtitles into the MP4 now, and `bbtitles` burns in a track straight out of a film.
9. An hour of damaged files: 130 million inputs without a crash, a hang or waste of memory. It uses 14 MB for films of any size, and at most 351 MB for files made to waste memory.
10. Not there: adding to Matroska, TTML, CEA-608/708, other old character sets. How Apple's players show the tracks was not seen.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Extracting, adding and converting against ffmpeg, MP4Box and mpv: text, times, language, marks; at least 200 files | all equal, or ours explained and right by the standard | any wrong left | 335 files, 4,356 tests: 4,093 equal, 263 explained, 0 wrong | pass |
| Adding a track to a 5 GB MP4 against the fastest ffmpeg command | at most its time | above 1.5 times | 0.78 of its time as a new file; 0.04 to 0.10 s in place | pass |
| Extracting from a 5 GB file, warm | 2 times faster | slower | MKV 5.6 and 12.5 times, MP4 13 and 15 times | pass |
| the same, cold | 2 times faster | slower | MKV 4.1 and 4.3 times, MP4 32 and 46 times | pass |
| Same result for 1, 2 and 4 threads | equal | unequal | equal | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 130 million inputs: none; slowest 0.05 s | pass |

## Use

```
bbsubs list film.mkv
bbsubs extract film.mkv --track 3 -o film.srt
bbsubs extract film.mkv --all -o film                 # film.2.ger.srt, film.3.eng.ass, film.4.eng.sup ...
bbsubs convert old.srt -o new.vtt                     # says which character set was taken
bbsubs shift film.srt --by -1.5 --stretch 25/23.976 -o right.srt
bbsubs add film.mp4 de.srt --language de --name Deutsch --default signs.ass --language de --forced -o new.mp4
bbsubs add film.mp4 en.srt --language en --in-place   # changes the film itself, at once
bbmkv mp4 film.mkv -o film.mp4                        # text subtitles come along now
bbtitles --subs film.mkv --track 3 --font DejaVuSans.ttf in.y4m -o out.y4m
```

`bbsubs` without arguments lists all options. The exit status is 0, 1 with a message for anything that is wrong, 2 for the help. After an error no output file is left. What a conversion loses is named on standard error with the number of titles, for example `lost: places on the screen (in 3 titles)`.

| Command | What it does |
|---|---|
| `list` | tracks with subtitles: number, codec, kind, language, default, forced, name; `--json` for programs |
| `extract` | a track as a file, in its own format unless `-o` or `--to` says another; pictures (PGS, VobSub) are copied to `.sup`, or `.idx` and `.sub` |
| `convert` | between SRT, WebVTT and ASS; the input may be a film |
| `shift` | times: first multiplied (`--stretch`), then moved (`--by`); the format stays, with everything in it |
| `add` | new tracks in an MP4 or MOV, as `tx3g` or `wvtt`; a track can also come from another film |

**From other packages:** `subs.read`, `subs.convert`, `subs.write` for text; `subs.film.open`, `subs.film.read_text` for films; `subs.make_extra` and `mp4.add_tracks_wide` or `mp4.add_tracks_in_place` to add a track.

## Speed

Seconds, median (lowest to highest) of ten runs. "Large packets" is 49 minutes of 1080p with 14 Mb/s, 5.05 GB; "film" is 145 minutes with 5.2 Mb/s, 5.58 GB. ffmpeg stands with the fastest of the ways that were tried.

### Taking a track out

| film | | bbsubs | ffmpeg | times faster | processor time | memory |
|---|---|---|---|---|---|---|
| large packets, MKV | warm | 0.046 (0.040 to 0.054) | 0.577 (0.494 to 0.954) | **12.5** | 0.16 s, 0.60 s | 13 MB, 52 MB |
| film, MKV | warm | 0.112 (0.093 to 0.132) | 0.630 (0.532 to 0.758) | **5.6** | 0.40 s, 0.65 s | 14 MB, 52 MB |
| large packets, MP4 | warm | 0.004 (0.003 to 0.005) | 0.055 (0.048 to 0.086) | **14.6** | 0.00 s, 0.07 s | 14 MB, 57 MB |
| film, MP4 | warm | 0.008 (0.007 to 0.014) | 0.108 (0.094 to 0.132) | **12.9** | 0.01 s, 0.14 s | 14 MB, 77 MB |
| large packets, MKV | cold | 2.795 (1.776 to 3.428) | 11.389 (8.452 to 14.973) | **4.1** | 3.99 s, 3.98 s | 13 MB, 52 MB |
| film, MKV | cold | 1.538 (1.355 to 2.189) | 6.649 (6.408 to 9.350) | **4.3** | 2.58 s, 1.68 s | 14 MB, 52 MB |
| large packets, MP4 | cold | 0.014 (0.011 to 0.017) | 0.616 (0.598 to 0.734) | **45.6** | 0.01 s, 0.12 s | 14 MB, 64 MB |
| film, MP4 | cold | 0.025 (0.023 to 0.026) | 0.805 (0.751 to 0.901) | **31.8** | 0.01 s, 0.18 s | 14 MB, 76 MB |

These are the second measurements, with the final code. The first ones, two hours earlier (`bench_first.json`), gave 10.5, 5.7, 15 and 13 times in memory, 3.8, 4.5, 43 and 31 times from the disk, 0.70 of ffmpeg's time for adding, and 0.013 and 0.022 s in place. The speed of this virtual machine changes from hour to hour.

mkvextract takes 0.62 and 0.72 s for the two MKV files when they are in memory.

### Adding a track to 5.05 GB

| | until the program ends | until it is on the disk | processor time | memory |
|---|---|---|---|---|
| `bbsubs add -o` | 4.06 (2.56 to 7.09) | 4.69 (3.25 to 9.25) | 4.03 s | 13 MB |
| ffmpeg `-c copy -c:s mov_text` | 5.23 (3.57 to 11.38) | 5.45 (3.96 to 11.94) | 4.54 s | 87 MB |
| the same with `-probesize 32` | 6.31 (3.71 to 10.28) | 6.64 (4.12 to 10.87) | 5.79 s | 86 MB |
| `bbsubs add --in-place`, headers behind | 0.036 (0.025 to 0.047) | the same | | |
| `bbsubs add --in-place`, headers in front | 0.102 (0.067 to 0.118) | the same | | |

A new file takes 0.78 of ffmpeg's time, 0.86 until it is on the disk. The ranges are wide and overlap, for both programs. Copying 5 GB is nearly all of it, and the speed of the disk sets the pace. In place nothing is copied; ffmpeg has no such way. MP4Box needs 4.9 s (two runs).

**Ways of ffmpeg that were tried** (`ways` in `libs/subs/results/bench.json`): for taking out, with and without `-c copy`, `-probesize 32`, `-discard:v all -discard:a all`, `-vn -an`, `-fflags nobuffer` and one thread; for adding, `-probesize 32`, `-flush_packets 0`, `-max_interleave_delta 0`, a longer queue, and fragments. They lie close together. **Who stays with ffmpeg** loses little with the plain command for MKV; from MP4 it is quick anyway, 0.1 s.

## Correctness

335 files were compared, 230 while the program was written and 105 with another seed that were run only when nothing was wrong in these; they had no fault at the first run. 43 are real ones, the translations of the films *Sintel* and *Tears of Steel* in 33 languages; 86 are the same titles turned into WebVTT and ASS with styles and settings; 42 are the test files of web-platform-tests for WebVTT; the rest is made, with overlapping titles, odd stamps, line ends, gaps, tags, times over 100 hours, characters above U+FFFF. Each went through 14 tests (`libs/subs/tools/compare.py`): conversion to the other formats against ffmpeg; mkvmerge's and ffmpeg's MKV read by `bbsubs` and by mkvextract and ffmpeg; `bbsubs add` read by ffmpeg, MP4Box and `bbsubs`; the same in place, with a checksum of picture and sound; `tx3g` and `wvtt` tracks by ffmpeg and MP4Box read by `bbsubs`; `bbmkv` read by ffmpeg. Compared are begin and end (1 ms, 10 ms for ASS), every letter with bold, italic, underline and colour, and language, name, default and forced.

| Test | Equal | Explained | Wrong |
|---|---|---|---|
| converted to SRT, against ffmpeg | 169 | 45 | 0 |
| converted to WebVTT, against ffmpeg | 201 | 6 | 0 |
| converted to ASS, against ffmpeg | 186 | 64 | 0 |
| written and read again by `bbsubs` | 335 | 0 | 0 |
| track by mkvmerge, extracted, against mkvextract | 332 | 3 | 0 |
| track by ffmpeg in MKV, extracted, against ffmpeg | 334 | 1 | 0 |
| `tx3g` by ffmpeg, extracted, against ffmpeg | 333 | 2 | 0 |
| `tx3g` and `wvtt` by MP4Box, extracted, against ffmpeg and MP4Box | 323 | 12 | 0 |
| added as `tx3g`, read by ffmpeg | 335 | 0 | 0 |
| added as `tx3g`, read by MP4Box | 206 | 129 | 0 |
| added as `tx3g`, read by `bbsubs` | 335 | 0 | 0 |
| added in place: the same titles, picture and sound unchanged | 335 | 0 | 0 |
| added as `wvtt`, read by `bbsubs` and MP4Box | 335 | 0 | 0 |
| `bbmkv`, read by ffmpeg | 334 | 1 | 0 |
| together | 4,093 | 263 | 0 |

Where the programs differ, the difference was looked at and is counted as "explained". The test checks the reason where it can, for example that nothing but characters above U+FFFF is missing; where the other program gives nothing to compare with, it cannot.

| What | Files | Why ours is right |
|---|---|---|
| `wpt_*.vtt` | 42 | odd WebVTT that ffmpeg reads in its own way; judged by a browser instead, see below |
| MP4Box writing SRT | 129 | drops characters above U+FFFF (emoji), and breaks off at a text of 15,000 bytes |
| MP4Box and WebVTT | 10 | does not read a file, or makes a track that it cannot write out again |
| last title of a track by MP4Box | 2 | ffmpeg gives it no length; `bbsubs` gives the one of the source |
| mkvextract and WebVTT | 2 | does not write the track |
| `\{x\}` in ASS | 1 | ffmpeg leaves the backslashes in the text of other formats |
| titles that hold lines of times | 1 | cannot be carried by the SRT in which the comparison is made |
| ASS after 9:59:59.99 | 16 | ffmpeg writes every later time as 9:59:59.99, so the titles are gone |
| text on the line of the times | 2 | ffmpeg loses it |
| WebVTT with `STYLE` or `REGION` | 1 | ffmpeg finds no titles |
| `{x}` in SRT | 1 | ffmpeg writes it to ASS as it is, where players hide it; `bbsubs` writes `\{x\}` |
| lines of more than 4,000 letters | 1 | ffmpeg breaks them |
| `<b>a <i>b</b> c</i>` | 1 | ffmpeg closes both tags at the first; `bbsubs` only the named one, as HTML does |
| ASS with another order of fields | 1 | ffmpeg does not read it; mkvextract writes a header that does not fit its lines |
| lengths over 71 minutes, WebVTT that ends before it begins | 2 | ffmpeg cannot write them to MP4 |

Four differences were taken out of the comparison by giving ffmpeg an equal text, because it reads these forms in another way: `\i0` and `\r` in lines whose style is italic, bold or coloured (it does not see the style); `\n`, which is a blank unless `WrapStyle` is 2; `<i.class>`, whose class makes it drop the tag; UTF-16 with characters above U+FFFF, which it cannot decode. Colours of WebVTT classes (`<c.yellow>`) are not compared, because ffmpeg drops them. A block of Matroska without a length is shown until the next one (RFC 9559, "BlockDuration"); ffmpeg gives such titles no length.

**WebVTT against a browser.** Chrome loaded all 128 WebVTT files, 3,468 titles, as they are and as `bbsubs` writes them again (`libs/subs/tools/webvtt.py`). Times, identifiers, all settings and the text are the same, and so are the letters and their looks after the tags are read. One reading differs on purpose: a line of blanks directly behind the header is no identifier in the parsing rules (6.1); Chrome takes it for one (2 files).

**mpv.** From 7 of the files a track was added to a film without sound, and mpv played it 20 times as fast with a script that reports each title (`libs/subs/tools/mpv.py`): 276 titles, none with another text, begin or end. 7 titles shorter than 200 ms went by unseen at that speed.

**Pictures.** `.sup` files are the same bytes as mkvextract's, also from packets compressed with zlib; `.sub` files too. The `.idx` differs in the letters for an unknown language. ffmpeg shows the same pictures from the copied files as from the MKV. From MP4 the packets and times are the same; the colours of the palette can be off by one step, because MP4 stores them as YCbCr.

**Threads.** The output is the same bytes on 1, 2 and 4 processors: `extract` from 5 MKV files, two of them of 5 GB, `add` to 4 MP4 files, and `bbmkv` with the 3 small MKV files (`libs/subs/tools/threads.sh`).

**Sudden stops.** `add --in-place` was killed 250 times at random moments (`libs/subs/tools/kill.py`): the film was 96 times the old one, 119 times the new one, and 35 times became the new one when the command ran again. After each stop other subtitles were added, and exactly these came out. Picture and sound were always the same.

**Damaged input.** One hour with the final code on four processors (`libs/subs/tools/fuzz_hour.sh`, `libs/subs/results/fuzz`): three programs damaged 24 small films and files in memory and ran whole command lines on them, 129,420,000 inputs; a fourth worker started the real `bbsubs` for 664,495 inputs, 1.9 million times. No crash, no hang; the slowest input took 0.04 s in memory and 0.05 s as a program, which never took more than 14 MB. The programs also check that a film that was written can be read to its last packet, that the last track is the one that was added last, that text that was written can be read again, and that Matroska gives the same titles wherever the reading is cut. `bbmkv` got 33 million damaged files in 200 seconds, also with text tracks. After the hour main was merged, which brought Vorbis into `libs/mkv/`; with that code 3.8 million more inputs, the 105 files and the tests of all packages were run again, without a fault. The timings are from before that merge.

`libs/subs/tools/hostile.py` makes 44 files that ask for much time or memory, such as 20 MB of `<`, 100,000 titles at the same time, 700,000 blocks, 15 MB packed in 15 KB: 138 commands, slowest 1.2 s, at most 351 MB.

## How it works

**Matroska.** Between two subtitles lie thousands of packets of picture and sound. ffmpeg and mkvextract read them all; `bbsubs` reads only the few bytes at the head of each block and jumps to the next. That work starts at up to 64 clusters at once, which the index of the file names. Nothing depends on that index being right: a stretch counts only if the one before it ends exactly where it begins, otherwise the reading goes on from there in one piece. So the result is the same for any number of threads and for a wrong index, and damaged places are passed over as in `bbmkv`. For a cold file the system is asked for 4 MiB in advance, because a disk gives a long stretch as fast as many small places in it.

**MP4.** The headers name every sample, so only the text itself is read.

**Adding.** Every byte of the other tracks and of their headers stays, except the places of packets where these move. If the headers are behind the media data, new text and new headers take their place and nothing moves. If they are in front, they grow there and the rest is copied on up to four threads, or shared where the file system can do that (XFS, Btrfs). A file in fragments or one that was cut off gets new tables, as with `bbmp4 pack`.

**Adding in place.** New text and new headers are written behind the end of the film. When they are on the disk, one write of four bytes turns the old headers into unused space. Stopped before that, the film is the old one with some bytes behind it that players pass over; stopped after it, the film is the new one. If the headers were in front, `bbmp4`'s `pack --in-place` moves the new ones there; if it cannot, a message says so. Should this last step be stopped, players may not read the film until the same command is run again, which completes it and adds nothing twice.

**tx3g** (3GPP TS 26.245) has one sample at a time and no overlapping. Titles that overlap are therefore cut at each change and shown below each other, so that every moment shows what the source shows. Bold, italic, underlined and coloured letters are kept. The track covers the lower part of the picture with letters of a twentieth of its height. **wvtt** (ISO/IEC 14496-30) keeps overlaps, places, settings and identifiers, but ffmpeg and the players built on it do not read it.

**Marks.** The language goes into the media header in three letters (ISO 639-2/T: `deu`, not `ger`) and, if it says more, such as `pt-BR`, into an `elng` box. The name goes into the handler, which ffmpeg and mpv show, and into a `name` box. Default is the "enabled" mark of the track. Forced is written in both ways that exist: the bits of Apple's `tx3g`, and a `kind` box with the role of DASH, which ffmpeg reads.

**Time zero.** The titles of an extracted file count from the first picture or sound of the film, as players and `bbmkv` count. If a Matroska file begins later than zero, a message says by how much. mkvextract gives the times on the clock of the file instead.

**Character sets.** In this order: a byte order mark; what the user says; UTF-16 by its zeros; UTF-8 if every byte fits; Windows-1252 if there are bytes from 0x80 to 0x9F, else Latin-1. Text that would make no sense as Windows-1252 is refused, such as Russian or Chinese in old sets.

## What is refused or lost

- **Refused:** Cyrillic, Greek, Chinese and other old character sets (convert them first with `iconv`); tracks with encryption; tracks whose titles are in another file; more than 500,000 titles or 64 MiB of text in a track; more than 65,535 bytes at one time in `tx3g`; SSA as output, except from SSA.
- **Listed, not read:** TTML (`stpp`), CEA-608 and 708, DVB and ARIB subtitles, HDMV text, chapters. PGS and VobSub are copied, not turned into text.
- **Lost with a message:** what the target cannot hold: places, fonts, sizes, colours that WebVTT has no class for, effects, drawings, karaoke times, speakers, identifiers, comments, style sheets, attached fonts.
- Nine places on the screen are kept between SRT, WebVTT and ASS (`{\an8}`, `line:0`). Exact places (`\pos`, `line:85%`) become the nearest of nine or none.
- In `tx3g` tracks of others the place of the text is not read, because encoders use its fields differently.
- Adding to Matroska is not there.

## Not known

- How Apple's players show the new tracks. The headers follow what QuickTime files have, but no Mac was at hand. mpv reports the right titles; nobody has looked at the picture.
- Real films from discs. The PGS and VobSub tracks were made here with ffmpeg and a script; MP4 with VobSub was made with MP4Box.
- Files in Windows-1250 or 1257 (Hungarian, Polish, Latvian) cannot be told from Windows-1252 without knowing the language: 3 of the 43 real files are read with wrong letters. The message says that it is a guess.
- `wvtt` in players; only MP4Box read it.
- Disks that turn. The cold numbers are from one virtual disk that gives 1.2 GB/s to one reader and 3 GB/s to four.
- QuickTime's older `text` tracks were not tested with real files.

## Faults found

**In Blood itself:** none. One limit was met: a closure that is handed over cannot fail with a named error, so the function that lays out samples gets a yes or no instead.

**In this code, found by its tests and by reading it again, and repaired:**
- A hang: in a file without an index, a cluster behind the end of the segment was taken as a place to start and never reached.
- `add --in-place` on a film with a second set of headers. A run that is stopped before its last step leaves such a set behind; the next run would have brought it to the front, with the titles of the stopped run. Such headers are cleared first now.
- `extract --all` put the language of the track into the name of the file. A film can have any text there, also a way into another folder. Only letters, digits and hyphens are taken now.
- Films in which one track is damaged, whose first bytes are damaged, or whose tracks use the highest number were refused as a whole.

## Method and commands

**Timing.** `libs/subs/tools/bench.py`; raw numbers in `libs/subs/results/bench.json`. Median of ten runs after one to warm up; the programs take turns and the one that starts changes; nothing else runs; the old output is removed and written data flushed before each run. "Warm": the whole input is in memory, checked with `fincore`. "Cold": all memory for files is emptied before each run. Processor time is the sum over all threads, memory the most of any run. The films are made by `libs/subs/tools/make_big.sh` from ffmpeg's own generators.

```
blood build subs.cli.main --release -o bbsubs
blood build mkv.cli.main --release -o bbmkv
blood test libs/subs --release ; blood test libs/subs/film --release ; blood test libs/subs/cli ; blood test libs/mkv --release ; blood test libs/mp4 ; blood test libs/titles --release
python3 libs/subs/tools/material.py set ; python3 libs/subs/tools/material.py fresh 11
python3 libs/subs/tools/compare.py ./bbsubs ./bbmkv set film.mp4 compare.json
python3 libs/subs/tools/webvtt.py ./bbsubs set browser.json
libs/subs/tools/make_big.sh big ; for k in ways ways-add warm add in-place cold ; do python3 libs/subs/tools/bench.py ./bbsubs big bench.json $k ; done
blood build subs.cli.fuzz.main --release -o fuzz ; libs/subs/tools/make_seeds.sh seeds set ; libs/subs/tools/fuzz_hour.sh ./bbsubs ./fuzz seeds out
python3 libs/subs/tools/hostile.py ./bbsubs film.mp4 hostile.json ; python3 libs/subs/tools/kill.py ./bbsubs film.mp4 a.srt 250
```

**Sources.** Written from: WebVTT (W3C, <https://www.w3.org/TR/webvtt1/>); 3GPP TS 26.245 V17.0.0 (free at ETSI; it may be read and not be changed); RFC 8794 and RFC 9559; "Matroska Media Container Codec Specifications", `subtitles.md` (IETF working group cellar); "WebM Container Guidelines"; ISO/IEC 14496-12, 14496-30 and 13818-1 as far as known from public descriptions; QuickTime File Format. SRT, ASS, PGS and VobSub have no free standard: their forms come from public descriptions and from comparing outputs. No source code of other programs was read.

**Material.** Subtitles of *Sintel* and *Tears of Steel*, (CC) Blender Foundation, CC BY 3.0 (<https://download.blender.org/durian/subs/>, <https://download.blender.org/demo/movies/ToS/subtitles/>); web-platform-tests, 3-Clause BSD Licence (<https://github.com/web-platform-tests/wpt>); everything else is generated. Programs for comparison, from Ubuntu's archive: ffmpeg (GPL build), mkvtoolnix (GPL 2), GPAC (LGPL 2.1), mpv (GPL 2); Google Chrome was already on the machine. Nothing of this is in the repository.
