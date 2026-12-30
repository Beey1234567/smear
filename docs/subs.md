# Subtitles in files and films in Blood: `bbsubs`

## Usage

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

## Limitations

- **Refused:** Cyrillic, Greek, Chinese and other old character sets (convert them first with `iconv`); tracks with encryption; tracks whose titles are in another file; more than 500,000 titles or 64 MiB of text in a track; more than 65,535 bytes at one time in `tx3g`; SSA as output, except from SSA.
- **Listed, not read:** TTML (`stpp`), CEA-608 and 708, DVB and ARIB subtitles, HDMV text, chapters. PGS and VobSub are copied, not turned into text.
- **Lost with a message:** what the target cannot hold: places, fonts, sizes, colours that WebVTT has no class for, effects, drawings, karaoke times, speakers, identifiers, comments, style sheets, attached fonts.
- Nine places on the screen are kept between SRT, WebVTT and ASS (`{\an8}`, `line:0`). Exact places (`\pos`, `line:85%`) become the nearest of nine or none.
- In `tx3g` tracks of others the place of the text is not read, because encoders use its fields differently.
- Adding to Matroska is not there.
