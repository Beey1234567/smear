# An HEVC decoder in Blood: `bbhevc`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine, 8 GB).

## Answer

1. **All checks passed, and it is faster than ffmpeg.** On four cores a whole decoding run takes 0.70 to 0.81 times as long as ffmpeg's best command, on every one of eight clips (1080p and 4K, 8 and 10 bit). The mark was 1.0.
2. On one core it is about level: 0.86 to 1.04 times ffmpeg's time, median 0.95. The gate was 3.
3. **Pictures are exact.** All 147 conformance streams of Main, Main 10 and Main Still Picture are equal, bit for bit, with one thread and with eight.
4. The 170 streams of the other parts of the suite are all refused with a message, before any picture comes out.
5. All 117 files made with x265 and the 12 real clips are right. In two of the 117 **ffmpeg's pictures are wrong**: x265's own hashes in the stream confirm ours. See "Where ffmpeg is wrong".
6. An hour of damaged streams (1,936,509 inputs): no crash, no hang, slowest 0.53 s, at most 98 MB.
7. It needs about a third of ffmpeg's memory: 60 to 95 MB at 1080p, 170 to 380 MB at 4K.
8. Key frames only: 0.20 to 0.52 times ffmpeg's time.
9. A damaged picture ends the decoding with a message. ffmpeg goes on and paints over it; for recordings from television that is what one wants, and `bbhevc` does not do it.
10. x265 files in which every picture is a key frame (`keyint=1`) are refused, because x265 names a profile of the range extensions in them. See "Refused".

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| Conformance streams of the three profiles: every picture equal; all others refused | all | any wrong picture left | 147 of 147 equal, 170 of 170 refused: **pass** |
| At least 60 files from x265, and real clips, against ffmpeg's pictures | all equal | any difference left after repair | 115 of 117 and 12 of 12 equal; in the other two ffmpeg differs from the encoder and `bbhevc` does not: **pass, with that remark** |
| 1080p and 4K, 4 cores, whole program, median, 8 and 10 bit | at most the same time | more than 2 times | 0.77 (median of eight clips), 0.81 at worst: **pass** |
| One core against ffmpeg with one thread | reported | more than 3 times | 0.95 (median), 1.04 at worst |
| Damaged streams, 1 hour | no crash, no hang over 5 s, at most 1 GB at 1080p, damage reported | a memory fault in plain Blood code | **pass** |

## Speed

Whole programs, from a file in memory to raw pictures in memory, old output removed first. Median of 10 runs after a warm-up, both programs in turn, with the lowest and highest run. "CPU" is processor time, "MB" the most memory. Raw values: `libs/hevc/results/bench-*.json`.

### Four cores

| Clip | Mbit/s | ffmpeg | CPU | MB | bbhevc | CPU | MB | Ratio |
|---|---|---|---|---|---|---|---|---|
| Pedestrians 1080p, 8 bit, 240 pictures | 3.7 | 1.036 s (0.907 to 1.109) | 3.16 s | 198 | 0.728 s (0.689 to 0.764) | 2.60 s | 62 | **0.70** |
| Crowd 1080p, 8 bit, 240 | 19.6 | 1.503 s (1.418 to 1.725) | 4.53 s | 183 | 1.161 s (1.097 to 1.507) | 4.13 s | 59 | **0.77** |
| Boat 1080p, 10 bit, 100 | 14.0 | 0.599 s (0.575 to 0.627) | 1.71 s | 268 | 0.454 s (0.437 to 0.467) | 1.55 s | 88 | **0.76** |
| Crosswalk 1080p, 10 bit, 100 | 4.6 | 0.506 s (0.451 to 0.527) | 1.46 s | 289 | 0.374 s (0.347 to 0.418) | 1.29 s | 96 | **0.74** |
| Trees 2160p, 8 bit, 120 | 34.5 | 1.783 s (1.684 to 1.842) | 6.15 s | 565 | 1.382 s (1.341 to 1.546) | 5.15 s | 168 | **0.78** |
| Old town 2160p, 8 bit, 120 | 30.8 | 1.744 s (1.663 to 1.880) | 5.83 s | 573 | 1.366 s (1.316 to 1.429) | 5.02 s | 170 | **0.78** |
| Boat 2160p, 10 bit, 100 | 33.3 | 2.049 s (1.779 to 2.211) | 6.42 s | 1148 | 1.657 s (1.552 to 1.949) | 6.02 s | 344 | **0.81** |
| Crosswalk 2160p, 10 bit, 100 | 11.8 | 1.784 s (1.660 to 1.986) | 5.54 s | 1167 | 1.370 s (1.302 to 1.461) | 4.93 s | 376 | **0.77** |

The lead has three parts: a little less processor time, about 90 % of four cores in use, and whole pictures written to their places in the file by two extra tasks. The last part does not work into a pipe, where one task writes in order. The lead stays: into `cat > /dev/null` the ratios were 0.73, 0.75, 0.77 and 0.83 (pedestrians and boat at 1080p, old town and boat at 2160p, median of 5 runs).

The machine is shared and its speed changes between sessions by up to 15 %. Both programs ran in turn, so the ratios are steadier than the times.

**The opponent.** Seven ways to run ffmpeg were tried on three clips (`libs/hevc/results/bench-ffmpeg-ways.json`): 4, 5, 6, 8 and 12 threads, its default, and threads by slices. Eight threads were the fastest or level with the fastest, so this is what it is compared with:

```
ffmpeg -v error -nostdin -threads 8 -i IN.mp4 -map 0:v:0 -an -sn -dn -filter_threads 1 \
  -fps_mode passthrough -f rawvideo -y OUT.yuv
bbhevc decode IN.mp4 -o OUT.yuv
```

Threads by slices took 1.5 to 1.8 times as long.

### One core

Both programs held to one processor with `taskset`, `-threads 1` and `--threads 1`. Without that, ffmpeg writes from a second thread.

| Clip | ffmpeg | bbhevc | Ratio |
|---|---|---|---|
| Pedestrians 1080p, 8 bit | 2.454 s (2.358 to 2.582) | 2.188 s (2.140 to 2.377) | 0.89 |
| Crowd 1080p, 8 bit | 3.963 s (3.847 to 4.074) | 3.811 s (3.675 to 4.002) | 0.96 |
| Boat 1080p, 10 bit | 1.534 s (1.486 to 1.589) | 1.462 s (1.445 to 1.537) | 0.95 |
| Crosswalk 1080p, 10 bit | 1.281 s (1.226 to 1.316) | 1.200 s (1.142 to 1.286) | 0.94 |
| Trees 2160p, 8 bit | 5.551 s (5.403 to 6.150) | 4.768 s (4.677 to 5.168) | 0.86 |
| Old town 2160p, 8 bit | 5.494 s (5.212 to 5.622) | 4.705 s (4.537 to 5.059) | 0.86 |
| Boat 2160p, 10 bit | 5.145 s (4.976 to 5.425) | 5.351 s (5.209 to 5.493) | **1.04** |
| Crosswalk 2160p, 10 bit | 4.307 s (4.241 to 4.451) | 4.267 s (4.060 to 4.435) | 0.99 |

The first correct version, without vectors, took 25 times as long as ffmpeg.

### Against libde265, and key frames only

libde265 1.0.15 has no code of FFmpeg. Four threads, 5 runs (4K: 2 runs), from the same stream with start codes.

| Clip | libde265 | bbhevc | Ratio |
|---|---|---|---|
| Pedestrians 1080p, 8 bit | 4.235 s | 0.709 s | 0.17 |
| Boat 1080p, 10 bit | 2.424 s | 0.496 s | 0.20 |
| Trees 2160p, 8 bit | 5.779 s | 1.399 s | 0.24 |
| Boat 2160p, 10 bit | 6.869 s | 1.776 s | 0.26 |

Key frames only, `bbhevc decode --keyframes` against `-skip_frame nokey`, 10 runs. Four of these clips have one or two key frames, so starting the program is most of ffmpeg's time there; the last one has 24.

| Clip | ffmpeg | bbhevc | Ratio |
|---|---|---|---|
| Pedestrians 1080p | 0.103 s | 0.021 s | 0.20 |
| Crowd 1080p | 0.130 s | 0.044 s | 0.34 |
| Old town 2160p | 0.219 s | 0.115 s | 0.52 |
| Boat 2160p, 10 bit | 0.247 s | 0.111 s | 0.45 |
| Big Buck Bunny 1080p | 0.319 s | 0.086 s | 0.27 |
| Crowd 1080p, a key frame every 10 pictures | 1.016 s | 0.213 s | **0.21** |

## Right or wrong

- **Conformance.** Each archive of the suite has the MD5 of all its pictures. `libs/hevc/tools/conformance.py` decodes every stream with one and with eight threads and compares. TSUNEQBD_A_MAIN10_Technicolor_2, with 10 bits of luma and 9 of chroma, is among the equal ones; ffmpeg refuses it. Table: `libs/hevc/results/conformance.tsv`.
- **x265.** `libs/hevc/tools/make_clips.py` makes 117 files: nine presets with 8 and 10 bit, B-frames, references, slices, wavefronts, weights, open and closed groups, all sizes of blocks, lossless, transform skip, scaling lists, offsets, and pictures from 16x16 to 3840x2160. x265 offers no tiles; those are covered by the conformance streams. Table: `libs/hevc/results/x265.tsv`.
- **Real clips.** Eight were made from camera footage with x265, the ones in the tables above. Four more were found as HEVC files: three from test-videos.co.uk (Big Buck Bunny twice, © Blender Foundation, CC BY 3.0, and Jellyfish, terms not stated there) and a music video of 2363 pictures from FFmpeg's collection of samples (ticket 3872, all rights with its owners), whose encoder left out a flag in the display information. All equal. Table: `libs/hevc/results/real.tsv`.
- **Files cut in the middle and a damaged recording.** Two found files end inside a picture because only their beginning was fetched, and one broadcast recording is damaged at picture 40, where ffmpeg and libde265 complain too. `bbhevc` gives all pictures before that place and then says which picture is damaged.
- **Tests.** 23 tests run with `blood test libs/hevc`: every function with vectors against the formula of the standard with random numbers, and whole streams that the tests write themselves, bit by bit.

### Where ffmpeg is wrong

x265 can write the MD5 of every picture it reconstructed into the stream. `libs/hevc/tools/recon.py` compares three decoders with these in 52 combinations of settings and depths:

| Decoder | Streams with a wrong picture |
|---|---|
| bbhevc | 0 of 52 |
| libde265 1.0.15 | 0 of 52 |
| ffmpeg 6.1.1 | **8 of 52** |

The wrong ones have coding tree blocks of 16x16 with sample offsets, or lossless blocks (`cu-lossless`), and differ in a few samples of chroma or luma. That is why two of the 117 files differ from ffmpeg. Newer versions of ffmpeg were not tried. Table: `libs/hevc/results/recon.tsv`.

### Damaged streams

`libs/hevc/fuzz` damages 60 small streams (52 cut from the conformance suite, 8 from x265, MP4 files among them) in one to five places: flipped bits, lost, doubled or foreign bytes, cut ends, mostly in headers and at the start of slices. Every fourth input is decoded with one and with four threads, and both have to give the same pictures and the same message. Four processes ran for an hour; the numbers are in `libs/hevc/results/fuzz.txt`.

Of the inputs, 82 % are reported as damaged, 7 % give all pictures as before, and 7 % give other pictures without a message; the rest were decoded for key frames only. In those the damage left a valid stream: a lost picture at the end, another header value, or other coefficients. A decoder cannot notice that, except by the hashes that some encoders add; `bbhevc` does not look at them, and neither does ffmpeg by default.

The first runs found two faults, both repaired: a stream can start the arithmetic decoder in a state that the standard forbids, and a picture could refer to pictures of another size. Both ended the program with a message about an index, not with a wrong access to memory.

`libs/hevc/tools/make_hostile.py` makes ten streams that try to waste time or memory, such as 100 MB of zeros or 20 million empty units. All end within 0.2 s, but for one that holds 3000 valid pictures.

## Refused

Always with a message and exit status 1:

- 4:0:0, 4:2:2 and 4:4:4; more than 10 bits; pictures with more than 35,651,584 samples (level 6.2).
- Streams with several layers: scalable, multiview and 3D video. Also their base layer, which this decoder could show.
- The tools of the range extensions and of the screen content extensions.
- **Streams that name only profiles 4 and above, even if they use nothing of them.** The rule for this work was that every stream outside the three profiles is refused. Two streams of the suite (GENERAL_8b_420 and GENERAL_10b_420) and files from x265 with `keyint=1` fall under it, although their pictures came out right when the check was left out. To accept them, remove the line with `foreign > 0` in `libs/hevc/params.blood`.
- Damaged streams, from the first damaged picture on; pictures that refer to missing ones.

Pictures of interlaced video are decoded as they are in the stream, one field after the other.

## Using it

```
blood build hevc.cli.main -o bbhevc
bbhevc decode IN.mp4 [--frames N] [--keyframes] [--threads N] -o OUT      (- is the standard output)
```

IN is an MP4 or MOV file, of which the edit list is respected, or a stream with start codes. With 8 bits the output is yuv420p, with 10 bits yuv420p10le, cropped as the stream says. When either luma or chroma has more than 8 bits, both take two bytes a sample and keep their own depth.

Other packages get pictures one after the other from `hevc.Video.next`; the head of `libs/hevc/decoder.blood` shows how. The output never depends on the number of threads.

## How it works

- One thread reads all headers, decides the order and the references, and hands out pictures. The others decode whole pictures side by side. A picture is given on in bands as high as a coding tree block as soon as they are filtered; a picture that refers to it waits only for the bands it needs.
- Each thread decodes in a window of one row of blocks that stays in its cache. The last filter reads the window and writes straight into the band, so finished rows are never copied for their own sake. Pictures with several columns of tiles need a window as high as a tile.
- Cb and Cr lie in turn, sample by sample. Prediction and filters then handle both at once.
- All code that touches samples is written once and compiled for 8 and for 10 bits. Streams with 9 bits or with different depths for luma and chroma use the plain functions of the first version and are slow.
- The compiler makes the right AVX2 instructions out of shuffles with constant tables; there is no assembly and no C.

## Method

- Written from ITU-T H.265 (09/2023). No source of another codec was read. The tables were compared by program with the text of the standard.
- Structure and some code for headers, bands and threads come from this project's own H.264 decoder (`libs/h264/`).
- Conformance streams: https://www.itu.int/wftp3/av-arch/jctvc-site/bitstream_exchange/draft_conformance/ , all of HEVC_v1, RExt, MV-HEVC, SHVC, SCC and 3D-HEVC.
- Sources of the clips, first pictures only, from https://media.xiph.org/video/derf/ : `pedestrian_area` (Taurus Media Technik, "no restrictions"), `crowd_run`, `in_to_tree` and `old_town_cross` (SVT test set; the site calls its clips "believed to be freely redistributable"), `Netflix_Boat` and `Netflix_Crosswalk` (Netflix, CC BY-NC-ND 4.0). Made with x265 3.5, presets `medium` for 1080p and `fast` for 4K, CRF 22 to 26. No media are in the repository.

```
python3 -I libs/hevc/tools/conformance.py bbhevc DIRECTORY > conformance.tsv
python3 libs/hevc/tools/make_clips.py CLIPS && python3 -I libs/hevc/tools/compare_all.py bbhevc CLIPS > x265.tsv
python3 -I libs/hevc/tools/recon.py bbhevc > recon.tsv
python3 -I libs/hevc/tools/bench.py bbhevc OUT.json CLIP...
python3 -I libs/hevc/tools/bench.py bbhevc OUT.json CLIP... --cases "ffmpeg 1 core,bbhevc 1 core"
blood build hevc.fuzz.main -o fuzz && ./fuzz SEEDS FIRST COUNT SECONDS
```

## Faults and limits found in Blood

- `@inline(always)` is not always honoured. In large programs some compile units only declare a small function of another file instead of taking its body in, and then every use is a call. The filter across edges had 154 calls of a function that is no instruction at all. It helps to keep such functions free of calls to each other and to split large functions. `--lto thin` also cures it and made no other difference (within 5 %).
- Generic functions in traits are not supported yet (`not_built_yet: trait_call`).
- There is no saturating conversion from 32 to 16 bits for vectors, and no multiplication of bytes that gives 16 bits. Both are single instructions on Intel, AMD and ARM; here they take three to seven.
- A 32 byte `swizzle` works on both halves separately and gives zeros for indexes from 16 on. The documentation does not say so.
- No memory fault and no wrongly compiled code was seen.

## Not known

- Other processors. Only one AMD machine with AVX-512 was used; the default build uses AVX2. ARM was not tried.
- More than four cores.
- Newer versions of ffmpeg, and ffmpeg with a hardware decoder.
- Why x265 3.5 crashes or hangs in some settings used here (slices without wavefronts, and pictures of 34x50); those are missing from the tests.
- How it behaves with files from phones and cameras. The found files come from x265 and from unknown encoders of television stations and web sites.
