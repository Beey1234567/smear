# Opus in Blood: `bbopus`

28 and 29 December 2026. Blood v0.0.25, libopus 1.4 (opus-tools 0.2), ffmpeg 6.1.1 (all from Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 27 freely licensed clips.

## Answer

1. **All fixed checks pass**, for the decoder and for the encoder.
2. One hour of Opus becomes a WAV in 1.73 s (music, 128 kbit/s stereo) and 1.06 s (voice, 24 kbit/s mono): 6.9 and 8.1 times as fast as the quickest other command, `opusdec --no-dither`. The mark was 2.
3. The twelve official test vectors pass in stereo and in mono, and the range coder ends in the state of the encoder after every one of the 20,075 packets. 87 files of our own differ from libopus by at most 0.016 steps of 16 bit.
4. **The first version of this report said that no difference to libopus was found. That was wrong.** A file of 6 kbit/s from another machine differed by up to 12,853 steps. An encoder that has nothing to spend sends frames of one byte, and the decoder makes something up for them. There the RFC prescribes nothing, its listing and libopus 1.4 differ, and `bbopus` was equal to neither. It now does what libopus 1.4 does: that file is equal to the last bit, and so are 768 generated SILK files, and 755 with lost packets. [Made-up frames](#made-up-frames) has the details and what is left.
5. **The 80 ms that RFC 7845 names are not enough** to start in the middle of a stream: up to 216 steps (RMS) are left behind a joint. The CELT layer needs 400 ms; one second is used, and nothing is left of the difference. The SILK layer never settles while a voice sounds, however early one starts.
6. So the SILK layer is not cut at all: the exact state goes from block to block through two short steps. In two whole hours not one of 691 million samples differs from decoding in one piece.
7. 10 minutes of stereo WAV become Opus of 96 kbit/s in 0.56 s, 3.6 times as fast as the quickest setting of libopus and 8 times as fast as its default. The mark was 2. One core is enough to be level with that quickest setting.
8. Quality at 96 kbit/s against libopus with its default settings, by ViSQOL: 0.010 above in the median of 15 clips, worst clip 0.012 below; on 12 clips that were not used for tuning 0.035 above and 0.026 below.
9. **By PEAQ, the second meter, libopus is a little better**: -0.35 against -0.30 in the median, and up to 0.7 lower on single tonal clips. **Nobody has listened yet.**
10. The encoder uses the CELT layer only. At 32 kbit/s speech is 0.07 to 0.2 points (ViSQOL) worse than with libopus, which uses SILK there.
11. An hour of damaged files and packets: no crash, no hang, at most 30 MB.

| Check | Pass | Stop | Result |
|---|---|---|---|
| Official test vectors (RFC 8251) with the comparison of the RFC, and 80 own files against libopus | all pass | any left failing | 24 of 24 comparisons pass; 87 files, highest difference 0.0011 steps (RMS): pass. The SILK files with made-up frames failed at first, see below |
| The joints between parts: difference to decoding in one piece | below 1 step of 16 bit (RMS) near each joint | audible or growing | 0.0000 at 219 joints in seven kinds of files; two whole hours bit for bit: pass |
| Decode 1 hour, 4 cores, against the fastest single command | 2 times faster | below 1.2 | 6.9 and 8.1 times: pass |
| Encoder at 96 kbit/s stereo, 15 clips, ViSQOL against libopus with default settings, median and worst | at most 0.1 and 0.3 below | more than 0.3 and 0.7 below | 0.010 above and 0.012 below: pass |
| Encode 10 minutes, 4 cores, against the fastest libopus setting that is not worse | 2 times faster | below 1.2 | 3.6 times against the quickest setting of all, which is worse: pass |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal in 110 cases, 1 to 4 threads: pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | no crash, nothing over 0.05 s, at most 30 MB: pass |

## Commands

```
bbopus decode IN.opus|IN.webm|IN.mka -o OUT.wav      # 48000 Hz, 16 bit
      --format s16|s24|f32
bbopus encode IN.wav --bitrate 96k -o OUT.opus       # 32k to 256k
      --threads N                                    # the result does not depend on it
```

`decode` takes the Opus stream of an Ogg file, or the first Opus track of a WebM or Matroska file. It follows the pre-skip, the gain and the end of the header and of the last page, and joins streams that stand one after another in a file; the first one decides whether the WAV has one or two channels. `encode` takes WAV, RF64 or BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, one or two channels, 8000 to 192000 Hz; other rates than 48000 go through the filter of `bbresample`. Both print one line of JSON. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

`--bitrate` is the aim for usual sound. A frame gets more or less by need, as with libopus: the 15 clips came out between 85 and 115 kbit/s, 98.7 in the mean (libopus: 79 to 129, 99.3).

## The decoder against others

### Test vectors

`opus_compare` from the RFC, with the vectors of RFC 8251. It gives a quality in percent; anything from 0 passes.

| Vector | Stereo | Mono | Packets | Vector | Stereo | Mono | Packets |
|---|---|---|---|---|---|---|---|
| 01 | 99.9 | 98.4 | 2147 | 07 | 99.8 | 98.1 | 4186 |
| 02 | 100.0 | 96.2 | 1185 | 08 | 99.8 | 96.5 | 1247 |
| 03 | 100.0 | 96.7 | 998 | 09 | 99.8 | 98.1 | 1337 |
| 04 | 100.0 | 96.5 | 1265 | 10 | 99.8 | 97.7 | 1912 |
| 05 | 99.9 | 96.2 | 2037 | 11 | 99.8 | 98.4 | 553 |
| 06 | 99.8 | 96.5 | 1876 | 12 | 99.9 | 99.9 | 1332 |

The program of the RFC itself gets the same percentages in mono, because the vectors are stereo and are mixed down for that comparison. Vectors 02 to 04, SILK only, are equal to the last bit. In the others no sample is more than 1 step away. Each packet of the vectors carries the state of the encoder's range coder; it agrees after all of them.

### Own files

`against.py` makes 87 files with `opusenc` and ffmpeg's libopus: 6 to 510 kbit/s, frames of 2.5 to 60 ms and packets up to 120 ms, all bandwidths, mono and stereo, speech, music and low delay, constant and variable rate, with spare copies for lost packets. Both sides decode to 32 bit floating point, which leaves rounding and dither out.

| Difference in steps of 16 bit | |
|---|---|
| RMS, median of the files | 0.0001 |
| RMS, highest | 0.0011 |
| Largest single difference | 0.016 |
| Files with another length | 0 |

The last quarter of a file differs no more than the first. The SILK files among them are equal. But none of the 115,792 packets of these files has a frame of one byte or none, because no file has both a small and a constant rate. That is why this check could not show the fault described next.

The first run of this check looked bad: 12.9 steps in one file and more than 1 in a dozen. The decoder was right, and its joints were not; see below.

### Made-up frames

A decoder makes sound up when a packet is lost, and also when a frame has one byte or none. The second happens in whole files: at a small constant rate, in long silences (DTX), and at some changes of the mode. The standard leaves the sound open (RFC 6716, section 4.4).

**The file that showed it**: mono, 20 ms, 6 kbit/s constant, narrow band, SILK, 1,702 packets, loud dying tones. Packets are counted from 0, steps from the start of the packet at 48 kHz.

| | First difference | Largest |
|---|---|---|
| first `bbopus` against libopus 1.4 | packet 36, step 22 | 12,853 |
| first `bbopus` against the listing of the RFC (with RFC 8251) | packet 36, step 38 | 3,562 |
| the listing against libopus 1.4 | packet 36, step 22 | 10,735 |
| `bbopus` now against libopus 1.4 | none | 0 |

Packet 36 holds one frame of one byte and padding. It is the first of its kind after the decoder has heard background noise. All 1,046 frames that were really decoded were equal in `bbopus` and the listing, state and samples, and the only decoded frames that differed in libopus were those directly behind a gap, where the joint is smoothed. So `bbopus` had a fault of its own, *and* the listing and libopus 1.4 are not the same there.

The own fault: at the first good frame behind a gap the listing clears the memory of the noise filter, but only as many of the 16 places as the filter is long. In narrow and medium band that is 10, and the six latest values stay. `bbopus` cleared all. A second deviation, the rounding of the energy sums, did not matter in this file.

**Where libopus 1.4 is not the listing.** With both allowed, `bbopus` follows libopus:

| | Listing | libopus 1.4 |
|---|---|---|
| Noise in a SILK gap | full, whatever else sounds | less by twice the power of the noise that the made-up voice has already; often none |
| The noise itself | filtered signal without its drive, which is cut at 32 steps | with the drive, not cut |
| How loud the background is | a slow mean | falls at once when a quiet frame is 3 dB softer |
| Smoothing the joint behind the gap | before the noise is added | after it |
| Numbers that leave 32 bits in the SILK filters | not defined in C | held at the limit (the noise gain keeps the low bits) |
| Gap behind the CELT frame for a joint | SILK goes on | that CELT frame goes on |
| Such a CELT frame whose other half was lost | faded in | left out |
| CELT gap: when noise replaces the pitch | after 5 frames | after 100 ms, or at once if only one frame came since the last gap |
| Bands of that noise, when the empty packets name another bandwidth | theirs | that of the last real frame |
| Loudness of that noise | the background at once | sinks to it by 3 dB a frame |
| Background behind a gap | learned in long blocks only | in all, and the time of the gap counts, up to 400 ms |
| Overlap behind a CELT gap | folded, then the pitch filter taken out | the other way round |
| Fading of the pitch, per period | squared each time | the same factor each time |

In the CELT part the first `bbopus` had two faults against the listing as well: the last step of the pitch search was missing, so that every pitch was an even number, and the second candidate was chosen by another rule.

**How this was found.** The source of libopus was not read. The installed library was called through its public functions, at 8 kHz, where the output is the bare SILK signal, and its output was taken apart: the made-up voice, known from the listing, was subtracted, and the gain of the rest was measured frame by frame. *What to look for* came in part from general knowledge of how libopus has developed, and is no invention of this work. A rule was kept only if it fitted the output: with the rules for the gain all 656 made-up frames of the file came out without one wrong sample, without the one for the background 579 did not, and that one only works with a limit between 46,192 and 46,704 of 65,536 (3 dB is 46,396).

**The search** (`silk_search.py`): dying tones, chords, squares, sweeps and noise beyond full scale, clicks; 6 to 20 kbit/s; all three bandwidths; 10 to 60 ms; one and two channels; constant, variable, and with silences. In every second round of 192 files bandwidth, channels and rate change each half second. All against libopus 1.4 as 32 bit floating point; those with 10 % of the packets lost as 16 bit.

| | Files | that differ | Largest |
|---|---|---|---|
| settings stay | 768 | 0 | 0.04 (CELT; SILK 0) |
| settings stay, packets lost | 755 | 0 | 0 |
| settings change | 768 | 59, in 123 of 220,800 packets | 1,028 |
| settings change, packets lost | 708 | 79, in 166 packets | 202 |

Three of the rules above were found by files whose settings change: those for the CELT frames of joints, and the bands of the noise. All 266 packets that are more than 1.5 steps off are made-up CELT frames or lie at most two packets behind one.

`gap_search.py` does the same for CELT and hybrid files, with 3 to 60 % of the packets lost, noise in dB below the sound of libopus:

| | Files | bbopus, median | worst | the listing, median |
|---|---|---|---|---|
| hybrid | 428 | -114 | -88 | -40 |
| CELT | 1,008 | -80 | -27 | -17 |
| both in one file | 75 | -84 | -54 | -17 |
| hybrid with silences, no loss, largest step | 64 | 0.004 | 0.06 | |
| CELT with silences, no loss, largest step | 32 | 1.4 | 11 | |

**What is left** is in made-up CELT frames, also in the rows above where settings change. Their filter has up to 24 numbers, comes from single precision sums, and rings with tonal sound. Adding up the same sums from the other end moves `bbopus` by as much as -14 dB from itself in such a file. And the length of the filter hangs on a comparison: in three files looked at (the 1,028 is one of them) a value was within 0.2 % of the limit, 0.99991 against 1 in one case; forcing the filter to the length next to it brought the other two from 398 and 988 steps to 3 and 9. To be equal there one would have to add in the same order as libopus does.

With 10 % lost, `lost.py` compares ten usual clips with the undamaged sound: `bbopus` is within 0.7 dB of the RFC's program in all nine that can be compared. In the tenth, packets of 60 ms, `opus_demo` shortens lost packets.

In an Ogg file a page that is missing or fails its checksum becomes a gap of the length that the next page tells, up to 10 s; in WebM a step forward in the times does. If the packet behind the gap carries a spare copy of the frame before it, that is used. `opusdec` and ffmpeg leave such gaps out, so that the sound becomes shorter; tried with one damaged page in a file of 20 s: `bbopus` gave all 960,000 samples, `opusdec` 908,160 and ffmpeg 912,008.

## Joints

A block that starts in the middle of a stream begins with an empty decoder. The difference to decoding in one piece, in the 100 ms behind each joint, in steps of 16 bit (RMS), median and highest:

| Start before the joint | 0 ms | 80 ms | 200 ms | 400 ms | 1000 ms |
|---|---|---|---|---|---|
| CELT, 20 ms, 36 joints | 248 / 2271 | 16 / 207 | 0.21 / 3.2 | 0.0000 / 0.0033 | 0 / 0 |
| CELT, 2.5 ms | 490 / 9276 | 0.57 / 216 | 0.0000 / 1.3 | 0 / 0.0002 | 0 / 0 |
| CELT, packets of 60 ms | 0 / 567 | 0 / 83 | 0 / 1.3 | 0 / 0.0021 | 0 / 0 |
| CELT, mono | 173 / 2275 | 8.3 / 207 | 0.12 / 3.2 | 0.0002 / 0.0030 | 0 / 0 |
| Hybrid, 25 joints | 1.7 / 51 | 0.0000 / 2.1 | 0 / 0.0040 | 0 / 0 | 0 / 0 |
| SILK (with some hybrid frames) | 1.8 / 33 | 0.051 / 1.5 | 0 / 0.016 | 0 / 0.0001 | 0 / 0 |

What takes so long in the CELT layer is the energy of the bands, which is sent as a difference to the last frame and halves its error with each frame of 20 ms, and the pitch filter, which feeds back.

**The SILK layer is different.** The table shows it as it is now, with the exact state handed on. In the first version it started early like the other:

| Start before the joint | 80 ms | 1 s | 2 s | 4 s |
|---|---|---|---|---|
| Singing, 10 kbit/s: median, highest | 7.9 / 342 | 6.3 / 21 | 2.8 / 9.9 | 1.9 / 9.4 |
| Speech at 8 kHz: median, highest | 18 / 530 | 14 / 21 | 14 / 22 | 14 / 18 |

The decoder calculates in whole numbers and predicts a voice from its own rounded output, with a gain near one. A difference of one step in the state is enough to keep two decoders apart for good. So there is no start that is early enough, and four seconds are not better than one.

The way out is that a SILK packet can be *read* without the packets before it; only the last steps need the state. A block goes through four steps:

1. Read all packets: the symbols of both layers, the filters, the whole CELT layer (which begins a second early). In parallel.
2. Make the SILK samples. One block after another, with the state from the block before.
3. Middle and side to left and right, and twice the rate. Also in order.
4. Bring it to 48 kHz, add the layers, fade between modes, round, write. In parallel.

Step 2 takes about a quarter of the time of a SILK file, so four threads hardly wait for each other. Blocks are cut by time alone, 5 to 30 s long, never by the number of threads.

**CELT gaps need more than a second, too.** The first version was wrong here. The noise in a gap is as loud as the quietest sound of the last minutes, and during a silence only two or three real packets come in a second. In files with silences the sound behind a joint was off by up to 76 steps. None of the files above has such a silence. Now a block that has a CELT or hybrid frame to make up, in itself or in the second before it, goes on with the exact state of the block before, and so do the blocks up to 110 s before it. Nothing older can matter, because what is remembered as quiet rises by 2.4 dB a second. All other blocks still start on their own. A file with silences all through is therefore read in order.

## Speed

Seconds, median (lowest to highest) of 10 runs after a round of warm-up, the commands in turn, nothing else running, files in `/dev/shm` for all, the old output removed. "Voice" and "music" are clips one after another, repeated.

### Decode 1 hour to WAV

| | Music, 128 kbit/s stereo | against bbopus | Voice, 24 kbit/s mono | against bbopus | processor time | peak memory |
|---|---|---|---|---|---|---|
| **bbopus** | 1.73 (1.59 to 2.00) |  | 1.06 (0.87 to 1.23) |  | 6.6/3.8 s | 30 MB |
| bbopus, 1 thread | 5.97 (5.64 to 6.28) | 3.4 times | 3.28 (3.13 to 3.72) | 3.1 times | 6.0/3.3 s | 13 MB |
| opusdec `--no-dither` | 11.94 (11.65 to 12.32) | 6.9 times | 8.58 (8.15 to 9.22) | 8.1 times | 11.9/8.6 s | 13 MB |
| opusdec | 14.20 (13.19 to 16.55) | 8.2 times | 10.89 (10.04 to 11.33) | 10.3 times | 14.2/10.9 s | 13 MB |
| ffmpeg (its own decoder) | 15.46 (14.10 to 22.54) | 8.9 times | 13.16 (12.03 to 14.41) | 12.5 times | 19.2/16.7 s | 52 MB |
| ffmpeg with libopus | 20.04 (18.11 to 25.09) | 11.6 times | 17.93 (16.38 to 18.79) | 17.0 times | 23.5/21.5 s | 52 MB |

The output of `bbopus` and of ffmpeg's libopus has 16 bits without dither. `opusdec` adds dither unless told not to; without it is the faster command and the one compared with. The first three lines were measured again after the changes for made-up frames, the other three are from the day before.

An hour of speech with silences, where the blocks are read in order: `bbopus` 1.35 s (1.21 to 1.60), `opusdec --no-dither` 8.01 s (7.68 to 8.74), 5.9 times.

### Encode 10 minutes of stereo at 96 kbit/s

| | Music | against bbopus | Voice | against bbopus | processor time | peak memory |
|---|---|---|---|---|---|---|
| **bbopus** | 0.56 (0.50 to 0.63) | | 0.56 (0.51 to 0.61) | | 2.14/2.13 s | 35 MB |
| bbopus, 1 thread | 1.94 (1.74 to 2.13) | 3.5 times | 1.95 (1.77 to 2.04) | 3.4 times | 1.94/1.94 s | 13 MB |
| opusenc `--comp 0` | 2.10 (1.86 to 2.19) | 3.7 times | 2.03 (1.87 to 2.14) | 3.6 times | 2.10/2.03 s | 13 MB |
| opusenc `--comp 5` | 3.17 (3.02 to 3.32) | 5.6 times | 3.02 (2.95 to 3.19) | 5.4 times | 3.17/3.01 s | 13 MB |
| opusenc (default, 10) | 4.48 (4.23 to 4.80) | 8.0 times | 4.51 (4.26 to 4.68) | 8.0 times | 4.48/4.51 s | 13 MB |
| ffmpeg libopus, level 0 | 3.21 (2.97 to 5.24) | 5.7 times | 3.32 (2.89 to 6.08) | 5.9 times | 3.87/3.87 s | 52 MB |
| ffmpeg libopus | 6.49 (5.37 to 8.66) | 11.6 times | 6.81 (5.90 to 8.56) | 12.1 times | 6.84/6.90 s | 52 MB |

**Which setting of libopus is not worse?** Medians of the 15 clips at 96 kbit/s, quick copy of ViSQOL / PEAQ (mean of PEAQ), real rate:

| bbopus | `--comp 10` | `--comp 5` | `--comp 2` | `--comp 0` |
|---|---|---|---|---|
| 4.654 / -0.35 (-0.51), 98.7 | 4.641 / -0.30 (-0.39), 99.2 | 4.645 / -0.43 (-0.52), 95.8 | 4.639 / -0.48 (-0.78), 96.1 | 4.605 / -0.95 (-1.14), 88.5 |

By ViSQOL none of them reaches `bbopus`, by PEAQ the settings from 5 on are level or better. The quickest one is clearly worse by both; it was taken as the opponent all the same, because that is the harder comparison. Against `--comp 5` the lead is 5.4 to 5.6 times.

Peak memory below 13 MB is not resolved by the way it is measured. After the timing only the search for damaged pages in Ogg files and the length of gaps in WebM files were changed. ffmpeg's own encoder (`-c:a opus -strict -2`) took 15 s in a single run and was left out.

## Quality

Two meters, as for AAC (`docs/aac.md` says what each of them is deaf to): **ViSQOL** 3 in audio mode, 1 to 5, left and right measured alone and averaged; **PEAQ**, basic version, 0 is "no difference", -4 "very annoying". The fixed numbers are points of ViSQOL. All files were decoded with libopus. The program was cleaned up after this measurement; the final one gives the same values to four digits on the seven clips that were measured again, and the same with the quick copy on all 27.

### 96 kbit/s stereo: ViSQOL / PEAQ / real rate in kbit/s

| Clip | libopus | bbopus |
|---|---|---|
| applause | 4.59 / -0.30 / 106 | 4.57 / -0.31 / 102 |
| band | 4.58 / -0.38 / 106 | 4.58 / -0.35 / 106 |
| bells | 4.72 / -0.10 / 106 | 4.73 / -0.44 / 92 |
| castanets | 4.32 / -0.43 / 96 | 4.53 / -0.51 / 104 |
| drums | 4.65 / -0.45 / 92 | 4.66 / -0.50 / 85 |
| electronic | 4.69 / -0.23 / 80 | 4.70 / -0.16 / 88 |
| guitar | 4.72 / -0.87 / 129 | 4.72 / -1.28 / 112 |
| orchestra_loud | 4.59 / -0.86 / 91 | 4.59 / -1.06 / 86 |
| orchestra_quiet | 4.72 / -0.33 / 126 | 4.72 / -0.56 / 115 |
| piano | 4.70 / -0.15 / 111 | 4.71 / -0.30 / 101 |
| singing | 4.16 / -0.24 / 91 | 4.24 / -0.28 / 105 |
| speech_two | 4.52 / -0.12 / 87 | 4.56 / -0.11 / 102 |
| speech_woman | 4.32 / -0.15 / 79 | 4.35 / -0.14 / 93 |
| string_quartet | 4.71 / -1.26 / 106 | 4.71 / -1.63 / 100 |
| trumpet | 4.73 / 0.09 / 85 | 4.73 / -0.03 / 88 |
| **median** | 4.645 / -0.30 / 95.9 | 4.655 / -0.35 / 100.9 |
| **mean** | 4.580 / -0.39 / 99.3 | 4.605 / -0.51 / 98.7 |
| **lowest** | 4.160 / -1.26 / 78.7 | 4.238 / -1.63 / 85.2 |

### Clips that were not used for tuning

| Clip | libopus | bbopus |
|---|---|---|
| band2 | 4.58 / -0.32 / 106 | 4.60 / -0.28 / 108 |
| drums_funk | 4.64 / -0.27 / 92 | 4.65 / -0.29 / 92 |
| electronic2 | 4.70 / -0.28 / 92 | 4.70 / -0.29 / 91 |
| flute | 4.62 / -0.07 / 98 | 4.68 / -0.13 / 100 |
| marimba | 4.72 / -0.27 / 64 | 4.73 / -0.11 / 86 |
| orchestra_mountain | 4.54 / -0.34 / 91 | 4.51 / -0.41 / 81 |
| orchestra_slow | 4.72 / -1.12 / 109 | 4.71 / -1.83 / 92 |
| piano_sonata | 4.71 / -0.11 / 113 | 4.71 / -0.23 / 105 |
| quartet2 | 4.71 / -1.15 / 107 | 4.71 / -1.55 / 103 |
| singing_man | 4.55 / -0.10 / 89 | 4.64 / -0.09 / 98 |
| speech_man | 4.59 / -0.10 / 87 | 4.60 / -0.13 / 90 |
| speech_woman2 | 4.62 / -0.09 / 83 | 4.63 / -0.12 / 95 |
| **median** | 4.630 / -0.27 / 92.0 | 4.665 / -0.26 / 93.7 |
| **mean** | 4.641 / -0.35 / 94.2 | 4.656 / -0.46 / 95.2 |
| **lowest** | 4.537 / -1.15 / 63.7 | 4.511 / -1.83 / 81.0 |

### Other rates

Medians with the quick copy of ViSQOL (`libs/aac/bench/near_visqol.c`), PEAQ, and the mean real rate, 15 clips:

| Rate | libopus | bbopus | worst clip of bbopus against libopus, ViSQOL / PEAQ |
|---|---|---|---|
| 32 kbit/s stereo | 4.373 / -2.19 / 36.3 | 4.381 / -2.57 / 33.2 | -0.163 (orchestra quiet) / -1.49 (bells) |
| 64 kbit/s stereo | 4.597 / -0.72 / 68.9 | 4.561 / -0.78 / 65.9 | -0.090 (string quartet) / -0.85 (bells) |
| 128 kbit/s stereo | 4.669 / -0.11 / 131.0 | 4.662 / -0.19 / 131.4 | -0.015 (band) / -0.30 (guitar) |
| 192 kbit/s stereo | 4.718 / 0.05 / 195.0 | 4.723 / 0.01 / 196.9 | -0.002 (orchestra loud) / -0.09 (speech two) |
| 256 kbit/s stereo | 4.719 / 0.08 / 260.7 | 4.727 / 0.09 / 262.4 | -0.001 (orchestra loud) / -0.06 (speech two) |
| 48 kbit/s mono | 4.617 / -0.54 / 51.5 | 4.601 / -0.65 / 49.1 | -0.143 (speech woman) / -0.76 (bells) |
| 64 kbit/s mono | 4.661 / -0.23 / 68.9 | 4.673 / -0.33 / 65.3 | -0.087 (singing) / -0.49 (trumpet) |

### What the numbers do not say

- No person has listened.
- The numbers of the encoder were tuned with the first 15 clips and the same two meters. The second set confirms them, but comes from the same archives.
- PEAQ prefers libopus on tonal sound: guitar, string quartet, slow orchestra, bells. libopus gives such sound up to 129 kbit/s, `bbopus` up to 115.
- By ViSQOL the encoder of 2012 that comes with the RFC is already as good as today's libopus; by PEAQ it is much worse (castanets -1.72 against -0.37, bells -0.92 against -0.42, at the same constant rate). A single meter would have hidden that.

## Opt-in stereo WAV conversion in smear

With `SMEAR_USE=ours`, the command below selects a separate setting for a full 48 kHz, 16-bit stereo PCM WAV without filters or metadata to transfer. Standalone `bbopus`, AAC to Opus in WebM and other rates retain their existing settings.

```sh
SMEAR_USE=ours smear -y -i in.wav -c:a libopus -b:a 96k out.opus
python3 libs/opus/bench/stereo96.py ./smear --previous ./previous --runs 3
```

The encoder gives steady sounds a larger minimum share of the bits. In long blocks it compares the strongest band with the mean of the bands in log amplitude. As the difference rises from 36 to 60 dB, the encoder adds up to 22% of a normal frame's budget. This catches a single narrow peak that the average of 21 normalised bands misses. Within each long frame, peaks 18 to 30 dB above the local envelope receive progressively more bits, especially at high frequencies. The encoder scales these extra requests to fit the space left after the ordinary boosts within three quarters of the remaining frame budget. This prevents a group of loud tones from using all the bits before the highest bands are reached.

The script needs NumPy and FFmpeg. It generates 12 stereo signals of 4.8 seconds each. Each encoder takes one 57.6 s file, each decoder returns 2,764,800 samples per channel. The initial timings below are medians of three encodes on macOS arm64 with FFmpeg 9.0.2 and release builds, with other jobs on the machine. The follow-up change to peak allocation kept exactly the same packet sizes. A single check under load took 0.219 s with peak allocation, 0.236 s with the initial tuning and 0.784 s with FFmpeg. The rates include Ogg headers.

| Encoder | Seconds | Bytes | kbit/s |
|---|---:|---:|---:|
| Previous native (fbca71b) | 0.0666 | 674087 | 93.62 |
| Initial tuning (a9d6e28) | 0.0567 | 729791 | 101.36 |
| FFmpeg libopus | 0.3590 | 851687 | 118.29 |

Input to decoded signal-to-noise ratio in dB, both channels together, decoded by FFmpeg. The tuned encoder improved 11 of 12 signals over the previous version at 8.3% greater size. Peak allocation closed the largest gaps with libopus on the sweep and simultaneous tones. The largest remaining deficit on these signals was 1.62 dB on the synthetic voiced sound. The measurements do not establish perceptual parity. The default rule continues to prefer FFmpeg.

| Signal | Previous | Initial tuning | Peak allocation | FFmpeg |
|---|---:|---:|---:|---:|
| single | 43.33 | 50.51 | 50.50 | 41.65 |
| opposed | 39.37 | 46.75 | 46.77 | 41.73 |
| sweep | 18.57 | 23.44 | 39.87 | 37.97 |
| multiple | 24.11 | 26.36 | 37.17 | 36.98 |
| pink | 7.15 | 7.75 | 7.75 | 8.38 |
| brown | 16.29 | 17.13 | 17.13 | 13.76 |
| hum | 26.50 | 26.90 | 26.90 | 22.56 |
| buzz | 31.41 | 30.10 | 30.10 | 29.00 |
| voiced | 19.90 | 20.12 | 20.12 | 21.74 |
| hiss | 3.98 | 4.46 | 4.46 | 5.16 |
| impacts | 10.08 | 10.62 | 10.62 | 10.09 |
| mixed | 13.93 | 14.48 | 14.48 | 13.44 |

## How the encoder works

Written from the text of the RFC, with the order of the symbols from its listing. The choices are our own unless the code says otherwise. Newer versions of libopus and ffmpeg's encoder were not read. Two ideas are not new, though: that tones need more bits was seen in the sizes of libopus's packets, and that bands above an envelope need more is known in general to be done there, too. The rules and numbers for both were made and tuned here.

The sound is cut into parts of 4.8 s. Each part, for all its frames of 20 ms:

1. finds the pitch and takes it out where that pays;
2. looks for attacks: energy in steps of 0.8 ms above what was just heard. There, eight short blocks are used instead of a long one;
3. transforms, and measures the energy of 21 bands;
4. decides how many bytes the frame gets: more for attacks, for tones (their lines are few and large), and for a pitch;
5. codes it. Bands that stand above their neighbours get extra bits.

A part knows nothing of its neighbours. Its first frame gives the energies without a prediction and its last frame does without the pitch filter, so that the state of the decoder's filter is known. The pages of the Ogg file have a fixed number of packets, so only the place in the file has to go from part to part.

What moved the numbers (quick ViSQOL median, PEAQ median and mean, all at about 95 kbit/s):

| Step | ViSQOL | PEAQ median | PEAQ mean |
|---|---|---|---|
| First version, every frame the same size | 4.656 | -0.40 | -0.70 |
| Without the pitch filter | 4.655 | -0.86 | -1.11 |
| Extra bits for bands that stand out | 4.652 | -0.49 | -0.73 |
| The same with more in the lowest bands and little above 5 kHz, bytes by need | 4.648 | -0.33 | -0.50 |
| Final | 4.654 | -0.35 | -0.51 (98.7 kbit/s) |

Left out because the numbers did not ask for it: SILK and hybrid frames, frames of other lengths, a search over several angles for the stereo image.

`BBOPUS_KNOBS="name=value ..."` changes the encoder's numbers for experiments; nothing checks them.

## Are the files right?

- Decoded by `bbopus`, libopus and ffmpeg's own decoder, the files of the encoder agree to 0.001 dB in their distance to the source.
- The length is exact to the sample, tested from 1 sample to an hour and at eight sampling rates; there is no shift against the source.
- The bytes for 1, 2, 3 and 4 threads are equal in 110 cases: the 15 clips encoded at two rates and decoded, files of libopus with SILK, hybrid and short CELT frames, an hour of Ogg and of WebM, ten minutes with silences, and the file that showed the fault. The 10 minutes of WAV of the first round were not encoded again; the encoder has not changed.

## Damaged and hostile input

`opus.fuzz` damages 127 small files (all modes of libopus, frames of 2.5 to 60 ms, `bbopus`, Ogg, WebM and Matroska, two streams in a file, a file with pictures, WAV in four formats) and single packets. In three of four damaged Ogg files the checksums are put right again, because otherwise the damage never gets past them. Packets are fed to a decoder that keeps its state, with changes between modes and gaps in between, and every sample must be a number.

- **One hour, nothing found:** 2.53 million files in memory (1.30 million of them accepted), 254 million packets (233 million good enough to give sound), and 176,545 files for which the real program was started. The slowest input took 0.05 s, the most memory was 30 MB.
- After that hour one line was changed, the length of gaps in WebM files. The changed program ran for ten more minutes: 486,000 files, 48.7 million packets and 36,513 runs of the real program, again without a fault.
- After the changes for made-up frames ten more minutes with the final program, and with ten new files that lead there: 384,477 files, 40.2 million packets and 22,705 runs of the real program, no fault, 0.08 s for the slowest, 36 MB at most.
- **What the check for faults did not call one:** in the first of these runs the memory rose to 170 MB instead of 30. The new way to hand the state from block to block kept 65 KB for each block, 129 MB for a file of three hours. It is repaired; three hours of silences take 40 MB.
- **Files made by hand found what the random ones did not.** 65 MB full of false page starts took 40 s, since for each of them a checksum over 64 KB was calculated. Such a file is refused now. And a file whose last pages do not say where they end lost everything behind the last page that does.

Files made by hand (`hostile.py`), output to `/dev/null`:

| Input | Size | Result |
|---|---|---|
| seven million packets of one byte (nothing to say) | 14.8 MB | done, 2.49 s |
| nine million packets | 19.3 MB | more than 8000000 packets, 0.12 s |
| packets of 120 ms of silence, one byte each, 3 days | 6.3 MB | done, 3.73 s |
| a million empty packets of 2.5 ms behind one of SILK | 2.1 MB | done, 2.60 s |
| pages that each jump ten seconds | 0.1 MB | done, 0.48 s |
| a hundred thousand streams | 12.0 MB | done, 0.22 s |
| one packet over 1000 pages | 65.3 MB | done, 0.04 s |
| 64 MB of page starts | 65.0 MB | too many damaged pages, 0.01 s |
| granule positions at the limit | 0.0 MB | done, 0.00 s |
| a WAV file that claims 2^63 bytes | 0.0 MB | the file is cut off: the data chunk should have 9223372036854775808 bytes, 1000 are there, 0.00 s |
| a WAV file at 8001 Hz | 2.0 MB | done, 0.14 s |
| a WAV file at 191999 Hz | 8.0 MB | done, 0.06 s |

A list of packets needs 16 bytes for each, and at most 8 million packets are accepted: 44 hours of 20 ms.

## What is refused

- `decode`: more than two channels, channel tables other than the plain order, headers of another version, files without Opus, more than 8 million packets.
- `encode`: more than two channels, rates outside 8000 to 192000 Hz, bit rates outside 32 to 256 kbit/s, WAV without sound or with compressed sound.
- Opus in MP4 and in MPEG-TS is not read. Raw packets are read by `opus.vector` only.

A packet that breaks a rule of the RFC does not stop decoding: its time is filled like that of a lost one, and `bad_packets` in the output counts it. A packet whose length cannot be known is left out and counted too.

## Sources and licences

- RFC 6716 (text and source listing), RFC 8251, RFC 7845, RFC 3533. The listing is part of the standard and stands under a BSD licence with three clauses.
- **These files follow the listing closely** and name the parts they follow; the copyright notice stands in `libs/opus/tables.blood`: `tables.blood` (all tables, written by `tools/tables.py`), `silk_read`, `silk_lsf`, `silk_voice`, `silk_loss`, `silk_up`, `silk`, `share`, `bands`, `celt`, `celt_loss`, `decoder`; in the encoder the pitch search in `look` and the energies, the choice of the resolution and the spreading in `press`.
- Our own: the range coder in the form used here, the counting of pulse vectors by one table, the transform, the search for pulses, attacks, the division of bits between frames and bands, all containers, and the work on several cores.
- No source of newer libopus, opus-tools or ffmpeg was read. Their programs were run for comparison. For made-up frames the behaviour of libopus 1.4 was measured and followed, see [there](#made-up-frames).

### Comparison tools and data

- The decoder results use a repeat run of the [official Opus test vectors](https://opus-codec.org/testvectors/).
- The original ViSQOL build uses the Apache 2.0 model and the NEON_2_SSE header for TensorFlow Lite. The later estimates used the fast approximation. The [AAC report](aac.md) describes the ViSQOL build.

The comparison tools include GstPEAQ (LGPL) and Bazel (Apache 2.0). The codec follows RFC 6716. Its notice appears in [tables.blood](../libs/opus/tables.blood).

## What is not known

- How the encoder sounds to people.
- Other processors, macOS and Windows: not tried. The CELT layer and the encoder calculate in floating point; the same program gives the same bytes, but a program built for another kind of processor may give others in the last digit.
- Files recorded by browsers. WebM was tested as ffmpeg writes it, and the filling of gaps by time with packets taken out of such files (18 single ones, then 9 times six in a row): the length stays, where ffmpeg's output is 17,000 and 52,000 samples shorter.
- Whether a SILK encoder of our own would help below 32 kbit/s. libopus is better for speech there.
- Real streams with changes of the mode in every packet, beyond the official vectors.
- Newer versions of libopus than 1.4. What they do with made-up frames was not compared.

## Blood

No fault was found in Blood 0.0.25. Three things cost time or are worth knowing:

- `Vec` has no `resize` except for bytes, so buffers that shrink and grow keep their own fill marks.
- `if x { slice } else { b"" }` as an argument is refused, because the second branch is a fixed array and not a slice.
- Reductions of floating point numbers are not made parallel by the compiler, rightly; sums of products need `std.simd` by hand.

## Clips

The first 15 clips are those of `docs/aac.md`, with sources and licences there. The second set, fetched by `more_clips.py`:

| Clip | Source | Licence |
|---|---|---|
| band2 | Wikimedia Commons, Pop RockBrit (exploration guitares et sax).flac | CC BY-SA 4.0 (Claude Reid) |
| drums funk | https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0.zip | CC BY 4.0 (Groove MIDI Dataset, Google) |
| electronic2 | archive.org, yarn014 | CC BY 4.0 (Chump Change) |
| flute | https://theremin.music.uiowa.edu/MISflute.html | free for any project, without restrictions (University of Iowa Electronic Music Studios) |
| marimba | https://theremin.music.uiowa.edu/MISmarimba.html | free for any project, without restrictions (University of Iowa Electronic Music Studios) |
| orchestra mountain | archive.org, musopen-dvd-in-lossless-flac-format | public domain mark (Musopen) |
| orchestra slow | archive.org, musopen-dvd-in-lossless-flac-format | public domain mark (Musopen) |
| piano sonata | archive.org, MusopenCollectionAsFlac | public domain mark (Musopen) |
| quartet2 | archive.org, MusopenCollectionAsFlac | public domain mark (Musopen) |
| singing man | https://zenodo.org/api/records/1193957/files/VocalSet.zip/content | CC BY 4.0 (VocalSet, J. Wilkins and others) |
| speech man | http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip | Simplified BSD (TSP speech database, P. Kabal, McGill University) |
| speech woman2 | http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip | Simplified BSD (TSP speech database, P. Kabal, McGill University) |

Checksums are in `libs/opus/results/more-clips.json`. The sounds are not in the repository. The test vectors are those of the [Opus project](https://opus-codec.org/static/testvectors/opus_testvectors-rfc8251.tar.gz).

## Repeating it

```
blood build opus.main --release -o bbopus
blood build opus.vector.main --release -o vector
blood build opus.fuzz.main --release -o fuzz
blood test libs/opus --release

# The listing of the RFC, and its tables
grep '^\ \ \ ###' rfc6716.txt | sed -e 's/...###//' | base64 -d | tar xz
python3 libs/opus/tools/tables.py opus-rfc6716

python3 libs/aac/bench/clips.py CLIPS && python3 libs/opus/bench/more_clips.py MORE
python3 libs/opus/bench/vectors.py ./vector OPUS_COMPARE VECTOR_DIR libs/opus/results/vectors.json
python3 libs/opus/bench/against.py ./bbopus CLIPS libs/opus/results/against.json
python3 libs/opus/bench/joints.py ./bbopus CLIPS libs/opus/results/joints.json HOUR.opus ...
python3 libs/opus/bench/lost.py ./vector OPUS_DEMO CLIPS libs/opus/results/lost.json
python3 libs/opus/bench/silk_search.py ./vector ./bbopus libs/opus/results/silk-search.json 1536 20000
python3 libs/opus/bench/gap_search.py ./vector OPUS_DEMO ./bbopus libs/opus/results/gap-search.json 1536
python3 libs/opus/bench/threads.py ./bbopus CLIPS libs/opus/results/threads.json
python3 libs/opus/bench/quality.py CLIPS out.json 96 "libopus=opusenc --quiet --bitrate KBITS IN OUT" "bbopus=./bbopus encode IN --bitrate KBITSk -o OUT"
python3 libs/opus/bench/near.py CLIPS 32,64,192 ...                     # the quick meter, for tuning
python3 libs/opus/bench/speed.py 10 out.jsonl "NAME=COMMAND with NEW.wav or NEW.opus" ...
bash libs/opus/bench/seeds.sh ./bbopus CLIPS SEEDS && python3 libs/opus/bench/gap_seeds.py SEEDS
bash libs/opus/bench/hour.sh ./bbopus ./fuzz SEEDS OUT_DIR
python3 libs/opus/bench/hostile.py ./bbopus libs/opus/results/hostile.json
```

`OPUS_COMPARE` and `OPUS_DEMO` are the programs of the listing; `opus_demo` was built with the changes of RFC 8251 put in by hand. The exact commands behind the speed tables stand in the raw results in `libs/opus/results/`.
