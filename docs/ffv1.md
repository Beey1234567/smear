# FFV1 on all cores in Blood

`libs/ffv1/` writes and reads FFV1 version 3, the lossless video codec of archives, in plain Blood v0.0.25. Its tool is `bbffv1`.

1. **All limits are met for archive files, the ones this is made for.** In 10 bit 4:2:2 `bbffv1` encodes 3.5 to 3.7 times as fast as the fastest ffmpeg command, on 4 cores. The goal was 2.
2. In 8 bit 4:2:0 it encodes 2.4 to 2.5 times as fast (goal 1.3), although ffmpeg uses its quicker coder there.
3. It decodes archive files in 10 bit 2.2 times as fast (goal 1.3), its own and those of ffmpeg alike.
4. It decodes ffmpeg's 8 bit files 2.5 to 4.0 times as fast.
5. **No clear win: files that ffmpeg writes in 10 bit without `-g 1`.** These decode 1.03 to 1.19 times as fast.
6. Files are at most 1.5 % larger than ffmpeg's with the same settings (limit 2 %). On two of nine clips they are 6 % smaller.
7. Everything is lossless both ways: 4,202 films are exact, none is wrong. ffmpeg itself loses chroma samples at some odd sizes; `bbffv1` avoids that and points it out.
8. An hour with 920,453 damaged files found no crash, no hang and no wrong frame that passed as good. The most memory was 771 MB.
9. The price in 8 bit: ffmpeg needs 1.8 times as long to decode a file of `bbffv1` as one of its own.
10. No fault in Blood itself was found.

## Results

The limits were set before the work.

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Lossless both ways: ffmpeg decodes our files and we decode ffmpeg's (its slice counts, both coders, contexts 0 and 1) to exactly the source | all | any difference left after repair | 536 films one way and 3,666 the other way exact, none wrong; 884 more where ffmpeg itself loses samples | pass |
| Encode, 10 bit 4:2:2, 4 cores, against the fastest ffmpeg FFV1 command with files not larger than ours by more than 2 % | 2 times faster | below 1.3 | 3.72, 3.52 and 3.68 times as fast | pass |
| Encode, 8 bit 4:2:0, 4 cores, same rule | 1.3 times faster | below 1.0 | 2.50, 2.44 and 2.50 | pass |
| Decode, 10 bit 4:2:2, 4 cores, against ffmpeg's fastest | 1.3 times faster | below 1.0 | archive files: 2.19 to 2.23. **ffmpeg's default files: 1.03 to 1.19**, which would miss the limit | pass for archive files |
| Size against ffmpeg's with the same settings | at most 2 % larger | more than 5 % | 6.5 % smaller to 1.5 % larger | pass |
| Damaged files, 1 hour | no crash, no hang over 5 s, no wrong frame passed off as good when slice checksums are on, at most 1 GB at 1080p | a memory fault in plain Blood code | 920,453 files without one; slowest 2.2 s, at most 771 MB | pass |

### Speed

Medians of ten runs after one to warm up, with the range, on a virtual machine with 4 processors (AMD EPYC) and 8 GB of memory, Ubuntu 24.04,
ffmpeg 6.1.1 as Ubuntu ships it. The programs take turns, and the one that starts changes. Input and output are in memory, old output is removed before each
run, and decoded frames go to nothing on both sides (`-f null -`, `-o /dev/null`). Nothing else ran. 10 bit films have 48 frames of 1920x1080, 8 bit films 96.

"Fastest ffmpeg" is the best of three commands in each table. Those three are the quickest of 16 for encoding and 6 for decoding that were tried
(`libs/ffv1/results/opponent.txt`). Where processor time and memory have two numbers, the first is bbffv1.

**Encoding**

| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory | Size against that ffmpeg |
|---|---|---|---|---|---|---|
| `crowd_run`, 10 bit 4:2:2 | 0.58 s (0.53 to 0.67) | 2.15 s (2.10 to 2.26), `-slices 30` | **3.72** | 2.2 s, 7.3 s | 59 MB, 408 MB | +0.1 % |
| `crowd_run`, 8 bit 4:2:0 | 0.66 s (0.61 to 0.70) | 1.64 s (1.57 to 1.72), `-slices 4 -threads 4` | **2.50** | 2.5 s, 4.9 s | 30 MB, 374 MB | +0.8 % |
| `park_joy`, 10 bit 4:2:2 | 0.58 s (0.53 to 0.66) | 2.05 s (1.99 to 2.47), `-slices 30` | **3.52** | 2.2 s, 6.9 s | 59 MB, 407 MB | +0.2 % |
| `park_joy`, 8 bit 4:2:0 | 0.67 s (0.63 to 0.80) | 1.64 s (1.54 to 1.84), `-slices 4 -threads 4` | **2.44** | 2.6 s, 5.0 s | 32 MB, 374 MB | +0.7 % |
| `old_town_cross`, 10 bit 4:2:2 | 0.68 s (0.60 to 0.80) | 2.48 s (2.32 to 2.68), `-slices 30` | **3.68** | 2.5 s, 8.4 s | 62 MB, 408 MB | +0.7 % |
| `old_town_cross`, 8 bit 4:2:0 | 0.77 s (0.70 to 0.83) | 1.92 s (1.85 to 2.00), `-slices 4 -threads 8` | **2.50** | 2.9 s, 5.5 s | 30 MB, 377 MB | +1.1 % |

**Decoding: files by `bbffv1`**

| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory |
|---|---|---|---|---|---|
| `crowd_run`, 10 bit 4:2:2 | 1.12 s (1.07 to 1.21) | 2.48 s (2.34 to 2.62), `-threads 8` | **2.21** | 4.3 s, 8.8 s | 71 MB, 161 MB |
| `crowd_run`, 8 bit 4:2:0 | 1.28 s (1.19 to 1.47) | 2.67 s (2.49 to 2.89), `-threads 8` | **2.09** | 5.0 s, 9.9 s | 32 MB, 112 MB |
| `park_joy`, 10 bit 4:2:2 | 1.01 s (0.97 to 1.25) | 2.21 s (2.15 to 2.52), `-threads 8` | **2.19** | 3.9 s, 7.9 s | 71 MB, 182 MB |
| `park_joy`, 8 bit 4:2:0 | 1.37 s (1.30 to 1.54) | 2.77 s (2.62 to 2.84), `-threads 8` | **2.02** | 5.2 s, 10.2 s | 33 MB, 127 MB |
| `old_town_cross`, 10 bit 4:2:2 | 1.14 s (1.11 to 1.37) | 2.55 s (2.42 to 2.71), `-threads 5` | **2.23** | 4.4 s, 9.2 s | 71 MB, 135 MB |
| `old_town_cross`, 8 bit 4:2:0 | 1.52 s (1.44 to 1.62) | 2.93 s (2.88 to 3.03), `-threads 8` | **1.93** | 5.9 s, 10.8 s | 32 MB, 112 MB |

**Decoding: ffmpeg's archive files**

| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory |
|---|---|---|---|---|---|
| `crowd_run`, 10 bit 4:2:2 | 1.04 s (0.97 to 1.28) | 2.29 s (2.16 to 2.43), `-threads 8` | **2.21** | 3.9 s, 8.2 s | 71 MB, 164 MB |
| `crowd_run`, 8 bit 4:2:0 | 0.42 s (0.35 to 0.62) | 1.53 s (1.39 to 1.63), `-threads 8` | **3.67** | 1.6 s, 5.6 s | 34 MB, 106 MB |
| `park_joy`, 10 bit 4:2:2 | 1.01 s (0.91 to 1.13) | 2.23 s (2.11 to 2.40), `-threads 5` | **2.22** | 3.9 s, 8.0 s | 71 MB, 150 MB |
| `park_joy`, 8 bit 4:2:0 | 0.39 s (0.36 to 0.45) | 1.57 s (1.51 to 1.74), `-threads 5` | **4.04** | 1.5 s, 5.6 s | 29 MB, 102 MB |
| `old_town_cross`, 10 bit 4:2:2 | 1.18 s (1.10 to 1.22) | 2.63 s (2.53 to 2.85), `-threads 8` | **2.23** | 4.5 s, 9.4 s | 71 MB, 177 MB |
| `old_town_cross`, 8 bit 4:2:0 | 0.52 s (0.45 to 0.57) | 1.61 s (1.51 to 1.84), `-threads 8` | **3.07** | 2.0 s, 5.8 s | 31 MB, 111 MB |

**Decoding: ffmpeg's default files**

| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory |
|---|---|---|---|---|---|
| `crowd_run`, 10 bit 4:2:2 | 1.96 s (1.89 to 2.25) | 2.34 s (2.24 to 2.45), `-threads 4 -thread_type slice` | **1.19** | 7.2 s, 8.1 s | 96 MB, 77 MB |
| `crowd_run`, 8 bit 4:2:0 | 0.43 s (0.39 to 0.57) | 1.50 s (1.42 to 1.80), `-threads 8` | **3.47** | 1.6 s, 5.2 s | 446 MB, 101 MB |
| `park_joy`, 10 bit 4:2:2 | 2.27 s (2.05 to 2.43) | 2.60 s (2.42 to 2.73), `-threads 4 -thread_type slice` | **1.15** | 7.7 s, 8.6 s | 95 MB, 82 MB |
| `park_joy`, 8 bit 4:2:0 | 0.46 s (0.44 to 0.56) | 1.60 s (1.53 to 1.84), `-threads 8` | **3.50** | 1.7 s, 5.4 s | 447 MB, 112 MB |
| `old_town_cross`, 10 bit 4:2:2 | 2.37 s (2.31 to 2.62) | 2.76 s (2.70 to 2.95), `-threads 4 -thread_type slice` | **1.16** | 8.4 s, 9.4 s | 96 MB, 82 MB |
| `old_town_cross`, 8 bit 4:2:0 | 0.79 s (0.56 to 1.53) | 1.98 s (1.71 to 3.28), `-threads 5` | **2.50** | 2.1 s, 5.8 s | 439 MB, 84 MB |

**Decoding: ffmpeg's default file of the same clip four times in a row, 192 frames**

| Clip | bbffv1 | Fastest ffmpeg | Times as fast | Processor time | Peak memory |
|---|---|---|---|---|---|
| `crowd_run`, 10 bit 4:2:2 | 9.34 s (7.84 to 9.63) | 9.67 s (8.92 to 10.09), `-threads 8` | **1.03** | 33.3 s, 35.6 s | 96 MB, 164 MB |

An archive file is made with `-level 3 -g 1 -slices 16 -slicecrc 1`, a default file with nothing but `-c:v ffv1`. In a default file only every twelfth frame
stands for itself; to fill its eight places the decoder of `bbffv1` then holds two such groups for each worker, which is why it needs more memory there.

**Where the win is small.** In a default file with 10 bit, 24 frames of 1080p in 4:2:2 and their packets take about 270 MB, and each worker would need that much to fill its eight places.
This does not fit into the 800 MB that the decoder allows itself, so it follows single slices with the slower decoder. An earlier build without this strict limit
decoded the long film 1.45 times as fast, but took 960 MB for it, and would take more for films with more noise (`libs/ffv1/results/speed_before.txt`). The limit of 1 GB was set before the work, so it stayed.

The ranges in the last row for default files in 8 bit are wide for both programs: the machine was disturbed there. In the round before, the same row had 0.44 s against 1.39 s.
That round, with the build before the last change to the memory limit, gave the same picture everywhere else.

### Size

Bytes of whole files with 16 slices, checksums and key frames only on both sides:

| Clip | Frames | bbffv1 | ffmpeg, default coder | | ffmpeg, range coder | | ffmpeg, context 1 | |
|---|---|---|---|---|---|---|---|---|
| `crowd_run`, 8 bit 4:2:0 | 96 | 166,562,821 | 165,946,662 | +0.4 % | 167,871,963 | -0.8 % | 168,624,066 | -1.2 % |
| `park_joy`, 8 bit 4:2:0 | 96 | 167,473,955 | 167,108,191 | +0.2 % | 168,737,817 | -0.7 % | 170,572,538 | -1.8 % |
| `old_town_cross`, 8 bit 4:2:0 | 96 | 159,094,399 | 158,004,413 | +0.7 % | 159,292,502 | -0.1 % | 160,501,948 | -0.9 % |
| `crowd_run`, 10 bit 4:2:2 | 48 | 140,947,000 | 139,496,042 | +1.0 % | 139,496,042 | +1.0 % | 147,122,040 | -4.2 % |
| `park_joy`, 10 bit 4:2:2 | 48 | 134,329,027 | 133,042,962 | +1.0 % | 133,042,962 | +1.0 % | 140,124,912 | -4.1 % |
| `old_town_cross`, 10 bit 4:2:2 | 48 | 142,243,370 | 140,081,272 | +1.5 % | 140,081,272 | +1.5 % | 145,340,459 | -2.1 % |
| `ed`, 8 bit 4:2:0 | 48 | 40,817,554 | 43,635,431 | -6.5 % | 41,485,681 | -1.6 % | 43,434,038 | -6.0 % |
| `aspen`, 8 bit 4:2:2 | 48 | 41,535,405 | 44,328,161 | -6.3 % | 41,089,113 | +1.1 % | 43,622,256 | -4.8 % |
| `boat`, 10 bit 4:2:0 | 23 | 45,172,626 | 45,369,324 | -0.4 % | 45,369,324 | -0.4 % | 46,832,765 | -3.5 % |

The first six rows are the clips for speed. None of them was used to choose the starting states (see below). The frames for that came from the last three clips
and from three others, so those last three rows flatter `bbffv1` a little.

ffmpeg's files with 4 slices are up to 1 % smaller than its files with 16. Against those, 10 bit files of `bbffv1` are up to 2.5 % larger.

### Exactness

Every film that was timed was first decoded by both programs and compared with its source.

| | Films | Result |
|---|---|---|
| `bbffv1` encodes, ffmpeg and `bbffv1` decode | 536 | all exact, and ffmpeg has no complaint |
| The same, refused | 166 | more slices asked for than such a small picture can be cut into |
| ffmpeg encodes, `bbffv1` decodes | 3,666 | all exact |
| ffmpeg encodes and loses samples itself | 884 | `bbffv1` gives the same as ffmpeg's decoder |

The films have 5 frames, in all six formats, with sizes from 64x48 to 1919x1079, odd ones included; drawings, drawings with noise, and pure noise over the full
range. ffmpeg's vary in coder (0, 1 and 2), context (0 and 1), slices (4 to 30), checksums, and frames that stand alone, in groups of 12 or all on the
first one. The full product is large, so each picture got every fifth combination.

**ffmpeg 6.1.1 is not lossless with some odd sizes.** Version 3 of FFV1 rounds the place of a chroma slice down and its size up. With an odd
width or height, and a last slice that starts at an odd place, the last column or row of chroma is then in no slice. ffmpeg writes
such files without a word, and its decoder fills the gap with zeros. An example is 175x143 in 4:2:0 with 4 slices. `bbffv1` chooses another
number of slices for such pictures, and says so when it reads such a file.

### Damaged files

An hour with four processes at the same time, on the final build: 920,453 files. The program was never killed, never stood still for 5 s, and always gave a reason when it refused.
The slowest file took 2.2 s. The largest memory was 771 MB, among the files with a damaged container or another picture size; among all others it was 463 MB.

The files start from 25 films by ffmpeg and `bbffv1`, one of them with 100 frames of 1080p. The damage: flipped, lost, doubled and overwritten bytes in the container and in packets; the same inside
slices with the checksum put right again, so that it reaches the decoder; settings, slice headers and picture sizes with hostile numbers; slices left out, swapped and repeated.
Where the checksums were on and not put right, every frame that came out was compared with the source.

The most memory for undamaged films of 1080p, tested with pure noise in all six formats, was 678 MB (`libs/ffv1/results/memory.txt`).

The work on this found three faults, which are repaired:

- A slice that failed among eight ended the work of the other seven, whose half-decoded frames then counted as good.
- A wrong picture size in the container, for which there is no checksum, could go unnoticed. Now each slice must also end where its data ends.
- A file of 60 KB that claimed pictures of 16384x16384 took 4.7 GB. Now memory for frames is taken only after their packets were checked, and a packet that is too
  short to hold so many samples is refused. This was found 16 minutes into an hour, which then began again.

A full hour with 1,627,713 files found nothing more. After it the memory limit was changed so that packets count as well, and the hour above is for the build with that change.

A file can still need much memory honestly: 294 KB hold three black pictures of 16000x16000 in 4:4:4, which take `bbffv1` 3.5 s and 754 MB and ffmpeg 3.3 s and 2,324 MB.

What the checksums cannot show: frames at the end of a film whose headers are destroyed so that the container simply looks shorter. Frames that are missing in the middle
leave a gap in the times, and `bbffv1` says so. Files without slice checksums can give wrong pictures after damage, as with any decoder.

## The first gate

One core against ffmpeg on one thread, 24 frames, 16 slices, before anything else was built. For 8 bit ffmpeg used its default coder.
ffmpeg's times are its processor time without that for reading the raw frames.

| Clip | Encode | Decode | Size |
|---|---|---|---|
| `crowd_run`, 8 bit 4:2:0 | 2.42 times as fast | 1.03 | +0.4 % |
| `park_joy`, 8 bit 4:2:0 | 2.41 | 1.15 | -0.1 % |
| `old_town_cross`, 8 bit 4:2:0 | 2.16 | 1.12 | +0.7 % |
| `crowd_run`, 10 bit 4:2:2 | 3.57 | 2.14 | +1.1 % |
| `park_joy`, 10 bit 4:2:2 | 3.51 | 2.09 | +1.0 % |
| `old_town_cross`, 10 bit 4:2:2 | 3.74 | 2.23 | +1.5 % |

The gate asked for 1.2 times in 8 or 10 bit. Decoding here means each program's own files; the fast decoder for ffmpeg's 8 bit files came later.

**Blood's own FFV1 package or a new one?** A new one, because it encodes 2.0 to 2.4 times and decodes 1.2 to 1.6 times as fast, with files 2 % smaller. Blood's package codes one value after the other on one core:

| `crowd_run`, 24 frames, one core | Encode | Decode | Size |
|---|---|---|---|
| 8 bit 4:2:0: Blood's package | 1.12 s | 1.58 s | 42.9 MB |
| 8 bit 4:2:0: `bbffv1` | 0.56 s | 1.28 s | 41.9 MB |
| 10 bit 4:2:2: Blood's package | 2.48 s | 3.14 s | 72.1 MB |
| 10 bit 4:2:2: `bbffv1` | 1.04 s | 1.98 s | 70.6 MB |

It can do more than this one: grey, RGB, transparency, 12 and 16 bit. The new code was written from the standard.

ffmpeg does use the range coder for everything above 8 bit. With `-coder 0` and 10 bit it writes exactly the same number of bytes, and
MediaInfo names the range coder. For 8 bit the default is the Golomb-Rice coder.

## How it works

**Eight slices side by side.** A range coder has to finish one value before it can start the next, so a single slice cannot be hurried. But slices do not depend
on each other. `bbffv1` runs eight coders in one vector register, one for each slice, without a branch per value. All three fast parts do this:
the range encoder (`encode.blood`), the range decoder (`lanes.blood`) and the Golomb-Rice decoder (`rice.blood`).

**The encoder splits the work.** One pass turns samples into binary values with their states and moves all 32 states of a context on with a few vector instructions.
The second pass codes those values. For this the encoder uses its own table of state steps, which has only 16 different steps. A file of version 3 carries its table, so every decoder follows.

**States that do not start in the middle.** Each slice of each frame starts to learn anew, which costs 2 to 3 % of the size. The standard lets a file
name starting states. `bbffv1` writes some that fit most pictures: 16 rows of 32 numbers, chosen by how rough the surroundings of a sample are.
They come from frames of other clips than the ones for speed; `libs/ffv1/tools/start_states.c` makes the table. This brought the size level with ffmpeg's at no cost in time.
They take 7.5 KB, once per file.

**All cores.** Each worker takes the next frame, or as many frames as fill eight places, and hands in the result. Whoever finds the next piece in order writes it. Where
all frames build on the first one, workers follow single slices instead.

`bbffv1` always uses the range coder for writing, also in 8 bit. In this form it is faster than ffmpeg's Golomb-Rice coder. The price is that
ffmpeg needs longer to decode such an 8 bit file than one of its own (see the table).

## Use

```
bbffv1 encode --size 1920x1080 --rate 25 --format yuv422p10 master.yuv -o master.mkv
ffmpeg -v error -i master.mov -f rawvideo -pix_fmt yuv422p10le - | bbffv1 encode --size 1920x1080 --rate 25 --format yuv422p10 - -o master.mkv
bbffv1 decode master.mkv -o - | ffmpeg -f rawvideo -pix_fmt yuv422p10le -s 1920x1080 -r 25 -i - ...
bbffv1 probe master.mkv
```

`encode` always writes version 3 with key frames only and slice checksums, as archives do. `--slices N` sets the number of slices (default 16, more for very large pictures, fewer for tiny ones),
`--threads N` the number of workers. The new file is written as `OUT.mkv.part` and gets its name when it is complete. The exit status is 0 when done, 1 when refused or damaged, with a message, and 2 for wrong use.

`decode` stops at the first damaged frame, names it, and ends with status 1. All frames before it are written.

## What is refused or left out

Refused with a message:

- FFV1 of versions 0, 1, 2 and 4, RGB, grey, transparency, and other depths than 8 and 10 bit
- Golomb-Rice coding above 8 bit, more than 256 slices, and pictures with a side above 16,384
- raw input with samples above 10 bits, or that ends in the middle of a frame; then no file is left behind
- Matroska tracks that are compressed or encrypted (header stripping works), and other containers than Matroska

Left out by `encode`, because raw frames do not say it: colour space, aspect ratio, sound. Pictures are marked as progressive, so interlaced films lose that mark, though no sample. If sound or colours matter, `ffmpeg -i new.mkv -i old.mov -map 0:v -map 1:a -c copy` and its options for
colours can add them without encoding again. `decode` gives the frames in order and does not use their times; a film with changing frame rate loses them.

## What is not known

- How much faster 8 bit could be. `bbffv1` reads Golomb-Rice files three times as fast as its own range-coded ones, so writing that form as well would be the next step. It would also end the slower decoding by ffmpeg.
- Speed on other processors. The code needs AVX2 (the default of Blood on x86-64). Nothing was measured on ARM or on more than 4 cores.
- Whether ffmpeg built by hand for this processor would be faster. The one of the system was used.
- How other decoders than ffmpeg handle files with starting states. The standard has them (RFC 9043, 4.2.15), and MediaInfo reads the files, but only ffmpeg 6.1.1 was tested as a decoder.
- Noise, titles and grain differ between films. Six clips are few.
- 10 bit clips in 4:2:2 were made from 8 bit sources of four times the size. `boat` is a real 10 bit recording, but it was used only for the size.

## Faults found in Blood

None in the compiler or the standard library.

## How the results were made

From the top directory:

```
libs/ffv1/bench/setup.sh
blood test libs/ffv1
blood lint ffv1
blood build ffv1.main -o bbffv1
blood build ffv1.trial.main -o trial
libs/ffv1/bench/clips.sh media 96
python3 libs/ffv1/bench/more_clips.py media states
python3 libs/ffv1/bench/gate.py ./trial media /dev/shm/w 1 crowd_run_8_420 park_joy_8_420 old_town_cross_8_420 crowd_run_10_422 park_joy_10_422 old_town_cross_10_422
python3 libs/ffv1/bench/opponent.py media /dev/shm/w crowd_run_10_422:36 crowd_run_8_420:72
python3 libs/ffv1/bench/speed.py ./bbffv1 media /dev/shm/w speed.jsonl 10 encode:CLIP decode:CLIP ... long:crowd_run_10_422
python3 libs/ffv1/bench/speed.py ./bbffv1 media /dev/shm/w sizes.jsonl 1 sizes:CLIP ...
python3 libs/ffv1/bench/report.py speed.jsonl sizes.jsonl
python3 libs/ffv1/tools/interop.py ./bbffv1 /dev/shm/w
python3 libs/ffv1/tools/hostile.py ./bbffv1 /dev/shm/w 3600 78
libs/ffv1/tools/memory.sh ./bbffv1 /dev/shm/w
clang -O2 libs/ffv1/tools/start_states.c -o start_states && ./start_states states/*.yuv
```

The gate ran with an early version of the code, everything else with the final one. The branch was brought up to date with main after that. Compared function by
function, only the check that input and output are different files has other machine code since. Raw results are in `libs/ffv1/results/`.

The commands that were timed, with `RAW` for `-f rawvideo -pix_fmt yuv422p10le -s 1920x1080 -r 50 -i in.yuv` (8 bit: `yuv420p`):

```
bbffv1 encode --size 1920x1080 --rate 50 --format yuv422p10 in.yuv -o out.mkv
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 30 out.mkv                      10 bit
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 16 -coder 2 out.mkv             10 bit
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 16 -threads 4 out.mkv           10 bit
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 4 -threads 4 out.mkv            8 bit
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 4 -threads 8 out.mkv            8 bit
ffmpeg -nostdin -v error -y RAW -c:v ffv1 -level 3 -g 1 -slicecrc 1 -slices 9 -threads 8 out.mkv            8 bit

bbffv1 decode in.mkv -o /dev/null
ffmpeg -nostdin -v error -y -threads 5 -i in.mkv -f null -
ffmpeg -nostdin -v error -y -threads 8 -i in.mkv -f null -
ffmpeg -nostdin -v error -y -threads 4 -thread_type slice -i in.mkv -f null -
```

## Clips

From https://media.xiph.org/video/derf/, none of them in this repository.

| Clip | Source and terms | Used for |
|---|---|---|
| `crowd_run`, `park_joy`, `old_town_cross` | SVT High Definition Multi Format Test Set, Sveriges Television AB: free to distribute without charge together with its document, for developing, testing and presenting technology standards | speed, sizes, gate |
| `ducks_take_off`, `in_to_tree` | the same | starting states |
| `ed` | Elephants Dream, Blender Foundation, CC BY 2.5 | sizes, starting states |
| `aspen` | NTIA, through Xiph's collection, which believes it to be freely redistributable | sizes, starting states |
| `boat` | Netflix El Fuente, CC BY-NC-ND 4.0 | sizes, starting states |
| `blue_sky` | Technical University of Munich, through the same collection | starting states |
| drawings with noise | made by ffmpeg (`testsrc2`, `noise`) | exactness, damaged files |

## Sources

RFC 9043 (FFV1) and RFC 9559 (Matroska). FFmpeg's source was not read. ffmpeg, ffprobe, MediaInfo and mkvmerge were run to compare.
