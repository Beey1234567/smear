# One program that takes ffmpeg's command line: `smear`

29 December 2026, second round on the same day. Blood v0.0.25, compared with ffmpeg 6.1.1 (Ubuntu 24.04) and 8.1.4 (static build), 4 processors (AMD EPYC, virtual machine, 8 GB).

`dropin/` builds an ffmpeg-compatible program for Linux and macOS. It reads the command line of ffmpeg, unchanged. What the packages of this repository do well it does itself; every other command goes to the installed ffmpeg, as a whole and as it was given.

See [Trying smear with yt-dlp](yt-dlp.md) for the separate macOS trial of MP4 and WebM merging, which came in with pull request 50 while the second round was made. The two are one program now, and all lists were run again with it. On Linux its merges are compared with ffmpeg 6.1 by `lists/merge.txt`: [what differs has a name](#differences-that-have-a-name). The jobs of the second round were timed again as well: subtitles 16.5 times as fast in the median (lowest 1.84), servers 2.0 (1.42), the screen 2.8 (2.45), films that the rules keep here 1.5 to 1.7 (1.03). The tables show the measurement before.

The original Linux results below predate native Matroska output. See the separate macOS measurements for [MP4, WebM and Matroska merges](yt-dlp.md) and [PNG extraction](#png-extraction-on-macos).

See [the current everyday results](everyday.md) for the 60 commands after adding native video encoding, MP3 quality modes, Opus, loudness normalization and WebP. The first two rounds below describe earlier builds.

## Answer from the first two rounds

1. **It works.** `smear` takes ffmpeg's command line. What it does not know for certain goes to the installed ffmpeg, in the same process and with the same result.
2. **New in the second round:** pictures out of interlaced, 10-bit and 4:2:2 H.264, out of HEVC and VP9, also in Matroska and WebM; raw video; subtitles; files and playlists on servers; one picture of the screen. 69 such jobs are 2.0 times as fast as ffmpeg's best command in the median, and none is slower. [The numbers](#the-second-round-more-films-subtitles-servers-the-screen).
3. **What did not reach its number stays with ffmpeg:** everything out of AV1, GIF and whole films as raw video or JPEG files out of most of the new kinds, and all recordings but a single picture.
4. **36 of 60 everyday commands are done here** with one film, 7.1 times as fast in the median (0.97 to 26), and 35 with another, 4.5 times as fast. The second round did not change that, because none of the sixty is of its kind. With an HEVC film it is 34 instead of 13.
5. **Who re-encodes films gains nothing.** 12 of the 24 other commands write H.264, HEVC, VP9 or ProRes, and all of them go to ffmpeg.
6. 576 real commands of the first round and 706 of the second, 668 on unusual files and more than 5,000 random ones give the same streams, times and samples as ffmpeg, or a difference that is [named](#differences-that-have-a-name). **Standard error is the same too,** line by line: programs that read `Duration:` and `Stream #0:0` find them, see [Messages](#messages).
7. **No option is ignored.** Each of ffmpeg's 1,411 options was put into commands of ours: 45,152 commands, none passed over in silence.
8. When ffmpeg does the job, it starts about 1 to 3 ms later, and 8 ms in the worst case, a film of two hours. With a file on a server it is one question to that server.
9. **Where ffmpeg wins:** a plain GIF is a tie with the usual command and 6 to 10 % quicker with the best one of ffmpeg or its static build, with a much worse picture. Many JPEG files out of a film are a tie.
10. The original tests delegated MP3, Opus and lossy WebP. Later work added native default lossy WebP for [colour graphics](webp.md#colour-graphics-in-smear). `SMEAR_USE=ours` requests the native encoders where supported.
11. Damaged input: no crash in an hour of the first round and in 30 minutes of the second, damaged answers of a server included. Of damaged files that are still taken, about 4 in 100 come out other than with ffmpeg.
12. **Films that were cut between two pictures lose sync a little with every further cut, as with ffmpeg:** up to one picture each time. That was changed on purpose to be like ffmpeg; see [Films that were cut before](#films-that-were-cut-before).
13. Not tried: films from phones and cameras, servers on the internet, other processors, and other versions of ffmpeg than 6.1.1 and, in part, 8.1.4.

## Against the numbers fixed before the first round

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| At least 300 real command lines, run by both programs: same exit status, streams, times, samples, or a difference that a report names | all | any silent difference left | 576 commands, 336 of them done here: no difference without a name, standard error included. The same for 668 on unusual files and 3,700 random ones, 2,819 of them done here | **pass** |
| At least 300 that are odd, wrong or use what is not here: handed over, and everything the same | all | any option ignored, or any other result | 418 commands: all the same. 28,220 more with every option of ffmpeg: none ignored | **pass** |
| Extra time when ffmpeg does the job | at most 10 ms | more than 50 ms | 0.8 to 2.9 ms; 8 ms when the last header of a film of two hours speaks against it | **pass** |
| Share of 60 everyday commands | at least half | fewer than a quarter | 36 of 60 with one film, 35 with the other, 33 with one that hides its first 8 s | **pass** |
| Their speed against ffmpeg alone | median 1.5 times, none slower by more than 5 % | | median 7.1 and 4.5 times; the slowest 0.97, a plain GIF and a JPEG file for each second | **pass** |
| Install on clean Ubuntu 22.04, 24.04 and Debian 12, ten jobs, uninstall | all | fails on one | all three, after one repair for 22.04 | **pass** |
| Same result for 1, 2 and 4 threads | equal | unequal after repair | 363 commands: equal | **pass** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 2.1 million inputs: none; at most 72 MB | **pass**, after two repairs |

## The second round: more films, subtitles, servers, the screen

The first version was merged with pull request 44. Packages that were finished later, or not used yet, came in with this one. The aim is the same: ffmpeg's command line, and ffmpeg's result.

| Part | What came of it |
|---|---|
| Films | H.264 with fields, 10 bits and 4:2:2, HEVC and VP9, also in Matroska and WebM, become pictures; H.264 with 8 bits and HEVC also GIFs, HEVC raw video too. **AV1 stays with ffmpeg:** dav1d, which ffmpeg uses, is faster. |
| Subtitles | SRT, WebVTT and ASS out of files and films, and into MP4: median 18 times as fast |
| Servers | copying, cutting, pictures and sound out of files behind `http:` and `https:`, finished and live playlists: median 2.0 times as fast |
| Recording | **stays with ffmpeg, but for one picture of the screen.** A recording takes as long as it lasts, so it cannot be 1.3 times as fast; and films out of the screen are mostly wanted as H.264 with the settings of x264 |

**What this does not change: the share of the sixty everyday commands.** It is 36 with one film and 35 with the other, as before, because none of the sixty names a server, a subtitle file as a track, or another codec. With the same sixty commands on other films it does change:

| The film is | Done here before | Now |
|---|---|---|
| H.264, 8 bits (Big Buck Bunny; Sintel; a stretch that begins inside of a cut) | 36; 35; 33 | 36; 35; 33 |
| HEVC | 13 | 34 |
| H.264, 10 bits | 28 | 33 |

Twelve of the sixty wait for encoders of films. Named by their endings: `film.mov` to `out.mp4`; `-crf 23 -preset fast`; `scale=1280:720`; `scale=-2:480 -crf 28`; `libx265 -crf 28`; `libvpx-vp9 -crf 30`; `crop`; `overlay`; `drawtext`; `subtitles=`; pictures to a film; `prores_ks`. The other twelve are seven MP3 files, and one each of Opus, `loudnorm`, lossy WebP, MKV as output, and a transport stream whose description cannot be made.

### Against the numbers fixed before the second round

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| At least 60 real commands for each part that is taken over, by both programs | all the same, or a difference with its name | any silent one | films 93 (and 11 with raw video, most of them only on request), subtitles 76, servers 65, the screen 61 done here; 1,510 random ones on films of every kind, 885 of them done here; 182 of 696 on 174 real and odd subtitle files. No difference without a name | **pass** |
| At least 30 odd ones for each part | the same as ffmpeg alone | any option ignored | films and raw video 46, subtitles 45, servers 46, the screen 35: handed over with the same outcome, as are the 418 of the first round. 45,152 commands with every option of ffmpeg: none ignored | **pass** |
| Every job done here against ffmpeg's best command | median 1.3, none more than 5 % slower; otherwise its rule says ffmpeg | | 69 jobs: median 2.0, slowest 1.01. Films alone: median 1.57, slowest 1.01 | **pass**, after rules for 13 kinds of jobs |
| Extra time when ffmpeg does the job | at most 10 ms | more than 50 | 1 to 3 ms; 5 to 9 ms for films of an hour. With a file on a server: one question more. A first contact is tried once only | **pass** |
| All lists of the first report, three systems, 1, 2 and 4 threads | as before | | the lists: as before; Ubuntu 22.04, 24.04 and Debian 12: sixteen jobs each; 615 commands on 1, 2 and 4 processors: the same bytes, but for live streams, which begin at another moment each time, and the clock in `-progress` | **pass** |
| Damaged input and damaged answers of a server, 30 minutes | no crash, no hang, bounded memory | a memory fault | 275,105 inputs, a fourth of them through a server that lies: no crash, at most 87 MB. 14 took 5 to 20 s, all of them waiting for that server, which keeps silent for 3 s at a time | **pass** |

### Films of every kind

Times as fast as the best ffmpeg command, 20 s of 1080p. **Bold**: done here. The others are done only with `SMEAR_USE=ours`; their numbers are from the first measurement, which made the rules.

| | one PNG | one JPEG | one small PNG | PNG each second | JPEG each second | GIF, 4 s | raw, 320x180, `rgb24` | raw, `rgb24` | raw as it is |
|---|---|---|---|---|---|---|---|---|---|
| H.264, 8 bits | **3.38** | **1.95** | **2.49** | **1.61** | **1.29** | **1.01** | 1.08 | 1.08 | 0.96 |
| H.264, 10 bits | **2.77** | **1.66** | **2.17** | **1.54** | 0.89 | 0.86 | 0.84 | 0.67 | 0.84 |
| H.264, 4:2:2 | **2.01** | **1.34** | **1.75** | **1.10** | 0.89 | 0.88 | 0.78 | 0.36 | 0.80 |
| H.264, fields | **2.56** | **1.53** | **1.63** | **1.27** | 0.94 | 0.84 | 0.95 | 0.92 | 0.87 |
| HEVC | **2.43** | **1.53** | **1.92** | **1.82** | **1.47** | **1.18** | **1.34** | **1.19** | **1.26** |
| HEVC, 10 bits | **2.84** | **1.39** | **1.79** | **2.08** | **1.33** | **1.12** | 0.99 | 0.80 | **1.16** |
| VP9 | **1.94** | **3.54** | **1.50** | **1.25** | 0.97 |  | 0.98 |  | 1.08 |
| AV1 | 0.97 | 0.77 | 0.94 | 0.97 | 0.81 | 0.72 | 0.86 | 0.86 | 0.76 |

A single picture gains from the start: a jump, one group of pictures, one file. Whole films gain only where the decoder or the writing of PNG files does. Where a decoder is as fast as that of ffmpeg, the job stays there.

**The same pictures as ffmpeg.** Decoding is exact, so raw video as the film has it is the same byte for byte, also with 10 bits and with fields. PNG files at full size are the same for 4:2:0 with 8 bits, whole pictures and fields alike: ffmpeg weaves both fields into one picture and takes its colour as that of a whole one, and so does this. In the other cases the rounding of ffmpeg's `swscale` is not that of here:

| | Distance |
|---|---|
| 10 bits to PNG (16 bits a sample) | 50 to 57 dB, at most 6 of 255 steps |
| 4:2:2 to PNG | 48 dB, 3 steps |
| 10 bits or 4:2:2 to JPEG | 49 to 52 dB |
| other sizes | 42 dB and more |
| `rgb24`, `bgr24`, `rgba`, `bgra`, `gray` out of 8 bits | the same bytes |

While these were compared, JPEG files of another size came out with colours a quarter of a pixel too far to the left; the merged version had that too. ffmpeg takes the place of the colour samples as centred there. The colour planes are 45 to 48 dB from those of ffmpeg now, 34 to 37 before.

**Raw video goes out as it is made,** through a pipe or into a file: an hour of 1080p would be 300 GB. When something is wrong in the middle, ffmpeg does the whole job once more, and the bytes that are out already are taken off the front of what it writes. `dropin/tools/broken_film.py` damages films behind their first quarter: of 50 runs, 35 went over in the middle, and what came out was that of ffmpeg up to the damage and as long as that of ffmpeg behind it. Behind the damage ffmpeg does not agree with itself: six runs on one file gave six results, because its threads meet the damage in another order.

#### The first picture of a part

When a part begins between two pictures, or sound begins before the pictures, as in every Matroska file that ffmpeg makes from MP4, the first picture belongs to a later place than the first. By trying (14 films, 40 places each):

- up to half a place late changes nothing;
- from half a place on, and when the file has another stream too, wanted or not, ffmpeg shows the first picture twice (`dup=1` in its last line);
- when the pictures are the only stream, the count of the time begins one place later, and no picture is doubled.

With `-t` on top there is a rounding that was not understood, and with GIF the delays change; both go to ffmpeg then. Before, all such commands did, or, for a single picture, the line at the end lacked its `dup=1`.

**A jump to just before a key picture.** x265 makes open groups of pictures: behind a key picture come some that are shown before it and lean on the group before. ffmpeg goes by the time of decoding, so a jump into the last few pictures of a group lands on that key picture, and those before it are lost: `-ss 2` gives the picture at 2.085 s. Here it would be the one at 2.002 s. These jumps, about 1 to 5 in 100 for such films, go to ffmpeg.

### Subtitles

ffmpeg turns each title into a line of ASS and that into the new form. For titles with only italic, bold, underlined and coloured letters the same bytes are written here. A file with anything else goes to ffmpeg as a whole: places on the screen, classes, fonts, `&amp;` in WebVTT, a backslash, empty lines, titles that overlap when they go into MP4. Of 76 real and made SRT files most are of the plain kind; of WebVTT files with settings and notes few are.

In MP4 the packets are the same bytes too. ffmpeg has a fault there with letters that are of two kinds at once (`<i>a <b>b</b> c</i>`): the outer mark is lost behind the inner one. This program does not copy the fault and does not hide it: such files go to ffmpeg.

| Job | smear, s | ffmpeg, s | Times as fast | Best way to ask ffmpeg |
|---|---|---|---|---|
| srt to vtt, 1500 titles | 0.004 (0.004 to 0.005) | 0.107 (0.104 to 0.117) | 25.46 | `-probesize 32 -analyzeduration 0` |
| srt to ass, 1500 titles | 0.005 (0.004 to 0.005) | 0.114 (0.106 to 0.124) | 22.67 | as it stands |
| vtt to srt | 0.002 (0.002 to 0.003) | 0.057 (0.056 to 0.060) | 25.93 | `-probesize 32 -analyzeduration 0` |
| out of a small mp4 | 0.003 (0.002 to 0.004) | 0.070 (0.061 to 0.079) | 27.76 | as it stands |
| out of a small mkv | 0.003 (0.002 to 0.004) | 0.061 (0.057 to 0.086) | 19.70 | `-probesize 32 -analyzeduration 0` |
| out of a film of an hour, mp4 | 0.013 (0.011 to 0.016) | 0.196 (0.185 to 0.210) | 15.51 | `-threads 1` |
| out of a film of an hour, mkv | 0.209 (0.199 to 0.228) | 0.377 (0.349 to 0.418) | 1.80 | `-threads 1` |
| into a small mp4 | 0.003 (0.003 to 0.004) | 0.073 (0.064 to 0.080) | 22.16 | as it stands |
| into a film of 60 s | 0.012 (0.012 to 0.016) | 0.169 (0.151 to 0.200) | 13.99 | as it stands |
| into a film of an hour | 0.396 (0.357 to 0.440) | 2.198 (1.825 to 2.521) | 5.55 | `-threads 1` |
| mkv with subtitles to mp4 | 0.004 (0.003 to 0.006) | 0.078 (0.074 to 0.082) | 18.41 | as it stands |
| hour, mkv with subtitles to mp4 | 0.769 (0.733 to 0.824) | 3.276 (2.914 to 4.489) | 4.26 | as it stands |
| copy with subtitles, an hour | 0.403 (0.356 to 0.466) | 3.783 (3.467 to 4.370) | 9.40 | `-probesize 32 -analyzeduration 0` |

### Servers

| Job | smear, s | ffmpeg, s | Times as fast | Best way to ask ffmpeg |
|---|---|---|---|---|
| copy a film of 60 s | 0.131 (0.124 to 0.135) | 0.235 (0.210 to 0.269) | 1.79 | as it stands |
| copy a film of an hour | 0.766 (0.735 to 0.805) | 3.156 (2.759 to 3.727) | 4.12 | as it stands |
| 60 s out of an hour | 0.179 (0.172 to 0.195) | 0.288 (0.263 to 0.308) | 1.61 | `-probesize 32 -analyzeduration 0` |
| 10 s out of an hour | 0.151 (0.131 to 0.155) | 0.254 (0.236 to 0.270) | 1.68 | `-multiple_requests 1` |
| 60 s out of an hour, https | 0.206 (0.180 to 0.219) | 0.549 (0.510 to 0.583) | 2.66 | `-multiple_requests 1` |
| sound of 60 s to wav | 0.148 (0.144 to 0.163) | 0.292 (0.274 to 0.355) | 1.96 | `-probesize 32 -analyzeduration 0` |
| sound of an hour, copied | 0.759 (0.690 to 0.794) | 2.013 (1.515 to 2.454) | 2.65 | `-recv_buffer_size 4194304` |
| song, mp3 to wav | 0.106 (0.100 to 0.109) | 0.743 (0.663 to 0.791) | 7.01 | `-probesize 32 -analyzeduration 0` |
| one picture out of an hour | 0.299 (0.271 to 0.307) | 0.401 (0.365 to 0.437) | 1.34 | as it stands |
| one picture, png | 0.353 (0.344 to 0.376) | 0.735 (0.656 to 0.752) | 2.08 | `-recv_buffer_size 4194304` |
| a playlist of 60 s | 0.175 (0.169 to 0.207) | 0.358 (0.343 to 0.370) | 2.04 | `-probesize 32 -analyzeduration 0` |
| a small film | 0.070 (0.068 to 0.070) | 0.126 (0.117 to 0.135) | 1.80 | `-recv_buffer_size 4194304` |

The server (`dropin/tools/server.py`) is on the same machine and waits 20 ms before each answer; the film of an hour has 920 MB. `docs/net.md` has measurements with nginx and a slower line.

- **What is asked for:** the first 64 KB, the headers if they lie elsewhere, and then exactly the parts that the job needs, in one question when they lie close together. ffmpeg asks for everything from a place on.
- **Before the first answer nothing is tried twice.** A server that refuses or lacks the file costs one question more than with ffmpeg alone. A server that is silent costs up to 15 s before ffmpeg begins, and that one then waits without an end.
- **An address that works only once** does not fit: when ffmpeg does the job after all, it is the second one to ask.
- **Pictures and sound** come through a file with holes in `TMPDIR` that holds only those parts. It goes away with the job, also after a kill.
- **A finished playlist** is brought here as a whole and then turned into MP4, so it takes its own size in `TMPDIR`.
- **A live playlist** cannot begin anew. So one piece is loaded and turned into MP4 first; only then the recording begins, with the third piece from the end, as with ffmpeg. Ctrl-C ends it with a whole file and the status 255. Its description cannot be told in ffmpeg's words, so without `-v warning` ffmpeg records it.
- **From a server that cannot send parts** and has the headers behind the film ffmpeg 6.1 makes an empty file; here the whole film is loaded first, up to 64 MB.
- **`https:`** needs OpenSSL 3. A program that is linked to it does not start where it is missing, so it is a program of its own, `smear-tls`, beside the first one, which asks it to say hello before it hands over. On a clean Debian 12 it does not start, and ffmpeg does the job. It refuses certificates that are not valid; ffmpeg 6.1 takes them, and then does the job.
- Proxies from the environment, names and passwords in addresses, and all options for HTTP go to ffmpeg.

### The screen

| Job | smear, s | ffmpeg, s | Times as fast | Best way to ask ffmpeg |
|---|---|---|---|---|
| whole screen, png | 0.058 (0.045 to 0.064) | 0.173 (0.159 to 0.181) | 2.96 | `-fflags nobuffer -probesize 32` |
| whole screen, jpeg | 0.060 (0.039 to 0.092) | 0.143 (0.131 to 0.172) | 2.38 | `-probesize 32 -analyzeduration 0` |
| part, png | 0.049 (0.029 to 0.061) | 0.135 (0.121 to 0.142) | 2.76 | `-probesize 32 -analyzeduration 0` |
| part, jpeg | 0.051 (0.040 to 0.058) | 0.142 (0.129 to 0.146) | 2.80 | `-probesize 32 -analyzeduration 0` |
| small part, png | 0.046 (0.031 to 0.053) | 0.133 (0.119 to 0.148) | 2.90 | `-probesize 32 -analyzeduration 0` |
| whole screen, half size | 0.063 (0.057 to 0.077) | 0.138 (0.133 to 0.171) | 2.21 | `-probesize 32 -analyzeduration 0` |

The pixels are those of ffmpeg, with the pointer. Asking the X server is 30 ms of it. ffmpeg looks at several pictures first, to learn their rate; it tells that guess, another one in each run.

## Use

```
smear [FFmpeg arguments]
smear --skills       # list bundled agent skills
smear --skill        # print the default skill as Markdown

SMEAR_SAY=1 smear -i film.mkv -c copy film.mp4
smear: done by smear: remuxed
SMEAR_SAY=1 smear -i film.mp4 -c:v libx265 small.mp4
smear: ffmpeg does it (/usr/bin/ffmpeg): the pictures would be encoded
```

| Variable | Meaning |
|---|---|
| `SMEAR_SAY=1` | tells on standard error who does the job and, if it is ffmpeg, the one reason. The option `-smear_say` does the same; ffmpeg never sees it |
| `SMEAR_USE=best` | the usual: what is measured to be faster and as good is done here |
| `SMEAR_USE=ours` | everything that can be done here is done here, for example MP3, Opus and WebP files, and x264's `-preset ultrafast -qp N` |
| `SMEAR_USE=ffmpeg` | everything goes to ffmpeg |
| `SMEAR_FFMPEG=/path` | the ffmpeg to use. Without it: the first `ffmpeg` in the path that is not this program |

`dropin/pack/HELP.txt` is the page that comes with the program.

### What is done here

| Job | Input | Output | Options |
|---|---|---|---|
| Copying, cutting | MP4 and MOV with one part in each edit list: H.264, HEVC, AV1, VP9, AAC, Opus, AC-3, FLAC, and `mov_text` into MP4 | MP4, MOV, M4A, raw AAC | `-c copy`, `-ss`, `-t`, `-to` in front of the input or behind it, `-map`, `-an`, `-vn`, `-sn`, `-dn`, `-movflags +faststart` |
| Picture of one file, sound of another | up to 8 such files | the same | `-map` |
| [WebM merge](yt-dlp.md#webm-stream-copy) | one 8- or 10-bit 4:2:0 VP9 or AV1 video in WebM or MP4 and one Opus audio stream in WebM | WebM, MKV | `-c copy`, video first, audio second, as in yt-dlp |
| [Matroska copy](yt-dlp.md#matroska-stream-copy) | as above, also H.264 or HEVC in MP4 and AAC-LC in M4A or MP4, including a single flat two-track MP4 | MKV | `-c copy`, both whole streams in video and audio order |
| Joining | `-f concat` with a list of such files that hide nothing | MP4, MOV | `-safe` |
| Matroska and WebM | what `docs/mkv.md` lists, without chapters, attachments and names of tracks | MP4, MOV | all streams of picture and sound |
| Complete HLS playlist or transport stream | H.264 or HEVC with AAC | MP4 | `-bsf:a aac_adtstoasc` |
| HLS | MP4 with H.264, with or without AAC, that hides at most 0.1 s | playlist and transport streams | `-hls_time`, `-hls_list_size 0` or `-hls_playlist_type vod`, `-hls_segment_filename` |
| Sound | WAV (16 and 24 bits, 32 bit float), FLAC, MP3, AAC-LC in MP4, Opus, Vorbis in Ogg, AC-3 and the core of DTS as raw streams; one or two channels | WAV, raw samples, FLAC, AAC at 128 and 192 kbit/s (mono: 64), MP3 and Opus [under the audio rules](everyday.md) | `-ss`, `-t`, `-to`, `-ar`, `-ac`, `-c:a`, `-b:a`, `-af volume=`, `-compression_level` 0 to 8, titles and the like |
| Loudness | the same | level report or one-pass normalization | `-af volumedetect -f null -` or `-af loudnorm` |
| Video encoding | [specific inputs and settings](everyday.md) | H.264, HEVC, VP9 in WebM, ProRes 422 HQ | scale, crop, PNG overlay, literal drawtext and local SRT |
| Pictures out of a film | MP4, MOV, Matroska and WebM, upright, square pixels: H.264 with whole pictures or fields, 8 or 10 bits, 4:2:0 or 4:2:2; HEVC and VP9 with 8 or 10 bits; AV1 only with `SMEAR_USE=ours` | PNG (16 bits a sample out of 10), JPEG | `-ss`, `-t`, `-frames:v`, `-q:v`, `-start_number`, `-vf` with `fps` and `scale` |
| Raw video | the same films; without `SMEAR_USE=ours` HEVC, and single pictures of the others | `rawvideo` and `yuv4mpegpipe`, in a file or through a pipe | `-f`, `-pix_fmt` as in the film or `rgb24`, `bgr24`, `rgba`, `bgra`, `gray`, and those above |
| Subtitles | SRT and WebVTT files with plain, italic, bold, underlined and coloured letters; such tracks in Matroska, WebM and MP4 | SRT, WebVTT, ASS | `-map 0:s:0` and the like, `-c:s` |
| Subtitles into a film | MP4 with up to 7 files with subtitles, or Matroska with such tracks | MP4 | `-c copy -c:s mov_text`, `-map`, `-metadata:s:s:0 language=eng` |
| Files on servers | `http:` and `https:` addresses of MP4 and MOV for copying, cutting, pictures and sound; of files with sound; of finished playlists | as with local files | the same |
| Live playlists | HLS with transport streams, H.264 and AAC, with `-v warning` or lower | MP4 | `-c copy`, `-t` |
| The screen | X11 on this machine | one PNG or JPEG file | `-f x11grab`, `-video_size`, `-framerate`, `-draw_mouse`, `-i :0.0+X,Y`, `-frames:v 1`, `-q:v`, `-vf scale` |
| Picture files | PNG, JPEG 4:2:0, WebP | PNG, JPEG, lossless WebP and [lossy colour graphics](webp.md#colour-graphics-in-smear) | `-q:v`, `-vf scale` |
| GIF | the same films, but by the rules H.264 with 8 bits and HEVC only | GIF | `fps`, `scale`, with or without `split`, `palettegen` and `paletteuse` in one command, `-loop` |
| Standard input and output | WAV, FLAC, MP3, Opus, Vorbis, AC-3, DTS up to 256 MB | raw samples | `-i -`, `pipe:0`, `pipe:1` |

At normal log level, the MP4 reader recognizes the progressive `fiel` marker in HEVC `hvc1` and `hev1` sample entries. It checks the decoder configuration as well. Unspecified field order stays unspecified. Conflicting or interlaced field tags still go to ffmpeg when the command needs a stream description.

Other jobs go to ffmpeg. Examples include AV1 encoding, general filter graphs, two-pass `loudnorm`, `ebur128`, TS output, E-AC-3, more than two audio channels, multiple outputs, ASS input and recording video with sound.

## How it decides

1. **The command line.** `words.blood` lists the options that are understood. Any other word that looks like an option sends the command to ffmpeg. So does an option without a value, one behind the last file, and one that is given twice where that is not known to be harmless.
2. **What a job could use.** Before a file is opened, options that no job for this output takes send the command to ffmpeg, and so do the rules when the answer is clear already.
3. **The input.** Only the first bytes and the headers are read. Kinds of files, codecs, edit lists, metadata and time codes that were not compared with ffmpeg send the command to ffmpeg.
4. **The rules** (`rules.blood`): one line for each job with who does it and the measurement behind it.
5. **The packet tables,** which take time with long films, come last.
6. **At the end** the main program asks whether every option was used by the job ([`Command.leftover`](../dropin/command.blood)). If a job forgot one, the result is thrown away and ffmpeg does the whole job. So an option cannot be ignored in silence even by mistake.

The job itself runs in a child process. The parent has read nothing and holds nothing; it waits, passes on signals that ask to stop, and removes what is left behind. If the child meets something it cannot read, or ends by a fault, the parent becomes ffmpeg with `execv`: the same process number, arguments, environment, open files and signals. New files are made under a name of their own beside the output and get the right name when everything is done. A third, very small process waits until both are gone and sweeps up when they were killed.

Standard input is only read when the command line is one of ours. What was read is kept in a file; when ffmpeg does the job after all, a small shell writes it and then the rest of the pipe into a new pipe. It has to be a pipe again: ffmpeg can do things with a file that it cannot do with a pipe, and then the result would be another one. Raw samples go to standard output when all of them are right, not earlier.

**Finding ffmpeg.** A link is known by the file it leads to, a copy of this program by a mark inside of it, and a script by the word `smear` in it. All three are passed over. 13 cases, among them two copies that could call each other, are in `dropin/results/finding.txt`.

### The rules

The table assumes an installed ffmpeg. Without it, the standalone rules also allow native MP3, Opus and WebP. The full list is in [rules.blood](../dropin/rules.blood).

The rules for films out of which pictures are made go by the kind of film, because the decoders are not equally fast; the numbers there are times faster than the best ffmpeg command. `Theirs` means that it can be done here and ffmpeg is the better choice; `SMEAR_USE=ours` asks for it all the same. The bar for a lossy encoder: at that very bit rate the median at most 0.1 below the other encoder and the worst clip at most 0.3, on both meters of its report.

| Job | Who | Measurement |
|---|---|---|
| copy | here | 0.44 to 0.50 of ffmpeg's time for 2 GB in memory (docs/mp4.md) |
| wav | here | samples are copied |
| mp3 read | here | 14 times as fast, within the limits of ISO 11172-4 (docs/mp3.md) |
| aac read | here | 9 times as fast, below one step of 16 bits (docs/aac.md) |
| flac read | here | exact, and checked against the sum in the file (docs/flac.md) |
| opus read | here | 6.9 to 8.1 times as fast (docs/opus.md) |
| vorbis read | here | 8.2 to 8.8 times as fast, within 0.024 steps of libvorbis (docs/vorbis.md) |
| ac3 read | here | 5.4 times as fast, within 0.58 steps of 16 bits but for the noise that the format leaves to chance (docs/ac3.md) |
| dts read | here | 7.6 times as fast, within 0.092 steps of 16 bits (docs/dts.md) |
| flac write | here | exact (docs/flac.md) |
| aac write | here | at 128 and 192 kbit/s in stereo and 64 in mono as good as ffmpeg's encoder by two meters: medians 0.00 to 0.06 above by ViSQOL and 0.13 to 0.89 by PEAQ, worst clip 0.21 below (docs/aac.md) |
| aac write, other rates | **ffmpeg** | not measured, or a clip 0.55 below by PEAQ at 96 kbit/s (docs/aac.md) |
| mp3 write | **ffmpeg** | level with LAME in the median, but the worst clip is 0.44 below by PEAQ at 128 kbit/s and 0.54 at 192, more than the 0.3 that were allowed; other rates are not measured (docs/mp3.md) |
| opus write | **ffmpeg** | by PEAQ a little below libopus, and up to 0.7 on single clips (docs/opus.md) |
| sample rate | here | 4.7 to 5.1 times as fast, less aliasing than ffmpeg's usual filter (docs/resample.md) |
| volume | here | within one step of exact arithmetic (docs/sound.md) |
| film to h264 | here for selected medium and fast settings | [Current encoding coverage](everyday.md) includes HEVC, VP9 and ProRes too |
| far file | here | 1.3 to 7 times as fast, with fewer bytes (docs/dropin.md, docs/net.md) |
| far playlist | here | no piece lost, also from servers that spoil answers (docs/net.md) |
| screenshot | here | 2.2 to 3 times as fast: one picture without the look at several that ffmpeg takes first (docs/dropin.md) |
| subtitles | here | the same bytes, 1.8 to 28 times as fast (docs/dropin.md) |
| h264: one picture | here | 1.9 to 3.2 |
| h264: png | here | 1.7; making PNG files is 4.2 times as fast (docs/frames.md), and the pixels are the same when the size stays |
| h264: jpeg | here | 1.2 to 1.5; the same step sizes as in ffmpeg's files, so the same quality (docs/dropin.md) |
| h264: gif | here | from raw pictures 10 to 16 times as fast as ffmpeg's best palette, 1.5 dB closer to the film and 14 to 23 % smaller (docs/gif.md) |
| h264: raw | **ffmpeg** | 0.96 to 1.08 |
| h264, other forms: one picture | here | 1.3 to 2.8 |
| h264, other forms: png | here | 1.1 to 1.5 |
| h264, other forms: jpeg | **ffmpeg** | 0.89 to 0.94 |
| h264, other forms: gif | **ffmpeg** | 0.84 to 0.88 |
| h264, other forms: raw | **ffmpeg** | 0.36 to 0.95 |
| hevc: one picture | here | 1.3 to 2.7 |
| hevc: png | here | 1.8 to 2.4 |
| hevc: jpeg | here | 1.3 to 1.5 |
| hevc: gif | here | 1.1 to 1.2, and the better palette of docs/gif.md |
| hevc: raw | here | 1.15 to 1.35 |
| hevc: raw, other samples out of 10 bits | **ffmpeg** | 0.80 to 0.99 |
| vp9: one picture | here | 1.5 to 4.0 |
| vp9: png | here | 1.3 |
| vp9: jpeg | **ffmpeg** | 0.97 |
| vp9: gif | **ffmpeg** | the decoder wins nothing: 0.98 for raw pictures |
| vp9: raw | **ffmpeg** | 0.98 to 1.08 |
| av1: one picture | **ffmpeg** | 0.77 to 0.97: dav1d, which ffmpeg uses, is faster |
| av1: png | **ffmpeg** | 0.97 |
| av1: jpeg | **ffmpeg** | 0.81 |
| av1: gif | **ffmpeg** | 0.72 |
| av1: raw | **ffmpeg** | 0.76 to 0.86 |
| picture to png | here | the same pixels (docs/frames.md) |
| picture to jpeg | here | the same step sizes as in ffmpeg's files (docs/dropin.md) |
| graphics to webp | here | [Default quality on unscaled colour graphics](webp.md#colour-graphics-in-smear) |
| picture to webp | **ffmpeg** | with the same -q:v the pictures are 0.4 to 2.3 dB further from the source than those of libwebp, median of 4 pictures in 3 sizes (docs/dropin.md) |
| picture to webp, lossless | here | exact, 5 times as fast as libwebp (docs/webp.md) |

In a table of 60 commands the MP3 rule alone gives seven to ffmpeg. The encoder of `libs/mp3/` is level with LAME in the median by two meters, but its worst clip misses the mark, so by the letter it is not "measured to be as good".

## What was compared

`dropin/tools/compare.py` runs each command with both programs in two fresh folders and compares: exit status, names and rights of the new files, standard output; of each file the streams, metadata, times and contents of all packets, also of those that an edit list hides; where the contents differ, the decoded samples and pictures. When ffmpeg does the job, standard error has to be the same as well, without addresses and speeds. For our own jobs it is compared line by line, without addresses, versions and the names of the two programs. A difference only passes when `dropin/tools/named.txt` names it, with a limit for its size.

| List | Commands | Done here | Without a difference, or with one that has a name |
|---|---|---|---|
| from the manual, the wiki and common answers (`lists/manual.txt`) | 199 | 73 | all |
| copying, cutting, joining (`copy.txt`) | 110 | 84 | all |
| sound (`sound.txt`) | 168 | 117 | all |
| pictures (`pictures.txt`) | 78 | 57 | all |
| GIF (`gif.txt`) | 21 | 16 | all |
| **real commands together** | **576** | **347** (first round: 336) | **all** |
| the same with `-v error` in front | 576 | 347 | all |
| the sixty everyday commands, on two films and a cut-out of one | 60 | 36, 35 and 33 | all that are done here; the rest was not run by both |
| **odd, wrong, or with what is not here (`odd.txt`)** | **418** | 15 | **all.** 403 were handed over with the same status, files, standard output and messages; the other 15 are only unusual, such as `-f wav o.dat` and names with `file:` in front, or can be done here by now, such as AC-3 |
| on 81 files of unusual kinds (`unusual.py`) | 668 | 469 (428) | all |
| random cuts and copies (`cuts.py`) | 800 | 460 | all |
| random parts, rates and sizes for pictures, GIF and sound (`mixed.py`) | 900 | 649 | all |
| pictures and GIF out of films of every kind (`decoders.txt`) | 151 | 93, and 124 on request | all |
| raw video out of them (`raw.txt`) | 87 | 11, and 68 on request | all |
| random parts, rates and sizes out of them, on request (`mixed.py --kinds`) | 1,510 | 885 | all |
| random cuts of them (`cut_kinds.txt`) | 140 | 125 | all |
| subtitles (`subtitles.txt`) | 121 | 76 | all |
| files on servers (`net.txt`) | 111 | 65 | all |
| merges as yt-dlp asks for them, WebM and files in fragments (`merge.txt`) | 55 | 29 | all |
| the screen (`screen.txt`) | 96 | 61 | all |
| films with an edit list, cut again, joined, out of them pictures, GIF, HLS and sound (`edited.py`) | 2,000 | 1,282 | all |

**The random commands found what the lists had not:** hidden packets in copies, the end of a part with uneven picture times, `-ss` behind the input together with `fps`, parts that begin between two pictures, one sample more or less, 24 bits in FLAC behind the volume filter. Each was repaired or is now left to ffmpeg.

**Files unlike the first ones found more.** The 81 files of `unusual.py` were made when everything else was finished, and 59 of the first 401 commands on them differed:

- Opus copied into M4A or MOV: ffmpeg refuses that with the status 234, this program made the file. It goes to ffmpeg now, as do FLAC, VP9 and AV1 in these;
- 24 bits to 16 without anything else: ffmpeg cuts the lower bits off, here they were rounded. Now the samples are the same;
- sound whose packets have jumping times, as after Matroska, and that was cut: 8 samples too early. It goes to ffmpeg;
- a commentary or another role of a track in Matroska was lost. It goes to ffmpeg;
- HLS out of a film with pictures at uneven times: the last piece had another length. It goes to ffmpeg;
- in the text on standard error: rates that were rounded and not cut off, the shape of pixels in pictures with a resolution, the length and rate of films with uneven times, a line about the service of AC-3;
- a WebP file that said it could be transparent and was not.

So with other files more may turn up. An earlier version of this program was compared with 1,510 more.

The lists found another trap: ffmpeg mixes stereo to mono 3 dB louder when the output takes floating point, as AAC does. Such commands go to ffmpeg.

**An option is never ignored.** `dropin/tools/options.py` takes every option that `ffmpeg -h full` names, 1,411 of them, and puts each into eight commands that would be done here, in front of the input and behind it, with and without a value. Of 45,152 commands 109 stay here, and all of them have an option that `words.blood` names and a job uses.

### What a copy keeps

ffmpeg's rules for `-c copy` are not in its manual in this detail. They were found by trying (`dropin/tools/cuts.py` and small programs), and are what `copying.blood` follows:

- `-ss` in front of the input starts at the last key picture that is not later than the time, **on the clock of the decoder**: that clock begins with the first packet in decoding order whose presentation time is not before the edit list. With B-pictures and an edit list it runs up to two pictures ahead of the times that players show, so `-ss 8.3` can start at a key picture before one at 8.23 s.
- Sound then starts with the last packet whose time is not later than the decode time of that key picture. All of it is copied, and an edit list hides what lies before the start.
- `-ss` behind the input drops packets with a decode time before the start, and pictures up to the next key picture.
- For that comparison sound counts as later by what is left of the packet in which its edit list begins, and a pause in front of a stream runs on the clock too. Times are rounded to the nearest unit of the track.
- `-t` and `-to` end a stream before the first packet whose decode time is at the end or behind it. With `-ss` in front of the input the start is rounded to a unit of the track first, behind it the exact time counts.
- Without a cut, hidden packets come along: pictures from the key picture before the edit, sound from one second before it.
- A stream that begins later gets a pause in whole milliseconds, rounded down.
- In a track without composition offsets, which is all sound and films without B-pictures, the last packet lasts to the end of the edit list or of the track, whichever comes first.
- Pictures count from the first one that the edit list shows, not from where it begins: see below.

A first version was wrong for sound, and `ffprobe` did not show it: it leaves out packets that no edit shows. Since then the plain tables are compared too (`-ignore_editlist 1`).

### Films that were cut before

A film that is cut at 3.3 s with 24 pictures in a second begins between two pictures. The new file says so: its edit list starts a fifth of a picture behind the last hidden one, and by ISO/IEC 14496-12, 8.6.6 the first one that is shown comes 33 ms after the start, together with its sound. ffmpeg shows it at the start, and every later picture 33 ms too early; sound stays where it is. `ffprobe` tells the moved times, so they look right.

A first version of this program followed the standard here. A check by somebody else found that its pictures lay 33 ms behind those of ffmpeg and took them for late. A film that flashes and beeps at the same moment (`dropin/tools/sync.py`) shows which is which:

| Picture against sound, by the tables of the file | smear before | ffmpeg, and smear now |
|---|---|---|
| the film, cut once at 3.3 s | 0 ms | 0 ms |
| that file copied | 0 ms | 33 ms early |
| cut again at 3.31 s | 0 ms | 33 ms early |
| and a third time at 1.57 s | 0 ms | 57 ms early |

A player that reads such files with ffmpeg moves the pictures once more, so there it is 33, 57 and 70 ms.

**It does what ffmpeg does now,** in copies, with `-map` of several files, in pictures, GIF and HLS. The aim of this program is that nobody notices the change, `-ss`, `-t` and `-to` count in ffmpeg's times, and its users compare with those. The price is up to one picture of sync for each cut. The rule is one function, [`count_from_pictures`](../dropin/copying.blood); without its call the times of the standard are back.

`dropin/tools/edited.py` makes 120 films, with 23.976, 24, 25, 29.97 and 60 pictures in a second, with and without B-pictures, each cut at six uneven moments between 0.1 and 5 s, and each of these cut once more; four such sets were made. Random commands on such films are compared with ffmpeg, and the times of each copied packet with those of its source as ffmpeg reads it: in 1,003 copies picture and sound were moved by the same amount, the start of the cut, to within 1.5 ms. This found more of the kind, all repaired or left to ffmpeg:

- sound that began one packet late behind `-ss` when its own edit list began inside of a packet, as it does after every cut;
- a start at the wrong key picture when a stream has a pause in front; and sound alone, where ffmpeg then loses what lies in front of the first picture. That goes to ffmpeg;
- the last packet, up to one picture too short or too long;
- films whose pictures go on behind the end of the edit list, as programs for trimming write them: ffmpeg copies a stretch of what is hidden there. These go to ffmpeg;
- HLS and joining out of a film that hides more than 0.1 s: ffmpeg puts the hidden part into the pieces. These go to ffmpeg too.

With ffmpeg 8.1.4 the times are the same, but the last picture lasts up to one picture less: that rule changed between 6.1 and 8.1.

### Copies of HEVC with open groups

With `-ss` behind the input a copy can begin at a key picture behind which come some that are shown before it. ffmpeg lets the stream begin with the key picture; so does this program now. One number differs: the header of the track gives the length of all samples (ISO/IEC 14496-12, 8.4.2), up to 0.16 s more than with ffmpeg, which leaves those pictures out. HEVC files written by ffmpeg itself had gone to ffmpeg in the first round, because they have a box, `fiel`, that was not known.

### Differences that have a name

The complete list with its limits is `dropin/tools/named.txt`. The ones that matter:

| Where | Difference | Why it stays |
|---|---|---|
| standard error | see [Messages](#messages) | |
| all files | the tags that name the program, the list of brands, the names of tracks | they say who wrote the file |
| Matroska to MP4 | decode times up to 0.1 s earlier; the last packet of sound stays whole | Matroska has no decode times, and its times are whole milliseconds |
| a picture and Opus merged into WebM | the sound begins 7 ms before zero and not at zero; an empty mark `VENDOR_ID` is not copied | newer versions of ffmpeg do the same; ffmpeg 6.1 moves the sound against the picture. Merges: `yt-dlp.md` |
| AAC out of files in fragments | the last packet is up to 13 ms shorter; other mean bit rates in the description | the file says so; ffmpeg 6.1 takes that packet for a nearly whole one |
| WebM and Matroska with sound whose start only prepares the decoder | everything 7 to 23 ms earlier | the start that only prepares the decoder is hidden and not played |
| joining | everything 21 to 23 ms earlier | the same for AAC |
| joining | settings of the decoder are not repeated in front of key pictures | the decoded pictures are equal |
| HLS | all times 0.4 s lower, sound in groups of another size, the last piece told up to 0.12 s longer | players look at differences of times only |
| sound out of MP3, AAC, Vorbis and DTS | less than 0.05 steps of 16 bits on average | two decoders round differently |
| AAC with noise that the decoder makes | the noise is another one | ISO/IEC 14496-3, 4.6.13: it is random. Files of ffmpeg's encoder have it by default |
| AC-3 | up to a tenth of the level with noisy material, below one step with a tone | a decoder puts noise of its own into lines without bits: `docs/ac3.md` |
| Opus | ours is within one step of libopus; ffmpeg's own decoder is 45 steps away from both on the test voice (level 644) | |
| `-ss` in front of MP3, AAC, Opus, DTS | the first 0.1 s | ffmpeg begins to decode at that packet without what came before; ours are the samples of the whole sound |
| `-ar` | another filter; the last sample may be counted here and not there | `docs/resample.md` |
| `volume`, mono to stereo | at most one step | halves are rounded in the other direction |
| pictures and raw video out of films with 10 bits or 4:2:2 | see [Films of every kind](#films-of-every-kind) | two ways of rounding |
| WebVTT, SRT, ASS | the line that names the program in ASS | |
| pictures out of JPEG files | at least 60 dB apart | two decoders round differently |
| JPEG | at least 36 dB apart at the coarsest quality | the same step sizes, another rounding |
| smaller pictures | at least 40 dB apart (36 in the first round: see [Films of every kind](#films-of-every-kind)) | another rounding of the same filter |
| GIF | another table of colours | see [GIF](#gif) |

Metadata that are not known to be carried in the same way send the command to ffmpeg. The brands of an MP4 file (`major_brand` and the like), which ffmpeg writes into MP3 and FLAC as tags, are left out.

## Speed

The original Linux runs used the sixty commands in `dropin/tools/everyday.txt`. At the time ffmpeg handled the twelve video encodes, seven MP3 encodes and one command each for Opus, `loudnorm`, WebP and MKV.

**Who does them:** copying 5 of 7, cutting 3 of 3, joining 2 of 2, single tracks 3 of 3, sound 8 of 16, changes of sound 2 of 3, pictures 9 of 10, GIF 2 of 2, HLS 2 of 2, encoding of film 0 of 12: **36 of 60** with the first film. With the second film 35, because its frame has a shape that gives a JPEG file of an odd height. With `-v error` in front both are one more: the transport stream, whose description cannot be made. The third film is a stretch of the first that begins inside of a cut and hides its first 8 s; joining it and making HLS of it go to ffmpeg, so 33 are left.

Medians of ten runs after one to warm up, both programs in turns, input and output in memory, the old output removed. Films: 60 s of Big Buck Bunny (30 pictures a second) and of Sintel (24), 1080p. The program was made with the first film. All commands ran as they stand, so both programs described input and output on standard error. After the timing only checks for damaged files, one for sound, an old language number and how far into a playlist's first piece is looked were changed.

| Kind | Big Buck Bunny: median (range) | Sintel | Big Buck Bunny, cut before |
|---|---|---|---|
| copy | 10.3 (8.51 to 13.8) | 4.4 (3.67 to 4.7) | 12.6 (8.16 to 13.6) |
| cut | 14.4 (13.33 to 16.9) | 4.5 (4.34 to 10.5) | 19.7 (14.25 to 22.2) |
| join | 9.7 (8.49 to 11.0) | 4.2 (3.79 to 4.7) | 9.5 |
| tracks | 16.5 (9.68 to 17.0) | 12.4 (3.49 to 14.9) | 17.2 (8.67 to 20.9) |
| sound | 6.4 (3.06 to 26.1) | 6.9 (1.30 to 25.6) | 7.1 (3.69 to 26.6) |
| sound edit | 11.0 (5.43 to 16.6) | 11.2 (4.83 to 17.5) | 10.7 (5.52 to 15.9) |
| pictures | 3.3 (1.14 to 6.8) | 1.7 (0.97 to 5.6) | 2.5 (1.15 to 6.1) |
| gif | 2.5 (0.97 to 4.0) | 2.3 (1.15 to 3.5) | 2.6 (0.98 to 4.3) |
| hls | 5.7 (3.96 to 7.3) | 5.1 | |
| **all** | **7.1 (0.97 to 26.1)** | **4.5 (0.97 to 25.6)** | **8.2 (0.98 to 26.6)** |

Together the median is 5.6. Most of this is the start of the program: ffmpeg 6.1.1 of Ubuntu needs 50 ms before it does anything, this one 2. A static ffmpeg starts faster, see below. What is left with longer jobs is in the reports of the packages.

Seconds with Big Buck Bunny, median and range; processor time and peak memory are smear's and then ffmpeg's. "Static 8.1" is how many times as fast smear is as ffmpeg 8.1.4 without shared libraries.

| Command | smear | ffmpeg 6.1.1 | Times as fast | Static 8.1 | Processor time, s | Memory, MB |
|---|---|---|---|---|---|---|
| `-i film.mp4 -c copy out.mp4` | 0.013 (0.010 to 0.016) | 0.136 (0.131 to 0.152) | 10.30 | 9.89 | 0.01, 0.17 | 14, 56 |
| `-i film.mov -c copy out.mp4` | 0.013 (0.011 to 0.014) | 0.155 (0.126 to 0.166) | 11.83 | 7.66 | 0.01, 0.21 | 14, 56 |
| `-i film.mkv -c copy out.mp4` | 0.017 (0.015 to 0.021) | 0.149 (0.132 to 0.165) | 8.51 | 4.61 | 0.02, 0.19 | 14, 56 |
| `-i film.mkv -codec copy -movflags +faststart out.mp4` | 0.018 (0.016 to 0.029) | 0.173 (0.151 to 0.249) | 9.89 | 4.75 | 0.02, 0.21 | 14, 56 |
| `-i film.mp4 -c copy -movflags +faststart out.mp4` | 0.012 (0.010 to 0.014) | 0.164 (0.132 to 0.275) | 13.83 | 8.05 | 0.01, 0.20 | 14, 56 |
| `-ss 00:00:10 -i film.mp4 -t 00:00:10 -c copy out.mp4` | 0.007 (0.005 to 0.008) | 0.099 (0.089 to 0.130) | 14.43 | 10.33 | 0.01, 0.11 | 14, 56 |
| `-i film.mp4 -ss 5 -to 15 -c copy out.mp4` | 0.006 (0.004 to 0.010) | 0.100 (0.091 to 0.113) | 16.88 | 11.70 | 0.01, 0.11 | 14, 56 |
| `-ss 10 -i film.mp4 -c copy out.mp4` | 0.011 (0.010 to 0.015) | 0.142 (0.118 to 0.161) | 13.33 | 6.94 | 0.01, 0.18 | 14, 56 |
| `-f concat -safe 0 -i list.txt -c copy out.mp4` | 0.024 (0.021 to 0.027) | 0.264 (0.228 to 0.287) | 10.98 | 6.14 | 0.02, 0.37 | 14, 62 |
| `-i film.mp4 -i sound.m4a -map 0:v -map 1:a -c copy out.mp4` | 0.014 (0.012 to 0.020) | 0.120 (0.109 to 0.137) | 8.49 | 6.62 | 0.01, 0.16 | 14, 56 |
| `-i film.mp4 -an -c:v copy out.mp4` | 0.012 (0.010 to 0.015) | 0.113 (0.096 to 0.130) | 9.68 | 5.25 | 0.01, 0.13 | 14, 56 |
| `-i film.mp4 -vn -c:a copy out.m4a` | 0.007 (0.005 to 0.008) | 0.111 (0.104 to 0.139) | 16.50 | 10.10 | 0.01, 0.13 | 14, 56 |
| `-i film.mp4 -vn -acodec copy out.aac` | 0.007 (0.007 to 0.008) | 0.121 (0.107 to 0.135) | 17.00 | 8.71 | 0.01, 0.14 | 14, 56 |
| `-i film.mp4 -vn -acodec pcm_s16le -ar 44100 -ac 2 out.wav` | 0.053 (0.048 to 0.059) | 0.254 (0.234 to 0.328) | 4.78 | 2.78 | 0.16, 0.30 | 16, 56 |
| `-i film.mp4 -ar 16000 -ac 1 -c:a pcm_s16le out.wav` | 0.035 (0.032 to 0.041) | 0.241 (0.225 to 0.280) | 6.90 | 4.25 | 0.10, 0.28 | 16, 56 |
| `-nostdin -threads 0 -i song.mp3 -f s16le -ac 1 -acodec pcm_s16le -ar 16000 -` | 0.076 (0.064 to 0.152) | 0.232 (0.208 to 0.260) | 3.06 | 2.24 | 0.21, 0.27 | 14, 51 |
| `-i song.mp3 out.wav` | 0.020 (0.016 to 0.025) | 0.213 (0.195 to 0.257) | 10.69 | 6.27 | 0.05, 0.25 | 14, 51 |
| `-i song.wav out.flac` | 0.029 (0.026 to 0.041) | 0.304 (0.266 to 0.352) | 10.41 | 5.92 | 0.09, 0.34 | 14, 55 |
| `-i song.flac out.wav` | 0.030 (0.028 to 0.039) | 0.113 (0.097 to 0.129) | 3.82 | 1.94 | 0.08, 0.18 | 15, 51 |
| `-i song.wav -c:a aac -b:a 128k out.m4a` | 0.086 (0.080 to 0.162) | 2.238 (2.075 to 2.391) | 26.07 | 18.00 | 0.27, 2.27 | 32, 52 |
| `-i voice.opus out.wav` | 0.043 (0.038 to 0.057) | 0.257 (0.234 to 0.310) | 5.92 | 3.08 | 0.12, 0.29 | 19, 51 |
| `-i song.wav -af volume=0.5 out.wav` | 0.011 (0.009 to 0.015) | 0.180 (0.156 to 0.223) | 16.63 | 6.08 | 0.03, 0.22 | 14, 51 |
| `-hide_banner -i song.mp3 -af volumedetect -f null -` | 0.040 (0.036 to 0.045) | 0.219 (0.199 to 0.259) | 5.43 | 3.42 | 0.08, 0.25 | 14, 52 |
| `-ss 00:00:05 -i film.mp4 -frames:v 1 out.jpg` | 0.060 (0.056 to 0.070) | 0.202 (0.198 to 0.217) | 3.34 | 2.74 | 0.14, 0.33 | 49, 130 |
| `-ss 5 -i film.mp4 -frames:v 1 -q:v 2 out.jpg` | 0.062 (0.051 to 0.072) | 0.214 (0.202 to 0.240) | 3.47 | 2.92 | 0.14, 0.35 | 47, 133 |
| `-ss 5 -i film.mp4 -vframes 1 out.png` | 0.072 (0.064 to 0.138) | 0.340 (0.310 to 0.381) | 4.75 | 6.83 | 0.15, 0.45 | 48, 151 |
| `-i film.mp4 -vf fps=1 out%04d.png` | 3.711 (3.184 to 4.245) | 5.508 (5.102 to 6.645) | 1.48 | 3.03 | 14.04, 19.87 | 155, 191 |
| `-i film.mp4 -vf fps=1 -q:v 2 out%04d.jpg` | 3.176 (2.862 to 3.523) | 3.626 (3.282 to 4.077) | 1.14 | 1.12 | 11.28, 10.96 | 128, 198 |
| `-i short.mp4 out%05d.png` | 1.140 (1.081 to 1.290) | 7.730 (7.516 to 8.130) | 6.78 |  | 4.35, 29.58 | 206, 204 |
| `-i photo.png out.jpg` | 0.084 (0.072 to 0.098) | 0.162 (0.143 to 0.198) | 1.91 | 0.99 | 0.08, 0.17 | 28, 75 |
| `-i photo.jpg -vf scale=800:-1 out.jpg` | 0.040 (0.037 to 0.053) | 0.098 (0.086 to 0.148) | 2.43 | 1.08 | 0.04, 0.09 | 14, 55 |
| `-i photo.webp out.png` | 0.056 (0.033 to 0.094) | 0.290 (0.220 to 0.425) | 5.14 | 8.62 | 0.04, 0.22 | 14, 68 |
| `-i short.mp4 -vf fps=10,scale=320:-1:flags=lanczos out.gif` | 0.690 (0.615 to 1.534) | 0.670 (0.631 to 1.070) | 0.97 | 1.00 | 2.22, 1.93 | 115, 112 |
| `-i short.mp4 -vf fps=10,scale=320:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse out.gif` | 0.730 (0.668 to 0.821) | 2.936 (2.624 to 3.261) | 4.02 | 3.65 | 2.47, 4.37 | 118, 164 |
| `-i film.mp4 -c copy -f hls -hls_time 6 -hls_playlist_type vod out.m3u8` | 0.022 (0.019 to 0.024) | 0.162 (0.149 to 0.194) | 7.35 | 4.95 | 0.04, 0.21 | 19, 59 |
| `-i film.m3u8 -c copy out.mp4` | 0.043 (0.038 to 0.049) | 0.170 (0.148 to 0.206) | 3.96 | 2.66 | 0.05, 0.22 | 42, 58 |

The column "Static 8.1" is from an earlier version of this program. Against that ffmpeg the median was 4.9 (0.99 to 18.0).

The slowest three with Sintel: `-i film.mp4 -vf fps=1 -q:v 2 out%04d.jpg` 0.97, `-i short.mp4 -vf fps=10,scale=320:-1:flags=lanczos out.gif` 1.15, `-i film.mp4 -vf fps=1 out%04d.png` 1.23. An earlier version had 1.01, 1.20 and 1.17 there, and 1.08 for the plain GIF of Big Buck Bunny. In 30 rounds in turn that GIF took 0.793 s with the earlier version, 0.799 with this one and 0.778 with ffmpeg: a tie, and no loss through the changes.

### The best commands of ffmpeg

`dropin/tools/best.py` gives ffmpeg better commands than the usual ones: less searching in the input, no sound where none is wanted, the quickest settings that keep the kind of result. Times as fast as the best of them, over both versions:

| Job | smear | Best command of ffmpeg | Times as fast |
|---|---|---|---|
| copy an MP4 file | 0.014 s | 0.086 s, static 8.1: `-i film.mp4 -c copy o.mp4` | 6.25 |
| sound to 16 kHz mono | 0.029 s | 0.105 s, static 8.1: `-i film.mp4 -ar 16000 -ac 1 -c:a pcm_s16le o.wav` | 3.65 |
| WAV to AAC, 128k | 0.076 s | 0.659 s, static 8.1: `-i song.wav -c:a aac -aac_coder fast -b:a 128k o.m4a` | 8.62 |
| one JPEG | 0.060 s | 0.155 s, static 8.1: `-ss 5 -probesize 100k -analyzeduration 0 -i film.mp4 -map 0:v -frames:v 1 -q:v 2 o.jpg` | 2.61 |
| a PNG each second | 3.382 s | 4.397 s, static 8.1: `-i film.mp4 -an -vf fps=1 -pred sub -compression_level 1 o%04d.png` | 1.30 |
| a JPEG each second | 3.111 s | 3.331 s, static 8.1: `-i film.mp4 -vf fps=1 -q:v 2 o%04d.jpg` | 1.07 |
| GIF | 0.623 s | 0.559 s, static 8.1: `-i short.mp4 -an -vf fps=10,scale=320:-1:flags=fast_bilinear o.gif` | **0.90** |

**Where ffmpeg wins: a plain GIF.** With a quicker scaler, or in the static build, ffmpeg needs 6 to 10 % less time than this program; the picture is 14 to 17 dB worse. A JPEG picture for each second is nearly a tie as well: decoding the film is all of the work, and there both programs are equally fast.

**The next gain** would be to leave out pictures that are neither wanted nor needed by others. With `fps=1` that can be a large part of a film. `libs/h264/` has no such option, and it was not added here.

**Few pictures out of much film are a tie,** because decoding is everything then (medians of six runs): a PNG for each minute out of 20 minutes at 320x180, 4.50 s against 4.46; one for each 10 s out of a minute of Sintel at 1080p, 5.02 s against 5.02.

**Long input** (one run each): an hour of MP3 to WAV takes 1.7 s and 11 MB (ffmpeg 10.3 s, 51 MB), copying a film of two hours 0.24 s and 66 MB (6.3 s, 122 MB), a PNG for each minute of it 27.8 s and 76 MB (26.2 s, 76 MB). So memory does not grow with the length, but for the tables of a film that is copied.

On one processor the jobs on films are at least as fast too: a JPEG picture for each second 1.0, PNG 1.6, a GIF 1.1, one picture 1.7 times as fast (two runs each, before the change for GIF).

### PNG extraction on macOS

29 December 2026, Apple M4 MacBook Air, 16 GB, macOS 27.3.1 arm64, Blood 0.0.25 release, FFmpeg 9.0.2. On a generated 720p film, 37 of the same 60 commands ran natively, up from 36 on `641c0b0`. The extra command copied the film from MP4 to MKV. With `-v error` the counts were 38 and 37.

The table measures whole processes writing unscaled PNG files from generated H.264 video to local storage. Each tool had one warm-up. Each round used a different order, cycling through all six permutations. Times are median wall milliseconds, with default thread counts. The previous build was `6e8299c` in the original measurement series based on `641c0b0`. These figures predate integration with the second round.

| Input and output | Rounds | Previous | Now | FFmpeg |
|---|---:|---:|---:|---:|
| 720p, all 150 frames | 12 | 765.8 | 102.2 | 481.1 |
| 1080p, all 120 frames | 6 | 583.9 | 149.8 | 749.0 |
| 720p, `-vf fps=1`, 60 frames | 6 | 437.1 | 410.4 | 582.0 |
| 720p, first frame | 12 | 15.2 | 10.4 | 45.8 |

All four output sequences matched FFmpeg after decoding to RGB24. PNG compression and file sizes differ. The 150-frame output took 25.62 MB against FFmpeg's 25.49 MB. A separate six-pair run measured median peak memory of 108.5 MiB and 131 MiB respectively. See the [raw times and RGB hashes](../dropin/results/png-mac.json) and [colour checks](frames.md#unscaled-rgb-on-aarch64).

Workers write and close their own exclusive files in the existing batch directory. This removes a second temporary file, rename and forced file and directory sync for each picture. Output still waits for successful staging of the entire batch. There is no per-picture guarantee against power loss. For 8-bit 4:2:0 H.264 to PNG sequences without an `fps` filter, fewer decoder slots hold full-sized pictures in memory. Sparse sampling keeps the longer decoder queue.

With the generated everyday inputs in `MEDIA`, repeat the comparison with the installed FFmpeg using

```sh
blood build dropin --release -o ./smear-wrapper
python3 dropin/tools/everyday.py time ./smear-wrapper "$MEDIA" png.json --runs 6 --only 'short.mp4 out%05d.png'
```

## When ffmpeg does the job

Against `/bin/true` in the place of ffmpeg, so that only the time to decide is left (`dropin/tools/extra.py`, medians of 21 runs):

| Command | Extra time |
|---|---|
| an option that is not known, `-version` | 1.6 ms |
| 2 hours of film, to H.264 | 1.6 ms |
| 1 hour of MP3, to MP3 | 1.8 ms |
| 2 hours of film, many JPEG files | 2.8 ms |
| the longest of twelve | 2.9 ms |
| 2 hours of film that cannot be described | 8 ms |

With ffmpeg itself, for `-version`, 120 runs in turn: 57.1 ms with this program in front and 55.1 without it.

**A first version took up to 87 ms**, past the stop number of 50, for a film of two hours: it read the packet tables before it asked the simple questions. The order in [How it decides](#how-it-decides) comes from that. What is left: a film whose headers alone speak against the job, for example a codec that is not read here, costs the reading of these headers, 7 to 10 ms for two hours of film with half a million packets, and less for shorter ones. When standard input is a pipe, it has to be read before the kind of the file is known; ffmpeg then starts when all of it is there, or 256 MB.

## JPEG without a quality

`-q:v N` is taken literally: the table in ffmpeg's files is the intra matrix of ISO/IEC 13818-2 times N, divided by 8 and rounded down, with 8 for the mean of a block; 1 is the same as 2. The files here have the same table. On 15 pictures of both films in full size they are 0.02 to 0.12 dB further from the picture than those of ffmpeg in the median and 1 to 2 % smaller; where the picture was made smaller, the scaler counts too, and it is 0.1 to 0.6 dB.

Without `-q:v` ffmpeg derives a quantiser from a bit rate, between 2 and 8 for the pictures tried. How is not documented. Here it is the finest that ffmpeg chose for pictures of about that size and content, read from 140 files out of the two films. On 15 other pictures in four sizes the files are better than those of ffmpeg in the median, by 0.05 to 3.2 dB, and 1.0 to 1.35 times as large; the worst single picture is 0.6 dB below. In an earlier check with 29 pictures one, 320 pixels wide, was 2.2 dB below. Many JPEG files without `-q:v` go to ffmpeg, because there the quality changes from picture to picture.

`dropin/tools/jpeg_quality.py` makes these numbers.

## GIF

PSNR against the film at 10 pictures a second, 3 s, mean of all pictures (`dropin/results/gif.txt`):

| 320 pixels wide | smear | ffmpeg with a palette | ffmpeg without |
|---|---|---|---|
| Big Buck Bunny, two places | 36.6 and 36.8 dB | 31.6 and 31.6 | 21.2 and 21.1 |
| Sintel | 38.1 dB | 32.9 | 21.0 |
| a fractal | 35.3 dB | 30.3 | 21.2 |
| Size of the file against ffmpeg, 320 and 480 wide | | 0.34 to 0.86 | **1.4 to 1.7 times as large** |

Without `palettegen` ffmpeg uses one fixed table of colours. The command does not ask for a better one, but there is no reason to make a worse picture on purpose; whoever counts bytes gets a larger file.

## Interrupted and broken off

`dropin/tools/signals.py`: SIGINT, SIGTERM and SIGHUP to the program or its whole group, at three moments of a long job: status 255 as with ffmpeg, within 20 ms, nothing left behind. ffmpeg keeps a shorter file then; here there is none. When the working process is killed or crashes, ffmpeg does the job. 

**After SIGKILL nothing stays either.** Before, the hidden file `.NAME.smear-NUMBER` was left in 7 of 40 kills. Now a small process waits at the end of a pipe whose other end the parent and the child hold. When both are gone without a word, it removes what they had begun; when they end in good order, it is told to go. It has a session of its own, so it also outlives a SIGKILL for the whole group; only when everything is killed at once, as when a container ends, does the file stay. It holds none of the open files, so nobody waits for it. It costs about 0.15 ms; the shortest job takes 2.2. Files without a name (`O_TMPFILE`) would do the same only for jobs that write one file from its start: the packages write by name, some through files in between, and such a file cannot take the place of an old one.

**When the output cannot be written** (`dropin/tools/broken.py`, 14 cases): the reader of a pipe leaves, 224; no space left, 228; a file that can only be read, 247; the limit for the size of files, 153. Status and messages are those of ffmpeg. Before, a reader that had left gave 1, and a full disk behind standard output gave **0**, as if all had gone well. One case differs: when standard output is closed (`>&-`), the runtime of the language opens `/dev/null` in its place before the program begins, so the status is 0 and not 247. No file is harmed.

## Damaged and hostile input

`dropin/fuzz/fuzz.py` damages 34 small files of all kinds in one to four places and gives each to a job that is done here; every fifth time it makes a command line out of random words. A run is a fault when the working process crashes, when it takes more than 5 s or 1 GB, or when something is left behind. Three processes for one hour:

| | |
|---|---|
| Inputs | 2,131,016 |
| Done here | 283,532 |
| Given to ffmpeg (`/bin/true` stood for it) | all others |
| Crashes, files left behind | none |
| Longest | 1.2 s in the 42 minutes before the pause below, and nothing above 5 s after it |
| Most memory | 72 MB |

One input in each of the three processes seemed to take 6.8 s, in the same hundredth of a second. Repeated, they take 4 to 20 ms: the whole virtual machine had stood still, as `docs/convert.md` saw it too.

After that hour the program changed several times, and shorter runs with three processes followed: 650,000 more inputs, no fault.

**Behind the changes for cut films and standard error** the first run of 25 minutes, 535,550 inputs, found one fault: a damaged Matroska file whose length is close to the largest number there is. The sum that rounds it for the line `Duration` was too large, and the check of the language stopped the process; ffmpeg did the job. All sums and loops over numbers from a file in the new parts were gone through then, and limits put in front of them. `fuzz.py` writes extreme numbers of 64 bits as well now. The next run of 25 minutes, 842,736 inputs of which 113,352 were done here, found nothing; the longest took 0.61 s and the most memory was 83 MB. After it `main` was merged once more, with changes in `libs/mp4/`: the lists, the process checks and 88,301 more inputs found nothing.

**The second round.** `fuzz.py` knows 20 more files and the new jobs, and in one of four runs the file comes from a server in the same process whose answers are damaged as well: wrong lengths and ranges, other statuses, answers that break off, bytes that are none, pieces with wrong sizes, addresses that lead nowhere. Three processes for 30 minutes: 275,105 inputs, 34,326 of them done here, no crash, nothing left behind, at most 87 MB. 13 inputs took 5 to 6.8 s and one, a live playlist without news, was stopped after 20 s: all had a server that promised more than it sent and then kept silent for 3 s, twice. That is waiting and no hang, and the tool allows for it now. The program that was tested is the final one but for the last line of the text and one number in it.

After the merges for yt-dlp came in, `fuzz.py` learned them too, and two processes ran for ten minutes with the joined program, one of them with nothing but these merges: 81,114 inputs, 17,857 of them done here, no fault, at most 87 MB.

It found a hang while it was made: a helper that loads parts of a file waited for ever when nobody read the end of a block, because nothing that was wanted lay there. That was in `libs/net/far.blood`, is repaired there, and has a test.

**What earlier runs found:**

- A crash: an MP4 track that names packets but has none in the file. ffmpeg did the job, because the parent noticed; it is repaired all the same.
- A hang of 18.7 s: a damaged time let one picture last 93 hours, and `fps=1` wrote 335,549 equal PNG files. A picture that would be repeated more than 10,000 times now goes to ffmpeg.

**The same damage, both programs** (`dropin/tools/hurt.py`): of 1,200 damaged files 217 were still taken here. For 209 of them the files are those of ffmpeg. In a first round there were also cut-off MP3 files, of which ffmpeg makes one more frame; such files now go to ffmpeg. The rest are bytes changed inside of a packet or in the table of chunks of an MP4 file: both programs make something of it, and not the same.

## Messages

**Everything that programs read is there, in the form of ffmpeg 6.1:** the banner unless `-hide_banner` is given, `Input #0` with its metadata, `Duration`, the `Stream` lines, `Output #0`, `Stream mapping`; then the last line with `frame=`, `size=`, `time=`, `bitrate=` and `speed=`, the line with the sizes of the streams, the pieces of HLS as they are written, and the blocks of `-progress`. The levels are those of ffmpeg: with `-v warning` or lower there is no description, and with `quiet` nothing at all.

The description is written before the work begins; for films, when the first picture is ready to be written. So a job that finds no picture in its part is given to ffmpeg without a word before that. While a job on a film runs, its state comes every half second; jobs on sound and copies tell only the end.

It has the form of 6.1 whatever ffmpeg is installed: to learn the form of another version, that would have to be started, which takes more than 20 times as long as the shortest job. The first line says `ffmpeg version 6.1-smear`, and the encoder is called `smear`.

`describe.blood` puts the lines together, `pages.blood` and `pages_more.blood` read what stands in them, from headers only. How each number follows from the tables was found by comparing: all lists, both films, 480 cut films and the 81 unusual files show the same lines as ffmpeg 6.1.1. These differ, by name:

| Not here | Why |
|---|---|
| `Press [q] to stop, [?] for help` | no keys are read |
| `Qavg`, how many colours `palettegen` counted, sizes in the last line of encoded files | numbers of another encoder |
| remarks of the library that turns colours, `Auto-inserting ... bitstream filter`, `Non-monotonic DTS` when joining | steps that do not happen here |
| what decoders say about damaged pictures and frames, and the line `libdav1d` | copies do not decode; the decoders here have other words |
| `time=` in the last line of copies and sound: up to one packet later, 0.16 s in most files and 0.256 s with 8,000 samples in a second | ffmpeg tells when the last packet begins, this program when it ends. The comparison did not look at that number in the first round, so it was not named then |
| the rate that ffmpeg guesses for the screen, the second line of a file with several clocks | see [The screen](#the-screen) |

**What cannot be described in the same words goes to ffmpeg, but only when the level lets the text through:**

- live streams, and transport streams: the rate of the sound is a mean over as much as ffmpeg happened to read;
- files with subtitles that are pictures, with data, chapters, a cover, or metadata that are not known;
- codecs other than H.264, HEVC, VP9, AV1, AAC, Opus and AC-3 in films, and pictures made of fields when they are only copied: which field comes first is only known when one is decoded;
- pictures at uneven times to which no usual rate fits, colours that the file and the stream tell differently;
- sound that begins 4 to 6 s into the file: ffmpeg looks 5 s ahead and tells less about later sound.

With `-v warning`, `-v error` or `-v quiet` these are done here as before: 347 of the 576 commands instead of 336.

**It costs at most 0.4 ms.** Medians of 100 rounds in turn, in milliseconds (`-v error` against nothing), and the version before the text and the third process:

| Job | before, `-v error` | now, `-v error` | now, with the text |
|---|---|---|---|
| copy a small file | 2.07 | 2.19 | 2.32 |
| copy a minute of 1080p | 11.52 | 11.38 | 11.77 |
| cut 20 s out of it | 7.66 | 7.90 | 7.99 |
| MP3 to WAV | 30.1 | 29.0 | 30.2 |
| WAV to FLAC | 9.85 | 10.07 | 9.85 |
| M4A to WAV | 10.56 | 10.29 | 10.53 |
| a PNG picture | 63.5 | 65.0 | 63.3 |
| a small GIF | 126.8 | 121.7 | 123.1 |

The rows for copying, cutting and sound of the sixty commands were timed both ways as well, ten runs each on three films: with the text the medians are 0.7 and 0.9 ms higher and 2.0 ms lower.

`-stats` and `-nostats`, `-y`, `-n` and `-nostdin` mean what they mean in ffmpeg; `-n`, and an output that exists without `-y`, are left to ffmpeg, which asks its own question. When a damaged file is given up in the middle, ffmpeg begins anew, and its description stands there a second time.

## Adding a job

Three files are touched for a new kind of sound, picture or container, and one line of rules. The package stays as it is: its command line is called inside of the process, with its messages kept back.

**A decoder of sound.** Vorbis, AC-3 and DTS were added in this way after everything else was finished, in about 25 lines each and one line of rules. What Vorbis took, with `vorbis.run(args, threads)` as it was in the package:

```blood
// sound.blood
pub enum Coding { Wav, Flac, Mp3, Aac, Opus, Vorbis, Ac3, Dts }

// look_at_sound: recognise it by its first bytes, and tell rate, channels and tags from the headers only
if std.bytes.eq(d[0..4], b"OggS") && std.bytes.eq(d[28..35], b"\x01vorbis") { return plain_source(path, .Vorbis, rate, channels) }

// decode: from the file to a WAV file
.Vorbis => {
    let told = answer_of("vorbis", vorbis.run(["decode", s.path.clone(), "--format", form.clone(), "-o", to.clone()], std.tasks.Tasks.width()))?
    // the line of JSON says whether anything was damaged; then ffmpeg does it
    if form == "f32" { 32 } else { depth }
}

// judge: the name of its rule
.Vorbis => "vorbis read"

// rules.blood
Rule { job: "vorbis read", who: .Ours, why: "8.2 to 8.8 times as fast, within 0.024 steps of libvorbis (docs/vorbis.md)" },
```

The compiler names every `match` that lacks the new case. The package goes into `deps` in `package.blood`.

| What | Where |
|---|---|
| An encoder of sound | the format in `format_of` (`main.blood`), the usual codec of the format in `sound_job`, a case in `write_sound` |
| An encoder of pictures | `film_job` in `moving.blood` shows it with `convert`: take the options, `ask` the rule, call the package. A quality that is not measured against the same setting of the other encoder gets a rule with `Theirs` |
| A container as input | a case in `container_of` and a job like `matroska_job`: the package makes an `mp4.Movie` with takes, the rest is there |
| A filter for sound or pictures | `sound_job`, or `Filters.read` and `Press` in `pictures.blood`; its name also in `check_early` |
| An option | a line in `words.blood`, and its name in the list of the format in `check_early`. Then the job has to `take` it, or the command goes to ffmpeg |
| A job for files on servers | `inner_work` in `remote.blood` gives each address a name that all readers take; a job that maps its input into memory has to fetch what it needs first, as `Film.make` does |
| A decoder of pictures | a case in every enum of `eyes.blood`, its headers in `looks.blood`, and one line of rules for each kind of job |

Then commands with it go into a list in `dropin/tools/lists/`, and `compare.py` has to show no difference without a name.

## The program for the Mac has the same name

The Mac program of this repository is also called `smear`. It has the subcommands `cuts`, `probe` and `kernels`, and options with two dashes. ffmpeg has neither: a first word without a dash is an output there, and `--size` is an error. So one program could serve both, with one question at the start: is the first word one of these three, or does it begin with `--`? Then it is the Mac program, else this one.

The two programs remain separate. `scripts/build.sh` builds the Apple media tool. `blood build dropin --release -o ./smear-wrapper` builds the ffmpeg-compatible wrapper under a distinct filename so both can be used on the same Mac.

## `ffprobe`

Since the end of 29 December the program takes the command line of `ffprobe` too, when it is called by that name: [ffprobe.md](ffprobe.md). The rule is the same: a field that is not known to be the same sends the command to the installed ffprobe. `install.sh --link-ffprobe` makes the link.

## Tests, packing, and what a run on GitHub costs

- `blood test dropin --release`: 63 tests for the command line, numbers, choice of streams, filters, names, tags, rules, edit lists, the lines on standard error, titles and their forms, samples of 10 bits, the heads of VP9, parts of files on servers and places on the screen.
- `dropin/pack/pack.sh FOLDER` builds the archive and checksum for Linux x86-64 or Apple silicon. The Linux package includes the OpenSSL 3 helper. The [installer](../README.md#install) puts `smear` and `smear-probe` under `~/.local` by default. The optional `--link-ffmpeg` and `--link-ffprobe` flags leave existing files in place. Use the matching installer with `--remove` to uninstall.
- `.github/workflows/test.yml`: on pull requests only, one Linux job, read rights, no secrets, older runs stopped, 45 minutes at most, the one action pinned to a commit. It builds the program and tests the packages with changed files (`dropin/ci.sh`).

The first three runs took 2 minutes 37 seconds, 3 minutes 40 and 4 minutes 1, nearly all of it for the build and the tests. GitHub counts whole minutes, so such a run costs 3 to 5 minutes of a Linux machine. A change in other packages tests a different number of them; that is not measured.

## A check by somebody else on the second round

The 1,073 command lines of the first check show no new kind of difference, and 220 films with edit lists are cut as with ffmpeg. 569 new ones on films of fifteen kinds, 18 subtitle files and a server with fifteen kinds of behaviour, 155 of them done here:

- Pictures, texts and sound are the same. PNG and JPEG files lack the shape of the pixels that ffmpeg writes (`1:1`, or `268:267` after `scale=320:-2`).
- **A server that sends no parts of a file, or breaks off:** the whole film comes out here. ffmpeg 6.1 leaves an empty or a short file and mostly status 0.
- A certificate that cannot be checked sends the command to ffmpeg, which accepts it unless `-tls_verify 1` is given.
- 24 kills while a server was sending left nothing behind.

## What is not known

- **Servers on the real internet.** All tests ran against a server of our own on the same machine, `docs/net.md` against nginx, nginx-rtmp and MediaMTX there. Servers that want headers, cookies or an address that is made anew each time were not tried.
- Real live streams of long duration: the longest one here took 20 s; `docs/net.md` has 30 minutes with the same package.
- Interlaced and 10-bit films from cameras and television. All of them here were made by x264 and x265.
- **Other versions of ffmpeg.** The rules were found with 6.1.1. With 8.1.4 the 239 commands of the lists for copying, sound and pictures that are done here show no other difference in the files; the text on standard error has the form of 6.1 and was not compared. Nothing older than 6.1 was compared; the install test on Ubuntu 22.04 and Debian 12 only checks that everything runs with their 4.4 and 5.1.
- Films from phones and cameras. All films here were made by x264 and x265 through ffmpeg. Such files often have metadata, time codes and uneven times that send them to ffmpeg, and that is not measured.
- How people see and hear the results. JPEG, GIF and AAC are judged by numbers; nobody watched or listened for this report.
- Other processors, more than 4, and ARM. The program needs AVX2; the install script checks it.
- Whether ffmpeg started by this program behaves the same in cases that were not tried, such as job control in a shell. By construction it is the same process with the same files.

## Blood

- **Programs built on Ubuntu 24.04 do not start on 22.04** (`GLIBC_ABI_DT_RELR not found`), because the linker packs relocations. `BLOOD_NO_RELR=1` avoids it. The switch is not in the guide; it was found in the names inside the compiler. `pack.sh` sets it and checks the result.
- `std.sys.Stat` has no owner of a file, so there is a call of `statx` here.
- A new file made with `Fs.open` gets the rights 0644 and one made with `Fs.write` 0600, whatever the mask of the process allows. ffmpeg gives 0666 less the mask, so the rights are set at the end.
- No wrong result of compiled code was seen.

## Material and terms

| What | Terms |
|---|---|
| Big Buck Bunny, "Sunflower" version, 1080p, 30 pictures a second | CC BY 3.0, Blender Foundation 2008, Janus Bager Kristensen 2013; [download.blender.org](https://download.blender.org/demo/movies/BBB/) |
| Sintel, 1080p, and its music `sintel-m+e-st.flac` | CC BY 3.0, Blender Foundation, [durian.blender.org/sharing](https://durian.blender.org/sharing/) |
| the small files and films (`dropin/tools/small_media.py`, `film_media.py`, `sub_media.py`) | generated with ffmpeg |
| the subtitles of *Sintel* and *Tears of Steel* (`libs/subs/tools/material.py`) | CC BY 3.0, Blender Foundation |
| the test files for WebVTT of web-platform-tests | 3-Clause BSD |
| ffmpeg 6.1.1 | the package of Ubuntu, run only |
| ffmpeg 8.1.4 | static build of [BtbN](https://github.com/BtbN/FFmpeg-Builds), GPL 3, run only |
| Ubuntu 22.04, 24.04 and Debian 12 | official container images |
| `actions/checkout` 4.2.2 | MIT |

The source of ffmpeg was not read. Its rules come from its manual, from `ffmpeg -h full`, and from what it writes.

## Repeating it

```
blood build dropin -o smear --release
blood test dropin --release
python3 dropin/tools/media.py small MEDIA/small
python3 dropin/tools/media.py everyday FILM.mp4 MUSIC.flac MEDIA/film
python3 dropin/tools/compare.py smear MEDIA/small dropin/tools/lists/copy.txt      # and the other lists; --ours for lists/ours.txt
python3 dropin/tools/media.py films MEDIA/films && cp MEDIA/small/* MEDIA/films     # for the lists of the second round
python3 dropin/tools/server.py MEDIA/films 8123 &                                     # for net.txt; an X server :77 with a still picture for screen.txt
python3 dropin/tools/compare.py smear MEDIA/films dropin/tools/lists/decoders.txt    # and raw, subtitles, net, screen, cut_kinds; --ours for all that can be done here
python3 dropin/tools/mixed.py smear MEDIA/films 500 1 --kinds
python3 dropin/tools/merge_media.py MEDIA/merge                                       # for merge.txt; needs libopus, libvpx-vp9 and libsvtav1
python3 dropin/tools/subs_check.py smear SUBTITLES MEDIA/films/h_8.mp4               # SUBTITLES as libs/subs/tools/material.py makes them
python3 dropin/tools/broken_film.py smear MEDIA/films/h_8.mp4 MEDIA/films/x_8.mkv
python3 dropin/tools/decoders_time.py smear FILMS OUT.json                           # --all for the numbers behind the rules
python3 dropin/tools/jobs_time.py smear MEDIA dropin/tools/lists/time_net.txt OUT.json
python3 dropin/tools/cuts.py smear MEDIA/small 600 2
python3 dropin/tools/edited.py smear MEDIA/edited 500 1
python3 dropin/tools/unusual.py smear MEDIA/unusual
python3 dropin/tools/broken.py smear
python3 dropin/tools/options.py smear MEDIA/small
python3 dropin/tools/threads.py smear MEDIA/small dropin/tools/lists/*.txt
python3 dropin/tools/everyday.py share|time smear MEDIA/film OUT.json
python3 dropin/tools/extra.py smear MEDIA/small LONG
python3 dropin/tools/signals.py smear MEDIA/film/film.mp4
python3 dropin/tools/finding.py smear
python3 dropin/tools/hurt.py smear MEDIA/small 700 2
python3 dropin/fuzz/fuzz.py smear MEDIA/small 3600 SEED LOG
dropin/pack/pack.sh FOLDER && sudo sh dropin/tools/install_test.sh FOLDER/smear-linux-x86_64.tar.gz MEDIA/small
```

The films for `decoders_time.py` are 20 s of Big Buck Bunny, encoded again by ffmpeg: x264 `veryfast -crf 21` with 10 bits, 4:2:2 and fields, x265 `fast -crf 24` with 8 and 10 bits, libvpx-vp9 at 3 Mbit/s, SVT-AV1 `-preset 9 -crf 34`. The film of an hour is that minute sixty times.

Needs ffmpeg, python3 with numpy and Pillow, and docker for the last line. Raw results are in `dropin/results/`.
