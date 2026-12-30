# Making a video smaller in one step: `bbconvert`

29 December 2026. Blood v0.0.25, compared with ffmpeg 8.1.4 (static build with libx264), 4 processors (AMD EPYC, virtual machine, 8 GB).

`libs/convert/` reads an MP4 or MOV file, decodes its H.264 video, resizes and encodes it, keeps the sound, and writes an MP4 file with the headers in front: one command, one process, plain Blood, no ffmpeg.

## Answer

1. **It works, but it is not faster in a way that matters.** Against the fastest ffmpeg command of about the same quality it is 1.07 times as fast (median over 12 clips, 0.98 to 1.19). The goal was 1.3.
2. **1080p to 720p is a tie, 0.998, and by the letter below the stop line of 1.0.** 4K to 1080p is 1.08 times as fast. By the rule for this work the tuning ended there.
3. Against the very fastest ffmpeg command, whose pictures are worse, it is 1.02 times as fast (0.94 to 1.12), at 1080p 0.97.
4. **Files are right.** 104 of 112 made files of many kinds were converted with the right length, times, colours, turn and sound; the other 8 were refused by name, as they should be.
5. `--max-size` was never exceeded. 23 of 30 files came out 0.4 to 6.0 % smaller than allowed. The other 7 were refused, because even the coarsest quality is too large.
6. At the same size the pictures are up to 3 VMAF points better than ffmpeg's at 1080p (12 for scrolling text), and up to 1.7 points worse on some 4K clips.
7. The bytes are the same for any number of threads.
8. An hour of damaged input, 5,138,874 files, found no crash and no hang. An earlier run had found one: a sound track that begins hours late kept the tool busy for minutes. That is repaired.
9. It needs more memory than ffmpeg at 1080p, 180 to 205 MB instead of 125 to 140, and 300 to 510 MB at 4K instead of 350 to 365.
10. **If only speed counts, use ffmpeg with the command below.** The use of this tool is one step without ffmpeg, exact times, and a size that is kept.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| At least 60 files of different kinds; ffmpeg decodes all without a message; length, times, colour tags and turn right; sound within one AAC frame | all | any left wrong | 112 files: 104 right, 8 refused as they should be | **pass** |
| 1080p to 720p, 4 processors, median over 6 clips, against the fastest ffmpeg command at equal size and quality | 1.3 times faster | below 1.0 | 0.998 (0.98 to 1.19) | **stop number hit**, by less than the scatter |
| 4K to 1080p, the same | 1.3 | below 1.0 | 1.08 (1.02 to 1.19) | **missed** |
| `--max-size` | never larger, at most 8 % smaller | larger | 23 files: none larger, 0.4 to 6.0 % smaller; 7 cannot be made so small and are refused | **pass** |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal for all 112 files, and for real clips with every way to choose the size | **pass** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | none of these in 5,138,874 inputs; slowest 0.65 s, at most 57 MB | **pass**, after one repair |

## Use

```
bbconvert IN.mp4 [--height N | --width N | --size WxH] [--quality Q | --bitrate B | --max-size MB]
          [--start T] [--end T] [--sound-bitrate B | --no-sound] [--final] [--exact] [--threads N] -o OUT.mp4

bbconvert holiday.mp4 --height 720 -o small.mp4
bbconvert holiday.mp4 --height 720 --max-size 25 -o mail.mp4
bbconvert talk.mov --start 1:30 --end 4:00 --height 480 --sound-bitrate 64k -o part.mp4
```

| Option | Meaning |
|---|---|
| `--height`, `--width` | the size as seen on the screen, also for a phone video that is stored on its side; the other side follows |
| `--size` | both sides; the shape on the screen stays, by telling another shape of pixels, as ffmpeg does |
| `--quality` | the QP of the encoder, from 12 (very good, large) to 51; 28 if nothing is said |
| `--bitrate` | bits per second for the pictures, such as `5M` |
| `--max-size` | the whole file, in millions of bytes. The number of pictures is known beforehand, so one pass is nearly always enough; if not, the file is made again, up to five times |
| `--start`, `--end` | exact to the picture, not to the key frame |
| `--sound-bitrate` | AAC-LC with one or two channels at 44.1 or 48 kHz is encoded again; otherwise the sound is copied packet by packet |
| `--final` | for a file that is kept: another encoder, slower and with much smaller files, see `h264final.md`. Quality 23 if nothing is said. With a rate or a size the input is gone through twice |
| `--exact` | see "Decoding for a smaller picture" |
| `--threads` | how many threads encode, and twice as many decode; 1 does everything in one. The bytes are the same for any number |

The exit status is 0, 1 for a file that is refused or damaged, and 2 for wrong use. The new file appears under its name only when it is complete. Everything that is left out is named in a message.

## Speed

Medians of ten runs after one to warm up, with the range. The commands take turns. Input, output and both programs are in memory, and the old result is removed before each run. Clips have 480 pictures at 1080p and 200 at 4K, cut at key frames, with AAC sound. The host took no time for others. The timed program is that of commit `266352b`; what came after it leaves the same bytes and the same number of processor cycles.

| Clip | `bbconvert` | ffmpeg by the rule | Times as fast | Fastest ffmpeg | Times as fast | ffmpeg within 1 point | Times as fast | Processor time | Memory |
|---|---|---|---|---|---|---|---|---|---|
| `hd-bunny-a` | 1.160 s (1.102 to 1.258) | bicubic, 1.381 s (1.261 to 1.625) * | 1.19 | area, 1.264 s | 1.09 | 1.349 s, 3.19 MB | 1.16 | 4.35 s, 4.41 s | 192 MB, 126 MB |
| `hd-bunny-b` | 1.506 s (1.390 to 1.704) | bicubic, 1.505 s (1.455 to 1.710) * | 1.00 | area, 1.422 s | 0.94 | 1.538 s, 9.81 MB | 1.02 | 5.70 s, 5.22 s | 205 MB, 127 MB |
| `hd-sintel-a` | 2.567 s (2.493 to 2.872) | bicubic, 2.559 s (2.489 to 2.627) | 1.00 | area, 2.465 s | 0.96 | 2.575 s, 11.06 MB | 1.00 | 9.92 s, 9.29 s | 192 MB, 140 MB |
| `hd-sintel-b` | 2.562 s (2.477 to 3.078) | bicubic, 2.517 s (2.477 to 2.843) * | 0.98 | area, 2.509 s | 0.98 | 2.536 s, 11.36 MB | 0.99 | 9.87 s, 9.08 s | 189 MB, 140 MB |
| `hd-sun-a` | 1.686 s (1.477 to 2.193) | bicubic, 1.807 s (1.711 to 1.863) * | 1.07 | area, 1.666 s | 0.99 | 1.827 s, 6.80 MB | 1.08 | 6.23 s, 6.20 s | 184 MB, 139 MB |
| `hd-sun-b` | 1.713 s (1.547 to 2.216) | bicubic, 1.700 s (1.561 to 1.885) * | 0.99 | area, 1.657 s | 0.97 | 1.796 s, 10.79 MB | 1.05 | 6.54 s, 5.99 s | 178 MB, 133 MB |
| `uhd-sintel-a` | 3.934 s (3.849 to 4.428) | area, 4.275 s (4.122 to 4.596) | 1.09 | area, 4.275 s | 1.09 | 4.307 s, 8.07 MB | 1.09 | 15.35 s, 14.88 s | 303 MB, 347 MB |
| `uhd-sintel-b` | 3.863 s (3.414 to 4.439) | bicubic, 4.121 s (3.747 to 4.691) | 1.07 | area, 3.945 s | 1.02 | 4.099 s, 7.74 MB | 1.06 | 15.03 s, 14.07 s | 329 MB, 347 MB |
| `uhd-sintel-c` | 2.518 s (2.446 to 3.456) | bicubic, 2.985 s (2.800 to 3.157) | 1.19 | area, 2.814 s | 1.12 | 2.918 s, 1.76 MB | 1.16 | 9.56 s, 9.75 s | 509 MB, 351 MB |
| `uhd-sun-a` | 1.669 s (1.539 to 2.152) | area, 1.695 s (1.655 to 1.956) | 1.02 | area, 1.695 s | 1.02 | 1.842 s, 2.70 MB | 1.10 | 6.28 s, 5.38 s | 486 MB, 353 MB |
| `uhd-sun-b` | 1.539 s (1.452 to 1.660) | area, 1.664 s (1.606 to 1.776) | 1.08 | area, 1.664 s | 1.08 | 1.793 s, 1.92 MB | 1.16 | 5.88 s, 5.02 s | 455 MB, 365 MB |
| `uhd-sun-c` | 1.406 s (1.358 to 1.474) | bicubic, 1.642 s (1.580 to 1.724) | 1.17 | area, 1.560 s | 1.11 | 1.638 s, 1.50 MB | 1.17 | 5.35 s, 5.03 s | 457 MB, 353 MB |

"ffmpeg by the rule" is the fastest command whose VMAF at our size is at most one point below ours. With a star there is none, and the one with the best VMAF was taken; ffmpeg then has the easier job. "ffmpeg within 1 point" is the scaler `bicubic` with the QP that closes the gap, worked out from the two that were measured, so its file is larger. Processor time and memory: `bbconvert`, then ffmpeg by the rule.

| Median (range) | By the rule | Fastest of all | Within 1 point |
|---|---|---|---|
| 1080p to 720p | 1.00 (0.98 to 1.19) | 0.97 (0.94 to 1.09) | 1.03 (0.99 to 1.16) |
| 4K to 1080p | 1.08 (1.02 to 1.19) | 1.08 (1.02 to 1.12) | 1.13 (1.06 to 1.17) |
| all | 1.07 (0.98 to 1.19) | 1.02 (0.94 to 1.12) | 1.09 (0.99 to 1.17) |

Quality at the same size. VMAF compares with the input, after the result was made as large again; every fifth picture counts. ffmpeg's value is worked out for our size between two QPs; in brackets the QP that was timed and its size. `hd-sun-b` has scrolling text, which the encoder looks for.

| Clip | Size | VMAF of `bbconvert` | ffmpeg, bicubic | ffmpeg, area |
|---|---|---|---|---|
| `hd-bunny-a` | 2.93 MB | 80.4 | 78.8 (QP 27, 2.89 MB) | 76.0 (QP 27, 2.81 MB) |
| `hd-bunny-b` | 8.12 MB | 89.0 | 86.4 (QP 28, 7.99 MB) | 84.6 (QP 28, 7.75 MB) |
| `hd-sintel-a` | 10.81 MB | 97.8 | 97.7 (QP 26, 11.06 MB) | 95.9 (QP 26, 10.53 MB) |
| `hd-sintel-b` | 10.37 MB | 93.9 | 92.8 (QP 27, 10.28 MB) | 90.0 (QP 26, 10.56 MB) |
| `hd-sun-a` | 5.52 MB | 87.0 | 83.8 (QP 28, 5.44 MB) | 81.1 (QP 28, 5.27 MB) |
| `hd-sun-b` | 4.61 MB | 83.1 | 70.8 (QP 33, 4.41 MB) | 65.6 (QP 32, 4.67 MB) |
| `uhd-sintel-a` | 7.66 MB | 93.9 | 95.7 (QP 25, 8.07 MB) | 93.5 (QP 25, 7.83 MB) |
| `uhd-sintel-b` | 7.89 MB | 85.0 | 84.5 (QP 27, 7.74 MB) | 81.1 (QP 26, 8.17 MB) |
| `uhd-sintel-c` | 1.87 MB | 82.7 | 83.2 (QP 27, 1.76 MB) | 81.4 (QP 26, 1.85 MB) |
| `uhd-sun-a` | 2.78 MB | 79.5 | 80.3 (QP 26, 2.70 MB) | 78.9 (QP 26, 2.71 MB) |
| `uhd-sun-b` | 1.83 MB | 74.2 | 75.2 (QP 26, 1.92 MB) | 73.3 (QP 26, 1.93 MB) |
| `uhd-sun-c` | 1.44 MB | 75.3 | 75.9 (QP 26, 1.50 MB) | 73.8 (QP 26, 1.50 MB) |

**One processor** (both programs held on one, 3 runs): `hd-bunny-a` 1.05, `hd-sun-a` 1.01, `hd-sintel-b` 0.93, `uhd-sun-b` 0.91 times as fast as ffmpeg with `bicubic`. So the work itself is about the same, and the small gain on four processors comes from keeping them busier.

### The opponent

The rule was fixed before the final clips were looked at: each scaler of ffmpeg gets the QP with which the file is as large as ours; the opponent is the fastest command whose VMAF is at most 1 point below ours, and the fastest one of all is reported beside it. The search on the tuning clips gave:

- **`-preset ultrafast -qp N`** is faster than `-crf`, as `docs/h264enc.md` found.
- **`-skip_loop_filter noref`** saves up to 7 % and costs nothing that VMAF sees.
- `-skip_loop_filter all` saves up to 21 %, and on these clean films VMAF does not mind. It was not used, on either side: errors add up until the next key picture. With a source of low quality (x264, CRF 34) the file became 15 % larger, and steps and lines could be seen in even areas.
- **`bicubic`** is the only scaler that comes near our VMAF at the same size. The quicker ones (`fast_bilinear`, `bilinear`, `area`) lie 2 to 8 points below on the tuning clips.
- Versions 8.1.4 and 9.1 are about equally fast, and both clearly faster than the 6.1.1 of Ubuntu. Other numbers of threads and slices as threads gained nothing beyond the noise.

```
bbconvert IN --height 720 --quality 28 -o OUT
ffmpeg -v error -nostdin -skip_loop_filter noref -i IN -map 0:v:0 -map 0:a:0 -vf scale=-2:720:flags=bicubic -c:v libx264 -preset ultrafast -qp N -c:a copy -movflags +faststart -y OUT
```

### Its own resizer or that of `libs/scale/`

`libs/scale/` came to main while this was finished. Built into the same program (`libs/convert/results/resizers.txt`, one thread), it gives the same quality: VMAF differs by 0.2 at most. It is as fast from 4K to 1080p, needs 14 % more cycles for the whole job from 1080p to 720p, and 3.6 times as many from 1080p to 480 lines, because it makes one sample at a time for uneven ratios above 2. So `libs/convert/resize.blood` stays for now. `Plan.more` of `libs/scale/` fits the way this tool works; when it handles such ratios with vectors, for example by picking from two pieces of sixteen bytes as is done here, the resizer in `libs/convert/` can go.

### Where the time went

Processor cycles of one thread for the clip `tune-hd-bunny`, each step with the same output unless something else is said. The machine is shared, so differences below 5 % are uncertain.

| Step | Cycles |
|---|---|
| First joined version | 11.4 to 12.2 billion |
| Resizing: 8 bit weights across, high halves of 16 bit products down, each row scaled across once | 10.4 |
| Encoder: half a kilobyte of tables was copied four times for each macroblock | 10.4 |
| Decoder: blocks of other pictures are fetched with one check for all rows, luma and chroma together | 9.7 |
| Resizing straight out of the rows of the decoder; no smoothing where nobody refers to it | 9.5 |
| The faster decoder of main (blocks that stand still) | 8.8 |

ffmpeg needs about 10.5 billion cycles for the same clip with `-crf 30` and its fastest scaler.

What did not help: other numbers of threads (4 % at most), link-time and profile-guided builds, a build for this very processor, large memory pages.

## How it works

- **No resized picture ever lies in memory.** The thread that encodes a row of macroblocks makes the samples for it from the rows of the decoded picture. So resizing is no stage of its own, needs no queue, and its results are in the cache when they are used.
- **Three kinds of threads** share the processors: some decode whole pictures, some encode them, and the first one reads the input, passes pictures on in the order in which they are shown, and writes. The decoder is at most three pictures for each of its threads ahead, the encoder takes two more pictures than it has threads, and finished data leaves the memory. Converting a film of 10 minutes at 1080p took 200 MB from the beginning to the end. The system also counts the input file, which is mapped, and can take that part back at any time.
- **Filter:** cubic (Keys, a = -0.5), made wider by the factor by which the picture shrinks. The place of the chroma samples is respected. A picture can become 32 times smaller in each direction.
- **Decoding for a smaller picture.** The filter across the edges of blocks is left out in pictures that no other picture refers to, so no error can add up. For a source of low quality the result lay 51 dB from exact decoding on average and 48 dB at the least, and the decoder then gives exactly the pictures of ffmpeg's `noref` (12 files compared). `--exact` switches this off.
- **Time:** every picture keeps the time that the edit list gives it, in units of the input. Edit lists with several parts, a later start of picture or sound, and recordings in fragments that begin at any time are followed.
- **Colours** are passed on as codes, in the stream and in the file. When the input tells none, players guess by the height; if they would guess something else for the new size, the new file tells what they assumed before.

Small additions to other packages, each in a commit of its own: `libs/h264/` (rows without copying, smoothing as an option, information about display, two speedups), `libs/h264enc/` (pictures that are asked for row by row, any colour codes, no fixed rate, a known number of pictures), `libs/aac/` (from AAC to AAC in memory).

## Files

`libs/convert/tools/make_files.py` makes 112 files with ffmpeg; `check.py` converts each and compares ffmpeg's view of both. 104 were converted and are right, 8 were refused by name as they should be.

| What | Kinds |
|---|---|
| Coding | 0 to 16 B-frames, pyramid, open groups, key frames only, intra refresh, CAVLC, slices, baseline, 16 references, grey |
| Sizes | 14 pairs from 130x98 to 3840x2160, larger and smaller, upright, both sides free |
| Time | 23.976 to 120 and down to 0.5 pictures a second, one and two pictures, five kinds of variable rate, four time scales |
| Edit lists | cuts between key frames, picture or sound that begins later, no list, two parts, a part from the middle |
| Sound | none, shorter, longer, mono, 5.1, 22.05 and 44.1 kHz, MP3, AC-3, Opus, ALAC, FLAC, two tracks, made smaller, also when it begins later |
| Display | turned by 90, 180 and 270 degrees, five shapes of pixels, seven sets of colours, two places of chroma |
| Containers | MOV, M4V, headers in front and behind, two kinds of fragments, titles, subtitles, time code, cover |
| Cut off | in the media data, in fragments, before the headers |
| Not readable | HEVC, MPEG-4 Part 2, interlaced, 10 bit, 4:2:2, sound only, no headers |

Compared are: no message from ffmpeg that the input does not cause too; the number of pictures, the time of each (1 ms) and the end; colours, range, shape and turn; the content of each picture (lowest PSNR against ffmpeg's own resizing 32.6 dB); every packet of the sound and its time; the bytes for 1, 2 and 4 threads. Two whole films, 14,315 pictures at 1080p and three minutes at 4K, have the same times to the last digit.

**A difference from ffmpeg.** When an edit list cuts a picture in two, ffmpeg drops it and moves everything after it forward by up to one picture. Here the visible part stays, as ISO/IEC 14496-12 describes it, unless less than a thousandth of a second is left.

## A size that must not be exceeded

Share of the limit that the file uses, 30 cases with the final clips. In brackets the size with the coarsest quality for those that cannot be made so small.

| Clip | 720 lines, 3 MB | 720, 8 MB | 480, 1.5 MB | 360, 0.8 MB | 240, 0.6 MB |
|---|---|---|---|---|---|
| `hd-bunny-a` | 97.1 % | 96.9 % | 97.2 % | 97.2 % | 97.3 % |
| `hd-bunny-b` | 94.0 % | 98.3 % | 95.5 % | refused (0.84 MB) | refused (0.61 MB) |
| `hd-sintel-a` | refused (3.66 MB) | 96.3 % | refused (1.81 MB) | refused (1.21 MB) | refused (0.77 MB) |
| `hd-sintel-b` | 98.8 % | 97.0 % | 98.4 % | refused (0.82 MB) | 99.6 % |
| `hd-sun-a` | 97.1 % | 97.1 % | 97.3 % | 97.5 % | 97.4 % |
| `hd-sun-b` | 96.9 % | 96.8 % | 96.8 % | 96.7 % | 97.1 % |

## Damaged and hostile input

`libs/convert/fuzz` takes twelve small movies of different kinds, damages them in one to four places, mostly in the headers and at the start of units, and asks for something random: a size, a part, a bit rate, a limit, smaller sound. An hour with three processes:

| | |
|---|---|
| Inputs | 5,138,874 |
| New file made | 1,431,949 |
| Refused with a message | 3,706,925 |
| Slowest input | 0.65 s |
| Most memory | 57 MB |

After the hour `main` was merged once more, with changes in `libs/h264/`; another 15 minutes of processor time on the final code, 487,916 inputs, found nothing (`final-code.txt`).

Every fourth input was also done with three threads: always the same bytes or the same message. Every new file could be read again, none was larger than allowed, and no half file was left.

**What earlier runs found:**

- A hang. An edit list that puts the sound hours later made `--sound-bitrate` encode hours of silence: more than 100 seconds for a file of 22 KB. The pause now stays a pause, and there are limits for pauses inside the sound, for repeated parts and for the number of edits.
- Two inputs that seemed to take 6.92 s, in two processes at the same moment. Repeated, they take 6 ms: the whole virtual machine had stood still. The program now repeats a slow input before it counts.
- The tests, not the damaged files, showed that `--max-size` refused small limits without need. Reading the code showed that it deleted an older file of that name when it failed. Both are repaired.

Streams that are made to waste memory or time (`libs/h264/tools/make_hostile.py`, put into MP4), to 640x360:

| Stream | 1 thread | 4 threads |
|---|---|---|
| jumps over 65,000 picture numbers | 0.90 s, 8 MB | 0.85 s, 14 MB |
| new settings before every picture | 1.03 s, 12 MB | 1.03 s, 19 MB |
| one slice for each macroblock, 1080p | 0.60 s, 108 MB | 0.64 s, 116 MB |
| the same, largest pictures | 1.74 s, 247 MB | 1.34 s, 282 MB |
| 200 pictures of 3072x3072 with 16 references | 6.41 s, 367 MB | 3.25 s, 905 MB |

They were run beside other work. The last one is no hang: pictures come out all the time. But it shows how much memory the largest allowed pictures take.

## What is refused or left out

| Input | What happens |
|---|---|
| HEVC, AV1, VP9, MPEG-4 Part 2, ProRes and others | refused with the name. HEVC is next: `libs/hevc/` is in main now and has the same interface as `libs/h264/`; the place is `find_video` in `libs/convert/source.blood` and `carry` in `libs/convert/work.blood` |
| Interlaced, 10 bit, 4:2:2, 4:4:4 and whatever else `libs/h264/` refuses | refused with the reason |
| A damaged picture | the whole conversion ends with a message and no file. ffmpeg paints over the damage and goes on |
| A file that was cut off | what is complete is converted, and a message says how much is missing |
| Sound that an MP4 file cannot hold as it is, such as PCM | refused; `--no-sound` leaves it out |
| `--sound-bitrate` with HE-AAC, more than two channels, or other rates | refused with the reason |
| More sound tracks, subtitles, chapters, time code, cover tracks | left out, with a message for each |
| Encrypted tracks, data in other files, more than 1000 edits in a track, more than 1.5 million pictures | refused |

## Not known

- **Filmed material.** The end-to-end speed tests used animated films. The encoder-only tests in [h264enc.md](h264enc.md) include filmed material, with the largest quality gap on a filmed clip.
- More than 4 processors, other processors than this one, and ffmpeg with a graphics card.
- How the result looks to people. VMAF and PSNR were measured; nobody watched whole films.
- The rate control looks back only. A film that becomes hard at its very end gets fewer bits there with `--max-size`.

## Test material and terms

| Film | Terms, as read on 28 December 2026 |
|---|---|
| Big Buck Bunny, 1080p | CC BY 3.0, Blender Foundation, [peach.blender.org/about](https://peach.blender.org/about/) |
| Big Buck Bunny, "Sunflower" version, 1080p and 4K | CC BY 3.0, Blender Foundation and Janus Bager Kristensen, named in the files |
| Sintel, 1080p and 4K | CC BY 3.0, Blender Foundation, [durian.blender.org/sharing](https://durian.blender.org/sharing/) |

**Tears of Steel.** The tuning runs used Blender Foundation clips (pictures CC BY 3.0, [soundtrack CC BY-ND 3.0](https://download.blender.org/demo/movies/ToS/copyright.txt)). The timings in this report exclude those runs. See [h264.md](h264.md).

ffmpeg 8.1.4 and 9.1 are the static GPL 3 builds of [BtbN](https://github.com/BtbN/FFmpeg-Builds). No media is in the repository.

## Blood

No wrong result of compiled code was seen in v0.0.25. Two things cost time:

- **Whether `std.num.clamp` is put into a loop depends on the rest of the program.** After the sound was added, the compiler no longer did so in the resizer; all vector instructions were gone, and the whole job took three to four times as long, with the same bytes. No test notices that. A small function with `@inline(always)` avoids it, and `libs/convert/tools/instructions.sh` looks for the instructions.
- The compiler makes one `vpmaddubsw` of a loop over the lanes only when all vectors are loaded before the first sum and the sums are written out one by one; with a loop around it, not one is left.

Good to know: `if a { x } else { y }` as an argument copies the chosen value, half a kilobyte in one case; a closure costs little when what it captures is one value; and a closure cannot be given another closure to call.

## Repeating it

```
blood build --release convert.main -o bbconvert
blood test --release libs/convert
sh libs/convert/tools/instructions.sh
python3 -I libs/convert/tools/make_files.py FILES && python3 -I libs/convert/tools/check.py bbconvert FILES OUT.json
python3 -I libs/convert/tools/make_clips.py FILMS CLIPS
python3 -I libs/convert/tools/match.py bbconvert FFMPEG MATCH.json CLIP...
python3 -I libs/convert/tools/bench.py bbconvert FFMPEG MATCH.json OUT.json CLIPS --cases bb,bicubic,area
python3 -I libs/convert/tools/sizes.py bbconvert OUT.json CLIP...
blood build --release convert.fuzz.main -o fuzz && ./fuzz SEEDS FIRST COUNT SECONDS
```

Raw results are in `libs/convert/results/`: `speed.json` and `speed-one-core.json` with every single run, `match.json`, `sizes.json`, `files.json`, and the logs of the hour with damaged input in `fuzz/`.
