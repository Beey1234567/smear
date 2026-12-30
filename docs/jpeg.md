# JPEG pictures in Blood: `bbjpeg`

28 December 2026. Blood v0.0.25, libjpeg-turbo 3.2.2 (its own package), ffmpeg 6.1.1 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 8 GB.

## Answer

1. `libs/jpeg/` writes baseline JPEG files from raw pictures and reads baseline and progressive ones, in plain Blood, on all cores.
2. **Writing 1080p frames is 2.02 times as fast as libjpeg-turbo** (median over eight clips, 1.93 to 2.15). The mark was 2.
3. **That is just at the mark, not above it.** Over the five clips with exactly 1080 lines the median is 1.96, and on one core it is 1.94.
4. The opponent there is a program written for this test around the library. Against ffmpeg's fastest command it is 4.8 times as fast.
5. The files are 1 to 11 % smaller at the same SSIM.
6. **Reading 500 photographs is 1.64 times as fast as four `djpeg` processes** and 1.35 times as fast as a threaded program around the library. The mark was 1.2. For the 1080p half alone the second number is only 1.08.
7. Decoded samples are at most one step away from libjpeg-turbo's accurate transform, in 1,056 files: 672 photographs and 384 generated ones.
8. The same bytes come out for 1, 2 and 4 threads. It takes 13 MB to write 1080p and 29 MB to read photographs of 12 megapixels.
9. An hour of damaged input: 31.4 million inputs, no crash, no hang, no difference between whole and divided pictures, at most 55 MB.
10. Refused by name: CMYK as pixels, arithmetic coding, 12 bit, lossless and hierarchical JPEG.

## Against the numbers fixed before the work

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Decoded samples against libjpeg-turbo with its accurate transform, 500 files | at most 1 step | a wrong picture | at most 1 step in 1,056 files | pass |
| Files written: libjpeg-turbo and ffmpeg read all without a message | all | any left wrong | libjpeg-turbo: all 4,800. ffmpeg: all 2,820 frames of the clips; for 1,326 of 1,980 tiny test pictures it says "EOI missing" although the marker is there | pass, with the remark below |
| Raw 1080p frames to JPEG, 4 cores, median, equal SSIM, at most 5 % larger | 2 times faster | below 1.2 | 2.02; files smaller | pass, just |
| 500 photographs of 12 megapixels and 1080p, 4 cores, against the fastest, four `djpeg` included | 1.2 times faster | below 0.8 | 1.35 against the fastest, 1.64 against `djpeg` | pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal | pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 31.4 million inputs: none; slowest 0.16 s, at most 55 MB. Files made to be large: at most 2.8 s and 772 MB | pass |

**ffmpeg's "EOI missing".** The message comes for small, very compressible pictures. It says nothing about these files: the same gray pixels, written by libjpeg-turbo itself, got it in 40 of 72 cases, and the files of `bbjpeg` in 41 of 72. The end marker is there in all of them (`libs/jpeg/bench/end_marker.py`). Why ffmpeg says so was not looked into.

## Use

```
bbjpeg encode --size 1920x1080 --format yuv420p [--quality 85] frames.yuv -o out/%05d.jpg
ffmpeg -i film.mp4 -pix_fmt yuv420p -f rawvideo - | bbjpeg encode --size 1920x1080 --format yuv420p - -o out/%05d.jpg
bbjpeg encode --size 6000x4000 --format rgb24 --subsampling 444 picture.rgb -o picture.jpg
bbjpeg decode *.jpg -o folder
bbjpeg decode --format planes picture.jpg -o samples.yuv
bbjpeg info picture.jpg
```

- **Raw formats:** `rgb24`, `yuv420p`, `yuv422p`, `yuv444p`, `gray`. Pictures follow one another in a file or come from the standard input.
- **Planes are written as they are.** JPEG means the full range from 0 to 255 and the matrix of BT.601. Most videos have the range 16 to 235 and BT.709, so their frames look a little pale and off in colour, as with ffmpeg's `yuvj420p`. Nothing is converted here.
- **`--quality`** means about what it means to libjpeg: the same number gives the same SSIM or a little more.
- **`--restart ROWS`** sets a restart interval. Pictures from 4 million pixels on get one for each row of units, so that several cores can write and read one picture. That costs about 1 KB for 12 megapixels.
- **`info`** prints size, kind, subsampling, restart interval and the orientation from the Exif data. Pictures are never turned; the orientation is only reported.
- `--threads` limits the workers. The exit status is 0, 1 for a file that is refused or damaged or a file error, and 2 for wrong use. Files get the ending `.part` until they are complete.

**From other packages.** Nothing here needs the command line. The writer for one core, for example for `libs/thumbs/` or `libs/frames/`:

```blood
let o = jpeg.Options { shape: jpeg.Shape { w, h, format: .Rgb24 }, quality: 85 }
o.check()?
let maker = jpeg.Maker.new(o)      // one for each worker; its buffers are used again
let file = maker.make(pixels)      // good until the next call
```

| Function | For |
|---|---|
| `Maker.make_from` | a picture that is still in a file: a closure reads the rows |
| `encode_wide` | one large picture on several cores |
| `Picture.open`, `.rows`, `.plane` | reading, some rows at a time |
| `inspect` | the header only |

`libs/frames/` and `libs/thumbs/` were not changed.

## Speed

Medians of ten runs after one to warm up, with the range. The programs take turns, input and output are in memory (tmpfs), old output is removed before each run, and nothing else ran.

### Writing, 4 processors

| clip | bbjpeg | libjpeg-turbo | ratio | ffmpeg | ratio | processor time | memory |
|---|---|---|---|---|---|---|---|
| caminandes-b | 0.228 s (0.219 to 0.258) | 0.459 s (0.446 to 0.484) | 2.01 | 1.168 s (1.128 to 1.240) | 5.12 | 0.89, 1.73, 4.32 s | 13, 1072, 215 MB |
| bunny-b | 0.247 s (0.222 to 0.276) | 0.483 s (0.461 to 0.569) | 1.96 | 1.246 s (1.149 to 1.423) | 5.05 | 0.95, 1.83, 4.49 s | 13, 1072, 227 MB |
| screen | 0.185 s (0.174 to 0.202) | 0.359 s (0.344 to 0.392) | 1.93 | 0.882 s (0.845 to 1.005) | 4.75 | 0.73, 1.34, 3.19 s | 13, 894, 216 MB |
| sintel | 0.162 s (0.152 to 0.221) | 0.331 s (0.308 to 0.400) | 2.04 | 0.824 s (0.740 to 1.003) | 5.07 | 0.64, 1.23, 2.82 s | 13, 812, 177 MB |
| steel-b | 0.173 s (0.155 to 0.419) | 0.372 s (0.355 to 0.667) | 2.15 | 0.784 s (0.754 to 1.076) | 4.53 | 0.68, 1.38, 2.74 s | 13, 794, 165 MB |
| bunny | 0.234 s (0.199 to 0.265) | 0.474 s (0.434 to 0.530) | 2.03 | 1.048 s (0.956 to 1.088) | 4.48 | 0.91, 1.78, 3.77 s | 13, 1072, 208 MB |
| caminandes | 0.282 s (0.236 to 0.486) | 0.545 s (0.501 to 0.579) | 1.93 | 1.364 s (1.262 to 1.456) | 4.84 | 1.10, 2.02, 5.01 s | 14, 1071, 216 MB |
| steel | 0.196 s (0.161 to 0.246) | 0.405 s (0.363 to 0.516) | 2.07 | 0.911 s (0.831 to 1.386) | 4.64 | 0.76, 1.52, 3.20 s | 14, 794, 172 MB |
| median | | | **2.02** | | **4.80** | | |

| clip | files | bbjpeg | libjpeg-turbo | size | SSIM luma, all | SSIM of libjpeg-turbo | ffmpeg, size and SSIM |
|---|---|---|---|---|---|---|---|
| caminandes-b | 360 | 88.9 MB | 90.8 MB | -2.1 % | 0.99062, 0.98657 | 0.99023, 0.98639 | 108.7 MB, 0.99368, 0.99306 |
| bunny-b | 360 | 97.9 MB | 100.0 MB | -2.2 % | 0.99157, 0.98896 | 0.99126, 0.98875 | 110.0 MB, 0.99307, 0.99270 |
| screen | 300 | 70.2 MB | 79.1 MB | -11.2 % | 0.98952, 0.99161 | 0.98906, 0.99141 | 92.6 MB, 0.99680, 0.99714 |
| sintel | 360 | 39.8 MB | 41.0 MB | -3.0 % | 0.98607, 0.98838 | 0.98527, 0.98775 | 42.3 MB, 0.98773, 0.98997 |
| steel-b | 360 | 48.7 MB | 51.3 MB | -5.1 % | 0.98846, 0.98951 | 0.98837, 0.98947 | 49.5 MB, 0.98860, 0.99030 |
| bunny | 360 | 60.4 MB | 62.7 MB | -3.7 % | 0.99300, 0.99319 | 0.99286, 0.99312 | 61.0 MB, 0.99293, 0.99362 |
| caminandes | 360 | 89.9 MB | 91.0 MB | -1.3 % | 0.99146, 0.98522 | 0.99123, 0.98517 | 110.0 MB, 0.99351, 0.99230 |
| steel | 360 | 53.5 MB | 55.7 MB | -3.9 % | 0.99128, 0.99133 | 0.99113, 0.99125 | 54.1 MB, 0.99104, 0.99189 |

### Writing, 1 processor

| clip | bbjpeg | libjpeg-turbo | ratio | ffmpeg | ratio | processor time | memory |
|---|---|---|---|---|---|---|---|
| bunny-b | 0.924 s (0.867 to 0.943) | 1.793 s (1.750 to 1.851) | 1.94 | 4.179 s (4.085 to 4.351) | 4.52 | 0.92, 1.79, 4.18 s | 9, 1071, 87 MB |
| sintel | 0.583 s (0.567 to 0.609) | 1.128 s (1.117 to 1.154) | 1.94 | 2.284 s (2.247 to 2.341) | 3.92 | 0.58, 1.13, 2.28 s | 10, 812, 78 MB |
| median | | | **1.94** | | **4.22** | | |

| clip | files | bbjpeg | libjpeg-turbo | size | SSIM luma, all | SSIM of libjpeg-turbo | ffmpeg, size and SSIM |
|---|---|---|---|---|---|---|---|
| bunny-b | 360 | 97.9 MB | 100.0 MB | -2.2 % | 0.99157, 0.98896 | 0.99126, 0.98875 | 110.0 MB, 0.99307, 0.99270 |
| sintel | 360 | 39.8 MB | 41.0 MB | -3.0 % | 0.98607, 0.98838 | 0.98527, 0.98775 | 42.3 MB, 0.98773, 0.98997 |

### Reading, 4 processors, 250 photographs of each size

| photographs | program | time | against bbjpeg | processor time |
|---|---|---|---|---|
| 12 megapixels | bbjpeg | 4.242 s (4.062 to 4.545) | 1.00 | 15.76 s |
| 12 megapixels | djpeg | 6.956 s (6.764 to 7.159) | 1.64 | 25.72 s |
| 12 megapixels | libjpeg-turbo, threaded program | 5.900 s (5.720 to 6.080) | 1.39 | 21.77 s |
| 12 megapixels | ffmpeg | 20.746 s (20.210 to 21.229) | 4.89 | 74.46 s |
| 1080p | bbjpeg | 0.485 s (0.470 to 0.496) | 1.00 | 1.79 s |
| 1080p | djpeg | 0.819 s (0.801 to 0.839) | 1.69 | 3.02 s |
| 1080p | libjpeg-turbo, threaded program | 0.522 s (0.511 to 0.535) | 1.08 | 1.95 s |
| 1080p | ffmpeg | 5.564 s (5.375 to 5.731) | 11.47 | 19.27 s |
| all | bbjpeg | 4.736 s (4.544 to 5.032) | 1.00 | 17.54 s |
| all | djpeg | 7.773 s (7.600 to 7.985) | 1.64 | 28.74 s |
| all | libjpeg-turbo, threaded program | 6.418 s (6.231 to 6.604) | 1.35 | 23.72 s |
| all | ffmpeg | 26.264 s (25.799 to 26.819) | 5.55 | 93.60 s |

Processor time and memory are given for bbjpeg, libjpeg-turbo and ffmpeg in this order. The memory of the libjpeg-turbo program is mostly the mapped input, which other programs could use again. Reading 40 photographs of 12 megapixels took `bbjpeg` 29 MB.

Clips `-b`, `screen` and `sintel` were not used for tuning; their median is 2.01. The clips `steel` have 800 lines and `sintel` 818. `bbjpeg` ran with quality 85, but 82 for `screen` and 86 for `sintel`: the lowest whose SSIM, for luma and for everything, is not below that of libjpeg-turbo at 85 (`match.py`). `-q:v 2` of ffmpeg has mostly a higher SSIM; `-q:v 3` has a lower one and is about as fast.

The virtual machine shares its host. Earlier, shorter runs of slower versions gave 1.5 to 2.04. The run before this one was cut off after three clips, with 1.94, 1.97 and 1.76; after it the inner loop was made 3.5 % faster and the quality was matched for each clip. The run shown was the first one after that and was not repeated.

### Smaller comparisons

| Job | Program | Time | Against bbjpeg |
|---|---|---|---|
| 120 RGB frames of 1080p, 4:2:0 | bbjpeg | 0.122 s (0.112 to 0.131) | 1.00 |
| 120 RGB frames of 1080p, 4:2:0 | libjpeg-turbo | 0.199 s (0.195 to 0.207) | 1.64 |
| 120 RGB frames of 1080p, 4:4:4 | bbjpeg | 0.178 s (0.173 to 0.190) | 1.00 |
| 120 RGB frames of 1080p, 4:4:4 | libjpeg-turbo | 0.309 s (0.302 to 0.321) | 1.74 |
| one RGB picture of 24 megapixels to JPEG | bbjpeg | 0.031 s (0.025 to 0.038) | 1.00 |
| one RGB picture of 24 megapixels to JPEG | libjpeg-turbo, one thread | 0.066 s (0.061 to 0.074) | 2.12 |
| that JPEG, with restart markers, to PPM | bbjpeg | 0.036 s (0.029 to 0.046) | 1.00 |
| that JPEG, with restart markers, to PPM | djpeg | 0.084 s (0.082 to 0.096) | 2.35 |
| 360 frames from an H.264 film to JPEG files | ffmpeg to bbjpeg | 1.276 s (1.226 to 1.358) | 1.00 |
| 360 frames from an H.264 film to JPEG files | ffmpeg alone | 1.609 s (1.569 to 1.736) | 1.26 |

- The picture of 24 megapixels is an enlarged video frame, so it is soft and codes quickly. A real photograph of 12 megapixels with restart markers took 43 ms against 148 ms for `djpeg` (one look, not ten runs).
- **With RGB input the gain is smaller**, 1.6 and 1.7 times. Twice the data has to come from memory, and the colour conversion takes a quarter of the time.
- In a whole job from an H.264 film, ffmpeg's decoding is most of the work, so only 1.26 times are left.

### The opponents

libjpeg-turbo has no command for raw YUV frames. `libs/jpeg/bench/turbo.c` calls the library directly, with the input mapped and one thread, handle and buffer for each core. That is faster than anything one can type. For reading, the same program writes rows in pieces of 256 KB, which was faster than whole pictures.

Tried for ffmpeg (`libs/jpeg/results/opponents.txt`, 120 frames, four runs): quality 1 to 3, both kinds of Huffman tables, 1, 4 and 8 threads, and four processes for a quarter each. Eight threads with the default tables are as good as any.

```
turbo encode W H yuv420p 85 420 4 0 frames.yuv out
ffmpeg -f rawvideo -pix_fmt yuvj420p -s WxH -i frames.yuv -c:v mjpeg -q:v 2 -qmin 1 -threads 8 -huffman default out/%05d.jpg
bbjpeg encode --size WxH --format yuv420p --quality 85 --threads 4 frames.yuv -o out/%05d.jpg

xargs -P 4 -n 2 djpeg -outfile
turbo decode 4 lines 0 out *.jpg
bbjpeg decode --threads 4 *.jpg -o out
```

## Correctness

- **Samples** (`compare.py`, `planes.c`): 672 photographs and 384 files made with cjpeg, Pillow, ImageMagick and ffmpeg: quality 1 to 100, many kinds of subsampling, sizes from 1x1, restart intervals, progressive files with unusual scans, components in scans of their own, 16-bit quantizer tables. The largest difference is one step, in about 1 % of the samples. Four more files of kinds that are not supported were refused by name.
- **Pixels.** RGB was compared with `djpeg` on about 400 files: normally at most 3 steps apart, because one step of a colour difference becomes nearly two, 4 in a few files. A picture three pixels wide was up to 11 apart, which was not looked into. Progressive files that lack scans differ more: libjpeg smooths them, `bbjpeg` shows what is there.
- **Dividing.** 120 photographs with restart markers gave the same pixels with 1, 3 and 4 threads.
- **Tests:** 16 in the package. They compare the transforms, the quantizer and the colours with the formulas of the standard, check the Huffman codes, write and read small pictures of all kinds, cut a file at every byte, and set every byte to other values.

## Damaged and hostile input

One hour with three processes (`libs/jpeg/results/hour/`):

| Seeds | Inputs | Read | Refused | Also read in parts | Written and read again | Slowest | Memory |
|---|---|---|---|---|---|---|---|
| 36 small files of all kinds | 15,066,617 | 1,198,052 | 11,985,170 | 439,357 | 1,883,395 | 0.12 s | 37 MB |
| the same, other numbers | 14,998,753 | 1,192,920 | 11,931,734 | 436,616 | 1,874,099 | 0.07 s | 37 MB |
| 6 photographs of 1080p | 1,301,042 | 124,351 | 1,014,824 | 34,250 | 161,867 | 0.16 s | 55 MB |

Every input depends only on its number. Seven of eight are damaged files, some made very large on purpose; every eighth is a random picture that is written and read again. Files with restart markers are also read in parts, which must give the same pixels or fail too. On the way this test found one fault in the writer, before the counted hour: codes for small pictures were made from counts that were then changed. It is repaired and has a test.

Small files that ask for much (`hostile.py`): the largest pictures, 400 scans, a million tables, a marker for every unit. The slowest took 2.8 s and the largest 772 MB. Limits:

| Limit | Value |
|---|---|
| Pixels of a picture that is read | 268 million |
| Coefficients of a progressive picture | 403 million, two bytes each |
| Scans | 400, and fewer for large pictures |
| Size of the file | at least one bit for each block |

Pictures that need more than 128 MB are read one at a time. A file that is cut off or damaged gives an error and no picture, where `djpeg` warns and shows what it has. A progressive file that ends exactly between two scans is read without a message. JPEG has no checksums, so damage that still follows the rules gives wrong pixels and nobody can tell.

## How it works

**Writing.**

1. *Transform.* Two blocks at a time in 16-bit numbers, by the method of Arai, Agui and Nakajima with five multiplications. Where a quantizer step is 1, a transform with 32-bit products takes over.
2. *Quantizer.* Steps are 14 % finer than the quality number usually means, and coefficients are pulled towards zero. Together this gives the SSIM of plain rounding in 3 to 5 % smaller files.
3. *Huffman tables made for the picture.* Small pictures are counted as a whole. Of larger ones every 8th or 16th row of units is counted and kept; all other rows go straight from blocks to bits. That makes files 0.3 % larger than counting everything and saves about a tenth of the time.
4. *Bits.* Four coefficients at a time, however few there are, so that most blocks take the same path through the code.
5. *Reading rows of the input* in groups of four into a small buffer was 5 to 8 % faster than mapping the file.

**Reading.**

1. The data is copied without its stuffed zero bytes to a window, so the bit reader needs no special cases.
2. One look into a table with 10 bits gives one or two coefficients.
3. The quantizer steps are multiplied in by the vector code of the transform. Luma blocks are paired with luma and colour with colour, because two quiet blocks together take a shortcut.
4. Rows are painted and written 256 KB at a time. Only progressive files and those with components in several scans are kept in memory.

**Several cores.** Each picture is the work of one core. If there are fewer pictures than threads, large ones are divided at their restart markers.

**What did not help:** touching mapped memory ahead of the transform; storing values and places together; keeping the bit buffer in local variables; `--opt 3` and link-time optimization (0 to 1 %). A build for this very processor gave 4 %.

## What is refused

| Form | |
|---|---|
| CMYK and YCCK | as pixels: their look depends on a colour profile. `--format planes` gives the samples. |
| Arithmetic coding, 12 bit, lossless, hierarchical, JPEG-LS | by name |
| A height that comes after the picture (DNL marker) | by name |

Colour profiles are not looked at.

## Not known

- More than 4 processors, other processors and ARM. Builds for Intel and AMD need AVX2.
- How a single photograph without restart markers could use several cores. Most cameras write none.
- Whether SSIM agrees with the eye here. No one looked at the files side by side.

## Blood

No wrong result of compiled code was seen. Three things cost much time:

- **`@inline(always)` does not always inline.** A program above a certain size is compiled in several parts, and functions reach from one into another only within limits of depth and size. Which functions share a part changes when unrelated code is added: the transform became twice as slow when the command line was written. Hot loops here are therefore single functions with at most one small helper, in files of their own.
- **Lists of vector elements** (`from_array` of single lanes) compile to one good instruction alone, but three such steps in a row were merged into five times as many. Byte shuffles (`swizzle`) stay as they are written.
- There are no operations for the upper half of a 16-bit product or for narrowing with limits. The compiler finds the instructions if they are written out in one certain way, and not in others that look the same.

## Test material

| Material | Terms |
|---|---|
| *Big Buck Bunny*, *Tears of Steel*, *Sintel* (Blender Foundation) | Creative Commons Attribution 3.0 |
| *Caminandes: Gran Dillama* (Blender Studio) | Creative Commons Attribution 4.0, by the [terms of Blender Studio](https://studio.blender.org/terms-and-conditions/) |
| 567 photographs from [NASA's library](https://images.nasa.gov) | [NASA's guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/): generally not under copyright in the United States |
| 105 pictures that cameras put into raw files, from [raw.pixls.us](https://raw.pixls.us) | CC0 1.0 |
| Screen recording, generated files | made here |

NASA's library also has pictures of others. Only those were used whose embedded copyright is empty, NASA's or CC0, and whose description credits NASA or names nobody else; 104 were left out for that reason, and 10 raw files with other or unknown terms. No media is in the repository except a piece of 20x18 pixels of a NASA photograph in the tests. `libs/jpeg/results/photographs.tsv` lists the addresses, `clips-sha256.txt` the checksums.

Written from ITU-T T.81 and T.871, RFC 2435 and the paper named above. No source of libjpeg, libjpeg-turbo, mozjpeg, stb or FFmpeg was read; the comparison programs use the public headers. Parts of Blood's compiler (MIT) were read to understand its inlining. Blood has a JPEG coder in its package `image`; only the list of its functions was seen, and it was not used.

## Repeating it

```
blood build jpeg.cli.main --release -o bbjpeg
blood test --release libs/jpeg

cc -O3 -march=x86-64-v3 libs/jpeg/bench/turbo.c -ILJT/include -LLJT/lib64 -l:libturbojpeg.a -lpthread -lm -o turbo
cc -O2 libs/jpeg/bench/planes.c -ILJT/include -LLJT/lib64 -l:libjpeg.a -o planes
python3 libs/jpeg/bench/make_files.py made PICTURE.ppm ...
python3 -I libs/jpeg/bench/compare.py ./bbjpeg ./planes WORK out.txt made photographs
python3 -I libs/jpeg/bench/read_back.py ./bbjpeg ./turbo djpeg WORK small:0/1 clip.yuv:1920x1080
python3 -I libs/jpeg/bench/match.py ./bbjpeg ./turbo WORK 85 clip.yuv:1920x1080
python3 -I libs/jpeg/bench/encode_speed.py ./bbjpeg ./turbo encode.json WORK 10 4 clip.yuv:1920x1080:85:85:2
python3 -I libs/jpeg/bench/decode_speed.py ./bbjpeg ./turbo djpeg decode.json WORK 10 4 DIR_12MP DIR_1080P
python3 -I libs/jpeg/bench/hostile.py ./bbjpeg WORK
blood build jpeg.fuzz.main --release -o fuzz && ./fuzz SEEDS_DIR FIRST COUNT SECONDS
```

`LJT` is the unpacked package of libjpeg-turbo; WORK is a folder in memory. The clips are raw frames cut with `ffmpeg -ss SECONDS -i FILM -frames:v 360 -pix_fmt yuv420p -f rawvideo`: bunny 200, bunny-b 420, steel 150, steel-b 400, sintel 100, caminandes 60, caminandes-b 110; `screen` comes from `libs/frames/bench/media.sh`. Raw results are in `libs/jpeg/results/`.
