# HLS from MP4 and back in Blood

`libs/hls/` cuts MP4 files into segments for HTTP Live Streaming, and turns transport streams and HLS recordings into one
MP4 file, in plain Blood v0.0.25. Its tool is `bbhls`. Everything about MP4 comes from the package `libs/mp4/`.

1. `bbhls make` cuts a 2.17 GB MP4 into TS segments in 0.41 s. The fastest correct ffmpeg command needs 1.56 s: 0.26 of its time is enough.
2. Into fragmented MP4 segments it takes 0.36 s against 1.86 s: 0.19 of the time.
3. `bbhls mp4` turns a 2.22 GB transport stream into one MP4, with its headers in front, in 1.11 s against 2.33 s: 0.48 of the time.
4. With all data flushed to a disk, the disk sets the pace and the shares are 0.61, 0.54 and 0.67. For TS segments that is just above the limit of 0.6, where plain `cp` needs 0.63.
5. `cp` of the same data needs 0.93 to 1.10 s in memory and 1.9 to 2.2 s to the disk. `bbhls` uses four processor cores, `cp` one.
6. Packets, times, segment starts and lengths were compared with ffmpeg's own output for 204 files. No supported file is wrong; every difference has a reason below.
7. GStreamer, without FFmpeg's code, plays 291 of 379 outputs with the same pictures and as much sound; 57 are of kinds that it cannot decode from the source either, and 31 are explained.
8. One hour with 34 million damaged files brought no crash, no hang and no fault. Two hours before it had led to faults, which are fixed and listed below.
9. Not supported: live playlists, encryption, several bitrates, subtitles, DASH, and HEVC in TS segments.
10. No fault in Blood itself was found.

## Results

The limits were set before the work.

| Check | Limit | Result | |
|---|---|---|---|
| Files compared with ffmpeg and played | at least 40; all supported ones right, or explained | 204 files; none wrong | met |
| 2 GB MP4 to HLS with TS segments | at most 0.6 × the fastest ffmpeg copy | in memory 0.26 ×; flushed to disk 0.61 × | met in memory, missed by 0.01 on the disk |
| 2 GB MP4 to HLS with fragmented MP4 | at most 0.6 × | in memory 0.19 ×; flushed 0.54 × | met |
| 2 GB TS to MP4 | at most 0.7 × | in memory 0.48 ×; flushed 0.67 × | met |
| Damaged files, one hour, all commands | no crash, no hang over 5 s, at most 256 MB | 34.0 million inputs: no crash; at most 3.8 s in memory and 0.14 s as a process; at most 13 MB. Files made for it: at most 2.25 s and 201 MB | met |

On the disk nobody can be much faster than `cp`, which needs 0.63, 0.56 and 0.62 of ffmpeg's time for the three jobs.
For TS segments `bbhls` takes about as long as `cp`, so what is left above the limit is the disk.

The whole benchmark was run twice. An earlier run, with the program before a correction of the clock in `mp4` (see
"Damaged files"), gave 0.21, 0.19 and 0.41 in memory and 0.57, 0.56 and 0.69 on the disk
(`results/bench_earlier.txt`). The correction does not touch `make`, so the difference shows how much this virtual
machine varies from one half hour to the next.

These are Linux numbers. On a Mac with an M4 the file system sets the pace, and the shares are 0.66, 0.79 and 0.87:
[linux-tools-on-mac.md](linux-tools-on-mac.md).

### How the times were taken

Medians of ten runs after one to warm up, on a virtual machine with 4 cores and 7 GB of memory, Ubuntu 24.04, ffmpeg
6.1.1. The programs take turns, and the one that starts changes. Before each run the old output is removed and written
data is flushed. The file has 240 s of H.264 at 72 Mbit/s and AAC, 2.17 GB as MP4 and 2.22 GB as TS; segments are 6 s
long.

In the first table input and output are in memory (tmpfs), so nothing waits for a disk. In the second one the input is
in the page cache, the output goes to the disk, and the time counts until all of it is there. `cp` copies the same
input to the same place.

#### In memory

**MP4 to TS segments**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 0.41 | 0.37 to 0.62 | 1.39 |  |
| ffmpeg -f hls | 3.08 | 2.93 to 3.24 | 4.19 | 0.13 × |
| ffmpeg -f segment | 1.57 | 1.33 to 2.03 | 2.47 | 0.26 × |
| ffmpeg -f hls, small probe | 3.06 | 2.94 to 3.25 | 4.18 | 0.13 × |
| ffmpeg -f segment, small probe | 1.56 | 1.43 to 1.69 | 2.44 | 0.26 × |
| cp | 0.99 | 0.78 to 1.06 | 0.99 | 0.42 × |

**MP4 to fMP4 segments**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 0.36 | 0.30 to 0.57 | 1.24 |  |
| ffmpeg -f hls | 4.33 | 3.93 to 4.70 | 5.41 | 0.08 × |
| ffmpeg -f segment | 1.86 | 1.58 to 2.46 | 2.45 | 0.19 × |
| ffmpeg -f hls, small probe | 4.18 | 4.02 to 4.42 | 5.38 | 0.09 × |
| ffmpeg -f segment, small probe | 2.07 | 1.56 to 2.36 | 2.69 | 0.17 × |
| cp | 0.93 | 0.77 to 1.32 | 0.93 | 0.38 × |

**TS to MP4**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 1.11 | 0.88 to 1.36 | 2.39 |  |
| ffmpeg | 2.34 | 2.09 to 2.85 | 3.99 | 0.47 × |
| ffmpeg, large reads | 2.42 | 2.14 to 2.91 | 4.02 | 0.46 × |
| ffmpeg, probe 32 | 2.00 | 1.66 to 2.36 | 3.56 | loses the sound |
| ffmpeg, probe 4 MB | 2.10 | 1.91 to 2.67 | 3.69 | loses the sound |
| ffmpeg, analyzeduration 0 | 2.33 | 2.09 to 2.82 | 3.94 | 0.47 × |
| ffmpeg, headers in front | 2.85 | 2.75 to 3.24 | 4.54 | 0.39 × |
| cp | 1.10 | 0.85 to 1.48 | 1.10 | 1.00 × |

#### Flushed to disk

**MP4 to TS segments**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 2.11 | 1.87 to 2.43 | 2.04 |  |
| ffmpeg -f hls | 4.23 | 3.10 to 5.61 | 4.85 | 0.50 × |
| ffmpeg -f segment | 3.44 | 2.78 to 4.31 | 3.04 | 0.61 × |
| ffmpeg -f hls, small probe | 4.44 | 3.70 to 4.72 | 5.22 | 0.47 × |
| ffmpeg -f segment, small probe | 3.62 | 2.61 to 4.41 | 3.03 | 0.58 × |
| cp | 2.18 | 1.69 to 2.94 | 1.08 | 0.96 × |

**MP4 to fMP4 segments**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 2.07 | 1.68 to 2.40 | 1.96 |  |
| ffmpeg -f hls | 5.43 | 5.29 to 5.90 | 6.09 | 0.38 × |
| ffmpeg -f segment | 4.06 | 3.42 to 4.31 | 2.92 | 0.51 × |
| ffmpeg -f hls, small probe | 5.47 | 5.36 to 6.04 | 6.15 | 0.38 × |
| ffmpeg -f segment, small probe | 3.86 | 3.31 to 4.23 | 2.75 | 0.54 × |
| cp | 2.17 | 1.76 to 2.35 | 0.74 | 0.96 × |

**TS to MP4**

| Program | Median s | Range s | Processor s | bbhls needs |
|---|---|---|---|---|
| **bbhls** | 2.01 | 1.71 to 2.13 | 1.87 |  |
| ffmpeg | 3.00 | 2.84 to 3.57 | 4.13 | 0.67 × |
| ffmpeg, large reads | 3.25 | 2.82 to 3.42 | 4.51 | 0.62 × |
| ffmpeg, probe 32 | 2.83 | 2.21 to 3.45 | 3.88 | loses the sound |
| ffmpeg, probe 4 MB | 2.93 | 2.45 to 3.50 | 4.17 | loses the sound |
| ffmpeg, analyzeduration 0 | 3.06 | 2.84 to 3.76 | 4.22 | 0.66 × |
| ffmpeg, headers in front | 6.12 | 5.65 to 7.26 | 5.49 | 0.33 × |
| cp | 1.87 | 1.66 to 2.42 | 0.70 | 1.07 × |

What the ffmpeg commands are:

- `-f hls` is the usual command. `-f segment` with a list is the fastest one that makes the same kind of segments: it
  does less work for each packet. Its fragmented segments each carry their own headers, so they are no HLS playlist
  with `#EXT-X-MAP`, but the copy is the same work, and it is the harder opponent.
- "small probe" is `-probesize 32`: ffmpeg looks at less of the input before it starts. From MP4 the output is the
  same, because the headers say everything.
- From TS a small probe is wrong. The sound of this file starts after more than 4 MB, and with every value tried below
  the default of 5 MB (32 bytes to 4 MB) ffmpeg writes a file without sound, with exit status 0 and no message. The
  benchmark counts the packets in every output; these rows are marked "loses the sound" and do not count as rivals.
- "large reads" is `-blocksize 1048576`, which was the fastest correct command from TS in earlier trials.
- "headers in front" adds `-movflags +faststart`. This is the file that `bbhls` writes; plain ffmpeg puts the headers
  at the end, which is less work.

`bbhls` also uses less processor time than every ffmpeg command: 1.39 s against 2.44 s for TS segments, 1.24 s against
2.45 s for fragments, 2.39 s against 3.94 s for TS to MP4. It reads and writes large pieces and does no work for a
packet that the new form does not need. The rest of the gain comes from working on several segments, or parts of the
stream, at once. On a machine with one free core the difference is smaller. `bbhls mp4` takes as long as `cp` in
memory, and 7 percent longer to the disk.

## Correctness

`check_make.py` lets `bbhls` and ffmpeg make both kinds of segments from each file. It compares every packet (bytes,
times, keyframe), the start of each segment, and the lengths in the playlist, first with ffmpeg's segments and then
with the source file, and decodes the segments with ffmpeg. A line is one file in one form.

| Files | Lines | Same as ffmpeg | As the source | Explained | Refused |
|---|---|---|---|---|---|
| 44 generated, `--seconds 1` | 82 | 51 | 22 | 9 | 0 |
| the same, `--seconds 6` | 82 | 55 | 18 | 9 | 0 |
| 94 from FATE, `--seconds 1` | 175 | 79 | 27 | 25 | 44 |

The other 4 generated files and 38 of the 132 from FATE have no H.264, HEVC or AAC track, or ffprobe cannot list it.
Of the 94, 81 can be made into segments in at least one form. The refusals are 14 files with an unusual order of
channels and 4 with another kind of AAC (both only for TS), 6 files whose track has two or three edits, 5 encrypted
files, and 2 with other codecs.

"As the source" means that the packets are those of the input, and ffmpeg's segments are not; all reasons are in the
next table. No supported file came out wrong.

`check_mp4.py` does the same for the way back, against `ffmpeg -c copy`:

| Files | Same as ffmpeg | Explained | Refused |
|---|---|---|---|
| 70 generated streams and playlists | 57 | 13 | 0 |
| 35 streams from FATE | 4 | 5 | 26 |

The 26 have no H.264, HEVC or AAC in ADTS form: AC-4, AVS, MPEG-2, DTS, Opus, subtitles and so on. The message names
the streams that were found.

`check_play.py` plays each output in GStreamer 1.24 with OpenH264, libde265 and FAAD, and without the plugin that
contains FFmpeg's decoders. The reference is the source, decoded by ffmpeg or, because OpenH264 rounds some files
differently, by GStreamer.

| Outputs | Same pictures, as much sound | GStreamer cannot decode the source either | Explained |
|---|---|---|---|
| 190 from generated files, streams and playlists | 177 | 4 | 9 |
| 189 from FATE | 114 | 53 | 22 |

The 53 are from 27 files, among them interlaced H.264, HEVC with Dolby Vision, and AAC with channel coupling or low
delay. For these only ffmpeg shows that the output plays. The 31 explained ones: pictures and sound that an edit hides
in the source are in the segments (18 outputs); GStreamer drops pictures of the source that have no or a negative time
and plays all of ours (6); settings that change in fragments (2); an incomplete picture at the end (1); sound in
`blu_ray.m2ts` that is left out (1); `loewe.ts`, whose HEVC picture libde265 gives up early (1); a playlist of byte
ranges for which the script gave GStreamer the source twice (1); and `h264small.ts`, a stream of 16 KB with very small
pictures, which OpenH264 decodes to other pictures each time (1). The last one happens with ffmpeg's MP4 file too, and
once in 15 times with the source; all 151 NAL units are the same in the three.

### Where the segments differ from ffmpeg's

In every case here the packets of `bbhls` have the bytes, times and keyframes of the input file, unless it says
otherwise.

| Difference | Files | Reason |
|---|---|---|
| Length of the last segment | many | `bbhls` counts until the last packet of any track ends (RFC 8216, 4.3.2.1: the duration of the segment). ffmpeg leaves out sound that lasts longer than the picture, and pictures behind the last keyframe that are shown late. |
| Time of a keyframe at the start of a segment | fragmented MP4 with B-frames, mostly HEVC | ffmpeg moves its presentation time by the delay of the B-frames, for example 0.04 s. |
| Gaps in the sound | fragments whose sound tracks were written with gaps | ffmpeg closes the gaps, so sound moves against the picture; `bbhls` keeps the times. |
| Sound against picture, 0.08 s | `frag_cmaf`, `frag_negative`, `smooth.ismv` | The composition offsets are negative. ffprobe and ffmpeg add the delay to the picture and not to the sound. With the times of the specification both start together (see "Constant shift" in `docs/mp4.md`). This is one of the cases where ffprobe shows other times for the source than we write. |
| The same, only in the second half | `frag-recording-negative-cts.mov` | The same; also in `docs/mp4.md`. |
| 190 sound packets, not 184 | `trim_edit_list*.mp4` | The edit shows 4 s. ffmpeg stops the sound about 0.13 s before the picture. |
| One sound packet less | AAC files with 2,112 or 2,048 samples to warm up | Of the packets that are completely hidden at the start, one is kept for the decoder. ffmpeg keeps all. |
| One picture less | `wwwq_cut`, `displaymatrix`, `white_zombie_scrunch-part`, `two_first_slice` | The files were cut off, and the last packet is there only in part. ffmpeg's TS writer fails on three of them. |
| Segments start elsewhere | `attachment631-small.mp4`, `unescaped_extradata.mp4`, `mp4-init-nonkeyframe.mp4` | The table of keyframes is wrong. `bbhls` looks at the picture itself before it cuts there. If the file starts without a keyframe, the first segment does too, and a warning says so. |

What both do alike, and what a viewer may notice: HLS has no edit list, so pictures that an edit hides at the start
are in the segments and are shown. Sound that only warms up the decoder is heard as a few milliseconds of silence.

### Where the MP4 files differ from ffmpeg's

| Difference | Files | Reason |
|---|---|---|
| `hvc1`, not `hev1` | all HEVC | Apple asks for `hvc1` (HLS Authoring Specification, 1.10). The parameter sets are in the headers; those in the stream stay where they are. |
| Times after a break | `break.*.hls` | A discontinuity starts where the longer track ended. ffmpeg starts at the end of the picture, so sound overlaps by 0.02 to 0.04 s. |
| First sound packets | `audio_only.ts.hls` | ffmpeg's reader of playlists puts the first ten frames together at the start. |
| Sound with two sample rates | `two_kinds.ts` | `bbhls` writes a sample entry for each rate. ffmpeg writes one, and the second part plays at the wrong speed. |
| Sound of type 6 | `blu_ray.m2ts` | ffmpeg writes AAC as private data into this form, and guesses when it reads. `bbhls` goes by the table and leaves the stream out with a message. |

`probe` differs from ffprobe in the size of the first and last HEVC packet by one byte (whose zero in front of a start
code it is), in positions for packets of 204 bytes (ffprobe is 16 bytes off), and after a wrap of the clock, which
`probe` continues.

## How it works

**`make`** reads the tables, finds the keyframes from which a segment can start, and looks at the first slice of each
to see that it is one: IDR or a recovery point in H.264, IDR, BLA or CRA in HEVC. A new segment starts at the first
one at or after each multiple of `--seconds`. Up to four segments are written at the same time. A transport stream
numbers its packets from segment to segment, so the number of packets in each is counted first; for this only the
lengths of the NAL units are read.

- Every TS segment starts with the tables and a picture with its parameter sets. Each picture has its own PES packet
  with a delimiter in front (H.222.0, 2.14.1). The clock comes with every picture and otherwise every 0.08 s (2.7.2
  asks for 0.1 s); over pauses of more than 10 s it jumps.
- If decode times start below zero, all tracks move by the same time, exact in both time scales, and no edit list
  hides anything: players treat edit lists in fragments differently, and ffmpeg's decoder lost 0.5 s of sound with
  one.
- Apple's specification asks for an IDR picture at the start of each segment (7.4). `bbhls` also starts at the other
  two kinds, as ffmpeg does; a file whose encoder made only IDR keyframes follows the rule.
- Segments get their names when they are complete. If something fails, those already written are removed, and the
  playlist is written last.
- Existing segments of an earlier run with the same names are replaced; others in the folder stay.

**`mp4`** reads about 4 MB at a time in several workers. Each one sorts the transport packets as if nothing unusual
had happened in front of it, and finds the start codes; where that was wrong, its part is read again. Lengths replace
start codes, ADTS headers are removed, and media data goes to the disk while the rest is still being read. The headers
go into room that is left in front.

- The clock has 33 bits. Its wrap is followed, and a jump back by more than 0.5 s or forward by more than 10 s is a
  new start. Both tracks move by the same time there, so they stay in step. After `#EXT-X-DISCONTINUITY` a new start
  is always assumed.
- A gap in the times stays as long as it is. Until 29 December 2026 `bbhls mp4` took the first gap of more than about
  half a second for the usual distance between pictures: after a missing segment, or after a break with sound that was
  longer than the picture, every later picture came that much later, while the sound was right. The comparisons above
  had no file with such a gap.
- Where a playlist says that segments are missing (`#EXT-X-GAP`), the gap may also be longer than 10 s.
- Pictures without a time get one between their neighbours. Sound follows the count of its samples unless the clock is
  off by more than 2 ms.
- Copies of packets, bytes between packets, and packets of 188, 192 and 204 bytes are handled. Missing packets are
  counted in a warning. Pictures before the first keyframe are left out.

**Playlists** can come from anywhere, so their paths are not trusted. Only regular files below the folder of the
playlist are opened. A name with a scheme (`http:`, `file:`), two slashes in front, an absolute path, `..`, a
backslash or a zero byte is refused, also when it is written with `%2e`. Links are followed first and the result must
still be inside. Nothing is ever fetched from a network.

## Damaged files

`fuzz` damages 137 small files: MP4 files, streams with 188, 192 and 204 bytes in a packet, and playlists with their
segments. It changes numbers and bits, moves, removes and repeats pieces, and puts hostile names and tags into
playlists. Each input goes through the commands in memory. What they write must be readable again, streams must give
the same packets when they are read in small steps by several workers, and nothing outside the folder of a playlist
may be opened. The input depends only on its number. A fourth worker starts the real `bbhls` for each input and
measures it.

| One hour | Inputs | Ended by | Slowest input | Most memory |
|---|---|---|---|---|
| In memory, three programs | 33,830,000 | the time limit | 3.79 s | 91 MB, with all files that are read and written |
| Processes, one at a time | 160,036 in 428,566 runs | the time limit | 0.14 s | 13 MB |

The records are in `results/fuzz`. All 687 inputs that took longer than 1 s in memory come from two sound files that
are cut into about 1,150 segments; the time goes into the file system in memory. Five such inputs, given to the real
tool, took at most 0.11 s for each command.

The first hour (`results/fuzz_failed`) was stopped after 90 s, because one worker had found a fault after 290,000
inputs. It was no crash: where the clock of a damaged stream jumps, the times of the packets could depend on how much
was read at once. The order in the new file decided which track met the jump first; now the order in the source does.

The second hour found nothing. But it had used more memory than expected, and the reason was a damaged file of 200 KB
that became 32 MB of segments. Following that up showed what random damage to small files cannot show within 5 s:
files that are allowed in form and ask for output, memory or time without end. These were found by reading the code
for such places and writing a file for each. All are fixed, and the files are in `make_hostile.py`:

| Input | Before | Now |
|---|---|---|
| 31 MB, every packet names the same bytes, fragmented MP4 | 1.8 GB from 60 packets, over 1 TB possible | refused in 0.1 s: packets may be twice as large as the file together |
| A playlist that names one file 100,000 times | copied each time | refused: at most 256 MB more than four times the named bytes |
| 4 MB, with 2 MB of parameter sets for each keyframe | 10 GB of TS after 10 s, not at its end | refused: at most 512 MB for the clock and for decoder settings |
| 28 MB, pictures 9.9 s apart, one segment | more than 2 GB of memory | refused: a segment has at most 1.5 million packets, those for the clock included |
| 8 MB initialization segment, a break before every segment | 6.3 s for 200 segments | refused: initialization segments that are read make at most 256 MB |
| 100 MB of empty boxes in a segment | 10 s | 0.06 s |
| 100 MB of `meta` boxes with 64 boxes in each | 7 s, also in `bbmp4` | 0.2 s |
| 1.4 million false keyframes | up to 5.6 s if the file is not in memory | at most 400,000 are looked at |
| 39,000 segments | up to 4.7 s | at most 20,000 are written |

The records of the second hour were deleted by mistake, so it does not count here.

The table at the top is the hour with the program as it is now. The comparisons and the benchmark are from the program
before these last changes. After them all 465 outputs of the comparisons are the same byte for byte
(`results/same.txt`), and `make` takes as long as before (`results/speed.txt`, medians of ten runs in memory: 0.30 and
0.30 s for TS, 0.28 and 0.27 s for fragmented MP4).

Before that, short runs and `make_hostile.py` had found these faults, all fixed:

- Damaged decoder settings of the sound were copied into segments without a look at them.
- With very small first reads, packets of 204 bytes were not recognized.
- A picture of zeros was read as millions of empty NAL units (51 s). More than 32 of them in a picture are now
  refused.
- 99,000 segments took 8 s, 1.4 million tiny pictures 5.7 s, and 600,000 `#EXT-X-MAP` lines 3.9 s. There are limits
  for each now.

`make_hostile.py` makes 39 files that try to waste time, memory and disk space. All were run three times, the first
time right after they were written. In these 243 runs the longest takes 2.25 s and the largest needs 201 MB.

These limits keep it so: those of `docs/mp4.md` (48 MiB of headers, 256 tracks, 100,000 edits, 750,000 runs, 1.5
million packets to copy), pictures up to 32 MiB, 750,000 packets of a track in a segment and 1 GiB in a fragmented
one, 20,000 segments to write and 100,000 to read, 400,000 false keyframes, playlists up to 16 MiB with 256
initialization segments, tables of streams in the first 8 MiB, 64 different decoder settings, 32 empty NAL units in a
picture.

## Faults found in Blood

None. The compiler, tests and linter of v0.0.25 did what their documentation says. Two limits shaped the code: a
failure of two kinds cannot be stored as one value (`try` takes one kind), and the body of `fork` can fail with one
kind only, so the writer that runs beside the reader returns its failure as text.

## Not supported

- Live playlists, encryption, master playlists, subtitles, DASH. These are refused with a message, except that a
  playlist without `#EXT-X-ENDLIST` is used as far as it goes, with a warning.
- HEVC in TS segments: Apple's specification asks for fragmented MP4 (1.5). `bbhls mp4` reads HEVC from TS.
- Tracks with more than one edit, apart from a pause at the start: 6 FATE files.
- In TS segments: AAC that ADTS cannot name (channel orders from a program config element, and the error resilient and
  low delay kinds): 18 FATE files. `--fmp4` takes them.
- MP3, AC-3, Opus and other sound, and other tracks. The tool says which streams it leaves out.
- LATM sound, also if a table calls it ADTS (`loewe.ts`): the picture is used, the sound is skipped with a warning.
- A file whose decoder settings change works in TS. In fragmented MP4 many players do not follow, GStreamer and ffmpeg
  among them; a warning says so.
- More than one program: the first one with a usable stream is taken, with a message.

## Commands

```
blood build libs/hls -o bbhls --release
bbhls make FILE.mp4 [--seconds 6] [--ts | --fmp4] -o DIR
bbhls mp4 FILE.ts|PLAYLIST.m3u8 -o OUT.mp4
bbhls probe FILE.ts [--packets]
```

Without `--ts` or `--fmp4`, H.264 goes into TS and HEVC into fragmented MP4. The playlist is `DIR/index.m3u8`. The
exit status is 0 when done, 1 when refused with a message, and 2 for wrong use.

All results above come from these commands, run from the top directory:

```
blood test libs/hls
blood test libs/mp4
blood lint hls
blood build hls.fuzz.main -o hfuzz --release
libs/mp4/tools/make_samples.sh samples/gen
libs/mp4/tools/fetch_fate.sh samples/fate
libs/hls/tools/fetch_fate_ts.sh samples/fate_ts
libs/hls/tools/make_samples.sh samples/gen samples/ts
python3 libs/hls/tools/check_make.py ./bbhls make_gen_1s.jsonl 1 samples/gen/*
python3 libs/hls/tools/check_make.py ./bbhls make_gen_6s.jsonl 6 samples/gen/*
python3 libs/hls/tools/check_make.py ./bbhls make_fate.jsonl 1 samples/fate/*
python3 libs/hls/tools/summary.py make_gen_1s.jsonl make_gen_6s.jsonl make_fate.jsonl
python3 libs/hls/tools/check_mp4.py ./bbhls mp4_gen.jsonl samples/ts/*.ts samples/ts/*.m2ts samples/ts/*/index.m3u8
python3 libs/hls/tools/check_mp4.py ./bbhls mp4_fate.jsonl samples/fate_ts/*
python3 libs/hls/tools/check_play.py ./bbhls play_gen.jsonl samples/gen/* samples/ts/*.ts samples/ts/*.m2ts samples/ts/*/index.m3u8
python3 libs/hls/tools/check_play.py ./bbhls play_fate.jsonl samples/fate/* samples/fate_ts/*
python3 libs/hls/tools/bench.py ./bbhls big /dev/shm/bench bench.json
python3 -I libs/hls/tools/make_hostile.py hostile
python3 -I libs/hls/tools/measure.py ./bbhls hostile.json files hostile/*.mp4 hostile/*.ts hostile/often/*.m3u8
libs/hls/tools/make_seeds.sh ./bbhls samples/gen samples/fate samples/fate_ts seeds
libs/hls/tools/fuzz_hour.sh $PWD/bbhls $PWD/hfuzz $PWD/seeds $PWD/hour
```

The raw results are in `libs/hls/results/`. The FATE samples belong to their owners and are not in this repository.

## Sources

RFC 8216 (HTTP Live Streaming), Apple's HLS Authoring Specification, ITU-T H.222.0 (06/2012), H.264 (02/2016) and
H.265 (12/2016). The code was written from RFC 8216 and from knowledge of the ITU texts. Afterwards the clauses on the
clock, on time stamps and on H.264 in transport streams were read in H.222.0 (2.7.2 to 2.7.5, 2.14.1, 2.14.2), and
they agree with the code; for the others the clause numbers were checked. ISO/IEC 14496-3 (ADTS and decoder settings
of AAC) and 14496-15 (`avcC`, `hvcC`) were checked indirectly by comparing the results
with ffmpeg and GStreamer on the files above.

FFmpeg's source was not read. ffmpeg and ffprobe were run to compare.
