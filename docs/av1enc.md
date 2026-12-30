# AV1 encoder in Blood: `bbav1enc`

## Usage

```
blood build av1enc.cli.main -o bbav1enc --release --lto full
bbav1enc [--size WxH --fps N[/D]] [--quality Q] [--speed S] [--gop N] [--group N] [--threads N] [--colour C] [--full-range] [--recon FILE] IN -o OUT
```

`IN` is raw planar 4:2:0 video with 8 bits, plain (then `--size` and `--fps` are needed) or as Y4M; `-` is the standard input. `OUT` is an IVF file with the ending `.ivf`, plain units with `.obu`, otherwise an MP4 file; `-` is the standard output, as IVF. `--quality` goes from 1 (large, very good) to 255 and is 140 if nothing is said; `--speed` defaults to 2. Set it to 1 for a more thorough search. A key picture comes at each cut and at least every `--gop` pictures (240). `--threads` is twice the number of processors if nothing is said. `--recon` also writes the pictures as decoders will show them. The exit status is 0, 1 for input or options that are refused or a file error, and 2 for wrong use.

`--lto full` requires `ld.lld` from the `lld` package.

A file is written as `OUT.part` and gets its name when it is complete. A run that is stopped by Ctrl-C, SIGTERM or SIGHUP removes it and ends with 128 plus the number of the signal; a file that was there before stays. When the input ends in the middle of a picture, what came before it is kept. Pipes and devices are written to as they are. `libs/av1enc/tools/stop.py` checks 17 such cases.

There is no sound: `IN` has none. There is no target for the size of a file; `--quality` is the only control.

**From other packages.** `av1enc.Encoder` takes pictures with `push` and gives finished units with `pull`; the caller starts the threads, or none. `libs/av1enc/stream.blood` begins with an example and `libs/av1enc/cli/main.blood` has it in full.

## Limitations

| Input | Message |
|---|---|
| 10 bits, 4:2:2, 4:4:4, grey, interlaced Y4M | "the pictures are not 4:2:0 with 8 bits" or "the pictures are interlaced", before anything is encoded |
| Odd width or height, less than 16 x 16, more than 4096 wide, 8192 high or about 4096 x 2304 samples | with the size |
| More than 1,000 pictures per second, or a rate with 0 | with the rate |
| Options out of range, more than 64 threads | with the range |
| A last picture that is not complete | after all before it are encoded and the file is ended properly |
