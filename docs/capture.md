# Recording the screen, a camera and sound in Blood: `bbcapture`

29 December 2026. Blood v0.0.25, compared with ffmpeg 8.1.4 (static build of BtbN with libx264) and 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/capture/` records an X11 screen, a camera or sound into an MP4 file, and encodes while it records with `libs/h264enc/` and `libs/aac/`.

## Answer

1. **It works. Five of the six fixed numbers are met everywhere, and the one for processor time in the median, but not on one content of five.** `bbcapture` records 1080p at 60 pictures a second with sound on four processors, in X11, with the pointer drawn in.
2. **It loses far fewer pictures than ffmpeg**: 0.02 to 0.11 % of 36,000 in 10 minutes, where ffmpeg's best 4:2:0 command loses 1.1 to 1.9 % on the same machine and records about as many twice. When the host of this virtual machine takes much processor time away, it loses more: 2.5 % in an hour recorded later, in stretches.
3. **It needs 0.64 times the processor time** of that command (median of five contents in ten runs, 0.61 to 0.86). The mark was 0.8; one very noisy content stays above it with 0.86. Three later runs gave 0.80.
4. It needs 57 to 94 MB of memory, ffmpeg 150 to 158 MB. Files are up to a third smaller, at about the same quality (see below).
5. **Sound and picture stay together**: within 1 ms after 30 minutes (1280x720), and within 3 ms with a sound device whose clock was made 104 parts in a million wrong.
6. **A file always plays**: after Ctrl-C, a kill, a full disk, a dead X server or sound server. At most 1.3 s were missing at the end.
7. **Nothing harmless ends a recording**: not a server or camera that is silent for a minute, not a stopped program, not a clock that reads just beside a frame. The first version could end by itself. Nothing changes, nothing is encoded: a still screen takes 1 picture a second and about 3 % of one processor.
8. The camera part works with two virtual cameras of the kernel in 11 formats. **It has never seen a real camera**, and no real sound card or graphics card either.
9. Sound comes from PulseAudio or PipeWire. Wayland, the Mac and Windows are not supported; what Wayland would take is below.
10. 4K at 60 pictures a second is too much for this machine, mostly for the X server.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| 1080p at 60 pictures a second, 10 minutes, 4 processors, with sound: lost pictures against ffmpeg's x11grab with x264 `ultrafast` | at most as many, and below 0.5 % | more than 2 times as many | 0.11, 0.02 and 0.04 % against 1.94, 1.10 and 1.08 % | pass |
| Processor time against that command | at most 0.8 times | above 1.3 times | 0.64 in the median of five contents; 0.61, 0.62, 0.64, 0.67 and **0.86** | pass by the median, **missed on one content**; 0.80 in three later runs |
| Sound and picture after 30 minutes | within 40 ms | more than 100 ms apart | 0.3 ms, and 2.8 ms with a wrong clock | pass |
| Ctrl-C, kill, full disk: the file plays up to the last 2 seconds | all | any unreadable file left | 100 of 100 files play; at most 1.27 s are missing | pass |
| Same result for 1, 2 and 4 threads, where the result does not depend on time | equal | unequal after repair | equal | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | no crash, at most 96 MB. The longest run took 5.34 s in the second hour; a silent server is now given 3 s instead of 4 before a recording begins, and the longest of 2,103 runs since then took 3.86 s | pass |

## Use

```
blood build capture.cli.main -o bbcapture --release        # needs the package libpulse-dev
bbcapture list
bbcapture screen --fps 60 --with-sound -o talk.mp4          # until Ctrl-C
bbcapture screen --size 1280x720 --at 100,50 --time 10:00 -o part.mp4
bbcapture camera --device /dev/video0 --size 1920x1080 --with-sound -o me.mp4
bbcapture sound --time 60 -o note.m4a
```

| Wish | Option |
|---|---|
| Rate of the pictures | `--fps N` or `N/D`, 30 if nothing is said. It is a limit: what does not change is not recorded again |
| Sound of the computer, or of the microphone | With `screen`, `--with-sound` takes what the loudspeakers play; with `camera` and `sound` the microphone. `--sound-device NAME` takes any other, with the names of `list` |
| Quality | `--quality` from 12 to 51 (28 if nothing is said) or `--bitrate`, as with `bbh264enc`; `--sound-bitrate` from 48k to 256k |
| Without the pointer | `--no-pointer` |
| A program whose drawing the X server does not report | `--every` takes each picture, needed or not |

- **Nothing is recorded in the background.** Recording starts only with one of the commands `screen`, `camera` or `sound`. Before the first picture a line says what is recorded and to which file, and one at the end what came of it: pictures, how far the clock of the sound was off, silence that had to be put in, pictures that were left out.
- **An old file with the same name is replaced**, but only after all devices have been opened.
- The exit status is 0, or 1 if the recording was refused or ended early by trouble (with the reason), or 2 for wrong use. Ctrl-C and SIGTERM are a normal end.

## Processor time and lost pictures

The test picture (`tools/screen.c`) shows 1920x1080 at 60 pictures a second in Xvfb. Each has a number in 24 bits at two places, over a moving background: one drawn by the program, a screen recording, a program being debugged, a football crowd, and a very noisy walk through a street. Lost are numbers that never appear in the file. Sound comes from a null device of PulseAudio. The recorders took turns; the file goes to memory. Seconds of processor time for each second of recording, median of 10 runs after a warm-up, with the range:

| Content | `bbcapture` | ffmpeg, 4:2:0 | Times its processor time | ffmpeg, RGB | Times its processor time |
|---|---|---|---|---|---|
| drawn (tuned) | 0.42 (0.32 to 0.78) | 0.69 (0.53 to 0.92) | 0.61 | 0.71 (0.55 to 0.85) | 0.60 |
| Wikipedia (tuned) | 0.35 (0.27 to 1.01) | 0.56 (0.43 to 0.83) | 0.62 | 0.53 (0.39 to 0.83) | 0.65 |
| Debugging | 0.40 (0.33 to 0.57) | 0.63 (0.54 to 1.04) | 0.64 | 0.54 (0.43 to 0.88) | 0.75 |
| World Cup | 0.62 (0.45 to 0.82) | 0.92 (0.61 to 1.06) | 0.67 | 0.97 (0.70 to 1.11) | 0.63 |
| Walking | 1.10 (0.91 to 1.41) | 1.27 (1.06 to 1.51) | 0.86 | 2.22 (1.77 to 2.68) | 0.50 |
| **Median** | | | **0.64** | | **0.63** |

- **One content of five misses the mark of 0.8**: "Walking" with 0.86. There a picture has half a megabyte, and almost all of the time is encoding.
- The ranges are wide because the host of this virtual machine takes processor time away, up to 10 s in a run of 8 s on 4 processors. Taking turns keeps the comparison fair; differences of a few percent mean nothing.
- The X server works for both sides about equally; its time is not in the first table.

| Content | Lost, `bbcapture` | Lost, ffmpeg 4:2:0 | Lost, ffmpeg RGB | Memory in MB | KB for a picture | X server, s for a second |
|---|---|---|---|---|---|---|
| drawn (tuned) | 0.00 (0.00 to 0.00) % | 1.04 (0.84 to 14.82) % | 0.94 (0.63 to 1.25) % | 57, 153, 190 | 9, 9, 47 | 0.17, 0.18, 0.20 |
| Wikipedia (tuned) | 0.00 (0.00 to 0.84) % | 1.04 (0.84 to 1.67) % | 1.04 (0.63 to 6.47) % | 57, 153, 194 | 2, 2, 6 | 0.15, 0.15, 0.19 |
| Debugging | 0.00 (0.00 to 0.00) % | 1.25 (0.63 to 18.37) % | 1.04 (0.84 to 16.91) % | 59, 150, 198 | 6, 10, 25 | 0.18, 0.18, 0.20 |
| World Cup | 0.00 (0.00 to 0.00) % | 1.25 (0.84 to 11.48) % | 1.04 (0.63 to 18.16) % | 60, 158, 194 | 34, 36, 131 | 0.18, 0.22, 0.21 |
| Walking | 0.00 (0.00 to 0.00) % | 0.84 (0.84 to 8.56) % | 1.88 (0.84 to 8.12) % | 94, 155, 204 | 479, 541, 1882 | 0.16, 0.20, 0.24 |

- `bbcapture` lost nothing in 47 of 50 runs, and 1, 1 and 4 pictures in the others, each time when the host took processor time away.
- About 1 % of ffmpeg's loss in these short runs comes from its start: it misses the first pictures while it opens the sound. In 10 minutes that no longer counts, but the loss stays:

**10 minutes**, one recording each:

| Content | Program | Lost of 36,000 | Longest gap | Twice | Processor time | Memory | Sound minus picture, first and last minute |
|---|---|---|---|---|---|---|---|
| World Cup | `bbcapture` | 41 (0.114 %) | 2 | 0 | 481 s | 86 MB | -6.5, -6.5 ms |
| World Cup | ffmpeg | 697 (1.936 %) | 4 | 678 | 527 s | 168 MB | -51.1, -51.1 ms |
| Debugging | `bbcapture` | 7 (0.019 %) | 1 | 0 | 291 s | 74 MB | -6.8, -6.8 ms |
| Debugging | ffmpeg | 396 (1.100 %) | 9 | 387 | 402 s | 156 MB | -125.0, -108.3 ms |
| drawn (tuned) | `bbcapture` | 13 (0.040 %) | 1 | 0 | 259 s | 76 MB | -0.8, -18.0 ms |
| drawn (tuned) | ffmpeg | 388 (1.078 %) | 4 | 383 | 470 s | 157 MB | -49.1, -32.4 ms |

- "Twice" are pictures that ffmpeg recorded two times where another was missing.
- No picture was torn in any recording of either program.
- **Which program was measured**: the tables above are from the first version. After that the end of recordings was repaired (see "What ends a recording"). It was then compared with the version before in turns, and is neither slower nor does it lose more (same section). Three rounds on all five contents had ffmpeg as well (`results/rounds-before-and-now.json`): `bbcapture` lost 4 of 9,000 pictures and ffmpeg 291. **Against ffmpeg it was 0.80 times in these rounds** (0.75, 0.81, 0.69, 0.80, 0.82), just at the mark, and 0.74 for the version before. Three runs on this uneven machine say less than the ten of the table, but the true value may be nearer to these than to 0.64. A check by somebody else on another machine, without sound and against ffmpeg n9.0.2, found about two thirds, and 0.3 % of pictures lost against 2 %.

A remark, not for the table: with the sound of a loudspeaker on which nothing plays, ffmpeg loses most of the pictures, because its sound input gives nothing and it waits for it, and `bbcapture` does not. In all measurements here something was playing.

### Quality

The encoder alone, against x264 `ultrafast -qp 26`, on 120 pictures of each content (`tools/equal.py`). VMAF, and PSNR of luma:

| Content | x264, `-qp 26` | `--quality 28`, as measured | Same VMAF at | Encoding then takes |
|---|---|---|---|---|
| Wikipedia | 97.2, 42.9 dB | better than at 29, which has 97.2, 41.7 dB | 29 | |
| Debugging | 93.3, 44.1 dB | 93.5, 42.6 dB | 28 | |
| World Cup | 97.0, 40.7 dB | 97.6, 41.0 dB | 28 | |
| Walking | 95.0, 34.2 dB | **94.0, 33.2 dB** | 27 | 1.07 times as long |

So the comparison of processor time is fair by VMAF on three contents and favours `bbcapture` a little on "Walking", which already misses the mark; at the same VMAF its 0.86 would be about 0.92. By PSNR ffmpeg is up to 1.5 dB better on the two screen recordings.

### The opponent

Twelve commands were tried with ffmpeg 8.1.4, and four of them with 6.1.1, which lost half of the pictures in many runs. The usual one is not the best:

| ffmpeg 8.1.4, x264 `ultrafast` | Processor time for a second (drawn, Wikipedia) |
|---|---|
| nothing else, that is CRF 23 | 1.06, 1.06 |
| `-qp 26` | 0.87, 0.95 |
| `-qp 26 -pix_fmt nv12 -sws_flags fast_bilinear` (**the opponent**) | 0.82, 0.73 |
| the same with `-aac_coder fast` | 0.87, 0.86 |
| `libx264rgb -qp 26`, no change of colours | 0.77, 0.68 |

These are from a first search with one or two runs; threads, `zerolatency`, no look-ahead and longer queues were no better (`results/opponent-first-look-*.json`, `opponent-in-turns.jsonl`). The RGB command is as cheap as the best other one, but its files are 3 to 5 times as large, and 4:4:4 H.264 is not shown by many players. So the 4:2:0 command is the opponent and the RGB command is reported beside it.

```
ffmpeg -f x11grab -framerate 60 -video_size 1920x1080 -i :77 -f pulse -i bbtest.monitor \
  -c:v libx264 -preset ultrafast -qp 26 -pix_fmt nv12 -sws_flags fast_bilinear -c:a aac -b:a 128k OUT.mp4
```

### What was tried

- Other compiler settings (`--opt 3`, `--lto thin`, a profile) change the encoder's time by at most 4 %, less than the noise.
- One, two or three threads for encoding need about as much processor time as four; one is too slow for "Walking".
- The conversion of a 1080p picture takes 0.35 ms when it lies in the cache, so nothing is left to gain there (`capture.fuzz.speed`).
- At first the same thread took pictures and converted them, and it always waited 1.5 ms before taking one. When the host took time away, pictures were lost: up to 1.9 % in single runs. Three shared pictures by turns, a second thread, and no wait when the whole screen is drawn at once removed most of that.

## Sound and picture

30 minutes, 1280x720 at 60 pictures a second. The test picture turns a square white in the first 100 ms of each second, and `tools/beep.c` sounds at the same time; both follow the same clock. **Four recorders ran at once** on the same screen, so this was a hard test for all of them. Sound minus picture, median of a minute:

| | First minute | Last minute | All |
|---|---|---|---|
| `bbcapture` | -0.7 ms | 0.3 ms | -0.2 ms |
| `bbcapture`, sound clock wrong by 104 parts in a million | 1.0 ms | 2.8 ms | 2.8 ms |
| ffmpeg | -46 ms | 128 ms | 46 ms |
| ffmpeg, sound clock wrong in the same way | -43 ms | 313 ms | 140 ms |

- Without correction the wrong clock would make 187 ms. It was imitated: the sound server was asked for 48,005 samples a second, which were taken for 48,000.
- Single flashes were up to 0.4 s away from their beep, by about the same amounts in all four files. The machine was overloaded, and the program that shows the test picture was late itself (13,631 of 108,300 pictures by more than 8 ms).
- Alone at 1080p (the 10 minutes above) the beeps were -23 to +10 ms from the pictures, never more, with the grain of a picture of 17 ms.
- Checked with sound only, a beep stands 0.15 to 0.25 ms after its true time in the file.
- With PipeWire, beeps that are one second apart in a file played to it are one second apart in the recording.

## Bad ends

The file grows in fragments of half a second and can be played after each of them. When a recording ends well, a full list of all packets is written behind them, and 16 bytes near the start of the file are changed; from then on it is an ordinary MP4 file. Whatever happens before, during or after that leaves a file that plays.

| How it ends | Runs | Files that play | Missing at the end, at most | The program ends after, at most | Status |
|---|---|---|---|---|---|
| SIGKILL at a random moment | 10 | 10 | 1.10 s | - | signal |
| Ctrl-C | 10 | 10 | 0.00 s | 0.16 s | 0 |
| Ctrl-C twice within 10 ms | 10 | 10 | 0.00 s | 0.03 s | 0 |
| SIGTERM | 10 | 10 | 0.00 s | 0.29 s | 0 |
| SIGHUP, the terminal is closed | 10 | 10 | 0.00 s | 0.04 s | 0 |
| Ctrl-C within the first 100 ms | 10 | 10 | 0.00 s | 0.42 s | 0 |
| full disk (2 to 9 MB) | 10 | 10 | 1.17 s | - | 1 |
| largest file size reached (68 MB); the kernel ends the program | 10 | 10 | 1.27 s | - | signal |
| the X server is killed | 10 | 10 | 0.00 s | 0.48 s | 1 |
| the sound server is killed | 10 | 10 | 0.00 s | 0.07 s | 1 |

`tools/ends.py` makes all of these; every file is then decoded completely by ffmpeg. With the final program all ways were gone through three times more: 30 of 30 files play, at most 1.02 s are missing.

- "Missing" is the time between the end and the last picture or sound in the file, whichever ends first.
- With a full disk the fragment that did not fit is taken away again.
- A program that is stopped with Ctrl-Z and goes on later leaves a gap in the pictures and silence in the sound; the times after it are right.
- If the power fails, the file has what the system had written to the disk by then. This was not tried; `bbcapture` does not force the system to write.

## What ends a recording, and what does not

The first version could end a recording by itself, with the words "the clock ran backwards". A check by somebody else found it in one of 20 recordings of 18 s. The clock was right: the time at which a frame begins was rounded down to a nanosecond, and the frame of a time was worked out from whole microseconds. At 60 pictures a second two of three frames therefore had up to 667 ns at their beginning, 889 ns at 144, in which the two disagreed; a recording that looked at the clock just then took "too early" for a fault. Now the two are exact inverses of each other. Three tests hold them to that: 3,018 rates over ten days; a day of recording at 24, 25, 30000/1001, 50, 60, 60000/1001 and 144 pictures a second, with every picture taken exactly when it may be, one ns before and one after; and clocks that stand still or jump. All three fail with the old version.

The same was done with the whole program: `tools/clock.c` puts a clock under it that reads only on the borders of frames, or one ns beside them, and `tools/clock.py` records with it at the seven rates.

| Clock given by hand, 3 s, at -1, 0 and +1 ns | Before | Now |
|---|---|---|
| 24, 30000/1001, 60, 60000/1001 and 144 pictures a second | all 15 ended within 0.2 s, "the clock ran backwards" | all 15 go to the end |
| 25 and 50, whose frames last whole microseconds | all 6 go to the end | all 6 go to the end |

"Too early" is also no reason to end any more, and neither is anything else that passes. All places were gone through:

| What happens | Before | Now |
|---|---|---|
| A picture is taken too early by the clock | ended | it waits |
| The clock stands still or jumps | could end | pictures wait, or times stay empty |
| Two pictures for one time, or one that is late | ended when written | the later one is left out and counted |
| No picture for a very long time | ended after 1.6 days at 60 a second | goes on, tested with a year |
| The X server does not answer for a while | ended after 4 s | waited for as long as it takes; Ctrl-C and `--time` still work, and the last line says how long it was silent |
| The X server refuses a picture although the part is on the screen | ended | tried again; only 10 s of nothing but refusals, and more than 20 of them, end it |
| There is no pointer, or its picture makes no sense | ended | recorded without a pointer |
| The camera sends nothing | ended after 4 s | the last picture is repeated every second; a line says that it is waited for, and the camera is started again every 4 s |
| The camera gives an error, or names a buffer that it never had | ended | waited for and started again |
| More than 100 damaged pictures of the camera in a row | ended | left out and counted |
| The camera's own clock stands still | picture stood still | the time at which the picture came counts |
| Sound device idle, suspended, or replaced by another default | went on | goes on, with silence |
| The sound server is stopped | went on | goes on, with silence |
| `bbcapture`, or the whole machine, is stopped for a minute | could end | goes on; the times after it are right |
| No pictures while the sound goes on | sound was held in memory | it is written every two seconds, so that a kill does not cost it |

What ends it: the time or a signal; an X server or sound server that closes the connection; a device that is gone; a full disk; a screen on which the recorded part no longer is; and 10 s in which the X server refuses every picture. If not a single picture came, that is said, and without sound no file is left.

`tools/goes_on.py` does these things to running recordings, with pauses of 60 s: all 14 harmless ones went on to the asked length with status 0 and a file that plays, and a killed X server ended its recording after 0.07 s with one that plays. The version before ended six of them. `tools/many.py` makes many short recordings of 2 to 5 s, with and without sound: 130 at 60 pictures a second and 1080p, and 130 at 144 and 720p, two at a time. **None of the 260 ended early**, and all have the right length and play; neither did any of 96 more with the final program. With a real clock the fault is rare: the version before ended none of 210 such recordings either. Only the clock given by hand shows it every time.

**An hour at 1080p and 60 pictures a second with sound** was recorded twice. Both went to the end, with exactly 3,600.0 s and all 3,600 beeps; the sound was -4 and -2 ms from the pictures in the first and the last minute, and 3 and -11 ms the second time; at most 152 and 102 MB of memory. **They lost more pictures than the 10 minutes above**: 7.0 % with two fuzzers beside it, and 2.5 % alone. In both the host took a fifth of the processor time away and the test picture was often late itself. The loss came in stretches: two parts of five minutes lost 9 %, most others below 1 %, and it did not grow towards the end. It is not due to the repair: at the same time of day the version before lost as much, see the next lines.

Against the version before, in turns, 45 recordings of 10 s each at 1080p60 with sound (`results/rounds-before-and-now.json`, `rounds-final-program.json`, `pairs-before-and-now.json`): 0.26 % of 26,875 pictures lost, before 0.34 % of 26,999; 330 s of processor time, before 338 s.

**Errors of a camera** can be made with the kernel's test driver vivid (`tools/broken_camera.py`). Pictures marked as damaged, half of the pictures dropped, a buffer that is not taken back, a fatal error of the stream, and one after which the camera does not start again at first: all five recordings went on to their end. Unplugging the camera ended its recording at once, with a file that plays.

One more fault was found on the way: if the first picture came late, the finished file showed it from the start, too early for its sound. The file now says that nothing is shown before it.

## Checks

- **What is shown** (`tools/look.py`, each part on a screen of its own): coloured fields come back within 2 steps of 255, also from a part of the screen; the pointer at five places, at the edges too, differs by at most 6 steps from what ffmpeg's x11grab draws; a server that wants a secret gets it from the authority file and refuses without it; the screen becomes smaller during a recording; Ctrl-Z for three seconds; sound through PipeWire; a small window that changes on a large still screen.
- **Harmless and harmful mishaps**, a clock given by hand, and many short recordings: see above.
- **The same bytes for 1, 2 and 4 threads**: 150 made-up pictures with holes, and sound, through the whole way from the queue to the file. Recordings themselves depend on when things happen.
- 26 Blood tests without any device: the conversion of colours against the formula at nine widths, all kinds of camera pictures, answers of X servers and cameras cut off at every byte and changed at random, the clock of the sound, files cut off at every 997th byte, and full disks.
- **An hour of damaged input**: two fuzzers for an hour each, with 40 million answers of X servers, 8 million of cameras, 200,000 pieces of sound with impossible times and 200,000 whole recordings (at most 96 MB, 1.1 s); and for an hour 22,023 runs of the whole program against an X server that lies (wrong lengths, errors, silence, a closed connection) and 5,507 with strange command lines: every run ended by itself with a message, with at most 17 MB. The longest took 5.01 s. Every file that was left can be read. After the repairs of the end of recordings the same was done again for an hour, with pictures that come twice or late as well: 15 million, 3 million, 75,000 and 75,000, and 15,728 runs of the program, no fault.
- What the checks found on the way and was repaired: a server that hangs up while something is sent to it ended the program without a word; an answer with an empty name and no header stopped the program; sound that landed in one or another fragment depending on the number of threads; the last packet of sound missing at certain lengths; an hour of Ctrl-Z would have made one huge block of silence.
- The tests of all packages that build on Linux pass after merging main.

## The camera

It was tried with two virtual cameras of the Linux kernel, **never with a real one**.

- **v4l2loopback**: ffmpeg writes numbered pictures, `bbcapture` records them. In ten forms (YUYV, UYVY, NV12, YU12, BGRX, RGB, BGR, grey, and JPEG with 4:2:2 and 4:2:0) at 1280x720 and 30 pictures a second none was lost or doubled in 60, and the pictures are 32 to 38 dB from those that were sent, which is the loss of the encoder. ffmpeg cannot write NV21 there.
- **vivid**, the kernel's own test driver, which behaves like a camera with many formats and sizes: its colour bars, recorded in 11 formats, differ by at most 4 steps of 255 (those with red, green and blue against those with luma). Sizes from 320x240 to 1280x720 and 50 pictures a second worked, and so did a size that the driver changed to one that it has.
- Real cameras can differ in what no virtual one shows: broken JPEG images at the start, sizes that are only told and not kept, a light sensor that halves the rate in the dark, being unplugged. Code for all of these is there; it was tried with errors that virtual cameras can make (see above) and with made-up answers.
- Formats: YUYV, UYVY, NV12, NV21, YU12, YV12, BGRX, RGB, BGR, grey and JPEG images (through `libs/jpeg/`). If several have the wanted size, the first in this order is taken: planar ones, YUYV, JPEG, then the others. H.264 straight from a camera is not supported.

## How it works

- **X11.** The protocol is spoken in Blood, from its public description; no library of X is needed. The pictures come through memory that is shared with the server (MIT-SHM). The server says when something was drawn (DAMAGE); 1.5 ms later, because programs draw in several steps, or at once if most of the screen was drawn in one go, the picture is taken, together with the pointer (XFIXES), which is drawn in. One picture a second is taken even if nothing changes, so that the file goes on.
- **Which frame a picture belongs to.** The file has a grid of times. A picture may take the time after the last one as long as that is less than a frame ahead of the clock. A source with exactly the rate of the recording then loses nothing, wherever its pictures fall between the times of the grid. With a recorder that looks at fixed times this is a matter of luck.
- **Colours.** BGRX becomes 4:2:0 with 32 pixels of two rows at once: BT.709 from 1280 wide or more than 576 high, otherwise BT.601, and the file says so. Every sample equals the rounded formula; grey stays exactly grey.
- **Sound** comes from the client library of PulseAudio, which PipeWire serves as well. For each piece of 10 ms the time is worked out at which it was recorded. If that drifts away from the clock of the pictures by more than 2 ms, the sound is stretched or shortened by at most 0.2 % (a sinc with 32 samples); as long as it does not, the samples are not touched.
- **Threads.** One takes pictures, one takes sound, one writes, and `--threads` encode. The first two never wait for the others: up to 60 pictures (192 MB) can wait, then pictures are left out and counted.
- **Memory** is bounded: 74 to 86 MB at the end of 10 minutes at 1080p. The list of packets for the end of the file takes 8 bytes for each; after two million packets (more than five hours at 60 pictures a second with sound) it is given up, and the file stays in fragments.
- **C** is called only in `libs/capture/border/`: nine functions of the C library for shared memory and devices, and the client library of PulseAudio. There is no C code in the tool. The programs for the tests are C and Python.

### Small changes in other packages

`mp4`: the headers of one fragment, and a moov box for packets that are in the file already, for others to use.

## What is refused, and limits

- **Wayland.** Programs cannot read the screen there by themselves. What it would take: the desktop portal (`org.freedesktop.portal.ScreenCast`, version 6 on 29 December 2026) over D-Bus with four calls: CreateSession, SelectSources, Start, OpenPipeWireRemote. Start normally shows a window in which the person at the screen chooses what may be recorded; a token can save the question the next time if they agree. The pictures then come through PipeWire's own library, often as handles to memory of the graphics card (DMA-BUF) that has to be read with it. That is a second way in with its own C library, D-Bus messages and colour formats; frames, sound and file would stay as they are. ([documentation](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html))
- **The Mac** and Windows: not supported.
- X servers on other machines, and screens that are not stored as 32 bits with blue first, are refused by name.
- If the screen becomes smaller than the recorded part, the recording ends with a message. If it becomes larger, the old part goes on.
- If nothing has played for a while, the sound device can need about half a second to begin; that much silence is then at the start.
- Even sizes from 16x16. An odd last row or column of a screen is left out.
- **4K at 60 pictures a second is too much** for this machine: the X server copies each picture twice, 33 MB each time, and showed 656 of 660 test pictures more than 8 ms late. 124 pictures for 240 frames were recorded. At 30 a second it was 80 for 90.
- With `screen`, drawing outside of the recorded part also counts as a change, and the same picture is then encoded again.
- One sound device at a time: no mixing of microphone and loudspeakers.
- Pictures without a change are left out, so the file has a variable frame rate. Players show it rightly; some editing programs want a constant one, for which ffmpeg can be used (`-fps_mode cfr`).

## Not known

- How it does with a real camera, a real sound card and a real screen with a graphics card: this machine has none. The wrong clock of a sound card was imitated.
- Whether programs that draw with the graphics card always report it to the X server. If not, `--every` helps.
- Whether players other than ffmpeg read the files. The boxes are those of ISO/IEC 14496-12, and `bbmp4` reads them.

## Faults and traps found in Blood 0.0.25

1. A call such as `list[i].read(.., mut other.slice_mut(..))` on a linear element inside a larger loop passes `blood check` and is then refused by `blood build` with "BIR ownership rule FillOccupied: storing into an already-initialized owning slot". Moved into a function of its own it compiles.
2. The address of a C callback is not found by naming the function: that gives "unsupported closure". It has to be fetched as a symbol, with `@c_symbol("name") fn f() -> std.ffi.CFn<u64>` in an `extern service`. `blood guide ffi` does not say so.
3. `allow_callbacks` in a manifest is refused for packages of the same workspace, though the guide tells to list callbacks there.
4. A waiting C function keeps one of the places for running tasks, unlike Blood's own waits. `bbcapture` therefore never waits inside the library for sound.

## Sources and terms

| What | Use | Terms |
|---|---|---|
| X Window System Protocol, and the documents of MIT-SHM, XFIXES, DAMAGE and RANDR (x.org) | written from them | the notice of the X Consortium and The Open Group: free to use, copy and change |
| "Video for Linux API" of the kernel's documentation; numbers and places checked against the installed header `linux/videodev2.h` | written from it | documentation: copyright of its authors; the header is GPL with the exception for programs, or BSD |
| libpulse 16.1 and its headers | linked | LGPL 2.1 or later |
| ffmpeg 8.1.4 of [BtbN](https://github.com/BtbN/FFmpeg-Builds) (sha256 `cb3c411e…6b4b5`), ffmpeg 6.1.1 | run for comparison | GPL 3; GPL 2 or later |
| Xvfb 21.1, PulseAudio 16.1, PipeWire 1.0.5, v4l2loopback 0.15.3, vivid | run for tests | MIT; LGPL; MIT; GPL; GPL |
| Clip Wikipedia (Thomas Daede) | background of the test picture | CC0 |
| Clip Debugging (Netflix) | the same | CC BY 4.0 |
| Clips World Cup (James Leslie Skinner), Walking in Street (Victor Cherepanov) | the same | CC BY-SA 4.0 |

The clips are from the test set of the Alliance for Open Media at [media.xiph.org](https://media.xiph.org/video/aomctc/test_set/), the first 60 pictures of each. **Not used** because of its terms: MissionControlClip3 of the same set ("only … academic research and development of standards"). No source code of ffmpeg, x264 or another recorder was read.

## Doing it again

```
sudo apt-get install xvfb pulseaudio libpulse-dev libx11-dev libxext-dev x11-apps x11-utils xdotool v4l-utils python3-numpy
cc -O2 libs/capture/tools/screen.c -o ~/work/bin/screen -lX11 -lXext
cc -O2 libs/capture/tools/beep.c -o ~/work/bin/beep -lpulse-simple -lpulse -lm
. libs/capture/tools/env.sh; start_screen 1920x1080; start_sound            # a screen :77 and a sound server of their own
cd libs/capture/tools
python3 record.py time.json --cases "bb,ff qp nv12 fast,ff qp rgb" --clips drawn,wiki,debug,worldcup,walking --seconds 8 --runs 10 --warm 1 --tool BBCAPTURE --ffmpeg FFMPEG
python3 record.py ten.json --cases "bb,ff qp nv12 fast" --clips worldcup,debug,drawn --seconds 600 --tool BBCAPTURE --ffmpeg FFMPEG
python3 together.py BBCAPTURE FFMPEG together.json --minutes 30
python3 ends.py BBCAPTURE --runs 10 --json ends.json
python3 look.py BBCAPTURE; python3 camera.py BBCAPTURE; python3 bars.py BBCAPTURE
python3 hostile.py BBCAPTURE 3600 --jobs 12; blood build capture.fuzz.main -o fuzz --release && ./fuzz 3600 1
blood test libs/capture --release
```

The clips lie in `~/work/media` as raw BGRX pictures of 1920x1080 (`ffmpeg -i CLIP.y4m -frames:v 60 -pix_fmt bgr0 -f rawvideo NAME.bgrx`). Raw results are in `libs/capture/results/`.
