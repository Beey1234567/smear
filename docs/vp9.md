# VP9 decoder in Blood: `bbvp9`

## Usage

```
bbvp9 decode FILE [--frames N] [--threads N] -o OUT
```

`FILE` is WebM, Matroska, MP4, QuickTime or IVF. `OUT` gets the pictures one after the other as planar 4:2:0, in the order in which they are shown; `-` is the standard output. Samples of 10 and 12 bits take two bytes, the lower one first. `--threads` says how many threads decode; without it there is one more than processors. With 1 everything happens in one thread. The exit status is 0, 1 for a video that is refused or damaged or a file error, and 2 for wrong use.

- **When the size changes inside a stream**, each picture is written in its own size, as `vpxdec --rawvideo` does. ffmpeg scales them all to the first size instead.
- **A packet gives at most one picture**: if several in it are marked as shown (layers of different sizes), the last one counts, as in libvpx. ffmpeg gives all of them.
- An MP4 file's edit list is followed, as ffmpeg does.

**From other packages.** `vp9.Video.next` gives one picture after the other. The caller starts the threads, or none:

```blood
let crew = vp9.Crew.new()
let v = vp9.Video.new(move packets, vp9.Options { threads: 4 })     // packets from vp9.Packets.open
scope {
    // fork { crew.work(data) }, four times
    while v.next(crew, data)? is .Some(f) {
        // f.shape.width, f.shape.height, f.shape.depth, f.time, f.write(mut out)
        crew.give_back(move f)
    }
    crew.stop()
}
```

`libs/vp9/cli/main.blood` has it in full. `f.time` counts in `v.timescale()` units per second.

## Limitations

| Form | When |
|---|---|
| 4:2:2, 4:4:0, 4:4:4 and RGB (profiles 1 and 3) | at the picture that begins it |
| Pictures with more than 35,651,584 samples | at that picture |
| A stream that begins with a picture that needs others | at once |
| References of another number of bits, or all of an impossible size | at that picture |
| Matroska files that take bytes off the front of every packet | at once |
| Other video than VP9 | at once |
