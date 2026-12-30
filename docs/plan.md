# smear: plan of attack for ffmpeg pipelines in Blood

28 December 2026. Standalone project. Sources: Blood v0.0.25, blood-use-gpu 0.3.0 (commit 24dc1aa), FFmpeg master, all read on 28 December.
Each statement is marked where it matters: **ran** (we measured it), **read** (seen in source or documents), **think** (our judgement).

## Recommendation

**Go, in small pieces. Do not rewrite ffmpeg.** Blood is fast enough: in six codec and image jobs its existing code was faster than ffmpeg on one thread, with correct output (ran). It is too young for production, and its authors say so.

**First result, and it is a loss.** Our own GPU functions for resize, logo and text, and HDR to SDR work and are correct, but on the Mac they are only 1.08 to 1.11 times as fast as the best ffmpeg command. The hardware H.264 encoder sets the pace, so better GPU functions cannot change that. What they do save is processor time: 3 s in the process instead of 22 to 58 s. That work stops here; the tool stays in the repository as a working record.

The time now goes where a job is **not** limited by the encoder, or where low processor load is itself the gain:

1. **Making GIFs.** Works (step 3). From raw frames 10 to 15 times faster than ffmpeg with smaller files; the whole job from a 4K file 1.5 to 1.9 times, because ffmpeg's decoding is nearly all that remains.
2. **Everyday MP4 jobs without re-encoding.** Work (steps 2 and 7). Listing, taking the sound out, joining and moving the header to the front are clearly faster than ffmpeg. MKV and WebM to MP4 works too, but wins only for files with many packets for their size (step 9). Next: streaming files for the web, in both directions (step 10).
3. **Exporting while the Mac is busy.** Measured, and no reason for the tool: ffmpeg can be just as gentle (step 4). What is left is a shorter export of 4K H.264.
4. **Slow motion and frame rate conversion on the Mac.** Our own motion search is not needed: Apple's converter, run in four parallel parts, is already 3.9 times as fast as the best ffmpeg command (step 5). A small tool around it is next (step 11).
5. **Noise reduction on the Mac's GPU.** The baseline allows it: ffmpeg's good filter needs 82 to 241 ms per frame, the encoder 4.4. First Apple's own noise filter is measured (step 11, part 1).
6. **Measuring and evening out loudness.** Works for WAV files (step 8): an hour is measured in about half a second instead of 18 to 28 s. From AAC to AAC nothing is gained.
7. **Saving video frames as PNG.** Next (step 12): ffmpeg spends most of that job on compressing the images, not on decoding.

Plain resizing is **not** a way to win: scaling and overlay together are about 7 % of a normal 4K to 1080p conversion. The rest is H.264 decoding and encoding, which hardware already does and which we should not rewrite.

Each piece has a number at which it stops, fixed before its work starts.

## What we measured

All of this was **run** on 28 December: 4 CPUs (AMD EPYC), Ubuntu 24.04, Blood 0.0.25, ffmpeg 6.1.1, one thread, median of 10 runs, generated media, one file per job. Lower ratio is better for Blood. Limits fixed beforehand: good up to 1.5, stop above 3.

| Job | Blood | ffmpeg | Time ratio | Output |
|---|---|---|---|---|
| FLAC decode, 300 s stereo | 142 ms | 268 ms | 0.53 | equals the source |
| FLAC encode, 300 s stereo | 236 ms | 542 ms | 0.43 | decodes to the source |
| FFV1 decode, 48 frames 1080p | 5.55 s | 7.20 s | 0.77 | equals the source |
| FFV1 encode, 48 frames 1080p | 3.27 s | 7.27 s | 0.45 | decodes to the source |
| JPEG decode, 12 megapixels | 32.5 ms | 59.6 ms | 0.55 | equals libjpeg-turbo |
| Resize 4K to 720p, RGBA | 14.8 ms | 79.0 ms | 0.19 | equals Pillow |

What speaks against Blood in the same test:

- The FFV1 rows compare with ffmpeg's range coder. Its default for 8 bit is about twice as fast (step 13), so that lead does not hold for 8 bit.
- Its FLAC, FFV1 and image code uses one core only. With 4 cores ffmpeg decodes FFV1 2.6 times faster than Blood; FFV1 encoding is about even.
- Part of the lead is compiler settings. Against ffmpeg rebuilt with clang for the same CPU class the ratios are 0.31 to 0.80.
- The resize figure flatters Blood: ffmpeg converts RGBA to YUV and back for that job.
- Blood's FFV1 files are 1.6 % larger.

Where ffmpeg's processor time goes in everyday jobs (12 s of 4K at 30 fps, 4 cores, shares found by subtraction):

| Job | Time | Decode | Filters | Encode |
|---|---|---|---|---|
| To 1080p H.264, x264 medium | 15.0 s | 33 % | 7 % | 60 % |
| The same with a logo and text | 15.4 s | 33 % | 7 % | 60 % |
| HDR to 1080p SDR, tone mapping at 4K | 32.2 s | 19 % | 51 % | 30 % |
| The same, scaled first | 20.5 s | 29 % | 21 % | 50 % |
| One thumbnail per second | 6.1 s | 88 % | 12 to 14 % | about 0 % |
| GIF, 12 fps, 640 wide | 17.8 s | 55 % | 45 to 50 % | about 0 % |
| Cut without re-encoding | 0.38 s | none | none | none |

Two of these are already solved by a better ffmpeg command: scaling before tone mapping, and decoding key frames only for thumbnails (1.5 s instead of 6.1 s). Our pieces must beat the better command, not the usual one.

Motion search and frame interpolation are the slowest filters measured: 248 ms (fast search), 4,183 ms (full search) and 927 ms (interpolation) per 1080p frame, all on one core.

## Candidate pipelines

Size is FFmpeg's own source for that part, by file name, rounded; it shows scale, not the work needed.

| Piece | Size | What takes the time | Parallel? | How we check it | Already in Blood | Implementation reference |
|---|---|---|---|---|---|---|
| MP4/MOV reading and probing | 537 KB (`mov.c`) | Table parsing, file reads | Little within one file, fully across files | Same packet list as ffprobe: time, size, position, flags | Nothing | Write from ISO 14496-12 and -14 |
| MP4 writing | 414 KB | Copying bytes, building tables | Little | Reads back equal in ffprobe and our reader | Nothing | From the same specification |
| Matroska reading | 241 KB | As MP4 | As MP4 | Same packet list | Only the FLAC and FFV1 setup blocks | From RFC 9559 |
| MPEG-TS reading | 138 KB | 188-byte packets, resync | Little | Same packet list | Nothing | From ISO 13818-1 |
| FLAC | 158 KB | Prediction search, Rice coding | Every frame is independent; ffmpeg's encoder declares no threading (read) | Bit-exact samples, file size | Encoder and decoder | From RFC 9639, exists |
| FFV1 | 251 KB | Range coder, one symbol at a time | By slice, up to 256 | Bit-exact | Encoder and decoder, version 3 | From RFC 9043, exists |
| JPEG, PNG | 192 KB, 129 KB | Entropy coding, transform, deflate | JPEG by restart interval; PNG hardly | PNG exact; JPEG small difference allowed | Decoders, baseline JPEG and PNG encoders | Exists |
| ProRes | 199 KB | Transform, entropy coding | By slice, very well | Quality measure and other decoders | Nothing | SMPTE RDD 36 |
| AAC, Opus | 1,248 KB, 302 KB | Transform, psychoacoustics | Poor inside a stream | Decoder: tolerance; encoder: listening tests | Nothing | MPEG-4 AAC and RFC 6716 |
| H.264, HEVC decoding | 1,250 KB, 622 KB | Entropy coding, motion compensation, deblocking | By frame or row, with dependencies | Conformance streams, bit-exact | Nothing | ITU-T H.264 and H.265 |
| H.264, HEVC, AV1 encoding | x264, x265, SVT-AV1 are separate projects | Motion search, mode decision | Good | Quality against size | Nothing | Compare against x264, x265 and SVT-AV1 |
| Scaling, colour conversion | 3,363 KB (libswscale), a third is assembly | Multiply and add per pixel | Very well | Bit-exact mode or a small difference | RGBA resize only, matches Pillow | From formulas |
| Motion search, frame interpolation | 83 KB, about 2,100 lines | Comparing blocks | Very well, yet ffmpeg's two filters declare no threading (read) | Exhaustive search: exact same vectors | Nothing | From the method, not the LGPL file |
| Other filters | 11,278 KB in 818 files | Varies | Mostly by row | FATE hashes | A few image operations | Several are GPL (hqdn3d, eq, boxblur and others) |
| Loudness (BS.1770) | small | Filters, true-peak upsampling | By file | EBU test signals | Yes, with true peak | From the ITU text, exists |
| Resampling | 352 KB | Multiply and add | By channel | Tolerance | Polyphase resampler | Exists |
| Hashing | small | Memory speed | BLAKE3 yes, MD5 no | Exact | BLAKE3 | Exists |

FFmpeg's test suite (FATE) has 4,801 reference files in its main folder on master. They are hashes of FFmpeg's own output, so they fit bit-exact pieces and are of little use for encoders and floating point.

## Where a GPU helps

**Good fit:** many pixels, the same work on each, small answer: motion search, noise reduction, colour tables, scaling, quality measures.
**Bad fit:** entropy coding (range coder, CABAC, Huffman), container parsing, FLAC. Each step waits for the previous one.

**The copy is not the main obstacle.** One 1080p 4:2:0 frame is 3.1 MB. At about 22 GB/s, a rate reported on forums for PCIe 4 with pinned memory, that is about 0.14 ms each way; a 4K RGBA frame (33 MB) takes about 1.5 ms. A light operation such as 1080p scaling loses most of its gain to the copy, a heavy one does not. On a Mac with shared memory the copy can vanish.

**Encoding is already solved in hardware.** NVIDIA states 910 frames per second for 1080p H.264 at its fastest low-latency preset and 211 at its slowest high-quality one, on an RTX 4090 (P1 and P7), and the pixels can stay on the card. No shader we write will match that.

**ffmpeg already has GPU code** for FFV1 (encode and decode), ProRes, scaling, overlay, deinterlacing, blur, noise reduction (nlmeans), chroma key and more, in Vulkan, CUDA or OpenCL. For motion search and frame interpolation it has three GPU routes, each tied to one maker or system: NVIDIA's optical flow hardware (`vf_fruc_vulkan`), AMD's library, and Direct3D 12 on Windows. The ordinary versions run on the CPU, on one thread as far as the source declares. The gap is therefore small: Macs, and machines without such a card.

### Our own GPU library, for the everyday jobs

Direction given on 28 December: improve the most common uses of ffmpeg first; an own GPU library for media is acceptable.

The gain comes from the whole chain, not from one fast function: hardware decoder, then our functions, then hardware encoder, with every frame staying on the card. One missing function in the middle sends each frame to the processor and back.

| GPU function | ffmpeg on NVIDIA | ffmpeg on a Mac |
|---|---|---|
| Scale | yes | yes |
| Rotate | yes | yes |
| Deinterlace | yes | yes |
| Overlay a picture or text | overlay yes, text no | none |
| Colour space | yes | through `scale_vt` |
| HDR to SDR | OpenCL or libplacebo only | yes, `scale_vt` converts it; bright parts look cut off (ran) |
| Pad | yes | none |

(read, from the filter files on master; Apple's CoreImage filter and libplacebo cover a part in other ways)

First functions: scale with colour conversion in one pass, overlay, HDR to SDR. They are built and measured (step 1). On an M4 they need 1.2 to 2.6 ms per frame and the encoder 4.4 ms, so the chain is as fast as the encoder allows. A GPU function only shortens a job when ffmpeg's version of it takes clearly longer than the encoder. Cutting without re-encoding, probing and audio extraction gain nothing from a GPU.

### What blood-use-gpu gives us

It is not a way to write GPU code in Blood. It is a small set of finished functions: counting JSON objects, one fixed JSON filter, a column sum, one fixed log pattern, a float checksum, part of a BLAKE3 hash, a flag filter. (read)

- No image, video or audio function is in the package, although its benchmark page lists an image result.
- On Vulkan only the flag filter runs on the GPU. The rest falls back to one CPU thread.
- The NVIDIA version allocates and copies the whole input again on every call, from ordinary memory. For video that would cost more than the work.
- An error returns 0, the same as a true zero. There are no tests, one author, and all listed commits are from one day.
- The published speeds are the author's own, on one Apple M5 Pro. Our own run on an M4 does not confirm them: with the copy included, the package's own C code on all cores won in all six cases compared, and one kind of input gave a wrong sum without an error. Details are in `docs/benchmark-mac.md`.

What we can use is the **pattern**: a kernel in the card's own language (Metal, CUDA, GLSL), a thin C layer, and Blood calling it. We would write the kernels, keep buffers between frames, and return real errors. Blood's own `pkg/gpu` and `pkg/shader` describe GPU work but contain no driver.

## Ranking

| Rank | Piece | Gain | Effort | Risk |
|---|---|---|---|---|
| 1 | Video frames to PNG files | ffmpeg's PNG making takes most of the job: 2.2 to 12.4 s with its quickest setting, decoding 1.1 to 3.0 s | Medium | Low: lossless, so every pixel can be checked |
| 2 | MP4 to HLS and back | Very common copies; ffmpeg needs 2.7 to 6.2 s for 2 GB, our `pack` 1.5 s on the same machine | Medium | Medium: many odd files exist |
| 3 | Frame rate conversion and slow motion around Apple's converter | 3.9 times faster than the best ffmpeg command, measured | Small | Low to medium: scene cuts must be found by us |
| 4 | Noise reduction on the Mac's GPU | `nlmeans` takes 82 to 241 ms per 1080p frame on all cores, and is 3 to 6 dB better than the light filter | Medium | Medium: Apple offers a filter of its own; only artificial noise was tested |
| 5 | AAC encoder and decoder on several cores | ffmpeg's encoder uses one core: 10 to 11 s for 10 minutes of sound, 4 to 5 s in its fast setting | High | High: it must sound as good |
| 6 | FFV1 on several cores | Open for 10 bit; for 8 bit ffmpeg's default coder is about as fast as Blood's | Medium | Low, but few people need it |
| 7 | H.264 decoder | No speed gain expected; GIF, PNG and thumbnail tools without ffmpeg | Very high | High: a large standard, and a very fast opponent |
| 8 | FLAC on several cores | 2.3 times faster on one core, but ffmpeg needs only about 1 s for 10 minutes | Small | Low |
| done | Loudness: measure and even out WAV files | Measuring about 50 to 67 times faster, evening out 4.4 to 14 times | done | Nobody has listened to the limiter yet |
| done | MP4: read, cut, sound, join, header to the front | 0.02 to 0.7 times ffmpeg's time | done | A few odd files still differ |
| closed | MKV and WebM to MP4 | 0.12 to 0.38 times ffmpeg's time with many small packets; no safe gain for 2 GB with a high bit rate (1.21 times) | done | Correct; copying sets the pace there |
| done | GIF making | 10 to 15 times from raw frames, 1.5 to 1.9 for the whole job | done | Decoding is the limit now |
| closed | Exporting while the Mac is busy | Low load is no advantage in itself | done | ffmpeg at background priority or on VideoToolbox adds as little |
| closed | Our own motion search for frame interpolation | Apple's converter is as good and faster than our goal | not built | |
| closed | Resize, logo and text, HDR to SDR on the Mac's GPU | 1.08 to 1.11 times; 7 to 18 times less processor time in the process | done | Nothing more to win in speed |

**Never worth it:** an H.264 or HEVC encoder that competes with x264 or x265 on size and quality; an AV1 encoder; all of libavfilter; GPU entropy coding; GPU scaling on its own or GPU FFV1, because ffmpeg has them; a line-by-line port of FFmpeg.

## Plan of attack

The numbers below are fixed now and are not changed after the work starts.

At most three sandboxes are used at once. A step that misses its stop number is dropped and the loss is written down.

### Step 1: GPU functions on the Mac (finished: stopped)

**Result:** 4K to 1080p 1.08 (pass), logo and text 1.08, HDR to SDR 1.09, both together 1.11 (all three below the stop number). Output correct, quality equal. Full report: `docs/benchmark-mac.md`. The numbers fixed beforehand were:

A Blood program with our own Metal functions; Apple's hardware decodes and encodes. The test is a 60 s 4K file with sound. The opponent is the **best ffmpeg command on the same Mac** at the same bitrate, hardware included.

| Job | Pass | Stop |
|---|---|---|
| 4K to 1080p | at least as fast | below 0.8 times ffmpeg's speed |
| Logo and text | 1.5 times faster | below 1.2 |
| HDR to SDR | 1.5 times faster | below 1.2 |
| HDR to SDR with logo and text | 1.5 times faster | below 1.2 |

Correctness: every function within 1 step of 255 of a processor reference; same frame count; sound unchanged; for the resize job, VMAF at most 1 point below ffmpeg's.
Cost: one worker and an existing MacBook Air (M4). No paid GPU.

### Step 2: MP4 reading, cutting and audio extraction (finished: usable, one check only partly met)

**Result:**

- Packet lists, 180 files: **partly met**. 111 are equal to ffprobe's in every field. 56 differ with a known reason, mostly how the length of a packet is reported, 1 without one, and 12 are refused. No wrong packet was found in supported files. Seven of the refused files are cut off; ffprobe lists what is left of them.
- Damaged files: the first hour found a crash. After the repair a new hour with 608 million inputs found none.
- Listing 258,751 packets: 12.8 ms against 525 ms.
- 2 GB file: cutting takes 1.01 times ffmpeg's time, audio extraction 0.06 times.

Full report: `docs/mp4.md`. The numbers fixed beforehand were:

| Test | Pass | Stop |
|---|---|---|
| Packet list equals ffprobe on at least 40 files | all | more than 3 supported files wrong after repair |
| Damaged files, 1 hour and at least 1 million inputs | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |
| Listing at least 100,000 packets | at most ffprobe's time | above 1.5 times |
| Cut and audio extraction on a 2 GB file | at most 1.2 times ffmpeg's time | above 2 times |

Cost: one worker and one standard sandbox.

### Step 3: GIF making (finished: usable, one check missed in two of three cases)

**Result,** median over five generated clips, 4 cores:

| | none | ordered | diffusion |
|---|---|---|---|
| From raw frames, times faster | 12.1 | 10.4 | 15.5 |
| Whole job from 4K, times faster | **1.48, missed** | **1.49, missed** | 1.88 |
| PSNR against ffmpeg | +2.3 dB | +1.5 dB | +1.5 dB |
| File size | 23 % smaller | 14 % smaller | 20 % smaller |

- The misses are above the stop number. A GIF maker that took no time at all would reach 1.50 without dithering, so the work ends here.
- Losses: the screen recording is 1.5 dB worse than ffmpeg in two of three cases, at about 50 dB; the gradient clip is 11 % larger with diffusion.
- A second, slower machine of the same size (3 runs per clip, no dithering) gave less: 6 times faster from raw frames, 1.7 on the screen recording at the lowest, and 1.4 for the whole job. All 385 read-back checks passed there too.

Full report: `docs/gif.md`. The numbers fixed beforehand were:

Colour table, dithering and GIF writing in Blood, on all cores, written from the GIF89a specification and published methods. The opponent is ffmpeg's best palette command, on the same frames.

| Test | Pass | Stop |
|---|---|---|
| Palette, dithering and writing, 4 cores | 3 times faster | below 1.5 |
| Whole job from a 4K H.264 file, 4 cores | 1.5 times faster | below 1.2 |
| Picture against the source | at most 0.3 dB below ffmpeg | more than 1 dB below |
| File size | at most 5 % larger | more than 15 % larger |

Every file must open and give the same frames in two independent readers.
Cost: one worker and one standard sandbox.

### Step 4: exporting while the Mac is busy (finished: stopped)

**Ran** on 28 December, next to a heavy job of 39 s:

- Against the fastest ffmpeg command our export adds only 0.03 and 0.18 of its added time. That comparison flattered us, because that command was chosen on an idle Mac.
- Against light ffmpeg commands there is no advantage: at background priority ffmpeg adds 0.1 s, ours at normal priority 0.6 and 1.1 s. That is past the stop number.
- What is left is a shorter export: 4K to 1080p 8.5 against 15.1 s with ffmpeg entirely on VideoToolbox (about 1.4 times if ffmpeg works in two halves), and 44 against 70 s when both run at background priority. HDR to SDR: 8.4 against 8.7 s, no advantage at normal priority.
- The light commands were run one to three times each.

Full report: `docs/busy-mac.md`. The plan was:

The gain of step 1 is low processor load. This checks whether a person notices it: a fixed processor-heavy job runs on all cores, first alone, then together with our export, then together with the best ffmpeg command. "Added time" is how much later the heavy job ends.

| Test, for resize and for HDR to SDR | Pass | Stop |
|---|---|---|
| Added time for the heavy job, against ffmpeg's | at most one third | more than two thirds |
| Our export under load, against our export alone | at most 1.2 times as long | more than 1.5 times |

A pass means the tool is worth offering for this use. A stop means low load is no reason either.
Cost: a few hours of one worker on the MacBook Air.

### Step 5: frame interpolation on the Mac's GPU (stopped before building)

**Ran** on 28 December, on the MacBook Air: 40 s of 1080p from 30 to 60 frames per second take 14.6 s with Apple's own converter in four parallel parts, and 57.1 s with the best ffmpeg command on all cores, 3.9 times as fast. The rebuilt pictures are 0.07 dB worse in PSNR and 0.7 points better in VMAF, medians over the clips. So this step ends by its own rule, and our motion search is not written. One gap is left: Apple's converter does not look for scene cuts. The full report follows in `docs/frame-rate-mac.md`.

The plan was:

30 to 60 frames per second at 1080p, from file to file, with motion search and blending in our own Metal functions. The opponent is the best ffmpeg command on that Mac, **including the clip cut into parts and run on all cores at once**. Apple's own frame rate conversion, if macOS offers it to programs, is measured as well; if it is as good and as fast, this step ends.

| Test | Pass | Stop |
|---|---|---|
| Whole job, file to file | 3 times faster | below 1.5 |
| Picture: every second frame is removed, rebuilt and compared with the original (PSNR and VMAF, median over the clips) | at most 0.3 dB and 1 point below ffmpeg | more than 1 dB or 3 points below |
| Motion search against an exhaustive processor reference | same vectors in the exhaustive mode | any difference left after repair |

Cost: one worker on the MacBook Air. No paid GPU.

### Step 6: noise reduction on the Mac's GPU (closed: Apple's filter is good enough)

**Result** of step 11, part 1 (`docs/encoders-mac.md`): Apple's filter is 0.6 dB below `nlmeans` and needs 6.2 ms per frame, so by the rule below ours is not written. A first figure of 5.3 dB was wrong: ffmpeg had converted the colours of one side of the comparison.

**Ran** on 28 December: `nlmeans` takes 241 ms per 1080p frame on all cores, 82 ms in a lighter setting; three times the encoder is 13 ms. Its best result is 3.4 to 6.0 dB above that of `hqdn3d`, on artificial noise. Apple also offers a noise filter (macOS 26). It is measured first; ours is written only if Apple's is more than 1 dB below `nlmeans=s=4:p=5:r=9` or needs more than 13 ms per frame.

ffmpeg's noise filters are timed on the Mac during step 5. This step starts only if the good one (`nlmeans`) takes more than three times as long per frame as the encoder at 1080p on all cores, and is visibly better than the light one (`hqdn3d`).

| Test | Pass | Stop |
|---|---|---|
| Whole job, file to file, against the best ffmpeg command | 3 times faster | below 1.5 |
| PSNR against the clean source with added noise | at most 0.3 dB below | more than 1 dB below |

### Step 7: more everyday MP4 jobs (finished: all passed)

**Result:**

- Joining 2, 10 and 100 files: 12 of 12 right, sound and picture 0.0 s apart at the end.
- Joining to 2.2 GB: 0.65 s against 1.55 s, 0.42 times. Header to the front: 0.90 s against 4.03 s, 0.22 times. With the data flushed to the disk 0.66 and 0.18 times. The times vary a lot, because the machine is shared.
- Cut-off files: all eight list the packets that ffprobe finds. `pack` can save five of them.
- Damaged files: an hour with 158 million inputs was clean. Three faults were found in short runs before and repaired.
- Not right: two of 132 public test files in the join check, one of them also in `pack`, and the same six cut and sound jobs as before.

Full report: `docs/mp4.md`. The numbers fixed beforehand were:

Join files without re-encoding, move the header to the front for the web (also turning fragmented files into ordinary ones), and read files that were cut off.

| Test | Pass | Stop |
|---|---|---|
| Join 2 to 100 files with the same settings: packet hashes, decoding, sound in step | all right, at most one audio frame apart at the end | any wrong packet left after repair |
| Join to 2 GB, against ffmpeg's concat copy | at most 1.2 times the time | above 2 times |
| Header to the front, 2 GB, against ffmpeg's faststart copy | at most the same time | above 1.5 times |
| The seven cut-off test files: packets that are fully present | same as ffprobe, or explained | more than 2 wrong |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

Cost: one worker and one standard sandbox.

### Step 8: loudness, measuring and evening out sound (finished: all passed)

**Ran** on 28 December, 4 CPUs:

- Measuring one hour of WAV: 67 times faster than `ebur128` with true peak (at least 44), 34 times faster than two ffmpeg processes side by side.
- Evening out WAV to WAV: 6.6 times faster than the quickest ffmpeg way in the median, 4.4 times where the limiter works hardest.
- Right: 67 checks from EBU Tech 3341 and 3342 within tolerance; four signals that are real recordings could not be fetched. Results are within 0.13 LU of the target and at most 0.03 dB over the peak limit.
- No gain: AAC to AAC (0.99 and 1.02 times), because the encoder sets the pace. On one core, evening out with the limiter gains 0.95 to 2.3 times.
- Different from ffmpeg on purpose: up to 1.5 LU with 6.1 and 7.1 sound, and at sampling rates of 11 kHz and below. A plain calculation from the standard agrees with ours.
- Check on a second machine: all tests pass; one hour measured in 0.50 to 0.61 s against 27.2 to 31.3 s, about 50 times; a real voice recording of 8 minutes (public domain) gave ffmpeg's values and reached all three targets with the true peak at the limit.
- Open: nobody has listened to the limiter.

Full report: `docs/loudness.md`. The numbers fixed beforehand were:

Baseline, **ran** on 28 December: 4 CPUs, ffmpeg 6.1.1, generated stereo sound at 48 kHz, 3 runs each.

| ffmpeg job | 1 hour | 10 minutes |
|---|---|---|
| Read a WAV file | 8.4 s | 1.3 s |
| Measure with `ebur128`, true peak included | 30.0 s | |
| Measure with `loudnorm` | 97.0 s (one run) | |
| `loudnorm` in one pass, WAV to WAV | | 18.3 s |
| `loudnorm` in one pass, AAC to AAC | | 30.3 s |
| Measure an AAC file with `ebur128` | | 5.4 s |
| Change the volume only, AAC to AAC | | 14.3 s |

The usual two-pass `loudnorm` can be replaced by `ebur128` and a plain volume change when no peak goes over the limit. That quicker way is the opponent. Written from ITU-R BS.1770 and EBU R 128, on all cores, with a true-peak limiter for the cases that need one.

| Test | Pass | Stop |
|---|---|---|
| Measure 1 hour of WAV with loudness, range and true peak, 4 cores | 5 times faster than `ebur128` | below 2 |
| Even out WAV to WAV, 4 cores, against the quickest ffmpeg way | 4 times faster | below 2 |
| Test signals of EBU Tech 3341 and 3342 | all within the tolerances given there | any outside after repair |
| Against ffmpeg on all clips | loudness within 0.1 LU, true peak within 0.2 dB, or explained | a wrong value left after repair |
| Result after evening out | within 0.1 LU of the target, 0.5 LU where the limiter works; true peak at most 0.1 dB over the limit | more than 1 LU or 0.3 dB |

From AAC to AAC the encoder takes most of the time. There we expect at most 1.2 times against the quickest way, and only report it.
Cost: one worker and one standard sandbox.

### Step 9: MKV and WebM to MP4 (finished: speed goal missed)

**Ran** on 28 December. The tool is right, the speed goal is lost, and the speed work is stopped.

- Right: of 303 files 278 match the source packet for packet, 25 are refused with a reason, none is wrong. An hour with 801 million damaged inputs was clean.
- Lost: 2 GB with a high bit rate to disk took 1.21 times as long as the fastest ffmpeg copy, past the stop line of 1.0. The plan named the plain copy, against which it is 1.00; the goal of 0.6 is missed either way. `cp` alone takes about as long, so 0.6 cannot be reached there.
- Won: 0.38 times for 2 GB with the length of a film and 0.12 times for an hour of small packets, against the same command.
- How sure: the disk is shared. Other runs of the lost case gave 1.06 and 0.84, and a check on a second machine 0.77 (0.82 s against 1.07 s, 7 runs). None reaches 0.6, so the decision stands.
- The check on a second machine also converted nine files made for it, with H.264, HEVC, AV1 and VP9 and one of them cut off: all packets the same, no message while decoding.

Full report: `docs/mkv.md`. The numbers fixed beforehand were:

Baseline for steps 9 and 10, **ran** on 28 December: 2 GB with H.264 and AAC, 4 CPUs, ffmpeg 6.1.1, input in memory, median of 5 runs. The disk is shared and uneven.

| Job | Time |
|---|---|
| MKV to MP4, ffmpeg copy | 3.7 s |
| The same with the header in front | 4.9 s |
| MPEG-TS to MP4, ffmpeg copy | 2.7 s |
| MP4 to HLS with TS segments | 4.5 s |
| MP4 to HLS with fragmented MP4 | 6.2 s |
| For comparison: our `pack`, MP4 to MP4 | 1.5 s |

A Matroska reader from RFC 8794 and RFC 9559, and a writer that uses our MP4 package, header always in front.

| Test | Pass | Stop |
|---|---|---|
| At least 40 files: packets, times and settings against ffmpeg's own copy | all supported files right, or explained | more than 3 wrong after repair |
| 2 GB, against ffmpeg's plain copy | at most 0.6 times the time | above 1.0 |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

### Step 10: HLS, from MP4 and back (finished)

MP4 to HLS with TS segments and with fragmented MP4; TS files and HLS recordings to one MP4. From RFC 8216 and ITU-T H.222.0.

| Test | Pass | Stop |
|---|---|---|
| Packets, times and segment starts, on at least 40 files; playable in two independent programs | all supported files right, or explained | more than 3 wrong after repair |
| 2 GB MP4 to HLS, both kinds, against ffmpeg | at most 0.6 times the time | above 1.0 |
| 2 GB TS to MP4, against ffmpeg | at most 0.7 times the time | above 1.0 |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

**Result** (`docs/hls.md`): in memory 0.26 and 0.19 of ffmpeg's time for the two kinds of segments and 0.48 for TS to MP4. Written to a disk 0.61, 0.54 and 0.67; the first misses its mark by 0.01, because the disk sets the pace and plain `cp` needs 0.63. No supported file of 204 is wrong. Sound that is not AAC, such as MP3 in MP4, is left out with a message; adding MP3 is the first thing to do if this tool is used.

### Step 11: frame rate and slow motion around Apple's converter (finished: all passed)

**Result** (`docs/frame-rate-mac.md`, `docs/encoders-mac.md`): 3.65 times as fast as the best ffmpeg command; picture 0.11 dB lower and 0.7 VMAF points higher; 97.5 % of the hard cuts without a blended frame, 0.19 false cuts per minute. Apple's converter returns a broken first picture in 2 to 7 % of the runs; the tool notices and asks again. No AV1 encoder of our own: SVT-AV1 preset 8 reaches 144 to 164 frames/s with files 41 to 42 % smaller than Apple's HEVC.

Part 1 is a short measurement: Apple's noise filter (see step 6), and the existing encoders on this Mac at equal quality. It answers whether an encoder of our own could make sense. H.264 and HEVC are ruled out, because the chip does them in hardware. AV1 is looked at further only if no SVT-AV1 preset reaches 60 frames per second at 1080p with files at least 30 % smaller than Apple's HEVC at the same VMAF.

Part 2 is the tool:

`smear --fps 60` and `--slow 2`, file to file, with Apple's converter in parallel parts, our own scene cut detection, and the existing decoder and encoder path. Sound is copied for `--fps`.

| Test | Pass | Stop |
|---|---|---|
| Whole job, 1080p 30 to 60, against the best ffmpeg command on all cores | 3 times faster | below 1.5 |
| Picture, measured as in step 5 | at most 0.3 dB and 1 point below ffmpeg | more than 1 dB or 3 points below |
| Hard cuts, at least 60 in generated and free clips | no blended frame at 95 % of them; at most one false cut per minute | below 80 %, or more than five false cuts per minute |
| Seams between the parallel parts | same frames as in one part, or no visible jump | a visible jump left after repair |
| Output file | right frame count, length within one frame, sound packets unchanged | anything else |

Cost: one worker on the MacBook Air.

### Step 12: video frames to PNG files (finished: passed by the median)

**Result** (`docs/frames.md`): from raw pictures 4.2 times as fast as the best ffmpeg command, the whole job 2.3 times, both as medians of six clips. A screen recording reaches only 2.2 and 1.4 times, and on short, simple clips there is little or no gain. On the two films the files are 13 and 11 % larger than those of the best ffmpeg command.

Baseline, **ran** on 28 December: 300 frames of 1080p from H.264, 4 CPUs, ffmpeg 6.1.1, 2 runs each.

| Clip | Decode to RGB and pipe | PNG, ffmpeg's default | PNG, quickest compressed setting |
|---|---|---|---|
| Test pattern | 1.10 s | 3.86 s | 2.21 s |
| Fractal | 2.54 s | 11.50 s | 7.16 s |
| Noisy pattern | 3.03 s | 33.89 s | 12.38 s |

A PNG encoder made for video frames, on all cores; ffmpeg decodes. JPEG is left out: 600 noisy frames take 12.0 s, of which decoding is 6.8 s, so at most 1.8 times could be won.

The opponent is the fastest ffmpeg setting that compresses and whose files are at most 10 % larger than ours.

| Test | Pass | Stop |
|---|---|---|
| Pixels against the source, in two independent programs | all equal | any difference left after repair |
| PNG making alone, from raw frames, 4 cores, median | 4 times faster | below 2 |
| Whole job, MP4 to PNG files, 4 cores, median | 2 times faster | below 1.4 |
| Size against ffmpeg's default setting, all clips together | at most 15 % larger | more than 30 % larger |
| Strange sizes, broken input | no crash, no hang, at most 1 GB at 1080p | a memory fault in plain Blood code |

Cost: one worker and one standard sandbox.

### Step 13: FFV1 on all cores, on Linux (finished: passed)

Result: writing 2.4 to 3.7 times and reading 2.2 to 4.0 times as fast as ffmpeg; ffmpeg's own default 10-bit files gain only 3 to 19 % in reading, because they consist of few slices. Report: `docs/ffv1.md`.

Asked for on 28 December: an encoder and decoder of our own, on Linux. FFV1 is the lossless video codec of archives.

**A correction first.** The FFV1 rows in "What we measured" used ffmpeg's range coder. For 8 bit, ffmpeg's default is the Golomb-Rice coder, about twice as fast at the same size. **Ran** on 28 December, 4 CPUs, 96 frames of 1080p 8 bit, in memory:

| ffmpeg | Encode | Decode | Size |
|---|---|---|---|
| Default coder, 16 slices | 1.79 s (one thread 5.46 s) | 1.64 s | 165 MB |
| Range coder, 16 slices | 3.44 s | 3.31 s | 167 MB |

So for 8 bit the lead of Blood's code is mostly gone. Above 8 bit ffmpeg needs the range coder, as far as we know, and most archives are 10 bit. That is where a gain is possible. A first gate comes before the building: if neither 8 nor 10 bit reaches 1.2 times ffmpeg's speed on one core, the step ends.

| Test | Pass | Stop |
|---|---|---|
| Lossless in both directions with ffmpeg | all | any difference left after repair |
| Encode, 10 bit 4:2:2, 4 cores, against the fastest ffmpeg FFV1 command of the same size | 2 times faster | below 1.3 |
| Encode, 8 bit 4:2:0, 4 cores | 1.3 times faster | below 1.0 |
| Decode, 10 bit 4:2:2, 4 cores | 1.3 times faster | below 1.0 |
| Size with the same settings | at most 2 % larger | more than 5 % |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 1 GB at 1080p | a memory fault in plain Blood code |

### Step 14: AAC on all cores, on Linux (finished: passed, one clip below the bit rate)

**Result** (`docs/aac.md`): writing 4.8 to 5.2 times as fast as the quickest other command of comparable quality and 33 to 40 times as fast as ffmpeg's default, reading 9 times as fast as ffmpeg. Quality at 128 kbit/s is above ffmpeg's default in the median by two meters; by one of them fdkaac is better. A clip with 4 s of silence comes out 17 % below the bit rate. No listening test was conducted.

Also asked for on 28 December: a more common codec. AAC is the sound of nearly every MP4. ffmpeg's encoder uses one core and sets the pace whenever sound is changed (step 8). An AAC encoder was on the list of things never worth it; this measurement and the request changed that. Quality is the risk.

**Ran** on 28 December, 4 CPUs, 10 minutes of stereo, 128 kbit/s: ffmpeg's default 9.8 to 11.1 s, its fast setting 4.3 to 5.0 s, `fdkaac` 3.3 to 3.8 s. ffmpeg decodes the result in about 0.6 s.

| Encoder | Pass | Stop |
|---|---|---|
| Valid in two independent decoders, length exact | all | any left wrong after repair |
| Quality at 128 kbit/s, median, against ffmpeg's default (ViSQOL or PEAQ) | at most 0.1 points below | more than 0.3 below |
| Worst single clip | at most 0.3 below | more than 0.7 below |
| WAV to M4A on 4 cores, against the fastest single command that is not worse | 3 times faster | below 1.5 |

| Decoder, only after the encoder has passed | Pass | Stop |
|---|---|---|
| Samples against ffmpeg's | below 1 step of 16 bit (RMS) | audible or growing difference |
| 1 hour on 4 cores | 2 times faster | below 1.2 |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

### Step 15: an H.264 decoder, on Linux (finished: correct, speed mark missed by 1 to 2 %)

**Result** (`docs/h264.md`): all 105 conformance streams of the supported forms, 94 files of x264 and six whole films are decoded bit for bit; 128 streams of other forms (mostly interlaced or more than 8 bit) are refused by name. On 4 processors it takes 1.01 times ffmpeg's time at 1080p and 1.02 times at 4K, where 1.00 was the mark: a tie. On one processor it takes 1.42 and 1.33 times as long. Key frames alone are 2.5 times as fast. An hour of damaged streams found nothing. Later: thumbnails from key frames in `bbframes`, which is where this decoder gains time.

Asked for on 28 December, after AAC and FFV1. H.264 and HEVC decoders stood on the list of things never worth it, and the reason has not changed: ffmpeg's is written in assembly and uses four cores almost fully, so equal speed is the best we expect. The use is another one: decoding is most of what is left in GIF making and thumbnails, and with a decoder of our own these tools would not need ffmpeg for H.264 files. An encoder is not part of it.

Constrained Baseline, Main and High, progressive, 8 bit 4:2:0. Everything else is refused with a message.

| Test | Pass | Stop |
|---|---|---|
| The JVT conformance streams of these profiles, bit for bit | all | any wrong picture left after repair |
| 60 files from x264 and real clips, against ffmpeg's pictures | all equal | any difference left after repair |
| Speed on 4 cores, 1080p and 4K, median, against ffmpeg | at most the same time | more than 2 times as long |
| Gate on one core, before the work on several cores | reported | more than 3 times as long as ffmpeg on one thread |
| Damaged streams, 1 hour | no crash, no hang over 5 s, at most 1 GB at 1080p | a memory fault in plain Blood code |

### Step 16: sound rate and channels, on Linux (finished: all passed, no gain from an MP4)

**Result** (`docs/resample.md`): one hour of 48 kHz stereo WAV to 16 kHz mono in 0.13 to 0.19 s, 4.7 to 5.1 times as fast as ffmpeg's fastest single command. Less aliasing than ffmpeg's default. When the sound comes out of an MP4, decoding takes most of the time and the whole job is 6 to 15 % slower than ffmpeg alone; an AAC decoder of our own (step 14) could change that. Between odd rates such as 48,000 and 47,999 Hz it is 2.8 times slower.

Changing sound to 16 kHz mono for speech recognition is one of the most used ffmpeg sound commands. Steps 13 to 17 run side by side, each on its own test machines. First gate: one core of ours at least half as fast as one core of ffmpeg, at the quality of ffmpeg's default.

| Test | Pass | Stop |
|---|---|---|
| Aliasing and noise, sweeps and tones | not worse than ffmpeg's default | more than 6 dB worse below 90 % of the new band |
| Length and time offset | exact length, offset at most 1 sample | anything else left after repair |
| One hour 48 kHz stereo to 16 kHz mono, 4 cores, against ffmpeg's fastest single command of the same quality | 3 times faster | below 1.5 |
| Broken WAV files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

### Step 17: MP3, on Linux (finished: passed, one clip between pass and stop on one meter)

**Result** (`docs/mp3.md`): reading 14 times as fast as ffmpeg, 5.5 times as fast as eight ffmpeg side by side; writing 4.6 times as fast as LAME's quickest setting. Quality at 128 kbit/s is level with LAME's default in the median by two meters; the worst clip is 0.44 below by one of them. Nobody has listened yet.

Reading first, writing second. First gate: the decoder on one core takes at most 3 times as long as ffmpeg on one thread. The encoder stops if its median quality at 128 kbit/s stays more than 0.3 points below LAME, which ffmpeg uses.

| Test | Pass | Stop |
|---|---|---|
| Decoder accuracy, ISO 11172-4 limits | within the limits | any file outside after repair |
| One hour to WAV, 4 cores, against ffmpeg's fastest | 2 times faster | below 1.2 |
| Encoder quality at 128 kbit/s, median, against LAME's default | at most 0.1 points below | more than 0.3 below |
| WAV to MP3, 4 cores, against the fastest single command that is not worse | 3 times faster | below 1.5 |
| Damaged files, 1 hour | no crash, no hang over 5 s, at most 256 MB | a memory fault in plain Blood code |

### Step 18: an HEVC decoder, on Linux (finished: correct, about 1.1 to 1.4 times as fast on 4 cores)

Result: 147 of 147 supported conformance streams exact; 0.70 to 0.89 of ffmpeg's time on 4 cores, level on one. Pictures that ffmpeg 6.1 gets wrong are right here, by the checksums in the streams. Still open: files of x265 with `keyint=1` are refused because of their profile, and a refused file leaves an empty output file. Report: `docs/hevc.md`.

Main and Main 10, from ITU-T H.265. It was left out at first; the H.264 decoder reaching about ffmpeg's speed on four cores in first timings changed that.

| Test | Pass | Stop |
|---|---|---|
| Conformance streams and at least 60 x265 files | every picture equal | any difference left after repair |
| 1080p and 4K on 4 cores, against ffmpeg | at most the same time | more than 2 times as long |
| One core, against ffmpeg with one thread (gate) | reported | more than 3 times as long |
| Damaged streams, 1 hour | no crash, no hang over 5 s, at most 1 GB at 1080p | a memory fault in plain Blood code |

### Step 19: a fast H.264 encoder for previews, on Linux (finished: correct, speed mark missed)

Result: a median of 1.24 times as fast as the fastest ffmpeg command on 4 cores; the mark was 1.5. All 160 test files decode to exactly the pictures of the encoder. On the way a fault in our own H.264 decoder was found and repaired: pictures 16 pixels wide were decoded wrongly. Since then the decoder also needs 5 to 10 % less time on 4 threads. Report: `docs/h264enc.md`.

Speed first, larger files accepted, from ITU-T H.264. It does not compete with x264's slower settings.

| Test | Pass | Stop |
|---|---|---|
| Valid files, at least 200 combinations, two decoders | every picture equals the encoder's own | any left wrong after repair |
| 1080p and 4K on 4 cores, against the fastest command with x264 `ultrafast` | 1.5 times faster | below 1.1 |
| Size at equal quality against `ultrafast` | at most 10 % larger | more than 30 % larger |
| One core, against `ultrafast` with one thread (gate) | reported | below 0.8 times its speed |

### Step 20: ProRes on Linux (finished: passed)

Result: writing 2.5 to 3.1 times, reading 2.5 to 3.2 times as fast as ffmpeg. Apple's decoder on a Mac plays all six test files; its samples differ from ffmpeg's by at most one step, except in the last column of the file with an odd width. Report: `docs/prores.md`.

ProRes 422 in all its kinds and 4444, from SMPTE RDD 36: first ffmpeg's encoders and decoder are measured, then one core is tried. The Mac has a chip for it, so this is for Linux.

| Test | Pass | Stop |
|---|---|---|
| One core against ffmpeg with one thread (gate) | reported | neither encoder nor decoder reaches 1.1 times its speed |
| Encode 1080p and 4K on 4 cores, against ffmpeg's fastest ProRes encoder at the same size and quality | 1.5 times faster | below 1.1 |
| Decode on 4 cores | 1.3 times faster | below 1.0 |
| Decoded samples against ffmpeg | at most 2 steps of 10 bit apart | any larger difference left after repair |
| Damaged files, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault in plain Blood code |

### Step 21: the Linux tools on the Mac (finished: all six work, same bytes as on Linux)

`bbmp4`, `bbgif`, `bbmkv`, `bbloud`, `bbhls` and `bbmp3` have been tested and timed on Linux only. Build them on the Mac, run their tests, compare their output with that of Linux, and time each main job against ffmpeg there. There is no pass mark: the question is what holds and what does not.

### Step 22: faster copying in the MP4 tool, on Linux (finished, marks missed)

Asked for on 28 December. Headers are read quickly already; what is left is moving the media data of large files.

| Test | Pass | Stop |
|---|---|---|
| All earlier checks of `docs/mp4.md` | same results | any new wrong result left after repair |
| Cut, join and pack of 2.2 GB in the page cache, against today's tool | at most half the time | below 1.2 times as fast |
| The same against the fastest ffmpeg copy | at least 3 times as fast | reported |
| On a file system that shares blocks | at most 0.1 s | reported |
| Damaged files, 1 hour | no crash, no hang over 5 s, under 256 MB | a memory fault in plain Blood code |

Result: cutting, packing and joining take 0.47, 0.67 and 0.71 of the earlier time (mark 0.5) and 0.44 to 0.50 of the time of ffmpeg's best copy (mark a third): memory speed sets the pace. `pack --in-place` moves the header of a 2.2 GB file in about 0.1 s on ext4 and XFS. If that is interrupted, players may not read the file until the same command is run again; 250 sudden stops were all repaired that way. Report: `docs/mp4.md`.

### Steps 23 to 35: everything else worth having (started together; all finished on 29 December)

Asked for on 28 December: a worker for each, side by side. "Pass" and "stop" are the main speed marks; the full list for each is in its own report. Correct results come first everywhere, and all but the last include an hour of damaged input. All on Linux, 4 cores.

| Step | Tool | Job | Pass | Stop |
|---|---|---|---|---|
| 23 | `bbscale` | Resizing video frames on all cores, on Linux | 2 times faster than the fastest ffmpeg command of the same quality | below 1.2 |
| 24 | `bbconvert` | One command that makes a video smaller, on Linux | whole job 1.3 times faster than the fastest ffmpeg command | below 1.0 |
| 25 | `bbedit` | Everyday picture edits on all cores, on Linux: crop, rotate, logo, fade | 2 times faster than the fastest ffmpeg command | below 1.2 |
| 26 | `bbtitles` | Text and burned-in subtitles on all cores, on Linux | 2 times faster than ffmpeg with libass or drawtext | below 1.1 |
| 27 | `bbsound` | Everyday sound edits on all cores: mix, volume, fades, trim silence | 3 times faster than the fastest of ffmpeg and SoX | below 1.5 |
| 28 | `bbthumbs` | Thumbnails from key frames | 20 thumbnails 2 times faster than the fastest ffmpeg way | below 1.2 |
| 29 | `bbav1` | An AV1 decoder on all cores | at most 1.5 times the time of dav1d | above 4 times |
| 30 | `bbvp9` | A VP9 decoder on all cores | at most the time of ffmpeg | above 2 times |
| 31 | `bbopus` | Opus sound, decoder and then encoder, on all cores | decode 2 times faster, encode 2 times faster at the quality of libopus | below 1.2 |
| 32 | `bbjpeg` | JPEG images, reading and writing, on all cores | frames to JPEG 2 times faster than the fastest of ffmpeg and libjpeg-turbo | below 1.2 |
| 33 | `bbwebp` | WebP images, reading and writing, on all cores | 2 times faster than libwebp at about the same size | below 1.2 |
| 34 | `bbflac` | FLAC sound, reading and writing, on all cores | write 3 times, read 2 times faster than the fastest of ffmpeg and flac | below 1.5 and 1.2 |
| 35 | `libs/nvidia/` | NVIDIA cards: which jobs pay, code and a test kit ready to run | code and test kit ready, with an upper limit for the bill | no job likely to win |

AV1 was expected to lose against dav1d, and it does.

Finished so far:

- **Step 23, resizing:** a median of 1.80 times as fast as the fastest ffmpeg command of the same quality, so the mark of 2 is missed. 4K to 1080p 2.1 to 2.2 times, enlarging only 1.3 to 1.4. Raw pictures and Y4M only. Report: `docs/scale.md`.
- **Step 24, a smaller video in one step:** right files, a size limit that is kept, but only 1.07 times as fast as the fastest ffmpeg command (0.98 to 1.19); 1080p to 720p is a tie, by the letter just below the stop mark, and the tuning ended there. Report: `docs/convert.md`.
- **Step 25, edits:** a median of 2.36 times as fast (1.94 to 3.16), a vertical flip at 1080p misses the mark. Raw pictures only, so little of it is seen next to decoding and encoding. Report: `docs/edit.md`.
- **Step 26, titles:** a median of 2.06 times as fast as the fastest single ffmpeg command, 1.83 against several ffmpeg at once, so the mark of 2 is missed there. No Arabic, Hebrew, Indic or Thai text, no fonts with PostScript outlines, no ASS styles. Report: `docs/titles.md`.
- **Step 27, sound:** the marks are met except for cutting (2.6) and joining (2.8 to 3.0). Results are within one step of exact arithmetic. Nobody has listened yet. Report: `docs/sound.md`.
- **Step 28, thumbnails:** a median of 2.54 times as fast (1.86 to 5.94); two of five films in 4K stay just below the mark. Only H.264 with 8 bits and 4:2:0 in MP4 and MOV. Report: `docs/thumbs.md`.
- **Step 29, AV1:** every picture is right, film grain included. 1.22 times the time of ffmpeg with dav1d at 1080p and 1.36 at 4K, 1.65 times on one core. No WebM, no 4:2:2, 4:4:4 or 12 bits. See [av1.md](av1.md).
- **Step 30, VP9:** every picture is right. 0.84 of ffmpeg's time at 1080p and 0.86 at 4K on 4 cores (0.93 in a second test), 1.4 times its time on one. See [vp9.md](vp9.md).
- **Step 31, Opus:** reading 6.9 to 8.1 times and writing 3.6 times as fast as the quickest other command. Speech at 32 kbit/s is slightly worse than with libopus, because the encoder has no speech mode. Nobody has listened yet. Report: `docs/opus.md`.
- **Step 32, JPEG:** writing is 2.02 times as fast as a threaded program around libjpeg-turbo, just at the mark, and about 5 times as fast as ffmpeg. Reading is 1.35 times as fast, 1.08 for 1080p alone. Report: `docs/jpeg.md`.
- **Step 33, WebP:** writing is 4.95 times (lossless) and 2.4 times (lossy) as fast as libwebp at its fastest; one noisy clip reaches 1.7. Reading lossy files is slower than libwebp, 0.60 to 0.85 of its speed. Report: `docs/webp.md`.
- **Step 34, FLAC:** reading 2.31 times as fast as ffmpeg (24 bit: 1.72). Writing 1.80 times as fast as `flac` with four threads, so the mark of 3 is missed; against `flac` without its checksum only 1.26, which is below the stop mark. The checksum cannot be shared among cores. Report: `docs/flac.md`.
- **Step 35, NVIDIA:** run on real cards on 29 December. On a T4, from file to file, noise reduction is 7.4 times (light) and 7.2 times (strong) as fast as the best ffmpeg command. HDR to SDR is only 1.10 times as fast, 1.05 on one of two clips: not worth having there. That machine had two slow processors, which favours our side. On an L4 without decoder and encoder the filters alone were 9.8 and 12 times as fast, HDR to SDR 0.95, a loss. All 54 checks of the pictures passed on both cards. Report: `docs/nvidia.md`.

### Jobs left out on purpose

- Conversions to several sizes at once: more encoding, so the encoder limits them even more.

## Steps 36 to 47: the gaps that matter most

Started together on 29 December 2026, each in a sandbox of its own. The numbers were fixed before the work.

| Step | Name | What | Pass | Stop |
|---|---|---|---|---|
| 36 | `h264final` | Good size at x264's usual settings. **Done**: met on the clips of the report; on 13 other scenes 3 % smaller by VMAF, 3 % larger by SSIM, then a second round, step 48 | at most 10 % larger than x264 `medium` in its time | x264 `veryfast` smaller and faster |
| 37 | `hevcenc` | HEVC writing. **Done**: 16 % smaller than x265 in the same time on the clips of the report; on 13 other scenes 11 to 15 % smaller than `superfast` and `veryfast` by VMAF, 17 and 5 % by SSIM | at most 5 % larger than x265 in the same time | an x265 preset faster and 25 % smaller |
| 38 | `vp9enc` | VP9 writing, and WebM files. **Done**: on 13 other scenes 21 % (VMAF) and 27 % (SSIM) smaller than libvpx `good -cpu-used 5`, in 0.4 times its time | at most 5 % larger than libvpx in the same time | a libvpx setting faster and 25 % smaller |
| 39 | `av1enc` | AV1 writing. **Done**: on the clips of the report 3 % smaller than SVT-AV1 in the same time; on 13 other scenes 10 % smaller than preset 10 and 8 % larger than preset 9 by VMAF | at most 10 % larger than SVT-AV1 in the same time | a preset faster and 35 % smaller |
| 40 | `h264more` | H.264 decoder: interlaced, 10 bits, 4:2:2. **Done**: all pictures right, also 39 of 800 where ffmpeg is wrong; 0.93 of its time on 4 processors | every picture right, today's speed within 1 % | any wrong picture |
| 41 | `ac3` | AC-3 and E-AC-3 decoder. **Done**: 3.4 to 4 times the newest ffmpeg; one real E-AC-3 file misses the limit, because ffmpeg has a wrong table | within 1 step, 3 times faster | below 1.5 |
| 42 | `dts` | DTS decoder, core first. **Done**: 7.6 times the newest ffmpeg; DTS-HD Master Audio gives the core only | within 1 step, 3 times faster | below 1.5 |
| 43 | `vorbis` | Vorbis decoder, and Vorbis to AAC in `bbmkv`. **Done**: 7.1 to 8.8 times | within 1 step, 3 times faster | below 1.5 |
| 44 | `net` | HTTP input, live HLS, RTMP. **Done**: all checks met; SRT, RTSP and encrypted HLS are not there | nothing lost, at most ffmpeg's time | parts lost that ffmpeg gets |
| 45 | `capture` | Screen, sound and camera on Linux. **Done**: 0.02 to 0.11 % lost against 1.1 to 1.9 %, 0.64 of the processor time in the median, 0.86 on one content; X11 only, no real camera tried | at most ffmpeg's lost frames, 0.8 of its processor time | twice the lost frames |
| 46 | `subs` | Subtitle tracks: list, take out, add, convert. **Done**: all checks met; adding to MKV is not there | all right, adding at most ffmpeg's time | any wrong left |
| 48 | `h264keep` | Second round for `--final`. **Done**: on 13 other scenes 4 % (VMAF) and 3 % (SSIM) smaller than x264 `medium`, in 0.83 times its time | on films not used for tuning at most 5 % larger by VMAF and by SSIM, in at most x264's time | three honest hours without a gain |
| 49 | `hevckeep` | Second round for `bbhevcenc`. **Done**: 4 % smaller than before in 13 other scenes, 15 % (VMAF) and 18 % (SSIM) smaller than x265 `superfast` | on films not used for tuning at most 5 % larger than the nearest x265 preset by VMAF and by SSIM | three honest hours without a gain |
| 47 | `dropin` | One program with ffmpeg's command line; what is missing goes to the installed ffmpeg. **Done**: 36 of 60 everyday commands are done by ours; whatever encodes film pictures goes to ffmpeg | 300 commands with the result of ffmpeg, half of 60 everyday ones done by ours | any option silently ignored |
| 50 | `av1keep` | Second round for `bbav1enc`. **Done**: on 13 other scenes 11 % (VMAF) and 13 % (SSIM) smaller than SVT-AV1 preset 10 in about its time; the worst scene is 1 % larger, before 14 % | on films not used for tuning at most 5 % larger than the nearest SVT-AV1 preset by VMAF and by SSIM | three honest hours without a gain |
| 51 | `dropmore` | Subtitles, network and the newer decoders in `dropin`. **Done**; recordings stay with ffmpeg | 60 commands for each part with the result of ffmpeg | any silent difference |
| 52 | `dropenc` | Film encoding in `dropin`: H.264, HEVC, VP9 and AV1 with the options of ffmpeg, and the filters before them | for each preset that is taken over quality and size not worse than ffmpeg's encoder on 20 other clips, 1.2 times as fast | the median misses by more than 5 % |
| 53 | `ffprobe` | A program with ffprobe's command line, package `probe/`. **Done**: 50 of 60 everyday commands, 21 times as fast in the median and 5.9 at the lowest; no frames, and only the form of version 6.1 | output the same byte for byte, 80 % of the usual commands done here, 5 times as fast | any silent difference |

## Following Blood's releases

Seven releases came out between 22 and 27 December. Version 0.0.24 removed or changed 2,948 lines of the public interface; 0.0.25 broke nothing. Version 0.0.23 repaired loops that two earlier releases had compiled wrongly.

- Pin one exact version in the repository. Move on purpose, at most once per step, never in the middle of one.
- To move: read the release notes, run `blood rewrite --to`, then the full comparison against ffmpeg on the old and new compiler. Any changed output stops the move.
- Compare output with ffmpeg on every change, because the compiler itself can be wrong.
- Use few packages, keep our own code plain, and keep the C boundary narrow.
- Stop following if one move takes more than half a day of worker time twice in a row.

## What stands between this and wide use

This list describes the starting point on 29 December 2026. See [the current command coverage](everyday.md) for the changes since then.

1. **No single program** (step 47 is for this). There are about 30 tools. Many of them take and give raw pictures or WAV, so an everyday job needs several of them in a row. Only `bbconvert` (step 24) goes from an MP4 to a smaller MP4 in one command.
2. **No encoder for final files.** `bbh264enc` is quick and makes larger files, for previews. There is nothing at the level of x264 at its usual settings, and nothing that writes HEVC, VP9 or AV1.
3. **The gain shrinks in whole jobs.** Single steps are 2 to 9 times as fast, but decoding and encoding take most of the time: 1.07 times for a smaller MP4, 1.1 on a Mac.
4. **Ordinary files are refused.** Interlaced H.264, H.264 with 10 bits, some valid HEVC, and VP8. AC-3, DTS and Vorbis sound can be decoded since 29 December, but only Vorbis is joined to another tool so far (`bbmkv mp4 --sound aac`). Subtitle tracks are handled by `bbsubs` and kept by `bbmkv` since 29 December.
5. **Few machines.** Nearly everything was measured on one kind of machine: Linux, AMD, 4 cores. Seven command line tools ran on a Mac. Windows and Linux on ARM were not tried. Builds for Intel and AMD need AVX2.
6. The original tools required separate builds. The [current build instructions](../README.md#build-from-source) cover the combined CLI.
7. **No use in earnest yet.** Each tool had about an hour of damaged input. Nobody has listened to the sound encoders. Blood itself is at version 0.0.25 and changes often.

## Risks worth knowing

- Blood says itself that its safety checker still accepts some unsafe programs. "Safer than C" for damaged files is therefore a hope to test, not a fact. ffmpeg's MP4 reader did have such faults this year (CVE-2026-96611 and CVE-2026-52297, both before version 9.0).
- Blood takes no outside pull requests, so a fault we find waits for its authors.
- Default builds for Intel and AMD need AVX2.
- Implement from published specifications and independently authored code. Use the FFmpeg CLI to compare results.

## Not known

- Whether lower processor time also saves battery. Measuring energy needs administrator rights on the Mac.
- Whether a Mac with more than one encoder engine would change the result of step 1.
- How fast ffmpeg's noise reduction and frame interpolation are on the Mac. The 927 ms is from a Linux machine.
- How Blood's packages behave with damaged files, real footage, 10-bit video and ARM processors. Only valid generated files were tested, on one x86 machine.
- How well Blood scales over several cores. The packages we measured do not try.
- Newer ffmpeg versions on Linux. We measured 6.1.1, which Ubuntu ships.
