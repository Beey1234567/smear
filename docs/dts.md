# DTS in Blood: `bbdts`

29 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04) and ffmpeg master of 28 December 2026 (N-131011, build of BtbN), 4 processors (AMD EPYC, virtual machine).

## Answer

1. **The core of DTS works and all fixed checks pass.** One hour of 5.1 at 1.5 Mbit/s becomes a WAV in 1.5 s, 7.6 times as fast as the fastest ffmpeg command. The mark was 3.
2. The sound differs from ffmpeg's by at most 0.092 steps of 16 bits in 150 files over all layouts and rates of ffmpeg's encoder (mark: 1 step).
3. **ffmpeg makes two mistakes with the LFE channel**, up to hundreds of steps, both still in the build of 28 December. `bbdts` does not follow it there. [Two faults in ffmpeg](#two-faults-in-ffmpeg) shows how to see them.
4. ETSI omits two tables needed to decode streams with prediction or vectors. We [recovered the values by decoding synthetic frames](#the-two-tables-that-are-missing) with the FFmpeg CLI.
5. XCH (6.1), XXCH (up to 7.1), X96 (twice the rate) and lossless streams without a core are decoded, **but only with `--extensions`**: no free stream with any of them was found, so they were only tried with streams of our own.
6. **DTS-HD Master Audio as it is on discs is not lossless here.** Its lossless part stands on top of the core, and the document does not say how the core must be rounded. For such files the core is decoded and the program says so.
7. All four ways of packing work, in raw files (also with filling, as on DTS CDs), Matroska and MP4. `--channels 2` mixes to stereo like `ffmpeg -ac 2`.
8. The result is the same for any number of threads. The hour needs 16 MB of memory, ffmpeg 32 to 50.
9. A full hour of damaged input, 6.1 million files, found no crash, no hang and no memory fault. Fuzzing and checking did find faults of our own on the way, listed [below](#faults-of-our-own-that-the-checks-found).

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| Core: difference to ffmpeg as floating point samples, at least 60 files over all layouts, rates and bit rates | at most 1 step of 16 bits | more than 4 steps | 150 files of ffmpeg's encoder: at most 0.092. 1,000 streams of our own that use what this encoder never does: main channels at most 0.41: pass. The LFE channel is equal except where ffmpeg is wrong |
| Lossless extension, if a free stream is found | every sample equal | any difference | **no free stream was found.** 388 streams of our own, without a core: every sample equal to the source |
| Decode an hour of 5.1 on 4 cores against the fastest ffmpeg command, whole program | 3 times faster | below 1.5 | 7.6 times: pass |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal in all files and streams: pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | 5.9 million inputs in memory, a part of them in a build with address checks, and 209,000 runs of the tool: no crash, no memory fault, the longest input took 0.23 s, the tool needed at most 13 MB. Files made by hand to upset it, up to 100 MB: at most 1.47 s and 7.9 MB: pass |

## Commands

```
bbdts decode IN.dts|IN.mkv|IN.mp4 [--channels 2] -o OUT.wav
      --format s16|s24|f32     # s16 without the option
      --extensions             # also XCH, XXCH, X96 and lossless streams without a core
      --threads N              # the result does not depend on it
```

`decode` takes raw streams in all four ways of packing, and the first DTS track of a Matroska, MP4 or MOV file. What stands between the frames of a raw stream is passed over, so WAV files with DTS inside work, too. The channels keep their places: the WAV file names the loudspeakers. It prints one line of JSON: what was found and decoded, which extensions there are, why something was left out, and how many frames were damaged. A damaged frame becomes silence of the same length. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

## Speed

Median of 10 runs after a warm-up, all commands in turn, input and output in memory (`/dev/shm`), 16 bit output. In brackets the quickest and the slowest run.

| | 5.1, 1509 kbit/s | 5.1, 768 kbit/s | Processor time | Memory |
|---|---|---|---|---|
| **bbdts, 4 threads** | **1.48 s** (1.23 to 1.81) | **1.79 s** (1.41 to 2.07) | 5.5 and 6.8 s | 16 MB |
| bbdts, 2 threads | 2.82 s (2.50 to 3.43) | 3.16 s (2.79 to 3.71) | 5.5 and 6.2 s | 16 MB |
| bbdts, 1 thread | 5.33 s (4.91 to 6.44) | 6.20 s (5.50 to 7.34) | 5.3 and 6.2 s | 15 MB |
| ffmpeg master, 28 December | 11.27 s (9.54 to 13.84) | 13.43 s (12.62 to 19.28) | 20.8 and 23.4 s | 32 MB |
| ffmpeg 6.1.1 | 16.44 s (13.39 to 18.94) | 19.83 s (15.24 to 29.06) | 20.4 and 23.5 s | 50 MB |
| **times faster than the fastest ffmpeg** | **7.6** | **7.5** | | |

- The ffmpeg command is `ffmpeg -f dts -i IN -c:a pcm_s16le OUT`. Four ways to write it were tried with both versions (`libs/dts/results/screen.jsonl`): naming the format, one thread, core only, without the extra tags. They were equal within the noise. The decoder of ffmpeg uses one core; the newer version runs reading, decoding and writing side by side, which 6.1.1 does not.
- **Several ffmpeg at once** are the best that ffmpeg could reach here: four of them with a quarter of the hour each needed 4.78 s (new) and 7.97 s (6.1.1) at 1509 kbit/s, 3.3 and 5.5 times as long as `bbdts`. That is a limit and not a command that does the job: it leaves four files, and a raw stream cannot be cut exactly this way.
- To stereo: 1.57 s against 16.1 s of ffmpeg 6.1.1 (five runs).
- On one core `bbdts` is about 2 times as fast as the newer ffmpeg, which uses almost two.
- The machine is a shared one, and the spread between runs is large.

## Exactness

| Set | Streams | Largest difference to ffmpeg, steps of 16 bits |
|---|---|---|
| ffmpeg's encoder, clips used before | 75 | 0.087 (median 0.012) |
| ffmpeg's encoder, twelve other clips | 75 | 0.092 (median 0.011) |
| Our own random streams, main channels | 1,000 | 0.41 (median 0.001) |
| the same, LFE channel | 313 | 0.000004 |
| the same, LFE channel where ffmpeg is wrong (see below) | 381 | 15.5 |
| Our own random streams, ffmpeg without its vector code | 240 | 0.29 (LFE 0.000004, or 7.6 in frames of 256 samples) |
| Our own lossless streams, against the source | 388 | every sample equal, in ffmpeg too |

- The first row has every layout (mono, stereo, 4.0, 5.0, 5.1), all nine rates from 8000 to 48000 Hz and bit rates from 192 to 1536 kbit/s, half of them with prediction, in turn as raw stream, 14 bit words, Matroska and MP4. The second row are clips that were not used while the program was written.
- ffmpeg's encoder uses little of the format. So `libs/dts/bench/write.py` writes frames by the document with random numbers in them: all ten arrangements, every code book, vectors, prediction, transients, joint bands, sums and differences, both filters, both LFE rates, check words, ranges, time stamps, 8 to 128 blocks in a frame, all four ways of packing.
- Every stream was decoded in one piece with one thread and in small blocks with several, and gave the same bytes.

**Rounding.** The document does not say how subband samples are rounded. What ffmpeg does was found from its output for single made-up samples: whole steps of 24 bits, halves up, for samples, vectors, prediction and joint bands; scale factors that are adjusted are cut to whole numbers; what is predicted is kept within 24 bits. Before `bbdts` did the same, the difference was 0.03 steps on music and up to 5,000 in one very loud clip with prediction.

**Bands that are sent but not used.** If the header puts the first vector band above the last active one, the bands between are in the stream and are not heard. The pseudo-code only shows the first half of that; the text for SUBS has the second.

**Shortened last frame.** A termination frame at the end is decoded as the document says. ffmpeg leaves it out.

### Two faults in ffmpeg

Both are in 6.1.1 and in master of 28 December 2026.

1. **Frames of 256 samples.** The LFE channel sounds different when the same samples are sent in frames of 256 instead of 512 or 1024 samples, by up to 800 steps in the example. `python3 libs/dts/bench/lfe.py bbdts SPEC.txt WORK` shows it: ffmpeg contradicts itself, `bbdts` does not.
2. **Interpolation by 128** (LFF = 1). In every second half of 128 samples the output comes in groups of four that stand in reverse order. With `-cpuflags 0`, that is without its vector code, ffmpeg gives what `bbdts` gives, to all digits.

Usual 5.1 files have 512 samples and interpolation by 64 and are not affected.

## The two tables that are missing

Clause D.10 of the document describes 4,096 sets of predictor coefficients and 1,024 vectors for high bands and then says "Due to its extensive size, this table is not included here". No edition from 2002 to 2019 has them. Without them a stream with prediction or vectors cannot be decoded. How often real encoders use both was not measured, for want of free streams; ffmpeg's uses prediction only when asked to, and no vectors.

`libs/dts/tools/probe.py` measures them: it writes frames with one vector in one band of silent sound, lets ffmpeg decode them like any file, takes the filter bank apart by least squares and rounds to the steps that the document names (1/8192 and 1/16). The numbers come out within 0.018 of a whole step for the coefficients and within 0.00005 for the vectors. The first coefficient is 9928, the only one that the document prints.

The 49,152 measured values are in `libs/dts/vectors.blood`. We used the same technique for the [AAC tables](aac.md). The measurements use FFmpeg output alone.

## Extensions

Nothing here was tried with a stream of a DTS encoder. "Equal" means that ffmpeg decodes our streams to the same sound, and for lossless ones that the source comes out.

| Extension | What is decoded | Checked with | Left out |
|---|---|---|---|
| XCH, 6.1 | the centre surround channel; it is taken out of the surround channels again when the header says that it is in them | 120 streams, at most 0.034 steps | |
| XXCH, up to 7.1 | one set of up to three channels, inside the core frame or in an extension substream; an embedded mix is undone | 120 streams, at most 0.044 steps | more sets; joint bands among these channels: the document leaves open how their source is counted, and ffmpeg fits to neither reading |
| X96, twice the rate | 64 bands inside the core frame | 111 streams, at most 0.009 steps | X96 in an extension substream, or together with further channels. Bands without bits are filled with noise that every decoder makes up itself |
| Lossless without a core | up to 8 channels, up to 24 bits and 96000 Hz, several channel sets | 388 streams, every sample equal | rates above 96000 Hz (the document does not give the filter that joins the bands), embedded mixes, sets with different rates, data that comes ahead of time |
| Lossless on top of a core | **nothing**, the core is decoded | see below | |
| XBR, LBR | nothing | | |

ffmpeg leaves sums and differences of the core alone when XCH or XXCH is there. The document knows no such exception; ffmpeg was followed, because hardly anybody makes such a thing up.

**Why not lossless on top of a core.** The lossless data is the difference between the source and "the lossy decoded audio". Any decoder must therefore get the same whole numbers from the core, and the document says nothing about how. `libs/dts/bench/core_rounding.py` puts empty lossless data on real core frames, so that ffmpeg shows its own whole numbers. Compared with the rounded core of `bbdts`, 84 % of the samples of the main channels differ at 24 bits, by up to 137 steps, and 0.9 % at 16 bits, by one step. The lossless result would have the same errors. The LFE channel differs far more there; that was not looked into. So these files give the core, and the line of JSON says why.

**Two gaps in the text of the lossless part** were closed by trying both readings on ffmpeg: the factor of a channel pair counts in eighths, and the place of an isolated sample has as many bits as the number of samples in a segment needs. **One contradiction:** a segment that goes on with the settings of the one before also keeps its first samples apart. The pseudo-code of clause 8.5.2.2 has it so, the sentence before it says the opposite. Our own encoder and decoder agreed on the wrong one; only the comparison with ffmpeg showed it.

## Misprints in the document

ETSI TS 102 114 V1.6.1, all handled in `libs/dts/tools/spec.py`:

- Table D65 ends at -30. The four codes for 31, -31, 32 and -32 are in V1.2.1 of 2002, where all other codes are the same.
- Table D129 has the value 37 twice; the second one is -37.
- Clause D.9 has the row of coefficient 160 twice.

The script checks every table: all 62 code books are complete and free of prefixes, the filters are symmetrical, the factors of a mix fit to their decibels.

## How it works

- **Frames first.** The file is read once to find the frames. A frame counts if the next one begins where it ends, at once or behind zeros. In Matroska and MP4 the packets are taken from the readers of `libs/mkv/` and `libs/mp4/`; `libs/mkv/` got one more choice, to list only DTS tracks.
- **Blocks of ten seconds.** Each thread takes the next block and writes it to its place in the output.
- **Exact joints.** The filter looks 15 steps back, but the prediction in the bands has no end. A block starts six frames early and follows for each band whether its past is known: it is, as soon as the band was once sent without prediction. If that does not happen, it starts 64 frames early. If that does not help either, it is decoded as it is, and when the block before is done, its end is compared with the start that was used, bit for bit. If they differ, the block is decoded again. So the result is always that of one piece.
- **What prediction costs.** Without prediction nothing has to be compared. With the prediction of ffmpeg's encoder (`-dca_adpcm 1`) a quarter of the 360 blocks of our hour were compared and one was decoded again (in blocks of 0.1 s, 2 %). For the hour with prediction that is 1.83 s instead of 1.79 s.
- **Filter bank.** The pseudo-code is a cosine transform of the fourth kind over 32 bands with a filter of 16 taps. Both are done for eight time steps side by side, which needs no turning of rows into columns until the end.
- **Memory** grows with the file only by 24 bytes for each frame, 8 MB for an hour.

The parser is written after clause 5 and does not look at check words that the document says need not be tested. The word 0xFFFF behind the samples is tested; if it is wrong the frame is silent, while ffmpeg uses what it has.

## Not done

- The gain for dialogue (DIALNORM) and the ranges (RANGE) are read and not applied, like ffmpeg does without options.
- Embedded coefficients for a mix to stereo are not used; the mix is always that of ITU-R BS.775, lowered so that nothing can go over full scale.
- Gaps between the times of Matroska packets are not filled.
- Frames that end inside a block of eight steps are silent and counted.
- Substreams with the low byte first, and core frames inside a substream.

## Not known

- **How it does with files from DTS's own encoders.** None that is free was found, so neither the core nor an extension was tried with one. The core uses the parts that such encoders use, but only in streams made here.
- Whether the measured tables may be used.
- Whether the gaps in the text were closed as DTS means them; ffmpeg is the only witness.
- Nobody has listened.

## Sources and terms

| What | Terms | Use |
|---|---|---|
| ETSI TS 102 114 V1.6.1 (2019-08), [PDF](https://www.etsi.org/deliver/etsi_ts/102100_102199/102114/01.06.01_60/ts_102114v010601p.pdf), sha256 `29f9e50575e48bfe55222c5f004088af379bc9a6c65274ed975a81dca10647ba` | ETSI | Reference for the decoder and `libs/dts/tables.blood` |
| the same, V1.2.1 (2002-12), sha256 `d70f6e71a8f5cdf9a8fd82d0a85e72aa19ff13c9a6ff61b8d4a4cea718381c34` | the same | four codes, and a comparison of all books |
| ffmpeg 6.1.1, Ubuntu 24.04 | GPL | run only: encoder, comparison, measuring the two tables |
| ffmpeg master, [build of BtbN](https://github.com/BtbN/FFmpeg-Builds/releases), N-131011 | LGPL 3 | run only: speed, the two faults |
| clips of `libs/aac/bench/clips.py` and `libs/opus/bench/more_clips.py` | listed with sources in [aac.md](aac.md) and [opus.md](opus.md): CC0, CC BY, CC BY-SA, public domain, or free for any project | encoded for the tests; not in the repository |
| Python 3.12, numpy, scipy of Ubuntu | PSF, BSD | test scripts |

No code was taken from anywhere. WAV headers and the mix to stereo come from `libs/resample/`, the readers of the containers from `libs/mkv/` and `libs/mp4/`, the script for timing from `libs/flac/bench/`.

## Faults of our own that the checks found

All are repaired, and each check was run again afterwards.

- A joint band copies samples whose past is not known yet, and that was not followed: one of 25 random streams differed between one and four threads.
- Damaged frames of an odd length kept old samples at their end, and what was said about a damaged frame depended on the bytes behind it (fuzzer, first minute).
- 100 MB of false substream headers took more than 20 s, because each was checked in full.
- States were handed from block to block without need: 114 MB for an hour, growing with the length. Now 16 MB.
- The lossless decoder and its test encoder shared a wrong reading; ffmpeg showed it.

## Faults in Blood

None was found.

## Doing it again

```
# the document as text, the tables, the measured tables
pdftotext -layout ts_102114v010601p.pdf SPEC.txt
python3 libs/dts/tools/tables.py SPEC.txt
python3 libs/dts/tools/probe.py SPEC.txt WORK

blood build dts.main --release -o bbdts
blood test libs/dts --release

# material
python3 libs/aac/bench/clips.py CLIPS ; python3 libs/opus/bench/more_clips.py MORE
python3 libs/dts/bench/material.py CLIPS HOUR 3600
ffmpeg -i HOUR/six.wav -strict experimental -c:a dca -b:a 1509k HOUR/1509k.dts      # also 768k

# exactness
python3 libs/dts/bench/core_files.py bbdts CLIPS WORK OUT.json
python3 libs/dts/bench/own.py bbdts SPEC.txt WORK 100000 250 OUT.json                     # CPUFLAGS=0 for ffmpeg without its vector code
python3 libs/dts/bench/check_lossless.py bbdts CLIPS WORK 100000 100 OUT.json
python3 libs/dts/bench/check_extensions.py bbdts SPEC.txt WORK 100000 90 OUT.json
python3 libs/dts/bench/lfe.py bbdts SPEC.txt WORK
python3 libs/dts/bench/core_rounding.py bbdts SPEC.txt WORK HOUR/1509k.dts

# speed, with nothing else running
libs/dts/bench/final.sh bbdts NEW_FFMPEG HOUR/1509k.dts HOUR/768k.dts OUT screen
BEST="..." libs/dts/bench/final.sh bbdts NEW_FFMPEG HOUR/1509k.dts HOUR/768k.dts OUT final

# damaged input
python3 libs/dts/bench/seeds.py SPEC.txt CLIPS SEEDS
blood build dts.fuzz.main --release -o fuzz ; blood build dts.fuzz.main --release --asan -o fuzz_asan
SANITIZED=fuzz_asan libs/dts/bench/hour.sh bbdts fuzz SEEDS OUT
python3 libs/dts/bench/hostile.py bbdts WORK OUT.json
```
