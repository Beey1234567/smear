# NVIDIA cards: noise reduction and HDR to SDR

29 December 2026. Blood v0.0.25, ffmpeg 9.1 (BtbN build of 28 December). Measured on a T4 (whole jobs, Google Colab) and on an L4 (filters alone).

1. **Noise reduction wins clearly: 7.4 and 7.2 times faster than the best ffmpeg command**, file to file on a T4, with the settings that are quickest on each side. The mark was 1.3. The picture is as good.
2. **HDR to SDR is not a gain worth having on a T4: 1.10 times**, 1.15 on one clip and 1.05 on the other, which is the mark for dropping a job.
3. On an L4, with raw pictures from memory to memory, HDR to SDR **lost: 0.95 times**. Noise reduction won by 9.8 and 12.0 times there. That run has no decoder and no encoder in it.
4. **What limits HDR to SDR is the card's decoder and encoder.** Without any tone curve between them they manage 282 pictures per second; we make 246, ffmpeg 215. A filter that takes no time at all could reach 1.31.
5. **The T4 machine had two slow processors, which favours our side.** For HDR to SDR that may be the whole gain. For noise reduction it matters little: ffmpeg needed 1 s of processor time in a run of 10 s.
6. **Users did not get these numbers by default.** With the number of parts that the tool chose by itself the ratios were 4.7, 5.8 and 1.05. The choice is new now, but could not be tried on a card.
7. The kernels are plain Blood, with Blood's checks of every index still in them. They are right on both cards: 54 of 54 cases within 1 step of 8 bits of exact arithmetic.
8. On the T4 the tool converted one damaged file without a word. That was a missed fault. It is repaired here, and not tried on a card either.
9. ffmpeg's best commands were `nlmeans_vulkan` and `libplacebo`, both with Vulkan's decoder and encoder; its OpenCL filters and those on the processor were slower.
10. Not measured: an L4 or any newer card with the whole job, a machine with more processors, cards with several encoders. No further run is planned.

## Results

### Whole jobs on a T4

From a file in memory to a file in memory, median of 10 runs after a warm-up, in turns, range in brackets. Tesla T4 (2 decoders, 1 encoder), driver 580.82.07, **2 processors at 2.0 GHz**, 12 GB. Raw: [t4-race.txt](../libs/nvidia/results/t4-race.txt), [t4-race.json](../libs/nvidia/results/t4-race.json).

| Job | Clip, pictures | bbnvidia | Best ffmpeg command | Times faster | Processor time | |
|---|---|---|---|---|---|---|
| Noise reduction, 5 and 9 | `ride`, 236 | 1.29 s (1.28 to 1.33) | 9.76 s (9.68 to 9.87) | **7.55** | 0.46 s, 0.99 s | pass |
| | `tears`, 245 | 1.05 s (1.04 to 1.09) | 7.57 s (7.53 to 7.66) | **7.22** | 0.46 s, 0.91 s | pass |
| | `dancers`, 236 | 1.29 s (1.28 to 1.32) | 9.55 s (9.40 to 9.67) | **7.42** | 0.45 s, 0.97 s | pass |
| Noise reduction, 7 and 15 | `ride`, 118 | 2.04 s (2.03 to 2.07) | 13.75 s (13.73 to 13.76) | **6.75** | 0.40 s, 0.97 s | pass |
| | `dancers`, 118 | 1.79 s (1.77 to 2.03) | 13.77 s (13.29 to 14.05) | **7.68** | 0.41 s, 0.98 s | pass |
| HDR 4K to SDR 1080p | `coaster`, 1440 | 5.84 s (5.83 to 5.88) | 6.70 s (6.68 to 6.92) | **1.15** | 1.23 s, 3.05 s | between |
| | `driving`, 1440 | 6.10 s (6.08 to 6.14) | 6.40 s (6.38 to 6.60) | **1.05** | 1.25 s, 3.18 s | **on the stop mark** |

| Job | Median of the clips | Marks fixed before: pass 1.3, stop below 1.05 | With the old default for parts, first clip |
|---|---|---|---|
| Noise reduction, patches of 5, search of 9 | 7.42 | pass | 4.67 |
| Noise reduction, 7 and 15 | 7.21 | pass | 5.81 |
| HDR to SDR | 1.10 | between the marks | 1.05 |

**The two slow processors favour our side.** Everything that ffmpeg does on the processor, such as starting, passing pictures between its parts and filtering there, weighs more on such a machine; `bbnvidia` does little there. For noise reduction the numbers say that this is small: ffmpeg waits for the card in nine of ten seconds. HDR to SDR has a gain of 10 %, and ffmpeg used the processor for 3.1 s of a run of 6.7 s, so that gain may be gone on an ordinary machine. `nlmeans` on the processor never finished in its time on the T4 machine; it would do better elsewhere, but it was ten times slower than OpenCL on the L4 machine too.

The noise clips are short, 118 to 245 pictures. Starting the program and opening decoder and encoder then weigh more on the faster side, which is ours.

**The picture.** Against the clip without the added noise, ours is 0.1 to 0.3 dB better than ffmpeg's (luma, 35.4 to 46.0 dB). Against each other the two sides have 42.6 to 52.6 dB for noise reduction and 29.1 and 29.4 dB for HDR, where the tone curves differ. The files have the same size within 5 %.

### What limits HDR to SDR

| Pictures per second on the T4, 4K HEVC with 10 bits to 1080p H.264, clip `coaster` | |
|---|---|
| One decoder alone, two at once | 269, 452 |
| Decoder, resize and encoder of ffmpeg without a tone curve, 1 process | 253 |
| The same, 2 and 4 processes: **the most this card gives** | 282, 281 |
| bbnvidia, whole job | 246 |
| ffmpeg with `libplacebo`, whole job | 215 |
| Our kernels alone, no decoder, no encoder | 669 |

The kernels need 1.5 ms for a picture and the engines 3.5 ms. We already reach 87 % of what the card can give, and even all of it would only be 1.31 times ffmpeg's speed. A faster filter cannot change that. A card with more or faster engines moves the limit for both sides alike.

Noise reduction is the opposite: there decoder and encoder manage 291 to 300 pictures per second, ffmpeg's filter 9 to 32, ours 58 to 233.

### Filters alone on an L4

Raw pictures from memory to memory, **no decoder and no encoder**, so this says nothing about the marks. L4, driver 620.70.10, in a container with CUDA and OpenCL only, 20 processors by the system's count (`nproc` says 4). Vulkan was missing there, and with it ffmpeg's best filters. Every picture crosses to the card and back on both sides. Raw: [l4-filters.txt](../libs/nvidia/results/l4-filters.txt).

| Job | Pictures | bbnvidia | Best ffmpeg command | Times faster | Kernels alone, per picture |
|---|---|---|---|---|---|
| Noise reduction, 5 and 9 | 240 | 1.07 s (1.03 to 1.10) | `nlmeans_opencl`, 4 processes: 10.48 s (10.42 to 10.59) | **9.78** | 1.22 ms |
| Noise reduction, 7 and 15 | 120 | 1.04 s (0.98 to 1.12) | `nlmeans_opencl`: 12.49 s (12.43 to 12.51) | **11.97** | 5.64 ms |
| HDR 4K to SDR 1080p | 1152 | 3.87 s (3.70 to 3.95) | `scale` on the processor, then `tonemap_opencl`, 4 processes: 3.67 s (3.50 to 3.93) | **0.95, a loss** | 0.48 ms |

**Why the loss.** Our kernels need 0.48 ms of the 3.35 ms for a picture. The rest is mostly the way through the machine's memory: we copy whole 4K pictures of 25 MB to the card. ffmpeg's best command shrinks them on the processor first and copies a quarter of that. It pays with processor time, 55.8 s against 20.0 s. ffmpeg may even be a little faster than this: with its curve `hable`, whose picture is too far from ours for the comparison, the same command did 102 pictures per second against 88 in one short trial.

## How many parts

One session of the encoder never uses two engines, so a file is cut at key frames into parts that are done at the same time. The race looked for the best number on each side. Users get what the tool chooses, and on the T4 it chose badly:

| Seconds on the T4, one run each | Pictures | Old default (4 parts) | 1 part | 2 parts | 4 parts | New default |
|---|---|---|---|---|---|---|
| Noise reduction, 5 and 9 | 236 | 2.09 | **1.30** | 1.55 | 1.55 | 1 part |
| Noise reduction, 7 and 15 | 118 | 2.37 | **2.03** | 2.03 | 2.04 | 1 part |
| HDR to SDR | 1440 | 6.38 | 6.08 | **5.84** | 6.34 | 2 parts |

- The old rule was two parts for each decoder or encoder, whichever are more. The T4 has two decoders but only one encoder, and the encoder is what everything waits for.
- With the same four parts the old default took 0.54 and 0.33 s longer than `--parts 4` on the short clips. Probably that is the question how many encoders the card has, for which an encoder must be opened. It was also the first run of each series, so this is not certain.
- **The new rule:** below 600 pictures one part, without asking the card. From there on one part for every 300 pictures, at most as many as there are encoders, and one more from 1200 pictures on.
- For these three clips that gives the numbers with which the race was run, so its ratios stand for them. **It has not been tried on a card.** What it does for cards with several encoders follows from NVIDIA's documentation and not from a measurement. `--parts` still sets the number by hand.

## Damaged files on the T4

| File | Noise reduction, H.264 | HDR, HEVC |
|---|---|---|
| Cut off | refused, with the reason | refused, with the reason |
| Few errors | **status 0, 480 pictures** | stopped: "damaged at time 122122" |
| Many errors | stopped: "the decoder gives 176 of 177 pictures" | stopped: "damaged at time 122122" |

**"Few errors" was a missed fault.** The file has 118 changed bytes. In ffmpeg's decoder that damages 177 of the 480 pictures, all of them visibly (below 30 dB). The T4's decoder filled the damage in and gave out every picture, and our tool only asked for errors that were *not* concealed. A user would have got a broken video and no word about it. ffmpeg writes messages in such a case, though it goes on.

The tool now treats concealed errors as damage and stops at the first such picture. A stand-in driver that conceals like the T4 lets the old program pass with all pictures, and the new one stops. Whether NVIDIA's driver reports every damage of this kind could not be tried again. The kit now marks silence about a damaged file as wrong.

## How it was measured

Clips, settings and rules were fixed before. Both sides make H.264 High at 8 Mbit/s with a key frame every 60 pictures and two B-frames; with NVENC both use preset P4. ffmpeg's commands were searched for each job on one clip: 11 for noise reduction and 17 for HDR, with both encoders, Vulkan, CUDA and OpenCL, the two fastest also as 2 to 4 processes. A command counts if it gives all pictures and they look like ours, at least 28 dB for noise reduction and 18 dB for HDR.

```sh
# noise reduction, best on the T4 (t=8 for patches of 7)
ffmpeg -init_hw_device vulkan=vk -filter_hw_device vk -hwaccel vulkan -hwaccel_device vk -hwaccel_output_format vulkan -i IN -map 0:v:0 \
  -vf nlmeans_vulkan=s=4:p=5:r=9:t=4 -c:v h264_vulkan -b:v 8M -maxrate 16M -g 60 -bf 2 OUT
bbnvidia denoise --strength 4 --patch 5 --range 9 --parts 1 IN OUT
# HDR to SDR, best on the T4
ffmpeg (as above) -vf libplacebo=w=1920:h=1080:colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv:tonemapping=bt.2390:peak_detect=0:gamut_mode=clip:downscaler=bilinear:upscaler=bilinear:format=nv12 \
  -c:v h264_vulkan -b:v 8M -maxrate 16M -g 60 -bf 2 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv OUT
bbnvidia sdr --size 1920x1080 --parts 2 IN OUT
```

Five of ffmpeg's commands failed at first because of how the kit wrote them ([t4-check.txt](../libs/nvidia/results/t4-check.txt)). Two had `scale_cuda` in front of `tonemap_opencl`: the encoder's wish for BT.709 travels back through the filters, so the chain now ends with `setparams=colorspace=bt709:range=tv`. Three passed pictures between CUDA and Vulkan with the devices opened the other way round, which needs `disable_multiplane=1`. The race ran with both corrections, and none of the five was the fastest.

| Clip | Use | Source and terms |
|---|---|---|
| `noisy-ride`, `noisy-dancers` | noise, 1080p; the first for the search | Netflix Open Content, "Chimera", CC BY 4.0; toned down to SDR, noise added |
| `noisy-tears` | noise, 1920x800 | "Tears of Steel", (CC) Blender Foundation, CC BY 3.0; noise added |
| `hdr-coaster`, `hdr-driving` | HDR, 4K; the first for the search | "Chimera", as above; to BT.2020 with PQ |

The noise is artificial, on top of the camera's own.

The kits: `libs/nvidia/kit/` for whole jobs (`make-media.sh`, `make.sh`, then `sh run.sh check` and `sh run.sh 45` on the machine) and `libs/nvidia/compute/` for the filters alone (`make.sh`, `sh compute.sh check`, `sh compute.sh`). Each has a dry run for a machine without a card. The kits need driver 570 for ffmpeg's encoder; `bbnvidia` itself needs 530.

**Earlier tries.** The first run on a card stopped at a decoder library that the kernels do not need; it is opened only when needed now. The second stopped in our noise reduction, with a search of 25 at a height of 74: the margin around the picture was one line too small, and Blood's own index check stopped the kernel ([l4-first-try.txt](../libs/nvidia/results/l4-first-try.txt)). No picture was wrong, and searches up to 21 were never affected. PoCL had hidden it, because it loses such checks in groups of more than one line. The margin is wider now, tests with guards around all memory find such a fault without a card, and the T4 confirmed what the driver calls it: the same mistake made on purpose gives the same error 719.

## Jobs that were left out

Resizing, several sizes at once, logo and text, and plain transcoding: ffmpeg does them on the card already, and the encoder sets the pace, as on the [Mac](benchmark-mac.md) and as the limits above show. Frame rate and slow motion: ffmpeg 9.1 has `fruc_vulkan` with the card's own motion search. It needs an RTX 30 or newer, so the T4 could not run it, and how fast and good it is remains unknown.

## What Blood 0.0.25 offers for cards

Tried here, not only read:

| | Result |
|---|---|
| `pkg/gpu` | names for buffers, pipelines and passes, and a simulation of them. No driver: its README leaves Metal, Direct3D, Vulkan and WebGPU to others, and the only layer in the source is `Gpu.Sim`. |
| `pkg/shader` | fragment shaders in WGSL, drawn by an interpreter on the processor; gives WGSL and Metal text, no SPIR-V and no kernels for computing |
| `--target nvptx64-nvidia-cuda`, `spirv64-unknown-unknown`, `amdgcn-amd-amdhsa` | "unrecognized target" |
| `--emit ir` | works, and this is the way in: LLVM IR in 31 files, for x86-64 |
| Functions with slices, structures, arrays, loops and generic helpers from `std` | clean IR without calls into Blood's runtime, except to report a failed check |
| `@export` | adds an entry for C that uses thread-local memory of the runtime. That part cannot run on a card; the function behind it can. |
| CUDA through C (`extern service`) | works; the libraries belong to the driver and are opened when the program runs |

`libs/nvidia/tools/translate.py` takes the functions named `bbn_*` out of the IR, puts plain kernel entries in front of them, and has LLVM 18 write PTX for Turing and later. NVIDIA's own assembler `ptxas` (from the public CUDA 13.5 archive) accepts the text for Turing, Ampere, Ada and Blackwell; no kernel needs memory for its stack. From the same IR comes a file for OpenCL, with which PoCL runs the kernels on the processor.

A failed check of Blood's becomes the instruction `trap`, which stops the kernel and makes the driver report an error. It has done so once in earnest; the driver calls it `CUDA_ERROR_LAUNCH_FAILED` (719). PoCL notices it reliably only with groups of a single place, which is how the tests here use it.

The Mac's Metal kernels cannot be used here, but `src/` can: resampling tables, colour matrices and the choice of the tone curve come from package `smear` unchanged.

## The tool

```sh
sudo apt-get install libffmpeg-nvenc-dev clang llvm     # NVIDIA's interface headers, under the MIT licence
blood build nvidia.cli.main --release -o libs/nvidia/build/bbnvidia
python3 -I libs/nvidia/tools/translate.py --out libs/nvidia/build        # kernels.ptx, next to the program

bbnvidia denoise --strength 4 --patch 5 --range 9 in.mp4 out.mp4      # as ffmpeg's nlmeans=s=4:p=5:r=9
bbnvidia sdr --size 1920x1080 hdr.mp4 out.mp4
bbnvidia denoise --raw 1920x1080 in.yuv out.yuv                       # raw yuv420p, without decoder and encoder
bbnvidia sdr --raw 3840x2160 --size 1920x1080 in.p010 out.nv12        # raw p010le (BT.2020, PQ) to nv12
bbnvidia card          # what the card is and has, and what the driver lacks
bbnvidia check         # the kernels against exact arithmetic, 54 cases
bbnvidia time          # the kernels alone
```

Without the header package it still builds and is tested, and then says that it was built without support for cards.

**How it works.** The file is cut at key frames into [parts](#how-many-parts). Each part has a thread with a decoder, a stream of kernels and an encoder. Pictures never leave the card. Eight pictures and as many as there are B-frames are under way in each part. Sound and its times are copied. The encoder makes H.264 High with preset P4, 8 Mbit/s, a key frame every 60 frames and two B-frames; options change that.

**Raw pictures** go through the same kernels, on several lanes at once (`--lanes`, 4). Each lane has one picture under way: it is copied to memory that the card can read by itself, then to the card, and the result comes back the same way. `--repeat` goes through the file more than once. The sides must be even, the width a multiple of 8. Planar chroma saves two kernels. Raw pictures do not say what they mean, so BT.2020, PQ and video range are assumed.

**Noise reduction** is non-local means (Buades, Coll and Morel, 2005): each sample becomes the mean of those around it, weighted by exp(-D / (10 s)²), where D is the sum of squared differences between the patches around both. That ffmpeg weights in this way was found by comparing results, not by reading its source: inside the picture they agree to 1 step. At the edges ffmpeg does something else; here the edge is repeated. One thread computes 4x4 samples at once, because their patches share most squares. For patches of 5 that is 41 instructions for each sample and step of the search, for patches of 7 it is 61, and three to four reads for a line of 8 or 10 samples.

**HDR to SDR** is the method of the [Mac tool](benchmark-mac.md): Lanczos on the coded values, PQ to light, the curve of BT.2390 on the largest of red, green and blue, 203 cd/m² as SDR white, BT.2020 or P3 to BT.709 with clipping, gamma 2.4. The three curves are tables of 4,097 entries, made in 64 bit arithmetic.

| File | What is in it |
|---|---|
| `kernels.blood` | the nine kernels |
| `chain.blood` | tables, memory on the card, and the launches for one picture |
| `source.blood`, `convert.blood` | the video of an MP4 file, its parts, the lanes, the new file |
| `raw.blood` | raw pictures from file to file |
| `driver.blood`, `native/card.c` | CUDA, NVDEC and NVENC: 810 lines of C, the only code that talks to the driver |
| `exact.blood`, `check.blood` | the same results from the formulas alone, and the cases that are compared |
| `stand-in/` | the three driver libraries for tests without a card: PoCL, libavcodec and x264 |
| `tools/` | translation of the kernels, checks of whole files, damaged files |
| `kit/`, `compute/` | the test kits: whole jobs, and filters alone |

## Correctness

The same 54 cases ran on the L4 and on the T4: all within 1 step.

**Kernels on PoCL 5.0**, `bbnvidia check` ([check.txt](../libs/nvidia/results/check.txt)):

```text
1/54 denoise 200x118 s=4.0 p=5 r=9: luma at most 0 (0 of 23600 differ), chroma at most 0 (0 of 11800)
2/54 denoise 146x98 s=1.0 p=7 r=15: luma at most 0 (0 of 14308 differ), chroma at most 0 (0 of 7154)
3/54 denoise 162x90 s=12.0 p=3 r=5: luma at most 0 (0 of 14580 differ), chroma at most 0 (0 of 7290)
4/54 denoise 178x74 s=6.5 p=7 r=25: luma at most 1 (1 of 13172 differ), chroma at most 0 (0 of 6586)
5/54 denoise 154x86 s=4.0 p=5 r=9, planar: luma at most 0 (0 of 13244 differ), chroma at most 0 (0 of 6622)
6/54 sdr 480x270 to 240x134 peak 1000.0: luma at most 1 (4 of 32160 differ), chroma at most 0 (0 of 16080)
7/54 sdr 320x180 to 320x180 peak 4000.0: luma at most 1 (2 of 57600 differ), chroma at most 1 (1 of 28800)
8/54 sdr 256x144 to 384x216 peak 600.0: luma at most 1 (3 of 82944 differ), chroma at most 1 (1 of 41472)
9/54 sdr 400x226 to 146x82 peak 10000.0: luma at most 1 (2 of 11972 differ), chroma at most 0 (0 of 5986)
10/54 sdr 200x120 to 160x90 peak 203.0: luma at most 0 (0 of 14400 differ), chroma at most 0 (0 of 7200)
11/54 denoise 1920x1080 s=4.0 p=5 r=9, raw layout: luma at most 0 (0 of 4261 differ), chroma at most 0 (0 of 2193)
12/54 denoise 1920x1080 s=4.0 p=7 r=15, raw layout: luma at most 0 (0 of 4261 differ), chroma at most 0 (0 of 2193)
13/54 sdr 3840x2160 to 1920x1080 peak 1000.0, raw layout: luma at most 1 (73 of 2073600 differ), chroma at most 1 (20 of 1036800)
14/54 denoise 1920x1080 s=4.0 p=5 r=9: luma at most 0 (0 of 4261 differ), chroma at most 0 (0 of 2193)
15/54 denoise 1920x1080 s=4.0 p=7 r=15: luma at most 0 (0 of 4261 differ), chroma at most 0 (0 of 2193)
16/54 sdr 3840x2160 to 1920x1080 peak 1000.0: luma at most 1 (73 of 2073600 differ), chroma at most 1 (20 of 1036800)
... 38 more: all endings of width and height, sides up to 8192, all within 1 step
all within 1 step
```

The reference shares no table, constant or function with the kernels. The test "the comparison notices a wrong picture" shows that a strength of 5 instead of 4 or a search of 7 instead of 9 is found. `blood test libs/nvidia` does the same with the kernels called as ordinary functions, so it needs no driver at all.

**Whole files** with the stand-in driver, encoder nearly lossless ([files.txt](../libs/nvidia/results/files.txt)): closed and open groups of pictures, one key frame, variable frame rate, wide pixels, QuickTime with two sound tracks, fragments, a file with hidden pictures and an edit list, HDR with and without sound. Same pictures, times and sound in one part and in many. Against ffmpeg's own `nlmeans` the pictures have 51.6 to 51.9 dB PSNR, with two encodings in between. ffmpeg's `nlmeans_vulkan` has 44.5 dB and `nlmeans_opencl` 36.2 dB against its `nlmeans`, on Mesa's lavapipe and on PoCL.

**Colours** were also compared with libplacebo on lavapipe (BT.2390, clip `coaster`): the same picture to the eye, 28 dB luma. The two apply the curve differently, so no higher figure can be expected. ffmpeg's own processor filters come closer: `zscale` with `tonemap=mobius` gives 30.0 dB on `coaster` and 31.7 dB on `driving`, `scale` with its built-in tone mapping 27.6 and 33.8 dB.

**Damaged files** ([damaged-files.txt](../libs/nvidia/results/damaged-files.txt)): 14,686 changed copies of two small files in 15 minutes on 3 processors, 70 % of the changes in the headers. 10,923 were refused with a sentence, 3,763 converted. No crash, no hang over 30 seconds, no new file left behind after a refusal. In 11 cases the stand-in found no kernels, because their file was being rebuilt at that moment. After the repair for concealed errors another 4,644 files in 4 minutes, with the same result. For NVIDIA's own decoder see [above](#damaged-files-on-the-t4).

## What is refused

- For noise reduction anything but H.264 or HEVC with 8 bits and 4:2:0; for HDR to SDR anything but HEVC with 10 bits, 4:2:0, PQ and video range, so HLG too. Interlaced video for both.
- Sources with odd sides, below 48 or above 8192; results above 4096 or below 146x50.
- Video that changes its settings on the way, files with several edits in one track, encrypted files.
- Damaged video: the run ends with the time of the first picture that the decoder reports as damaged, concealed or not. ffmpeg goes on and writes messages.
- Tracks other than picture and sound that package `mp4` does not copy are left out, and the message says so.

## Not known

- The whole job on an L4 or a newer card, and on a machine with more and faster processors.
- The new choice of parts and the repair for damaged files on a real card.
- Cards with more than one encoder. All measurements of whole jobs come from one.
- Long files, real camera noise, and noise reduction of 4K.
- H.264 with open groups of pictures is done in one part, because decoding can only start at an IDR picture there.
- HDR files that place chroma on the upper left sample instead of the left: the decoder does not say which it is, and left is assumed. The brightest light is read from the boxes `clli` and `mdcv` only; without them it is taken as 1000 cd/m², and `--peak` sets it.
- Several cards, Windows, ARM.

## Faults and gaps in Blood

No wrong result of compiled code was seen, and no fault was found that needs a repair here. Gaps that cost work:

- No target for cards, and no way to emit the IR of a library without a program around it: `libs/nvidia/device/main.blood` exists only to name the kernels.
- `--emit ir` cannot be combined with `--opt`, so all optimisation is left to LLVM's own tools.
- A symbolic link below a package stops every command, also in a folder that git ignores.

## Repeating it

```sh
sudo apt-get install libffmpeg-nvenc-dev clang llvm llvm-16 pocl-opencl-icd ocl-icd-opencl-dev libavcodec-dev libavutil-dev
blood test --release libs/nvidia
python3 -I libs/nvidia/tools/translate.py --out libs/nvidia/build
sh libs/nvidia/stand-in/build.sh
export LD_LIBRARY_PATH=$PWD/libs/nvidia/build/stand-in BBN_KERNELS=$PWD/libs/nvidia/build/kernels.bc
libs/nvidia/build/bbnvidia check
python3 -I libs/nvidia/tools/check_files.py libs/nvidia/build/bbnvidia ffmpeg ffprobe
python3 -I libs/nvidia/tools/fuzz.py libs/nvidia/build/bbnvidia 15 /tmp/fuzz small-sdr.mp4 small-hdr.mp4
sh libs/nvidia/kit/dry-run.sh
sh libs/nvidia/compute/dry-run.sh
```

`BBN_NO_CARD=1`, `BBN_NO_ENCODER=1` and `BBN_OLD_DRIVER=1` make the stand-in refuse in three ways; the tool reports each with a sentence.
