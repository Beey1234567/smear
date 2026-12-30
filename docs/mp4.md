# Reading, cutting and joining MP4 in Blood

`libs/mp4/` is an MP4 and MOV reader with a small writer, in plain Blood v0.0.25. Its tool is `bbmp4`.

1. It works: `probe`, `cut`, `audio`, `join` and `pack` handle ordinary and fragmented files with H.264, HEVC and AAC.
2. **Copying 2.2 GB is faster than before, but not on every file system by as much as was wanted.** On ext4, `cut` takes 0.47 times as long as the old program, `pack` 0.67 and `join` 0.71 (goal 0.5).
3. Against the fastest ffmpeg command found, the three take 0.44 to 0.50 times as long: twice as fast. The goal was three times. The limit is the speed of the memory, not the program.
4. On XFS and Btrfs nothing is copied any more: 6 to 25 ms for 2.2 GB, where ffmpeg needs 2.6 to 5 s.
5. `pack --in-place` moves the headers to the front of the same file of 2.2 GB in less than 0.1 s on ext4 and XFS. It was killed at every step 724 times and its disk lost power at 233 different writes: every file came out right.
6. Sound of fdkaac and iTunes that gives its delay only in the item `iTunSMPB` no longer starts 46 ms late after `cut`, `audio` and `join`. This is the one change of results; on ext4 every other output is the same byte for byte.
7. Joining 2, 10 and 100 files keeps every packet, and sound and picture stay together: 0.0 s apart at the end.
8. Files that were cut off can be read: on all eight in the set the complete packets are the ones that ffprobe finds.
9. Damaged files: an hour with 93 million inputs through all six jobs, `pack --in-place` among them, found no crash, hang or waste of memory.
10. Packet lists of 180 files: 115 equal to ffprobe's in every field, 60 different with a reason, 1 without, 4 refused.
11. Not possible: joining files with different settings, and saving a file whose headers were never written.
12. No fault in Blood itself was found; four properties of it that cost time are listed below.

## Results

The limits were set before the work. The first table is about copying large files, the work of 28 December 2026. The
second is about joining, packing and incomplete files, the third about reading and cutting; their times are those of
the programs of that time.

| Check | Limit | Result | |
|---|---|---|---|
| Earlier checks of this page, tests of the packages that use `libs/mp4/` | same results | 694 files in 6 jobs: the same bytes, messages and exit status in 4,156 of 4,164. The other 8 are the wanted change, in the two files with `iTunSMPB`. All reports of the check scripts are the same, also on XFS. After the merge with main: 562 generated files, no difference | pass |
| `cut` 220 s, `join`, `pack` of 2.2 GB, against the old program | at most 0.5 times the time; above 0.83 the old code stays | 0.47, 0.71, 0.67 | `cut` met, the others **missed**, none near the stop line |
| The same against the fastest ffmpeg copy | at most 0.33 times | 0.44, 0.47, 0.50 | **missed** |
| The same until the data is on the disk, against the old program | not slower | 0.83, 0.73, 0.88 times the time | pass |
| The same where blocks can be shared | at most 0.1 s | XFS 8, 13 and 6 ms; Btrfs 25, 16 and 22 ms | pass |
| Small jobs against the old program | at most 1.05 times the time | cut 10 s 0.58, sound 0.86, list 0.99, files of 1 MB 0.66 to 0.68 | pass |
| Memory | at most 100 MB | 5.3 MB for the jobs with 2.2 GB (before: 8.1 MB) | pass |
| Damaged files, 1 hour, all commands | no crash, no hang over 5 s, under 256 MB | 93.25 million inputs in memory and 138,038 with the real program: none of these; slowest 0.85 s, at most 42 MB. Of the files made to waste time and memory one takes over 5 s, for copying 5 GB (see below) | pass |

The next table is about joining, packing and incomplete files.

| Check | Limit | Result | |
|---|---|---|---|
| Join 2, 10 and 100 files: H.264 and HEVC with AAC and B-frames, ordinary and fragmented | same packets, no errors in ffmpeg, at most 1 audio frame apart at the end | 12 of 12 right, 0.0 s apart, every frame decoded | pass |
| Join to 2 GB | at most 1.2 times the time of ffmpeg's concat with `-c copy` | 0.65 s against 1.55 s, 0.42 times | pass |
| `pack` of 2 GB | at most the time of `ffmpeg -c copy -movflags +faststart` | 0.90 s against 4.03 s, 0.22 times; from fragments 1.03 s against 6.39 s, 0.16 times | pass |
| The seven files that were cut off, and an eighth | complete packets equal to ffprobe's, or explained | 4 equal, 4 explained, none wrong | pass |
| Damaged files, 1 hour, all commands | no crash, no hang over 5 s, under 256 MB | 158 million inputs without one, at most 100 MB, and 212 MB for the files made to waste memory | pass |
| Earlier results | not worse | see the second table | pass |

The third table:

| Earlier check | Limit | Before | Now | |
|---|---|---|---|---|
| Packet list equal to ffprobe's, 40 files or more | supported files equal, differences explained | 111 equal, 56 explained, 1 not covered by a rule, 12 refused | 115 equal, 60 explained, the same 1, 4 refused | partly met |
| Listing 100,000 packets or more | at most ffprobe's time | 24.3 ms | 22.1 ms for 258,751 packets; ffprobe 1001 ms | pass |
| Cut 220 s of a 2 GB file | at most 1.2 times ffmpeg's time | 0.76 s | 0.74 s; ffmpeg 1.06 s | pass |
| Cut 10 s of it | | 34 ms | 37 ms; ffmpeg 132 ms | |
| Sound of it | at most 1.2 times ffmpeg's time | 14 ms | 12 ms; ffmpeg 465 ms | pass |
| Output of cut and sound | no ffprobe errors, same packet hashes, within one audio frame | generated 186 right; FATE 356 right, 6 not | generated 186 right; FATE 370 right, the same 6 not | pass on the support list, with one damaged source |

The first of these checks is still partly met. The limit asks that all supported files are equal, and some are not:
they differ from ffprobe in a field such as the duration. The section on packet lists gives the reason for each kind.

These are Linux numbers, and the Mac was measured with the program before the work on copying. On a Mac with an M4 listing is 44 times as fast as ffprobe, `pack` takes 0.48 and joining 0.83 times
as long as ffmpeg: [linux-tools-on-mac.md](linux-tools-on-mac.md).

### How the times of the second and third table were taken

Medians of ten runs after one to warm up, on a virtual machine with 4 AMD EPYC cores and 8 GB of memory,
Ubuntu 24.04, ffmpeg 6.1.1. The programs take turns, and the one that starts changes. Before each run the old
output is removed, written data is flushed, and the input is read into memory, for all programs alike; it was
completely in the page cache before every run, except where the table says otherwise. The column "before" is the
program without `join` and `pack`, in the same runs.

| 2.2 GB | bbmp4, median (range) | ffmpeg, median (range) | Ratio |
|---|---|---|---|
| Join ten files | 0.65 s (0.51 to 0.96) | 1.55 s (1.23 to 1.83) | 0.42 |
| Join, until the data is on the disk | 1.34 s (0.99 to 1.53) | 2.04 s (1.76 to 6.48) | 0.66 |
| Pack, headers at the end | 0.90 s (0.56 to 1.33) | 4.03 s (1.46 to 7.68) | 0.22 |
| Pack, until the data is on the disk | 1.31 s (1.19 to 1.60) | 7.11 s (6.38 to 8.78) | 0.18 |
| Pack, fragments | 1.03 s (0.58 to 1.41) | 6.39 s (5.59 to 8.26) | 0.16 |
| Pack, fragments, until the data is on the disk | 1.11 s (0.92 to 1.31) | 2.56 s (1.75 to 4.05) | 0.43 |

The machine shares its disk and processors with others, and the times vary by a factor of up to five. In the row
"Join, until the data is on the disk" the input was sometimes only 87 percent in memory. ffmpeg won no comparison.
It writes the whole file and then moves the media data to make room for the headers; `pack` knows the size of the
headers first and writes once. The earlier report came from a faster machine and
had 12.8 ms for the listing, so only times from the same runs can be compared.

## Moving large files

This part is about jobs that move gigabytes: `cut` of a long piece, `join` and `pack`. Everything here is measured on Linux.

### Times

Medians of ten runs after one to warm up, with the range, on a virtual machine with 4 AMD EPYC cores and 8 GB of memory, Ubuntu
24.04 with Linux 7.0, ffmpeg 6.1.1. The programs take turns, and the one that starts changes. Before each run the old output is removed,
written data is flushed, and the input is read; it was completely in the page cache before every run on ext4. "Old" is the program before this work.

To the disk (ext4):

| 2.2 GB | bbmp4 | Old | ffmpeg | ffmpeg, large writes | `cp` of the file |
|---|---|---|---|---|---|
| Cut 220 s | **0.90 s** (0.74 to 1.44) | 1.92 s (1.07 to 3.10) | 2.15 s (1.63 to 2.87) | 2.07 s (1.62 to 2.50) | 1.46 s (1.18 to 1.75) |
| Join ten files | **1.18 s** (0.84 to 1.92) | 1.66 s (1.01 to 3.64) | 2.75 s (1.63 to 3.09) | 2.54 s (1.59 to 3.18) | 1.35 s (1.00 to 3.41) |
| Pack | **0.87 s** (0.75 to 0.96) | 1.31 s (1.04 to 1.90) | 1.75 s (1.45 to 2.28) | 1.95 s (1.33 to 2.37) | 1.45 s (1.10 to 1.54) |
| Pack, fragments | **0.69 s** (0.61 to 0.79) | 1.15 s (0.91 to 1.47) | 1.47 s (1.21 to 2.16) | | |

Until the data is on the disk:

| 2.2 GB | bbmp4 | Old | ffmpeg | ffmpeg, large writes | `cp` of the file |
|---|---|---|---|---|---|
| Cut 220 s | **1.32 s** (1.07 to 1.54) | 1.58 s (1.35 to 2.55) | 1.57 s (1.25 to 1.92) | 1.57 s (1.23 to 1.94) | 1.65 s (1.34 to 2.19) |
| Join ten files | **1.74 s** (1.26 to 2.02) | 2.40 s (1.39 to 2.95) | 2.21 s (1.61 to 3.17) | 2.22 s (1.70 to 3.39) | 2.64 s (2.29 to 4.67) |
| Pack | **1.52 s** (1.41 to 1.76) | 1.73 s (1.42 to 2.42) | 1.64 s (1.39 to 1.83) | 1.69 s (1.43 to 1.84) | 1.68 s (1.43 to 1.84) |

Into a file system in memory (tmpfs), which leaves the disk out:

| 2.2 GB | bbmp4 | Old | ffmpeg, the fastest | `cp` of the file |
|---|---|---|---|---|
| Cut 220 s | **0.51 s** (0.44 to 0.65) | 0.69 s (0.58 to 0.81) | 0.68 s (0.55 to 0.73) | 0.73 s (0.64 to 0.84) |
| Join ten files | **0.73 s** (0.54 to 1.03) | 0.91 s (0.67 to 1.46) | 1.31 s (1.23 to 1.62) | 1.85 s (1.07 to 3.26) |
| Pack | **0.68 s** (0.64 to 0.86) | 0.96 s (0.66 to 1.36) | 0.84 s (0.76 to 1.21) | 0.92 s (0.74 to 1.23) |

On file systems that share blocks, in image files of 9 GB on the same disk. The old program and ffmpeg write everything twice there, into
the image and onto the disk below, so only the first and the last column say much:

| 2.2 GB | bbmp4 | Old | ffmpeg | `cp --reflink=always` of the file |
|---|---|---|---|---|
| XFS: cut, join, pack, fragments | **8, 13, 6, 11 ms** (at most 29) | 2.2, 3.5, 2.0, 2.9 s | 2.7, 5.0, 2.6, 3.7 s | 4, 8, 3, 5 ms |
| Btrfs: cut, join, pack, fragments | **25, 16, 22, 13 ms** (at most 42) | 2.4, 3.5, 2.5, 2.9 s | 2.9, 3.6, 3.1, 4.4 s | 30, 19, 23, 20 ms |

Small jobs:

| | bbmp4 | Old |
|---|---|---|
| Cut 10 s of 2.2 GB (ffmpeg 159 ms) | 43 ms (35 to 59) | 73 ms (57 to 120) |
| Sound of 2.2 GB, 100 runs | 18.6 ms (14 to 44) | 21.7 ms (13 to 33) |
| List of 258,751 packets, 100 runs | 27.9 ms (17 to 55) | 28.1 ms (18 to 44) |
| 1 MB: cut, pack, join, 100 runs each | 6.3, 6.3, 10.2 ms | 9.6, 9.5, 15.0 ms |

**How sure this is.** The machine shares its disk, memory and processors with others, and it changes its speed by a factor of two within an hour.
Only programs that took turns can be compared. In another set of runs the same evening, `pack` was 0.49 times as long as the old program,
and in tmpfs, where the disk plays no part, the three jobs were 0.71 to 0.81 times as long. The new code uses more processor time for a shorter wait:
1.9 to 2.2 s instead of 1.2 to 1.6 s for 2.2 GB.

**Why it is not three times as fast as ffmpeg.** That would be 0.6 to 0.85 s. Every byte has to be read from the page cache and written to it, and Linux clears each
new page before that. The four cores of this machine together copy about 4 GB/s in memory, so 2.2 GB take at least 0.5 s if nothing else is done, and `bbmp4` needs
0.7 to 1.2 s with everything. No way was found to get closer by copying. Only not copying is much faster, and that needs a file system that can share blocks.

**The best ffmpeg command** was looked for among seven: larger reads and writes, a small probe, no flushing, and for `pack` the option `-moov_size`, which leaves
room for the headers in front. Only the last one matters: with it ffmpeg packs in 1.75 s, with the usual `+faststart` in 3.25 s, because that writes the file twice.
Without knowing the size of the headers before, one has to guess it.

### Where the time went

The old program read 4 MB, wrote 4 MB, and so on, on one thread. For `pack` of 2.2 GB:

| Part | Finding |
|---|---|
| Processor time | All of it is spent in the kernel, 0.03 s in the program itself. By `perf`: 33 % copying out of the page cache, 25 % copying into the new file's pages, 21 % clearing those pages before. |
| System calls | 518 writes and 525 reads. Their number does not matter; what they copy does. |
| Memory | The limit. One thread copies 1.8 to 2.2 GB/s from memory to memory, four together 3.9 to 4.4 GB/s. |
| Size of the pieces | 4 MB does not fit into the second cache (1 MB per core), so each byte goes to main memory and back once more. In memory (tmpfs) the same copy takes 2.4 s with 4 MB, 1.6 s with 1 MB, 1.4 s with 256 KB and 1.25 s with 128 KB. |
| Writing | Linux lets only one thread at a time write to a file. Writing 2.2 GB takes 1.26 s even when nothing is read, and 57 % of that is clearing new pages. Reading takes 0.50 s on one thread and 0.20 s on four. |
| Disk | About 0.8 GB/s. From about 1 GB of data that is not on the disk yet, the kernel holds the writer back, so every job of 2.2 GB waits for the disk a little, and the times spread widely. |

### What was changed

1. **Pieces of 128 KB** that end at multiples of 128 KB in the new file. This is in the common code, so `bbhls` has it too. It gives about half of the gain.
2. **Four threads**, each with stripes of 32 MB, for jobs from 64 MB on. Alone this helps little, because the threads wait for each other when they write.
3. **Pages first.** The new file gets its full size at once. Then each thread reads the empty place where its next piece goes. That makes the pages, on all threads at once, and the write only fills them. Each thread opens the new file for itself: only then does the kernel see that it reads one piece after the other, and make large pages. In a test program the job took 1.85 s in the old way, 1.32 s with threads alone and 0.86 to 0.90 s with this.
4. **Shared blocks** on XFS and Btrfs. There two files can have the same blocks on the disk, and nothing is copied (`FICLONERANGE`). That needs places that are aligned in the same way in both files, so the layout is chosen for it: a `free` box fills the headers up to a multiple of 4096 bytes, and up to 4095 unused bytes lie in front of each stretch of 1 MB or more. Whether the file system can do it is tried with one block. Where it cannot, or from another disk, the data is copied, and the file has the same bytes as before.

On ext4 the new files are the same as those of the old program, byte for byte. On file systems that share blocks they are up to 0.4 percent larger, with the same packets.

Threads and calls of the kernel need rights that a package must be given by everyone who uses it. So `mp4` itself has neither: `write_file_wide` and `pack_wide` ask for them, and the older `write_file` and `pack` work as before. The commands `bbmp4` and `bbmkv` are packages of their own (`libs/mp4/cli`, `libs/mkv/cli`), and the Linux calls are in `libs/mp4/disk`. On other systems than Linux the plain path is taken.

An old fault in the shared code was found on the way and repaired. `Pour.finish`, which `bbhls mp4` uses, leaves room for the headers in front of the media
data. If they ended 1 to 7 bytes before the end of that room, no `free` box fitted, and all places in the tables were wrong by these bytes. With
headers of any length that happens in about one of 600 files over 16 MB. A test covers it.

What brought nothing (`libs/mp4/tools/copy_ways.c` has all the ways that were tried):

- More or fewer threads than four, stripes of 1, 8 or 128 MB, pieces of 64 or 256 KB: within the noise.
- Copying inside the kernel (`copy_file_range`, `sendfile`): as fast as small pieces on one thread, and no faster with more threads.
- Mapping the input or the new file into memory: slower.
- Writing past the page cache (`O_DIRECT`): 3.3 to 5.2 s, the speed of the disk.
- Starting the writing to the disk early (`sync_file_range`), on one thread: 2.7 s against 1.9 s. `RWF_DONTCACHE`: 2.0 to 2.4 s.
- A lock in the program instead of the kernel's: less processor time, but not faster.
- Reserving the space first (`fallocate`): within the noise.

## Pack in place

`bbmp4 pack FILE --in-place` changes the file itself. ext4 and XFS can insert room at the start of a file without moving its data on the disk.
The headers go there, so nothing of the media data is copied: three runs each with 2.2 GB took 46 to 86 ms on ext4 and 45 to 64 ms on XFS. One earlier run on ext4 took 0.31 s. Most of it is
waiting for the disk to confirm the steps, so it depends on the disk.

The option must be asked for, because it changes the only copy of the file. Every step is on the disk before the next one starts:

1. A note, `FILE.bbmp4-pack`, is written beside the file. It has the plan and the new headers, with a checksum.
2. Room is inserted at the start, and the note says so.
3. Space on the disk is reserved for the room, and the new headers are written there. If the disk is full, the room is taken out again.
4. The old headers are cut off, or become a free box if something follows them.
5. The note is removed.

A run that is stopped leaves the file as it was, or finished, or in between with the note. **In between, players cannot read it; the same command run
again puts it in order.** The note tells how: before step 2 is confirmed the room is taken out, afterwards the work is completed.

| Test | Result |
|---|---|
| Killed when entering each system call, on ext4 and XFS, with headers last and with a box behind them; then run again | 188 kills: 94 left the old file, 44 the new one, 50 one in between. All had the right bytes after the next run |
| The repair itself killed at each call, from every state in between | 354 kills, all right |
| The way back when the disk is full, killed at each call | 182 kills, all right |
| Loss of power after every single write to the disk, recorded by `dm-log-writes` | 119 cuts with an ordinary file, 114 with a file in 8,658 pieces while another program keeps flushing. 35 hit the disk while the room was only partly inserted. All right |
| Room partly inserted, made by hand at 41 places, on both file systems | 82, all right |
| 41 disks that are nearly full, on both file systems | 76 packed, 6 left with every byte as before |

Two faults were found this way and repaired. If only the size of the file had changed when the power failed, the repair refused to work. And space that is
reserved but not written counts as data once anybody has read it, for example a player that tries the broken file; then the repair no longer found the room.

Refused, and the file is not touched: file systems that cannot insert room (Btrfs, tmpfs, everything on macOS), files with holes, files with
a second name (hard link), fragments, files that were cut off, and what `pack` refuses. If the headers are in front already, nothing happens.
What is not covered: another program that writes to the file at the same time. A lock keeps a second `bbmp4` away, but not others.

## Join

`bbmp4 join A B ... -o OUT` puts files one after the other without encoding.

Each file starts where the longest track of the file before it ended, for sound and picture alike. The place is
counted from the start of the new file, not from the packet before, so differences between the lengths of the
tracks do not add up. The 100 files of the test have lengths from 0.9 to 2.9 s, and in each of them sound and
picture end at different moments.

`check_join.py` compares the MD5 of every packet with the sources, takes the time by which each packet moved, and
decodes the new file. If a file is in step, sound and picture of each part moved by the same time.

| Files | Result |
|---|---|
| 2, 10 and 100 files, H.264 and HEVC, ordinary and fragmented | 12 of 12 right, 0.0 s apart |
| Ordinary files and fragments in turns; another time scale | right, 0.0 s apart |
| 29.97 frames with 44,100 Hz, 15 files | right, 0.000011 s apart at the end |
| Files that ffmpeg cut between keyframes | right, 0.0 s apart |
| Every generated file joined to itself | 47 of 48 right, 1 explained, at most 0.0213 s apart |
| Every FATE file joined to itself | 98 right, 10 explained, 2 not right, 19 refused, 3 that ffprobe cannot list |

The 0.0213 s, one audio frame, are in `frag_dash_short.mp4`, where ffprobe marks a hidden packet differently
(see "Hidden flag" below). The explained ones:

- `trim_edit_list_hevc.mp4` begins with an open group of pictures. HEVC cannot decode such a start behind another
  file. ffmpeg's own join gives the same messages. `join` warns about it.
- Nine FATE files with AAC or ALS sound give decoder messages when they follow each other. ffmpeg's own join of them
  gives the same messages.
- In `mpegh_layout16.mp4` ffprobe reads the keyframe flags from the sound data and not from the tables.

The two that are not right for the script:

- `frag-recording-negative-cts.mov`: ffprobe moves the second half of the source by 0.08 s and the first half not
  (see "Constant shift" below).
- `mp4-init-nonkeyframe.mp4`: ffprobe lists a last picture that the edit list does not show and does not mark it
  as hidden. `join` leaves it out. The other packets are the same.

What happens where two files meet:

- Sound encoders put packets in front that only warm the decoder up, and cut files can have hidden pictures from
  the keyframe on. In the first file an edit list hides them. In later files they get the last ticks before the first
  shown packet, so they take no time: each lasts one tick, a millionth of a second or less for pictures. A
  program that counts decoded frames counts them.
- A later file keeps at most four hidden sound packets. More are of no use to a decoder.
- A program that decodes the sound and ignores all times gets one more frame of sound (1,024 samples for AAC) for each file.

Files must fit together: the same number of tracks of each kind, codec, size, rotation, sample rate, channels
and decoder settings, byte by byte. Bit rates and the encoder's name may differ, and so may time scales. The nine
test files that do not fit are refused, for example with "the sound has 44100 samples in a second and not 48000".

## Pack

`bbmp4 pack FILE -o OUT` writes an ordinary file with the headers in front.

- An ordinary file keeps every byte, except the places of the packets in its tables. The length stays the same,
  unless the places need 64 bits now or the file shares blocks with the source (up to 4,103 bytes more). Edit lists, titles, time code and unknown boxes stay.
- A file in fragments or one that was cut off gets new tables. Picture, sound, text and other tracks are kept
  with all packets, and every edit. If a recording in fragments starts late, for example at the time of day, the
  new file starts at zero.
- Refused: encryption, HEIF items and other data that boxes find by its place in the file (`iloc`, `saio`), and
  tables that name packets inside the headers.

`check_pack.py` compares MD5, size, flags and times of every packet with the source, looks at the order of the
boxes and decodes the new file.

| Files | Right | Explained | Not right | Refused | ffprobe lists nothing |
|---|---|---|---|---|---|
| 48 generated | 46 | 2 | 0 | 0 | 0 |
| 132 from FATE | 112 | 1 | 1 | 15 | 3 |
| 96 generated files, cut off after 30 and 70 percent | 26 | 4 | 0 | 66 | 0 |

"Explained" are keyframe or hidden flags that ffprobe reads differently from ordinary files and fragments. The one
that is not right is again `frag-recording-negative-cts.mov` with the shift of its second half. The 66 refused ones
have their headers at the end, so the cut took them away. The joined file and both packed files of 2.2 GB have the
same stream hashes as the source (`results/big_hashes.txt`).

## Files that were cut off

If the headers are there and media data is missing, `probe` lists the packets that are completely in the file and
prints `"incomplete":true`, and for each track how many are `"missing"`. The duration and the frame rate are still
those that the headers give. `cut`, `audio`, `join` and `pack` use what is there and print a warning.

| File | Complete packets, bbmp4 and ffprobe | Missing | |
|---|---|---|---|
| `wwwq_cut.mp4` | 272 | 849 | explained: keyframe flag |
| `two_first_slice.mp4` | 34 | 187 | equal |
| `displaymatrix.mov` | 33 | 675 | explained: duration of one packet |
| `white_zombie_scrunch-part.mov` | 65 | 643 | explained: duration of one packet |
| `mpegh_layout16.mp4` | 4 | 284 | explained: keyframe flag, duration |
| `clip43qt3-hi.mov` | 1694 | 6476 | equal |
| `mp4-with-mov-in24-ver.mp4` | 0 | 128,240,646 | equal |
| `faststart-4gb-overflow.mov` | 0 | 48 | equal |

ffprobe stops at the first missing packet of any track. It was therefore asked for one track at a time. It also
lists the rest of a packet at the end of the file and marks it as damaged (flag `C`); `bbmp4` leaves that out,
because a part of a packet is no packet. Of the 96 generated files that were cut off, 30 still have their headers:
7 are equal and 23 explained.

`pack` saves five of the eight. Two have no complete packet, and `clip43qt3-hi.mov` has old QuickTime sound that can
only be listed. If a recording in fragments ends exactly between two fragments, nothing shows that something is
missing, and `probe` calls it complete. A file without its `moov` box is refused; the message says that the list of
packets was lost. It cannot be made again without knowledge of the codec's settings.

## Where the packet lists differ

`compare.py` sorts the differences by rule, and a rule only applies if everything else in the track is equal.
"Apple" means the page of that name in the QuickTime File Format. A track can have two causes.

| Cause | Tracks | Explanation |
|---|---|---|
| Duration | 47 | `bbmp4` prints what the stts or trun box says (Apple, "Time-to-sample atom"; "Composition offset atom": the last frame shown keeps its decode duration). ffprobe leaves out or replaces some: the last packet ends with the edit or the media, the first of a fragment has none, and a field-coded picture gets half. In the 573 such packets of the complete files, 532 have the distance to the next decode time that ffprobe itself prints, 39 are last packets, and 2 lie where fragments overlap or leave a gap. |
| Constant shift, fragments | 4 | The composition offsets are negative. A composition time is the decode time plus the offset, which can be negative (Apple, "Composition offset atom"), so the first picture is at 0. ffprobe adds the largest negative offset to all pictures of the fragments, but not to the sound. |
| Constant shift, edit lists | 3 | The edit list maps a time in the movie to a time in the media (Apple, "Edit list atom"), not to a picture. ffprobe moves it to the nearest picture. `bbmp4` uses the exact number. |
| Unseen packets | 10 | Both tools list the same shown packets. They differ in how many hidden ones around an edit they add. |
| Hidden flag | 5 | A packet that ends before the edit starts is outside the part of the media that the track uses (Apple, "Edit atom"); ffprobe does not mark it in `frag_dash_short.mp4`, and in two files its moved edit start (above) changes one packet. In two files whose fragments overlap in time, ffprobe hides the overlap; no such rule is known here, but see the note on ISO/IEC 14496-12 below. |
| Keyframe flag | 5 | `bbmp4` prints the sync sample table, which marks the keyframes (Apple, "Sync sample atom"), or the sample flags of a fragment. ffprobe also looks into the H.264 and MPEG-H data. In `attachment631-small.mp4` the table is wrong and ffprobe is right about the picture. |
| PCM | 3 | One sample is one packet, as in the tables. ffprobe joins about 1024. First byte, last byte and total are equal. |
| Not a track | 2 | Cover art. ffprobe lists it as a stream; it is metadata, not a track. |
| ffprobe lists nothing | 3 | ffprobe 6.1.1 cannot open the AAC variant. |

No rule fits `mov_neg_first_pts_discard_vorbis.mp4`: ffprobe moves the start of the edit by 568 samples to a
packet border and drops earlier hidden packets. Vorbis is not on the support list.

`probe` lists hidden packets with `"hidden":true`. For sound these are all packets before the start; for
pictures, those from the last keyframe before the start. Packets after the last one shown are not listed.
Decode times are lowered by the largest negative composition offset, so that none is later than its
presentation time.

The track fields differ from ffprobe's in these cases: `duration` is the length in the mdhd box, without
the edit list; `sample_rate` and `channels` are those of the AAC core when SBR or parametric stereo is not
announced in the header; an encrypted track has the codec `encrypted`.

### Refused files

| Files | Reason |
|---|---|
| `invalid_elst_entry_count.mov` | The edit list claims 189 entries and does not hold them. |
| `demo.m4v`, `mpeg4_sstp_dpcm.m4v`, `reserved-color-tags.m4v` | Not MP4 but bare MPEG-4 video. |

## Cut and sound

`check_cut.py` cuts every file three times and extracts its sound. It compares the MD5 of each packet with the
source, reads the new file with ffprobe, decodes it with ffmpeg, and measures how far sound and picture moved
against each other. The largest shift on the generated files is 0.02 s, in `trim_edit_list.mp4`, and that is
the edit start that ffprobe moves; an AAC frame lasts 0.0213 s.

Six of the FATE jobs are not right for the script:

- `attachment631-small.mp4`, three cuts: its sync table marks pictures that are no keyframes. The cut follows
  the table, so it starts with a picture that does not decode. The packets are the source's.
- `frag-recording-negative-cts.mov`: the constant shift from above, which ffprobe applies only to the
  second half of the source. The new file has the times of the specification.
- `ima-timescale1000-full.mov`, two cuts: IMA ADPCM, not on the support list. The new file has one packet,
  which ffprobe takes for uncompressed sound and gives the size 0.

For 6 more jobs ffprobe cannot list the source, so there is nothing to compare. 146 FATE jobs are refused,
most of them because the file has no sound. The 14 jobs that are new since the earlier report are cuts of files that
were cut off.

How it works:

- A cut starts at the last keyframe at or before `--from` and ends before the first picture at or after `--to`.
- Sound starts at the same moment. One earlier packet comes along for the decoder and is hidden by an edit
  list, so sound and picture are exact to one tick.
- The headers come first. Tables are made new; sample entries are copied.
- The new file gets its name when it is complete. A failure leaves nothing behind.
- Offsets have 64 bits when the new file needs them. A cut of 6.3 GB had the same packet hashes as its source.

### The delay of AAC sound

An encoder puts 1024 to about 5000 samples in front of the sound. The standard's way to say so is an edit list. fdkaac (by default) and iTunes write
only a metadata item, `iTunSMPB` in `moov/udta/meta/ilst/----`, with the delay, the padding at the end and the length. `cut`, `audio` and `join` did
not look at it and wrote an edit list that played the delay, so the sound came 2048 samples late: 46 ms.

They now take the numbers from the item and write them as an edit list. The rules are those of `bbaac decode` (`docs/aac.md`):

| Case | What counts |
|---|---|
| No edit list; delay, padding and length are together exactly the samples in the file | the item |
| No edit list; the numbers do not fit together | the delay, if it is at most 16384 samples and leaves something; the length, if it leaves out no more than that at the end |
| An edit list that starts behind the first sample, or has several entries | the edit list |
| An edit list that starts at the first sample | the item, if its numbers are exactly the samples in the file and the edit list does not leave out more |
| A picture track or a second sound track, fragments, packets of uneven length, a codec other than AAC | the item is left aside |

The samples are counted from the packets themselves. `probe` still shows what the tables say, and `pack` keeps the file with its item.

`check_delay.py` makes AAC files in three modes (item, edit list, both) at 16, 44.1 and 48 kHz, runs five jobs on each, decodes with ffmpeg
and compares with the source. With files of fdkaac (`-G 0`, `1` and `2`), 45 of 45 have the exact length and no shift, and the same packets are heard in all
three modes; before, all 15 jobs with the item alone were 2048 samples late. The same holds with ffmpeg's encoder and an item that the script writes: 45 of 45.
Two FATE files have the item too. `gapless-102400samples_qt-lc-aac.m4a` now has the 102,400 samples of its name (before 105,472), and
`cover_art-Owner-iTunes_9.0.3.15.m4a` the 1,291,715 of its item.

- Not tested: HE-AAC, because the fdkaac of Ubuntu cannot write it. If a track counts other samples than its sample rate says, the item is only used when its three numbers are exactly the samples in the file.
- **An older fault that was left alone:** `cut` of a file with sound only starts at the first packet that is heard. Its decoder misses the packet before, so the first 1024 samples
  (23 ms) are damaged. For files with the item the packet in front now comes along. For files with an edit list the output was not to change.

## Damaged files

`fuzz` damages the headers of small files: edge numbers in
sizes, counts and offsets, flipped bits, changed box types, moved, missing and added bytes. Each input goes
through all commands in memory; `join` also puts it before or behind the undamaged file. Every file that they
write must be readable again and complete. The input depends only on its number, so each one can be repeated. A
fourth worker starts the real `bbmp4` for each input and measures it.

| One hour | Inputs | Ended by | Slowest input | Most memory |
|---|---|---|---|---|
| In memory, three programs | 93,250,000 | time | 74 ms | 42 MB |
| Processes, 7 runs each | 138,038 | time | 0.85 s | 13 MB |

The memory is that of the whole process. The progress files also count what a single input allocates, by
`std.perf.heap_bytes`: at most 128 MB. The 49 files at the start are all generated, 6 of them with the item `iTunSMPB`
(`results/fuzz_copying`). `pack --in-place` runs on a file system in memory there, and must find nothing left to do a second time.
The MKV tool had 3.4 million inputs in one minute on four cores without a fault.

The hour before, for `join` and `pack`, had 158 million inputs from 137 files, those of FATE among them, without a fault (`results/fuzz`).
Short runs before that hour found three faults in the new code, all in `pack` and all fixed before it:

- A track without an `hdlr` box, which says if it is picture or sound, got an empty one that could not be read.
- A damaged table can name a packet that runs from the media data into the headers. Such a packet was torn when
  the headers moved.
- The same with a packet that lies completely inside the headers.

`make_hostile.py` makes 24 files that try to waste time and memory. The largest use of memory is 213 MB. The longest
time is that of a `pack` that copies 5 GB with ten million places: 3.6 to 6.7 s on this machine, and 6.5 to 7.2 s with the old program. The next longest is 2.0 s.

An earlier one, before `join` and `pack`, had 608 million inputs without a fault (`results/fuzz_earlier`). The first
hour of all failed (`results/fuzz_failed`): it found an index outside the table of old Macintosh languages. Before
that hour, four faults were found and fixed: a cut that kept 7 GB in memory, empty boxes that took far more memory
than bytes in the file, and two mistakes with the frame counts of old QuickTime sound.

These limits keep it so: 48 MiB of headers, 256 tracks, 100,000 edits, 750,000 runs in fragments, 400 million
packets to list and 1.5 million packets to copy. The headers of a joined file and of the first one must fit into
the 48 MiB together. `pack` of an ordinary file makes no new list of packets, so the 1.5 million do not apply to it.

## Faults found in Blood

None. The compiler, the tests and the linter of v0.0.25 did what their documentation says. Two properties
shaped the code: a trap on overflow or a wrong index cannot be caught, so every number from a file is checked
before it is used; and the in-memory file system made it possible to test millions of files without a disk.

Four things cost time in the work on copying:

- The rights of a package (threads, calls of C functions) must be granted by every package that uses it. A library cannot offer a fast path without
  asking all its users for rights. Hence the commands in packages of their own.
- If a package that others use has no `entry`, its programs may be refused with "unsupported generics", which does not lead to the cause.
- A test with the simulated thread layer (`Tasks.Deterministic`) runs in the virtual machine. One test took over 30 s in this way and is done in a few seconds with real threads.
- A closure that is passed to a function can fail with one generic error type only, not with two that are named.

## Not supported

- Encryption. `probe` lists encrypted tracks; `cut` and `audio` refuse them.
- HEIF images, other containers, compressed headers (`cmov`), data in other files.
- Cutting or joining a track with more than one edit, apart from a pause at its start.
- Joining files with different settings. That needs encoding.
- A file without a `moov` box, such as an ordinary recording that was never finished.
- Old QuickTime sound that is compressed and counts frames (MACE, QCELP, IMA). `probe` lists its packets, and
  `pack` moves the headers of a complete file; the other commands refuse it.
- Extracting sound that only QuickTime can describe (for example ALAC in a MOV file) into M4A.
- More than 1.5 million packets in a joined file, a cut, or a `pack` of fragments or of a file that was cut off. That is
  about 5 hours 45 minutes of picture and AAC sound, but only 30 s of PCM, because each sample is a packet.
- Macintosh language codes above 33 print as `und`.
- Time code, metadata and hint tracks and sample groups are not copied by `cut` and `join`, which name the tracks
  that they leave out.

## Commands

```
blood build mp4.cli.main -o bbmp4
bbmp4 probe FILE [--packets]
bbmp4 cut FILE --from S --to S -o OUT
bbmp4 audio FILE -o OUT.m4a
bbmp4 join FILE FILE... -o OUT
bbmp4 pack FILE -o OUT
bbmp4 pack FILE --in-place
```

Times are seconds (`12.5`) or `1:00:02.5`. The exit status is 0 when done, 1 when refused with a message, and 2
for wrong use.

All results above come from these commands, run from the top directory. `blood test libs/mp4` runs only the 45 tests of
this package. A plain `blood test` also takes the tests of the Mac tool; on Linux it refuses 7 of them, because they
need Metal.

```
blood test libs/mp4
blood lint mp4
blood build mp4.fuzz.main -o fuzz
libs/mp4/tools/make_samples.sh samples/gen
libs/mp4/tools/fetch_fate.sh samples/fate
libs/mp4/tools/make_parts.sh samples/parts
libs/mp4/tools/make_cut_off.sh samples/cut_off samples/gen/*
python3 -I libs/mp4/tools/compare.py ./bbmp4 gen.json samples/gen/*
python3 -I libs/mp4/tools/compare.py ./bbmp4 fate.json samples/fate/*
python3 -I libs/mp4/tools/check_cut.py ./bbmp4 work cut_gen.json samples/gen/*
python3 -I libs/mp4/tools/check_cut.py ./bbmp4 work cut_fate.json samples/fate/*
python3 -I libs/mp4/tools/compare.py ./bbmp4 cut_off.json samples/cut_off/*
python3 -I libs/mp4/tools/check_join.py ./bbmp4 work join_parts.json parts samples/parts
python3 -I libs/mp4/tools/check_join.py ./bbmp4 work join_gen.json twice samples/gen/*
python3 -I libs/mp4/tools/check_join.py ./bbmp4 work join_fate.json twice samples/fate/*
python3 -I libs/mp4/tools/check_pack.py ./bbmp4 work pack_gen.json samples/gen/*
python3 -I libs/mp4/tools/check_pack.py ./bbmp4 work pack_fate.json samples/fate/*
python3 -I libs/mp4/tools/check_pack.py ./bbmp4 work pack_cut_off.json samples/cut_off/*
python3 -I libs/mp4/tools/make_hostile.py hostile
python3 -I libs/mp4/tools/measure.py ./bbmp4 hostile.json files hostile/*
python3 -I libs/mp4/tools/bench.py ./bbmp4 bench bench.json ./bbmp4_before
python3 -I libs/mp4/tools/same.py ./bbmp4_before ./bbmp4 work samples/gen/* samples/cut_off/* samples/fate/* samples/parts/*/*.mp4
python3 -I libs/mp4/tools/bench_copy.py ./bbmp4 ./bbmp4_before bench bench copy_disk.json
python3 -I libs/mp4/tools/bench_copy.py ./bbmp4 ./bbmp4_before bench bench copy_flushed.json --flush "cut 220 s" "join ten files" pack
python3 -I libs/mp4/tools/bench_copy.py ./bbmp4 ./bbmp4_before bench /dev/shm copy_memory.json "cut 220 s" "join ten files" pack
python3 -I libs/mp4/tools/bench_copy.py ./bbmp4 ./bbmp4_before XFS XFS copy_xfs.json --shared "cut 220 s" "join ten files" pack "pack fragments"
python3 -I libs/mp4/tools/kill_in_place.py ./bbmp4 WORK kill.json samples/gen/h264_aac_back.mp4
python3 -I libs/mp4/tools/partly_inserted.py ./bbmp4 WORK partly.json samples/gen/h264_aac_back.mp4
sudo python3 -I libs/mp4/tools/power_cut.py ./bbmp4 XFS power.json 35MB.mp4 ext4 9000 2
bash libs/mp4/tools/full_disk.sh ./bbmp4 WORK $PWD/samples/gen/h264_aac_back.mp4 ext4
python3 -I libs/mp4/tools/check_delay.py $PWD/bbmp4 work $PWD/delay.json            # --fdkaac for files of fdkaac
mkdir seeds; for f in samples/gen/* samples/fate/*; do [ $(stat -c %s $f) -lt 330000 ] && cp $f seeds/$(basename $(dirname $f))-$(basename $f); done
libs/mp4/tools/fuzz_hour.sh $PWD/bbmp4 $PWD/fuzz $PWD/seeds $PWD/hour
```

`bbmp4_before` is the program built from commit 1aa45ff; without it the benchmark leaves that column out.

The raw results are in `libs/mp4/results/`; `fuzz_earlier` and `fuzz_failed` are the earlier hours. The progress files there
keep every twentieth line and the last one. The FATE samples belong to their owners and are not in this repository.

## Sources

The format rules were written from knowledge of ISO/IEC 14496-12, 14496-14, 14496-15 and the QuickTime File Format,
then compared with the published references below. The references include
Apple's QuickTime File Format (language codes, composition offsets, sync samples, time to sample,
sample sizes, sound descriptions 0, 1 and 2) and W3C's "ISO BMFF Byte Stream Format" (edits of length zero, base
offsets of fragments). Nothing contradicted the code. Not compared with a text are the sample flags in fragments,
fragments that overlap in time, and the decoder configuration of AAC; for these there is only the agreement
with ffprobe on the files above.

FFmpeg's source was not read. ffmpeg and ffprobe were run to compare.

`bench.py` makes the large files; `XFS` is a folder with copies of them on such a file system. For the tests with file systems, image files with ext4, XFS and
Btrfs were made and mounted (`mkfs.xfs FILE; sudo mount -o loop FILE FOLDER`), for the timings with `losetup --direct-io=on`, because
otherwise everything lies in memory twice.

The ffmpeg commands of the timings, besides `-nostdin -v error -y`; "large writes" adds `-blocksize 1048576` before the output:

```
ffmpeg -ss 10 -to 230 -i big.mp4 -c copy new.mp4
ffmpeg -f concat -safe 0 -i parts.txt -c copy new.mp4
ffmpeg -i big.mp4 -c copy -moov_size 1000000 new.mp4
ffmpeg -i big.mp4 -c copy -movflags +faststart new.mp4
```

All runs one by one are in `libs/mp4/results/copy_*.json`, the tests of `--in-place` in `kill_*.json`, `power_*.json`, `partly_*.json` and `full_disk_*.txt`.

## Test material

The comparisons that name FFmpeg FATE samples and fdkaac (Fraunhofer libfdk-aac) used those inputs
through the merge on 28 December 2026. The final hour of damaged input testing and the last comparison
with the old program used only material generated with FFmpeg and the scripts in this repository.

## What is not known

- Other machines. With faster memory or a faster disk the numbers will be different, and so may the best size of the pieces.
- arm64 and macOS: the code compiles for macOS, but was not run there in this work. The plain path is taken; whether four threads help on APFS is open.
- Files with a hole in the source, and disks with blocks larger than 4096 bytes: the data is copied, which is right, but was not timed.
- A real loss of power. The tests repeat what the kernel had written, in its order; a disk that lies about what it has stored is not covered.
