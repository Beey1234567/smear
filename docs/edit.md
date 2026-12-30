# Everyday picture edits in Blood: `bbedit`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04) and 9.1 (build of 28 December), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/edit/` crops, rotates, flips and pads the pictures of a video, lays a PNG logo over them and fades them in and out: several edits in one pass, on all cores, for raw 8 bit 4:2:0 pictures and Y4M files.

## Answer

1. **It is correct, and about twice as fast as the fastest ffmpeg command found. One edit misses the speed mark: the vertical flip at 1080p.**
2. Over ten edits and four clips it is 2.36 times faster (median; 1.94 to 3.16). 39 of 40 reach the mark of 2; none is near the stop number of 1.2.
3. **The miss:** the vertical flip of the 1080p test pattern reached 1.94, and 1.64 when everything was measured a second time. On the other 1080p clip it was 2.18.
4. Crop, rotation, flip and border give exactly ffmpeg's samples: 1,500 random chains of edits, no difference.
5. Logo and fade are never off from exact arithmetic after rounding, in 168 whole pictures.
6. The output is the same for 1, 2, 3 and 4 threads, through files and pipes.
7. An hour of damaged and hostile input: 20 million inputs and 3 million runs of the tool, no crash, no hang, at most 14 MiB for those small pictures.
8. At 4K it takes 6 to 37 MiB of memory with files, where the fastest ffmpeg commands take 164 to 468 MiB. One core of `bbedit` is 1.39 times as fast as ffmpeg on four (median).
9. **Nearly all the time goes into creating the output file in memory, not into the edits.** Behind a decoder or before an encoder the gain in time will hardly be seen.
10. ffmpeg stays the better choice for other pixel formats, for odd places, and when a video is decoded and encoded anyway.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Crop, rotate, flip, pad against ffmpeg | equal in every sample | any difference left | 1,500 chains equal; coloured borders need ffmpeg 9.1 or `--matrix bt601`, see below | pass |
| Logo and fade against exact arithmetic in double precision | at most 1 step | more than 2 | 0 steps from the rounded value | pass |
| Speed of each edit and of three together, 1080p and 4K, 4 cores | 2 times faster | below 1.2 | 39 of 40 and 19 of 20 in two runs; lowest 1.64, vertical flip at 1080p | **missed for the vertical flip at 1080p**, all others pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal after repair | equal, after one repair | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | none; slowest 0.22 s; 14 MiB | pass |

## Results

Seconds, median (lowest to highest) of ten runs, input and output in memory. "Times faster" is ffmpeg's median divided by that of `bbedit`. The number in brackets behind the time on one core is the same ratio for one core of `bbedit` against ffmpeg on all four.

**Test pattern, 1080p, 240 pictures (generated, used for tuning)**

| Edit | ffmpeg, fastest | `bbedit`, 4 cores | Times faster | `bbedit`, one core | Processor time, ffmpeg / `bbedit` |
|---|---|---|---|---|---|
| crop | 0.252 s (0.213 to 0.343) | 0.099 s (0.083 to 0.116) | 2.54 | 0.172 s (1.47) | 0.79 / 0.36 s |
| rotate90 | 0.391 s (0.297 to 0.549) | 0.172 s (0.144 to 0.220) | 2.27 | 0.318 s (1.23) | 1.00 / 0.66 s |
| rotate180 | 0.350 s (0.261 to 0.526) | 0.170 s (0.126 to 0.195) | 2.06 | 0.251 s (1.39) | 0.85 / 0.63 s |
| rotate270 | 0.427 s (0.319 to 0.502) | 0.196 s (0.154 to 0.227) | 2.18 | 0.336 s (1.27) | 1.17 / 0.75 s |
| flip_h | 0.369 s (0.298 to 0.568) | 0.171 s (0.124 to 0.209) | 2.16 | 0.287 s (1.28) | 0.94 / 0.66 s |
| flip_v | 0.291 s (0.178 to 0.408) | 0.150 s (0.124 to 0.177) | 1.94 | 0.256 s (1.14) | 0.72 / 0.58 s |
| pad | 0.480 s (0.410 to 0.568) | 0.203 s (0.155 to 0.262) | 2.36 | 0.309 s (1.55) | 1.55 / 0.79 s |
| logo | 0.423 s (0.299 to 0.477) | 0.198 s (0.141 to 0.226) | 2.14 | 0.307 s (1.38) | 1.09 / 0.76 s |
| fade | 0.420 s (0.343 to 0.499) | 0.177 s (0.149 to 0.212) | 2.37 | 0.288 s (1.46) | 1.18 / 0.69 s |
| three | 0.282 s (0.251 to 0.346) | 0.129 s (0.088 to 0.136) | 2.18 | 0.211 s (1.33) | 0.73 / 0.47 s |

**Big Buck Bunny, 1080p, 240 pictures (not used for tuning)**

| Edit | ffmpeg, fastest | `bbedit`, 4 cores | Times faster | `bbedit`, one core | Processor time, ffmpeg / `bbedit` |
|---|---|---|---|---|---|
| crop | 0.201 s (0.154 to 0.256) | 0.086 s (0.068 to 0.093) | 2.33 | 0.154 s (1.30) | 0.37 / 0.33 s |
| rotate90 | 0.340 s (0.263 to 0.486) | 0.156 s (0.127 to 0.190) | 2.18 | 0.292 s (1.17) | 0.94 / 0.58 s |
| rotate180 | 0.390 s (0.296 to 0.671) | 0.180 s (0.129 to 0.211) | 2.17 | 0.318 s (1.23) | 1.12 / 0.69 s |
| rotate270 | 0.480 s (0.358 to 0.615) | 0.207 s (0.139 to 0.269) | 2.32 | 0.362 s (1.33) | 1.50 / 0.81 s |
| flip_h | 0.421 s (0.384 to 0.493) | 0.185 s (0.158 to 0.206) | 2.28 | 0.330 s (1.27) | 1.07 / 0.72 s |
| flip_v | 0.421 s (0.328 to 0.477) | 0.193 s (0.183 to 0.222) | 2.18 | 0.336 s (1.25) | 1.06 / 0.74 s |
| pad | 0.499 s (0.373 to 0.701) | 0.202 s (0.153 to 0.249) | 2.47 | 0.345 s (1.45) | 1.48 / 0.78 s |
| logo | 0.341 s (0.295 to 0.524) | 0.159 s (0.140 to 0.196) | 2.14 | 0.271 s (1.26) | 0.87 / 0.58 s |
| fade | 0.484 s (0.401 to 0.610) | 0.184 s (0.152 to 0.241) | 2.63 | 0.360 s (1.34) | 1.46 / 0.71 s |
| three | 0.428 s (0.378 to 0.511) | 0.165 s (0.139 to 0.179) | 2.60 | 0.312 s (1.37) | 1.21 / 0.63 s |

**Test pattern, 4K, 60 pictures (generated)**

| Edit | ffmpeg, fastest | `bbedit`, 4 cores | Times faster | `bbedit`, one core | Processor time, ffmpeg / `bbedit` |
|---|---|---|---|---|---|
| crop | 0.308 s (0.271 to 0.392) | 0.100 s (0.090 to 0.114) | 3.07 | 0.202 s (1.52) | 0.96 / 0.38 s |
| rotate90 | 0.467 s (0.340 to 0.595) | 0.211 s (0.134 to 0.265) | 2.21 | 0.383 s (1.22) | 1.41 / 0.78 s |
| rotate180 | 0.352 s (0.292 to 0.405) | 0.124 s (0.097 to 0.161) | 2.83 | 0.204 s (1.72) | 0.84 / 0.48 s |
| rotate270 | 0.454 s (0.345 to 0.578) | 0.196 s (0.149 to 0.297) | 2.32 | 0.366 s (1.24) | 1.41 / 0.75 s |
| flip_h | 0.520 s (0.397 to 0.649) | 0.170 s (0.155 to 0.225) | 3.07 | 0.291 s (1.79) | 1.23 / 0.65 s |
| flip_v | 0.434 s (0.383 to 0.619) | 0.182 s (0.155 to 0.200) | 2.38 | 0.316 s (1.37) | 1.10 / 0.70 s |
| pad | 0.551 s (0.401 to 0.783) | 0.190 s (0.142 to 0.207) | 2.90 | 0.273 s (2.02) | 1.31 / 0.74 s |
| logo | 0.373 s (0.270 to 0.455) | 0.162 s (0.117 to 0.182) | 2.31 | 0.245 s (1.52) | 0.91 / 0.60 s |
| fade | 0.405 s (0.381 to 0.456) | 0.154 s (0.143 to 0.187) | 2.62 | 0.276 s (1.47) | 1.22 / 0.61 s |
| three | 0.307 s (0.264 to 0.439) | 0.123 s (0.103 to 0.173) | 2.50 | 0.195 s (1.58) | 1.07 / 0.44 s |

**Big Buck Bunny, 4K, 60 pictures (not used for tuning)**

| Edit | ffmpeg, fastest | `bbedit`, 4 cores | Times faster | `bbedit`, one core | Processor time, ffmpeg / `bbedit` |
|---|---|---|---|---|---|
| crop | 0.236 s (0.187 to 0.314) | 0.084 s (0.067 to 0.246) | 2.82 | 0.149 s (1.58) | 0.73 / 0.31 s |
| rotate90 | 0.420 s (0.346 to 0.687) | 0.207 s (0.142 to 0.336) | 2.03 | 0.362 s (1.16) | 1.30 / 0.79 s |
| rotate180 | 0.565 s (0.448 to 0.784) | 0.187 s (0.155 to 0.228) | 3.02 | 0.292 s (1.94) | 1.63 / 0.70 s |
| rotate270 | 0.597 s (0.524 to 0.777) | 0.281 s (0.248 to 0.345) | 2.12 | 0.625 s (0.95) | 1.89 / 1.03 s |
| flip_h | 0.490 s (0.428 to 0.756) | 0.172 s (0.131 to 0.195) | 2.85 | 0.273 s (1.79) | 1.46 / 0.66 s |
| flip_v | 0.431 s (0.365 to 0.499) | 0.181 s (0.149 to 0.213) | 2.38 | 0.305 s (1.41) | 1.03 / 0.71 s |
| pad | 0.738 s (0.607 to 0.780) | 0.234 s (0.183 to 0.253) | 3.16 | 0.385 s (1.92) | 1.70 / 0.90 s |
| logo | 0.575 s (0.499 to 0.783) | 0.223 s (0.188 to 0.292) | 2.57 | 0.393 s (1.46) | 1.48 / 0.83 s |
| fade | 0.717 s (0.612 to 0.810) | 0.234 s (0.169 to 0.360) | 3.06 | 0.439 s (1.64) | 2.06 / 0.89 s |
| three | 0.574 s (0.519 to 0.676) | 0.182 s (0.155 to 0.226) | 3.15 | 0.391 s (1.47) | 1.99 / 0.66 s |

`three` is crop, logo and fade together. Which ffmpeg command was the fastest differs by edit; `libs/edit/results/speed.json` names it for each line; 0 stands for version 6.1.1 there and 1 for 9.1.

### The same comparison again

The machine is a virtual one and its speed changes: the same command can take twice as long an hour later. So the comparison was made a second time for the test pattern. Both runs count.

| Edit | 1080p, first run | 1080p, second run | 4K, first run | 4K, second run |
|---|---|---|---|---|
| crop | 2.54 | 2.44 | 3.07 | 2.85 |
| rotate90 | 2.27 | 2.45 | 2.21 | 2.29 |
| rotate180 | 2.06 | 2.25 | 2.83 | 2.64 |
| rotate270 | 2.18 | 2.14 | 2.32 | 2.19 |
| flip_h | 2.16 | 2.28 | 3.07 | 2.74 |
| flip_v | 1.94 | 1.64 | 2.38 | 2.11 |
| pad | 2.36 | 2.10 | 2.90 | 3.02 |
| logo | 2.14 | 2.06 | 2.31 | 2.35 |
| fade | 2.37 | 2.50 | 2.62 | 2.61 |
| three | 2.18 | 2.38 | 2.50 | 3.06 |

Second run: median 2.37, from 1.64 to 3.06; 19 of 20 reach 2. Its times are in `libs/edit/results/speed_again.log`.

During the work, short runs of three to seven rounds sometimes gave less: 1.55 to 1.7 for flips and the rotation by 90 degrees at 1080p, at times when the machine was quick and ffmpeg took only 0.2 s. They were made with builds that already wrote the file in the final way. So 2 is what these edits reach mostly, not always.

### What limits the speed

Creating the new output file is nearly all of the work. A C program that only writes 746 MB to a new file in `/dev/shm` with one thread took 0.09 to 0.29 s here, depending on the state of the machine; an edit that keeps the picture size takes `bbedit` 0.12 to 0.2 s in all. The edits themselves cost little: from file to `/dev/null` with four workers they took 0.04 to 0.08 s, rotating by 90 degrees 0.19 s, because its large units have to be written in turn there. For a slower output, such as a disk or an encoder behind a pipe, neither program sets the pace, and the difference in time will hardly be noticed. The gain in processor time and memory stays.

### Memory

Peak of all processes of the command together, highest of three runs. Pages of the output that a process has mapped count.

| Edit, 4K | ffmpeg, fastest command | `bbedit`, files | `bbedit`, pipes at both ends |
|---|---|---|---|
| crop | 269 MiB | 8 MiB | 71 MiB |
| rotate90 | 288 MiB | 37 MiB | 98 MiB |
| rotate180 | 164 MiB | 7 MiB | 98 MiB |
| rotate270 | 264 MiB | 37 MiB | 98 MiB |
| flip_h | 164 MiB | 7 MiB | 98 MiB |
| flip_v | 359 MiB | 7 MiB | 98 MiB |
| pad | 220 MiB | 7 MiB | 107 MiB |
| logo | 272 MiB | 7 MiB | 103 MiB |
| fade | 383 MiB | 6 MiB | 98 MiB |
| three | 468 MiB | 11 MiB | 88 MiB |

## Use

```
bbedit --size WxH --fps N[/D] [edits] [options] IN|- -o OUT|-
bbedit [edits] [options] IN.y4m|- -o OUT.y4m|-

bbedit --size 1920x1080 --fps 25 --crop 1600x900+160+90 --logo logo.png:1240:40:0.8:2-10 --fade in:0:1.5 in.yuv -o out.yuv
ffmpeg -i in.mp4 -pix_fmt yuv420p -f yuv4mpegpipe - | bbedit --rotate 90 - -o - | ffmpeg -i - out.mp4
```

| Option | What it does |
|---|---|
| `--crop WxH+X+Y` | keeps this part; X and Y are even |
| `--rotate 90\|180\|270` | turns clockwise |
| `--flip h\|v` | mirrors from left to right, or from top to bottom |
| `--pad WxH[+X+Y]:COLOR` | puts the picture into a larger one, in the middle or at X, Y; all numbers are even |
| `--logo FILE.png:X:Y[:OPACITY][:FROM-TO]` | lays a PNG image over the picture; its place may be outside, also negative |
| `--fade in\|out:START:LENGTH` | from black or to black; before a fade in and after a fade out the picture is black |
| `--matrix`, `--range` | colours of logo and border: `auto` (BT.709 from 1280 pixels of width or 720 lines up, else BT.601), `bt601`, `bt709`, `bt2020`; `limited` or `full` |
| `--threads N`, `--stats` | number of workers; pictures and bytes at the end |

Times are in seconds, or in pictures with an `f` behind: `1.5` or `45f`. Edits are done in the order given. The output is of the same kind as the input. A file is written as `OUT.part` first and gets its name at the end; a failed run leaves nothing. An existing `OUT.part` is overwritten.

**From other packages**, for one picture:

```
let p = edit.Plan.new(1920, 1080, 25, 1, edit.Matrix.named("auto", false, 1920, 1080)?, [.Rotate { quarters: 1 }, .FlipDown])?
p.picture(n, source, mut out)?          // p.bytes_in() and p.bytes_out() bytes, p.w and p.h
```

`Plan.make_lines` makes a few lines only, so that several threads can share a picture. `edit.Image.from_png` reads a logo.

## How it works

**One pass.** Before the first picture all edits are put together. Whatever their order, every sample of the output comes from one place of the input, found by one crop, turn and shift for the whole chain. Then borders are filled, logos laid over and fades applied, in the order of the edits. If a rotation or crop follows a logo, the logo is rotated or cropped once, not every picture.

**Arithmetic.** Logo: out = (1 - a) x picture + a x colour, where a is the opacity of the pixel times that of the option. A colour sample stands for four pixels and gets the mean of what the four would get at full resolution. Fade: out = black + (picture - black) x f, f from 0 to 1 linear in time. Both use 16 bit factors and round once. In a chain every step rounds again.

**Cores.** Every worker takes the next 384 KiB of output: it reads the bytes for it, makes the lines, and writes them to their place, all in its own cache. A rotation by 90 or 270 degrees takes a whole plane at a time, because one line of output needs nearly all lines of the input. The order in which workers finish does not matter for a file; into a pipe they write in turn.

**Two things that made it faster.** Reading with `pread` took a third of the processor time that the same file took when it was mapped (0.09 against 0.25 s for 746 MB on one core). And Linux lets one thread at a time write to a file, so while one worker writes, the others put their lines into the file through a mapping. A plain store into a mapped file kills the program when the disk is full; so the pages are created with `madvise(MADV_POPULATE_WRITE)` first, which returns an error instead. `libs/edit/view.blood` does this through four functions of the C library and is the only file whose memory accesses the compiler does not check. Before Linux 5.14, on other systems, and with one worker, everything is written in the plain way.

## Method

- **Machine**: `libs/edit/results/machine.txt`. Input, output and logos in `/dev/shm`. Before each run the old output is removed, and 900 MiB of memory are touched and given back for both sides alike: this virtual machine returns unused memory to its host after some seconds, and the next user of it pays for that.
- **Opponent**: `libs/edit/bench/opponent.py` tried for each edit and size, with both versions of ffmpeg: default threads, one and two filter threads, `-fps_mode passthrough`, other filters with the same result, and the clip split over 2 or 4 ffmpeg processes that write into one file at the same time. The two quickest went into the comparison, and the better one of these counts. Version 9.1 was often faster than 6.1.1. The splitting is not a command that people type, but it won for some crops and for the three edits at 4K.
- **Order**: ffmpeg, ffmpeg, `bbedit` on 4 cores, `bbedit` on one, then again; one warm-up and ten runs. Nothing else ran. The second run is with the final build; the first was with the build before it, which had no common limit for all logos.
- **Clips**: ffmpeg's `testsrc2`; *Big Buck Bunny*, "sunflower" version, (CC) Blender Foundation and Janus Bager Kristensen, Creative Commons Attribution 3.0, from https://download.blender.org/demo/movies/BBB/. The logo is drawn by `libs/edit/bench/logo.py`: 320x180 at 1080p, 640x360 at 4K. Checksums in `libs/edit/results/media-sha256.txt`; no media is in the repository.
- **Licences of what was downloaded**, as their own texts state them: Blood MIT; ffmpeg 6.1.1 from Ubuntu and 9.1 from the [BtbN builds](https://github.com/BtbN/FFmpeg-Builds) GPL, 9.1 version 3 or later and built without the option for non-free parts; numpy BSD; the film as above, also stated inside the files. *Tears of Steel* (CC BY 3.0) was fetched too but is in no result. An early version of `exact.py` read the logo with Pillow. Its licence is accepted by use, so it was taken out and the check was run again without it.

```
blood build edit.main --release -o bbedit
blood test --release libs/edit
bash libs/edit/bench/media.sh MEDIA
cd libs/edit/bench
python3 check.py BBEDIT /dev/shm/check 1500 11                  # against ffmpeg, sample by sample
python3 borders.py BBEDIT FFMPEG 250                            # border colours
python3 exact.py BBEDIT MEDIA                                   # logo and fade, needs numpy
python3 same.py BBEDIT MEDIA pattern_hd                         # threads, files and pipes
python3 opponent.py MEDIA opponent.json hd crop 40 FFMPEG [FFMPEG...]
python3 speed.py BBEDIT MEDIA opponent.json speed.json pattern_hd crop
python3 memory.py BBEDIT MEDIA speed.json opponent.json pattern_uhd
python3 hostile.py BBEDIT MEDIA 60 2
blood build edit.fuzz.main --asan -o fuzz && ./fuzz 0 1000000000 3600 MEDIA/logo_hd.png
```

## Correctness

**Geometry.** 1,500 random chains of one to five crops, turns, flips and borders, pictures from 1x1 to 2000x1200 with odd sizes too, raw and Y4M, files and pipes, 1 to 4 threads: all equal to ffmpeg's `crop` (with `exact=1`), `transpose`, `hflip`, `vflip` and `pad`.

**Border colours.** With `--matrix bt601` 255 of 255 colours are equal to both versions of ffmpeg. With `bt709` all are equal to 9.1; 6.1.1 always uses BT.601 for `pad`, so there a red border on a 1080p video differs. Black, white and grey are the same everywhere.

**Logo and fade.** 168 whole pictures (noise, black, white, film; 640x360 to 4K, one odd size; three matrices; logos at odd places and partly outside) against double precision in numpy, with the logo read by ffmpeg: no sample is off from the rounded exact value; the largest distance to the value before rounding is 0.5035.

**ffmpeg's logos look a little different.** At 1080p its colours are up to 11 steps off from `bbedit`'s, and at most 2 with `--matrix bt601`; so it seems to convert the logo with BT.601 whatever the size. For fades it is 1.

**Threads.** 11 chains at 1080p and at 4K, 1 to 4 threads, file or pipe at either end: the same bytes in all 16 ways. This check found a fault in the program: on the way from a file to a pipe, a large rotated picture lost lines when a worker's buffer grew. It is repaired, and the check has been run again in full.

**Hostile input.** One hour, three programs side by side, with the final build. Inside one process: 10.4 million inputs in a normal build and 9.7 million in one with the address sanitizer (PNG files, Y4M headers, chains of edits); the slowest took 41 ms. The whole tool: 48 named cases and 3,006,130 random runs with cut and changed pictures, logos and command lines; the slowest took 0.22 s. No crash, no hang, no output left behind by a failed run. Unit tests found one more fault: `Plan.parts` never ended if a caller asked for parts smaller than a line. The tool itself never does; it is repaired and tested. A full disk gives "No space left on device" and leaves no file, with one worker and with four.

## What is refused

- Everything but 8 bit 4:2:0. Pictures over 16384 pixels a side or 268,435,456 bytes.
- Odd places of crops, and borders with an odd size or around a picture with an odd size: two columns and two lines share their colour. ffmpeg rounds in these cases; here a message says what is wrong. Odd sizes of a crop are fine.
- A crop or border that does not fit, more than 64 edits, an opacity over 1, a fade without length.
- PNG: interlaced files, over 16,777,216 pixels or 128 MiB, wrong checksums. All logos of a chain together may cover 16,777,216 pixels. Colour profiles and gamma are ignored. 16 bit samples are rounded to 8.
- Raw input that ends in the middle of a picture. With files this is known before the work starts, with pipes only at the end.

## What is not known

- Only this virtual machine was measured. On hardware with other costs for new memory pages the ratios will differ, in either direction.
- Output to a disk was not compared. macOS was not tried; the mapping is switched off there.
- The colour samples of a logo are taken as lying in the middle of their four pixels. Most video places them at the left edge; the shift is a quarter of a colour sample. ffmpeg's way was not examined.

## Faults found in Blood itself

- No wrong code, and no memory fault, in 0.0.25.
- **A trap that the documentation does not mention:** storing through `std.sys.mmap_shm_rw_fd` into a file whose disk is full ends the program with SIGBUS (tried on a 100 MB file system). The function's description lists its errors but not this one. The standard library has no way to create the pages first, so `libs/edit/view.blood` calls `madvise` itself.
- `std.sys.Fs.mmap_ro_os` was slower than reading for this kind of work. That is the kernel's doing, not Blood's.
