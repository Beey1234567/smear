# FLAC in Blood: `bbflac`

28 December 2026. Blood v0.0.25, `flac` 1.5.0 (built here with gcc 13.3 and clang 18, `-O3 -march=native`), `flac` 1.4.3 and ffmpeg 6.1.1 (Ubuntu 24.04), ffmpeg master of 28 December 2026 (N-131011, build of BtbN), 4 processors (AMD EPYC, Zen 4, virtual machine, 2.9 GHz), five sounds of an hour each.

## Answer

1. **Decoding passes, encoding misses its mark.** Asked for were 3 times faster for encoding and 2 times for decoding.
2. An hour of CD sound becomes a FLAC file in 1.0 s, and that file a WAV file again in 1.0 s.
3. Encoding is **1.80 times faster** than the quickest command of `flac` that also writes the MD5 (1.68 to 1.93, five sounds). The files are as large as those of `flac -5`, to 0.4 %.
4. **`flac` can leave the MD5 out, and that is its quickest command by far.** Against it `bbflac` with its MD5 is only 1.26 times faster, which is below the stop number 1.5. When both leave it out, it is 2.20 times.
5. Three times faster cannot be reached with the MD5 on this processor, by any program: the MD5 alone takes 0.99 s of the hour, and it cannot be shared among cores.
6. Decoding is **2.31 times faster** than the newest ffmpeg, which does not check the MD5 (1.72 to 3.27), and 3.9 to 4.2 times faster than `flac -d`, which does. **For sound with 24 bits it is 1.72 times, below the mark of 2.**
7. The sound is exact: all 69 files of the IETF working group that are valid and keep one format and a header, and 300 own sounds, are equal in `flac` and in `bbflac`, and in ffmpeg too.
8. The file is the same for any number of threads. Encoding the hour of rock needs 9 MB of memory, decoding 27 MB, and up to 54 MB for quiet music.
9. A full hour of damaged and hostile files, 6.9 million, found no crash, no hang and no memory fault. The longest took 0.2 s.
10. The checks include exact decoded samples and the checksum in the stream.

## Against the fixed numbers

| Check | Pass | Stop | Result |
|---|---|---|---|
| IETF test files and 300 own files: sound equal after encoding and decoding, in `flac` and ffmpeg too | all | any difference | no difference: pass. 73 of the 86 IETF files are taken, 13 are refused with a message: 7 that break the format, 4 that change it in the middle, 2 without a header. ffmpeg itself refuses 2 of the 73 |
| Encode 1 hour, 4 cores, median over music and speech, against the fastest single command with files not smaller by more than 1 % | 3 times | below 1.5 | **missed.** 1.80 when both write the MD5, 2.20 when neither does. Read by the letter, the fastest command is `flac` without the MD5, and against that ours with the MD5 reaches **1.26, below the stop number** |
| Decode 1 hour, the same | 2 times | below 1.2 | 2.31: pass; 24 bit alone 1.72 |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal for all 300 sounds: pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | no crash, no memory fault, the longest input took 0.19 s, the tool needed at most 13 MB, and 67 MB for files made by hand: pass |

## Commands

```
bbflac encode IN.wav [--level 0..8] [--no-md5] [--threads N] -o OUT.flac     # level 5 without the option
bbflac decode IN.flac [--threads N] -o OUT.wav
```

`encode` takes WAV, RF64 and BW64 files with whole numbers of 8, 16, 24 or 32 bits, 1 to 8 channels, and any rate up to 1,048,575 Hz. The file gets a seek table with a point every ten seconds, the MD5 of the sound, the texts of the WAV file as tags, and 8 KB of free room for more tags. `decode` takes FLAC files with 4 to 32 bits and checks both checksums of every frame, the length, and the MD5. The exit status is 0, or 1 with a message, or 2 for no arguments. A failed run leaves no output file. What is not carried over is named on standard error, one line for each thing.

## Encoding

Median of 10 runs after a warm-up, all commands in turn, input and output in memory (`/dev/shm`), 4 cores. In brackets the quickest and the slowest run. For each sound the quickest of all commands of `flac` is taken whose file is at most 1 % smaller than ours; which one that is changes from sound to sound, because `flac` varies a lot with threads.

Both write the MD5:

| Sound | bbflac | Quickest other | Its time | Times faster | Size, ours to theirs |
|---|---|---|---|---|---|
| rock | 1.03 (1.00 to 1.29) | `flac -1 -b 4096 -j4` | 1.88 (1.51 to 2.39) | 1.83 | 0.943 |
| piano | 1.00 (0.99 to 1.08) | `flac -0 -b 16384 --lax -j4` | 1.76 (1.52 to 2.19) | 1.76 | 0.907 |
| orchestra24 | 1.66 (1.61 to 1.76) | `flac -4 -j4` | 2.79 (2.65 to 3.39) | 1.68 | 0.999 |
| speech-tsp | 0.55 (0.54 to 0.56) | `flac -0 -b 16384 --lax -j4` | 0.99 (0.81 to 1.43) | 1.80 | 0.922 |
| speech-vctk | 0.55 (0.54 to 0.56) | `flac -0 -b 16384 --lax -j4` | 1.06 (0.83 to 1.26) | 1.93 | 0.900 |
| **median** | | | | **1.80** | |

Neither writes it (`bbflac encode --no-md5`):

| Sound | bbflac --no-md5 | Quickest other | Its time | Times faster | Size, ours to theirs |
|---|---|---|---|---|---|
| rock | 0.69 (0.63 to 0.87) | `flac -4 -j4 --no-md5-sum` | 1.39 (1.03 to 1.80) | 2.02 | 0.998 |
| piano | 0.63 (0.59 to 0.75) | `flac -4 -j4 --no-md5-sum` | 1.02 (0.94 to 1.36) | 1.63 | 0.994 |
| orchestra24 | 0.85 (0.75 to 1.18) | `flac -4 -j4 --no-md5-sum` | 1.88 (1.56 to 2.10) | 2.20 | 0.999 |
| speech-tsp | 0.30 (0.28 to 0.42) | `flac -5 -j4 --no-md5-sum` | 0.73 (0.55 to 1.00) | 2.46 | 1.001 |
| speech-vctk | 0.29 (0.28 to 0.45) | `flac -4 -j4 --no-md5-sum` | 0.69 (0.57 to 0.89) | 2.37 | 1.001 |
| **median** | | | | **2.20** | |

Ours with the MD5, `flac` without. This is not the same job, but it is the quickest command there is:

| Sound | bbflac | Quickest other | Its time | Times faster | Size, ours to theirs |
|---|---|---|---|---|---|
| rock | 1.03 (1.00 to 1.29) | `flac -4 -j4 --no-md5-sum` | 1.39 (1.03 to 1.80) | 1.35 | 0.998 |
| piano | 1.00 (0.99 to 1.08) | `flac -4 -j4 --no-md5-sum` | 1.02 (0.94 to 1.36) | 1.03 | 0.994 |
| orchestra24 | 1.66 (1.61 to 1.76) | `flac -4 -j4 --no-md5-sum` | 1.88 (1.56 to 2.10) | 1.13 | 0.999 |
| speech-tsp | 0.55 (0.54 to 0.56) | `flac -5 -j4 --no-md5-sum` | 0.73 (0.55 to 1.00) | 1.32 | 1.001 |
| speech-vctk | 0.55 (0.54 to 0.56) | `flac -4 -j4 --no-md5-sum` | 0.69 (0.57 to 0.89) | 1.26 | 1.001 |
| **median** | | | | **1.26** | |

Some of `flac`'s quickest settings make files that are 6 to 20 % larger than ours. ffmpeg has no threads for this job and is far behind. Other settings for the hour of rock:

| Command | Seconds | Processor | File, MB |
|---|---|---|---|
| `bbflac --threads 2` | 1.91 (1.74 to 2.13) | 3.83 | 449.1 |
| `bbflac --threads 3` | 1.30 (1.24 to 1.46) | 3.85 | 449.1 |
| `bbflac --level 0` | 1.03 (1.00 to 1.09) | 3.31 | 485.2 |
| `bbflac --level 8` | 3.45 (3.35 to 4.74) | 13.64 | 442.4 |
| `flac -8 -j4` | 3.80 (3.59 to 4.37) | 14.83 | 442.1 |
| `flac 1.4.3 -5` | 6.61 (6.44 to 6.86) | 6.61 | 448.7 |
| `ffmpeg level 0` | 13.03 (11.84 to 15.51) | 15.68 | 480.5 |
| `ffmpeg` | 12.02 (11.43 to 12.61) | 13.70 | 449.9 |
| `bbflac --threads 1` | 3.69 (3.59 to 3.88) | 3.69 | 449.1 |

Size against `flac -5`: rock 1.001, piano 0.996, orchestra24 1.000, speech-tsp 1.001, speech-vctk 1.002. At level 8 the files are up to 0.2 % larger than those of `flac -8`.

## Decoding

The same way of timing. The files were made by `flac -5`. ffmpeg was told to write as many bits as the file has; left alone it writes 16 also for a file with 24.

| Sound | bbflac | Quickest other | Its time | Times faster | Size, ours to theirs |
|---|---|---|---|---|---|
| rock | 1.01 (1.00 to 1.02) | `new ffmpeg 16 threads` | 2.34 (1.93 to 2.99) | 2.31 | 1.000 |
| piano | 1.02 (1.01 to 1.04) | `new ffmpeg 8 threads` | 2.28 (1.97 to 2.46) | 2.23 | 1.000 |
| orchestra24 | 1.68 (1.64 to 1.70) | `new ffmpeg 16 threads` | 2.90 (2.46 to 3.13) | 1.72 | 1.000 |
| speech-tsp | 0.56 (0.55 to 0.67) | `new ffmpeg 16 threads` | 1.83 (1.45 to 2.19) | 3.27 | 1.000 |
| speech-vctk | 0.56 (0.55 to 0.59) | `new ffmpeg 8 threads` | 1.75 (1.40 to 2.16) | 3.09 | 1.000 |
| **median** | | | | **2.31** | |

`flac -d` takes 4.26, 4.00, 6.63, 2.20 and 2.18 s, ffmpeg 6.1.1 with 8 threads 2.94, 3.09, 3.95, 2.57 and 2.55 s. Both versions of ffmpeg decode a file with a wrong MD5 without a word; `flac` and `bbflac` report it. Here too the MD5 sets the pace: without checking it, the other cores would be done earlier.

The first timing of two sounds was not used and is in `decode-not-used.jsonl`: something else ran during the piano, and ffmpeg had written 16 bits instead of 24 for the orchestra.

Peak memory for the hour of rock:

| Command | MB |
|---|---|
| bbflac encode | 9.4 |
| bbflac encode --level 8 | 9.1 |
| bbflac encode --threads 1 | 3.1 |
| bbflac decode | 26.7 |
| bbflac decode --threads 1 | 3.8 |
| flac -5 -j4 | 6.6 |
| flac -d | 3.0 |
| ffmpeg encode | 56.8 |
| ffmpeg decode, 8 threads | 52.0 |

Quiet music decodes to more bytes for each part of the file, so the piano needed 54 MB.

## Why it is not three times faster

The MD5 of the sound is part of the format, and every step of MD5 needs the step before, so it cannot be spread over cores. It must read all bytes of the sound.

- The processor needs at least 4.5 clock cycles per byte for it: 64 steps for 64 bytes, half of them 5 cycles long and half of them 4. At 2.9 GHz that is 650 MB/s. `bbflac` reaches 644 MB/s, OpenSSL 534, Blood's own function 610.
- An hour of CD sound has 635 MB, so 0.99 s is the least any program can need that writes the MD5. `bbflac` takes 1.00 to 1.03 s: the other three cores finish the rest in that time.
- Three times faster than `flac` would mean about 0.6 s. That is impossible with the MD5 on this processor, for any program.
- A version with vector instructions was tried, because AVX-512 has one instruction for each of MD5's functions. It is slower (480 MB/s): on Zen 4 a vector rotation takes two cycles, a plain one takes one.

Without the MD5 (`--no-md5`, and `--no-md5-sum` in `flac`) the cores are the limit, and the lead grows only to 2.2 times, because `flac` gains as well.

## How it works

**Encoding.** The sound is cut into parts of 256 KB. A free thread reads the next part, codes its frames and hands two things on: the sound to the MD5, which one thread at a time carries on, and the frames to be written. The place of a part in the file is known as soon as all parts before it are coded. The MD5 goes before all other work, because it is the only thing that cannot wait. At most 14 parts are under way with 4 threads, whatever the length of the file.

A frame has 4096 samples. For each channel: zero bits at the lower end are taken off, a window is laid over the sound, its correlation gives linear predictors of all orders up to 8 (12 from level 6 on), the best is chosen by estimate and rounded to whole numbers, and what it leaves is written in Rice codes with up to 64 partitions. Two channels are stored as they are, or one of them with the difference, or half the sum with the difference, whichever promises the fewest bits.

| Level | Predictors | Windows | Two channels |
|---|---|---|---|
| 0 | the five fixed ones | none | as they are |
| 1 | the five fixed ones | none | best by estimate |
| 2 | up to order 6 | 1 | as they are |
| 3 | up to order 6 | 1 | best by estimate |
| 4, 5 | up to order 8, with 32 or 64 partitions | 1 | best by estimate |
| 6 | up to order 12 | 1 | best by estimate |
| 7 | up to order 12 | 3 | best by estimate |
| 8 | up to order 12, three orders tried | 5 | best by exact length |

**Decoding.** Nothing in a FLAC file says where its frames are, and bytes inside a frame can look like the beginning of one. So the file is cut into parts of 256 KB, and each thread searches the first frame in its part: the 15 bits of the mark, a header with allowed values, the format of the file, and both checksums must be right. Even then the find is not believed. Parts are joined in order, and one counts only if it begins exactly where the last good frame ended. If not, that part is decoded again from the right place. The result is what one thread would get that goes from frame to frame, for every file, also a damaged or a malicious one. A test puts a whole FLAC file inside the sound of another one, so that the search finds good frames that are none.

**Prediction backwards.** Each sample needs the one before, which usually costs a row of multiplications for each sample. Here a new sample is multiplied with all coefficients at once and added to eight or sixteen running sums, one for each sample to come. So a sample waits for one multiplication, whatever the order is. This cut the time of the whole decoder by a quarter on one core. Sounds with 24 bits need sums of more than 32 bits; there each sample is cut into its low bits and the rest, with sums of their own.

## Checks

- **IETF files** (`ietf.py`): each of the 86 files is decoded by `bbflac` with 1, 2 and 4 threads, by `flac` and by ffmpeg, and the samples are compared. What was decoded is encoded again and must come back equal through all three. All 64 files of the group "subset" pass, and all 5 of the group "uncommon" that keep one format and have a header.
- **Own files** (`own.py`): 300 sounds with 8, 16, 24 and 32 bits, 1 to 8 channels, 20 rates from 1 to 1,048,575 Hz and lengths from 0 to 700,001 samples, cut out of recordings or made to be difficult: noise, silence, jumps between the extremes, empty low bits, equal and opposite channels. Each is encoded at a random level with 1, 2 and 4 threads and decoded by the three programs. 287 files that `flac` and ffmpeg made with random settings from the same sounds are decoded as well. All seek points were looked up: 1,001 are right. A second round with 1,500 sounds, which include the 300, found nothing either.
- **ffmpeg was left out** of the comparison for sounds without a sample and for rates above 655,350 Hz.
- **Tests in the package**: 11, among them the three example files of the RFC with single bits damaged, and prediction undone for every order in all ways the program adds up.
- **Hostile files by hand** (`hostile.py`): 18, such as frames of 48 bytes that hold 2 MB of sound each, 40 MB of good headers without frames, a million blocks. The longest took 1.0 s for 629 MB of sound, the most memory was 67 MB.
- **An hour of damaged input** (`hour.sh`): three programs in memory took 6,845,000 inputs, one of them built with address checks, and the real tool was started for 104,165 more. No crash, no memory fault, no wrong exit status, no file left behind. The longest input took 0.13 s in memory and 0.19 s with the tool. The program with address checks needed 422 MB, which is the cost of the checks; the other two needed 20 MB. During the first quarter of the hour the tests of the other packages ran beside it.

The damaged input is of three kinds: files damaged in a few places; FLAC files whose checksums were made right again after the damage, so that the decoder believes them; and frames made up from random numbers that follow the rules. Every FLAC file is decoded twice, whole and cut into small parts, and both must give the same sound or the same message. That comparison found three faults while the program was written, all repaired: two messages that depended on how the file was cut, and a file with a wrong length that was taken or refused depending on the cut. The IETF files found two more: sounds with more than two channels, and the way old files number their frames.

## What is refused

- Files whose rate, channels or depth change in the middle (four files of the IETF's "uncommon" group). The message says what changes and where.
- Files without the mark `fLaC` and the first block, as they come out of a radio stream (two files of that group), and Ogg FLAC.
- Files that break a rule of the format: a first block that is missing or not in first place, a wrong depth, number of channels or length in it, frames of 65,536 samples, a length of a block that leads nowhere (seven of the eleven files of the "faulty" group). `flac` takes three of these seven. The other four files of that group are decoded: a wrong longest frame, a wrong largest block, frames of one sample, and damaged tags.
- A file with any wrong checksum. There is no way to save what is left of a damaged file; `flac -F` does that.
- WAV files with floating point numbers, or compressed ones. Input or output through a pipe.

## What is lost

- From WAV: chunks other than the sound, its format and the common texts. They are named.
- To WAV: tags without a place in a WAV file, pictures, cue sheets, and other blocks. They are named.
- A WAV file that says that only 20 of its 24 bits are used becomes a FLAC file with 24 bits. The sound is the same and the file not larger, because the empty bits are left out, but the "20" is gone.

## What is not known

- Other processors, macOS and Windows were not tried. The encoder calculates in floating point; the same program gives the same file for any number of threads, but a program built for another kind of processor may choose other predictors. The sound is exact in any case.
- Files on a disk were not timed. There reading and writing may set the pace.
- Sounds longer than one hour were not timed. Memory does not grow with the length.
- `flac` 1.5.0 varies a lot from run to run with several threads (see the ranges). Other systems may schedule it better.

## Sources and comparison tools

The code was written from RFC 9639 and RFC 1321 (MD5). No source of libFLAC, flake or FFmpeg was read; they were only run to compare. The descriptions of `flac`'s levels in its help text were seen.

The following sources were used for comparison.

| What | Licence | Read in |
|---|---|---|
| `flac` 1.5.0, source | programs GPL 2 or later, libraries Xiph.Org's BSD licence | `COPYING.*`, `README.md` |
| `flac` 1.4.3 and ffmpeg 6.1.1 | packages of Ubuntu 24.04 | `/usr/share/doc` |
| ffmpeg master, build of BtbN | GPL 3 | `LICENSE.txt` |
| test files of the IETF working group | CC0 1.0 | `LICENSE.txt`, `README.txt` |
| TSP speech database | Simplified BSD | `48k/Licence.txt` |
| VCTK Corpus 0.92 | CC BY 4.0 | `license_text.txt`, `README.txt` |
| four collections on archive.org | see "Sounds" | field `licenseurl` of each |

## Blood

No fault was found in Blood 0.0.25. Four things cost time or are worth knowing:

- **The order of additions matters for MD5, and the compiler changes it.** With the constants of MD5 written into the code, the constant is added last, one step longer in the chain where each step waits for the one before: 530 MB/s. Read from a list in memory, they are added early: 644 MB/s.
- A loop that adds up products for one sample after the other is turned into vector instructions with a sum across the vector at the end, which is slower here than plain code. Written by hand the other way round (see above) it was more than twice as fast.
- There is no vector of 64-bit whole numbers, and no way to widen 32-bit lanes. Both would help with 24-bit sound.
- `blood build --asan` works and was used for a third of the hour with damaged files.

## Sounds

| Name | Hour of | Source | Terms |
|---|---|---|---|
| rock | rock and electronic music, 16 bit, 44.1 kHz, stereo | archive.org, Pure Camomile Jam; Tobias Peterson, PS-ACIDplanetCollection | CC0 1.0; CC BY 3.0 |
| piano | Schubert, sonatas D 784, 845 and 850, 16 bit, 44.1 kHz, stereo | archive.org, MusopenCollectionAsFlac | public domain mark 1.0 |
| orchestra24 | Brahms and Beethoven, 24 bit, 48 kHz, stereo | archive.org, MusopenCollectionAsFlac | public domain mark 1.0 |
| speech-tsp | short sentences, 16 bit, 48 kHz, mono; 57 minutes, then from the start again | TSP speech database, P. Kabal, McGill University | Simplified BSD |
| speech-vctk | short sentences, 16 bit, 48 kHz, mono | CSTR VCTK Corpus 0.92, University of Edinburgh | CC BY 4.0 |

The piano was reduced from 24 to 16 bits by ffmpeg. For tuning, four other pieces of ten minutes were used: a band (George P. Peterson, CC BY 3.0), a harpsichord and Mozart (Musopen), and three speakers of VCTK who are not in the hour above. The test files are those of the IETF working group CELLAR ([flac-test-files](https://github.com/ietf-wg-cellar/flac-test-files), CC0 1.0).

## Repeating it

```
blood build flac.main --release -o bbflac
blood build flac.fuzz.main --release -o fuzz
blood build flac.fuzz.main --release --asan -o fuzz-asan
blood test libs/flac --release

python3 libs/flac/bench/material.py SOUNDS                        # fetches the sounds
python3 libs/flac/bench/ietf.py bbflac flac IETF_FILES ietf.json
python3 libs/flac/bench/own.py bbflac flac SOUNDS own.json 300
python3 libs/flac/bench/hostile.py bbflac hostile.json
libs/flac/bench/seeds.sh bbflac flac SOUNDS SEEDS
SANITIZED=fuzz-asan libs/flac/bench/hour.sh bbflac fuzz SEEDS OUT
libs/flac/bench/final.sh screen 2 OUT rock speech-tsp orchestra24 # which settings of flac are the quickest
libs/flac/bench/final.sh encode 10 OUT rock piano orchestra24 speech-tsp speech-vctk
libs/flac/bench/final.sh decode 10 OUT rock piano orchestra24 speech-tsp speech-vctk
libs/flac/bench/final.sh one 10 OUT rock
libs/flac/bench/memory.sh memory.txt rock.wav
python3 libs/flac/bench/report.py OUT                             # the tables above
```

Raw results are in `libs/flac/results`.
