# Files and live streams over a network in Blood

`libs/net/` reads files over HTTP and HTTPS, records and writes live HLS, and sends and receives RTMP and MPEG-TS over UDP,
in Blood v0.0.25. TLS is the system's OpenSSL 3. Its tool is `bbnet`.

1. One minute out of a 2 GB film over HTTP with 20 ms delay takes `bbnet` 0.60 s and 39 MB. The best ffmpeg command needs 0.73 s, the most frugal one 49 MB.
2. On three other stretches, one of them over HTTPS, it needs 0.72 to 0.75 of ffmpeg's best time, and fewer bytes each time.
3. On a line of 200 Mbit/s the line sets the pace: 1.94 s against 2.01 s.
4. Live HLS from ffmpeg, nginx-rtmp and MediaMTX, 30 minutes each at the same time: all 45,000 pictures and 84,375 sound frames, each once and at the right time.
5. RTMP to and from ffmpeg, nginx-rtmp and MediaMTX, and MPEG-TS over UDP, 33 minutes each: no frame lost, sound within 0.4 ms of the picture.
6. 133 kinds of broken or hostile connections each end with the right result or a message, none with a crash or a hang. A server that spoils one answer in eight costs no part of a live stream.
7. One hour of hostile input, 13.9 million cases in memory and 46,323 processes: no crash, no hang, at most 156 MB.
8. 245 jobs give the same bytes with 1, 2 and 4 threads, over HTTP, over HTTPS and from the local file.
9. Not supported: SRT, RTSP, WebRTC, encrypted HLS, HEVC in RTMP, HTTP/2 and proxies. Only H.264 and AAC can be sent.
10. No fault in Blood itself was found. Its own TLS exists, but its authors call it unaudited and not for production, so it is not used.

## Results

The limits were set before the work.

| Check | Limit | Result | |
|---|---|---|---|
| One stretch out of a 2 GB film over HTTP, 20 ms | at most the time and the bytes of the best ffmpeg command | 0.81 × the time, 0.80 × the bytes; other stretches 0.72 to 0.75 × and 0.50 to 0.94 × | met |
| HLS live for 30 minutes, 3 senders | no part lost or doubled, times right | 4 set-ups of 3 senders: 900 parts each, every picture and sound frame once, times right | met |
| RTMP to and from ffmpeg and one other server, 30 minutes | no lost frame, sound within 1 AAC frame | 5 ways with ffmpeg, nginx-rtmp and MediaMTX, 33 minutes: none lost, sound within 0.4 ms | met |
| No part lost that ffmpeg gets, from a server that spoils 12 % of its answers | none | 0 of 480 parts lost; the best ffmpeg command loses 108 | met |
| 20 kinds of broken connection | a result or a message each, no hang | 62 kinds for files, 71 for live streams, 31 of them with both kinds of parts and for `.ts` and `.mp4` | met |
| 1, 2 and 4 threads | equal | 245 jobs in 7 ways each: equal | met |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | 13.9 million cases and 46,323 processes: no crash; at most 3.3 s; 12 MB in memory, 156 MB as a process | met |

### One stretch out of a large film

Medians of ten runs after one to warm up. The programs take turns, and the one that starts changes. The server is
nginx in a network name space of the same machine, with 20 ms of delay on its way out (`tc netem`), so a question and
its answer take 20 ms. The film is in the page cache and the output goes to memory. Bytes are counted at the network
interface, headers included, so data that a program asked for and threw away counts too. The machine has 4 cores and
8 GB, Ubuntu 24.04, ffmpeg 6.1.1.

Film A has 57 minutes at 4.9 Mbit/s with its headers (2 MB) in front, film B 13 minutes at 21 Mbit/s with its headers
at the end. Both have 2.08 GB, H.264 1080p and AAC, and were generated.

**Film A, 60 s from 1801.3 s**

| Program | Median s | Range s | MB over the wire | Processor s | Memory MB |
|---|---|---|---|---|---|
| **bbnet** | 0.60 | 0.55 to 0.69 | 39.3 | 0.14 | 29 |
| ffmpeg | 0.89 | 0.76 to 1.99 | 48.9 | 0.35 | 70 |
| ffmpeg, small probe | 0.88 | 0.85 to 0.94 | 50.4 | 0.33 | 69 |
| ffmpeg, large socket buffer | 0.73 | 0.71 to 0.79 | 55.3 | 0.34 | 70 |
| ffmpeg, all of these | 0.87 | 0.79 to 0.99 | 53.1 | 0.33 | 69 |

**Film B, 30 s from 401.3 s**

| Program | Median s | Range s | MB over the wire | Processor s | Memory MB |
|---|---|---|---|---|---|
| **bbnet** | 0.76 | 0.64 to 1.63 | 84.7 | 0.31 | 53 |
| ffmpeg | 1.23 | 1.19 to 1.28 | 91.0 | 0.32 | 68 |
| ffmpeg, small probe | 1.04 | 1.00 to 1.08 | 90.0 | 0.31 | 63 |
| ffmpeg, large socket buffer | 1.11 | 1.05 to 2.24 | 93.8 | 0.35 | 68 |
| ffmpeg, all of these | 1.08 | 1.02 to 1.39 | 91.3 | 0.30 | 63 |

**Film A, 10 s from 3001.9 s**

| Program | Median s | Range s | MB over the wire | Processor s | Memory MB |
|---|---|---|---|---|---|
| **bbnet** | 0.40 | 0.36 to 0.44 | 9.0 | 0.07 | 20 |
| ffmpeg | 0.67 | 0.58 to 0.76 | 21.8 | 0.20 | 69 |
| ffmpeg, small probe | 0.75 | 0.65 to 0.94 | 18.1 | 0.19 | 69 |
| ffmpeg, large socket buffer | 0.53 | 0.52 to 1.26 | 22.5 | 0.18 | 69 |

**Film A, 60 s from 2503.7 s, over HTTPS (both check the certificate)**

| Program | Median s | Range s | MB over the wire | Processor s | Memory MB |
|---|---|---|---|---|---|
| **bbnet** | 0.69 | 0.52 to 1.07 | 39.8 | 0.14 | 30 |
| ffmpeg | 1.04 | 0.91 to 1.26 | 49.2 | 0.36 | 71 |
| ffmpeg, small probe | 0.96 | 0.93 to 1.50 | 51.6 | 0.37 | 70 |

**Film A, 60 s from 1801.3 s, line of 200 Mbit/s, five runs**

| Program | Median s | Range s | MB over the wire | Processor s | Memory MB |
|---|---|---|---|---|---|
| **bbnet** | 1.94 | 1.93 to 1.95 | 39.4 | 0.24 | 29 |
| ffmpeg, small probe | 2.06 | 2.01 to 2.69 | 45.4 | 0.46 | 69 |
| ffmpeg, large socket buffer | 2.01 | 2.00 to 2.07 | 45.0 | 0.46 | 70 |
| ffmpeg, all of these | 2.19 | 2.04 to 2.59 | 45.3 | 0.46 | 69 |

The ffmpeg commands are `-ss START -t LENGTH -i URL -c copy OUT.mp4` with these additions: "small probe" is
`-probesize 32 -analyzeduration 0`, "large socket buffer" is `-recv_buffer_size 4194304`, "all of these" is a small
probe with `-short_seek_size 1048576 -multiple_requests 1`. Tried and slower: `-multiple_requests 1` alone. With `-ss`
behind `-i` ffmpeg loads everything in front of the stretch: 1,150 MB and 12 s.

The outputs differ a little. Both start at the key frame before the wanted time. `bbnet` takes whole packets up to the
end that was asked for, ffmpeg counts the length for each track. So one has up to two pictures or 27 sound frames more
than the other. `bbnet cut` writes the same bytes as `bbmp4 cut` with the local file.

Why it takes less: `bbnet` reads the headers, knows from them which bytes it needs, and asks for exactly those. ffmpeg
asks for everything from a place on and closes the connection when it has enough; what was on its way is lost.

**What did not work.** The first version always used four connections. On film A it was slower than ffmpeg (0.94 s
against 0.72 s, single runs up to 2.4 s), while one connection took 0.59 s. A new connection starts slowly, and one of
several that start together often stayed slow for a second. Now each connection must have at least 24 MiB to load. This
number was chosen on two of the stretches above (A from 1801 s, B from 401 s); the other two were measured afterwards.

### Live HLS

Four senders give out the same generated film of 33 minutes in real time: ffmpeg's HLS writer behind nginx, the HLS
writer of nginx-rtmp, MediaMTX with transport streams, and MediaMTX as it is set up by default, with MP4 parts and the
sound in a playlist of its own. `bbnet follow` and ffmpeg record all of them at the same time for 30 minutes.
`check_live.py` then decodes every picture of the recording and takes out every sound frame. Both must be one stretch
of the source without a gap and without anything twice, and all times must be those of the source plus one number.

| Sender | Recorded by | Pictures | Sound frames | One stretch, times as in the source | Sound against picture |
|---|---|---|---|---|---|
| ffmpeg | **bbnet** | 45,000 | 84,375 | right | +0.00 ms |
| ffmpeg | **bbnet**, `.ts` | 45,000 | 84,375 | right | +0.00 ms |
| ffmpeg | ffmpeg | 45,000 | 84,375 | right | +0.00 ms |
| nginx-rtmp | **bbnet** | 45,000 | 84,375 | right | +0.33 ms |
| nginx-rtmp | **bbnet**, `.ts` | 45,000 | 84,375 | right | +0.33 ms |
| nginx-rtmp | ffmpeg | 44,998 | 84,375 | right | +1.00 ms |
| MediaMTX, transport streams | **bbnet** | 45,000 | 84,375 | right | -0.33 ms |
| MediaMTX, transport streams | **bbnet**, `.ts` | 45,000 | 84,375 | right | -0.33 ms |
| MediaMTX, transport streams | ffmpeg | 45,000 | 84,375 | right | -1.00 ms |
| MediaMTX, default | **bbnet** | 45,000 | 84,375 | right | +0.33 ms |
| MediaMTX, default | ffmpeg | 45,000 | 84,375 | right | +0.33 ms |

The recording of nginx-rtmp by ffmpeg lacks two pictures at its end, probably because `-t` counts from the first packet, which is sound there.
All recordings by `bbnet` have 900 parts, none lost.

The table is from the first version. The run was repeated for 30 minutes after `follow` and `hls` had been repaired (see below),
with the same result for all seven recordings: `results/live_30_minutes_repaired.txt`.

Shorter runs before that: 15 finished playlists with byte ranges, breaks, MP4 and transport streams, over HTTP, give
the same bytes as `bbhls mp4` with the local files.

The other way, `bbnet live` cuts a growing transport stream into parts of 2 s with a sliding window. `bbnet follow` and ffmpeg followed this playlist for 32 minutes: 47,850
pictures and 89,726 sound frames in each recording, one stretch, times right. They began 66 s late, because a web server
of an earlier run had to be stopped first.

### A server that spoils answers

`compare_lossy.py` puts a server between an ffmpeg sender (transport streams, parts of 2 s, a list of 6, old parts deleted)
and the programs. It spoils a share of all answers, playlists too: a 503, half of the content, or nothing at all while the
connection stays open. What happens depends only on the run, the file and how often a program asked for it, so all
meet the same. A part counts as lost if one of its pictures is not in the recording.

| Program | Parts lost | Runs that hung | Times off by at most |
|---|---|---|---|
| **12 % spoiled, 8 runs of 60 parts** | | | |
| **bbnet** | 0 | 0 | 0 ms |
| bbnet as first delivered | 88 | 0 | hours |
| ffmpeg | 426 | 8 | 21 ms |
| ffmpeg, retries, 1 s patience | 117 | 0 | 21 ms |
| ffmpeg, retries, 2 s patience | 113 | 0 | 21 ms |
| ffmpeg, retries, 4 s patience | 108 | 0 | 21 ms |
| **25 % spoiled, 8 runs of 60 parts** | | | |
| **bbnet** | 1 | 0 | 0 ms |
| ffmpeg | 441 | 8 | 64 ms |
| ffmpeg, retries, 1 s patience | 315 | 0 | 64 ms |
| ffmpeg, retries, 2 s patience | 313 | 0 | 64 ms |
| ffmpeg, retries, 4 s patience | 294 | 0 | 64 ms |
| **5 % spoiled, every part 2.5 s late, 4 runs of 30 parts** | | | |
| **bbnet** | 0 | 0 | 0 ms |
| ffmpeg | 48 | 1 | 64 ms |
| ffmpeg, retries, 1 s patience | 120 | 0 | 0 ms |
| ffmpeg, retries, 2 s patience | 120 | 0 | 0 ms |
| ffmpeg, retries, 4 s patience | 26 | 0 | 64 ms |

"retries, N s patience" is `-seg_max_retry 5 -rw_timeout N000000`. Without a patience ffmpeg hung in every run at 12 and 25 %. All ffmpeg commands have `-live_start_index 0` and write fragments, so that the file can be read after a hang. No
part that any ffmpeg command got is missing in a recording of `bbnet`, in any of these 20 runs. The one
part that is lost at 25 % had left the playlist before it was loaded; no ffmpeg command has it either.

**The first version was worse than this report said.** It waited 15 s for a silent answer, while a part of this stream is gone after
about 12 s, and lost more parts than ffmpeg with 4 s of patience in five of the eight runs at 12 %. And where a part was lost, an
MP4 made from transport streams had wrong picture times: the length of the gap became the distance between all later
pictures. The fault was in `libs/hls/clock.blood`, `bbhls mp4` had it too, and it is repaired there with tests. The checks of
that time counted frames and looked at times only where nothing was lost. Now `check_broken_live.py` compares the time of
every picture and sound frame in every case; run with the first version it reports eight cases. Fragments and `.ts` were never affected.

### RTMP and UDP

The same film goes from start to end over each way, at the same time and in real time. The check is the same.

| Way | Pictures | Sound frames | One stretch, times as in the source | Sound against picture |
|---|---|---|---|---|
| ffmpeg → `bbnet receive`, RTMP | 49,500 from 0 | 92,814 from 0 | right | +0.33 ms |
| ffmpeg → nginx-rtmp → `bbnet receive`, RTMP | 49,450 from 50 | 92,786 from 28 | right | +0.00 ms |
| `bbnet send` → ffmpeg, RTMP | 49,500 from 0 | 92,814 from 0 | right | +0.33 ms |
| `bbnet send` → MediaMTX → ffmpeg, RTMP | 49,400 from 100 | 92,668 from 146 | right | -0.33 ms |
| `bbnet send` → nginx-rtmp → ffmpeg, RTMP | 49,400 from 100 | 92,668 from 146 | right | -0.33 ms |
| ffmpeg → `bbnet receive`, UDP | 49,500 from 0 | 92,814 from 0 | right | +0.00 ms |
| `bbnet send` → ffmpeg, UDP | 49,500 from 0 | 92,814 from 0 | right | +0.33 ms |

The film has 49,500 pictures and 92,814 sound frames.

Readers of MediaMTX and nginx-rtmp can only come when a stream is there, and nginx-rtmp passes a stream on only from
the next key frame, so these recordings begin later; what counts is that nothing is missing after that.
Also tried for 20 s: sending with TLS (`rtmps`) to MediaMTX, whose certificate must be valid.

RTMP counts in milliseconds, so times are rounded there by up to 0.5 ms.

### Broken connections

`check_broken.py` and `check_broken_live.py` start servers and senders that do one thing wrong each. For these runs the
longest silence was set to 1 or 2 s; it is 15 s by default. Every message is in `results/broken.json` and
`results/broken_live.json`. A choice:

| What happens | What `bbnet` does |
|---|---|
| The connection breaks inside the file, again and again | goes on behind the last byte with a new connection; the result is right |
| It always breaks at the same byte | a message after 5 tries |
| The server is silent, or sends 100 bytes a second | a message after 5 tries, here after 14 s; with the default of 15 s after about 80 s |
| Lengths that are wrong, doubled, negative or too large | a message at once |
| No ranges, file up to 64 MiB | loads all of it; the result is right |
| No ranges, larger file | a message that names `bbnet get`, which loads whole files |
| Another part than asked for, or a file that changes or gets shorter | a message at once |
| Redirects in a circle, to `file:`, or from https to http | a message at once |
| A redirect to another server | the password does not go there |
| Certificate wrong, expired, from a stranger, for another name | a message at once; there is no switch to turn the check off |
| TLS ends without its end mark | counts as broken |
| Answers 503 | tries again up to 4 times, with longer and longer pauses |
| Playlist: a part is missing, no part, endless, or marked as a gap | recorded without it, with a warning and a count; the gap in the times stays, and what follows is at its right time |
| Playlist or part: the server says nothing, the connection stays open | asked for again after one part length, at least 2 s |
| Playlist: parts are gone before they were loaded | the same |
| Playlist names `file:///etc/passwd` | never opened; counts as a lost part |
| Playlist fails for a while, or an old copy comes | nothing is lost or doubled |
| The sender starts anew with other numbers | goes on, with a break in the times and a note |
| The sender stops without an end mark | ends after three part lengths and 30 s, keeps the recording, says so |
| RTMP sender breaks off, is silent, or stops inside a message | the recording is kept, with a warning |
| RTMP sender with a wrong key, garbage or endless messages | turned away; `bbnet` goes on waiting for the right one |
| RTMP clock jumps, goes back or wraps around | every frame is kept; times go on without a hole |
| UDP datagrams lost, doubled, out of order, from somebody else | counted and said; a second sender is left out |
| UDP with flipped bits | can be refused as "encrypted", when the bits that say so are hit; the stream as it came is kept |

### Hostile input

`fuzz` has a network in memory with a clock of its own, so silence costs no time. Whole commands run against it: `cut`,
`get`, `follow` to TS and MP4, `receive`, `send`, `live`, and UDP both ways. Servers, senders, playlists, streams and films are
damaged in up to six places, answers get wrong lengths and headers, and sockets take and give odd amounts. A case
depends only on its number. One of the three programs was built with AddressSanitizer. A fourth worker starts the real
`bbnet` against servers that damage what they say.

| One hour | Cases | Ended well | Longest | Most memory |
|---|---|---|---|---|
| In memory, two programs | 13,271,000 | 69 % | 3.28 s | 12 MB |
| In memory with AddressSanitizer | 634,000 | 69 % | 3.29 s | 488 MB, most of it the sanitizer's |
| Processes, eight at a time | 46,323 | 53 % | 15.1 s of waiting, 0.27 s of processor time | 156 MB |

The longest wait of a process comes from `--wait 1` and five tries for each of several questions. Four cases in memory
took more than 1 s. Three of them, in three programs at the same moment, take under 10 ms when they are repeated: the
whole machine stood still. The fourth takes 1.5 s: a damaged film with many long pauses, whose waiting is simulated in
steps of 0.1 s.

What earlier short runs and reading the code had found, all fixed before this hour:

| Input | Before | Now |
|---|---|---|
| A film whose damaged times ask for a wait of days | `send` waited | refused: pauses are at most 10 minutes |
| A clock that jumps in every packet | a file and a new playlist for each | at most 1,000 jumps |
| A playlist of 20,000 parts whose server is silent | up to 75 s for each | ends after 10 in a row |
| A film in hundreds of thousands of fragments | one question for each | refused after 10,000 |
| More than 256 initialization segments | the whole recording was thrown away | it ends there and is kept |

**What ran with which build.** The hour and the RTMP and UDP runs of 33 minutes used the program at commit "limits for clocks that jump
all the time". After it one thing changed: a sliding playlist with a break always has `#EXT-X-DISCONTINUITY-SEQUENCE`. With
that last build the checks of broken connections, the thread check, the tests, 700,000 cases in memory and the times
for two stretches were repeated (`results/again_*.txt`: 0.86 × and 0.65 × the time of ffmpeg's best).

After the repairs in `follow` and `hls` these were repeated: live HLS for 30 minutes, RTMP both ways and UDP for 150 s, all checks of
broken connections, the tests, and 100 s of hostile input (294,000 cases for `net`, 303,000 for `hls`). The hour was not.

## What Blood offers, and what is used

| | In Blood 0.0.25 | Used |
|---|---|---|
| Sockets, UDP, multicast, polling, name lookup | `std.sys.Net`, `Poll`, `Dns` | yes |
| Size of a socket's buffer | no call | `setsockopt` through the C interface, for UDP only |
| Addresses (URL) | `std.url` | yes |
| HTTP | package `http`, HTTP/1.1 and 2 | no: this work needs ranges, retries inside a file and its own limits; `libs/net/http.blood` has 350 lines |
| TLS | packages `tls`, `tls.io`: TLS 1.3 in Blood | no: "early pre-alpha and unaudited ... Don't use them in production" (`blood guide packages`) |
| SHA, AES and so on | `std.crypto` | nothing of our own and nothing of Blood's; only OpenSSL |

OpenSSL gets no socket. It reads and writes memory, so all waiting and every limit is in one place (`libs/net/wire.blood`), and
a closed connection cannot kill the program with a signal. TLS 1.2 is the oldest version. The chain, the dates and the
name or address are checked by OpenSSL. `--ca FILE` trusts the authorities in a file instead of those of the system.

## How it works

**Files.** `net.Far` is a layer over `std.sys.Fs`. A command opens an address with `Web.name` and gets a name; under this
name every package reads the file through `Fs.open` and `Fs.read_at` as if it were local. `mp4` and `thumbs` run this
way without any change. A path that looks like an address but was not given out goes to the file system as before, so
no file can make the program load another one. `Web.expect` announces what will be read next; helpers load it in blocks,
of which at most as many as there are connections, and one more, are in memory.

**`follow`** looks at the playlist about once for each part length, and after half of that if nothing was new. New parts are
loaded side by side and written one behind the other to `OUT.part` or `OUT.live`. At the end `hls` or `mp4` makes the
MP4 file from it. If the program is killed, that file stays and can be used. It starts with the third part from the
end, as RFC 8216 asks (6.3.3), or with `--all` at the oldest.

The patience with a live server follows the stream. The first try waits for one part length, at least 2 s, or twice as long as
the last part took; every second try waits twice as long as those before. All tries for a part end after two thirds of what the playlist shows, because
others wait behind it. `--wait` is the upper limit. Lost parts are told to `hls`, so that a gap of any length stays a gap.

**`live`** takes over transport packets as they are and starts a new part at the first key frame after the wanted
length. Only the tables are repeated, with running numbers of their own. The playlist appears in one go. Files that
have left it stay for as many parts as it shows and two more. A second run goes on with the numbers of the first and
marks the break.

**RTMP** follows Adobe's specification 1.0 with the simple opening. What comes is turned into a transport stream, so
`receive` can write `.ts`, `.mp4` or a live playlist. The key never appears in a message.

**UDP.** One thread receives and one writes, with up to 64 MiB between them. Linux keeps 208 KB for a socket by
default, which is only about 90 datagrams; `bbnet` asks for 8 MiB and gets at most `net.core.rmem_max`. Before that, a
stream of 21 Mbit/s lost datagrams at key pictures, and ffmpeg lost none.

## Limits

| | |
|---|---|
| Time to connect; silence | 10 s; 15 s (`--wait`); less for live streams, see `follow` |
| Slowest body | 4 KB in the time of the silence |
| Tries without progress | 5, with pauses of 0.25 s, doubled each time |
| Redirects; headers | 5; 64 KB in 200 lines |
| File from a server without ranges; other files | 64 MiB in memory; `get` at most 100 GB (`--most`) |
| Small reads in one file | 10,000: a film in very many fragments has to be loaded whole |
| Playlist | 4 MiB, 20,000 parts, 256 initialization segments of 1 MiB |
| Part of a live stream | 128 MiB; as many at once as threads |
| Parts in a row that cannot be loaded | 10 |
| Recording | 100 GB (`--most`) |
| RTMP | 64 streams of pieces, 32 MiB of open messages, 100 commands before sending, values 8 deep |
| Pause in a film that is sent | 10 minutes |
| Jumps of the clock in a live playlist | 1,000 |

A server outside of the local network cannot lead to an address inside of it, by a redirect or in a playlist. Names are
looked up by the system, whose limits of time are those of `/etc/resolv.conf`. Addresses in messages have no password
and no query. But what stands on a command line can be seen by other users of the machine.

## Not supported, and what it would need

- **SRT:** the library libsrt (MPL 2.0) through the C interface, or the protocol from its expired Internet draft
  (draft-sharabayko-srt) with AES from OpenSSL; in both cases a buffer that waits for late packets.
- **RTSP:** RFC 2326 or 7826, RTP and RTCP (RFC 3550), the packing of H.264 (RFC 6184) and AAC (RFC 3640), passwords by
  digest with hashes from OpenSSL, and a buffer that puts packets in order.
- **WebRTC:** ICE (RFC 8445), DTLS from OpenSSL, SRTP (libsrtp, BSD licence), SDP, and a signalling server. Opus sound is
  the rule there, and RTMP or HLS sources with AAC would need encoding.
- Encrypted HLS (AES-128, SAMPLE-AES), HLS with variables, subtitles, LL-HLS parts (whole parts are loaded instead).
- A live stream with MP4 parts cannot be written as `.ts`, and `live` reads transport streams only.
- HTTP/2, HTTP/3, proxies, cookies, compressed answers. Several connections to an RTMP address, `rtmps` for receiving,
  watching (`play`), Adobe's encrypted opening, enhanced RTMP with HEVC or AV1.
- After a break an RTMP stream that is being sent is not taken up again; the message says how much was sent.
- Other systems than Linux were not tried.

- A hole of more than 10 s in a stream over UDP or RTMP cannot be told from a clock that was set anew, and is cut out of an MP4 file, for
  picture and sound alike.

## Not known

- How it behaves on real lines over long distances, with real packet loss. All servers ran on the same machine.
- Senders other than ffmpeg, nginx-rtmp and MediaMTX: no camera, no OBS, no commercial service was tried.
- Runs longer than 33 minutes. The clock of 33 bits is tested only in small streams.
- UDP faster than about 21 Mbit/s, and multicast between machines. Inside one machine a group was joined, and all bytes came.
- Whether the four connections help on lines that limit each connection.

## Faults found in Blood

None. Three limits shaped the code: a layer with parameters can be provided only in `main` or a test; a layer that is
shared by threads cannot hold a signal watcher; and a second thread cannot change a value of the first, so the UDP
receiver opens its socket itself.

## Commands

```
bbnet probe URL [--packets]                  the headers of an MP4 file on a server, as JSON
bbnet cut URL --from S --to S -o OUT.mp4     one stretch of it, without loading the rest
bbnet thumbs URL [options] -o DIR/%03d.png   pictures from its key frames; the options are those of bbthumbs
bbnet get URL -o FILE [--most MB]            the whole file (default: at most 100000 MB)
bbnet follow URL.m3u8 -o OUT.ts|OUT.mp4      records a live stream (HLS) until it ends or Ctrl-C is pressed
      [--for S] [--all] [--most MB] [--bits N]
                                             only S seconds; from the oldest part on that is there; the best
                                             version with at most N bits a second
bbnet live IN.ts|- -o DIR/NAME.m3u8          writes a live playlist from a transport stream that is still
      [--seconds S] [--keep N]               growing, or from standard input: parts of S seconds (4), the
                                             last N of them in the playlist (6; 0 keeps all)
bbnet send FILE rtmp://HOST/APP/KEY          sends H.264 and AAC from an MP4 file at its own pace; rtmps too
bbnet send FILE udp://HOST:PORT              sends a transport stream or an MP4 file in datagrams
bbnet receive rtmp://0.0.0.0/APP/KEY -o OUT  waits for a sender and records it to OUT.ts, OUT.mp4 or a live
bbnet receive udp://0.0.0.0:PORT -o OUT      playlist OUT.m3u8, with --seconds and --keep as above
      [--for S] [--first S] [--most MB]      only S seconds; wait S seconds for the sender (300)

URL starts with http:// or https://. For all commands:
  --ca FILE       certificate authorities to trust instead of those of the system
  --threads N     connections at the same time (default: the number of processors, at most 8)
  --wait S        the longest silence of a server in seconds (default 15)
```

All results above come from these commands, run from the top directory. `lab.sh` needs `sudo` for the name space.

```
blood build libs/net/cli --release -o bbnet
blood test libs/net --release
libs/net/tools/lab.sh up FILMS work 20
BBNET=./bbnet CA=work/ca.pem python3 -I libs/net/tools/bench_range.py OUT.json 10 "20 ms" http://media.test:8080/filmA.mp4 1801.3 1861.3 bbnet ffmpeg "ffmpeg, small probe" "ffmpeg, large socket buffer" "ffmpeg, all of these"
python3 -I libs/net/tools/same.py ./bbnet ./bbmp4 ./bbthumbs work/ca.pem same.json http://10.77.0.1:8080 https://media.test:8443 FILMS FILE...
libs/net/tools/senders.sh up src33.mp4 live MEDIAMTX_DIR
libs/net/tools/live_run.sh ./bbnet hls_out 1800
libs/net/tools/rtmp_run.sh ./bbnet src33.mp4 rtmp_out
python3 -I libs/net/tools/check_live.py src33.mp4 hls_out/*.mp4 rtmp_out/*.mp4
python3 -I libs/net/tools/check_broken.py ./bbnet s20.mp4 work broken.json
python3 -I libs/net/tools/check_broken_live.py ./bbnet s20.mp4 broken_live.json
BEFORE=OTHER_BBNET python3 -I libs/net/tools/compare_lossy.py ./bbnet lossy.json 8 0.12 120
python3 -I libs/net/tools/compare_lossy.py ./bbnet lossy.json 4 0.05 60 2 2.5
python3 -I libs/net/tools/make_seeds.py seeds
blood build net.fuzz.main --release -o netfuzz
blood build net.fuzz.main --release --asan -o netfuzz.asan
libs/net/tools/fuzz_hour.sh ./bbnet ./netfuzz ./netfuzz.asan seeds hour
```

The films were generated, so that nothing had to be downloaded:

```
ffmpeg -f lavfi -i "testsrc2=s=1920x1080:r=25,noise=alls=12:allf=t" -f lavfi -i "sine=440:r=48000,aformat=channel_layouts=stereo" -t 60 -c:v libx264 -preset veryfast -b:v 4700k -maxrate 6000k -bufsize 9000k -g 50 -bf 2 -pix_fmt yuv420p -c:a aac -b:a 128k a60.mp4
ffmpeg -stream_loop 56 -i a60.mp4 -c copy -movflags +faststart filmA.mp4
ffmpeg -f lavfi -i "mandelbrot=s=1920x1080:r=50,noise=alls=20:allf=t" -f lavfi -i "anoisesrc=r=44100:a=0.2,aformat=channel_layouts=stereo" -t 30 -c:v libx264 -preset ultrafast -b:v 20M -maxrate 24M -bufsize 30M -g 100 -pix_fmt yuv420p -c:a aac -b:a 160k b30.mp4
ffmpeg -stream_loop 25 -i b30.mp4 -c copy filmB.mp4
ffmpeg -f lavfi -i "testsrc2=s=640x360:r=25" -f lavfi -i "anoisesrc=r=48000:a=0.1:seed=5,aformat=channel_layouts=stereo" -t 1980 -c:v libx264 -preset ultrafast -b:v 700k -maxrate 900k -bufsize 1M -g 50 -bf 0 -pix_fmt yuv420p -c:a aac -b:a 96k src33.mp4
ffmpeg -i src33.mp4 -t 20 -c copy s20.mp4
```

The small files for `same.py` are the 48 of `libs/mp4/tools/make_samples.sh` and `s20.mp4`.

## Sources and terms

Written from RFC 9110 and 9112 (HTTP), 3986 (addresses), 6890 (special addresses), 8216 (HLS) and its draft successor,
2250 and 3550 (RTP), ITU-T H.222.0, Adobe's RTMP specification 1.0, "AMF 0" and "Video File Format Specification"
10.1, and the manual pages of OpenSSL 3. The code was written from knowledge of them, and the agreement
with ffmpeg, nginx, nginx-rtmp and MediaMTX is the proof. Afterwards only sections 6.2.2 and 6.3.3 of RFC 8216 were read
again, which led to one correction (`#EXT-X-DISCONTINUITY-SEQUENCE`). The other section numbers in the code come from
memory. No source of FFmpeg, nginx-rtmp or MediaMTX was read.

| Used for the tests | Version | Terms |
|---|---|---|
| nginx | 1.24.0, Ubuntu | BSD, two clauses |
| nginx-rtmp-module | 1.2.2, Ubuntu | BSD, two clauses |
| MediaMTX | 1.23.0, from its GitHub releases, checksum compared | MIT |
| ffmpeg | 6.1.1, Ubuntu | GPL build; only run |
| OpenSSL (also linked by `bbnet`) | 3.0.13, Ubuntu | Apache 2.0 |
