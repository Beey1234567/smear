# NVIDIA cards: noise reduction and HDR to SDR

## Usage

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

**How it works.** The file is cut at key frames into parts. Each part has a thread with a decoder, a stream of kernels and an encoder. Pictures never leave the card. Eight pictures and as many as there are B-frames are under way in each part. Sound and its times are copied. The encoder makes H.264 High with preset P4, 8 Mbit/s, a key frame every 60 frames and two B-frames; options change that.

**Raw pictures** go through the same kernels, on several lanes at once (`--lanes`, 4). Each lane has one picture under way: it is copied to memory that the card can read by itself, then to the card, and the result comes back the same way. `--repeat` goes through the file more than once. The sides must be even, the width a multiple of 8. Planar chroma saves two kernels. Raw pictures do not say what they mean, so BT.2020, PQ and video range are assumed.

**Noise reduction** is non-local means (Buades, Coll and Morel, 2005): each sample becomes the mean of those around it, weighted by exp(-D / (10 s)²), where D is the sum of squared differences between the patches around both. That ffmpeg weights in this way was found by comparing results, not by reading its source: inside the picture they agree to 1 step. At the edges ffmpeg does something else; here the edge is repeated. One thread computes 4x4 samples at once, because their patches share most squares. For patches of 5 that is 41 instructions for each sample and step of the search, for patches of 7 it is 61, and three to four reads for a line of 8 or 10 samples.

**HDR to SDR** is the method of the [Mac tool](mac-gpu.md): Lanczos on the coded values, PQ to light, the curve of BT.2390 on the largest of red, green and blue, 203 cd/m² as SDR white, BT.2020 or P3 to BT.709 with clipping, gamma 2.4. The three curves are tables of 4,097 entries, made in 64 bit arithmetic.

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

## Limitations

- For noise reduction anything but H.264 or HEVC with 8 bits and 4:2:0; for HDR to SDR anything but HEVC with 10 bits, 4:2:0, PQ and video range, so HLG too. Interlaced video for both.
- Sources with odd sides, below 48 or above 8192; results above 4096 or below 146x50.
- Video that changes its settings on the way, files with several edits in one track, encrypted files.
- Damaged video: the run ends with the time of the first picture that the decoder reports as damaged, concealed or not. ffmpeg goes on and writes messages.
- Tracks other than picture and sound that package `mp4` does not copy are left out, and the message says so.
