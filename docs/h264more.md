# More forms of H.264 for `bbh264`: interlaced, 10 bits, 4:2:2

29 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04) with x264 build 164, 4 processors (AMD EPYC, virtual machine), 8 GB.

The decoder `libs/h264/` ([h264.md](h264.md)) read only frames with 8 bits in 4:2:0. It now also reads fields, frames whose macroblocks switch between frame and field, 9 and 10 bits, and 4:2:2, alone and together. Plain Blood, written from Rec. ITU-T H.264 (08/2024).

1. **All six checks passed.** A check by somebody else then found wrong pictures with `constrained-intra` in interlaced files, which had been left out here. That is repaired; see "Constrained intra in interlaced frames".
2. **Conformance: 215 of 233 streams are decoded, 110 more than before.** 187 have reference pictures and equal them bit for bit. 28 came without any; there the pictures equal those of ffmpeg and of JM, the reference software of the standard.
3. The other 18 streams are refused by name: 4:4:4 (13), slice groups (3), switching slices (2).
4. **x264: all 522 files in six forms equal ffmpeg's pictures**, and so do three long films (33,777 pictures). 1,391 small files with settings drawn by chance equal the pictures that x264 itself kept while it wrote, with 1, 2, 4 and 8 threads.
5. **Speed of the new forms on 4 processors: 0.93 times ffmpeg's time (median of 18 clips, 0.62 to 1.10).** The mark was 1.2. Interlaced 1080i takes 1.02 to 1.10, 10 bits and 4:2:2 0.80 to 1.01.
6. On one processor ffmpeg is clearly faster at interlaced video; see "One processor".
7. **What was read before is as fast as before**: 0.998 times the time with one thread and 1.000 on four processors, where a second copy of the old program gives 1.009 and 1.001.
8. An hour of damaged streams (4,567,987 inputs), and 20 minutes more after the last change: no crash, no hang, slowest 1.3 s, at most 276 MB, and always the same with one thread and with four. An earlier hour had found one crash, which is repaired.
9. Other packages get the new forms only if they ask (`Options.all_forms`). `bbthumbs` and `bbconvert` do not ask and refuse them by name, as before.
10. Not covered: files from real cameras or broadcasts, because none with clear terms was at hand, and 1080i as separate fields was not timed.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Conformance streams of JVT for the new forms, every picture bit for bit; those still outside refused by name | all | any wrong picture | 215 right, 18 refused, 0 wrong | pass |
| At least 60 files each from x264 (interlaced with `tff`, `bff`; 10 bits; 4:2:2), against ffmpeg | all equal | any difference | 87 `tff`, 87 `bff`, 88 with 10 bits, 87 with 4:2:2, 87 with both, 86 with all three: all equal | pass |
| Speed of what it reads today, 4 processors and one, before and after | within 1 % | more than 3 % slower | 0.998 times the time with one thread, 1.000 on 4 processors; a copy of the old program: 1.009 and 1.001 | pass |
| New forms on 4 processors against ffmpeg | at most 1.2 times its time | above 2 times | 0.93 (0.62 to 1.10) | pass |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal, also with 8 | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none; slowest 0.5 s; memory below | pass |

## Use

`bbh264 decode IN -o OUT` as before. Nothing has to be said about the form.

- With 8 bits the output is planar 4:2:0 or 4:2:2, like ffmpeg's `yuv420p` and `yuv422p`. When luma or chroma has more than 8 bits, every sample takes two bytes, the low one first, like `yuv420p10le` and `yuv422p10le`; each keeps its own depth.
- Interlaced pictures come out as whole frames with the lines of both fields in turn. Nothing is deinterlaced.
- A field whose partner never came leaves the other lines grey.
- `--keyframes` gives every frame that needs no others. A frame of fields counts when both fields stand alone, or when the first is an instant picture (IDR) and the second refers to it. ffmpeg's `-skip_frame nokey` leaves out intra pictures without a mark, so it can give fewer.

**From other packages**, `Options { threads, all_forms: true }` lets the new forms through. Then every `Frame` says what it is:

| Field | Meaning |
|---|---|
| `depth`, `chroma_depth` | bits of a sample of luma and of chroma, 8 to 10 |
| `tall` | whether chroma has as many rows as luma (4:2:2) |
| `lines` | `.TopFirst` or `.BottomFirst` when the stream gives the fields different times, else `.Whole`. Some progressive films are marked like this, too: the stream says only which field comes first, not whether anything moves between them. |

`write`, `write_piece` and `copy_rows` work for all forms. `see_rows` answers false for the new ones. Without `all_forms`, which is the default, such video is refused by name before the first picture, and a caller can rely on 8 bits in 4:2:0.

`h264.Still`, which decodes single key frames row by row, still reads only the old form.

## Speed

Medians of ten runs after one to warm up, with the range; the programs take turns; the file and the program are in memory, the pictures go to a new file in memory, and the old one is removed first. Nothing else ran.

The first three clips were used while the code was made faster, all others only for these tables.

| Clip | bbh264 | ffmpeg | Ratio | Processor time | Memory |
|---|---|---|---|---|---|
| `hdi-sunflower` | 0.854 s (0.733 to 0.941) | 0.775 s (0.718 to 1.118) | 1.10 | 3.13 s, 2.48 s | 145 MB, 194 MB |
| `hdi-bunny` | 1.026 s (0.890 to 1.092) | 0.991 s (0.889 to 1.177) | 1.04 | 3.84 s, 3.20 s | 113 MB, 187 MB |
| `hd10-steel` | 1.046 s (0.987 to 1.397) | 1.154 s (1.046 to 1.423) | 0.91 | 3.98 s, 3.92 s | 108 MB, 229 MB |
| `hdi-steel` | 2.125 s (1.892 to 2.389) | 2.075 s (1.931 to 2.183) | 1.02 | 8.24 s, 7.35 s | 118 MB, 191 MB |
| `hdi-sintel` | 1.355 s (1.075 to 1.607) | 1.296 s (1.102 to 1.637) | 1.05 | 5.06 s, 4.44 s | 74 MB, 149 MB |
| `hd10-bunny` | 1.367 s (1.261 to 2.112) | 1.444 s (1.187 to 1.929) | 0.95 | 4.74 s, 4.79 s | 255 MB, 306 MB |
| `hd10-sunflower` | 0.964 s (0.830 to 1.749) | 1.103 s (0.921 to 1.795) | 0.87 | 3.46 s, 3.45 s | 253 MB, 298 MB |
| `hd422-steel` | 0.993 s (0.948 to 1.093) | 1.027 s (0.990 to 1.260) | 0.97 | 3.80 s, 3.63 s | 94 MB, 173 MB |
| `hd422-sunflower` | 0.675 s (0.616 to 0.979) | 0.739 s (0.703 to 1.076) | 0.91 | 2.46 s, 2.32 s | 181 MB, 227 MB |
| `hd422x10-sintel` | 0.973 s (0.870 to 1.274) | 0.959 s (0.935 to 1.154) | 1.01 | 3.68 s, 3.34 s | 252 MB, 294 MB |
| `hd422x10-sunflower` | 1.331 s (1.138 to 2.133) | 1.388 s (1.263 to 1.549) | 0.96 | 4.69 s, 4.52 s | 325 MB, 376 MB |
| `cam-sunflower` | 1.156 s (1.098 to 1.288) | 1.272 s (1.211 to 1.398) | 0.91 | 4.49 s, 4.48 s | 261 MB, 304 MB |
| `cam-steel` | 1.229 s (1.133 to 1.379) | 1.408 s (1.377 to 1.586) | 0.87 | 4.76 s, 5.12 s | 191 MB, 252 MB |
| `uhd10-sunflower` | 1.698 s (1.494 to 1.848) | 2.132 s (1.932 to 2.478) | 0.80 | 5.92 s, 6.60 s | 352 MB, 924 MB |
| `sdf-weights` | 0.566 s (0.535 to 0.693) | 0.733 s (0.713 to 0.776) | 0.77 | 2.10 s, 1.91 s | 28 MB, 77 MB |
| `sdf-cavlc` | 0.716 s (0.629 to 0.826) | 0.684 s (0.626 to 0.724) | 1.05 | 2.66 s, 1.79 s | 30 MB, 76 MB |
| `sdf-both` | 0.598 s (0.575 to 0.653) | 0.743 s (0.665 to 0.771) | 0.80 | 2.22 s, 1.96 s | 32 MB, 83 MB |
| `cif-field` | 0.411 s (0.382 to 0.440) | 0.658 s (0.627 to 0.688) | 0.62 | 1.47 s, 1.55 s | 25 MB, 65 MB |

Median of all clips 0.93; of those not used for tuning 0.91.

The clips: `hdi` 1920 x 1080 or 1920 x 816, interlaced, 300 frames; `hd10` and `uhd10` with 10 bits, 300 and 100 frames; `hd422` and `hd422x10` in 4:2:2 with 8 and 10 bits; `cam` like a camera's, every picture intra, 4:2:2 with 10 bits at 100 Mbit/s, one interlaced and one not; `sdf` 720 x 480 as separate fields (conformance streams repeated 25 times) and `cif-field` 352 x 288. x264 does not write separate fields, so there is no such clip in 1080i.

### One processor

Reported only; there was no mark. `--threads 1` against `-threads 1`, five runs.

| Clip | bbh264 | ffmpeg | Ratio | Processor time | Memory |
|---|---|---|---|---|---|
| `hdi-sunflower` | 2.402 s (2.217 to 2.527) | 1.259 s (1.146 to 1.342) | 1.91 | 2.40 s, 1.70 s | 45 MB, 94 MB |
| `hdi-steel` | 6.201 s (6.029 to 6.634) | 5.184 s (4.961 to 5.501) | 1.20 | 6.20 s, 5.76 s | 86 MB, 95 MB |
| `sdf-both` | 1.936 s (1.862 to 2.114) | 1.538 s (1.501 to 1.654) | 1.26 | 1.94 s, 1.68 s | 20 MB, 62 MB |
| `hd10-steel` | 3.696 s (3.353 to 4.543) | 2.879 s (2.753 to 4.042) | 1.28 | 3.69 s, 3.70 s | 64 MB, 105 MB |
| `hd422-steel` | 4.355 s (4.162 to 4.868) | 3.641 s (3.117 to 4.437) | 1.20 | 4.35 s, 4.40 s | 60 MB, 94 MB |
| `cam-steel` | 4.856 s (4.723 to 5.007) | 5.087 s (5.053 to 5.153) | 0.95 | 4.85 s, 5.62 s | 79 MB, 95 MB |

With `-threads 1` ffmpeg still reads and writes in threads of its own. Interlaced video costs more here because every neighbour of a macroblock has to be worked out, and because rows of a field lie two apart in reference frames.

### The opponent

The fastest ffmpeg command was looked for first, with four runs each. Eight threads are as good as any on these forms, too:

| Clip | `-threads 8` | default | `-threads 4` | `-threads 6` | `-threads 12` | slices, 4 threads |
|---|---|---|---|---|---|---|
| `hdi-steel` | 1.739 s | 1.852 s | 1.928 s | 1.847 s | 1.726 s | 5.326 s |
| `hd10-sunflower` | 1.146 s | 1.262 s | 1.194 s | 1.111 s | 1.278 s | 1.979 s |
| `cam-steel` | 1.496 s | 1.478 s | 1.541 s | 1.464 s | 1.453 s | 4.864 s |

```
bbh264 decode IN -o OUT
ffmpeg -v error -nostdin -threads 8 -i IN -map 0:v:0 -an -sn -dn -filter_threads 1 -fps_mode passthrough -f rawvideo -y OUT
```

### What was read before

`libs/h264/tools/before_after.py` runs three programs in random order: the version of `main` before this work, a second copy of it, and the new version. The ratios are taken round by round.

| Clip | One thread: new | copy of the old | 4 processors: new | copy of the old |
|---|---|---|---|---|
| `hd-bunny-a` | 1.011 | 1.014 | 0.985 | 1.001 |
| `hd-bunny-b` |  |  | 1.004 | 1.000 |
| `hd-steel-a` | 0.969 | 1.002 | 1.013 | 1.019 |
| `hd-steel-b` | 1.022 | 0.988 | 1.007 | 0.990 |
| `hd-sunflower` | 1.005 | 1.012 | 0.987 | 0.995 |
| `uhd-sunflower-b` |  |  | 0.990 | 0.977 |
| `hd-sintel` |  |  | 1.003 | 1.011 |
| all rounds | **0.998** | 1.009 | **1.000** | 1.001 |

The first attempts showed two identical copies 1 to 3 % apart, whatever the order. Where a program lies in memory changes its speed that much on this machine. Since then every round gets fresh copies of all three.

Counted in instructions (one thread, 20 pictures, `valgrind`), which repeat exactly, the new version needs 0.992, 1.005, 0.993 and 1.002 times as many as the old one (`hd-bunny-a`, `hd-steel-b`, `hd-sunflower`, `hd-sintel`). The table is for the last version, with 30 rounds. The repair of constrained intra adds 877 instructions to 1.28 billion (`hd-steel-b`, 8 pictures). The new forms were timed against ffmpeg before that repair, with commit fbd816c.

## Correctness

**Conformance.** `libs/h264/tools/conformance.py` runs all 233 streams of `AVCv1`, `FRExt` and `Professional_profiles` of the [JVT suite](https://www.itu.int/wftp3/av-arch/jvt-site/draft_conformance/), with eight threads and with one, and reads the headers itself to see what a stream has.

| Folder | Equal to the reference | Equal to ffmpeg, no reference in the archive | Refused |
|---|---|---|---|
| `AVCv1` | 130 | 0 | 5 |
| `FRExt` | 57 | 14 | 0 |
| `Professional_profiles` | 0 | 14 | 13 |

- What the 110 new streams have: fields 37, fields and switching macroblocks 11, switching macroblocks 25, 4:2:2 10, 10 bits 7, 10 bits in 4:2:2 12, and 8 with 10 bits and interlacing, 6 of them in 4:2:2.
- **28 archives hold no pictures** (High 10, High 4:2:2 and their intra profiles, by Sony, Panasonic and another maker). These equal ffmpeg's pictures and those of JM 19.1 (`jm-28.txt`).
- `alphaconformanceG` has 40 of the 43 pictures in its reference file, as before.
- In one stream, `CVFC1_Sony_C`, ffmpeg gives other pictures than the reference; `bbh264` gives the reference.

**x264.** `libs/h264/tools/make_clips.py --form NAME` makes 86 to 88 files for each form with the settings of the first 94: all presets, references, B pictures, direct modes, weights, slices, scaling matrices, CAVLC and CABAC, 16 x 16 to 3840 x 2160. For interlaced files two pictures of the source become one, so that something moves between the fields.

- `constrained-intra` with interlacing is not among them, because ffmpeg is no measure there; see the next section.
- Interlaced 3840 x 2160 gets level 6.2 from x264, which is refused as before; the file was made with level 5.2 instead. The same happens from about 1280 x 480 on when an interlaced file asks for 16 reference frames.

**By chance.** `libs/h264/tools/random_forms.py` draws settings for 800 small files in eight forms, half of them one macroblock wide; x264 made 791. Each is decoded with 1, 2, 4 and 8 threads and compared with the pictures that x264 kept while it wrote (`dump-yuv`). All equal. ffmpeg's are equal, too, but for 7 interlaced files with constrained intra.

**Long films.** From the first to the last picture equal to ffmpeg's: Big Buck Bunny whole, interlaced (7,157 pictures); Tears of Steel whole, 4:2:2 with 10 bits (17,620 pictures); five minutes of the "sunflower" version, interlaced with the bottom field first and 4:2:2 (9,000 pictures).

**What these checks found.** The conformance streams were right with the first version that compiled. The files of x264 were not:

- With 10 bits the QP can change by 32 from one macroblock to the next, not 26. The loop that reads the change with CABAC ended too early, at 60 instead of 64. More than half of the files with 10 bits failed, and no conformance stream did.
- The pair above right of a macroblock was only used when the one above was there, too. At the start of a slice the first can exist without the second. Only files with slices limited by bytes showed it.

**What the damaged streams found: a crash.** After 3.4 million inputs a parameter set came whose damage changed the depth in the middle of a sequence, with the size as before. Pictures with one byte a sample were then read as if they had two, and the program stopped at a bounds check. No memory outside was touched. Such a change is refused now. The damage tool now also puts parameter sets of one stream into another; without the repair that finds the fault within 6 to 23 seconds.

**Multiview.** The base pictures of the 20 streams in the suite's `MVC` folder equal ffmpeg's. The other views are skipped, as before.

**Tests.** 35 in the package, 13 of them new. Streams are written bit by bit: fields in both orders, pairs of both kinds beside each other, 4:2:2, 9 and 10 bits, a field that refers to the other one of its frame, a missing field, a change of form in the middle, and constrained intra beside a pair of both kinds, which fails with the version before. The vector code is compared with the formulas of the standard, one sample at a time, also at extreme values.

### Constrained intra in interlaced frames

With `constrained_intra_pred_flag`, intra macroblocks are predicted only from samples of other intra macroblocks. In a frame with pairs, the pair on the left can be divided the other way (fields beside a frame or a frame beside fields). Then both of its macroblocks lie beside the current one, and one can be intra and the other not. A check of 400 files by somebody else found seven that came out wrong or were refused, all of this kind. Three things came together:

**1. What the standard says.** Every sample counts for itself (8.3.1.2, 8.3.2.2, 8.3.3 and 8.3.4, each with 6.4.12.2):

| Current macroblock | Rows on the left (table 6-4) | When only one of the two is intra |
|---|---|---|
| Frame beside fields | even rows from the first macroblock, odd ones from the second | No 4x4, 8x8, 16x16 or chroma block has its whole left side. The corner of the lower blocks lies in an odd row, so it is there when the second one is intra. |
| Field beside a frame | upper half from the first, lower half from the second | Blocks of 4x4 and 8x8 and the mean values of chroma have it in one half. Intra_16x16, and chroma in horizontal and plane mode, need both. |

The expected mode of a block uses the macroblock beside its first row (6.4.11.2, 6.4.11.4); if that is not intra, 2 is expected. This was right here.

**2. Three programs do not follow it, each in its own way.**

- **`bbh264` had a fault:** it took the corner of the lower left 8x8 block for missing in the first case of the table, also when it was there. The corner enters the smoothing of the samples above (8-78), so up to one column of the block was wrong. In 130 valid files, 4 differed from JM; now none does. None of the seven files came from this fault; it was found while looking for their cause.
- **x264 writes invalid streams.** It looks only at the macroblock beside the first row and then takes all samples on the left or none. So it uses modes that are forbidden, which was the reason for refusing. Where it uses mean values, the stream is valid but means other pictures than x264 kept itself. This rule was found by comparing with its `dump-yuv`; its source was not read. Versions 142, 150, 164 and 165 (2014 to 2025) all behave so.
- **ffmpeg 6.1.1** follows neither. For the five refused files it does report "left block unavailable for requested intra mode" or the same for "intra4x4 mode" with `-v error`, ends with status 0, and paints over the rest of the picture. What it paints depends on the number of its threads, and in one file changed between two runs with the same number (files of our own). For the two others it reports nothing. There it differs from JM, and `bbh264` before the repair equalled JM.

**3. What `bbh264` does now.**

- **Streams that name x264** in their first message get x264's rule. The pictures are then exactly those that x264 meant. That is neither what the standard says nor what ffmpeg shows, and it is the only choice for which "right" can be checked.
- **All others get the standard.** If a macroblock beside such a pair asks for forbidden samples all the same, all samples on the left are used, and nothing is refused. That happens when the name was cut out of a file. Such files can still show small errors, as in JM and ffmpeg.

**Why no conformance stream showed the fault.** `CAMACI3_Sony_C` has this case, and it checks the rule: with x264's rule for all streams it fails after two pictures. But it is in Main profile, which has no 8x8 blocks, and only their corner was wrong here. No other stream of `AVCv1` and `FRExt` changes with x264's rule, so none of them has the case where it matters.

**Checks.**

| | Files | Result |
|---|---|---|
| Interlaced, `constrained-intra`, settings by chance, half from films, 1, 2, 4 and 8 threads, against x264's own pictures | 600 | all equal; ffmpeg differs in 51, and reports damage in 35 of them |
| Interlaced files with 8x8 intra blocks and without x264's name, those that JM finds valid, against JM | 130 | all equal; ffmpeg differs in 5 |
| The seven files of the report | 7 | all decoded |

Of the 600 files, 245 have several slices, 308 open groups of pictures and 296 the 8x8 transform.

## Damaged and hostile streams

`libs/h264/fuzz` ran for an hour with three processes on 64 small streams and 4 with 1080 lines in all new forms. Every fourth input was decoded with four threads, too.

| | Inputs | Damage reported | All pictures as before | Other pictures, no message | Pictures | Slowest input | Memory |
|---|---|---|---|---|---|---|---|
| Small streams | 4,499,402 | 3,820,504 | 273,571 | 240,978 | 13,425,073 | 66 ms | 36 MB |
| 1080 lines | 68,585 | 57,193 | 5,225 | 4,157 | 79,333 | 503 ms | 276 MB |

- At the first damaged picture the output ends with a message and status 1. Damage that still follows the rules cannot be seen, as before.
- 3,534,000 further inputs ran against earlier versions; one of them crashed, see above.
- After the repair of constrained intra, 20 minutes with three processes gave 1,233,359 more inputs, 745,896 of them from six streams that have that case: no crash, no hang, slowest 1.3 s while tests ran beside it, at most 234 MB.

Streams made to waste memory or time (`libs/h264/tools/make_hostile.py`; the last two are new):

```
gaps, 1 threads: 0.56 s, 4400 KB
gaps, 8 threads: 0.57 s, 6772 KB
large, 1 threads: 1.42 s, 346304 KB
large, 8 threads: 0.70 s, 478704 KB
sets, 1 threads: 0.11 s, 7380 KB
sets, 8 threads: 0.10 s, 10356 KB
slices_1080p, 1 threads: 0.44 s, 103276 KB
slices_1080p, 8 threads: 0.84 s, 107272 KB
slices_large, 1 threads: 1.44 s, 220260 KB
slices_large, 8 threads: 1.32 s, 234136 KB
pairs_1080p, 1 threads: 0.37 s, 161196 KB
pairs_1080p, 8 threads: 0.45 s, 113272 KB
fields_large, 1 threads: 2.33 s, 768240 KB
fields_large, 8 threads: 1.29 s, 892660 KB
```

`fields_large` has the largest pictures of level 5.2 with 16 reference frames in 4:2:2 with 10 bits. One such frame takes 38 MB. The memory is bounded by the number of frames the stream may keep and by the threads, but that bound is high.

## How it works

- **The old form has its own code.** What touches samples or depends on the form is written over a trait (`libs/h264/variants.blood`) and compiled three times: for frames with 8 bits in 4:2:0, for everything else with 8 bits, and for more bits. Reading macroblocks is shared.
- **Which one is used** follows from the parameter sets. A stream that allows fields but has none is decoded as before; for that its headers are read up to the first field.
- **A field is a picture of its own**, with its own rows to wait for. So the two fields of a frame are decoded at the same time, the second one some rows behind. A frame can lie in memory as a frame or as two fields, and either can be asked for as a frame or as a field.
- **Pairs of macroblocks.** The window of a thread has two rows of macroblocks. What a macroblock leaves to its neighbours is kept, and brought back in the units of the next one according to table 6-4, so the code that reads macroblocks does not know about pairs.
- **10 bits.** The middle value is taken away from each sample before the six-tap filter. Then one pass fits into 16 bits; only the second pass and the transforms need 32.

### What did not help, and what did

- **Choosing the form with an `if` cost the old form up to 6 % of its instructions**, although the condition is known when compiling. The compiler divides a program into units and cannot put a function into its caller across them. It keeps a function beside its callers only if nearly all calls come from there, and calls in branches that are never taken count as well. With methods of the trait in place of the `if`, the loss was gone.
- Link-time optimization did not undo that; the count rose by another 2 %.
- Choosing a buffer by its index from an array of arrays copied 2 KB at every use, see below.

## What is refused

This replaces the table in [h264.md](h264.md#what-is-refused).

| Form | When |
|---|---|
| 4:4:4, lossless coding without a transform, more than 10 bits | at the parameter set |
| Flexible macroblock order, arbitrary slice order, data partitioning, switching slices (SP, SI) | where it occurs, which can be after some pictures |
| Levels above 5.2, pictures larger than its limit | at the parameter set |
| Grey video with an odd size | at the parameter set |
| A change of form, such as from frames to fields, without a new instant picture | where it occurs |
| All new forms, for callers that do not set `all_forms` | before the first picture |

4:4:4 did not fall out by itself: it codes chroma like luma, with contexts and tables of its own.

## Not known

- **Real recordings.** Streams of cameras and broadcasters were not tested. The nearest are the conformance streams of Sony, Panasonic and Broadcom.
- 1080i as separate fields: right in the conformance streams with 1088 lines, but not timed against ffmpeg.
- Constrained intra from other encoders in interlaced files: only the standard and `CAMACI3_Sony_C` say what is right.
- x264 before version 142: a build of 2011 did not run here.
- Damage in broadcasts. `bbh264` stops at the first damaged picture, ffmpeg paints over it and goes on. For recordings from the air that is what one wants.
- A stream that starts in the middle, at an intra field followed by a P field, is decoded as if the lists of references were complete. If the P field refers to pictures before the start, its picture is wrong without a message.
- More than 4 processors, ARM, newer versions of ffmpeg, and ffmpeg with a graphics card.

## Faults and limits found in Blood

No wrong result of compiled code was seen. Two things cost speed without a word:

- **An element of an array of arrays is copied when another field of the same value is changed in the same call.** Here `by_index` copies 2048 bytes and `by_name` nothing:

```blood
pub struct S { a: [[u8; 2048]; 2], b: [u8; 2048], out: [u8; 2048] }
pub fn add(x: [u8; 2048], mut out: [u8; 2048]) { for i in 0..2048 { out[i] = out[i] ^ x[i] } }
pub fn by_index(mut s: S, l: u64) { add(s.a[l & 1], mut s.out) }
pub fn by_name(mut s: S) { add(s.b, mut s.out) }
```

- **More code can make old code slower.** The release build puts functions into 8 to 128 units by the size of the program and by who calls them. A function of the standard library, such as `Shared.with`, is compiled once for each type of result; when new code uses the same type, it may no longer go into the old callers. Results of a type of their own (`InLuma` in `libs/h264/inter.blood`) keep them apart.

## Sources and terms

- Rec. ITU-T H.264 (08/2024), free of charge from https://www.itu.int/rec/T-REC-H.264-202408-S/en , © ITU. New tables in `libs/h264/tables.blood` (field scans, contexts of fields, chroma DC of 4:2:2) are made from its text by `libs/h264/tools/tables.py`.
- Conformance streams from the ITU JVT suite were decoded and compared separately. The repository contains the resulting measurements.
- Films, all by the Blender Foundation under [Creative Commons Attribution 3.0](https://creativecommons.org/licenses/by/3.0/), from https://download.blender.org : Big Buck Bunny (`peach/bigbuckbunny_movies`), its "sunflower" version by Janus Bager Kristensen (`demo/movies/BBB`), Tears of Steel (`demo/movies/ToS`), Sintel (`durian/movies`). `libs/h264/tools/speed_clips.sh` makes the clips of the tables from them.
- ffmpeg and x264 from Ubuntu's packages were run for encoding and comparing. Three more versions of x264 were built from https://code.videolan.org/videolan/x264 (GPL 2) and run. The source of neither was read.
- [JM 19.1](https://vcgit.hhi.fraunhofer.de/jvet/JM) served as a second decoder. The Blood compiler (MIT) showed how it splits the program.
- PyMuPDF (AGPL) turned the standard into text; it is a tool and no part of the program.

## Repeating it

```
blood build --release h264.cli.main -o bbh264
blood test --release libs/h264
python3 -I libs/h264/tools/conformance.py bbh264 DIR_WITH_THE_ARCHIVES > conformance.tsv
python3 -I libs/h264/tools/make_clips.py DIR --form tff && python3 -I libs/h264/tools/compare_all.py bbh264 DIR
python3 -I libs/h264/tools/random_forms.py bbh264 random.tsv --each 100 --first 5000
python3 -I libs/h264/tools/random_forms.py bbh264 constrained.tsv --each 120 --first 20000 --constrained --forms tff,bff,bff-10,tff-422,tff-422-10 --film STEEL --film SUNFLOWER --film BUNNY
bash libs/h264/tools/speed_clips.sh DIR_WITH_THE_FILMS DIR_WITH_THE_CONFORMANCE_STREAMS OUT_DIR
python3 -I libs/h264/tools/bench.py bbh264 OUT.json CLIP... --cases "ffmpeg,bbh264"
python3 -I libs/h264/tools/before_after.py OLD NEW OUT.json CLIP... [--threads 1]
python3 -I libs/h264/tools/make_hostile.py DIR
blood build --release h264.fuzz.main -o fuzz && ./fuzz SEEDS_DIR FIRST COUNT SECONDS
```

Raw results are in `libs/h264/results/forms/`: `conformance.tsv`, `x264-*.txt`, `random.tsv`, `constrained.tsv`, `strict-jm.txt`, `jm-28.txt`, `x264-versions.txt`, `films.txt`, `mvc.txt`, `four-*.json`, `one.json` and `one-2.json` (speed, every single run), `opponent.json`, `before-after-*.json`, `fuzz-*.txt`, `hostile.txt`.
