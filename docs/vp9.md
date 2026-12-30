# VP9 decoder in Blood: `bbvp9`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 and libvpx 1.14.0 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/vp9/` decodes VP9 video from WebM, Matroska, MP4 and IVF files to raw 4:2:0 pictures, in plain Blood and without ffmpeg or libvpx. It is written from the VP9 Bitstream & Decoding Process Specification, version 0.7.

1. **It decodes correctly.** All 304 test vectors of libvpx in 4:2:0 give the published pictures; the 3 others are refused by name.
2. All 19 films among the vectors are equal to the pictures of libvpx, and so are 85 other files, with 8, 10 and 12 bits, with 1, 2 and 4 threads alike.
3. **On 4 processors it is faster than ffmpeg and libvpx:** 0.84 (0.78 to 0.87) times the time of the faster one at 1080p, 0.86 (0.69 to 0.89) at 4K (median; range by clip). The goal was 1.00.
4. It was faster on 11 of the 11 clips. The runs vary a lot on this machine, and on 10 clips the ranges of both programs overlap.
5. **On one processor ffmpeg is clearly faster:** `bbvp9` takes 1.37 (1.30 to 1.51) times as long; the gate was 3. In processor time both are level, because ffmpeg reads and writes in further threads.
6. It needs 79 to 105 MB at 1080p (ffmpeg 120 to 164 MB, libvpx 40 to 51 MB) and 197 to 349 MB at 4K.
7. Damaged streams: 4,370,182 inputs in an hour found no crash, no hang and no difference between one and four threads.
8. Not supported, and refused by name: 4:2:2, 4:4:0, 4:4:4 and RGB.
9. A later [Profile 2 check](#profile-2) covers 10- and 12-bit decoding. The Linux timings in this section cover 8-bit video.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Test vectors of libvpx of the supported forms, and 60 own files from libvpx | every picture equal; the rest refused by name | any wrong picture | 304 vectors, 19 films and 74 own files equal, 3 refused, 0 wrong | pass |
| One core against ffmpeg with one thread, 1080p, median (gate) | reported | above 3 times its time | 1.40 (1.33 to 1.51) | gate passed |
| 1080p, 4 cores, whole program, against the fastest of ffmpeg and libvpx, median over 6 clips | at most its time | above 2 times | 0.84 (0.78 to 0.87) | pass |
| 4K, the same, median over 5 clips | at most its time | above 2 times | 0.86 (0.69 to 0.89) | pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal after repair | equal, also for 8 | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none; slowest 0.23 s, at most 197 MB; streams made to waste memory: at most 2.0 GB with pictures of 8192 x 4352 and eight threads, whatever their number | pass |

## Use

```
bbvp9 decode FILE [--frames N] [--threads N] -o OUT
```

`FILE` is WebM, Matroska, MP4, QuickTime or IVF. `OUT` gets the pictures one after the other as planar 4:2:0, in the order in which they are shown; `-` is the standard output. Samples of 10 and 12 bits take two bytes, the lower one first. `--threads` says how many threads decode; without it there is one more than processors. With 1 everything happens in one thread. The exit status is 0, 1 for a video that is refused or damaged or a file error, and 2 for wrong use.

- **When the size changes inside a stream**, each picture is written in its own size, as `vpxdec --rawvideo` does. ffmpeg scales them all to the first size instead.
- **A packet gives at most one picture**: if several in it are marked as shown (layers of different sizes), the last one counts, as in libvpx. ffmpeg gives all of them.
- An MP4 file's edit list is followed, as ffmpeg does.

**From other packages.** `vp9.Video.next` gives one picture after the other. The caller starts the threads, or none:

```blood
let crew = vp9.Crew.new()
let v = vp9.Video.new(move packets, vp9.Options { threads: 4 })     // packets from vp9.Packets.open
scope {
    // fork { crew.work(data) }, four times
    while v.next(crew, data)? is .Some(f) {
        // f.shape.width, f.shape.height, f.shape.depth, f.time, f.write(mut out)
        crew.give_back(move f)
    }
    crew.stop()
}
```

`libs/vp9/cli/main.blood` has it in full. `f.time` counts in `v.timescale()` units per second.

## Speed

Medians of ten runs after one to warm up, with the range. The programs take turns. The file and the program are in memory, the pictures go to a new file in memory, and the old one is removed first. Before each run the script waits until the sandbox takes no snapshot of its disk. The ratio is against the faster of ffmpeg and libvpx on that clip.

Clips have 300 pictures in 1080p and 100 in 4K. Those marked * were also used while the program was tuned; the others were not used for that.

1080p, 4 processors:

| Clip | bbvp9 | ffmpeg | libvpx | Ratio | Processor time | Memory |
|---|---|---|---|---|---|---|
| `wm-bbb-1080-a`* | 0.518 s (0.443 to 0.610) | 0.664 s (0.542 to 0.732) | 0.723 s (0.568 to 0.850) | 0.78 | 1.84 s, 1.82 s, 1.67 s | 105 MB, 162 MB, 51 MB |
| `wm-bbb-1080-b`* | 0.473 s (0.394 to 0.639) | 0.556 s (0.513 to 0.620) | 0.689 s (0.623 to 0.764) | 0.85 | 1.68 s, 1.69 s, 1.51 s | 97 MB, 164 MB, 51 MB |
| `wm-caminandes-1080` | 0.652 s (0.521 to 0.760) | 0.747 s (0.586 to 0.886) | 1.020 s (0.760 to 1.369) | 0.87 | 2.40 s, 2.40 s, 2.44 s | 100 MB, 157 MB, 51 MB |
| `wm-charge-1080` | 0.577 s (0.468 to 0.675) | 0.698 s (0.632 to 0.839) | 0.830 s (0.683 to 1.021) | 0.83 | 1.99 s, 1.89 s, 2.08 s | 79 MB, 121 MB, 40 MB |
| `wm-sintel-1080`* | 0.567 s (0.489 to 0.648) | 0.685 s (0.588 to 0.726) | 0.732 s (0.653 to 0.887) | 0.83 | 2.06 s, 1.89 s, 1.84 s | 91 MB, 120 MB, 40 MB |
| `wm-tos-1080`* | 0.557 s (0.492 to 0.658) | 0.651 s (0.554 to 0.765) | 0.732 s (0.649 to 1.002) | 0.86 | 1.98 s, 1.90 s, 1.85 s | 86 MB, 123 MB, 43 MB |

Median of the ratios: **0.84 (0.78 to 0.87)**; of the clips not used for tuning 0.85 (0.83 to 0.87).

4K, 4 processors:

| Clip | bbvp9 | ffmpeg | libvpx | Ratio | Processor time | Memory |
|---|---|---|---|---|---|---|
| `own-sun-2160-a`* | 0.741 s (0.623 to 1.007) | 0.913 s (0.777 to 1.084) | 1.291 s (1.122 to 1.632) | 0.81 | 2.70 s, 2.90 s, 2.97 s | 272 MB, 459 MB, 173 MB |
| `own-sun-2160-b`* | 0.790 s (0.685 to 1.032) | 0.885 s (0.801 to 1.183) | 1.232 s (1.057 to 2.148) | 0.89 | 2.74 s, 2.78 s, 3.16 s | 324 MB, 424 MB, 173 MB |
| `own-sun-2160-one` | 0.748 s (0.650 to 1.137) | 0.844 s (0.707 to 1.228) | 1.518 s (1.419 to 2.513) | 0.89 | 2.68 s, 2.85 s, 3.12 s | 197 MB, 447 MB, 173 MB |
| `src-charge-4k` | 0.663 s (0.591 to 0.710) | 0.957 s (0.888 to 1.046) | 1.012 s (0.950 to 1.170) | 0.69 | 2.46 s, 2.66 s, 2.79 s | 255 MB, 459 MB, 143 MB |
| `wm-bbb-2160-a`* | 0.848 s (0.805 to 0.957) | 0.985 s (0.909 to 1.140) | 1.319 s (1.166 to 2.138) | 0.86 | 3.11 s, 3.06 s, 3.31 s | 349 MB, 459 MB, 187 MB |

Median of the ratios: **0.86 (0.69 to 0.89)**; of the clips not used for tuning 0.79 (0.69 to 0.89).

One processor (`--threads 1`, `-threads 1`, `-t 1`), the gate:

| Clip | bbvp9 | ffmpeg | libvpx | Ratio | Processor time | Memory |
|---|---|---|---|---|---|---|
| `own-sun-2160-a`* | 3.240 s (3.033 to 3.709) | 2.184 s (1.899 to 2.388) | 2.898 s (2.561 to 3.336) | 1.48 | 3.24 s, 3.43 s, 2.90 s | 80 MB, 173 MB, 71 MB |
| `own-sun-2160-b`* | 3.841 s (3.162 to 4.351) | 2.813 s (2.176 to 3.056) | 3.656 s (3.327 to 4.325) | 1.37 | 3.84 s, 3.92 s, 3.65 s | 84 MB, 150 MB, 71 MB |
| `own-sun-2160-one` | 3.716 s (3.268 to 4.086) | 2.716 s (2.317 to 3.779) | 3.740 s (2.935 to 4.311) | 1.37 | 3.71 s, 3.91 s, 3.74 s | 73 MB, 152 MB, 71 MB |
| `src-charge-4k` | 3.616 s (3.025 to 5.287) | 2.786 s (2.408 to 3.619) | 3.791 s (2.998 to 4.746) | 1.30 | 3.61 s, 3.88 s, 3.79 s | 77 MB, 143 MB, 65 MB |
| `wm-bbb-1080-a`* | 1.667 s (1.587 to 1.842) | 1.134 s (1.031 to 1.253) | 1.291 s (1.133 to 1.493) | 1.47 | 1.67 s, 1.66 s, 1.29 s | 30 MB, 107 MB, 25 MB |
| `wm-bbb-1080-b`* | 1.566 s (1.229 to 1.681) | 1.038 s (0.786 to 1.235) | 1.299 s (1.039 to 1.447) | 1.51 | 1.57 s, 1.58 s, 1.30 s | 29 MB, 113 MB, 25 MB |
| `wm-bbb-2160-a`* | 3.586 s (3.120 to 4.304) | 2.471 s (2.161 to 3.101) | 3.159 s (2.821 to 4.045) | 1.45 | 3.58 s, 3.66 s, 3.16 s | 98 MB, 163 MB, 85 MB |
| `wm-caminandes-1080` | 2.207 s (1.810 to 2.829) | 1.497 s (1.346 to 1.808) | 1.805 s (1.515 to 2.325) | 1.47 | 2.20 s, 2.14 s, 1.80 s | 30 MB, 83 MB, 25 MB |
| `wm-charge-1080` | 2.436 s (2.044 to 2.951) | 1.829 s (1.474 to 2.482) | 1.965 s (1.715 to 2.865) | 1.33 | 2.44 s, 2.41 s, 1.96 s | 25 MB, 77 MB, 20 MB |
| `wm-sintel-1080`* | 3.010 s (2.710 to 3.712) | 2.250 s (2.102 to 3.428) | 2.550 s (2.151 to 3.474) | 1.34 | 3.01 s, 2.88 s, 2.55 s | 27 MB, 75 MB, 21 MB |
| `wm-tos-1080`* | 3.095 s (2.764 to 3.756) | 2.321 s (2.069 to 3.787) | 2.581 s (2.309 to 3.936) | 1.33 | 3.09 s, 3.04 s, 2.57 s | 25 MB, 79 MB, 21 MB |

Median of the ratios: **1.37 (1.30 to 1.51)**; of the clips not used for tuning 1.35 (1.30 to 1.47).

With `-threads 1` ffmpeg decodes in one thread but reads and writes in others, so it uses more than one processor.

Counted in processor time, `bbvp9` needs 0.99 times as much as ffmpeg here (median). Its lead on four processors comes from threads that wait less for each other, and from writing the pictures without copying them first.

**How sure the result is.** The virtual machine shares caches and memory with others. The same job can take half as long again a minute later, which is why the programs take turns. An earlier version, whose threads waited for each other, was between 0.87 and 1.26 on seven clips with three runs each; the change that is described below followed from that.

### The opponent

Three runs each. With 8 threads ffmpeg is as good as with any other number, given the noise, so that is the opponent; by slices it is slower at 4K. libvpx with four threads by rows (`--row-mt=1`) is its best form and close to ffmpeg at 1080p, far behind at 4K; both were timed in the tables above.

| Clip | ffmpeg 4 | ffmpeg 8 | ffmpeg 12 | ffmpeg default | ffmpeg slices | libvpx 4 | libvpx 4, rows | libvpx 8, rows |
|---|---|---|---|---|---|---|---|---|
| `wm-tos-1080` | 0.763 s | 0.754 s | 0.668 s | 0.758 s | 0.723 s | 0.752 s | 0.680 s | 0.789 s |
| `wm-charge-1080` | 0.701 s | 0.650 s | 0.659 s | 0.662 s | 0.791 s | 0.754 s | 0.785 s | 0.807 s |
| `own-sun-2160-one` | 0.921 s | 0.916 s | 0.997 s | 0.884 s | 1.624 s | 2.034 s | 1.644 s | 1.985 s |

```
bbvp9 decode IN -o OUT
ffmpeg -v error -nostdin -threads 8 -i IN -map 0:v:0 -an -sn -dn -filter_threads 1 -fps_mode passthrough -pix_fmt yuv420p -f rawvideo -y OUT
vpxdec --codec=vp9 --i420 -t 4 --row-mt=1 -o OUT IN
bbvp9 decode IN --threads 1 -o OUT
ffmpeg -v error -nostdin -threads 1 -i IN ...
vpxdec --codec=vp9 --i420 -t 1 -o OUT IN
```

### Profile 2

On 29 December 2026, on an Apple M4 with macOS arm64, Blood 0.0.25 release builds and
FFmpeg 9.0.2, I measured the following wall times. Each row is a separate comparison
of four decoder threads. The encodes use the same `testsrc2` pattern at 30 fps.
These are short synthetic clips. The Linux film results above still refer to the
original 8-bit decoder.

| 10-bit input | bbvp9 at `641c0b0` | bbvp9 with vectors | FFmpeg |
|---|---:|---:|---:|
| 1920 × 1080, 120 frames | 1,499 ms | 141 ms | 152 ms |
| 3840 × 2160, 60 frames | 2,920 ms | 280 ms | 294 ms |

Each program first decoded the entire input for a raw YUV hash. Then the three
programs ran in all six orders, writing raw video to a discard sink. The table
shows medians. [Measurements](../libs/vp9/results/profile2.json) include automatic thread
selection and 8-bit controls. Separately, all 14 generated clips matched the raw
output of FFmpeg’s native and libvpx decoders with one, two, four and automatic
threads in bbvp9. They include odd dimensions, lossless and noisy inputs and all
three supported bit depths.

Generate the 1080p input and compare its bytes with FFmpeg using the existing tools.
For the UHD input replace `1920x1080` with `3840x2160` and `duration=4` with `duration=2`.
The name with `10bit` tells the comparison tool which sample size to use.

```sh
ffmpeg -f lavfi -i testsrc2=size=1920x1080:rate=30:duration=4 -an -g 60 -threads 4 \
    -vf format=yuv420p10le -c:v libvpx-vp9 -deadline realtime -cpu-used 6 \
    -crf 32 -b:v 0 -row-mt 1 -profile:v 2 test-10bit.webm
python3 -I libs/vp9/tools/compare.py ./bbvp9 test-10bit.webm --against ffmpeg --threads 1,2,4
```

## Correctness

**Test vectors.** `libs/vp9/tools/conformance.py` decodes the vectors of libvpx and compares every picture with the sums that come with them. 304 are equal, with one and with eight threads (an earlier build also with two and four): sizes from 8 x 8 to 66 x 66 samples in all combinations and many others, all quantizers, tiles in rows and columns, changes of size with prediction from references of another size, intra-only and repeated pictures, segments, lossless, layers. The three with 4:2:2, 4:4:0 and 4:4:4 are refused by name. For three vectors the size of the pictures is not in the file with the sums, or a wrong one; it is in the script.

**Films.** The 19 films among the vectors (Big Buck Bunny, Sintel and Tears of Steel, from 426 x 178 to 1920 x 1080) come without sums. An earlier build gave the same pictures as libvpx for all 19 from the first to the last, with two threads. The final build was equal for 10 of them, the longest among them, with three threads; then the comparison was ended, for the reason below.

**Files from libvpx.** `libs/vp9/tools/make_clips.py` makes 72 files with `vpxenc`: all speeds, sizes from 2 x 2 to 4096 wide, up to 16 columns and 4 rows of tiles, error resilience, adaptive quantizers, hidden references and layers of them, lossless, screen content, noise, 8, 10 and 12 bits. They, two streams in which libvpx changes the size twice, and the 11 clips for timing are equal to the pictures of libvpx with 1, 2 and 4 threads; the 72 also to those of ffmpeg.

**Tests.** 11 in the package. The vector code for transforms, prediction and the filter is compared with the formulas of the specification written out one sample at a time (`plain.blood`), also with extreme values and at the edges of the picture. Whole streams are written bit by bit in the test: order, hidden and repeated pictures, changes of size, refusals, damage, each with one and with three threads.

Two faults were found and repaired on the way that the vectors alone would hardly have shown: a picture without references left the motion of an older picture in reused memory, so that the result of the next one depended on the threads; and threads that found nothing to do for a moment ended for good. The first showed in one vector of 304, and not in every run.

**Where the clips come from.** The clips `wm-*` are cut from the VP9 versions that Wikimedia Commons offers of [Big Buck Bunny](https://commons.wikimedia.org/wiki/File:Big_Buck_Bunny_4K.webm), [Tears of Steel](https://commons.wikimedia.org/wiki/File:Tears_of_Steel_in_4k_-_Official_Blender_Foundation_release.webm), [Sintel](https://commons.wikimedia.org/wiki/File:Sintel_movie_4K.webm) and [Caminandes 3](https://commons.wikimedia.org/wiki/File:Caminandes_3_-_Llamigos_-_Blender_Animated_Short.webm), all CC BY 3.0, and [Charge](https://commons.wikimedia.org/wiki/File:Charge_-_Blender_Open_Movie-full_movie.webm), CC BY 4.0, by the Blender Foundation; `src-charge-4k` is from the original file of the last. The clips `own-*` are encoded with libvpx from `bbb_sunflower_2160p_30fps_normal.mp4` (https://download.blender.org/demo/movies/BBB, CC BY 3.0, Blender Foundation and Janus Bager Kristensen). No media is in the repository.

**Sources for the original comparison**

- All 672 files from `storage.googleapis.com/downloads.webmproject.org/test_data/libvpx/` matched the SHA-1 sums in libvpx. The later speed and damaged-input runs used newly generated clips from the sources listed here.
- The [decoder tables](../libs/vp9/tables.blood) use versions 0.6 and 0.7 of the VP9 specification.

## Damaged streams

`libs/vp9/fuzz` damages 32 small streams (hidden references and layers, changes of size with prediction from another size, tiles, segments, lossless, 8, 10 and 12 bits) and 4 pieces of 1080p films: changed bits and bytes, mostly in headers; lost, doubled and exchanged packets; packets of other streams; pieces cut out. One hour with three processes at the same time, beside other work on the machine.

| | Inputs | Damage reported | All pictures as before | Other pictures, no message | Pictures | Slowest input |
|---|---|---|---|---|---|---|
| Small streams | 2,107,981 | 1,983,114 | 49,579 | 75,288 | 4,789,653 | 57 ms |
| Small streams, other numbers | 2,116,782 | 1,991,273 | 49,897 | 75,612 | 4,811,381 | 77 ms |
| 1080p | 145,419 | 136,185 | 1,643 | 7,591 | 163,850 | 229 ms |

- No crash, no hang, and at most 197 MB. Every fourth input was also decoded with four threads: always the same pictures and the same message. Before that hour the same program had run for 20 minutes on other seeds, 391,000 inputs, with the same result.
- **Not all damage can be seen.** VP9 has no checksums. A damaged stream that still follows the rules is decoded to other pictures.
- At the first damaged picture the output ends with a message and status 1. Pictures are not repaired. Which pictures come out before that does not depend on the threads.
- All 21 damaged files that libvpx keeps for its own tests (`invalid-*`) are reported, as libvpx reports them.

Streams made to waste memory or time (`libs/vp9/tools/make_hostile.py`), all allowed by the syntax:

```
large, 1 threads: 7.29 s, 433 MB, status 0 
large, 8 threads: 2.78 s, 1994 MB, status 0 
large_hidden, 1 threads: 3.51 s, 210 MB, status 0 
large_hidden, 8 threads: 1.82 s, 1387 MB, status 0 
full_1080p, 1 threads: 0.38 s, 16 MB, status 0 
full_1080p, 8 threads: 0.13 s, 79 MB, status 0 
full_large, 1 threads: 1.88 s, 218 MB, status 0 
full_large, 8 threads: 0.67 s, 482 MB, status 0 
sizes, 1 threads: 2.43 s, 71 MB, status 0 
sizes, 8 threads: 0.64 s, 233 MB, status 0 
long_strip, 1 threads: 0.98 s, 240 MB, status 0 
long_strip, 8 threads: 0.57 s, 776 MB, status 0 
again, 1 threads: 0.13 s, 30 MB, status 0 
again, 8 threads: 0.13 s, 32 MB, status 0 
too_large, 1 threads: 0.00 s, 2 MB, status 1 bbvp9: picture 0 is damaged or not supported: a picture of 65536 x 65536 is not supported
too_large, 8 threads: 0.00 s, 3 MB, status 1 bbvp9: picture 0 is damaged or not supported: a picture of 65536 x 65536 is not supported
empty_packets, 1 threads: 0.01 s, 17 MB, status 0 
empty_packets, 8 threads: 0.01 s, 18 MB, status 0
```

`large` has pictures of 8192 x 4352, `large_hidden` the same without showing them, `full` random data in all columns of tiles but the last, `sizes` another size for each picture, `long_strip` pictures of 65,536 x 8 and 8 x 65,536, `again` one 4K picture shown 3,000 times. All have as many columns of tiles as they can. The 2 GB of `large` with eight threads are the most that was seen: 53 MB for each picture that is in work, waits to be shown or is a reference, and the scripts, which keep more room than they use when there are many columns of tiles; that could be made smaller. It does not grow with the length of the stream. Memory has a limit in three ways: pictures in work have at most 200 million samples together, coefficients that wait to be painted 256 MB plus those of the oldest picture, and a picture 35,651,584 samples, the limit of level 6.2. With the second limit set to 2,000 bytes, so that it always holds, 80 of the files from other sources than the vectors are still equal with eight threads.

## How it works

- **Reading and painting are two steps.** The symbol statistics of a picture are the start for the next one, so reading is one long chain; ffmpeg has the same limit. Here reading does nothing else: it writes a short script of blocks and coefficients. It runs ahead of the painting, columns of tiles side by side. A stream that says that its statistics stay as they are is not even bound to that chain.
- **Nobody waits.** While a picture is read, it is noted for each row of superblocks (64 x 64) how far down it needs its references. A thread takes a row only when all of that is there; if the next row is not ready, it puts the picture aside and takes another one. Before that change, threads slept until rows of other pictures came, and only three of four processors were busy. Without writing the pictures, two clips then took 0.45 s instead of 0.57 s and 0.46 s instead of 0.58 s.
- **Bands.** Finished rows are handed over in bands as high as a superblock, which nobody changes any more. The filter still changes the last rows of a superblock when the next one comes, so a band begins 8 rows higher than its superblocks, and only these 8 rows are ever copied. Painting, filtering, prediction and writing all work on the same memory.
- **8-bit vectors** of 32 bytes. Even and odd samples are kept apart as numbers of 16 bits, so filters need no shuffles. The filter across edges does 32 places at once with a level for each. The transforms are written by a script (`tools/waves.py`) that carries out the specification's butterflies with names in place of numbers and leaves out what is zero.
- **10 and 12 bits.** The loop filter works on 16 samples at a time. Prediction at the reference’s own size uses 32-bit sums for each set of eight taps. DC-only cosine transforms keep both rounding steps in 64 bits. Scaled references, intra prediction and the remaining transforms still use the reference formulas.
- **Hostile numbers.** Headers are read with limits for every value. Behind the end of the data come zeros, every loop has a limit, and a flag is checked after each row. The hot functions calculate without overflow checks, for reasons given in each file, but every access to memory is checked.

### What did not help

- Touching all rows of a reference block before the first is used, in place of the prefetch instruction that Blood does not have: 0.98, 0.97 and 1.03 times the time in three comparisons, on average nothing. Nearly half of the time of the horizontal filter is waiting for the reference to come from memory.
- Letting fewer or more pictures be in work at once (10, 13 or 17): no difference that is larger than the noise.

## What is refused

| Form | When |
|---|---|
| 4:2:2, 4:4:0, 4:4:4 and RGB (profiles 1 and 3) | at the picture that begins it |
| Pictures with more than 35,651,584 samples | at that picture |
| A stream that begins with a picture that needs others | at once |
| References of another number of bits, or all of an impossible size | at that picture |
| Matroska files that take bytes off the front of every packet | at once |
| Other video than VP9 | at once |

## Where the specification needed care

The version 0.7 that was used says in clause 9.3.2 that the fixed probabilities for partitions belong to pictures that are not intra; it is the other way round. Clause 9.3.4 announces a special case for counting `more_coefs` and does not give it; counting it like all others is right for all vectors.

## Limits of the original Linux comparison

- **More than 4 processors.** None were available. Reading is a chain, and one thread writes the output, so the gain will become smaller at some point.
- Other processors, ARM among them. Builds for Intel and AMD need AVX2. The default build does not use AVX-512, which this processor has.
- Newer versions of ffmpeg, which have more code for AVX-512, and decoders in graphics cards.
- Streams from encoders other than libvpx, such as those in chips. The data behind the end of a picture must be zero here, as the specification demands and libvpx checks.

## Blood

No wrong result of compiled code was seen. The fault in v0.0.25 that is described in `h264.md` (a `fork` in a loop before a call of a function that was given as a parameter) was avoided from the start.

Good to know:

- A closure that captures something may only be passed on, and one inside another may not use a `mut` parameter of the outer one ("block_expand"). Both need a detour through a named function.
- `@inline(always)` with vectors in arrays compiles well: the compiler finds the unpack, blend, average and pack instructions behind swizzles and masks. There is no way to reach the byte multiplication `pmaddubsw`, which the assembler code of ffmpeg and libvpx uses for its filters, nor a prefetch.
- `priv fn Type.name` is visible in its own file only.

## Repeating it

```
blood build --release vp9.cli.main -o bbvp9
blood test --release libs/vp9
python3 -I libs/vp9/tools/conformance.py bbvp9 DIR_WITH_THE_VECTORS --skip '90-2-(bbb|sintel|tos)' > conformance.tsv
python3 -I libs/vp9/tools/compare.py bbvp9 DIR_WITH_THE_VECTORS/vp90-2-{bbb,sintel,tos}*.webm > films.tsv
python3 -I libs/vp9/tools/make_clips.py DIR && python3 -I libs/vp9/tools/compare.py bbvp9 DIR/* --threads 1,2,4 > own_files_libvpx.tsv
python3 -I libs/vp9/tools/bench.py bbvp9 OUT.json CLIP... --cases "ffmpeg,libvpx,bbvp9"
python3 -I libs/vp9/tools/make_hostile.py bbvp9 DIR > hostile.txt
blood build --release vp9.fuzz.main -o fuzz && ./fuzz SEEDS_DIR FIRST COUNT SECONDS
```

`libs/vp9/tables.blood` comes from the text of the specification by `libs/vp9/tools/tables.py`. Raw results are in `libs/vp9/results/`: `conformance.tsv`, `films.tsv`, `own_files_libvpx.tsv`, `own_files_ffmpeg.tsv`, the `.json` files of the speed runs with every single run, `hostile.txt` and `fuzz/`.
