# Vorbis in Blood: `bbvorbis`

29 December 2026. Blood v0.0.25, libvorbis 1.3.7, vorbis-tools 1.4.2, ffmpeg 6.1.1 (all from Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine).

## Answer

1. **All fixed checks pass.** `bbvorbis` reads all of Vorbis I, floor 0 included, from Ogg, WebM and Matroska, with 1 to 8 channels.
2. An hour of stereo at quality 4 (107 kbit/s) becomes a WAV in 0.52 s, **8.8 times as fast as the fastest other command**; at quality 8 (214 kbit/s) it is 8.2 times. The mark was 3. One core alone is 2.5 times as fast.
3. The fastest other command is not the usual one. ffmpeg with large steps is about as fast as `oggdec`; without them it takes 10.5 times as long as `bbvorbis`.
4. 96 files of real encoders, from the release candidates of 2001 to today, differ from libvorbis by at most 0.024 steps of 16 bit. Every one has the same length to the sample.
5. **Floor 0** was tested only with generated streams.
6. Of 480 made-up streams with everything that encoders do not write, 479 are within one step of libvorbis. One is 8 steps off, in one spectral line, where the result hangs on how single precision is rounded.
7. **In two cases libvorbis does not do what the specification says.** `bbvorbis` follows libvorbis, because files with them could only have been made and played with it. No encoder that was tried writes either of them.
8. The bytes are the same for any number of threads. An hour of damaged input found no crash, no hang, and at most 25 MB in the real tools.
9. `bbmkv mp4 --sound aac` turns a Vorbis track into AAC and copies the picture. **It does not make every old WebM file playable:** those from before VP9 have VP8 pictures, which have no published place in MP4, and nothing here decodes VP8.
10. `bbconvert` got nothing new. It reads MP4 with H.264 only, so a Vorbis track reaches it through `bbmkv`.

| Check | Pass | Stop | Result |
|---|---|---|---|
| Difference to libvorbis as float samples, at least 80 files over all rates, qualities and channel counts, old encoders too | at most 1 step of 16 bits | more than 2 steps | 96 files, largest difference 0.024 steps: **pass**. Beyond that, one of 480 made-up streams is 8 steps off |
| Decode an hour of stereo on 4 cores against the fastest of ffmpeg and `oggdec`, whole program | 3 times faster | below 1.5 | 8.8 and 8.2 times: **pass** |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | equal for 190 files, 1 to 4 threads: **pass** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code | 34 million inputs without one; slowest 0.15 s: **pass**. A hand-made file with a day of silence in eight channels takes 5.7 s, see [Damaged input](#damaged-input) |

## Commands

```
blood build vorbis.main --release -o bbvorbis
bbvorbis decode IN.ogg|IN.webm|IN.mkv -o OUT.wav
      --format s16|s24|s32|f32
      --stream N                       # one stream of a chained Ogg file, counted from 1
      --threads N                      # the result does not depend on it

blood build mkv.cli.main --release -o bbmkv
bbmkv mp4 IN.webm --sound aac [--sound-bitrate 128k] -o OUT.mp4
```

`decode` takes all Vorbis streams of an Ogg file that stand one after another and joins them, or the first Vorbis track of a WebM or Matroska file. Other streams beside it, such as pictures, are passed over. It prints one line of JSON. The exit status is 0, or 1 with a message, or 2 for wrong use. A failed run leaves no output file.

**Start and end.** In an Ogg file the granule positions decide: samples before position 0 are left out, and so are those behind the position of the last page. In WebM and Matroska the discard padding and the codec delay do.

**Channels** are written in the order of WAV files, with the loudspeakers named in the header, as ffmpeg's own decoder does. `oggdec` 1.4.2 leaves five channels in the order of the stream, puts six in an order of its own, and its files with seven and eight channels cannot be used. ffmpeg with libvorbis leaves the order of the stream for all.

**Damage.** A page of an Ogg file that is missing or fails its checksum becomes silence of the length that the next page tells, up to 10 s, so what follows keeps its place. In WebM a step forward in the times does the same. libvorbis and ffmpeg leave such gaps out, and the sound becomes shorter.

### For other packages

| | |
|---|---|
| `read_source(fd)`, `read_matroska(fd, track)` | the packets of a file |
| `Track.new(source)`, `Worker.new(channels)`, `Worker.listen(track, fd, from, to, out, apart)` | any stretch of the sound, as numbers in single precision |
| `to_aac(track, fd, bitrate, threads)` | the sound as AAC packets |
| `read_head`, `read_setup`, `read_private`, `Decoder.packet` | single packets from elsewhere |

## Against libvorbis

All comparisons are made with 32 bit floating point. The samples of libvorbis come from `reference.c`, a small program that calls the installed library through its public functions.

| | Files | Largest difference, steps of 16 bit | Other length |
|---|---|---|---|
| `oggenc` 1.4.2: 8 to 192 kHz, quality -1 to 10, 1 to 8 channels, bounded rates | 78 | 0.014 | 0 |
| ffmpeg's own encoder | 3 | 0.012 | 0 |
| libVorbis of August 2001 (RC2), December 2001 (RC3), April, July 2002 (1.0), 2003, 2007 | 15 | 0.024 | 0 |
| chained, multiplexed with Theora, cut off, with other bytes in front | 11 | 0.015 | 0 |

The RMS of the difference is at most 0.0017 steps. The 16 bit output differs from that of `oggdec` by one step in at most 0.11 % of the samples, where a value lies between two steps. ffmpeg with libvorbis is up to two steps away, because it multiplies by 32767 and cuts the rest off; rounded in that way the output of `bbvorbis` is the same to one step, in at most 0.13 % of the samples.

**ffmpeg's own decoder** agrees in the same way with 78 files of `oggenc` and the 15 old ones. In the three files of its own encoder it differs from libvorbis and from `bbvorbis` by up to 3,480 steps, in single packets and one channel. Why was not looked for. In chained files it adds 128 samples or more at each joint.

### Made-up streams

Encoders use a small part of the format. `make_streams.py` writes streams that use the rest: floors of kind 0 and 1, residues of kind 0, 1 and 2, all block lengths from 64 to 8192, ordered and sparse codebooks with codes of up to 32 bits, both kinds of value lists, several submaps, couplings and modes, chained streams, starts before 0 and early ends. The codes of a codebook fill their tree, so any bits are a valid packet: the packets are random bits, and many end in the middle.

480 streams, 60 of each of eight kinds, with numbers that were not used while the decoder was written: all have the right length, 479 are within one step, 475 within a tenth. Loudness was not limited, so differences are divided by the loudest sample where that is beyond full scale. ffmpeg 6.1.1 is no help here: it does not know value lists of kind 2 and stops at many of the other streams.

What was learned from them:

| | libvorbis | Specification | `bbvorbis` |
|---|---|---|---|
| A packet ends inside a part of residue kind 0 | leaves out the whole part | says "up to that point" | as libvorbis |
| A part of residue kind 2 does not begin or end with the first channel | moves it down to the first channel at both ends | the vectors are interleaved first, then cut into parts | as libvorbis |
| A residue whose classes have no books at all | reads nothing | reads the classes, which moves what follows | as libvorbis |
| Heights of floor 1 beyond their range | not looked for | suggests to hold them within the range, other ways are allowed | held within the range at once |
| Floor 0 with 32 and more coefficients | in some packets not a number | | finite |
| A first stream with a single page of sound in a chained file | left out when the file can be read back and forth, there when it comes from a pipe | | there |

The second and third row were found by trying: first the streams differed, then a rule was written down, then it was tried on other streams. It fitted all 210 and 60 of them. What to look for came in part from general knowledge of how libvorbis works; its source was not read. Streams like these can be made with the kinds `uneven` and `empty`. A decoder that keeps to the letter of the specification plays them differently; whether there are any outside of this test is not known.

### WebM and Matroska

`matroska.py` puts 38 files into WebM and Matroska with ffmpeg and with mkvmerge: all 152 files give the samples of the Ogg file bit for bit, and as many as ffmpeg gives. After mkvmerge they are up to 936 samples longer than the Ogg file, because it does not write down where the sound ends.

`webm_gap.py` damages one cluster after another. The sound behind the gap was equal in 168 of 169 cases; in the last one the damage lay in the part that was compared. It is in its place to one sample after mkvmerge, and to 10 ms after ffmpeg, whose times are whole milliseconds; where the rest comes from was not looked for.

## Speed

Seconds, median (lowest to highest) of 10 runs after one to warm up, the commands in turn, nothing else running, input and output in `/dev/shm`, the old output removed. An hour of 48 kHz sound: 27 clips one after another, repeated. "Mono" is the same at 22,050 Hz.

| | Stereo, quality 4, 107 kbit/s | | Stereo, quality 8, 214 kbit/s | | Mono, 28 kbit/s | | WebM, quality 4 | |
|---|---|---|---|---|---|---|---|---|
| **bbvorbis** | 0.52 (0.44 to 0.60) | | 0.74 (0.59 to 0.95) | | 0.20 (0.18 to 0.23) | | 0.45 (0.41 to 0.64) | |
| bbvorbis, 1 thread | 1.81 (1.46 to 2.09) | 3.5 times | | | | | | |
| `oggdec` | 4.59 (3.80 to 5.11) | **8.8 times** | 6.06 (5.31 to 6.91) | **8.2 times** | 1.16 (1.10 to 1.25) | 5.8 times | cannot | |
| ffmpeg, large steps | 4.95 (4.02 to 9.81) | 9.5 times | 6.29 (4.92 to 8.10) | 8.6 times | 4.79 (3.00 to 5.75) | 24 times | 4.08 (3.58 to 4.26) | 9.1 times |

Processor time at quality 4: `bbvorbis` 1.9 s, `oggdec` 4.6 s, ffmpeg 6.0 s. Peak memory: `bbvorbis` 11 MB, `oggdec` 4 MB, ffmpeg 52 MB.

Measured in the same way, each in a round of its own with `bbvorbis`:

| | Seconds | `bbvorbis` in that round | |
|---|---|---|---|
| ffmpeg as it is usually called | 6.31 (5.43 to 7.34) | 0.60 | 10.5 times |
| four ffmpeg side by side, a quarter each, pieces not joined | 1.99 (1.17 to 2.53) | 0.48 | 4.2 times |

**The best command of ffmpeg.** Its decoder is quick, but it hands on some hundred samples at a time and writes them in small pieces. `-af asetnsamples=n=8192:p=0 -blocksize 4194304` makes both steps large. Steps of 32,768 to 262,144 samples, raw output, 32 bit output and one thread were tried and are not quicker beyond the scatter. libvorbis inside ffmpeg is slower than ffmpeg's own decoder.

The machine scatters: `bbvorbis` had a median between 0.48 and 0.62 s in five rounds with the same file. An earlier round, before the last changes, gave 7.9 times at quality 4 and 9.1 at quality 8 (`speed-first.jsonl`).

## How it works

- **Packets first.** One pass over the file lists the packets, with the length of each in samples, which its first bits tell. Every Ogg page is checked with its checksum. The page reader is that of the package `opus`; WebM is read by `mkv`.
- **Blocks.** A packet needs only the one before it. So the list is cut into blocks of 131,072 samples, and each thread decodes the next block, beginning with the last packet of the block before. That is exact, not nearly so: unlike with Opus or AAC nothing else is carried on.
- **Codebooks.** Codes are looked up by ten bits at once; longer ones by a search. The values of every word are worked out beforehand.
- **Transform.** A complex Fourier transform of a quarter of the block length between two rotations, in eight lanes.
- **Bounds.** The hot functions run without overflow checks; each file says why its numbers are bounded. Slices are checked everywhere.

## Damaged input

`hour.sh` ran for 3,600 s: three programs that damage files, setups and packets in memory, and one that starts the real `bbvorbis` and `bbmkv --sound aac`. The seeds are 129 small files, a good part of them made up.

| | |
|---|---|
| Inputs in memory | 34,250,000 |
| of them whole files | 18.3 million, 6.9 million accepted; one in four also read in stretches, some made into AAC |
| of them setups | 15.9 million, 10.4 million refused; 110 million damaged packets with the others, 86 million gave sound, every sample a number |
| Slowest | 0.15 s |
| Most memory of a program that ran the whole hour | 180 MB |
| Files for the real tools | 234,040 for each; slowest 0.08 s, most memory 25 MB |
| Crashes, hangs, files left behind, silent refusals | 0 |

One fault was found on the way, by damaging Matroska files on purpose: when several packets share a block, a gap was put in the wrong place, and the file was refused. It is repaired, and the hour is from after that.

`hostile.py` makes files by hand that ask for much with few bytes:

| File | Size | Answer | Seconds | MB |
|---|---|---|---|---|
| 7.9 million packets of the shortest blocks | 17 MB | 87 min of sound | 0.37 | 125 |
| 9 million of them | 19 MB | refused | 0.09 | 126 |
| a day of silence, 8 channels | 2 MB | 66 GB of sound | **5.73** | 23 |
| a day of floors of kind 0 with 255 coefficients | 38 MB | sound | 1.72 | 21 |
| 2.4 h of residues with 8 passes, 8 channels | 5 MB | sound | 2.00 | 8 |
| 100,000 streams | 19 MB | sound | 0.25 | 22 |
| streams that each ask for the largest codebooks | 0.6 MB | refused | 0.24 | 58 |
| the largest codebooks that are allowed, on four threads | 0.5 MB | sound | 0.10 | 216 |
| 16 million words in 694 bytes | | refused | 0.00 | 2 |
| a comment of 200 MB | 201 MB | sound | 0.16 | 5 |

The others, among them a setup and a packet of 100 MB, 64 MB of page starts, and positions at the limit of 64 bits, take at most 0.1 s and 7 MB. All are in `libs/vorbis/results/hostile.json`.

Limits, each with a message: 8,000,000 packets, 100,000 streams, packets of 16 MiB, 1,048,576 words and 4,194,304 values in the codebooks of a stream, and a bound for the codebooks of all streams of a file together. All gaps together are never longer than the sound that is there and 4,194,304 samples. Among the setups of `oggenc` none has more than 13,711 words or 61,254 values.

**A few bytes can stand for a long silence.** That is a property of the format: a packet of one byte gives up to 4096 samples in each channel. A file of 2 MB can hold a day of silence with eight channels, 66 GB of WAV, so the 5 s are passed there although nothing hangs.

## Vorbis to AAC

`bbmkv mp4 --sound aac` decodes the Vorbis track in the stretches that the AAC encoder of `libs/aac/` works on, and copies the packets of the picture. `to_aac.py` tried it with seven files that MP4 can hold (VP9, H.264, sound only; mono, stereo; sound that begins later; several packets in a block): the lag between old and new sound is 0 samples, the pictures are the same, ffmpeg reads the result without a message, and 1, 2 and 4 threads give the same bytes.

Ten minutes of 48 kHz stereo with H.264 pictures, 128 kbit/s, measured as above: `bbmkv` 0.58 s (0.46 to 0.69), ffmpeg with its fast AAC encoder 6.70 s (5.23 to 8.96), 11.5 times as long. The usual AAC encoder of ffmpeg takes about twice as long as the fast one. Peak memory 54 MB, because the AAC packets stay in memory until the file is written.

Without the option Vorbis is refused as before, and the message names it. Refused with it: other rates than 44,100 and 48,000 Hz, more than two channels, and pictures that MP4 cannot hold, VP8 above all. If a file has several Vorbis tracks, the main one is used and the others are named as left out. Encoding a second time loses some quality; how much was not measured here, `docs/aac.md` has the numbers for the encoder.

## What is refused

- More than 8 channels, and more than 100,000,000 samples per second.
- Streams of one file with different rates or channels, because a WAV file has one of each; `--stream` chooses one.
- Setups that break the specification: codes that overfill or do not fill their tree (a single word of one bit is allowed), books without the values that are needed, two points of a floor at the same place, numbers of things that do not exist.
- Matroska tracks that are encrypted or compressed with zlib, bzip2 or LZO.

## Not known

- **Whether real files with floor 0 sound right.** As far as is known, only encoders before the first release wrote it. The made-up streams say that the arithmetic is that of libvorbis.
- Files older than August 2001 were outside the test set.
- Nobody has listened. The numbers leave little room for a difference.
- How it runs on ARM and on a Mac.
- Why ffmpeg's decoder and its encoder disagree.

## Faults found in Blood

None that gives a wrong result. One trap for speed: `f(if long { t.long } else { t.short })` copies the chosen structure with all its lists, although `f` only borrows it, and no lint says so. It cost 36 allocations for every packet, a fifth of the time. Two calls in the two branches copy nothing. `blood profile --alloc` shows it at once.

## Sources and licences

- **Vorbis I specification**, Xiph.Org Foundation, 4 July 2020, <https://xiph.org/vorbis/doc/Vorbis_I_spec.html>: "Anyone may freely use and distribute the Ogg and Vorbis specification, whether in a private, public or corporate capacity." The table of heights in `heights.blood` is from its section 10.1. RFC 3533 for Ogg pages, by way of `libs/opus/`.
- The source of libvorbis, ffmpeg or any other decoder was not read. They were run, and the library was called through its public functions.
- Ubuntu packages: libvorbis and vorbis-tools (BSD; the tools GPL 2), ffmpeg (GPL as built by Ubuntu), mkvtoolnix (GPL 2).
- Clips: those of `docs/aac.md` and `docs/opus.md`, with sources and licences there.
- Old files: Wikimedia Commons (CC BY-SA 3.0) and releases of the net labels Kahvi and Ukor at archive.org (CC BY 1.0, BY-ND-NC 1.0, BY-NC-ND 2.0, BY-NC-SA 4.0). `libs/vorbis/results/old-files.json` has each file with source, licence and encoder. They are not in the repository.
- **Left alone:** the [test vectors of Xiph.Org](https://people.xiph.org/~xiphmont/test-vectors/vorbis/), among them files of the beta encoders and four with floor 0.

## How to repeat it

```sh
sudo apt-get install -y vorbis-tools libvorbis-dev mkvtoolnix ffmpeg python3-numpy time
python3 libs/aac/bench/clips.py CLIPS && python3 libs/opus/bench/more_clips.py MORE
blood build vorbis.main --release -o bbvorbis && blood build mkv.cli.main --release -o bbmkv
blood build vorbis.fuzz.main --release -o fuzz && blood test libs/vorbis --release
cc -O2 -o reference libs/vorbis/bench/reference.c -lvorbisfile -lvorbis -logg
bash libs/vorbis/bench/encode_set.sh CLIPS ENC      # OLD: the files named in libs/vorbis/results/old-files.json
python3 libs/vorbis/bench/against.py ./bbvorbis ./reference OUT.json ENC/*.ogg OLD/*.ogg
python3 libs/vorbis/bench/sixteen.py ./bbvorbis OUT.json ENC/*.ogg OLD/*.ogg
for k in any floor0 floor1 plain chain trim; do python3 libs/vorbis/bench/make_streams.py MADE 20000 60 $k; done
for k in uneven empty; do python3 libs/vorbis/bench/make_streams.py MADE 40000 60 $k; done
python3 libs/vorbis/bench/against.py ./bbvorbis ./reference OUT.json MADE/*.ogg
python3 libs/vorbis/bench/threads.py ./bbvorbis OUT.json HOUR.ogg HOUR.webm ENC/*.ogg OLD/*.ogg MADE/*.ogg
python3 libs/vorbis/bench/matroska.py ./bbvorbis OUT.json ENC/*.ogg
python3 libs/vorbis/bench/webm_gap.py ./bbvorbis FILE.webm FILE.mkv
python3 libs/vorbis/bench/to_aac.py ./bbmkv OUT.json FILES.webm
bash libs/vorbis/bench/seeds.sh CLIPS SEEDS && bash libs/vorbis/bench/hour.sh ./bbvorbis ./bbmkv ./fuzz SEEDS OUT_DIR
python3 libs/vorbis/bench/hostile.py ./bbvorbis OUT.json
for w in q4 q8 voice webm usual side aac; do bash libs/vorbis/bench/speed.sh ./bbvorbis ./bbmkv DIR OUT.jsonl $w; done
python3 libs/vorbis/bench/test_streams.py ./reference      # writes streams_tests.blood
```
