# Trying smear with yt-dlp

**The largest percentage gains came from merging local files. Keep FFmpeg installed for fallback.**
On two 38 min 41 s clips, copying AV1 or VP9 video and Opus audio to WebM saved 182–252 ms on the full local yt-dlp command. That cut elapsed time by 39.55% for AV1 and 27.85% for VP9. With local transfer capped at 100 Mb/s the reductions were 2.02% and 0.66% respectively. A separate three-minute H.264/AAC example saved about 30 ms across the full local command.

These are measurements with generated files. They exclude YouTube extraction, CDN latency and traffic. No live YouTube result is included. The cases show which commands can benefit. They do not estimate how often those commands occur.

## Try it without changing yt-dlp or PATH

From the repo root, with Blood 0.0.25, yt-dlp, ffmpeg and ffprobe installed, build the program from `dropin/`. Use an isolated directory for just this yt-dlp invocation.

```sh
tools=$(mktemp -d)
blood build dropin --release -o "$tools/ffmpeg"
ln -s "$(command -v ffprobe)" "$tools/ffprobe"
SMEAR_FFMPEG="$(command -v ffmpeg)" yt-dlp --ffmpeg-location "$tools" "$URL"
```

Use a URL you can download. The [yt-dlp dependencies](https://github.com/yt-dlp/yt-dlp#dependencies) still apply. Keep the real FFmpeg on PATH. The wrapper delegates version and feature queries, unsupported inputs, filters and output formats. ffprobe is unchanged.

The [yt-dlp merger](https://github.com/yt-dlp/yt-dlp/blob/2026.10.21/yt_dlp/postprocessor/ffmpeg.py#L822-L847) asks for stream copy. The H.264 decoder does no work here. For MP4, smear builds the sample tables first and puts the movie header before the media as it writes the file. The [command builder](https://github.com/yt-dlp/yt-dlp/blob/2026.10.21/yt_dlp/postprocessor/ffmpeg.py#L326-L366) supplies `-loglevel repeat+info`, `file:` names and `-movflags +faststart`. The first two made the original wrapper fall back even for a simple merge.

The tested paths include ordinary MP4, single-track H.264 and AAC downloads assembled from contiguous DASH fragments, and yt-dlp's M4A container fixup. Fragmented video must have a constant rate. A short last AAC packet and one open edit for decoder delay are supported. Mixed flat and fragmented files, missing samples, discontinuities and complex edits go to FFmpeg. The MP4 stream descriptions cover AV1 Main and VP9 profiles 0 and 2 with constant-rate 8- or 10-bit 4:2:0 video. MP3 encoding with LAME and metadata editing use FFmpeg.

## WebM stream copy

For the standard yt-dlp merge, the first input may be VP9 profile 0 (8-bit), VP9 profile 2 (10-bit) or AV1 Main (8- or 10-bit) in WebM or MP4. The second must be mono or stereo Opus in WebM. Each file holds one track starting at zero. Video must be progressive 4:2:0 with square pixels. The 10-bit tests include BT.2020 and PQ color tags. Files with additional mastering display or content light metadata still go to FFmpeg. No encoder runs during the merge. The wrapper also accepts the harmless `-movflags +faststart` that yt-dlp adds to this command.

```sh
SMEAR_SAY=1 "$tools/ffmpeg" -y -loglevel repeat+info -i file:video.mp4 -i file:audio.webm \
  -c copy -map 0:v:0 -map 1:a:0 -movflags +faststart file:merged.webm
```

The writer shares EBML elements, blocks and cues with `bbvp9enc`. It interleaves packets on the millisecond clock, preserves the Opus decoder delay and final padding, and records where keyframes begin. WebM files with no default frame duration need unambiguous timing at a supported rate. The merger also accepts plain MP4 with clocks rounded to milliseconds, and contiguous constant-rate fragments. Extra streams, cuts, filters, unsupported mappings, hidden or laced blocks, and unusual metadata go to FFmpeg.

## Matroska stream copy

Use `--merge-output-format mkv` with yt-dlp, an output name ending in `.mkv` or `-f matroska`. The writer sets the Matroska document type and uses the same seekable clusters as WebM. The two-track combinations above also work here. Matroska additionally accepts progressive constant-rate H.264 or HEVC in MP4, and mono or stereo AAC-LC at 44.1 or 48 kHz in MP4 or M4A. It keeps B pictures in decode order, writes their presentation times on the blocks and accounts for AAC priming and final packet duration.

A flat MP4 with one supported video followed by one AAC-LC stream also works with `smear -i movie.mp4 -map 0 -c copy movie.mkv`. Each job copies both entire tracks. If the command asks for subtitles, metadata changes, a cut or a different stream order, the wrapper passes the command to FFmpeg.

### Timings for 10-bit and Matroska merges

These are median milliseconds with local files on an M4 MacBook Air. Each pair runs stock FFmpeg 9.0.2 and the release wrapper through unmodified yt-dlp, alternating their order after warmup. The merge column replays just the media command. The full command includes yt-dlp startup, local transfer and postprocessing. Network time would reduce the percentage saved.

| Inputs and output | Pairs | Merge, stock → smear | Full command, stock → smear | Full time saved |
|---|---:|---:|---:|---:|
| 10-bit VP9 + Opus to WebM, 6 s | 12 | 25.36 → 4.50 | 302.97 → 284.02 | 6.26% |
| 10-bit AV1 + Opus to WebM, 6 s | 12 | 24.63 → 4.45 | 301.34 → 282.69 | 6.19% |
| H.264 + AAC to MKV, 6 s | 12 | 26.44 → 5.04 | 305.67 → 285.50 | 6.60% |
| 10-bit VP9 + Opus to MKV, 6 s | 12 | 25.44 → 4.65 | 302.50 → 284.43 | 5.97% |
| 10-bit AV1 + Opus to MKV, 6 s | 12 | 25.05 → 4.49 | 301.92 → 284.83 | 5.66% |
| 10-bit VP9 + AAC to MKV, 6 s | 12 | 25.78 → 4.83 | 302.89 → 284.24 | 6.16% |
| 10-bit VP9 + Opus to WebM, 180 s | 8 | 66.10 → 30.93 | 367.13 → 333.76 | 9.09% |
| 10-bit AV1 + Opus to MKV, 180 s | 8 | 99.11 → 107.74 | 400.15 → 357.09 | 10.76% |
| Same AV1 files, second session | 12 | 80.40 → 42.51 | 389.69 → 347.87 | 10.73% |

The 178 MB AV1 merge varied considerably between sessions. Both sessions improved the full command. The [raw times and input details](../dropin/results/yt-dlp-10bit-mac.json) include both runs. Every case matched the stream metadata and every packet's timestamps, flags, side data and payload hash. All six short cases also matched after decoding both streams.

## Compare a live URL

```sh
python3 dropin/tools/yt_live.py "$tools/ffmpeg" "$URL" --json live.json
```

This downloads one video **twice**, once with each executable. It leaves yt-dlp's default selection in place, ignores local configuration, and keeps both sets of source streams temporarily. Allow disk space for both downloads, both outputs and a further temporary merge. Only the report survives. To explicitly test the H.264/AAC path when those formats are available, add `--format 'bv[ext=mp4][vcodec^=avc1]+ba[ext=m4a]'`. That changes the format choice and can reduce available quality.

To request WebM when the formats are available, add `--format 'bv[vcodec^=vp9][ext=webm]+ba[acodec^=opus][ext=webm]'` for VP9 or `--format 'bv[vcodec^=av01][ext=mp4]+ba[acodec^=opus][ext=webm]'` for AV1 in MP4 with Opus. These selectors can change the chosen quality. Check the reported resolution, format IDs, container and merger.

One network pair can be dominated by CDN speed, extraction or run order. For the standard two-stream command the runner checks both sets of input bytes, verifies stream metadata and per-stream packet hashes and times, then replays the merge locally in alternating order. It keeps the timings in the JSON report and omits the speed comparison if verification fails. Set `--replays 0` to skip the timed replays. It still runs one diagnostic merge with `SMEAR_SAY=1`. yt-dlp normally captures those messages.

## Local measurements

29 December 2026. Apple M4 MacBook Air, 16 GB, macOS 27.3.1 arm64, Blood 0.0.25 release build, yt-dlp 2026.10.21 and Homebrew FFmpeg and ffprobe 9.0.2. The ffmpeg-compatible wrapper was originally targeted at Linux. The macOS changes handle child signals and close the cleanup process's copy of its pipe. Only the workflows here were benchmarked on macOS.

All times below are median wall milliseconds. Each arrow goes from stock FFmpeg to the wrapper. The step replays the actual yt-dlp command line. The full command starts a fresh yt-dlp process and includes probing, local transfer, merging or conversion and cleanup. A win means less elapsed time in that pair.

### Native WebM merges

Each case pairs a 640×360 video with a separate Opus track in WebM. The input column identifies the video container. yt-dlp selected WebM output for each pair. The wrapper logged a native stream copy in each diagnostic replay.

| Video input | Total MB | Merge, ms | Merge speedup | Full command, ms | Full time saved | Full wins |
|---|---:|---:|---:|---:|---:|---:|
| AV1 in MP4, 38 min 41 s | 145.39 | 300.1 → 40.2 | 7.47× | 637.0 → 385.1 | 39.55% | 19/20 |
| VP9 in WebM, 38 min 41 s | 267.06 | 311.3 → 88.0 | 3.54× | 653.3 → 471.3 | 27.85% | 18/20 |
| AV1 in MP4, 38 min 41 s at 100 Mb/s | 145.39 | 318.9 → 40.5 | 7.87× | 12302.9 → 12054.6 | 2.02% | 6/6 |
| VP9 in WebM, 38 min 41 s at 100 Mb/s | 267.06 | 314.8 → 79.3 | 3.97× | 22016.1 → 21870.2 | 0.66% | 6/6 |
| VP9 in WebM, 6 s | 0.70 | 27.0 → 5.2 | 5.15× | 308.1 → 288.1 | 6.50% | 20/20 |
| AV1 in MP4, 6 s | 0.39 | 24.8 → 4.6 | 5.36× | 304.6 → 286.1 | 6.09% | 20/20 |
| AV1 in WebM, 6 s | 0.39 | 24.7 → 4.7 | 5.26× | 303.8 → 286.5 | 5.69% | 19/20 |
| VP9 in MP4, 6 s | 0.70 | 25.6 → 4.4 | 5.85× | 304.8 → 285.8 | 6.22% | 19/20 |
| VP9 in WebM, 6 s at 1 MiB/s | 0.70 | 25.6 → 4.6 | 5.63× | 1022.6 → 998.7 | 2.34% | 12/12 |
| AV1 in MP4, 6 s at 1 MiB/s | 0.39 | 24.5 → 4.1 | 6.04× | 708.4 → 695.2 | 1.86% | 10/12 |

Across these cases the wrapper won 156 of 156 isolated merges and 149 of 156 full runs. For the long clips at full speed, median child CPU time for the merge fell from 604 to 36 ms for AV1 and from 592 to 70 ms for VP9.

The two uncapped long batches used the same files and binaries. The table pools the raw pairs from 8 and 12 measured rounds, with a separate warm-up for each batch. Disk times varied, especially for VP9. The first batch had 6 full VP9 wins in 8 pairs and the second had 12 in 12. The paired median time saved across both batches was 247 ms for AV1 (95% bootstrap interval 209–260 ms) and 197 ms for VP9 (163–231 ms).

**Transfer time matters.** The capped rows use yt-dlp's own rate limiter on the same local files. At `--limit-rate 12500000` (100 Mb/s), transferring the 145 MB input alone takes about 11.6 seconds. The full AV1 command saved 248 ms and the larger VP9 job saved 146 ms, comparing medians. Each had six measured pairs. The six-second tests use `--limit-rate 1M` (1 MiB/s). The wrapper affects postprocessing only.

### Earlier MP4 and fallback measurements

These results use the wrapper through `cb7328f`. At that point **both WebM rows delegated to FFmpeg**. They show the cost of the earlier fallback. The native WebM results above supersede them. MP3 still delegates to FFmpeg.

| Input and output | Input MB | Step, ms | Full command, ms | Full time saved | Wins |
|---|---:|---:|---:|---:|---:|
| H.264 + AAC → MP4, 6 s | 2.35 | 27.7 → 5.4 | 344.5 → 320.2 | 7.1% | 11/16 |
| H.264 + AAC → MP4, 180 s | 70.50 | 66.4 → 23.2 | 390.9 → 361.5 | 7.5% | 13/16 |
| DASH H.264 + AAC → MP4, 180 s | 70.51 | 66.8 → 23.5 | 466.0 → 429.9 | 7.7% | 13/16 |
| DASH AAC → M4A fixup, 180 s | 2.92 | 31.6 → 4.9 | 345.8 → 318.9 | 7.8% | 16/16 |
| AV1 + AAC → MP4, 6 s | 0.36 | 23.4 → 4.3 | 290.2 → 273.1 | 5.9% | 15/16 |
| VP9 + AAC → MP4, 6 s | 0.68 | 24.3 → 4.3 | 322.2 → 307.0 | 4.7% | 12/16 |
| VP9 + Opus → WebM, 6 s | 0.70 | 25.9 → 27.4 | 305.3 → 308.0 | −0.9% | 4/16 |
| AV1 + Opus → WebM, 6 s | 0.39 | 23.6 → 25.9 | 290.9 → 294.0 | −1.1% | 3/16 |
| AAC → MP3, 6 s | 0.10 | 42.1 → 44.0 | 352.8 → 355.9 | −0.9% | 6/16 |
| First case limited to 1 MiB/s | 2.35 | 26.5 → 4.9 | 2651.0 → 2608.2 | 1.6% | 13/14 |

The three-minute MP4 merge used about 88 versus 22 ms of child CPU time. The full command includes other work, and the difference between its medians can exceed or fall short of the isolated merge difference. For example, the rate-limited merge saved 22 ms and the full command varied by more than that. The short unlimited MP4 job's paired interval included zero.

After adding a check for duplicate presentation times in fragmented video, I repeated both DASH cases for 16 more pairs (`final_dash` in the results). The merge took 66.3 → 23.0 ms and M4A fixup took 32.3 → 5.2 ms. The full commands varied more between runs, taking 512 → 444 ms and 376 → 364 ms respectively. The extra check only applies to the fragmented video path.

#### Earlier long clips

A separate local check used two generated 38 min 41 s inputs. For the 909 MB H.264/AAC pair, the median merge fell from 1.52 s to 0.74 s. The full command fell from 4.12 s to 2.56 s, with four wins in four pairs. **Disk times varied widely**. Stock runs ranged from 2.50 s to 9.88 s. For the 145 MB AV1/Opus pair, both WebM merges took 341 ms, and full commands took 657 and 666 ms. These clips differ in size, resolution and codec. Compare the two programs within each row only.

For scale, transferring 909 MB at a steady 100 Mb/s would take 72.7 s. If the merge followed the transfer and everything else stayed equal, saving 0.78 s on the merge would cut about 1% from the combined time. Actual transfer rates and the selected streams determine the result for a URL.

## Reproduce

Build the isolated executable above and run from the repo root.

```sh
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases webm mixed av1-webm vp9-opus --pairs 20 --decode --json webm.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases long-mixed long-webm --seconds 2321 --pairs 20 --json webm-long.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases long-mixed long-webm --seconds 2321 --limit-rate 12500000 --pairs 6 --json webm-long-capped.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases webm mixed --limit-rate 1M --pairs 12 --decode --json webm-capped.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases vp9-10 av1-10 mkv-avc mkv-vp9 mkv-av1 mkv-vp9-aac --pairs 12 --decode --json yt-10bit.json
python3 dropin/tools/yt_webm.py "$tools/ffmpeg" --matrix --decode --hevc
```

`webm` uses VP9 in WebM and `mixed` uses AV1 in MP4. `long-webm` and `long-mixed` extend these cases. `av1-webm` and `vp9-opus` swap the video containers. The long command above runs 20 pairs in one session. Add `--decode` to compare all decoded frames and PCM as well as the per-stream hashes and timestamps of all 185,681 packets in each long output.

The WebM test matrix checked 112 native merges at seven frame rates with 30,752 packets. It covers WebM, flat MP4, fragmented MP4 and MP4 with millisecond rounding, plus mono and stereo Opus with frame durations from 2.5 to 60 ms. All decoded frames and PCM matched. The expanded WebM and Matroska checks passed 11 complete decodes, 88 seek checks and 13 fallback cases. They cover 10-bit video, AAC priming, short AAC packets in flat and fragmented MP4, reordered pictures and the EBML document type. With libx265 installed, `--hevc` adds 8- and 10-bit HEVC in MP4 and MKV, checks field order in the stream descriptions and raises the totals to 16 full decodes, 128 seek checks and 15 fallbacks. The fallback checks use a stand-in to check the exact arguments, return status and cleanup. `blood test dropin --release` also checks inference from WebM timestamps at eight frame rates when the track has no default duration.

Separately, both 38 min 41 s outputs matched FFmpeg after full decoding. The `long_check` section of the raw results records the SHA-256 hashes of decoded video and audio and five seek positions per clip. Decoding 150 ms of each stream at each position matched all 20 times, including seeks into the last second. These checks ran outside the timed process. A regression run of all 13 local cases with `--seconds 13 --pairs 0 --decode` also passed, with 12 native jobs and MP3 delegated to FFmpeg.

The earlier MP4 and fallback runs used these commands with the previous build and harness. On the current build the two WebM cases in the default set now require native stream copy.

```sh
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --pairs 16 --decode --json local.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases dash m4a --pairs 16 --decode --json final-dash.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases small --limit-rate 1M --pairs 14 --decode --json limited.json
python3 dropin/tools/ytdlp.py "$tools/ffmpeg" --cases large long-mixed --seconds 2321 --pairs 4 --json long.json
```

Use `--pairs 0 --seconds 12 --decode` for a quick check. Generating every case requires the FFmpeg encoders libx264, libsvtav1, libvpx-vp9, AAC, libopus and libmp3lame. Select `--cases small large dash m4a` for just H.264 and AAC. The script enables local file URLs only for manifests it creates in a private temporary directory.

The test uses a moving test pattern at 30 fps and a 48 kHz test tone. Longer clips loop encoded video. yt-dlp's DASH downloader assembles the segments, including 31 video and 32 audio files for the three-minute test. The nine standard cases passed 38,719 packet comparisons, including payload hashes, flags, side data and timing. Decoded frames and PCM matched as well. MP4 outputs had the movie header in front. Container brands, physical interleaving and file sizes can differ.

The [WebM measurements](../dropin/results/yt-dlp-webm-mac.json) and [earlier results](../dropin/results/yt-dlp-mac.json) include raw wall and CPU times in stock/trial order. Each session excludes one warm-up per side and alternates run order. Percentages use the two medians. Intervals are the central 95% of 2,000 resampled paired median differences in milliseconds. Treat them as descriptive on this machine. The earlier four-pair long check used three merge pairs, four full pairs and packet verification. Its reproduction command uses four of each.
