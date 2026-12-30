# AAC in Blood: `bbaac`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1, fdkaac 1.0.0 with libfdk-aac 2.0.2, faac 1.30, FAAD2 2.11.1 (all from Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), 15 freely licensed clips.

## Answer

1. **The fixed checks pass**, for the encoder and for the decoder, with one exception: a clip with 4 s of digital silence misses the bit rate.
2. 10 minutes of stereo WAV become an M4A of 128 kbit/s in 0.46 to 0.49 s: 5 times faster than the quickest other command of comparable quality (fdkaac in its quick mode), 10 to 12 times faster than fdkaac, 17 times faster than ffmpeg's fast setting and 33 to 40 times faster than its default. The mark was 3.
3. **It does not need the four cores for that:** on one core it is still quicker than all the others.
4. Quality at 128 kbit/s, median of 15 clips: ViSQOL 4.660, ffmpeg's default 4.602, fdkaac 4.397. PEAQ says -0.38, ffmpeg -1.05, **fdkaac -0.24: by that meter fdkaac is better**. No clip is more than 0.01 (ViSQOL) or 0.10 (PEAQ) below ffmpeg.
5. **Nobody has listened yet.** Much of the sound above 11 kHz is noise of the right loudness. Both meters accept that; six pairs of clips are ready for ears.
6. Where the parts of the cores meet, the error is the same as elsewhere. ffmpeg cut into four parts and joined has a gap of 1024 samples at each joint.
7. An hour of M4A is decoded in 0.61 s, 9 times faster than with ffmpeg; the mark was 2. The samples equal those of ffmpeg's decoder to 0.03 steps of 16 bit. The delay is taken from the edit list or from iTunes' item `iTunSMPB`; the item was added after a check from outside found it ignored.
8. The first hour of damaged files failed: it found a crash in the encoder, one in ten million inputs. It was repaired, and a new full hour found nothing.
9. Temporal noise shaping was built, brought nothing measurable and was left out. At 192 kbit/s and more the lead over ffmpeg is gone by ViSQOL (castanets 0.19 lower).

## Against the fixed numbers

| Check, part 1 | Pass | Stop | Result |
|---|---|---|---|
| Valid files: ffmpeg and FAAD2 decode all without a message; length exact; bit rate within 3 % | all | any left wrong | 168 files: no message, all lengths exact in the file: pass. Bit rate: 14 clips within 2.1 %, **the trumpet 17 % below** because of 4 s of digital silence, left so on purpose (see below) |
| Quality at 128 kbit/s stereo, median, against ffmpeg's default | at most 0.1 below | more than 0.3 below | 0.06 above (ViSQOL), 0.66 above (PEAQ): pass |
| Worst single clip against the same | at most 0.3 below | more than 0.7 below | 0.01 below (ViSQOL), 0.10 below (PEAQ), both quiet orchestra: pass |
| WAV to M4A, 10 minutes, 4 cores, against the fastest single command whose quality is not below | 3 times faster | below 1.5 | 4.8 and 5.2 times against `fdkaac -a 0`: pass. Against `faac`, which is worse on both meters, 3.9 and 4.1 |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal in all 168 files: pass |

| Check, part 2 | Pass | Stop | Result |
|---|---|---|---|
| Decoded samples against ffmpeg's decoder, files from three encoders | below 1 step of 16 bit (RMS) | audible or growing difference | at most 0.03 steps in 159 files from ffmpeg, fdkaac, faac and `bbaac`, no sample more than 1 away, not growing: pass |
| M4A to WAV, 1 hour, 4 cores, against ffmpeg | 2 times faster | below 1.2 | 8.8 and 8.9 times: pass |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault | first hour: one crash (a trap, no memory fault), repaired; second hour: none, at most 16 MB, and 97 MB for headers made by hand: pass |

## Commands

```
bbaac encode IN.wav --bitrate 128k -o OUT.m4a      # 48k to 256k, mono or stereo, 44.1 or 48 kHz; default 128k
bbaac decode IN.m4a -o OUT.wav                     # AAC-LC, mono or stereo, 8 to 96 kHz, to WAV with 16 bits
      --threads N                                  # the result does not depend on it
```

Input of `encode`: WAV, RF64 or BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point. Input of `decode`: the first sound track of an MP4, M4A or MOV file, also with pictures beside it or in fragments. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

## Quality

Two meters were set up before the encoder was written, because they fail in different ways:

- **ViSQOL** 3 in audio mode (Google, built from source): 1 to 5, more is better. It mixes to mono, so left and right are measured alone and averaged. It looks at loudness in 32 bands and hardly at fine structure, so it forgives noise in place of the real high tones and punishes missing ones.
- **PEAQ**, basic version (ITU-R BS.1387, GstPEAQ): 0 is "no difference", -4 is "very annoying". It hears both channels, looks at noise against masking, and is strict with noise substitution.

The fixed numbers are read as points of ViSQOL. PEAQ is there so that tuning for one meter cannot hide a loss.

### The meters on known files

Five clips (woman, castanets, piano, band, applause), median:

| File | ViSQOL | PEAQ |
|---|---|---|
| untouched copy | 4.73 | 0.21 |
| ffmpeg AAC, 320 kbit/s | 4.71 | -0.08 |
| ffmpeg AAC, 32 kbit/s | 1.79 | -2.90 |
| nothing above 7 kHz | 2.05 | -1.45 |
| nothing above 3.5 kHz | 1.80 | -2.78 |

### 128 kbit/s stereo, every clip

ViSQOL / PEAQ:

| Clip | bbaac | ffmpeg, default | ffmpeg, `-aac_coder fast` | fdkaac | faac | bbaac against ffmpeg |
|---|---|---|---|---|---|---|
| applause | 4.59 / -0.38 | 4.37 / -1.16 | 4.26 / -1.10 | 4.15 / -0.63 | 4.49 / -0.87 | +0.22 / +0.77 |
| band | 4.66 / -0.53 | 4.60 / -1.26 | 4.51 / -1.03 | 4.39 / -0.58 | 4.60 / -0.96 | +0.06 / +0.74 |
| bells | 4.72 / -0.03 | 4.72 / -0.18 | 4.72 / -0.24 | 4.72 / 0.02 | 4.72 / -0.96 | -0.00 / +0.15 |
| castanets | 4.30 / -0.54 | 4.21 / -1.05 | 4.13 / -0.83 | 3.75 / -0.24 | 4.30 / -0.49 | +0.09 / +0.50 |
| drums | 4.63 / -0.58 | 4.38 / -1.06 | 4.32 / -0.84 | 4.17 / -0.72 | 4.51 / -0.86 | +0.25 / +0.48 |
| electronic | 4.71 / 0.11 | 4.65 / -0.42 | 4.59 / -0.21 | 4.52 / 0.11 | 4.63 / -0.74 | +0.06 / +0.53 |
| guitar | 4.68 / -1.62 | 4.66 / -2.15 | 4.69 / -1.49 | 4.70 / -1.11 | 4.64 / -1.51 | +0.02 / +0.53 |
| orchestra loud | 4.64 / -0.78 | 4.54 / -1.69 | 4.48 / -1.54 | 4.40 / -1.05 | 4.50 / -1.14 | +0.10 / +0.92 |
| orchestra quiet | 4.70 / -0.34 | 4.71 / -0.24 | 4.68 / -0.60 | 4.71 / -0.18 | 4.70 / -0.66 | -0.01 / -0.10 |
| piano | 4.66 / -0.15 | 4.61 / -0.54 | 4.59 / -0.92 | 4.68 / -0.32 | 4.36 / -1.09 | +0.05 / +0.38 |
| singing | 4.23 / -0.23 | 4.07 / -0.17 | 4.02 / -0.12 | 3.85 / -0.02 | 4.08 / -0.60 | +0.16 / -0.06 |
| speech two | 4.43 / -0.46 | 4.26 / -1.01 | 4.26 / -1.19 | 4.33 / 0.01 | 4.35 / -0.43 | +0.17 / +0.56 |
| speech woman | 4.34 / -0.09 | 4.14 / -0.30 | 4.15 / -0.09 | 4.08 / 0.05 | 4.16 / -0.34 | +0.20 / +0.21 |
| string quartet | 4.68 / -1.01 | 4.66 / -1.43 | 4.65 / -1.32 | 4.69 / -0.91 | 4.38 / -1.84 | +0.02 / +0.41 |
| trumpet | 4.70 / -0.14 | 4.70 / -1.81 | 4.69 / -0.81 | 4.72 / 0.13 | 4.64 / -2.12 | +0.00 / +1.67 |
| **median** | **4.660 / -0.38** | **4.602 / -1.05** | **4.513 / -0.84** | **4.397 / -0.24** | **4.497 / -0.87** | +0.059 / +0.66 |
| lowest | 4.23 / -1.62 | 4.07 / -2.15 | 4.02 / -1.54 | 3.75 / -1.11 | 4.08 / -2.12 | |

### Other rates

Median ViSQOL / PEAQ, and in brackets the lowest clip:

| Rate | bbaac | ffmpeg, default | ffmpeg, `-aac_coder fast` | fdkaac | faac | worst clip of bbaac against ffmpeg |
|---|---|---|---|---|---|---|
| 64 kbit/s mono | 4.650 / -0.44 (4.25 / -1.81) | 4.595 / -1.33 (3.95 / -3.85) | 4.475 / -1.42 (3.92 / -3.68) | 4.251 / -0.77 (3.42 / -1.68) | 4.503 / -1.12 (3.95 / -3.90) | +0.00 (bells) / +0.21 (bells) |
| 96 kbit/s stereo | 4.631 / -1.01 (4.25 / -3.45) | 4.439 / -1.89 (3.87 / -3.38) | 4.277 / -1.81 (3.55 / -3.01) | 4.255 / -0.85 (3.49 / -2.24) | 4.481 / -1.59 (4.02 / -3.53) | -0.02 (orchestra quiet) / -0.55 (guitar) |
| 128 kbit/s stereo | 4.660 / -0.38 (4.23 / -1.62) | 4.602 / -1.05 (4.07 / -2.15) | 4.513 / -0.84 (4.02 / -1.54) | 4.397 / -0.24 (3.75 / -1.11) | 4.497 / -0.87 (4.08 / -2.12) | -0.01 (orchestra quiet) / -0.10 (orchestra quiet) |
| 192 kbit/s stereo | 4.680 / -0.24 (4.44 / -0.39) | 4.681 / -0.37 (4.39 / -1.10) | 4.661 / -0.25 (4.13 / -0.74) | 4.592 / 0.01 (4.08 / -0.21) | 4.565 / -0.31 (4.13 / -0.69) | -0.19 (castanets) / -0.21 (speech woman) |

Real bit rates (kbit/s, mean of the clips): 64 mono: bbaac 63.3, ffmpeg, default 64.3, ffmpeg, `-aac_coder fast` 65.2, fdkaac 64.3, faac 68.8; 96 stereo: bbaac 94.9, ffmpeg, default 96.1, ffmpeg, `-aac_coder fast` 96.2, fdkaac 96.5, faac 101.9; 128 stereo: bbaac 126.5, ffmpeg, default 129.0, ffmpeg, `-aac_coder fast` 128.7, fdkaac 128.5, faac 134.9; 192 stereo: bbaac 189.6, ffmpeg, default 194.3, ffmpeg, `-aac_coder fast` 192.4, fdkaac 192.6, faac 198.7.

### What the numbers do not say

- No person has listened. Six clips (castanets, two talkers, singing, band, applause, guitar) of 10 s each, as source, `bbaac` and ffmpeg, are made by `libs/aac/bench/listen.sh` and are kept outside the repository. Above 11 kHz much of the sound is noise with the right loudness; whether that is noticed is a question for ears.
- The encoder's numbers were tuned with the same 15 clips and the same two meters. On other sounds the lead over ffmpeg may be smaller.
- From 96 kbit/s on fdkaac has the better PEAQ values. By that meter it is the best encoder here.
- ViSQOL's lead over fdkaac comes from bandwidth: fdkaac stops at about 17 kHz at 128 kbit/s, `bbaac` goes to 20 kHz.

## Speed

Seconds, median (lowest to highest) of 10 runs after a round of warm-up, the commands in turn, nothing else running, files in memory (`/dev/shm`) for all, the old output removed. "Voice" and "music" are the clips one after another, repeated.

### WAV to M4A, 10 minutes, stereo, 48 kHz, 128 kbit/s

| | Voice | against bbaac | Music | against bbaac | processor time | peak memory |
|---|---|---|---|---|---|---|
| **bbaac** | 0.46 (0.39 to 0.58) |  | 0.49 (0.43 to 0.53) |  | 1.73/1.87 s | 39 MB |
| fdkaac | 4.35 (4.12 to 4.70) | 9.5 times | 5.86 (5.21 to 6.08) | 12.0 times | 4.35/5.86 s | 13 MB |
| fdkaac `-a 0` | 2.19 (2.08 to 2.31) | 4.8 times | 2.54 (2.24 to 2.75) | 5.2 times | 2.19/2.53 s | 13 MB |
| ffmpeg, default | 18.32 (15.92 to 19.52) | 40.2 times | 16.33 (14.23 to 16.99) | 33.5 times | 18.65/16.46 s | 53 MB |
| ffmpeg, `-aac_coder fast` | 7.60 (6.15 to 8.07) | 16.7 times | 8.15 (7.07 to 8.55) | 16.7 times | 7.73/8.19 s | 53 MB |
| ffmpeg, fast, without its four tools | 6.88 (6.58 to 7.42) | 15.1 times | 7.34 (6.19 to 7.75) | 15.1 times | 6.90/7.42 s | 53 MB |
| faac | 1.89 (1.72 to 1.97) | 4.1 times | 1.91 (1.73 to 1.98) | 3.9 times | 1.89/1.91 s | 13 MB |
| bbaac, 1 thread | 1.56 (1.39 to 1.64) | 3.4 times | 1.67 (1.57 to 1.70) | 3.4 times | 1.56/1.67 s | 19 MB |

No other command reaches the ViSQOL value of `bbaac`. By PEAQ only fdkaac in its normal mode is better, and `bbaac` is 9.5 and 12 times faster than that. Its quicker mode (`-a 0`; 4.38 and -0.44 with the quick meter) is a little below `bbaac` on both meters; it was taken as the opponent for the fixed number all the same, because that is the harder comparison. ffmpeg without its four tools is clearly worse (4.38 and -1.69). `faac` is the quickest of the others; its files are 5 % larger than asked and worse on both meters.

All programs were slower in this round than in others on the same machine: an earlier build of `bbaac` took 0.38 and 0.39 s and ffmpeg's default 15.4 and 11.7 s, with nearly the same ratios (5.5 against `fdkaac -a 0`).

### ffmpeg in four parts

| | Voice | against bbaac | Music | against bbaac | processor time | peak memory |
|---|---|---|---|---|---|---|
| **bbaac** | 0.43 (0.40 to 0.47) |  | 0.48 (0.43 to 0.69) |  | 1.62/1.79 s | 39 MB |
| ffmpeg fast, four parts at once, joined | 2.61 (1.95 to 4.16) | 6.1 times | 2.56 (1.97 to 4.00) | 5.3 times | 7.08/7.53 s | 53 MB |
| ffmpeg default, four parts at once, joined | 5.04 (4.89 to 6.19) | 11.8 times | 4.74 (3.72 to 5.21) | 9.8 times | 17.27/15.34 s | 54 MB |

These files are not right. Each part brings its own delay, so the joined sound is 4096 samples (85 ms) too long, the later parts come 2048, 3072 and 4096 samples late, and there is a gap at each joint. Around the joints the difference to the source is as loud as the sound itself.

### M4A to WAV, 1 hour, stereo, 48 kHz, 128 kbit/s

| | Voice | against bbaac | Music | against bbaac | processor time | peak memory |
|---|---|---|---|---|---|---|
| **bbaac** | 0.61 (0.54 to 0.65) |  | 0.61 (0.56 to 0.68) |  | 2.35/2.37 s | 13 MB |
| ffmpeg | 5.40 (3.95 to 9.54) | 8.8 times | 5.42 (3.81 to 7.50) | 8.9 times | 5.96/6.06 s | 54 MB |
| ffmpeg `-threads 1` | 6.38 (4.08 to 9.53) | 10.4 times | 6.44 (3.73 to 8.50) | 10.6 times | 6.76/6.83 s | 55 MB |
| bbaac, 1 thread | 2.18 (1.95 to 2.71) | 3.6 times | 2.32 (2.07 to 2.51) | 3.8 times | 2.17/2.32 s | 13 MB |

ffmpeg's decoder takes one core whatever is asked; the output of 690 MB is part of the time on both sides.

## Joints

`bbaac` encodes parts of 256 frames (5.5 s). A part reads five frames before and one after it, so windows, noise limits and the choice of tools are the same as if the whole sound were encoded at once. The bit reservoir would be a joint that can be heard: a part must know how full it is where the neighbour takes over. The first version used a fixed level; just before a joint in a loud place the error was up to 10 dB higher. Now the level is found first for each joint, from the 32 frames on both sides, and both parts use it.

To measure this, the 10 minutes were encoded twice, the second time moved by half a part, so that a joint of one file lies in the middle of a part of the other:

| Error in one file against the other, dB | Voice | Music |
|---|---|---|
| At the 109 joints: median, mean, highest | -0.03, -0.06, +3.8 | +0.05, +0.07, +3.0 |
| At all other frames: median, mean, 99 % are below | 0.00, +0.01, +3.9 | 0.00, 0.00, +2.6 |

At a joint the error is the same as anywhere else. The files for 1, 2 and 4 threads are equal to the last byte, for the encoder and the decoder.

## Are the files right?

`valid.py` writes 168 files: the 15 clips in six settings, ten made-up sounds (silence, full-scale noise, square wave, clicks, sweep, opposite channels, one silent channel, bursts, the smallest numbers) in five settings, and 14 lengths from 1 sample to just over two parts.

- ffmpeg and FAAD2 decode all of them without a message. Without noise substitution (switched off for this) their results differ by at most 0.007 steps of 16 bit (RMS).
- The length in the file is exact to the sample in all. **ffmpeg 6.1 itself ignores the end of the edit list** and gives up to 1023 samples of silence more; it does so with its own files and fdkaac's too. `bbaac decode` stops where it should.
- The bit rate is within 2.1 % on the clips except the trumpet. That one has 4 s of digital silence, for which bits cannot be spent or saved up: it comes to 107 kbit/s instead of 128 (ffmpeg 105). fdkaac fills such places with empty bytes and stays at 128; `bbaac` does not, because that only makes the file larger. Sounds that are mostly silent end far below the wish for the same reason.
- No packet is larger than the decoder's buffer (6144 bits per channel), and the reservoir never runs dry.

## The decoder

Files from four encoders at six sampling rates and 32 to 256 kbit/s, decoded by `bbaac` and by ffmpeg, difference in steps of 16 bit:

| Encoder | Files without noise substitution | RMS, median | RMS, highest | Largest single difference |
|---|---|---|---|---|
| ffmpeg, three settings | 75 | 0.015 | 0.030 | 1 |
| fdkaac | 24 | 0.015 | 0.029 | 1 |
| faac | 30 | 0.013 | 0.025 | 1 |
| bbaac | 30 | 0.015 | 0.029 | 1 |

The last quarter of a sound differs no more than the first. In files with noise substitution the noise is random by design, so samples cannot be compared: there the energy of short pieces in eight frequency bands agrees within 0.002 dB (95 files).

Conformance streams of MPEG-4 (from the FATE samples of FFmpeg, with their reference sound): `al05_44` differs by 0.02 steps and `al04_44` by 0.57 (largest 2), and in both `bbaac` and ffmpeg's decoder agree within 0.02. `al18_44` consists of random noise only and has the right energy in each band (within 0.16 dB). The others have more than two channels, or are of another kind, and are refused.

Ten sampling rates from 8 to 96 kHz, with noise shaping, are within 0.014 steps. Three files of `faac` at 16 to 24 kHz are refused: it wrote noise shaping filters with more than the 12 lines that AAC-LC allows, and ffmpeg reports an error in the same packets.

### The encoder's delay

**29 December 2026 update.** Without an edit list, an ordinary MP4 can still have a short final AAC packet. The decoder converts the duration of that packet from the track time scale to the nearest sample. Values of 1 to 1023 trim the padding when no usable iTunSMPB length overrides them. Zero, longer durations, fragments and incomplete packet tables leave the last packet whole. The `--whole-end` option still rounds up to the packet boundary.

In a generated mono file at 44.1 kHz, the last packet contributed 395 samples after ten complete packets. Both the native decoder and FFmpeg 9.0.2 returned 10,635 samples. Previously the native decoder returned 11,264. A coarse time scale can round the final packet of a full-length track down. At 48 kHz a 21 ms final packet represents 1,008 samples. FFmpeg 9.0.2 and the native decoder both drop 16 in that case. The tests in `libs/aac/decode_tests.blood` cover differing track time scales, invalid durations, edit precedence and both output formats.

A file can say in two ways which samples belong to the sound: with an edit list, or with the metadata item `iTunSMPB` (`moov/udta/meta/ilst/----`), which iTunes and fdkaac write: delay, padding and length as hexadecimal numbers. fdkaac's default is the item alone. `bbaac decode` follows both, and the result has exactly the length that the file names.

**The first version ignored the item**, so these files began 2048 samples (46 ms) too early and kept their padding. The comparison above did not show it: it used fdkaac with `-G 1`, which writes an edit list, and no other mode. It did not look for a best shift. It does use one fixed shift: files of `faac` say nothing about their delay, `bbaac` gives them whole, and ffmpeg leaves out their first 1024 samples; the script takes these 1024 samples off before it compares. `quality.py` does look for a shift between source and result and records it; it was 0 for every file and every encoder.

`delay.py` now takes six clips at 16 to 48 kHz in all three modes of fdkaac (item, edit list, both), 18 files: each has the length of its source to the sample, lies on it without a shift, and differs from ffmpeg's decoder by at most 0.02 steps (RMS) without a shift. ffmpeg leaves the padding in: it gives up to 896 samples more.

When something does not fit or does not agree:

| Case | `bbaac` | ffmpeg 6.1 |
|---|---|---|
| No edit list; the length in the item is 0, not there, or leaves out more than 16384 samples at the end | delay followed, sound to its end | the same |
| No edit list; the delay in the item is behind the end, or longer than 16384 samples | item ignored | the same in the two cases tried (526336 and 2^32 - 1) |
| No edit list; larger numbers, but delay, padding and length together are exactly the samples in the file | followed | not tried |
| The edit list starts behind the first sample | the edit list; the item is not looked at | the later of the two starts |
| The edit list starts at the first sample and does not leave out more than the item, and the item's three numbers are exactly the samples in the file | the item | the item's delay |
| The edit list starts at the first sample, otherwise | the edit list | the item's delay |

The edit list wins because it is the way of the standard, and because a tool that cuts a file writes a new edit list but may carry an old item along. Taking the later start, as ffmpeg does, loses sound then: with an edit list that starts at 1024 and an item that says 2048, it drops 1024 samples that should be heard. An edit list that starts at 0 does not know of a delay; only an item that is proven by the number of samples can correct it.

## Damaged files

`aac.fuzz` damages 83 small files (all encoders, HE-AAC, pictures beside the sound, fragments, cut files, WAV in four formats) and single packets.

- **The first hour failed.** After 25 minutes one damaged WAV file stopped the encoder with a trap: the highest number of a band was guessed with two roundings and calculated with one, and on an exact tie the wrong table was read. The run was ended after 41 minutes and 11.6 million files. It could have happened with an undamaged sound, very rarely. Now the number is taken from the lines themselves, and a test looks for such ties. All other files stayed the same byte for byte.
- **The second hour, with the repaired program, found nothing:** 25.2 million files (3.2 million of them accepted) and 1.49 billion packets (512 million good enough to be turned into sound) in memory, and 559,000 inputs for which the real program was started. No crash; the slowest input took 0.39 s, the most memory was 16 MB.
- **Ten more minutes** after `iTunSMPB` was added, with 89 files of which 16 have the item, and damage aimed at its numbers: 4.1 million files, 249 million packets and 92,000 starts of the real program without a fault; at most 0.03 s and 15 MB. In a sample of 600 inputs, 10 had a damaged item, and 5 of these were decoded.

Headers made to waste memory (`claims` of 4 billion packets, 20 million packets of one byte, 1000 edits, times at the limit of their field) are refused or read within 0.3 s and 97 MB. A sound may have 8 million packets (47 hours) and 1000 edits.

One wrong packet ends decoding with its number and an exit status of 1. ffmpeg goes on behind it and hides the gap. That is a choice: a tool that says "done" should have done it.

## How it works

The encoder was written from these sources; no encoder's source code was read.

- ISO/IEC 14496-3 and 13818-7 are not free. What is needed of them is described in 3GPP TS 26.403 (free), which also has the psychoacoustic model that was used: energy in bands, spreading, a fixed distance, and limits that rise by the same loudness everywhere when bits are short.
- **Tables:** the eleven code books and the borders of the bands were found by sending made-up packets to FAAD2 through its public interface and looking at the sound (`libs/aac/tools/`). Four books were compared with the page "AAC Huffman Tables" of the MultimediaWiki: equal. The code book for scale factors was taken from that page and each of its 121 entries was checked with the decoder. The scripts write `tables.blood` again byte for byte. The list of the highest band for noise shaping per sampling rate was written down from general knowledge of the standard, not from a document at hand; all twelve rates were then checked by decoding files that use noise shaping.
- Bark scale: Traunmüller 1990. Threshold in quiet: Terhardt 1979.
- The ViSQOL source (Apache 2.0) was read to build a quick copy of the meter for tuning (`near_visqol.c`, 80 times faster, same value as the original with `--disable_realignment`). All values in this document are from the original program, except where "quick meter" is written.

Steps of the encoder for one part:

1. Sudden sounds are found in pieces of 128 samples; eight short windows are used there, in groups.
2. Lines by a fast transform that works on eight values at once; energy and noise limit for each band. Short windows get stricter limits (42 dB against 26 dB): this raised castanets from -1.06 to about -0.7 (PEAQ).
3. Middle/side where it takes fewer bits, for the whole frame if that is nearly as good.
4. Bands above 11 kHz (lower at low bit rates) that are even and would get few bits become noise substitution. This gave the largest gain on ViSQOL.
5. The limits of a part are raised until its wishes fit the bit rate, and the bits are shared so that quality stays constant as far as the reservoir allows.
6. Each frame is tried again until its size fits. Small steps between scale factors are left out, and energy lost by rounding is given back through the scale factor.

How the median and the mean moved while tuning at 128 kbit/s (quick meter):

| Step | ViSQOL median | mean | PEAQ median | mean |
|---|---|---|---|---|
| All limits raised alike, cut at 17 kHz | 3.799 | 4.056 | -0.97 | -1.10 |
| Limits by loudness, lowest ratio per band, noise from 5 kHz | 4.414 | 4.346 | -0.63 | -0.70 |
| Up to 20 kHz, cheaper scale factors, energy given back | 4.475 | 4.449 | -0.59 | -0.63 |
| Noise only from 11 kHz on | 4.616 | 4.498 | -0.49 | -0.58 |
| Noise with exact energy (it was 1.5 dB too loud), also in short windows | 4.650 | 4.570 | -0.42 | -0.55 |
| Stricter limits in short windows | 4.654 | 4.573 | -0.38 | -0.48 |

**Temporal noise shaping did not earn its time** and is not in the encoder. It was written and worked, but moved nothing: median 4.654 without and 4.654 with it, PEAQ mean -0.55 without and -0.57 with, castanets slightly worse. One extreme filter also produced a loud fault.

`BBAAC_KNOBS="name=value ..."` changes the encoder's numbers for experiments; nothing checks them.

## What is refused

- `encode`: more than two channels, sampling rates other than 44.1 and 48 kHz, bit rates outside 48 to 256 kbit/s, WAV files without sound or with compressed sound.
- `decode`: HE-AAC (announced in the settings, or found in the packets), all other MPEG-4 kinds, more than two channels, coupling and LFE elements, frames of 960 samples, sampling rates outside the list of the standard, raw ADTS streams.

## What is not known

- `bbmp4 cut` and `join` drop the item `iTunSMPB` (seen with fdkaac files), and `cut` from the start then writes an edit list that keeps the delay. Such pieces play 46 ms late. That belongs to `libs/mp4/` and was not changed here.
- How it sounds to people.
- Other processors, macOS and Windows: not tried. The numbers in the encoder are calculated in floating point; the same program gives the same file, but a program built for another kind of processor may give another one.
- Whether players other than ffmpeg and FAAD2 have trouble with noise substitution, which is a part of MPEG-4 AAC-LC but not of the older MPEG-2 AAC-LC.
- Very long sounds: all packets are kept in memory until the file is written, 58 MB for an hour at 128 kbit/s. Longer than one hour was not tried.

## Blood

No fault was found in Blood 0.0.25. Two things cost time:

- `(if short { p.a } else { p.b }).list[i]` copies the whole struct each time, silently. In the innermost loop that was 17.7 million allocations in 10 minutes of sound and about 30 % of the time. `blood profile --alloc` shows the line at once. `p.both[if short { 1u64 } else { 0u64 }].list[i]` does not copy.
- There is no way to look at the bits of a vector of floating point numbers as whole numbers, which a quick logarithm needs. Storing it into bytes and loading it again works and costs nothing.

## Clips

| Clip | Seconds | Source | Licence |
|---|---|---|---|
| applause | 20 | Wikimedia Commons, F1-Race-Crowd-Applause-Air-Horns.wav | CC BY 4.0 (WebbFilmsUK) |
| band | 20 | Wikimedia Commons, Pop RockBrit (exploration guitares et sax).flac | CC BY-SA 4.0 (Claude Reid) |
| bells | 20 | https://theremin.music.uiowa.edu/MISbells.html | free for any project, without restrictions (University of Iowa Electronic Music Studios) |
| castanets | 14 | https://theremin.music.uiowa.edu/MIShandpercussion.html | free for any project, without restrictions (University of Iowa Electronic Music Studios) |
| drums | 16 | https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0.zip | CC BY 4.0 (Groove MIDI Dataset, Google) |
| electronic | 20 | archive.org, yarn014 | CC BY 4.0 (Chump Change) |
| guitar | 20 | Wikimedia Commons, Legend (Leyenda) performed by Michael Laucke.flac | public domain (Michael Laucke) |
| orchestra loud | 20 | archive.org, musopen-dvd-in-lossless-flac-format | public domain mark (Musopen) |
| orchestra quiet | 20 | archive.org, musopen-dvd-in-lossless-flac-format | public domain mark (Musopen) |
| piano | 20 | archive.org, MusopenCollectionAsFlac | public domain mark (Musopen) |
| singing | 20 | https://zenodo.org/api/records/1193957/files/VocalSet.zip/content | CC BY 4.0 (VocalSet, J. Wilkins and others) |
| speech two | 18 | http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip | Simplified BSD (TSP speech database, P. Kabal, McGill University) |
| speech woman | 18 | http://www.mmsp.ece.mcgill.ca/Documents/Data/TSP-Speech-Database/48k.zip | Simplified BSD (TSP speech database, P. Kabal, McGill University) |
| string quartet | 20 | archive.org, MusopenCollectionAsFlac | public domain mark (Musopen) |
| trumpet | 20 | https://theremin.music.uiowa.edu/MISBbtrumpet.html | free for any project, without restrictions (University of Iowa Electronic Music Studios) |

`clips.py` fetches and cuts them; checksums are in `libs/aac/results/clips.json`. The sounds are not in the repository.

## Repeating it

```
blood build aac.main -o bbaac
blood test libs/aac --release
cc -O3 -march=native -ffast-math -o ~/w/near_visqol libs/aac/bench/near_visqol.c -lm

python3 libs/aac/bench/clips.py CLIPS                                  # fetches the clips
python3 libs/aac/bench/quality.py CLIPS q.json 128,96,192 "ffmpeg=ffmpeg -v error -y -i IN -c:a aac -b:a BPS OUT" "ours=bbaac encode IN --bitrate BPS -o OUT"
python3 libs/aac/bench/quality.py CLIPS mono.json 64 --mono ...
python3 libs/aac/bench/valid.py bbaac CLIPS valid.json                 # ffmpeg, FAAD2, lengths, rates, reservoir, threads
python3 libs/aac/bench/joints.py bbaac LONG.wav
python3 libs/aac/bench/decoders.py bbaac CLIPS decoders.json           # decoder against ffmpeg's
python3 libs/aac/bench/rates.py bbaac CLIPS
python3 libs/aac/bench/delay.py bbaac CLIPS delay.json                 # edit list and iTunSMPB
python3 libs/aac/bench/conformance.py bbaac FATE_DIR
python3 libs/aac/bench/speed.py 10 speed.jsonl "NAME=COMMAND with OUT" ...
python3 libs/aac/bench/look.py FILE.m4a [SOURCE.wav]                   # what is inside the packets
bash libs/aac/bench/seeds.sh bbaac CLIPS SEEDS && blood build aac.fuzz.main -o fuzz
bash libs/aac/bench/hour.sh bbaac fuzz SEEDS HOUR
bash libs/aac/bench/listen.sh bbaac CLIPS LISTEN
```

The exact commands behind each number of the speed tables stand in the raw results in `libs/aac/results/`.
