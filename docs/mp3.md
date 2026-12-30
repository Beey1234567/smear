# MP3 in Blood: `bbmp3`

**29 December 2026 update.** The encoder now supports variable bit rate at integer quality settings from 0 to 9 and a 64 kbit/s constant rate for mono. The [VBR validation and waveform comparison](../libs/mp3/results/vbr.md) and [constant rate tone regression](../libs/mp3/results/cbr.md) cover this revision. The historical listening-model scores below predate the quantizer fix.

The FFmpeg-compatible CLI accepts `-b:a 192k` for a fixed rate and `-q:a 0` or `-qscale:a 0` for VBR. For supported inputs, it writes MP3 itself when no FFmpeg is available. With FFmpeg installed it still prefers the external encoder until we repeat the listening-model tests on recordings. Set `SMEAR_USE=ours` to select the native encoder in that setup. Add `SMEAR_SAY=1` to verify who actually ran.

Both the constant-rate Info frame and the variable-rate Xing frame include the LAME music CRC. This CRC-16/ARC covers all the MPEG audio frames in order, excluding the leading tag frame and any ID3 metadata. The tag CRC covers the leading frame through the music CRC field. Individual MPEG audio frames still use the same unprotected headers.

The encoder checks each piece on its worker and combines the checksums in file order. This avoids rereading the output file. The checks in `libs/mp3/bench/valid.py` and `libs/mp3/bench/vbr.py` independently recompute both fields from the bytes on disk.

Original measurements, 28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 with LAME 3.100 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine).

## Answer

1. **Reading MP3 passes all fixed checks.** One hour of stereo at 128 kbit/s becomes a WAV file in 0.32 s. ffmpeg takes 4.45 s: 14 times faster. The mark was 2.
2. The quickest ffmpeg way found, eight processes side by side, takes 1.74 s. `bbmp3` is still 5.5 times faster, and that ffmpeg way gets some samples at the joins wrong.
3. On one processor `bbmp3` needs 0.28 of ffmpeg's time (1.15 s against 4.16 s). The first gate allowed 3 times as much.
4. All 17 conformance streams are within the ISO limits for a full accuracy decoder. On 495 LAME files the samples agree with ffmpeg and mpg123 far within these limits, and all lengths are equal.
5. **Writing MP3 passes too, with one reservation about quality (6).** Ten minutes of WAV take 0.60 s on 4 processors: 8 times faster than ffmpeg with LAME's default, 4.6 times faster than LAME's quickest setting. The mark was 3.
6. **Quality at 128 kbit/s is level with LAME's default by two meters.** On 16 clips that were not used for tuning the median difference is +0.03 by ViSQOL and +0.01 by PEAQ. The worst clip is level by ViSQOL but 0.44 grades lower by PEAQ, more than the 0.3 allowed and less than the 0.7 that would stop the work.
7. **Nobody listened.** The masks were tuned with these two meters, and meters can be wrong together.
8. The output does not depend on the number of threads: same samples from the decoder, same bytes from the encoder.
9. One hour of damaged files, 5.2 million of them, caused no crash and no hang, in at most 9 MB. Decoding the same damaged file in small blocks and in one run always gave the same bytes.
10. Free format and Layers I and II remain unsupported. The command list below gives the current encoding rates.

## Against the fixed numbers

| Decoder | Pass | Stop | Result |
|---|---|---|---|
| ISO/IEC 11172-4 limits | within | any file outside | 17 of 17 streams within: pass |
| Length and first sample with a LAME header | same as ffmpeg's | anything else | 495 of 495 files equal: pass |
| Several cores against one | same samples | any difference | no difference, down to blocks of one frame: pass |
| One hour to WAV, 4 cores, against ffmpeg's fastest | 2 times faster | below 1.2 | 14 times one ffmpeg, 5.5 times eight at once: pass |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault | no crash, slowest 0.07 s, at most 9 MB: pass, after a repair of the test script (below) |

| Encoder | Pass | Stop | Result |
|---|---|---|---|
| Valid in two decoders, length exact | all | any wrong | 360 of 360 files: pass |
| Quality at 128 kbit/s, median, against LAME's default | at most 0.1 below | more than 0.3 below | ViSQOL 0.03 above, PEAQ 0.01 above: pass |
| Worst single clip | at most 0.3 below | more than 0.7 below | ViSQOL 0.00: pass. PEAQ 0.44 below: between pass and stop |
| WAV to MP3, 4 cores, against the fastest command that is not worse | 3 times faster | below 1.5 | 4.6 times LAME's quickest setting: pass |

One of the tuning clips, a generated sweep with one tone going up on the left and one going down on the right, is 0.74 grades below LAME by PEAQ and 1.42 above it by ViSQOL. If generated sounds and PEAQ count, that is beyond the stop number of 0.7. The noise explains it: LAME removes each tone completely once it is above about 17 kHz (nothing of it is left). `bbmp3` keeps it at 18 to 22 dB over the noise, and for the last two of ten seconds the other channel pays for that, with 11 dB instead of LAME's 26. For most of the clip its noise is 30 dB and more below LAME's. The work was not stopped for this clip.

## Commands

```
bbmp3 decode IN.mp3 -o OUT.wav [--format s16|s24|f32] [--threads N] [--block N]
bbmp3 encode IN.wav -o OUT.mp3 [--bitrate 64|128|160|192|224|256|320] [--threads N]
bbmp3 encode IN.wav -o OUT.mp3 --quality 0 [--threads N]
```

The default is 128 kbit/s. A constant rate of 64 kbit/s requires mono. Use `--quality` instead of `--bitrate` for VBR, with an integer from 0 (highest fidelity) to 9 (smallest files). Individual frames can use any MPEG-1 rate from 32 to 320 kbit/s. In VBR mode the JSON `kbits` is the rounded mean across audio frames, excluding the Xing tag.

Both print one line of JSON. `decode` gives rate, channels, samples, frames, what was left out at both ends, granules that could not be read (they become silence) and bytes that belonged to no frame. `encode` gives the size and `noise_over_masks_db`: how far the noise lies over the calculated threshold of hearing on average. Around -10 a clip is easy, around -3 it is hard.

`decode` reads MPEG-1, MPEG-2 and MPEG-2.5 Layer III, mono and stereo, all kinds of joint stereo, constant and variable bit rate. ID3v1, ID3v2 and APE tags are skipped. The padding in a LAME header is left out. WAV files over 4 GB become RF64. `encode` reads WAV and RF64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, one or two channels, 32, 44.1 or 48 kHz.

## Speed

Seconds, median (lowest to highest) of 10 runs after a round of warm-up. The commands ran in turn, with nothing else running. Input and output were in memory (`/dev/shm`), and the old output was removed before each run.

### One hour of stereo, 128 kbit/s, to WAV, 4 processors

| | seconds | times bbmp3 | processor seconds | memory |
|---|---|---|---|---|
| bbmp3 | 0.315 (0.277 to 0.364) | 1 | 1.20 | 13 MB |
| bbmp3 --threads 1 | 1.049 (0.960 to 1.165) | 3.3 | 1.05 | 13 MB |
| ffmpeg in 8 parts | 1.735 (1.277 to 1.969) | 5.5 | 6.38 | 414 MB |
| mpg123 | 2.017 (1.940 to 2.130) | 6.4 | 2.02 | 13 MB |
| ffmpeg in 4 parts | 2.050 (1.458 to 2.294) | 6.5 | 6.40 | 204 MB |
| ffmpeg -threads 1 | 4.446 (3.755 to 4.882) | 14.1 | 5.52 | 52 MB |
| ffmpeg | 4.520 (4.223 to 4.951) | 14.3 | 5.66 | 52 MB |

"In parts" is that many ffmpeg processes at the same time, each with `-ss` and `-t`, writing into its place in one WAV file whose header was made before. That is more help than a user would get. Even so, 12,878 (4 parts) and 24,848 (8 parts) samples differ from ffmpeg's own single run by more than one step. ffmpeg's other MP3 decoder, `-c:a mp3`, took 11.8 s in a single trial.

Bound to one processor: bbmp3 1.147 (1.028 to 1.307), mpg123 2.092, ffmpeg -threads 1 4.164 (3.858 to 4.736), ffmpeg 4.345.

### Ten minutes of WAV to MP3, 128 kbit/s, 4 processors

| | seconds | times bbmp3 | processor seconds | memory |
|---|---|---|---|---|
| bbmp3 | 0.601 (0.573 to 0.751) | 1 | 2.34 | 18 MB |
| bbmp3 --threads 1 | 2.207 (2.139 to 2.649) | 3.7 | 2.21 | 13 MB |
| ffmpeg, LAME -compression_level 9 | 2.769 (2.642 to 4.566) | 4.6 | 2.97 | 52 MB |
| ffmpeg, LAME -compression_level 7 | 2.859 (2.640 to 3.777) | 4.8 | 3.03 | 52 MB |
| ffmpeg, LAME -compression_level 5 | 3.988 (3.715 to 4.512) | 6.6 | 4.13 | 52 MB |
| ffmpeg, Shine | 4.037 (3.733 to 5.021) | 6.7 | 4.24 | 52 MB |
| lame -b 128 | 4.377 (4.066 to 4.718) | 7.3 | 4.38 | 13 MB |
| ffmpeg, LAME's default | 4.808 (4.437 to 6.125) | 8.0 | 4.95 | 52 MB |

Seven hours of sound (4.4 GB of WAV) were decoded in 8.9 s and encoded in 45 s, from and to a disk and with other work running, with 21 MB of memory.

## Correctness of the decoder

### Conformance streams

The streams of ISO/IEC 11172-4 are free to download as test data of FFmpeg; those for MPEG-2 come from the test data of minimp3. `bench/fetch.sh` gets them, checksums are in the results. The references have 16 bits. The limits are 0.289 (RMS) and 2 (largest error) in steps of 16 bits.

| stream | bbmp3: RMS, largest | mpg123: RMS | ffmpeg: RMS |
|---|---|---|---|
| compl | 0.023, 1 | 0.023 | 0.034 |
| he_32khz, he_44khz, he_48khz | 0.042, 1 | 0.059 | 0.059 |
| he_mode | 0.026, 1 | 115 | refuses to change channels |
| hecommon | 0.029, 1 | 0.041 | 0.042 |
| si | 0.009, 1 | 0.008 | 0.008 |
| si_block | 0.006, 1 | 0.005 | 0.005 |
| si_huff | 0.106, 1 | 0.106 | 0.106 |
| sin1k0db | 0.093, 1 | 0.094 | 890 |
| M2L3_bitrate_16_all, _22_all, _24_all | 0.046, 0.051, 0.045, 1 | 0.047, 0.050, 0.046 | 0.060, 0.057, 0.056 |
| M2L3_compl24, M2L3_noise | 0.045, 0.044, 1 | 0.044, 0.045 | 0.049, 0.073 |
| l3-test45, l3-test46 | 0.044, 0.041, 1 | 467, 758 | 1330, 1012 |

`he_free` is in free format, which is not supported. The large numbers of the other two decoders were not looked into, except for these two places where the reference samples decided between readings of the standard:

- **Mixed blocks.** The reference of `he_mode` has no alias reduction between the two long subbands of a mixed block. The description by Sieler and Sperschneider asks for it, and ffmpeg and mpg123 do it. `bbmp3` follows the reference. The difference is about 1 % of the level in the second subband. LAME wrote no such block among 81,000 looked at.
- **Intensity stereo in MPEG-2.** The highest band has no place of its own and takes that of the band below. When the band below is coded as usual, its number is a scalefactor and not a place. The references of `test45` and `test46` then have the sound in the middle. ffmpeg and mpg123 use the number anyway.

### LAME files

Nine sounds in 55 settings of LAME: every sampling rate from 8 to 48 kHz, 8 to 320 kbit/s, constant, average and variable bit rate, stereo, joint and mono, with and without header, reservoir and check sums. Compared in floating point, full scale 1.

| against | files within the limits | equal lengths | largest RMS error (limit 8.8e-6) | largest error (limit 6.1e-5) |
|---|---|---|---|---|
| ffmpeg | 495 of 495 | 495 | 7.2e-7 | 9.3e-6 |
| mpg123 | 495 of 495 | 495 | 1.5e-7 | 2.8e-6 |

### Where files are not whole

| | bbmp3 | ffmpeg | mpg123 |
|---|---|---|---|
| The last frame is cut off | leaves it out | decodes it | leaves it out |
| Fewer frames than the header promises | keeps the padding at the end | the same | the same |
| Two files joined | everything, like one long file | the same | leaves out padding in the middle |
| Rubbish of 3000 bytes in the middle | goes on after it, nothing lost | loses a frame | ends there |
| Start missing, so that the first frames lack data | silence in their place | about 1400 samples differ | the same |
| The sampling rate changes | refuses, naming the byte | converts | goes on |

## Correctness of the encoder

360 files: five sounds, three sampling rates, mono and stereo, six bit rates, four sample formats, lengths from 0 to 300,001 samples. ffmpeg and mpg123 decode all of them without a message and to the exact length, and one thread and four give the same bytes. A file with no samples makes ffmpeg say that its output is empty, which is true. Very short files make it say "detected only with low score"; it says this about LAME's short files too.

The name in the first frame starts with `LAME` (`LAMEbbmp3`). ffmpeg reads the padding only behind names that start with `LAME` or `Lavf`. Without that, files would come out 1.6 frames too long.

## Quality of the encoder

ViSQOL 3 (Python version 3.8.0, mode for full bandwidth; 1 is bad, 4.73 is no difference) hears the sum of both channels. That hides noise that is only in their difference, so left and right were measured alone as well. PEAQ (gstpeaq; 0 is no difference, -4 very annoying) is a second opinion from another ear model. Its authors say that it does not fully conform to BS.1387.

18 clips were used for tuning: 14 parts of 13 recordings and 4 generated sounds. The 16 unseen clips are other parts of the same recordings, and no setting was chosen by their grades. They were looked at twice before the end, though. The first look showed a plucked guitar 0.5 below LAME by PEAQ and led to another round on the tuning clips. The second showed a fault in a quiet guitar clip, in left and right but not in their sum; that clip moved to the tuning set and another part of the recording took its place. So "unseen" is a little weaker than the word.

| difference from LAME's default, same bit rate | ViSQOL median, worst | left alone | right alone | PEAQ median, worst |
|---|---|---|---|---|
| 16 unseen clips, 128 kbit/s, 48 kHz | +0.033, -0.001 | +0.036, -0.003 | +0.030, +0.005 | +0.008, -0.438 |
| the same at 44.1 kHz | +0.034, -0.003 | +0.030, +0.002 | +0.028, +0.003 | made for 48 kHz |
| the same, 192 kbit/s, 48 kHz | +0.039, -0.016 | +0.047, -0.005 | +0.043, -0.002 | -0.065, -0.540 |
| 18 tuning clips, 128 kbit/s | +0.082, -0.035 | +0.040, -0.020 | +0.042, -0.030 | +0.057, -0.738 |

Medians of the grades themselves on the unseen clips, `bbmp3` and LAME: ViSQOL 4.66 and 4.50 at 128 kbit/s, 4.72 and 4.67 at 192; PEAQ -0.76 and -0.80, and -0.08 and -0.04.

| unseen clip, 128 kbit/s | ViSQOL | PEAQ |
|---|---|---|
| electronic_c418 | +0.845 | **-0.438** |
| electronic_drozerix | +0.430 | +0.124 |
| electronic_drozerix_start | +0.505 | -0.253 |
| guitar_leyenda | -0.001 | -0.258 |
| guitar_satie | +0.079 | +0.236 |
| orchestra_swan | +0.004 | +0.012 |
| orchestra_swan_early | +0.005 | +0.001 |
| percussion | +0.447 | -0.173 |
| pop_guitars_sax | -0.001 | +0.055 |
| song_last_ring | +0.036 | +0.133 |
| song_last_ring_start | +0.375 | +0.460 |
| speech_roby | +0.030 | +0.381 |
| speech_stevens | +0.007 | +0.004 |
| speech_vagrant_mono | +0.010 | -0.081 |
| speech_vex | +0.183 | -0.035 |
| violin | +0.008 | +0.048 |

The two meters disagree on the electronic clips and on percussion. `bbmp3` keeps sound above 16 kHz that LAME cuts off at this bit rate. ViSQOL rewards that; PEAQ sees more noise lower down instead. Which is better was not decided by ear.

LAME itself on these clips, ViSQOL and PEAQ medians: level 0 4.39 and -0.98, level 5 4.49 (PEAQ not measured), level 7 and level 9 4.47 and -0.71, default 4.50 and -0.80. The quickest setting is therefore not clearly worse, and the speed above is compared with it.

### How it got there

| version | ViSQOL median difference on the tuning clips | worst |
|---|---|---|
| First encoder: masks from the MDCT, threshold in quiet too high above 12 kHz | -0.59 | -1.11 |
| Threshold limited, less noise in low bands | +0.01 | -0.28 |
| Limit for the step of the highest band | +0.05 to +0.08 | -0.12 to -0.06 |

At this point PEAQ was added and showed music 0.1 below LAME on average. Masks after the second model of the standard, middle and side more often, and a lower threshold in quiet brought that to +0.02, with ViSQOL still ahead. Measuring the noise and correcting the steps, and giving hard frames many more bits, both made the PEAQ grades worse and were removed or kept small.

## How the work is split

**Decoder.** The file is read once to list its frames. The list is cut into blocks of 128 frames, and each thread takes the next free block. A block starts with an empty memory one frame early (two in MPEG-2, whose frames are half as long). That is enough: the overlap reaches one granule back and the polyphase filter fifteen of its eighteen steps. Up to 511 bytes of sound data from the frames before are fetched too, for the bit reservoir. What can be read therefore depends only on the file, and the samples are equal bit for bit. This was checked with blocks of 1, 2, 7 and 128 frames against one long run, on whole and on damaged files.

**Encoder.** Blocks of 256 frames start and end with an empty bit reservoir. This costs at most 511 bytes in 6 s. Kinds of blocks and masks are worked out from the samples around each block, so they do not depend on the block before.

**Variable bit rate.** A frame's occupied bandwidth and concentration of spectral energy determine a noise target. The encoder quantizes to this target, shares repeated scalefactors, and chooses the smallest valid frame that fits the remaining bits with the reservoir. A frame above the MPEG limit is quantized again. Each thread passes the next output position to the following block once it knows its size. The encoder writes the Xing tag last, with the frame and byte counts, 100 seek points derived from actual frame positions, and gapless delay and padding. Very short VBR streams use six audio frames to avoid ambiguous format detection. The extra silent samples are included in the two 12-bit trim fields.

**Inside.** The tables are written by `tools/tables.py` from "MPEG-Layer3, Bitstream Syntax and Decoding" by Sieler and Sperschneider (1997), which prints those of the standard; the script checks that every Huffman code is complete. Up to four pairs of values are read with one look at the bits. Eight subbands go through the inverse MDCT side by side. In the encoder the prices of a pair in all 15 Huffman tables are added at once, so all ways to cut a granule into three regions can be compared.

No source of FFmpeg, LAME, mpg123, SoX or minimp3 was read. Only the WAV reader was taken over, from the package `loud` of this repository.

## Damaged files

Bytes, bits, frames and tags were changed, cut out, repeated or put in between, in 12 small files of all kinds.

| Test | Inputs | Result |
|---|---|---|
| `fuzz`, 2 processes for 1 hour, everything in memory | 5,205,000, each decoded twice: in blocks of 1 to 5 frames and in one run | no crash, both results always equal, slowest input 0.034 s for both, 8.3 MB |
| The real `bbmp3 decode`, 3 at a time for 20 minutes | 965,837 | no crash, always JSON or a message, nothing left behind after an error, slowest 0.074 s, 8.7 MB |
| The real `bbmp3 encode` with damaged WAV files, 10 minutes | 301,574 | the same, slowest 0.027 s, at most 82 MB (measured the old way, so probably less) |

The second test first ran for an hour, 1,074,492 inputs, and reported one run over 5 s and 240,785 over 256 MB. Both came from the test script. It could triple a file several times and had made one of 130 MB, which holds hours of sound; on the busy machine it was stopped after 5 s. Alone it takes 0.5 s (3 s to floating point) and 10 MB. From then on the memory of the script itself was counted, because a new process on Linux starts with the memory of the one that made it. The 20 inputs that were kept take 2 to 10 MB when repeated. The script now limits the length of its files and measures through a small program in between; the table shows the repetition. The summary of the first run is in `results/damaged/processes_first.json`.

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build mp3.main -o bbmp3
blood test libs/mp3 --release
```

Measuring needs ffmpeg, lame, mpg123, numpy, scipy, ViSQOL (`pip install visqol-python numba`) and gstpeaq.

```
libs/mp3/bench/fetch.sh media/iso > libs/mp3/results/conformance-sha256.txt
python3 -I libs/mp3/bench/conformance.py ./bbmp3 media/iso libs/mp3/results/conformance.json
python3 -I libs/mp3/bench/compare.py ./bbmp3 libs/mp3/results/compare.json /dev/shm/work SOUND.wav ...
python3 -I libs/mp3/bench/valid.py ./bbmp3 libs/mp3/results/valid.json /dev/shm/work SOUND.wav ...
python3 -I libs/mp3/bench/speed.py ./bbmp3 /dev/shm/m/hour.mp3 /dev/shm/m libs/mp3/results/speed_decode.json 10
python3 -I libs/mp3/bench/speed.py ./bbmp3 /dev/shm/m/hour.mp3 /dev/shm/m libs/mp3/results/speed_decode_one_core.json 10 1
python3 -I libs/mp3/bench/speed.py ./bbmp3 /dev/shm/m/ten.wav /dev/shm/m libs/mp3/results/speed_encode.json 10
libs/mp3/bench/clips.sh media/recordings media/tuning media/unseen
python3 -I libs/mp3/bench/generate.py media/tuning 10 48000      # mix, clicks, sweep, noise as generated_*.wav
L='lame=ffmpeg -v error -y -i {i} -c:a libmp3lame -b:a 128k {o}'; B='bbmp3=./bbmp3 encode {i} --bitrate 128 -o {o}'
BOTH=1 python3 libs/mp3/bench/quality.py media/unseen /dev/shm/q libs/mp3/results/unseen128.json "$L" "$B"
libs/mp3/bench/peaq.sh PATH/TO/peaq media/unseen libs/mp3/results/unseen128.peaq.txt "$L" "$B"
python3 -I libs/mp3/bench/pairs.py libs/mp3/results/unseen128.json libs/mp3/results/unseen128.peaq.txt
blood build mp3.fuzz.main -o fuzz && ./fuzz SEEDS_DIR FIRST_NUMBER COUNT
python3 -I libs/mp3/bench/hostile.py ./bbmp3 SEEDS_DIR 3600 77 libs/mp3/results/hostile.json
```

The hour of sound is an electronic piece, two speeches and the generated `mix`, repeated, encoded by `lame -m j -b 128`; `ten.wav` is its first ten minutes. The recordings are from Wikimedia Commons, with page, author, licence and checksum in `libs/mp3/results/recordings.json`: four of speech and nine of music, in the public domain, CC0, CC BY 3.0, CC BY-SA 3.0 or CC BY-SA 4.0. Some of them have no sound above 15 to 18 kHz and were probably compressed at some time. The sounds are not in the repository. Every single run is in `libs/mp3/results/`.

## Refused

- Free format, Layer I and II, a change of the sampling rate within a file.
- Files without frames in the first megabyte.
- For writing: more than two channels, other sampling rates than 32, 44.1 and 48 kHz, bit rates other than the six above, WAV files that are cut off.

## Not known

- How it sounds. No person compared the encoder with LAME.
- Whether other meters or other music would give the same picture. The unseen clips come from the same recordings as the tuning clips.
- Quality at 160, 224, 256 and 320 kbit/s, and at 32 kHz. These files were only checked to be valid.
- What it costs that a frame never holds more than 7680 bits of sound. At 320 kbit/s this leaves about 5 % of the file unused at 44.1 kHz, and about 30 % at 32 kHz.
- Speed on other processors than this one and Apple's M4 (10 cores, [linux-tools-on-mac.md](linux-tools-on-mac.md)), and with slow disks.
- Mixed blocks at 8 kHz: the two descriptions at hand do not say the same and no test file was found.
- The check sum of a frame is not looked at, emphasis is ignored, and samples over full scale are cut off, as in ffmpeg's 16-bit output.

## Faults found in Blood

- No wrong result was traced to the compiler or the standard library.
- `std.simd.i16x16` has `wrapping_add` and `wrapping_sub`, `u16x16` has not. The signed type was used.
- The compiler loads all constants of the polyphase loop into the stack frame before the loop, about 100 loads and stores for each granule. It costs little.
- `blood profile --sample` showed no samples on this virtual machine. valgrind was used instead.
- `blood lint` calls the deliberate "treat every failure as no" in `main.blood` a silent failure, and advises against the size of a small copied struct. These hints were left.
