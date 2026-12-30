# Thumbnails in Blood: `bbthumbs`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/thumbs/` makes small pictures of an H.264 film, as PNG or JPEG files or as one contact sheet, in plain Blood and without ffmpeg.

1. **20 thumbnails are 2.5 times faster than with the fastest ffmpeg way found** (median over 13 films of 10 to 63 minutes; 1.86 to 5.94). The mark was 2.
2. **Not every film reaches the mark.** Two of the five in 4K stay below it, both the same re-encoded film: 1.86 (`uhd12-steel-small`) and 1.90 (`uhd60-steel`). In 4K it is 1.86 to 2.52, in 1080p 2.46 to 5.94. The stop number, 1.2, is far away.
3. With clips of 10 seconds it is 5.0 times faster (median of six; 4.2 to 6.6): 0.02 to 0.07 s against 0.14 to 0.35 s.
4. Exact pictures (`--exact`) are 1.6 to 2.2 times faster on three films. There was no mark for this.
5. It needs 9 to 22 MB of memory; the ffmpeg processes together need 287 to 749 MB.
6. The opponent is not the command that most people use. A list for the concat demuxer in four processes is 2 to 3 times faster than seeking with `-ss`, but on some films it gives a wrong number of pictures.
7. Pictures and times are right on 64 small films made to be difficult and on 420 pictures of 13 long ones: each decoded picture equals ffmpeg's bit for bit.
8. The files are the same for 1, 2 and 4 threads.
9. An hour of damaged films: no crash and no hang.
10. Only progressive H.264 with 8 bits in MP4 and MOV. Everything else is refused by name.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Decoded key frames equal ffmpeg's before they are made smaller, right times on 40 files (edit lists, open groups, fragments, one key frame) | all | any left wrong | 64 files, all right | pass |
| 20 thumbnails 320 wide, films of 10 and 60 minutes, 1080p and 4K, 4 processors, against the fastest ffmpeg way | 2 times faster | below 1.2 | 2.54 (1.86 to 5.94); 11 of 13 films reach 2 | pass by the median, **missed on 2 films** |
| A clip of 10 s, the same | faster | slower than ffmpeg | 5.03 (4.23 to 6.57) times faster | pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal after repair | equal on 64 files | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none; slowest input 2.5 s | pass |

## Use

```
bbthumbs IN.mp4 [--count N | --every T | --at T,T,...] [--width N] [--sheet COLSxROWS] [--exact] [--plain] [--quality N] [--threads N] -o DIR/%03d.png
```

Without options these are 20 pictures 320 wide, from the middles of 20 equal parts of the film.

- **Which picture.** The key frame nearest to each time; of two equally near ones the earlier. With `--exact` it is the picture that is on the screen at that time, decoded from the key frame before it.
- **Black pictures** and those of one colour are passed over if a neighbour is better: up to four other key frames are tried, none further away than half of the distance between two pictures (ten seconds for a single one). `--plain` switches this off. A damaged key frame is passed over in the same way. If no neighbour is better, the plain picture is taken.
- **No key frame there.** Some files mark places as key frames from which the picture only builds up (gradual refresh), and an edit list can hide the only key frame. Then the picture at the very time is decoded, as with `--exact`.
- **Size.** `--width` is the width as it is seen; the height follows from the film, also when its samples are not square. `--width 0` keeps the size of the film. Pictures are never made larger. Films that a phone has marked as turned or mirrored are turned.
- **Kind of file.** `-o NAME.png` gives PNG, `NAME.jpg` JPEG with the writer of `libs/jpeg/`; `--quality` goes from 1 to 100 and is 85 without it.
- `-o NAME.yuv` saves the decoded pictures as they are, planar 4:2:0 in the size of the film. The checks below use it.

Each picture gives a line of JSON, in the order of the times:

```
{"file":"out/006.png","asked":5.500000,"time":5.920000,"passed_over":1}
```

`asked` is the time that was wanted, `time` when the picture really begins, both in seconds of the presentation, and `passed_over` how many key frames were not good enough. With `--sheet` there are also `column` and `row`. The exit status is 0, 1 for a film that is refused or damaged or a file error, and 2 for wrong use. If one picture fails, the others are still written, and the status is 1.

## Speed

20 pictures 320 wide. "Memory" is the peak of `bbthumbs` and of all ffmpeg processes together.

| Film | `bbthumbs` | ffmpeg | Times faster | Processor time | Memory | ffmpeg command |
|---|---|---|---|---|---|---|
| `hd10-peach` | 0.075 s (0.067 to 0.080) | 0.444 s (0.404 to 0.482) | 5.94 | 0.27 s, 1.46 s | 12 MB, 522 MB | 4 processes, discard, fast png |
| `hd10-sunflower` | 0.101 s (0.095 to 0.109) | 0.256 s (0.240 to 0.323) | 2.54 | 0.37 s, 0.83 s | 13 MB, 312 MB | concat, 4 processes, tuned |
| `hd12-cosmos` | 0.064 s (0.060 to 0.067) | 0.236 s (0.219 to 0.257) | 3.67 | 0.23 s, 0.82 s | 10 MB, 413 MB | concat, 6 processes, tuned |
| `hd12-steel` | 0.068 s (0.065 to 0.088) | 0.218 s (0.185 to 0.286) | 3.19 | 0.24 s, 0.70 s | 10 MB, 380 MB | concat inputs, 4 processes, tuned |
| `hd15-sintel` | 0.140 s (0.129 to 0.150) | 0.343 s (0.325 to 0.368) | 2.46 | 0.50 s, 1.11 s | 13 MB, 287 MB | concat, 4 processes, tuned |
| `hd60-cosmos` | 0.049 s (0.043 to 0.051) | 0.224 s (0.197 to 0.243) | 4.59 | 0.14 s, 0.75 s | 11 MB, 339 MB | concat, 4 processes, tuned |
| `hd60-steel` | 0.059 s (0.050 to 0.067) | 0.225 s (0.195 to 0.242) | 3.82 | 0.19 s, 0.78 s | 12 MB, 312 MB | concat, 4 processes, tuned |
| `hd60-sunflower` | 0.110 s (0.098 to 0.117) | 0.355 s (0.337 to 0.398) | 3.24 | 0.39 s, 1.22 s | 16 MB, 368 MB | concat, 4 processes, tuned |
| `uhd10-sunflower` | 0.304 s (0.293 to 0.319) | 0.685 s (0.616 to 0.800) | 2.25 | 1.12 s, 2.33 s | 19 MB, 563 MB | concat, 4 processes |
| `uhd12-steel-small` | 0.232 s (0.203 to 0.273) | 0.431 s (0.398 to 0.529) | 1.86 | 0.85 s, 1.48 s | 15 MB, 459 MB | concat, 4 processes, tuned |
| `uhd12-steel` | 0.169 s (0.162 to 0.200) | 0.426 s (0.405 to 0.522) | 2.52 | 0.62 s, 1.60 s | 14 MB, 750 MB | concat, 6 processes, tuned |
| `uhd60-steel` | 0.268 s (0.245 to 0.286) | 0.509 s (0.455 to 0.525) | 1.90 | 1.00 s, 1.81 s | 17 MB, 517 MB | concat, 4 processes, tuned |
| `uhd60-sunflower` | 0.273 s (0.255 to 0.291) | 0.640 s (0.577 to 0.682) | 2.34 | 1.01 s, 2.26 s | 22 MB, 587 MB | concat, 4 processes, tuned |

`hd` is 1080p, `uhd` is 4K, the number says about how many minutes. In the last column "concat" is a list for the concat demuxer, "4 processes, discard" and "concat inputs" are other ways from the table below, and "tuned" means `-analyzeduration 0 -probesize 32 -compression_level 1` besides. `sunflower` in both sizes was used for tuning, and `uhd12-steel-small` led to the last change (very small packets first); the others were only measured.

Where the fastest command was one with a wrong number of pictures, it was timed too, and `bbthumbs` was at least 1.9 times faster than that as well.

**How sure the result is.** Four complete runs, all reported: the first with an earlier program, the second with this one before the faster decoder came in from `main`, the third with that decoder, the fourth is the result. Before the fourth, ffmpeg was given its small advantages all at once ("tuned", see [the opponent](#the-opponent)); without them every film was above 2 in the third run.

| Run | All films | 4K films |
|---|---|---|
| 1 | 2.61 (1.76 to 5.13) | 2.09 (1.76 to 2.61) |
| 2 | 2.67 (1.98 to 5.92) | 2.02 (1.98 to 2.67) |
| 3 | 3.01 (2.02 to 5.63) | 2.17 (2.02 to 3.01) |
| 4, the result, against the tuned commands | 2.54 (1.86 to 5.94) | 2.25 (1.86 to 2.52) |

The virtual machine was up to 40 % slower at some times than at others, for both sides alike.

Clips of 10 s:

| Film | `bbthumbs` | ffmpeg | Times faster | Processor time | Memory | ffmpeg command |
|---|---|---|---|---|---|---|
| `s10-hd10-peach` | 0.041 s (0.037 to 0.042) | 0.173 s (0.159 to 0.185) | 4.23 | 0.13 s, 0.24 s | 10 MB, 69 MB | key frames repeated |
| `s10-hd10-sunflower` | 0.026 s (0.024 to 0.030) | 0.162 s (0.144 to 0.176) | 6.21 | 0.06 s, 0.22 s | 8 MB, 72 MB | key frames repeated |
| `s10-hd12-cosmos` | 0.022 s (0.020 to 0.024) | 0.143 s (0.131 to 0.154) | 6.57 | 0.05 s, 0.19 s | 8 MB, 70 MB | key frames repeated |
| `s10-hd12-steel` | 0.053 s (0.046 to 0.061) | 0.228 s (0.204 to 0.257) | 4.28 | 0.17 s, 0.29 s | 9 MB, 65 MB | key frames repeated, tuned |
| `s10-uhd10-sunflower` | 0.066 s (0.058 to 0.073) | 0.349 s (0.312 to 0.405) | 5.26 | 0.17 s, 0.39 s | 9 MB, 112 MB | key frames repeated, tuned |
| `s10-uhd12-steel-small` | 0.063 s (0.060 to 0.084) | 0.300 s (0.268 to 0.353) | 4.80 | 0.15 s, 0.35 s | 8 MB, 101 MB | key frames repeated, tuned |

Such a clip has 3 to 13 key frames, so several of the 20 pictures are the same. `bbthumbs` makes each file once and writes it several times; ffmpeg compresses it each time.

Exact pictures. These are not quite the same job: `bbthumbs` gives the picture that is on the screen at the time, ffmpeg the first one that begins after it.

| Film | `bbthumbs --exact` | ffmpeg | Times faster | Processor time | Memory | ffmpeg command |
|---|---|---|---|---|---|---|
| `hd10-sunflower` | 1.662 s (1.409 to 2.540) | 2.634 s (2.265 to 3.088) | 1.59 | 6.04 s, 9.02 s | 135 MB, 651 MB | exact, 4 processes, 2 threads |
| `hd12-cosmos` | 0.863 s (0.728 to 1.098) | 1.669 s (1.376 to 1.758) | 1.93 | 3.13 s, 6.04 s | 69 MB, 669 MB | exact, 4 processes, 2 threads |
| `hd12-steel` | 0.212 s (0.178 to 0.225) | 0.473 s (0.417 to 0.496) | 2.24 | 0.76 s, 1.56 s | 66 MB, 557 MB | exact, 4 processes |

By the number of threads:

| Film | 1 thread | 2 threads | 4 threads | ffmpeg, 1 process |
|---|---|---|---|---|
| `hd10-sunflower` | 0.366 s | 0.189 s | 0.108 s | 2.214 s |
| `uhd10-sunflower` | 0.918 s | 0.494 s | 0.275 s | 5.416 s |

**JPEG files** take the same time as PNG: 0.110 s and 0.113 s with `hd10-sunflower`, 0.239 s and 0.219 s with `uhd12-steel-small` (medians of 15 and 10 runs). At quality 85 they have a sixth of the bytes. ffmpeg was not timed with JPEG. All tables here were made just before this was added; the program with it makes the same PNG files, and in 25 interleaved runs it was not slower.

### The opponent

The usual commands are not the fastest, so this was looked for first. All make 20 PNG files 320 wide with the plain average (`flags=area`).

All cases, median of three runs:

| Way | `hd10-sunflower` | `uhd10-sunflower` |
|---|---|---|
| list for the concat demuxer, 4 processes | 0.32 s | 0.59 s |
| the same, 6 processes | 0.31 s | 0.57 s |
| the same, 8 processes | 0.34 s |  |
| the same, 4 processes, 2 threads each | 0.30 s | 0.59 s |
| the same, 1 process, 4 threads | 0.63 s |  |
| 4 processes, `-analyzeduration 0 -probesize 32` | 0.29 s | 0.59 s |
| 4 processes, `ignore_editlist` |  | 0.58 s |
| 4 processes, `-compression_level 1` | 0.28 s | 0.57 s |
| 4 processes, `flags=fast_bilinear` * | 0.29 s | 0.56 s |
| 4 processes, `-skip_loop_filter all` * | 0.29 s | 0.55 s |
| 4 processes with a list for each picture | 0.43 s |  |
| seeking (`-ss` before `-i`), 4 processes, `-discard nokey` | 0.68 s | 1.54 s |
| seeking, 4 processes, `-skip_frame nokey` | 0.91 s | 1.66 s |
| the same with `-flags low_delay` | 0.80 s |  |
| the same, 10 processes |  | 1.65 s |
| seeking, a process for each picture, 4 at once | 0.95 s |  |
| seeking, 1 process | 2.34 s |  |
| all key frames of the film, `-discard nokey` | 1.01 s |  |
| all key frames, `-skip_frame nokey` | 3.69 s |  |

The two ways with * give other pictures than were asked for: `fast_bilinear` leaves out most samples, and without the loop filter the decoder does not follow the standard. They are not the opponent.

A short probe and the lowest compression each gain a little. Put together they are the "tuned" commands, which are the fastest on 12 of the 13 films (on `hd10-peach` only `-compression_level 1` was added). They give the same pixels in files that are 2 % larger (two films); the files of `bbthumbs` are 11 % smaller than those of the tuned command.

**What decides.** When `ffmpeg` opens a film it decodes some pictures to find out what is in it, and it does so for every `-i`. The seek commands open the film 20 times. A list for the concat demuxer, with a piece of a thousandth of a second at each time, avoids most of that:

```
ffconcat version 1.0
file 'IN'
inpoint 15.863
outpoint 15.864
...
ffmpeg -v fatal -nostdin -y -skip_frame nokey -threads 1 -safe 0 -f concat -i LIST -map 0:v:0 -vf scale=320:-2:flags=area -fps_mode passthrough -start_number 1 OUT/f%03d.png
```

Four of these at the same time, each with five pieces, are the fastest way found. **It does not work with every film.** With *Tears of Steel* and *Cosmos Laundromat* it gives 21 or 17 pictures instead of 20, with the 2008 version of *Big Buck Bunny* only one. For such films the fastest command that gives 20 pictures is the opponent; the tables name it. "The right number" is all that was asked of ffmpeg: some commands take the key frame behind the time and not the one before it, which was accepted.

`-ss T -t 0.001` gives no pictures. `-flags low_delay`, `-probesize 32`, `-compression_level 1`, two threads for each process, and 5 to 20 processes changed little by themselves or cost time. `-discard nokey` alone does not work through the concat demuxer: all pictures are decoded.

For clips of 10 s the fastest way is one process that decodes the few key frames once and repeats them:

```
ffmpeg -v fatal -nostdin -y -skip_frame nokey -threads 1 -i IN -map 0:v:0 -vf "scale=320:-2:flags=area,fps=20/SECONDS:start_time=0:eof_action=pass,tpad=stop=-1:stop_mode=clone" -frames:v 20 OUT/f%03d.png
```

### How it was measured

`libs/thumbs/tools/bench.py`: whole programs, median of ten runs after one to warm up, with the range. The programs take turns. What is read of the films is in the page cache after the run to warm up, the pictures go to memory, and the old ones are removed first. A case is one shell script, so several processes count together: processor time is the sum. The memory of all ffmpeg processes together is looked at every 4 ms during the run to warm up; for `bbthumbs`, a single process, it is the peak that `/usr/bin/time` tells. Before each run the script waits until the sandbox takes no snapshot of its disk. The host took 0.7 % of the processor time for others.

`bbthumbs` runs as it is by default, so it also looks for black pictures and tries neighbours, which ffmpeg does not do here.

On `uhd12-steel-small` the pictures of the untuned concat command changed between two results from run to run; those of `bbthumbs` were the same eight times out of eight.

Not every comparison is of the same pictures: `bbthumbs` takes the nearest key frame, ffmpeg the one before the time.

## Correctness

**Files with difficult times.** `libs/thumbs/tools/make_files.py` makes 56 films with x264: edit lists that begin inside a group of pictures or inside a picture, that begin with a pause or repeat a part; open groups, with and without B pictures that others refer to; fragments of three kinds; a single key frame, visible and hidden; one picture and two pictures; negative composition offsets; many time scales; variable rate and a gap of three seconds; slices, CAVLC, grey, full range; films turned by 90, 180 and 270 degrees and mirrored; sound before the video. Eight more come from the x264 set of `libs/h264/`, one of them with gradual refresh.

`libs/thumbs/tools/check.py` asks for 27 key frames and 27 exact pictures of each, at even distances, in steps, and at chosen times such as the first moments of pictures. The time in the JSON line must be that of the right picture in ffprobe's list, and the decoded picture must have the same samples as ffmpeg's. **All 64 are right.**

- The decoded pictures are compared before they are made smaller, as planar 4:2:0, and in the size of the film as RGB. RGB is equal bit for bit for straight films. For turned ones the values differ by up to 3 of 255, because `libs/thumbs/` rounds once at the end where ffmpeg cuts off three times.
- In five films all times are 0.02 s later than ffprobe's, and in one 0.08 s earlier. These are the two rules that [mp4.md](mp4.md) explains: ffprobe moves the start of an edit to the nearest picture, and films in fragments with negative composition offsets as a whole. `bbthumbs` uses the numbers in the file. Where an edit begins inside a picture, that picture is shown from 0 on; ffprobe leaves it out. The pictures themselves prove which is which: each has its own content.
- The same bytes for 1, 2 and 4 threads: small PNG files, exact ones, a sheet and JPEG files, for all 64.

**Films.** `libs/thumbs/tools/check_films.py` compares pictures of whole films with those that ffmpeg decodes for the same time, and the times with ffprobe's list of packets:

| Film | Pictures compared | Key frames | All pictures |
|---|---|---|---|
| `hd10-sunflower` | 40, all equal | 143 | 19,036 |
| `hd10-peach` | 40, all equal | 597 | 14,315 |
| `hd12-steel` | 40, all equal | 999 | 17,620 |
| `hd12-cosmos` | 40, all equal | 212 | 17,532 |
| `hd15-sintel` | 40, all equal | 149 | 21,312 |
| `hd60-sunflower` | 40, all equal | 858 | 114,216 |
| `hd60-steel` | 40, all equal | 4995 | 88,100 |
| `hd60-cosmos` | 40, all equal | 1060 | 87,660 |
| `uhd10-sunflower` | 20, all equal | 137 | 19,036 |
| `uhd60-sunflower` | 20, all equal | 822 | 114,216 |
| `uhd12-steel-small` | 20, all equal | 167 | 17,616 |
| `uhd60-steel` | 20, all equal | 835 | 88,080 |
| `uhd12-steel` | 20, all equal | 1013 | 17,616 |

**Tests.** 18 in the package. The averages are compared with the formula written out in whole numbers, the colours with the matrix in floating point, and whole films are written byte by byte: key frames, exact pictures, hidden key frames, edits in another order, black and damaged pictures, a sheet, JPEG files, cut files.

## Damaged input

`libs/thumbs/fuzz` damages films in one to six places, half of them in the tables of the headers, and gives them to everything behind the command line: with random widths, `--exact`, sheets and times. Every fourth input is also done with three threads and must give the same files and the same message.

One hour with the final decoder, before JPEG files were added, four processes at the same time:

| | Inputs | Refused or damaged | Pictures made | Slowest input | Most memory |
|---|---|---|---|---|---|
| Nine small films, three processes | 21,324,606 | 15,981,549 | 15,998,411 | 139 ms | 24 MB |
| Pieces of three 1080p films, one process | 649,284 | 589,019 | 138,598 | 2543 ms | 528 MB |

No crash, no hang, and no difference between one thread and three. The memory includes that of the test itself: the film, all files and, with `--width 0`, whole pictures.

A first hour with the decoder before the last merge from `main` gave the same: 17.6 million small films and 0.6 million of 1080p. One process of it stopped with "takes 5176 ms": six exact pictures of 1080p in full size, in one thread, while eight busy threads shared the four processors. Repeated while less was running, the same input took 2.7 s, on work that it has to do. After that the 1080p pieces were made shorter, so that such work cannot be taken for a hang.

JPEG files came in after that hour, when `libs/jpeg/` had reached `main`. Ten more minutes with them, three processes: 1,936,786 inputs, no crash, no hang, no difference; the slowest took 0.6 s.

Films made to waste time and memory (`libs/thumbs/tools/make_hostile.py`, all results in `libs/thumbs/results/hostile.txt`), tried with four sets of options: 12 million key frames, 50 million packets, 90,000 edits, packets of 30 MB that lie over each other, 4 million empty units in one packet, times at the end of 64 bits. The slowest took 1.76 s, the most memory was 207 MB, for exact pictures of 4096 x 2304.

Two of these found real faults, which are repaired: going back to an earlier key frame read whole packets of 30 MB, and a packet with millions of empty units took a third of a second each time. Now only the first 64 KB are read to see whether a key frame stands alone, and `libs/h264/` refuses more than 100,000 units in a picture.

**A limit that does not exist:** `--exact` decodes all pictures from the key frame before. A film with one key frame and hours of video takes as long as decoding it.

## How it works

- **One thread, one picture.** A key frame needs nothing but its own packet. So each thread takes a picture, reads its packet, decodes it, makes it small, and writes the file; threads share nothing and never wait. The largest packets are begun first, so that all threads end at about the same time.
- **Row by row.** The decoder hands out each finished row of macroblocks, which is added to the sums for the small picture at once, and its memory is used for the next row. Only about two rows of the large picture exist at a time. That is why 4K needs about 20 MB instead of 75 MB; it did not change the time.
- **Averages without rounding.** An old row is as many units high as the small picture has rows, and a new one as many as the old picture has, so all borders are whole numbers. Colours are averaged with six more bits and converted at the end, each colour sample over its own area.
- **Exact pictures** go through the decoder of `libs/h264/`, which spreads pictures over the threads. The film is given to it as pieces from a key frame to a wanted picture; pictures that nobody needs are not decoded.
- **What is read.** The headers, and one packet for each picture: 10.5 MB of the 6.7 GB of `uhd12-steel`, 7.8 MB of the 1.5 GB of `hd60-sunflower`.

| Step, 20 pictures from `uhd10-sunflower`, 4 threads | Time | Memory |
|---|---|---|
| First version | 0.247 s | 75 MB |
| Largest packets first | 0.245 s | 73 MB |
| Made small row by row | 0.235 s | 20 MB |

These three were measured one after the other while the machine was at its fastest, so they are not the numbers of the tables above. Beginning with very small packets, which may be black and then need a neighbour, saved another 9 % on the one film that has such a picture.

About 90 % of the time is decoding, half of all is reading coefficients (CABAC). Shrinking takes about 4 % and PNG about 1 %.

### What did not help

- All four widths of a CABAC state in one word, so that the table is read earlier: 1 % at most, within the noise. The decoder that has since come into `main` does this together with other changes, and all of them make `bbthumbs` 2 to 6 % faster with the same files.
- Zeros behind the data of a slice, so that the arithmetic decoder needs no case for its end: nothing.
- A semaphore for the memory of large pictures: 64 threads needed 2.5 GB instead of 1.0 GB, because the freed memory stays with each thread. Now there are at most as many threads as processors, and fewer if pictures in the size of the film would take more than 1 GB together.

### Changes in `libs/h264/`

In commits of their own; its tests pass, and the 94 files of its x264 set are still equal to ffmpeg's pictures.

- `Still` decodes single key frames from their own packets, row by row. `stands_alone` tells whether a marked key frame is one.
- `Units.of_parts` takes chosen pieces of a film.
- `Look`: the shape of samples, the range and the matrix from the stream.
- **A fault repaired:** a film that begins at an open group, with B pictures that others refer to, was refused with "pictures before it are missing". This also concerned `bbh264`.
- At most 100,000 units in a picture.

## What is refused

| Input | Message |
|---|---|
| HEVC, AV1, VP9, MPEG-4 and so on | `the video in this file is hevc, not H.264` |
| Files that are not MP4 or MOV, among them MKV and H.264 with start codes | `there is no moov box: not an MP4 or MOV file, or one that was not finished` |
| Interlaced video, more than 8 bit, 4:2:2, 4:4:4, lossless | the name of the form, as in [h264.md](h264.md#what-is-refused) |
| Files without video | `the file has no video` |
| A time behind the end | `the film ends at 3.000000 s, there is no picture at 99.000000 s` |
| More than 2 million key frames, more than 100,000 pictures, a sheet of more than 268 MB | the limit |

## Not known

- **More than 4 processors.** None were available. The pictures do not depend on each other, so more should help until there are as many threads as pictures.
- Films on a slow disk or a network drive. Everything was in memory here. `bbthumbs` reads little, but one thread waits for each packet.
- Other processors, ARM among them; newer versions of ffmpeg; ffmpeg with a graphics card.
- Films with changing sizes or several sample descriptions: the code handles them, but no such file was tried.
- Whether the rule for plain pictures (98 of 100 samples black, or within 12 neighbouring values in all three components) fits taste. It was set by reasoning and looked at on a few films.

## Blood

No new fault was found in v0.0.25, and no wrong result of compiled code. Good to know:

- Methods marked `priv` can only be called from their own file; other `priv` functions and constants can be used in the whole namespace.
- `if x is .Some(m)` binds a copy that cannot be changed in place.
- `blood check` finds some faults only after others are repaired: ownership is checked last.

## Repeating it

```
blood build --release thumbs.cli.main -o bbthumbs
blood test --release libs/thumbs
python3 -I libs/thumbs/tools/make_files.py DIR && python3 -I libs/thumbs/tools/check.py bbthumbs DIR/*.m*
python3 -I libs/thumbs/tools/check_films.py bbthumbs FILM...
python3 -I libs/thumbs/tools/bench.py bbthumbs OUT.json FILM... --cases "concat, 4 processes;bbthumbs"
python3 -I libs/thumbs/tools/make_hostile.py bbthumbs DIR
blood build --release thumbs.fuzz.main -o fuzz && ./fuzz SEEDS_DIR FIRST COUNT SECONDS
```

Films, all from https://download.blender.org (`demo/movies/BBB`, `demo/movies/ToS`, `peach/bigbuckbunny_movies`, `durian/movies`) but the last; their checksums are in `libs/thumbs/results/media-sha256.txt`:

| Name | Film | Licence |
|---|---|---|
| `hd10-sunflower`, `uhd10-sunflower` | Big Buck Bunny, "sunflower" version, 30 pictures a second; Blender Foundation 2008, Janus Bager Kristensen 2013 | [CC BY 3.0](http://bbb3d.renderfarming.net/download.html) |
| `hd10-peach` | Big Buck Bunny, version of 2008; Blender Foundation | [CC BY 3.0](https://peach.blender.org/about/) |
| `hd12-steel`, `uhd12-steel` | Tears of Steel, 1920 x 800 and 3840 x 1714; Blender Foundation | [CC BY 3.0](https://mango.blender.org/sharing/); its separate soundtrack files are CC BY-ND 3.0, and nothing here works with the sound |
| `hd15-sintel` | Sintel, copied from Matroska to MP4; Blender Foundation | [CC BY 3.0](https://durian.blender.org/sharing/) |
| `hd12-cosmos` | Cosmos Laundromat; Blender Foundation; from [archive.org](https://archive.org/details/CosmosLaundromatFirstCycle) | CC BY 4.0 |

`uhd12-steel-small` is `uhd12-steel` made again with x264 (`-preset superfast -crf 23 -g 240`, 27 Mbit/s instead of 73). The `60` films are five or six copies one after the other, joined without encoding, because no freely licensed H.264 film of an hour in 4K was found. The clips are ten seconds from 3:20 on, cut without encoding. No media is in the repository.

Raw results are in `libs/thumbs/results/`: the speed runs with every single run and every command (`speed_*.json`, `opponent_*.json`), `check.txt`, `films.txt`, `hostile.txt`, `refused.txt` and `fuzz/`. `earlier/` has the runs before the last one.
