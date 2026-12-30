# Files and live streams over a network in Blood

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

## Limitations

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
