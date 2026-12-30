# The command line of `ffprobe`

29 December 2026. Blood v0.0.25, compared with ffprobe 6.1.1 (Ubuntu 24.04), 4 processors (virtual machine, 8 GB).

The program of `dropin/` takes the command line of ffprobe when it is called by the name `ffprobe` or `smear-probe`, as through a link. What it knows for certain it writes itself, in ffprobe's words and roundings; every other command goes to the installed ffprobe, as a whole and as it was given. The code is the package `probe/`.

## Answer

1. **It works for the usual questions.** 50 of 60 everyday commands are done here, all 60 with the output of ffprobe, byte for byte.
2. **It is 6 to 40 times as fast,** 21 times in the median of 35 jobs, against the quickest ffprobe command with the same output. For most commands that is the start of the program: about 60 ms become 3. For a single question nobody notices; for a script with thousands of files it is minutes.
3. **No difference is known with intact files:** 7,605 commands on 584 files, 5,023 of them done here. With damaged headers 3 of 443 answers given here were other ones.
4. **It stands in for version 6.1 only.** If the installed ffprobe is another version, that one does everything, because the entries differ from version to version.
5. **Frames are not done:** `-show_frames`, `-count_frames`, `-skip_frame`, `frame=...`. There ffprobe takes longest (102 s to count the frames of a film of ten minutes), but it also reports damage that only a decoder finds.

The marks are those of step 53 in [plan.md](plan.md).

| Mark | Pass | Stop | Result | |
|---|---|---|---|---|
| Output | the same byte for byte | any silent difference | none in 5,023 commands done here, exit status and messages included; what differs otherwise is [named](#differences-that-have-a-name) | **pass** |
| Usual commands done here | 80 % | | 50 of 60, 83 % | **pass** |
| Time | 5 times as fast | | lowest 5.9, median 21 | **pass** |

The list of sixty was written before these marks were known here: the text of the task had not reached the sandbox, and the plan with its numbers came in with the last merge. 47 were done at that point. Opus, packets of Matroska and the size of pictures were added for the rest; the list is unchanged.

## Use

```
ln -s smear ~/.local/bin/ffprobe        or:  install.sh --link-ffprobe

SMEAR_SAY=1 ffprobe -v error -show_entries format=duration -of csv=p=0 film.mp4
smear: done by smear
634.600000
SMEAR_SAY=1 ffprobe -v error -count_frames -show_streams film.mp4
smear: ffprobe does it (/usr/bin/ffprobe): the option -count_frames is not known here
```

`SMEAR_SAY` and `SMEAR_USE` mean the same as for ffmpeg; `SMEAR_USE=ours` also writes the form of 6.1 when another version is installed. `SMEAR_FFPROBE=/path` names the ffprobe to use; without it the first one in the path counts that is not this program. Without any ffprobe the program still does its own part.

For work on it, `blood build probe -o smear-probe --release` makes a small program of its own in a few seconds.

### What is done here

| Part | |
|---|---|
| Options | `-show_format`, `-show_streams`, `-show_packets`, `-show_chapters`, `-show_programs`, `-show_error`, `-show_entries`, `-select_streams` (a number, or `v`, `V`, `a`, `s`, `d` with or without a number), `-count_packets`, `-of`, `-print_format`, `-output_format`, `-pretty`, `-unit`, `-prefix`, `-byte_binary_prefix`, `-sexagesimal`, `-print_filename`, `-v`, `-loglevel`, `-hide_banner`, `-i`, `-threads`, and `-probesize` and `-analyzeduration` from the usual 5,000,000 on |
| Forms | `default`, `compact`, `csv`, `flat`, `ini`, `json`, `xml`; their options but `hierarchical`, `fully_qualified` and `xsd_strict` |
| MP4, MOV, M4A | H.264, HEVC, AV1 and VP9; AAC-LC, MP3, AC-3, Opus, FLAC; `mov_text`; chapters; titles and the like; turned pictures. Streams, format and packets |
| Matroska, WebM | the same pictures; AAC-LC, MP3, AC-3, Opus, Vorbis, FLAC; SRT, ASS and WebVTT; chapters; tags. Streams and format |
| Packets of Matroska | `pts`, `pts_time`, `size`, `flags`, `codec_type`, `stream_index` and their number, for H.264, HEVC, VP9, AV1, AAC and Opus |
| WAV, FLAC, MP3, Opus | streams and format; MP3 only with a first frame that tells the length |
| JPEG, PNG | `width`, `height`, `codec_name`, `codec_long_name`, `codec_type`, `index` |

Everything else goes to ffprobe. Among the common things these are: frames; transport streams and Vorbis in Ogg; addresses and pipes; the times for decoding in Matroska; files in fragments; HE-AAC, E-AC-3, DTS; interlaced pictures; ProRes and other codecs of cameras; HDR with light values; covers, if they are asked for.

## How it decides

1. **The command line.** Any word that `words.blood` does not name sends the command to ffprobe.
2. **The version.** The file of the installed ffprobe has to ask for `libavformat.so.60` and to name version 6.1. It is not started for that. A static build has no such mark and is taken for another version.
3. **The headers.** Every box and element must be a known one, and tables must agree with each other. The number of packets in each table, the sets of parameters and the first picture are looked at too.
4. **What is wanted.** Some entries are certain and others are not: with pictures at uneven times the width is, `r_frame_rate` may not be. Only a doubtful entry that is asked for sends the command away (`Stream.doubts` in `report.blood`). In the same way a cover or a track of an unknown kind only matters to those who ask for it.
5. **Writing** begins when all of this is known, so nothing is ever half written. The work runs in a process of its own; if it ends by a fault, ffprobe does the job.

A command that is handed over costs about as much as before: in three trials the difference was smaller than that between two runs.

## What was compared

`probe/tools/compare.py` runs each command with both programs and compares exit status, standard output and standard error byte for byte, without addresses in memory and the lines about the program itself.

| What | Commands | Done here | Different |
|---|---|---|---|
| six commands on 382 files made with ffmpeg and mkvmerge (`files.txt`) | 2,292 | 1,710 | 0 |
| 151 choices of entries, forms and units on 14 files (`entries.txt`) | 2,114 | 1,600 | 0 |
| the six on 189 public samples of FFmpeg's test suite | 1,134 | 121 | 0 |
| packets of 143 files in Matroska and WebM (`matroska.txt`) | 715 | 490 | 0 |
| 18 pictures (`pictures.txt`) | 90 | 36 | 0 |
| everyday commands (`everyday.txt`) | 60 | 50 | 0 |
| random entries, streams and forms (`random_entries.py`), last seed | 1,200 | 1,016 | 0 |
| one to four bytes changed in the headers (`damaged.py`), last seed | 1,500 | 443 | 3 |

`options.py` puts each of 478 options of ffprobe into commands that would be done here, 7,648 in all: only options that `words.blood` names stay.

**Files unlike the first ones found the faults,** as in the other reports. Repaired after that:

- `field_order` is `unknown` for HEVC, AV1 and VP9 without the box `fiel`. Every file of ffmpeg has it, so no list showed it;
- `initial_padding` in Matroska is the delay of any codec, not of Opus alone;
- the packets of AC-3 come one later, because ffprobe looks for its frames itself;
- a matrix for the whole film changes the shape of the pixels;
- the name of the encoder in MP3 is told when the checksum of its tag is right. `docs/dropin.md` has the rule "two channels and 32000 or more"; that describes files of ffmpeg itself, and mono files of LAME have the name too. `dropin/` still goes by the old rule in its text on standard error;
- data beside a packet of Matroska, such as HDR10+, is shown as side data; such files go to ffprobe;
- films that begin with a picture on which no decoder can begin go to ffprobe, because it complains about them.

### Differences that have a name

| Where | Difference |
|---|---|
| lines about the program | `ffprobe version 6.1-smear`, and no list of how it was built |
| pictures that are damaged inside | ffprobe decodes the first ones and complains on standard error; here only the head of the first one is read. Standard output is the same. One of the public samples is of this kind; it is in 4:4:4, and such films go to ffprobe now unless `-v` hides errors |
| damaged headers | 3 of 443: sets of parameters that only a decoder finds wrong, and a changed length of a title |
| a full disk | the exit status is 1. ffprobe loses the output and says 0 |

## Time

Medians of 15 runs in milliseconds, lowest and highest in brackets, both programs in turn on a quiet machine. For ffprobe three ways were tried, as it is, with `-probesize 32 -analyzeduration 0` and with `-nofind_stream_info`; the quickest one with the same output counts.

| Job | smear | ffprobe | Times as fast | Way of ffprobe |
|---|---|---|---|---|
| film 634 s: length | 8.3 (7.5 to 13.0) | 80.3 (64.3 to 99.2) | 9.6 | as it is |
| film 634 s: streams and format | 9.7 (7.8 to 14.4) | 73.3 (64.4 to 95.5) | 7.5 | as it is |
| film 634 s: size of the picture | 8.8 (7.8 to 11.7) | 68.8 (55.8 to 89.0) | 7.9 | `-nofind_stream_info` |
| film 634 s: count packets | 9.5 (7.8 to 13.8) | 126.2 (110.0 to 154.6) | 13.3 | `-nofind_stream_info` |
| film 634 s: list packets | 124.4 (100.3 to 153.3) | 761.5 (704.6 to 843.4) | 6.1 | `-nofind_stream_info` |
| film 634 s: times and marks | 43.5 (37.5 to 58.4) | 257.2 (213.7 to 298.8) | 5.9 | `-probesize 32 -analyzeduration 0` |
| film 20 s: length | 3.0 (2.7 to 4.7) | 108.4 (98.0 to 128.6) | 35.6 | `-probesize 32 -analyzeduration 0` |
| film 20 s: streams and format | 3.1 (2.6 to 4.3) | 103.9 (95.4 to 128.5) | 33.6 | as it is |
| film 20 s: size of the picture | 3.4 (2.4 to 4.2) | 65.0 (53.2 to 78.8) | 19.3 | `-nofind_stream_info` |
| film 20 s: count packets | 3.1 (2.5 to 3.9) | 65.4 (55.0 to 86.3) | 21.2 | `-nofind_stream_info` |
| film 20 s: list packets | 6.1 (5.0 to 7.7) | 89.9 (68.2 to 99.9) | 14.6 | `-nofind_stream_info` |
| film 20 s: times and marks | 4.0 (2.9 to 5.1) | 67.3 (59.3 to 80.8) | 16.9 | `-nofind_stream_info` |
| mkv: length | 3.1 (2.0 to 3.9) | 60.2 (51.0 to 80.1) | 19.4 | `-nofind_stream_info` |
| mkv: streams and format | 2.9 (2.2 to 4.0) | 116.4 (93.6 to 131.1) | 40.1 | as it is |
| mkv: size of the picture | 3.0 (2.2 to 3.4) | 63.3 (52.4 to 78.1) | 20.9 | `-nofind_stream_info` |
| mkv: count packets | 4.2 (3.4 to 5.2) | 73.9 (56.3 to 81.6) | 17.6 | `-nofind_stream_info` |
| mkv: times and marks | 4.8 (3.2 to 40.3) | 77.3 (60.4 to 94.3) | 16.0 | `-nofind_stream_info` |
| webm: length | 2.8 (2.2 to 3.4) | 59.3 (54.7 to 70.6) | 21.1 | `-nofind_stream_info` |
| webm: streams and format | 2.6 (2.4 to 3.5) | 62.6 (56.0 to 71.5) | 24.0 | as it is |
| webm: size of the picture | 2.7 (2.2 to 3.4) | 58.5 (53.8 to 73.3) | 21.8 | `-nofind_stream_info` |
| webm: count packets | 2.9 (2.4 to 3.7) | 56.9 (52.2 to 70.8) | 19.7 | `-probesize 32 -analyzeduration 0` |
| webm: times and marks | 2.7 (2.4 to 3.3) | 55.2 (52.0 to 68.0) | 20.3 | `-nofind_stream_info` |
| mp3: length | 2.3 (2.0 to 2.8) | 56.7 (49.7 to 70.8) | 24.4 | `-probesize 32 -analyzeduration 0` |
| mp3: streams and format | 2.4 (2.2 to 3.1) | 56.0 (51.7 to 65.2) | 23.5 | as it is |
| mp3: size of the picture | 2.7 (2.0 to 3.1) | 56.9 (52.2 to 79.7) | 21.5 | `-nofind_stream_info` |
| flac: length | 2.8 (2.1 to 3.4) | 55.8 (50.4 to 67.7) | 19.9 | `-probesize 32 -analyzeduration 0` |
| flac: streams and format | 2.4 (2.2 to 3.1) | 56.3 (52.1 to 72.8) | 23.4 | `-probesize 32 -analyzeduration 0` |
| flac: size of the picture | 2.5 (2.2 to 3.1) | 55.9 (50.5 to 72.2) | 22.1 | as it is |
| wav: length | 2.5 (2.0 to 3.8) | 57.6 (52.5 to 74.0) | 22.7 | `-probesize 32 -analyzeduration 0` |
| wav: streams and format | 2.7 (2.1 to 3.9) | 62.9 (56.9 to 71.1) | 23.6 | `-probesize 32 -analyzeduration 0` |
| wav: size of the picture | 2.6 (2.3 to 4.0) | 61.1 (50.1 to 73.8) | 23.1 | `-nofind_stream_info` |
| opus: length | 3.1 (2.5 to 4.4) | 63.1 (54.4 to 79.1) | 20.4 | `-probesize 32 -analyzeduration 0` |
| opus: streams and format | 2.9 (2.5 to 77.6) | 62.5 (55.0 to 75.8) | 21.2 | as it is |
| opus: size of the picture | 2.9 (2.4 to 3.6) | 61.0 (53.7 to 81.6) | 20.7 | as it is |
| jpeg: size of the picture | 2.3 (2.0 to 2.9) | 56.5 (51.9 to 67.1) | 24.3 | as it is |

The film of 634 s is Big Buck Bunny in 1080p with 276 MB and 65,278 packets; the other files are small. All of them were in memory. The list of its packets as JSON takes 17 MB of memory here and 59 MB there.

## What is not known

- **Other versions.** Nothing was compared with 7 or 8. Their output has other entries, so it would take a table of its own for each.
- Films straight from phones and cameras. None were at hand; what they add in boxes sends them to ffprobe, and how often is not measured.
- Whether a subtitle track of Matroska that begins within the first seconds was seen by ffprobe. Its times go to ffprobe then.
- macOS and ARM were not tried.

## Tests

```
blood test probe --release
python3 probe/tools/compare.py PROGRAM probe/tools/lists/files.txt FILE...
python3 probe/tools/compare.py PROGRAM probe/tools/lists/entries.txt FILE...
python3 probe/tools/random_entries.py PROGRAM 1200 SEED FILE...
python3 probe/tools/damaged.py PROGRAM 1500 SEED FILE...
python3 probe/tools/options.py PROGRAM film.mp4
python3 probe/tools/time.py PROGRAM 15 OUT.json NAME=FILE...
```

The files came from `dropin/tools/media.py`, the lines in `dropin/tools/unusual.py`, mkvmerge 82 and FFmpeg's public samples. None of them is in the repository. The results are in `probe/results/`.

The code was written from the manual ffprobe(1), the standards named in it and by trying what ffprobe does. The source of FFmpeg was not used.
