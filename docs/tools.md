# Command reference

Run these commands from the repository root with Blood 0.0.25. Start with [the FFmpeg-compatible CLI](../README.md#build-from-source). Individual tools have their own arguments and input requirements. See each report for examples.

## Main programs

| Tool | What it does | Build | Report |
|---|---|---|---|
| `smear` for the Mac | more frames per second and slow motion; scale, logo and text, HDR to SDR on the GPU (Apple silicon Macs only) | `zsh scripts/build.sh` | [benchmark-mac.md](benchmark-mac.md), [busy-mac.md](busy-mac.md), [frame-rate-mac.md](frame-rate-mac.md) |
| `smear` for Linux and macOS | takes the command line of ffmpeg: does what the tools below do well, and gives everything else to the installed ffmpeg | `blood build dropin -o smear --release`; for `https:` addresses also `blood build dropin.tls.main -o smear-tls --release` | [dropin.md](dropin.md), [yt-dlp trial on macOS](yt-dlp.md) |
| the same under the name `ffprobe` | takes the command line of ffprobe 6.1: streams, format, chapters and packets of MP4, MOV, Matroska, WebM, WAV, FLAC, MP3 and Opus, the size of JPEG and PNG | `ln -s smear ffprobe`, or alone: `blood build probe -o smear-probe --release` | [ffprobe.md](ffprobe.md) |

## Containers and streams

| Tool | What it does | Build | Report |
|---|---|---|---|
| `bbmp4` | probe, cut, join and pack MP4 and MOV, extract their sound | `blood build mp4.cli.main -o bbmp4` | [mp4.md](mp4.md) |
| `bbmkv` | turn MKV and WebM into MP4 without encoding | `blood build mkv.cli.main -o bbmkv` | [mkv.md](mkv.md) |
| `bbhls` | cut MP4 into HLS segments, turn TS files and HLS recordings into MP4 | `blood build libs/hls -o bbhls --release` | [hls.md](hls.md) |
| `bbnet` | cut films straight from a web server, record and write live HLS, send and receive RTMP and UDP | `blood build net.cli.main --release -o bbnet` | [net.md](net.md) |
| `bbcapture` | record an X11 screen, a camera or sound into an MP4 file | `blood build capture.cli.main -o bbcapture --release` | [capture.md](capture.md) |
| `bbsubs` | list, take out, add and convert subtitle tracks (SRT, WebVTT, ASS) | `blood build subs.cli.main --release -o bbsubs` | [subs.md](subs.md) |

## Audio

| Tool | What it does | Build | Report |
|---|---|---|---|
| `bbmp3` | read and write MP3 | `blood build mp3.main -o bbmp3` | [mp3.md](mp3.md) |
| `bbaac` | read and write AAC in M4A files | `blood build aac.main --release -o bbaac` | [aac.md](aac.md) |
| `bbflac` | read and write FLAC | `blood build flac.main --release -o bbflac` | [flac.md](flac.md) |
| `bbopus` | read and write Opus sound | `blood build opus.main --release -o bbopus` | [opus.md](opus.md) |
| `bbvorbis` | read Vorbis sound from Ogg, WebM and MKV | `blood build vorbis.main --release -o bbvorbis` | [vorbis.md](vorbis.md) |
| `bbac3` | read AC-3 and E-AC-3 sound | `blood build ac3.main --release -o bbac3` | [ac3.md](ac3.md) |
| `bbdts` | read DTS sound | `blood build dts.main --release -o bbdts` | [dts.md](dts.md) |
| `bbresample` | change the sample rate, channels and format of WAV or raw sound | `blood build resample.main --release -o bbresample` | [resample.md](resample.md) |
| `bbsound` | mix, cut, join, fade and trim sound | `blood build sound.main --release -o bbsound` | [sound.md](sound.md) |
| `bbloud` | measure the loudness of WAV files and level them | `blood build loud.main -o bbloud` | [loudness.md](loudness.md) |

## Video codecs

| Tool | What it does | Build | Report |
|---|---|---|---|
| `bbh264` | decode H.264 video to raw pictures | `blood build --release h264.cli.main -o bbh264` | [h264.md](h264.md), [h264more.md](h264more.md) |
| `bbh264enc` | write H.264: quickly for previews, or with `--final` for files that are kept | `blood build h264enc.cli.main -o bbh264enc --release` | [h264enc.md](h264enc.md), [h264final.md](h264final.md) |
| `bbhevc` | decode HEVC (H.265) video to raw pictures | `blood build hevc.cli.main -o bbhevc` | [hevc.md](hevc.md) |
| `bbhevcenc` | write HEVC (H.265) | `blood build hevcenc.cli.main -o bbhevcenc --release` | [hevcenc.md](hevcenc.md) |
| `bbvp9` | decode VP9 video to raw pictures | `blood build --release vp9.cli.main -o bbvp9` | [vp9.md](vp9.md) |
| `bbvp9enc` | write VP9 as WebM, MP4 or IVF | `blood build --release vp9enc.cli.main -o bbvp9enc` | [vp9enc.md](vp9enc.md) |
| `bbav1` | decode AV1 video to raw pictures | `blood build --release av1.cli.main -o bbav1` | [av1.md](av1.md) |
| `bbav1enc` | write AV1 | `blood build av1enc.cli.main -o bbav1enc --release` | [av1enc.md](av1enc.md) |
| `bbffv1` | read and write lossless FFV1 | `blood build ffv1.main -o bbffv1` | [ffv1.md](ffv1.md) |
| `bbprores` | read and write ProRes 422 and 4444 | `blood build prores.cli.main -o bbprores` | [prores.md](prores.md) |

## Images and filters

| Tool | What it does | Build | Report |
|---|---|---|---|
| `bbgif` | make GIFs from raw frames | `blood build gif.main -o bbgif` | [gif.md](gif.md) |
| `bbframes` | save the pictures of a video as PNG files | `blood build frames.main --release -o bbframes` | [frames.md](frames.md) |
| `bbjpeg` | read and write JPEG pictures | `blood build jpeg.cli.main --release -o bbjpeg` | [jpeg.md](jpeg.md) |
| `bbwebp` | read and write WebP pictures | `blood build --release webp.main -o bbwebp` | [webp.md](webp.md) |
| `bbscale` | make raw pictures smaller or larger | `blood build --release scale.main -o bbscale` | [scale.md](scale.md) |
| `bbthumbs` | thumbnails and contact sheets from H.264 films | `blood build --release thumbs.cli.main -o bbthumbs` | [thumbs.md](thumbs.md) |
| `bbedit` | crop, turn, flip, border, logo and fade on raw video | `blood build edit.main --release -o bbedit` | [edit.md](edit.md) |
| `bbtitles` | draw text and subtitles into raw video | `blood build titles.main --release -o bbtitles` | [titles.md](titles.md) |
| `bbconvert` | make an H.264 MP4 smaller in one step | `blood build --release convert.main -o bbconvert` | [convert.md](convert.md) |
| `bbnvidia` | noise reduction and HDR to SDR on NVIDIA cards | `blood build nvidia.cli.main --release -o libs/nvidia/build/bbnvidia` | [nvidia.md](nvidia.md) |
