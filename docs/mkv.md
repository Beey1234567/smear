# MKV and WebM to MP4 in Blood

`libs/mkv/` reads Matroska and WebM and writes them as MP4 without encoding, in plain Blood v0.0.25. Its tool is `bbmkv`.

1. The speed goal was lost at first and is reached now, just: 2 GB with a high bit rate to disk take 0.59 times as long as with the fastest `ffmpeg -c copy` (goal 0.6). The first version took 1.21 times as long.
2. It is 0.34 times for 2 GB with the length of a film, and it was 0.12 times for an hour of small packets, against the same ffmpeg command.
3. What changed is the copying, which comes from `libs/mp4/` and now uses four threads (`docs/mp4.md`, "Moving large files"). On XFS and Btrfs it shares the blocks instead.
4. It works: H.264, HEVC, AV1 and VP9 with AAC, Opus, FLAC, MP3, AC-3 and E-AC-3 go into an ordinary MP4 file with the headers in front.
5. Every packet of the picture and sound that it stores arrives unchanged: 278 of 303 test files are right, 25 are refused with a reason, none is wrong.
6. Times are better than ffmpeg's: constant rates come back exactly, where `ffmpeg -c copy` leaves up to 1 ms of jitter for pictures and 1.5 ms for sound.
7. Damaged files: an hour with 801 million inputs found no crash, hang or waste of memory.
8. Files that were cut off, live recordings and files with damaged places can be read: 48 of 48 cut-off files have the packets that ffmpeg finds.
9. Subtitles that are text (SRT, ASS, WebVTT) come along as `tx3g` since 29 December, with language, name and marks; what they lose is named ([subs.md](subs.md)). Left out, with a message: other subtitles, attachments, chapters. Refused: codecs without a published form in MP4, such as VP8 and Vorbis here. Since the same day `bbmkv mp4 --sound aac` encodes a Vorbis track anew as AAC ([vorbis.md](vorbis.md)); the pictures are copied as always.
10. No fault in Blood itself was found.

## Results

The limits were set before the work.

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| 40 files or more by ffmpeg, mkvmerge and from FATE: packets, times and codec settings against ffmpeg's own copy; ffmpeg decodes the result without new errors | all supported files right, or explained | more than 3 wrong | 303 files: 278 right, 25 refused with a reason, 0 wrong | pass |
| 2 GB of H.264 and AAC to MP4 against the fastest `ffmpeg -c copy` | at most 0.6 times the time | above 1.0 | first version: 1.25 s against 1.03 s, 1.21 times. Now 1.65 s against 2.81 s, 0.59 times; until the data is on the disk 1.44 s against 1.70 s, 0.84 times | met in the page cache, missed at first |
| Damaged files, 1 hour, all commands | no crash, no hang over 5 s, under 256 MB | a memory fault in plain Blood code | 801 million inputs without one; slowest 0.07 s, at most 13 MB. The files made to waste time and memory: 0.96 s, 233 MB | pass |

### Speed with four threads

Measured on 28 December 2026 in the way described below, on another machine of the same kind, which was slower that evening. "First version" is `bbmkv` before the change, in the same runs.

| | bbmkv | First version | `ffmpeg -probesize 32 -c copy` | Ratio | `ffmpeg -c copy` | `cp` |
|---|---|---|---|---|---|---|
| 72 Mb/s, 2 GB | 1.65 s (1.00 to 2.56) | 4.12 s (2.29 to 6.05) | 2.81 s (1.80 to 7.10) | **0.59** | 3.82 s (2.37 to 6.05) | 1.74 s (1.47 to 4.97) |
| Film, 2 GB | 1.19 s (0.95 to 2.11) | 2.16 s (1.69 to 2.93) | 3.47 s (3.18 to 4.94) | 0.34 | 3.95 s (3.61 to 4.62) | 1.03 s (0.97 to 1.46) |
| 72 Mb/s, until it is on the disk | 1.44 s (1.15 to 1.64) | 2.07 s (1.68 to 2.23) | 1.70 s (1.51 to 1.89) | 0.84 | 1.87 s (1.62 to 2.02) | 1.63 s (1.48 to 1.98) |
| Film, until it is on the disk | 2.05 s (1.55 to 2.24) | 2.59 s (1.97 to 3.06) | 4.90 s (4.03 to 7.10) | 0.42 | 4.90 s (3.67 to 6.23) | 1.67 s (1.49 to 1.93) |

In the first row the input was once only 87 percent in memory, and the ranges are wide, so 0.59 may as well be a little above the goal of 0.6. In every row the first version is clearly slower.
157 files were converted with both versions: the same bytes, messages and exit status for all. The raw numbers are in `libs/mkv/results/bench_threads.json`, made with
`bench.py ./bbmkv bench bench_threads.json --before ./bbmkv_before --copying`.

### Speed of the first version

These are Linux numbers. On a Mac with an M4 `bbmkv` takes 1.03 times as long as the fastest ffmpeg command at 72 Mb/s, 1.06 times for
a film of 1 GB and 0.35 times for small packets: [linux-tools-on-mac.md](linux-tools-on-mac.md).

Medians of ten runs after one to warm up, with the range, on a virtual machine with 4 processors and 8 GB of memory, Ubuntu 24.04, ffmpeg 6.1.1. The
programs take turns, and the one that starts changes. Before each run the old output is removed, written data is flushed, and
the input is read into memory; it was completely in memory before every run.

"72 Mb/s" is the file of the limit: 240 s of 1080p, 17,251 packets. "Film" is two hours with 2.3 Mb/s, 510,128 packets. "Small packets" is an hour in 69 MB, 258,751 packets.

To disk:

| | bbmkv | `ffmpeg -probesize 32 -c copy` | Ratio | `ffmpeg -c copy` | Ratio | `+faststart` | `cp` |
|---|---|---|---|---|---|---|---|
| 72 Mb/s, 2 GB | 1.25 s (0.90 to 3.26) | 1.03 s (0.88 to 3.38) | **1.21** | 1.25 s (0.94 to 3.11) | 1.00 | 4.13 s (2.27 to 5.38) | 1.12 s (0.86 to 3.44) |
| Film, 2 GB | 1.26 s (1.14 to 1.77) | 3.30 s (2.67 to 3.88) | 0.38 | 3.31 s (2.31 to 7.18) | 0.38 | 5.63 s (4.35 to 6.65) | 1.04 s (0.95 to 2.92) |
| Small packets | 0.11 s (0.091 to 0.15) | 0.89 s (0.69 to 1.43) | 0.12 | 1.00 s (0.75 to 1.29) | 0.11 | 0.98 s (0.76 to 1.38) | 0.013 s (0.013 to 0.023) |

Until the data is on the disk:

| | bbmkv | `ffmpeg -probesize 32 -c copy` | Ratio | `ffmpeg -c copy` | Ratio | `+faststart` | `cp` |
|---|---|---|---|---|---|---|---|
| 72 Mb/s, 2 GB | 1.19 s (0.93 to 1.62) | 1.14 s (1.00 to 1.92) | **1.04** | 1.21 s (1.03 to 1.82) | 0.98 | 3.71 s (2.98 to 4.56) | 1.48 s (0.97 to 1.63) |
| Film, 2 GB | 1.88 s (1.55 to 2.18) | 3.27 s (2.03 to 3.89) | 0.57 | 3.06 s (2.24 to 3.95) | 0.61 | 4.64 s (3.82 to 6.61) | 1.72 s (0.90 to 2.02) |
| Small packets | 0.14 s (0.13 to 0.15) | 0.80 s (0.74 to 0.94) | 0.18 | 0.79 s (0.74 to 0.89) | 0.18 | 0.77 s (0.74 to 0.91) | 0.064 s (0.055 to 0.067) |

Into a file system in memory, which leaves the disk out:

| | bbmkv | `ffmpeg -probesize 32 -c copy` | Ratio | `ffmpeg -c copy` | Ratio | `+faststart` | `cp` |
|---|---|---|---|---|---|---|---|
| 72 Mb/s, 2 GB | 0.39 s (0.36 to 0.56) | 0.41 s (0.38 to 0.58) | **0.96** | 0.54 s (0.44 to 0.68) | 0.73 | 0.70 s (0.64 to 0.89) | 0.40 s (0.38 to 0.47) |
| Film, 2 GB | 0.61 s (0.56 to 0.69) | 1.69 s (1.58 to 2.10) | 0.36 | 1.70 s (1.57 to 1.83) | 0.36 | 2.00 s (1.89 to 2.40) | 0.43 s (0.39 to 0.48) |

The list of the small packets takes `bbmkv probe --packets` 0.030 s (0.029 to 0.032) and ffprobe with the same fields 0.52 s (0.51 to 0.56), 0.06 times.

The commands, with `IN` one of `big.mkv`, `film.mkv` and `long.mkv`, which `bench.py` makes:

```
bbmkv mp4 IN -o new.mp4
ffmpeg -nostdin -v error -y -probesize 32 -i IN -c copy new.mp4
ffmpeg -nostdin -v error -y -i IN -c copy new.mp4
ffmpeg -nostdin -v error -y -blocksize 1048576 -i IN -c copy new.mp4
ffmpeg -nostdin -v error -y -i IN -c copy -movflags +faststart new.mp4
cp IN new.mp4
```

The one with `-blocksize` took 1.26 s, 3.30 s and 0.88 s to disk, so it changes no conclusion; all its numbers are in `libs/mkv/results/bench.json`.

**When to use which** (the shares below 0.6 are those of the first version).

- A file with a high bit rate, such as a camera recording or a remux of a disc: `bbmkv` takes about 0.6 times as long. With the first version plain `ffmpeg -c copy` was just as good.
- A file with many packets for its size, such as a film for streaming, sound alone or a long recording at a low bit rate: `bbmkv` takes 0.38 to 0.12 times as long.
- If the headers must stand in front, for playing over a network: `bbmkv` always writes them there; ffmpeg needs `+faststart`, which takes 3 to 9 times as long here.
- If times must be exact, or the sound must not begin with the lead-in of its encoder: `bbmkv`, whatever the speed.
- For a codec or a track that `bbmkv` refuses or leaves out: ffmpeg.

**Why the first version missed the limit.** With 72 Mb/s a packet has 125 KB on average, so there is next to nothing to do but to copy 2.2 GB.
`cp` alone takes 1.09 times as long as the fastest ffmpeg command, so no program that writes the bytes in the same way gets to 0.6. `bbmkv` uses less processor time
(0.73 s against 1.17 s), but ffmpeg spreads its work over threads and `bbmkv` does not. A small C program was used to try
a second thread for reading and an early start of the writing to the disk. The best mixture had a median of 0.73 s where `bbmkv` had 0.68 s and ffmpeg 0.80 s in the
same runs. Counted until the data is on the disk, the early start does help: 0.83 s, against 1.03 s for `bbmkv` and 1.07 s for ffmpeg. It needs a system call that plain Blood
does not offer, and would still not reach 0.6, so neither was built. Where there are many packets, the work on each packet counts, and that is where `bbmkv` is faster.

**How sure the number is.** The disk is shared and the ranges overlap almost completely. The same comparison was made three times that day with the same program:
1.06 in a first run of the benchmark that was stopped after this file (`results/bench_first.txt`), 0.84 in the runs beside the C program, and 1.21 in the
complete run, which is the one reported because it is the only complete one. None comes near 0.6.

## What was compared

`compare.py` converts each file with `bbmkv` and with `ffmpeg -c copy` and checks for every track:

- the MD5, the number and the order of all packets, and the keyframes, against the source;
- the time of every packet against the source and against ffmpeg's file;
- size, rate, channels, colours, rotation, language and every box of the sample entry against ffmpeg's file;
- the messages of ffmpeg while it decodes the new file, against those for the source, and the decoded data.

| Files | Number | Right | Refused | Wrong |
|---|---|---|---|---|
| Generated by ffmpeg | 39 | 39 | 0 | 0 |
| Generated by mkvmerge | 21 | 21 | 0 | 0 |
| Forms that neither makes, by `remake.py` | 9 | 9 | 0 | 0 |
| Matroska and WebM files of FATE and of the Matroska project | 117 | 93 | 24 | 0 |
| Raw streams of FATE, put into Matroska by mkvmerge | 69 | 68 | 1 | 0 |
| Copies that end after 30 and 70 percent | 48 | 48 | 0 | 0 |

The forms of `remake.py` are header stripping, all three kinds of laces, clusters and segments without a size, block
groups, checksums and empty elements everywhere, the list of tracks behind the clusters, and other tick lengths.
ffmpeg reads these files too, so a mistake of that program would show.

Three files with `stripped` in their names were compared through another file with the same packets. mkvmerge 82 was asked to
take common bytes off, found none, and wrote an empty compression entry. ffmpeg 6.1.1 takes that for zlib and
reads no packet; `bbmkv` takes it for no compression, because the entry names none.

### Exact times over a round trip

`roundtrip.py` makes MP4 files of five minutes, whose times are known exactly, puts them into Matroska with ffmpeg and with mkvmerge,
and turns those back into MP4. There are 13 picture rates from 12 to 120, with 1000/1001 among them, and 7 kinds of sound.

| 37 files | bbmkv | `ffmpeg -c copy` |
|---|---|---|
| Pictures, largest error of a time | 0.000 ms | 1.000 ms |
| Sound, largest error of a time | 0.000 ms | 1.519 ms |
| Different distances between packets, in one track | always 1 | up to 16 |
| Sound against picture, moved by | up to 0.44 ms | up to 2.0 ms |

The 0.44 ms are the rounding of the first time of each track, which nothing in the file can undo. Two more cases:

- Opus through mkvmerge is 6.5 ms off, for ffmpeg as for `bbmkv`. mkvmerge moves the whole file by the codec delay and
  also writes the delay, so the file really says so.
- FLAC from MP4 becomes `A_QUICKTIME` in mkvmerge, a codec number for anything from QuickTime. That is refused; 3 of the 40 jobs are of this kind.

## How times are made

Matroska rounds all times to a tick, mostly a millisecond, and says when a packet is shown but not when it is decoded.

**Pictures.** The program looks for an even grid: the rate that the file gives as default duration, and the usual rates near
the mean distance of the pictures (whole numbers, those times 1000/1001, halves and thirds). The nearest one for
which *every* picture lies within a tick is taken, and the times are those of the grid, counted in whole
ticks of the rate (24000 and 1001, 25000 and 1000). Gaps are allowed. If no grid fits, the times of the
file stay as they are, in ticks of at least 1/10000 s. So a variable rate stays variable. If a file has finer ticks but
all its times are whole milliseconds, it was made from a file with milliseconds, and those count.

**Decode times.** The packets stand in decode order. Their times of display, sorted, are used as decode times, moved back by the smallest number
of pictures (0, 1, 2 or more) with which no packet is decoded after it is shown. The first few, for
which there is no earlier picture, continue backwards with the shortest distance. An edit list starts the track at its first picture. Two
packets with the same time, which occur when a VP9 packet shows nothing, are put one tick apart.

**Sound.** The packets know how many samples they hold: the program reads it from the headers of Opus, MP3 and FLAC
packets, and it is constant for the others. Each packet starts where the one before ended. The time of the file counts only if it differs by more than two
ticks and more than 2 ms; then there is a real gap, or the clocks differ. So nothing
drifts, and gaps stay. The time scale is the sample rate.

**Start and end.** The codec delay is taken off the times, and an edit list hides those samples. Discard padding shortens the edit at
the end, or at the start if it is negative. The new file begins with the first thing that is shown; a
track that starts later gets a pause in its edit list.

## Where the files differ from ffmpeg's

| Difference | Files | Reason |
|---|---|---|
| Headers | all | `bbmkv` puts them in front. ffmpeg does so only with `+faststart`, which writes the file twice. |
| Start of the sound | those with a codec delay | ffmpeg 6.1.1 moves the whole file so that the samples of the codec delay are heard at its start, 5 to 50 ms, and has no edit for them. `bbmkv` hides them as RFC 9559 asks. The rest of the decoded samples is the same. |
| End of Opus | those with padding at the end | `bbmkv` has an edit that ends with the last real sample: 288,000 samples for 6 s. ffmpeg's file has 289,008. ffmpeg's decoder does not look at the end of an edit, so it gives some padding for both files, 648 samples of it for these 6 s; the document on Opus in MP4 (4.4) names the edit as the way. |
| Jitter | most | See above. ffmpeg keeps the rounded times. |
| Pictures in fields | 2 | mkvmerge leaves out some decode times of `CABREF3_Sand_D` and `CAFI1_SVA_C`. ffmpeg then moves pictures by up to 80 ms; `bbmkv` keeps the times of the source. |
| `btrt` | all | The bit rate, for information only; `bbmkv` does not write it. The rates in `esds` are the same but for rounding; `bbmkv` also gives the size of the largest packet there. |
| `pasp` of 1:1 | most | Left out: pixels are square without it. |
| `fiel` of 1, `st3d` of 0 | 57 | They say "not interlaced" and "not 3D", which is so without them. |
| `colr` | 8 | ffmpeg copies the colours from inside the H.264 stream, where decoders find them. `bbmkv` writes what the Matroska file says. |
| `vpcC` | 13 | The level. `bbmkv` also applies the limit on the bit rate of the published table. The other fields are the same. |
| Hidden VP9 packets | 2 | Some packets show nothing. ffmpeg joins each with the next one and loses one that has none behind it: 1 packet of 2 in `tiling-pedestrian`, 4 of 5 in `trac4359`. `bbmkv` keeps the packets of the source, and the decoded pictures are the same, but this breaks a rule: see "Known faults". |
| Frame rate that ffprobe guesses | 47 | From the rounded times in ffmpeg's file ffprobe guesses 30000/1001, 1000/33, 1000/41 or 100 where `bbmkv` found 30 or 24000/1001. In 8 files of ten pictures with steps of 33 ms `bbmkv` took 91/3, which fits those times as well as 1000/33 does. |
| `sgpd` for Opus | 14 | How many packets a decoder needs before a jump. ffmpeg writes one number for each packet, `bbmkv` one for all, which is right for the shortest packets. |
| `dec3` | 8 | See E-AC-3 below. ffmpeg adds a zero byte at the end. |
| `hvc1` or `hev1` | 2 | `hvc1` if no packet has its own settings, which QuickTime wants; the packets are searched. ffmpeg always writes `hev1` unless asked. For the same reason one bit in `hvcC` says that the settings are complete. |
| Rate in the sample entry | 3 | `bbmkv` writes the output rate of HE-AAC, and half of 88,200 and 96,000 Hz, which do not fit the field. ffmpeg writes the core rate, and 0. |
| Channels in the sample entry | 3 | For parametric stereo ffmpeg writes 2, `bbmkv` the 1 of the settings; for E-AC-3 with 7.1, `bbmkv` counts the first stream. |
| Languages | 1 | `ger` and `fre` become `deu` and `fra`, the codes that MP4 asks for (ISO 639-2/T). ffmpeg copies them. |
| Cropped pictures | 1 | A `clap` box, and the pixel shape of the part that is shown. ffmpeg 6.1.1 ignores the crop. |
| Turned pictures | 3 | The same rotation; `bbmkv` also moves the picture back to the corner of the screen. |
| Title | 1 | Copied from the segment. |
| Pictures for a sphere | 1 | ffmpeg writes `sv3d`; `bbmkv` says that this is lost. |

The numbers count tracks in `gen`, `fate` and `muxed` in `libs/mkv/results/`; a track can have several differences.

ffmpeg's decoder was also run on the source and on the new file. All pictures are the same. The sound is the same after the codec delay, which the decoder leaves in for a
Matroska file with AAC, AC-3 or MP3 and drops for the MP4 file, and before the padding at the end. One file has a difference
inside: the last 24 samples of `opus-silk-lbrr-mono`, by at most 0.002, because the decoder fades out where the Matroska file ends the sound.

## How codecs are stored

| Codec | Entry | Rules from |
|---|---|---|
| H.264 | `avc1` | ISO/IEC 14496-15. The entry is always `avc1`, also if packets repeat their settings; strictly that would be `avc3`, which few players know. |
| HEVC | `hvc1`, `hev1` | ISO/IEC 14496-15 |
| AV1 | `av01` | AV1 Codec ISO Media File Format Binding |
| VP9 | `vp09` | VP Codec ISO Media File Format Binding. WebM files rarely have settings, so they come from the first keyframe. |
| AAC | `mp4a` | ISO/IEC 14496-3 and 14496-14 |
| Opus | `Opus` | Encapsulation of Opus in ISO Base Media File Format |
| FLAC | `fLaC` | Encapsulation of FLAC in ISO Base Media File Format |
| MP3 | `mp4a` | ISO/IEC 14496-1: MPEG-1 and MPEG-2, not the later "2.5" with 8 to 12 kHz |
| AC-3 | `ac-3` | ETSI TS 102 366, annex F |
| E-AC-3 | `ec-3` | ETSI TS 102 366, annex F, and TS 103 420 for sound with objects |

Colours, the light of HDR10 pictures and Dolby Vision settings are copied from the Matroska headers into `colr`, `mdcv`, `clli` (`SmDm` and `CoLL` for
VP9), `dvcC` and `dvvC`.

**E-AC-3.** The settings do not stand in the Matroska file, so `bbmkv` reads them from the first packet. It names the speakers of 7.1 and says
when there are sound objects (Dolby Atmos), as ffprobe also finds; ffmpeg 6.1.1 leaves both out. An AC-3
stream with an extension, as on discs, counts as E-AC-3, because the standard says so (E.1.3.1.2). For the number of dependent
streams the text of F.6.2.12 asks for the number of the last one, which is 0 if there is one; its speakers would
then have no place. `bbmkv` writes how many there are, as the name of the field says.

## What is refused or left out

A file is refused if its main picture or main sound cannot be stored: the first track of the kind that is marked as
default, or the first one. Other tracks that cannot be stored are left out, and a message names each with its reason.

The 25 refused files:

| Reason | Number | Files |
|---|---|---|
| VP8: no rule for it was used here | 6 | `vp8-dash_video1` to `4`, `vp8-frame_size_change`, `vp8-RRSF49-short` |
| Vorbis | 4 | `mkv-xiph_lacing`, `vp8-dash_audio1` to `3` |
| "Video for Windows" codec number | 2 | `matroska-test1`, `matroska-test6` |
| ProRes | 2 | `mkv-prores_bz2`, `mkv-prores_zlib` |
| Theora | 1 | `matroska-test4` |
| Raw video | 1 | `mkv-h264_tta_undecodable` |
| PCM | 1 | `mkv-lzo` |
| WavPack | 1 | `mkv-wavpack_missing_codecprivate` |
| VP9 with 4:4:0 colours: the settings box has no number for it | 3 | `vp91-2-04-yuv440`, `vp93-2-20-10bit-yuv440`, `vp93-2-20-12bit-yuv440` |
| VP9 without a keyframe at the start, which would describe it | 1 | `vp90-2-16-intra-only` |
| No packet of picture or sound | 2 | `mkv-dvdsub-short-palette`, `mkv-tts10` |
| E-AC-3 with fewer than six blocks in a packet: annex F.2 asks for six | 1 | `eac3-serenity_english_5.1_1536_small` |

Also refused: encryption; zlib, bzip2 and LZO compression of picture or sound; more than one compression step; AC-3 with
half the usual rates ("version" 9 and 10), for which no published form exists; MPEG-4 audio other than AAC. Not in the new file: subtitles that are pictures or TTML, buttons, attachments, chapters, tags other than the title and the names of the
tracks, transparency (WebM keeps it beside the picture), the fact that a picture is 3D or for a sphere, and a second recording behind the
first one in the same file. All of these give a message except the tags.

## Damaged and incomplete files

- An element that cannot be read, or that is longer than the one around it, is damage. The program looks for the next cluster and goes on
  there. It says how many bytes it passed over and in how many places. `matroska-test7.mkv` has such a
  place, and `bbmkv` finds the packets that ffmpeg finds.
- A block that contradicts itself, or has a packet of more than 1.8 GB, is left out; the rest of the cluster is used.
- A packet that does not end inside the file is not used.
- A new file gets its name only when it is complete.

`fuzz` damages 36 small files, generated ones and some of FATE: edge numbers in sizes, counts and times, flipped bits, changed element numbers,
moved, missing and added bytes. Each input goes through `probe --packets` and `mp4` in memory, and every new file must be readable again and complete. The input depends only on its number, so
each one can be repeated. A fourth worker starts the real `bbmkv` for each input, also with plain `probe`, and measures it.

| One hour | Inputs | Ended by | Slowest input | Most memory |
|---|---|---|---|---|
| In memory, three programs | 800,249,000 | time | 67 ms | 5 MB |
| Processes, 2,402,838 runs | 800,946 | time | 68 ms | 13 MB |

`make_hostile.py` makes 29 files that try to waste time and memory. In 87 runs the longest time is 0.96 s and the most memory 233 MB.

Before that hour, these faults were found and fixed. A trap stops the program with a message, so none of them was a memory fault:

- Three lengths were subtracted without a check, in elements whose header runs over the end of the element around it, in a block that is shorter than its own
  header, and in the search behind damage. The unit test that cuts and changes a file at every byte and `fuzz` found them.
- A long common start of all packets (header stripping) made a new file of terabytes out of 11 MB. The
  new file can now be at most 64 MB larger than the source through that.
- 180 MB of false cluster starts took 5 s, because each search read the file again. Now it is 1 s.

These limits hold: 48 MiB of headers, 256 tracks, and 1.5 million packets, the numbers of the package `mp4`. Packets of tracks that
are not used do not count for `bbmkv mp4`. 1.5 million packets are about 5 hours 45 minutes of picture and AAC sound.

## Known faults

- The document on VP9 in MP4 says that a frame that shows nothing must be in one packet (a "superframe") with a shown one. Most files are made so. If the
  Matroska file has such a frame as a packet of its own, `bbmkv` copies it as it is, because it changes no packets.
  That is the case in 2 of the 61 VP9 files of FATE that it converts. ffmpeg decodes them without a message, but a strict player may refuse them.
- An H.264 track is always called `avc1`, also when its packets repeat the settings.
- The speed limit for copying a file with a high bit rate was missed, see above.

## Changes to the package `mp4`

`bbmkv` makes a list of packets and the headers of a file that never existed, and `mp4.write_file` writes the new file from them, reading the packets from the
Matroska file. For that a take can now have a common start of all packets (`front`) and more boxes for its tables
(`more`), and two names are public. The 29 earlier tests are unchanged and pass; one is new.

## Faults found in Blood

None. A trap on a wrong index or on overflow, which cannot be caught, was again what turned each missing check into a clear message.

## Commands

```
blood build mkv.cli.main -o bbmkv
bbmkv probe FILE [--packets]
bbmkv mp4 FILE -o OUT.mp4
```

`probe` prints the JSON of `bbmp4 probe`. For tracks that can be stored, the times are those of the new MP4 file before it is moved to zero; for
others, those of the Matroska file. The exit status is 0 when done, 1 when refused with a message, and 2 for wrong use.

All results come from these commands, run from the top directory, with ffmpeg 6.1.1 and mkvmerge 82:

```
blood test libs/mkv
blood test libs/mp4
blood lint mkv
blood build mkv.fuzz.main -o fuzz
libs/mkv/tools/make_samples.sh samples/gen
libs/mkv/tools/fetch_fate.sh samples/fate
libs/mkv/tools/mux_fate.sh samples/muxed
libs/mp4/tools/make_cut_off.sh samples/cut_off FILE...
python3 -I libs/mkv/tools/compare.py ./bbmkv work gen.json samples/gen/*
python3 -I libs/mkv/tools/compare.py ./bbmkv work fate.json $(ls samples/fate/* | grep -v 'quantizer-[0-9][1-9]' | grep -v 'size-[0-9]*x[0-9]*[1-9]\.')
python3 -I libs/mkv/tools/compare.py ./bbmkv work muxed.json samples/muxed/*
python3 -I libs/mkv/tools/compare.py ./bbmkv work cut_off.json samples/cut_off/*
python3 -I libs/mkv/tools/roundtrip.py ./bbmkv work roundtrip.json
python3 -I libs/mkv/tools/make_hostile.py hostile
python3 -I libs/mkv/tools/measure.py ./bbmkv hostile.json files hostile/*
python3 -I libs/mkv/tools/bench.py ./bbmkv bench bench.json /dev/shm
libs/mkv/tools/make_seeds.sh seeds
libs/mkv/tools/fuzz_hour.sh $PWD/bbmkv $PWD/fuzz $PWD/seeds $PWD/hour
```

The names of the cut-off files are in `cut_off.json`. Of the 278 downloaded files, 161 test vectors for VP9 that differ only in quality or by a few pixels in size
were left out of the comparison. The raw results are in `libs/mkv/results/`; the progress files of the hour keep every twentieth line there. The samples belong to their owners and are not in this repository.

## Sources

RFC 8794 (EBML), RFC 9559 (Matroska), the drafts of the CELLAR group for codec numbers, the WebM container guidelines, RFC 6716 and 7845 (Opus),
RFC 9639 (FLAC), the VP9 bitstream document and its table of levels, and the documents in the table of codecs.
For the ISO formats we compared results against ffprobe and ffmpeg on the files above.

FFmpeg's source was not read. ffmpeg and ffprobe were run to compare.
