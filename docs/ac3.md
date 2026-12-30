# AC-3 and E-AC-3 in Blood: `bbac3`

29 December 2026. Blood v0.0.25, ffmpeg 6.1.1 (Ubuntu 24.04) and in part 9.0.2, 4 processors (AMD EPYC, virtual machine). Written from ETSI TS 102 366 V1.4.1.

## Answer

1. `bbac3` decodes AC-3 and E-AC-3 from elementary streams, MP4 and Matroska to WAV: all channel layouts, coupling, dynamic range, the hybrid transform, spectral extension, 7.1 and more.
2. **An hour of 5.1 takes 1.35 s on 4 cores, 5.4 times as fast as ffmpeg 6.1.1** (5.9 times for E-AC-3). The mark was 3. One core alone is 1.7 times as fast. **Against ffmpeg 9.0.2, which spreads its steps over threads, it is only 3.4 and 4.0 times.**
3. **90 of 91 files differ from ffmpeg by at most 0.58 steps of 16 bit**, with and without dynamic range control. The mark was 1. The noise that the format leaves to chance is equally loud (0.08 dB apart in the median).
4. **The 91st file misses the mark by far: 704 steps.** It is the only stream here from another E-AC-3 encoder than ffmpeg's. The cause is known: ffmpeg has a wrong table for one of 20 quantizers, in 6.1.1 and still in 9.0.2, and puts more noise into empty lines. Taken line by line, every other line of that file below the coupling agrees within 0.004 steps; above it, the noise and the wrong vectors are mixed into everything, so that nothing can be said line by line. See [The one file that differs](#the-one-file-that-differs).
5. 975 random streams with tools that ffmpeg's encoder never uses agree within 0.57 steps. They were kept away from seven cases where ffmpeg and the standard part ways. [The list](#where-ffmpeg-does-something-else) is below.
6. The file is the same for 1, 2, 3 and 4 threads (48 cases, among them six whole films). The peak is 7 MB of memory.
7. An hour of damaged files, 39 million of them: no crash, nothing over 0.09 s, at most 12 MB.
8. Two things are read and not done: transient pre-noise processing (as in ffmpeg) and the sound objects of Dolby Atmos. A message says so.
9. **Real streams were rare.** Six are AC-3 from four films, one is E-AC-3 and lasts two seconds. Eight tools of the format were seen in no real stream, see [Tools](#tools-and-where-they-were-seen).
10. These results do not include a listening test.

| Check | Pass | Stop | Result |
|---|---|---|---|
| Difference to ffmpeg, `-drc_scale 0` and 1, at least 80 files | at most 1 step of 16 bit | more than 4 | 90 of 91 files: 0.58 at most, pass. One real E-AC-3 file: 704, explained by ffmpeg, but **not a pass by the letter** |
| Decode an hour of 5.1, 4 cores | 3 times faster | below 1.5 | 5.4 and 5.9 times against 6.1.1; 3.4 and 4.0 times against 9.0.2: pass |
| Same result for 1, 2 and 4 threads | equal | unequal | equal: pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | no crash, at most 0.084 s and 12 MB: pass |

## Commands

```
bbac3 decode IN.ac3|IN.eac3|IN.mp4|IN.mkv -o OUT.wav
      --channels all|1|2|6      # all (default): every channel of the stream
      --mix loro|ltrt|auto      # how several channels become two
      --drc on|off|heavy        # the gain words of the stream
      --dialogue 1..31          # brings dialogue to that many dB below full scale
      --format s16|s24|f32
      --threads N
```

It takes the first AC-3 or E-AC-3 track, and of a stream the first programme. The WAV has the channels in the order of its speaker mask. A line of JSON says what was found: speakers, frames, damaged frames, dialogue level, wished mix, and the tools that the stream uses. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

Other packages use `ac3.Decoder`: `Decoder.new(wish)`, then `packet(bytes, mut samples)` for each packet. Whole files go through `read_source`, `look`, `Job.new` and `Job.run`.

**Choices that the standard leaves open or that are worth knowing**

- Dynamic range control is on, as the standard demands (6.7.2.1) and as ffmpeg does.
- The dialogue level is reported and not applied, as with ffmpeg. `--dialogue 31` does what the standard describes.
- The mix to two channels takes the levels of the stream, the finer ones of annex D and E if they are there, and lowers everything so that no channel can pass full scale. It agrees with ffmpeg's `-downmix stereo` within 0.35 steps. The mix to one channel is half the sum of these two; ffmpeg's is 3.01 dB louder and can pass full scale.
- The bass channel takes part in a mix only if the stream names a level (E.2.9).
- With more than 5.1 channels, a mix to 1, 2 or 6 channels uses the main frame alone (E.2.8.2), and all channels follow the gain words of the last frame (E.2.8.5).
- A frame with a wrong check word, or one that cannot be decoded, becomes silence of the same length. ffmpeg decodes it if it can. This keeps the output independent of the number of threads.
- If the layout changes on the way, the later one is mixed to the first. If the sampling rate changes, the file is refused.

## Speed

Input and output in `/dev/shm`, old output removed, both sides in turn, median of 10 rounds after a warm-up, lowest and highest in brackets. The host took processor time away from the virtual machine now and then. A round in which that was more than 3 % of a processor during any command was measured again, for both sides; the raw files keep every round.

| One hour of 5.1 at 448 kbit/s to 16 bit WAV | `bbac3` | ffmpeg 6.1.1 | ffmpeg 9.0.2 |
|---|---|---|---|
| AC-3, film sound | **1.345 s** (1.264 to 1.577) | 7.257 s (6.504 to 7.899) | 4.599 s (4.484 to 4.839) |
| processor time, memory | 5.18 s, 6.4 MB | 9.09 s, 51.4 MB | 9.28 s, 34.1 MB |
| E-AC-3, generated | **1.309 s** (1.155 to 1.724) | 7.725 s (7.006 to 8.448) | 5.180 s (4.940 to 5.343) |
| processor time, memory | 5.09 s, 6.5 MB | 9.38 s, 51.5 MB | 9.53 s, 34.1 MB |
| AC-3 mixed to stereo (5 rounds) | **0.947 s** (0.884 to 1.026) | 5.712 s (5.543 to 5.851) | not timed |

| Threads (5 rounds) | Seconds | Processor time |
|---|---|---|
| 4 | 1.253 (1.228 to 1.470) | 4.82 |
| 2 | 2.431 (2.239 to 2.452) | 4.82 |
| 1 | 4.236 (4.069 to 4.910) | 4.23 |

**The best command of ffmpeg.** The forms of version 6.1.1 hardly differ. Five rounds on the film sound, all of them, also those disturbed by the host:

| ffmpeg | Seconds |
|---|---|
| `-i film.ac3 -c:a pcm_s16le` | 7.0 to 8.0 |
| `-threads 1` | 6.7 to 7.6 |
| `-bitexact -probesize 32k -analyzeduration 0` | 6.8 to 7.7 |
| `-c:a ac3_fixed` as decoder | 10.7 to 13.2 |
| no output at all (`-f null -`) | 6.4 to 7.3 |

Against the quickest single run of any form that writes a file, 6.50 s, the median of `bbac3` is still 4.8 times as fast.

Version 9.0.2 can decode several inputs side by side, so the file was also opened four times, a quarter of the hour each (three runs, middle one, `results/speed-parts.txt`):

| ffmpeg 9.0.2 | Seconds | |
|---|---|---|
| four quarters joined into one WAV by the `concat` filter | 4.48 | 3.3 times |
| four quarters into **four** WAV files | 2.77 | 2.1 times, and not the same job: nobody has joined them yet, and nobody has looked at the seams |

What made `bbac3` quick: samples are turned into bytes eight at a time for up to eight channels (that alone took 70 % of the first version), a mantissa is read with one branch instead of seven, and the masking model is only worked out again when something that goes into it has changed.

## The comparison with ffmpeg

`bench/against.py`. 84 files come from ffmpeg's encoders: 14 layouts from mono to 5.1, 48, 44.1 and 32 kHz, AC-3 and E-AC-3, 64 to 640 kbit/s. Seven more are the real streams, 94 frames of each.

**Noise is taken out first.** Where a line gets no bits, a decoder puts in noise of its own. So each stream is also rewritten with all dither flags off, by a program that takes the frame apart field by field and puts it together again. Then both decoders must give the same sound. The noise itself, sound minus sound without noise, is compared by loudness.

| | 84 files by ffmpeg | six real AC-3 streams | real E-AC-3 |
|---|---|---|---|
| Highest difference, steps of 16 bit | 0.58 | 0.34 | 704 |
| Loudness of the noise, highest difference | 1.45 dB | 0.1 dB in the loud parts | -0.25 dB |

The noise differs by 0.08 dB in the median. The files with more than 1 dB have very little of it, 28 to 77 dB below the sound.

What is left of the difference comes from ffmpeg's whole numbers of 24 bits, which it cuts off and does not round. Against the model of the standard, `bbac3` is within 0.1 steps.

### The one file that differs

`ML_ddp_seg.mp4` is from Netflix: two seconds of 5.1 at 192 kbit/s, and it uses nearly everything E-AC-3 has. `tools/bins.py` takes ffmpeg's spectral lines back out of its sound. That is exact, because the transform is orthogonal and the file has long blocks only.

| Quantizer of the line | Lines | Highest difference to ffmpeg, in steps |
|---|---|---|
| 0, no bits: noise | 489 | 72 |
| 4, a table of 32 vectors | 806 | 174 |
| 4, if the first row of the table is left out | 806 | 0.004 |
| 1 to 3 and 5 to 12 | 7,682 | 0.004 |

(Lines of the five full channels below the coupling. The LFE channel gives the same picture.)

ffmpeg 6.1.1 returns vector *i* + 1 where the stream says *i*, and nothing but zeros for the last one. The standard has 32 numbered vectors in table E.3.4 and none of them is zero. So its table seems to lack the first row. `tools/vqtest.py` shows it for each of the 32. **ffmpeg 9.0.2 has the same fault, with the same numbers** (`results/bins.txt`).

## Where ffmpeg does something else

Found by comparing, with ffmpeg 6.1.1. Version 9.0.2 was tried for the vector table, the first mixed block, the offsets for a block, the channel with offsets 0 and the dependent streams, and does the same (`results/deviations.txt`). `bbac3` follows the standard in all but the last two rows, where the standard contradicts itself.

| | Standard | ffmpeg 6.1.1 |
|---|---|---|
| Vector table for quantizer 4 of the hybrid transform | 32 vectors | see above |
| First block of a file in which long and short transforms stand side by side | nothing special | one block of some channels is wrong. The same frames a second time are right. One block of *Tears of Steel* shows it |
| Offsets for a block or a channel in E-AC-3 (`snroffststr` 1, 2) | always in block 0, then a flag | a flag in block 0, nothing later; it loses its place in the stream |
| Channel whose two offsets are 0 | no bits only if the offsets of *all* channels are 0 | no bits for this channel; it loses its place |
| Coupling that begins behind block 0 in E-AC-3 | usual band structure and fast gain | whatever was there before |
| New masking parameters behind block 0, coupling channel with the hybrid transform | without meaning, all data came in block 0 | mutes lines that would get no bits now |
| Dependent streams that do not repeat the side channels; 7.1 with short blocks | channels by the map | wrong or silent channels, wrong overlap |
| Noise in empty lines of the hybrid transform | not mentioned | always, 4.8 dB louder, in the LFE channel too. `bbac3` treats them as other empty lines and follows the dither flag |
| Fast gains, flag 0 behind block 0 | the syntax says the usual ones, the text says the ones before | the ones before; `bbac3` too |
| Changes of the mask for the coupling channel | the pseudo code counts from band 0, the text from the first band of the coupling channel | from the first band; `bbac3` too, because five bits would hardly reach it otherwise |

The last row could not be checked with a real stream: none here changes the mask of a coupling channel.

## Random streams

ffmpeg's encoder uses few tools. `tools/model.py` is the standard written down a second time, in Python, slowly and without regard for `bbac3`. Its reader can be turned round: instead of taking a field from a file it draws one and writes it down. So it makes valid streams with every tool, and knows how they must sound.

| `bench/synthetic.py` | Streams | Highest difference to the model | to ffmpeg |
|---|---|---|---|
| AC-3 | 300 | 0.09 steps | 0.56 |
| E-AC-3 | 600 | 0.09 | 0.57 |
| 7.1 | 75 | 0.06 | 0.46 |
| E-AC-3 with tools that ffmpeg cannot decode or reads otherwise | 300 | 0.06 | not compared |

The model found a real fault in `bbac3`: with enhanced coupling from the lowest band on, the masking formula looks one band too far, and a value of an earlier frame stood there. The sound would have depended on where a thread began.

One caution: the streams above were chosen to stay within full scale and away from the cases in the list. Streams far above full scale differ by a few steps more, because ffmpeg's numbers have 24 bits.

## Tools, and where they were seen

| Tool | Real streams | ffmpeg's encoders | Random streams |
|---|---|---|---|
| Dither | AC-3, E-AC-3 | yes | yes |
| Coupling | AC-3, E-AC-3 | yes | yes |
| Short blocks | AC-3 | no | yes |
| Gain words `dynrng` and `compr` | AC-3, E-AC-3 | no | yes |
| Skipped bytes | AC-3 | no | yes |
| Hybrid transform with vectors and all forms of gain adaptive quantization | E-AC-3 | no | yes |
| Spectral extension, with and without attenuation | E-AC-3 | no | yes |
| Exponent strategy for a whole frame | E-AC-3 | yes | yes |
| Fast gain codes in E-AC-3 | E-AC-3 | no | yes |
| Rematrixing (stereo) | **no** | yes | yes |
| Phase flags | **no** | no | yes |
| Delta bit allocation | **no** | no | yes |
| Finer levels for a mix (annex D and E) | **no** | yes | yes |
| Offsets for a block, for a channel (E-AC-3) | **no** | no | yes, model only |
| Enhanced coupling | **no** | no | yes, model only |
| Transient pre-noise processing | **no** | no | read, not done |
| More than 5.1 channels (dependent streams) | **no** | no | yes |
| Frames of 1, 2 or 3 blocks | **no** | no | yes |
| Layouts other than 5.1, dual mono | **no** | all but dual mono | yes |
| 44.1 and 32 kHz | **no** | yes | yes |

**Never seen in a real stream**: rematrixing, phase flags, delta bit allocation, the finer mix levels, offsets for a block and for a channel in E-AC-3, enhanced coupling, and transient pre-noise processing. Also no real stream with more or fewer channels than 5.1, with another rate than 48 kHz, or with short frames.

## Containers and hostile input

`bench/containers.py` packs an AC-3 and an E-AC-3 stream into MP4, fragmented MP4, MOV and Matroska, with and without pictures. In all 14 cases the output is equal to that of the bare stream. So it is for three Matroska files, made by the script itself, that leave out the first two or three bytes of every packet. A trimmed MP4 gives as many samples as with ffmpeg.

`ac3.fuzz` damages 94 small files: random frames with every tool, 5.1 with dependent streams, elementary streams and the same in MP4, MOV and Matroska. In three of four cases the check words are put right again, because otherwise the damage never gets past them. Half of the elementary streams go frame by frame through a decoder that keeps its state, and every sample must be a number. A fourth program starts the real tool on such files.

| | Inputs | Accepted | Slowest | Most memory |
|---|---|---|---|---|
| Three programs in memory, 3600 s each | 39.2 million: 29.4 million files, the others 63.4 million single frames | 15.9 million files | 0.039 s | 11.5 MB |
| The real tool, started for each file | 317,967 | 188,541 | 0.084 s | 3 MB |

No crash, no trap, no sample that is not a number, no file left behind after a refusal.

`bench/hostile.py` has files that ask for much with few bytes:

| File | Seconds | Memory | |
|---|---|---|---|
| 32 MB of sync words | 0.04 | 3 MB | refused |
| 32 MB of headers without frames | 0.13 | 3 MB | one good frame is decoded |
| a million frames of 16 bytes, which claim nine hours of 5.1 | 2.64 | 20 MB | silence, with a message |
| a frame and 2 GB of zeros | 0.76 | 3 MB | one frame |
| MP4 with a million chunks at the same place | 0.02 | 7 MB | refused |
| MP4 with a million empty packets | 0.03 | 10 MB | refused |

(The hour of damaged files was not running yet; the tests of other packages were.)

Limits: 8 million frames (71 hours), 9 frames that belong together, one rate for the whole file. Packet tables that name the same bytes again and again are refused, and those with mostly empty packets.

## What is refused

- Versions 9 and 10 (half and quarter sampling rates by custom) and rate code 3 of E-AC-3. This version of the standard reserves them.
- Streams whose bytes are swapped in pairs, transport streams, and AC-3 inside WAV.
- A change of the sampling rate within a file.

A second programme in a stream is left out with a message.

## Not known

- How it sounds. All comparisons are by numbers.
- Whether the noise in empty lines of the hybrid transform should be as loud as here or as in ffmpeg.
- What a Dolby decoder does in the cases of the list above. None was available.
- Streams from today's broadcasts and discs, and E-AC-3 with sound objects: no freely licensed one was found.
- Processors other than one kind of x86-64 with AVX2.

## Faults and surprises in Blood

- `r.at += take(d, mut r, 9) * 8` reads `r.at` before the call changes it, so the change is lost. No warning. The call has to stand in a `let` of its own.
- Without profiling rights `blood profile` still reports static counts, which pointed to overflow checks. The real cost was somewhere else entirely; `perf` as administrator showed it.
- No compiler fault was found.

## Sources and terms

| What | Terms |
|---|---|
| ETSI TS 102 366 V1.4.1 | Source of `libs/ac3/tables.blood` and `libs/ac3/tools/tables.json` |
| *Tears of Steel*, [5.1 sound](https://download.blender.org/demo/movies/ToS/) | CC BY 3.0 for the film; the file `copyright.txt` beside it names CC BY-ND 3.0 for the soundtrack |
| *Elephants Dream*, [5.1 sound](https://download.blender.org/ED/) and `ED_1024.avi` | CC BY 2.5 |
| *Big Buck Bunny*, 480p surround and "sunflower" version; *Sintel*, 720p | CC BY 3.0 |
| Netflix Open Content, [`gpac/ML_ddp_seg.mp4`](http://download.opencontent.netflix.com.s3.amazonaws.com/gpac/ML_ddp_seg.mp4) | CC BY 4.0, by the licence file in the same folder |
| ffmpeg 9.0.2, only run: the build in the package [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/) | GPL 3 by its own words (`ffmpeg -L`), the package around it BSD |
| Tones, sweeps and noise | generated with ffmpeg and `tools/make.py` |

Left alone because their terms are unclear: the FATE samples of FFmpeg, uploads at archive.org that are marked as free and are copies of commercial films, and ATSC A/52, whose site refused the download. No media is in the repository.

The source of ffmpeg, liba52 and other decoders was not read. Some guesses about *what to look for* in ffmpeg's behaviour came from general knowledge of the program; each one was only kept after an experiment had shown it.

## Repeating it

```
cd ac3
blood build ac3.main --release -o bbac3
blood build ac3.fuzz.main --release -o fuzz
blood test libs/ac3 --release

python3 bench/against.py ./bbac3 WORK SOURCE.wav NAME=STREAM.ac3 ... > against.json
python3 bench/synthetic.py ./bbac3 WORK 1 301 > synthetic.json
python3 bench/containers.py ./bbac3 WORK STREAM.ac3 STREAM.eac3
python3 bench/threads.py ./bbac3 WORK STREAM ... > threads.json
python3 tools/bins.py STREAM.eac3                       # QUIRK=1: with ffmpeg's vector table
bash tools/deviations.sh WORK
python3 bench/speed.py 10 out.jsonl "bbac3=./bbac3 decode h.ac3 -o NEW.wav" \
    "ffmpeg=ffmpeg -nostdin -v error -y -i h.ac3 -c:a pcm_s16le NEW.wav"
python3 bench/seeds.py SEEDS && bash bench/hour.sh ./bbac3 ./fuzz SEEDS OUT_DIR

python3 tools/tables.py STANDARD.txt tools/tables.json   # from pdftotext -layout
python3 tools/make_tables.py tools/tables.json > tables.blood
python3 tools/make_samples.py > samples.blood
```

The Python programs need numpy. `h.ac3` is an hour of 5.1: the sound of *Tears of Steel* five times, cut after 112,500 frames, or a minute of tones and noise sixty times. The raw results are in `libs/ac3/results/`.
