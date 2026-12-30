# AV1 decoder in Blood: `bbav1`

28 December 2026. Blood v0.0.25, dav1d 1.4.1, libaom 3.8.2, ffmpeg 6.1.1 with that dav1d (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

`libs/av1/` decodes AV1 video of the main profile, 8 and 10 bits, from MP4, IVF and OBU files to raw 4:2:0 pictures, in plain Blood and without ffmpeg. It is written from the AV1 Bitstream & Decoding Process Specification.

1. **It decodes correctly.** All 203 files made with libaom and SVT-AV1 and all 13 longer clips are equal to the pictures of libaom or dav1d, bit for bit.
2. An earlier decoder matched all 244 public libaom test streams. We did not repeat those tests after the final changes.
3. **4 processors, against ffmpeg with dav1d:** 1.22 times its time at 1080p (median of 9 clips; 1.10 to 1.76) and 1.36 times at 4K (3 clips; 0.94 to 1.53). The goal was 1.5, the stop line 4.
4. **One core, against `dav1d --threads 1`:** 1.65 times its time at 1080p (median of 9; 1.49 to 2.04). The gate was 5.
5. As expected, dav1d stays faster. It wins on every 1080p clip and on two of the three 4K clips; the third is a tie. Harder clips from Netflix gave 1.5 to 1.9 before they had to be left out, so the medians flatter a little. Two clips are above 1.5 themselves: `hd-sintel-b` with 1.76 and `uhd-bunny-b` with 1.53. Against libaom's own decoder on one core `bbav1` takes 0.83 times its time (median; 0.62 to 1.02).
6. Memory: less than ffmpeg on every clip, 65 to 151 MB at 1080p against 128 to 212 MB, and 281 to 468 MB at 4K against 462 to 999 MB. dav1d alone needs still less.
7. The output is the same for 1, 2, 4 and 8 threads.
8. Damaged streams: 393,321 inputs in an hour found no crash, no hang and no difference between one and four threads. A first run of 20 minutes had found one fault, see below.
9. All tools of the main profile are there, film grain, scaling and intra block copy among them. Refused by name: 4:4:4, 4:2:2, 12 bits, lists of tiles, pictures above level 6.2.
10. If only speed counts, use ffmpeg with dav1d. The use of this decoder is that other tools here can read AV1 without ffmpeg, in a language that checks every access to memory.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| libaom's test vectors of the supported forms | every picture equal | any wrong picture | 244 equal (178 with 8 bits, 66 with 10), 0 wrong, none refused, **with the version before the vector code**; not repeated since | pass then, **open now** |
| 60 own files from SVT-AV1 and libaom | every picture equal | any wrong picture | 203 files, all equal | pass |
| One core against dav1d with one thread, 1080p, median (the gate) | reported | above 5 times its time | 1.65 (1.49 to 2.04) | gate passed |
| 1080p, 4 processors, whole program, against ffmpeg with dav1d | at most 1.5 times its time | above 4 | 1.22 (1.10 to 1.76) | pass |
| 4K, the same | at most 1.5 | above 4 | 1.36 (0.94 to 1.53) | pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal after repair | equal on all 203 files and 13 clips | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | none; slowest input 0.50 s, at most 108 MB; largest valid pictures 2 GB | pass |

## Use

```
bbav1 decode FILE [--frames N] [--threads N] -o OUT
```

`FILE` is an MP4, an IVF file, or a plain stream of units, either with sizes in the units (section 5 of the specification) or around them (Annex B). `OUT` gets the pictures as planar 4:2:0 in the order in which they are shown; `-` is the standard output. With 10 bits a sample takes two bytes, the lower one first. Video without colour gets grey chroma planes. `--threads` says how many threads decode; without it there are twice as many as processors, and with 1 everything happens in one thread. The exit status is 0, 1 for a video that is refused or damaged or a file error, and 2 for wrong use.

A movie's edit list is followed: pictures that it hides are not written. ffmpeg with dav1d writes them in some cases; the clips for timing have none.

**From other packages.** `av1.Video.next` gives one picture after the other. The caller starts the threads, or none:

```blood
let crew = av1.Crew.new(processors)
let v = av1.Video.new(move units, av1.Options { threads: 8 })     // units from av1.Units.open
scope {
    // fork { crew.work(data) }, eight times
    while v.next(crew, data)? is .Some(f) {
        // f.width, f.height, f.depth, f.grey, f.time, f.write(mut out)
        crew.give_back(move f)
    }
    crew.stop()
}
```

`libs/av1/cli/main.blood` has it in full. WebM is not read yet; a caller that takes the packets from `libs/mkv/` would need another form in `libs/av1/units.blood`.

## Speed

Medians of ten runs after one to warm up, with the range. The programs take turns and nothing else ran. The file and the program are in memory, the pictures go to a new file in memory, and the old one is removed first. The host took 0.1 % of the processor time for others.

Clips named `a` were used while the decoder was made faster, and `hd-sintel-b` was looked at, too. The others were only measured. `hd` is 1920 pixels wide, `uhd` 3840; `10` stands for 10 bits and `grainy` for film grain.

1080p, 4 processors:

| Clip | bbav1 | ffmpeg `-threads 8` | Ratio | ffmpeg, default | dav1d alone, 4 threads | Processor time | Memory |
|---|---|---|---|---|---|---|---|
| `hd-bunny-a` | 1.053 s (0.958 to 1.251) | 0.814 s (0.713 to 0.916) | 1.29 | 0.821 s | 1.002 s | 3.10 s, 2.15 s | 97 MB, 171 MB |
| `hd-steel-a` | 0.579 s (0.553 to 0.758) | 0.526 s (0.466 to 0.675) | 1.10 | 0.502 s | 0.485 s | 1.89 s, 1.54 s | 65 MB, 135 MB |
| `hd-bunny-b` | 0.746 s (0.621 to 0.820) | 0.613 s (0.534 to 0.684) | 1.22 | 0.616 s | 0.640 s | 2.42 s, 1.60 s | 93 MB, 159 MB |
| `hd-sintel-b` | 1.909 s (1.757 to 2.011) | 1.085 s (0.949 to 1.158) | 1.76 | 1.070 s | 1.070 s | 5.59 s, 3.33 s | 92 MB, 137 MB |
| `hd-steel-b` | 1.251 s (1.136 to 1.344) | 0.917 s (0.831 to 0.996) | 1.36 | 0.967 s | 0.927 s | 4.11 s, 2.46 s | 76 MB, 132 MB |
| `hd-grainy-b` | 1.033 s (0.918 to 1.115) | 0.809 s (0.735 to 0.933) | 1.28 | 0.800 s | 0.790 s | 3.48 s, 2.11 s | 90 MB, 128 MB |
| `hd10-steel-b` | 0.994 s (0.921 to 1.167) | 0.830 s (0.752 to 0.923) | 1.20 | 0.792 s | 0.800 s | 3.26 s, 2.61 s | 110 MB, 208 MB |
| `hd10-sintel-b` | 1.329 s (1.216 to 1.460) | 1.105 s (1.005 to 1.263) | 1.20 | 1.220 s | 1.304 s | 4.49 s, 3.22 s | 115 MB, 210 MB |
| `hd10-grainy-b` | 1.897 s (1.705 to 2.137) | 1.608 s (1.367 to 1.835) | 1.18 | 1.708 s | 1.819 s | 6.33 s, 4.71 s | 151 MB, 212 MB |

4K, 4 processors:

| Clip | bbav1 | ffmpeg `-threads 8` | Ratio | ffmpeg, default | dav1d alone, 4 threads | Processor time | Memory |
|---|---|---|---|---|---|---|---|
| `uhd-bunny-a` | 2.059 s (1.831 to 2.263) | 1.513 s (1.385 to 1.647) | 1.36 | 1.603 s | 1.800 s | 6.50 s, 4.08 s | 281 MB, 462 MB |
| `uhd-bunny-b` | 1.556 s (1.310 to 1.741) | 1.019 s (0.943 to 1.221) | 1.53 | 0.999 s | 1.415 s | 4.68 s, 3.06 s | 281 MB, 556 MB |
| `uhd10-bunny-b` | 2.225 s (1.967 to 2.471) | 2.376 s (2.034 to 3.220) | 0.94 | 2.178 s | 2.746 s | 6.51 s, 6.02 s | 468 MB, 999 MB |

One thread. The last two columns are ffmpeg with dav1d and one thread, and libaom's own decoder:

| Clip | bbav1 | dav1d | Ratio | ffmpeg, processor time | aomdec | Memory |
|---|---|---|---|---|---|---|
| `hd-bunny-a` | 2.779 s (2.550 to 3.237) | 1.648 s (1.548 to 1.880) | 1.69 | 1.204 s, 1.73 s | 2.827 s | 42 MB, 33 MB |
| `hd-steel-a` | 1.935 s (1.767 to 2.046) | 1.170 s (1.083 to 1.403) | 1.65 | 0.968 s, 1.26 s | 2.311 s | 30 MB, 25 MB |
| `hd-bunny-b` | 2.003 s (1.842 to 2.272) | 1.239 s (1.191 to 1.353) | 1.62 | 0.990 s, 1.36 s | 2.470 s | 39 MB, 33 MB |
| `hd-sintel-b` | 4.468 s (4.058 to 5.223) | 2.510 s (2.262 to 2.930) | 1.78 | 2.216 s, 2.65 s | 4.832 s | 39 MB, 26 MB |
| `hd-steel-b` | 3.550 s (3.414 to 3.898) | 1.914 s (1.762 to 1.973) | 1.85 | 1.626 s, 2.06 s | 3.467 s | 33 MB, 25 MB |
| `hd-grainy-b` | 3.083 s (2.815 to 3.239) | 1.511 s (1.397 to 1.654) | 2.04 | 1.476 s, 1.69 s | 4.384 s | 36 MB, 27 MB |
| `hd10-steel-b` | 3.036 s (2.915 to 3.212) | 2.031 s (1.871 to 2.135) | 1.49 | 1.710 s, 2.12 s | 3.841 s | 56 MB, 45 MB |
| `hd10-sintel-b` | 4.667 s (4.065 to 5.206) | 3.041 s (2.803 to 3.300) | 1.53 | 2.350 s, 3.15 s | 5.625 s | 54 MB, 46 MB |
| `hd10-grainy-b` | 5.675 s (5.414 to 6.377) | 3.632 s (3.515 to 3.932) | 1.56 | 3.072 s, 3.86 s | 9.100 s | 63 MB, 50 MB |

**An earlier result that is not in the tables.** Six clips from Netflix's test films "Chimera" and "Sparks" were used as well. Chimera was the hardest material of all: the last quick measurements (3 runs, 4 processors) gave 1.65 for `hd10-grain-b`, 1.52 for `hd10-chimera-b` and 1.89 for `hd-chimera-b`. With such clips, with up to 9 Mbit/s and many small blocks, the ratio is worse than the medians above say.

### The opponent

The fastest command was looked for first, with three runs each, on 4 processors:

| Clip | `-threads 8` | default | `-threads 4` | `-max_frame_delay 1` | dav1d | dav1d, 4 threads | ffmpeg with libaom | aomdec, 4 threads |
|---|---|---|---|---|---|---|---|---|
| `hd-bunny-a` | 0.758 s | 0.884 s | 0.890 s | 1.455 s | 1.071 s | 1.078 s | 2.588 s | 2.620 s |
| `hd-steel-a` | 0.599 s | 0.550 s | 0.568 s | 0.694 s | 0.538 s | 0.499 s | 1.373 s | 1.479 s |
| `uhd-bunny-a` | 1.424 s | 1.512 s | 1.558 s | 2.683 s | 1.886 s | 1.695 s | 5.129 s | 5.106 s |

ffmpeg with 8 threads won on two of the three, so that is the opponent; its default and dav1d alone ran in the same rounds. Against the fastest of the three on each clip the medians are 1.25 at 1080p and 1.36 at 4K. libaom is two and a half to three and a half times slower than dav1d.

```
bbav1 decode IN.mp4 -o OUT
ffmpeg -v error -nostdin -c:v libdav1d -i IN.mp4 -map 0:v:0 -an -sn -dn -filter_threads 1 -fps_mode passthrough -f rawvideo -y OUT
bbav1 decode IN.mp4 --threads 1 -o OUT
dav1d -q -i IN.ivf --muxer yuv -o OUT --threads 1
ffmpeg -v error -nostdin -threads 1 -c:v libdav1d -i IN.mp4 ...
aomdec --rawvideo --threads=1 -o OUT IN.ivf
```

### Where the time goes

What limits the decoder on several processors is one chain. AV1 adapts its probabilities, and nearly every frame begins with those that an earlier frame ended with. So the entropy decoding of frame after frame is serial within a tile, and clips with many bits (`hd-sintel-b`) or many small blocks gain least from more processors. Decoding the tiles of one frame side by side is not done; it would help files that have tiles.

## Correctness

| Files | Number | Compared with | Result |
|---|---|---|---|
| `make_clips.py`: libaom, 60 forms | 60 | aomdec | equal |
| `make_clips.py`: SVT-AV1, 19 forms | 19 | aomdec | equal |
| `make_clips.py --more`: sizes from 1 x 2 to 226 x 226, quantizers 0 to 63 with 8 and 10 bits | 124 | aomdec | equal |
| Clips of 120 to 300 pictures, 1080p and 4K | 12 | dav1d | equal |
| `sd-steel-long`: 6,000 pictures of 640 pixels width, 10 bits | 1 | dav1d | equal |
| libaom's test streams `av1-1-b8-*` and `av1-1-b10-*`, earlier version | 244 | the public MD5 sums | equal |

The files of `make_clips.py` use: 64 and 128 superblocks, tiles in even and uneven sizes and in several groups, scaling (superres) with all kinds of factors, references of other sizes, switch frames, error resilient streams, still pictures, screen content with palettes and intra block copy, quantizer matrices, segments, changing quantizers and filter levels, lossless, film grain, video without colour, odd sizes, few references, frames without adapting probabilities, and Annex B.

**Tests.** 18 in the package. The vector code for intra prediction, motion, warps, masks, all filters and film grain is compared with the formulas of the specification written out one sample at a time, with random and with extreme samples, for 8 and 10 bits. The cosine transforms are compared with cosines. The symbol decoder is compared with a bit by bit version. Four tiny streams have to give what `aomdec` wrote, with 1, 2, 3 and 8 threads; they are cut off at every byte and changed in many bits.

## Test material

**Used.** Big Buck Bunny ("sunflower" version by Janus Bager Kristensen), Sintel and Tears of Steel from https://download.blender.org (`demo/movies/BBB`, `demo/movies/ToS`, `durian/movies`), by the Blender Foundation, Creative Commons Attribution 3.0: see [durian.blender.org/sharing](https://durian.blender.org/sharing/), [mango.blender.org/sharing](https://mango.blender.org/sharing/) and the comment in the files of Big Buck Bunny. All files and clips were encoded from these with `aomenc` 3.8.2, `SvtAv1EncApp` 1.7.0 and ffmpeg, or from pictures that ffmpeg draws. No media is in the repository; the four tiny streams in `libs/av1/stream_tests.blood`, 2.6 KB together, show ffmpeg's drawn test picture.

**Earlier tests and table sources**

- The early comparison used libaom test streams from `storage.googleapis.com/aom-test-data`.
- The Netflix clips came from [Chimera and Sparks](https://opencontent.netflix.com/). The accompanying files credit Netflix under CC BY-NC-ND 4.0.
- `libs/av1/tools/tables.py` generated `libs/av1/tables.blood` and `libs/av1/cdfs.blood` from the [AV1 specification](https://github.com/AOMediaCodec/av1-spec/tree/5e04f3f).

## Damaged streams

`libs/av1/fuzz` damages 60 small streams of `make_clips.py`: changed bits and bytes, lost and doubled parts, cut ends, pieces of other units, mostly in headers. One hour with three processes on 4 processors:

| Inputs | Damage reported | All pictures as before | Other pictures, no message | Pictures | Slowest input | Most memory |
|---|---|---|---|---|---|---|
| 393,321 | 311,057 | 7,929 | 74,335 | 2,081,384 | 502 ms | 108 MB |

- For three quarters of the inputs the check at the end of each tile was switched off (`Crew.lax`, only for tests), because otherwise nearly no damaged frame would get as far as the second pass. So the number of pictures without a message says nothing about normal use.
- Every second input was also decoded with four threads: always the same pictures and the same message.
- **What it found on the way.** First, a wrong block in the middle of a group of blocks led to a check of a place that did not exist, and the program stopped. That was on the first try. Then a run of 20 minutes and 142,000 inputs found a picture whose film grain for colour follows luma while luma itself has no grain: it took its strength from an earlier picture, so that the result depended on the threads. No file made by an encoder had shown that; the test for film grain does now. The hour above is with both repaired.

Streams made to waste memory or time (`libs/av1/tools/make_hostile.py`), all allowed by the syntax, first 100 pictures:

```
again, 1 threads: 15.23 s, 467712 KB 
again, 8 threads: 7.49 s, 2032168 KB 
again, 64 threads: 8.88 s, 3300088 KB 
headers, 1 threads: 0.06 s, 6776 KB 
headers, 8 threads: 0.06 s, 10592 KB 
headers, 64 threads: 0.06 s, 37676 KB 
show, 1 threads: 7.85 s, 242840 KB 
show, 8 threads: 2.93 s, 1119536 KB 
show, 64 threads: 2.84 s, 1118844 KB 
tiles, 1 threads: 3.59 s, 94360 KB 
tiles, 8 threads: 1.44 s, 358484 KB 
tiles, 64 threads: 1.78 s, 1040700 KB
```

`again` has the largest pictures of level 6.2 (16384 x 2176, 10 bits) in 366 bytes each. `show` shows one such picture with film grain again and again, by three bytes each time. `tiles` has pictures of 4096 x 4096 in 256 tiles, `headers` 200,000 sequence headers. No more frames are decoded at once than fit into about a gigabyte, but at least four; with the pictures that have to be kept and those with grain that came to 2 GB with 8 threads and 3 GB with 64.

- At the first damaged picture the output ends with a message and status 1. Pictures are not repaired. Which pictures come out before that does not depend on the threads.
- Not all damage can be seen. AV1 has no checksums, but the end of each tile's data has a fixed form, and `bbav1` checks it. That finds nearly all damage inside tiles.

## How it works

- **Plan first.** One thread reads only headers and settles what follows from them: which pictures a frame needs, which are kept, what is shown and when.
- **Two passes.** The first pass of a frame decodes symbols and writes down blocks, vectors and coefficients. The second makes samples of that. The next frame can begin as soon as the first pass of the one before is over.
- **First passes go first.** There are twice as many threads as processors, because many wait for each other. Only as many as processors minus one may work on second passes while a first pass runs, so that the chain of first passes never waits for a processor.
- **Bands.** The second pass works in a window of one row of superblocks, which stays in the cache, filters it at once, and hands over bands of 64 rows that nobody changes any more. Other threads that need a band get a share of it and read plain memory. The last reader gives the memory back.
- **Film grain** makes a second picture, band by band, right after the band without grain is done.
- **Vectors**, sixteen samples at a time, for prediction, transforms, all filters, film grain, and for the probabilities.
- **Hostile numbers.** Headers are read with limits for every value. Tiles are read without failing: behind the end come zeros, every loop has a limit, and a flag is looked at for each block. Hot functions calculate without overflow checks and each file says why its numbers are bounded; every access to memory is checked everywhere.

## What is refused

| Form | When |
|---|---|
| High profile (4:4:4), professional profile (4:2:2, 12 bits), undefined profiles, RGB | at the sequence header |
| Lists of tiles (large scale tile coding) | where they occur |
| Pictures above level 6.2: 35,651,584 samples, 16384 wide, 8704 high | at the frame header, before memory is taken |
| A frame that refers to a picture that is not there, for example when a stream begins in the middle | at the frame header |

Of a stream with layers the first operating point is decoded and the last picture of each temporal unit is shown.

## Not known

- **The final version with libaom's test streams.** If their use is allowed, this takes a minute: `python3 -I libs/av1/tools/compare.py bbav1 --quiet --threads 1,2,4 DIR/*`.
- **More than 4 processors.** None were available. The chain of first passes sets a limit.
- Other processors, ARM among them.
- Newer versions of dav1d and ffmpeg, and decoders in graphics cards, which would be faster than both.
- Files from hardware encoders and from YouTube itself: none were compared.

## Blood

Found in v0.0.25:

1. A vector's `store` into a slice that is made in the call is refused, with a message about ownership that does not fit. `let out = d.slice_mut(0, 64)` before the call and `v.store(mut out, at)` are accepted:

```blood
priv fn put(v: simd<i32, 8>, mut d: Vec<u8>, at: u64) {
    v.store(mut d.slice_mut(0, 64), at)     // unsupported ownership: a value that is kept (stored, returned or moved on) must be owned
}
```

2. A function with more than about 500 `let` one after the other is refused: "nesting exceeds maximum resolve depth". The generated 64 point transforms use an array because of it.

No wrong result of compiled code was seen.

Good to know: storing into a `Vec` element by element checks every time whether the vector is shared; a slice of it does not, and a slice of constant length also saves the checks of places. `mut xs[a..b]` is only allowed as an argument. An `@inline(always)` function that gets such a slice was still called and not inlined; an array of known size and an offset helped, which made the first pass 7 % faster.

## Repeating it

```
blood build --release av1.cli.main -o bbav1
blood test --release libs/av1
python3 -I libs/av1/tools/make_clips.py DIR FILM FILM2 && python3 -I libs/av1/tools/compare.py bbav1 --threads 1,2,4 DIR/*
python3 -I libs/av1/tools/make_clips.py DIR2 FILM FILM2 --more && python3 -I libs/av1/tools/compare.py bbav1 --threads 1,2,4 DIR2/*
python3 -I libs/av1/tools/bench.py bbav1 OUT.json CLIP.mp4... --cases "ffmpeg,bbav1"
python3 -I libs/av1/tools/make_hostile.py DIR3
blood build --release av1.fuzz.main -o fuzz && ./fuzz SEEDS_DIR FIRST COUNT SECONDS
```

FILM is `bbb_sunflower_1080p_30fps_normal.mp4` and FILM2 `tears_of_steel_1080p.mov`. How the clips for timing were encoded is in `libs/av1/results/clips.txt`. Raw results are in `libs/av1/results/`: the `.json` files of the speed runs with every single run, `equal.txt`, `hostile.txt` and `fuzz.txt`.
