# Resizing video frames (`bbscale`)

29 December 2026. Step 23 of `docs/plan.md`. Everything marked with a number was run on one machine: 4 processors (AMD EPYC, Zen 4), 8 GB, Ubuntu 24.04, Blood 0.0.25. Raw results are in `libs/scale/results/`.

## The answer in ten lines

1. `bbscale` makes raw frames and Y4M smaller or larger on all cores, with bilinear, bicubic and Lanczos filters.
2. **Speed: the goal of 2 times is missed.** The median over 50 cases is **1.80** times the fastest ffmpeg command of the same quality. The stop number was 1.2.
3. Against the fastest accurate command of ffmpeg at all, also where its quality is lower, the median is 1.67.
4. That opponent is not a usual command: mostly two to four ffmpeg 8.1 processes at once that share one output file. Against one command of Ubuntu's ffmpeg 6.1 the median is 2.42.
5. From 4K to 1080p it is 2.1 to 2.2 times faster, from 1080p down 1.6 to 2.6, from 720p to 1080p only 1.3 to 1.4. There, writing the output to one file takes most of the time for any program.
6. The clips are short, and ffmpeg needs 37 to 71 ms to start. In long jobs the median against any quality falls to about 1.5.
7. **Quality passes:** at most 0.023 dB below `zscale` in 123 cases, and up to 6.9 dB above it. It is within 0.024 dB of what rounding to whole numbers allows.
8. One core (the gate): 1.17 to 2.44 times faster, median 1.44.
9. The bytes are the same for 1, 2, 3 and 4 threads. Memory is 4.5 MB from file to file and 62 MB into a pipe for 4K.
10. An hour of damaged and hostile input found no crash, no hang and no memory fault. An earlier short run found one bug, which is repaired.

## The numbers fixed beforehand

| Check | Pass | Stop | Result |
|---|---|---|---|
| PSNR against the exact filter, compared with `zscale` | not worse by more than 0.1 dB | more than 0.5 dB worse | **passed**: 0.023 dB worse at most |
| SSIM, the same | | | 0.0000023 worse at most |
| Speed, 4 cores, against the fastest command of the same quality | 2 times | below 1.2 | **missed**: 1.80 (1.32 to 3.65) |
| One core (gate) | reported | below 0.8 | 1.44 (1.17 to 2.44) |
| Same bytes for 1, 2 and 4 threads | equal | unequal | **passed** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | **passed** |

"The same quality" means a PSNR at most 0.1 dB below that of `bbscale` in the same case. This is the same tolerance as in the quality row. In one of 51 cases no ffmpeg command reached it, so 50 count.

## What limits ffmpeg

The first look was taken before any code was written, with 48 frames of 4K in memory. The search for the fastest command and the quality table came later.

- **Copying, not scaling.** Reading and writing raw frames without scaling took 4.5 ms per 4K frame, a whole job with `zscale` and four threads 5 to 7 ms (`first_look.txt`).
- **`scale` is accurate only with `accurate_rnd`.** Without it Lanczos loses 0.5 to 2.9 dB. With it, `scale` is close to perfect for smaller pictures, but up to 1.0 dB below `zscale` from 720p to 1080p at 8 bits (4:2:0).
- **`zscale` rounds in between.** With 8 bits it loses up to 1.2 dB (4:2:0) and 2.6 dB (RGB, gray); with 10 bits 0.9 to 6.9 dB.
- **Threads inside a filter help little.** One process with four filter threads is slower than four processes with one thread each. ffmpeg 8.1 reads, scales and writes at the same time, and is faster than 6.1 for the same command.
- For RGB, `scale` leaves out every other chroma sample when halving, unless `full_chroma_inp+full_chroma_int` is set: 46 to 52 dB instead of 59.

`libs/scale/results/opponent.json` holds the search: 28 commands for each of 12 jobs, three runs each. The winner was always `zscale`, split over three or four processes, or over two with two threads each. In the final timing one process with two threads won some cases too. `scale` without `accurate_rnd` never won, so it is not in the final timing. `fast_bilinear` and `area` are other filters and were left out.

## Speed

Four processors, input and output in `/dev/shm`, median of ten runs, interleaved, after a warm-up. The columns are how many times faster `bbscale` is, as medians over the clips.

| Job | Clips | Filter | `bbscale`, ms per frame | Same quality | Any quality | Parts in separate files | One command of 6.1 |
|---|---|---|---|---|---|---|---|
| 4K to 1080p | 5 | bilinear | 1.63 | 2.20 | 2.20 | 2.38 | 2.83 |
| 4K to 1080p | 5 | bicubic | 1.96 | 2.19 | 1.98 | 2.19 | 2.48 |
| 4K to 1080p | 5 | lanczos | 2.14 | 2.13 | 2.07 | 2.23 | 2.42 |
| 1080p to 720p | 4 | bilinear | 0.61 | 1.65 | 1.65 | 1.66 | 2.20 |
| 1080p to 720p | 4 | bicubic | 0.66 | 1.64 | 1.64 | 1.61 | 2.05 |
| 1080p to 720p | 4 | lanczos | 0.79 | 1.69 | 1.63 | 1.66 | 2.10 |
| 1080p to 640x360 | 4 | bilinear | 0.40 | 1.66 | 1.66 | 1.65 | 2.73 |
| 1080p to 640x360 | 4 | bicubic | 0.45 | 2.49 | 1.75 | 1.75 | 2.58 |
| 1080p to 640x360 | 4 | lanczos | 0.52 | 2.57 | 1.66 | 1.66 | 2.49 |
| 720p to 1080p | 4 | bilinear | 1.02 | 1.34 | 1.34 | 1.09 | 1.49 |
| 720p to 1080p | 4 | bicubic | 1.01 | 1.36 | 1.36 | 1.16 | 1.52 |
| 720p to 1080p | 4 | lanczos | 1.05 | 1.39 | 1.41 | 1.22 | 1.57 |

| Cases | Same quality | Any quality |
|---|---|---|
| all 51 | 1.80 (1.32 to 3.65) | 1.67 (1.32 to 2.31) |
| 15 with clips used while the code was written | 2.17 (1.36 to 3.65) | 1.71 (1.36 to 2.31) |
| 36 with other clips | 1.73 (1.32 to 2.72) | 1.67 (1.32 to 2.27) |
| 17 with Lanczos, the default | 2.10 (1.38 to 3.65) | 1.64 (1.38 to 2.13) |

- "Parts in separate files" is four processes that write four files. This is less than what was asked for, because the parts still have to be joined. From 720p to 1080p `bbscale` is only 1.1 to 1.2 times faster than that.
- The 12 cases from 720p to 1080p were timed twice, because the first round left out a command that had won in the search. The first round gave 1.19 to 1.42, the second, which counts here, 1.32 to 1.45. The medians over all cases are the same with both.
- After the other cases were timed, only reading and writing pipes changed in the program.
- The table "every case" with ranges and processor time is in `libs/scale/results/report.md`. For 4K to 1080p with Lanczos `bbscale` uses 0.7 to 0.8 s of processor time, the opponent 1.5 s.
- The ranges are wide, often 10 to 20 % to both sides, on this shared machine.
- **Start-up time flatters `bbscale`.** With one frame, ffmpeg 8.1 takes 37 ms, 6.1 takes 71 ms and `bbscale` 5 ms. A job here takes 0.1 to 0.5 s. With these times taken off, the median against any quality is 1.49 (1.16 to 2.14). This is calculated, not run.
- **Why enlarging gains little.** 400 frames of 1080p are 1.2 GB. A C program with four threads that only writes them to one file in memory needs 0.32 to 0.40 s; Linux lets one thread at a time into a file. `bbscale` needs 0.39 to 0.48 s for the whole job. Mapping the file instead was not faster in C.

### One processor

`taskset -c 1`, one thread, two clips per job.

| Job | Filter | `bbscale`, ms per frame | Same quality | Any quality |
|---|---|---|---|---|
| 4K to 1080p | bilinear | 4.69 | 1.64 | 1.64 |
| 4K to 1080p | lanczos | 6.46 | 1.56 | 1.56 |
| 1080p to 720p | bilinear | 1.81 | 1.34 | 1.34 |
| 1080p to 720p | lanczos | 2.42 | 1.88 | 1.33 |
| 1080p to 640x360 | bilinear | 1.29 | 1.18 | 1.18 |
| 1080p to 640x360 | lanczos | 1.75 | 2.10 | 1.26 |
| 720p to 1080p | bilinear | 1.89 | 1.42 | 1.42 |
| 720p to 1080p | lanczos | 2.60 | 1.31 | 1.29 |

### Into a pipe

This is how an encoder would receive the frames. Several processes cannot write one stream in order, so the opponent is the best single command. One clip per job; the reader throws everything away.

| Job | Bilinear | Lanczos |
|---|---|---|
| 4K to 1080p | 1.73 | 1.56 |
| 1080p to 720p | 1.19 | 1.29 |
| 720p to 1080p | 1.10 | 1.19 |

The pipe sets the pace: 1.2 GB through a pipe take 0.44 to 0.51 s with nothing else to do. With whole frames per write `bbscale` lost two of these jobs (0.78 and 0.82 times); pieces of 64 KB repaired that.

### Other formats

One clip, 1080p to 720p, four processors.

| Format | Filter | Same quality | Any quality |
|---|---|---|---|
| yuv422p10le | bilinear | none | 1.55 |
| yuv422p10le | lanczos | 2.18 | 1.33 |
| rgb24 | bilinear | 1.61 | 1.61 |
| rgb24 | lanczos | 4.24 | 1.59 |
| gray | bilinear | 2.00 | 2.00 |
| gray | lanczos | 3.02 | 1.87 |

### Memory

4K to 1080p, Lanczos, GNU time: `bbscale` 4.5 MB from file to file and 62 MB into a pipe; ffmpeg 126 to 283 MB per process.

## Quality

PSNR and SSIM against `libs/scale/bench/exact.py`: the filters as matrices in double precision, written from the formulas alone. Nothing is rounded there, so even the best possible 8 bit picture has only about 58.9 dB, and a 10 bit one 71.0. Three frames per clip, all planes. Medians over the clips, in dB:

| Format | Job | Filter | `bbscale` | `zscale` | `scale` with accurate_rnd | Best possible |
|---|---|---|---|---|---|---|
| yuv420p | 4K to 1080p | bilinear | 58.92 | 58.92 | 58.92 | 58.92 |
| yuv420p | 4K to 1080p | bicubic | 58.91 | 58.91 | 58.92 | 58.92 |
| yuv420p | 4K to 1080p | lanczos | 58.91 | 58.89 | 58.92 | 58.92 |
| yuv420p | 1080p to 720p | bilinear | 58.99 | 58.99 | 58.96 | 58.99 |
| yuv420p | 1080p to 720p | bicubic | 58.99 | 58.95 | 58.99 | 59.00 |
| yuv420p | 1080p to 720p | lanczos | 58.98 | 58.89 | 58.99 | 58.99 |
| yuv420p | 1080p to 640x360 | bilinear | 58.96 | 58.97 | 58.97 | 58.97 |
| yuv420p | 1080p to 640x360 | bicubic | 58.96 | 58.70 | 58.97 | 58.97 |
| yuv420p | 1080p to 640x360 | lanczos | 58.94 | 58.12 | 58.96 | 58.96 |
| yuv420p | 720p to 1080p | bilinear | 58.87 | 58.87 | 58.61 | 58.87 |
| yuv420p | 720p to 1080p | bicubic | 58.99 | 58.99 | 58.65 | 59.00 |
| yuv420p | 720p to 1080p | lanczos | 58.95 | 58.92 | 58.59 | 58.96 |
| yuv422p10le | 4K to 1080p | bilinear | 70.97 | 67.99 | 70.97 | 70.97 |
| yuv422p10le | 4K to 1080p | bicubic | 70.98 | 69.33 | 70.98 | 70.99 |
| yuv422p10le | 4K to 1080p | lanczos | 70.99 | 68.86 | 70.97 | 70.99 |
| yuv422p10le | 1080p to 720p | bilinear | 71.05 | 69.53 | 70.53 | 71.05 |
| yuv422p10le | 1080p to 720p | bicubic | 71.05 | 68.66 | 70.97 | 71.05 |
| yuv422p10le | 1080p to 720p | lanczos | 71.04 | 67.84 | 71.01 | 71.04 |
| yuv422p10le | 1080p to 640x360 | bilinear | 71.03 | 70.06 | 71.02 | 71.03 |
| yuv422p10le | 1080p to 640x360 | bicubic | 71.03 | 67.48 | 71.01 | 71.03 |
| yuv422p10le | 1080p to 640x360 | lanczos | 71.02 | 64.09 | 71.00 | 71.02 |
| yuv422p10le | 720p to 1080p | bilinear | 71.44 | 68.76 | 67.53 | 71.44 |
| yuv422p10le | 720p to 1080p | bicubic | 70.99 | 68.32 | 66.83 | 71.00 |
| yuv422p10le | 720p to 1080p | lanczos | 70.99 | 67.64 | 66.64 | 70.99 |
| rgb24 | 4K to 1080p | bilinear | 58.92 | 58.92 | 58.91 | 58.92 |
| rgb24 | 4K to 1080p | bicubic | 58.91 | 58.88 | 58.90 | 58.92 |
| rgb24 | 4K to 1080p | lanczos | 58.91 | 58.79 | 58.90 | 58.92 |
| rgb24 | 1080p to 720p | bilinear | 58.95 | 58.95 | 58.84 | 58.95 |
| rgb24 | 1080p to 720p | bicubic | 58.95 | 58.76 | 58.92 | 58.96 |
| rgb24 | 1080p to 720p | lanczos | 58.95 | 58.31 | 58.92 | 58.96 |
| rgb24 | 1080p to 640x360 | bilinear | 58.94 | 58.94 | 58.91 | 58.94 |
| rgb24 | 1080p to 640x360 | bicubic | 58.93 | 58.29 | 58.91 | 58.94 |
| rgb24 | 1080p to 640x360 | lanczos | 58.92 | 56.85 | 58.91 | 58.94 |
| rgb24 | 720p to 1080p | bilinear | 58.88 | 58.88 | 57.97 | 58.88 |
| rgb24 | 720p to 1080p | bicubic | 59.01 | 58.48 | 57.83 | 59.01 |
| rgb24 | 720p to 1080p | lanczos | 59.01 | 57.56 | 57.77 | 59.02 |

Gray gives about the numbers of the first plane of yuv420p.

- The worst case against `zscale` is 0.023 dB (Big Buck Bunny, 4K to 1080p, Lanczos, 61.72 against 61.74).
- SSIM differs by less than 0.000003 to the worse side and up to 0.000034 to the better one.
- All 123 cases are in `libs/scale/results/quality.txt`.

## How it works

- **Weights.** For each output sample the filter is read at the distances to its neighbours. If the picture gets smaller, the filter is widened by the ratio. The weights are divided by their sum and rounded to 1/32768; each rounding error is handed on to the next weight, so even areas stay exactly even. Beyond the edge the last sample repeats.
- **Filters.** Bilinear; bicubic after Keys 1981 with a = -0.5; Lanczos with three lobes. `zscale` and `scale` were given the same parameters.
- **Places of chroma.** Halved chroma sits on the left luma sample (H.264), in the middle (JPEG), or on the upper left one. The ratio is that of the whole picture, also for odd sizes.
- **First across, then down.** Three ways across give the same sums. Simple ratios such as 2:1, 3:1 and 3:2 deal the row out to streams, so that a whole vector has the same weights. Enlarging picks samples by table. Everything else adds up products per output sample.
- **Numbers in between have 16 bits,** scaled to the full range. Up to 40 taps of 8 bit samples, each product keeps its upper half, and the average of what is dropped is put back. Deeper samples and more taps use sums of 32 bits. Every function without overflow checks says in the code why its values are bounded.
- **Threads.** From file to file each thread takes the next frame, or a band of a frame if there are few, and reads and writes it at its own place in small pieces. Into or out of a pipe each thread holds one whole frame and they write in turn.

### For other packages

No function here starts threads of its own, except `Task.run`.

```blood
let s = scale.Scaler.new(.Yuv420p, (3840, 2160), (1920, 1080), .Lanczos, .Left)?   // read only, shared by all threads
let desk = s.desk()                                                               // one per thread
s.picture(src, mut dst, mut desk)?                                                // one whole picture

let k = s.kind(plane)
s.plans[k].band(plane_bytes, step, first_row, end_row, mut out, out_step, mut desk.works[k])?   // a band of output rows
```

`Plan.needs` tells which input rows a band needs. `Plan.more` does the same as `band` for a picture that arrives in pieces from top to bottom.

## Use

```
bbscale --size WxH [options] IN.y4m -o OUT.y4m
bbscale --in-size WxH --size WxH [--format KIND] [options] IN.raw -o OUT.raw
```

`-` is standard input or output. Options: `--filter lanczos|bicubic|bilinear` (default Lanczos), `--chroma left|centre|topleft`, `--threads N`, `--stats`. A width or height of -2 keeps the shape with an even number. Formats: `yuv420p`, `yuv422p10le`, `rgb24`, `gray`, and also `yuv422p`, `yuv444p`, `yuv420p10le`, `yuv444p10le`, `gray10le`.

For Y4M the places of chroma come from the header: `C420mpeg2` and 4:2:2 are left, `C420paldv` is upper left, `C420jpeg` and plain `C420` are centre. ffmpeg writes `C420mpeg2` for H.264, but `C420jpeg` whenever it does not know; then `--chroma left` is needed. The aspect of a pixel is changed so that the shape on the screen stays.

## What is refused

Always with a message and exit code 1. A file gets its name only when it is complete.

- Sides of 0 or above 65535, pictures above 512 MB, more than 4096 taps (about 680 times smaller with Lanczos), and work that needs more than 1.5 GB.
- Input that ends in the middle of a frame, and input without a frame. Into a pipe, the whole frames before that are still written.
- Interlaced Y4M, Y4M frames with fields of their own, other colour formats, headers and frame lines above 1024 bytes.
- `-2` for both sides, Y4M given as raw frames, and raw frames without `--in-size`.

10 bit samples above 1023 count as 1023.

## Tests

- `blood test --release libs/scale`: every format, filter and way against a second implementation in f64; 400 random small sizes; even areas; same size; bands and pieces against the whole; headers; small frames through a pipe.
- `libs/scale/fuzz`: random sizes, formats, bands, wrong steps and damaged headers in the process, also with the address checker (`--asan`).
- `libs/scale/bench/hostile.py`: the program with cut off, damaged and senseless input through files, pipes and standard input, each case with two numbers of threads whose bytes must be equal.
- `libs/scale/bench/same.py`: the jobs of the tables with 1, 2, 3 and 4 threads, from a file and through a pipe.

**Same bytes:** 123 jobs of the tables, 6 runs each, no difference.

**Hostile input,** 60 minutes with two to four processes at once, on the final program (`libs/scale/results/hostile.txt`):

- The program: 572,322 runs, 270,986 scaled and 301,336 refused with a message. No crash and no other bytes with another number of threads. The slowest run took 1.88 s, the largest 1,542 MB.
- The functions, for 46 minutes beside it, 37 of them with the address checker: 1,914,444 pictures scaled whole and in bands with equal bytes, 48,825,460 headers. No trap and no fault.
- One process in another round ended because the test script ran out of memory: thousands of tiny frames were rightly made into large ones. The script was repaired and that round repeated.

**The bug that was found:** with frames smaller than 1 KB through a pipe, the bytes read ahead for the header held several frames, and good input was refused. It is repaired and has a test.

## Exact commands

```
blood build --release scale.main -o bbscale
blood build --release scale.fuzz.main -o fuzz && ./fuzz SEED SECONDS

cd libs/scale/bench
python3 media.py SOURCES CLIPS                 # fetches and makes three frames of every clip
python3 quality.py bbscale CLIPS quality.json
python3 opponent.py bbscale RAW opponent.json 3 park_joy_4k yuv420p 1920x1080 lanczos
python3 speed.py bbscale RAW speed.json four park_joy_4k yuv420p 1920x1080
python3 report.py ../results
python3 hostile.py bbscale SEED MINUTES
```

RAW holds the clips with all their frames: `make()` in `media.py` with the number of frames in `CLIPS`. Swap was off while timing. The commands that were timed are in `speed.json`; for example

```
ffmpeg -v error -nostdin -y -filter_threads 1 -f rawvideo -pix_fmt yuv420p -s 3840x2160 -skip_initial_bytes N -i IN \
  -frames:v 24 -vf zscale=1920:1080:filter=lanczos:cin=left:c=left -pix_fmt yuv420p -f rawvideo pipe:1
```

four times at once, each with its standard output at the right place of the same file.

## Test material

| Clips | Source | Terms as stated there |
|---|---|---|
| park_joy, crowd_run, ducks_take_off, old_town_cross, in_to_tree, parkrun, shields, mobcal, tractor, pedestrian_area | <https://media.xiph.org/video/derf/> | "believed to be freely redistributable" |
| Big Buck Bunny, from 200 s on | Blender Foundation, <https://www.bigbuckbunny.org> | CC BY 3.0 |
| screen | made with ffmpeg in `media.py` | own |

48 or 100 frames were fetched and repeated to 96 frames of 4K, 300 of 1080p or 400 of 720p. park_joy, parkrun and screen were used while the code was written. No media is in the repository.

## Filter references

The interpolation formulas follow R. Keys, “Cubic convolution interpolation for digital image processing”, IEEE Transactions on ASSP 29 (1981), and the windowed sinc definition. The comparison uses FFmpeg and zimg as external programs.

## Faults and gaps in Blood 0.0.25

No wrong result and no crash was traced to Blood. Three things cost time:

- Chains of shuffles, such as turning a block of 16 by 16 samples, are merged by the compiler into slow code (about 400 cycles per block). The scaler avoids them.
- The rounding multiply of AVX2 (`vpmulhrsw`) could not be reached from plain code; the one that drops the lower half (`vpmulhw`) can. `std.simd` offers neither.
- Threads that waited at a `std.sync.Mutex` around large writes made the whole job up to 14 % slower than letting them into the kernel at once. In C the same change made it faster. This was not looked into further.

## Not known

- Other processors: only one AMD machine was used. Intel, ARM and machines with more cores were not measured.
- Real pipelines with an encoder behind the pipe; that is step 24.
- Whether the lead holds for long files. The figure of 1.5 is calculated.
- How the pictures look to people. The comparison is with an exact filter, not with taste.
- Writing to a disk. All files were in memory.
