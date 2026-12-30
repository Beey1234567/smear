# More forms of H.264 for `bbh264`: interlaced, 10 bits, 4:2:2

## Usage

`bbh264 decode IN -o OUT` as before. Nothing has to be said about the form.

- With 8 bits the output is planar 4:2:0 or 4:2:2, like ffmpeg's `yuv420p` and `yuv422p`. When luma or chroma has more than 8 bits, every sample takes two bytes, the low one first, like `yuv420p10le` and `yuv422p10le`; each keeps its own depth.
- Interlaced pictures come out as whole frames with the lines of both fields in turn. Nothing is deinterlaced.
- A field whose partner never came leaves the other lines grey.
- `--keyframes` gives every frame that needs no others. A frame of fields counts when both fields stand alone, or when the first is an instant picture (IDR) and the second refers to it. ffmpeg's `-skip_frame nokey` leaves out intra pictures without a mark, so it can give fewer.

**From other packages**, `Options { threads, all_forms: true }` lets the new forms through. Then every `Frame` says what it is:

| Field | Meaning |
|---|---|
| `depth`, `chroma_depth` | bits of a sample of luma and of chroma, 8 to 10 |
| `tall` | whether chroma has as many rows as luma (4:2:2) |
| `lines` | `.TopFirst` or `.BottomFirst` when the stream gives the fields different times, else `.Whole`. Some progressive films are marked like this, too: the stream says only which field comes first, not whether anything moves between them. |

`write`, `write_piece` and `copy_rows` work for all forms. `see_rows` answers false for the new ones. Without `all_forms`, which is the default, such video is refused by name before the first picture, and a caller can rely on 8 bits in 4:2:0.

`h264.Still`, which decodes single key frames row by row, still reads only the old form.

## Limitations

This replaces the table in [h264.md](h264.md#limitations).

| Form | When |
|---|---|
| 4:4:4, lossless coding without a transform, more than 10 bits | at the parameter set |
| Flexible macroblock order, arbitrary slice order, data partitioning, switching slices (SP, SI) | where it occurs, which can be after some pictures |
| Levels above 5.2, pictures larger than its limit | at the parameter set |
| Grey video with an odd size | at the parameter set |
| A change of form, such as from frames to fields, without a new instant picture | where it occurs |
| All new forms, for callers that do not set `all_forms` | before the first picture |

4:4:4 did not fall out by itself: it codes chroma like luma, with contexts and tables of its own.

## Sources and terms

- Rec. ITU-T H.264 (08/2024), free of charge from https://www.itu.int/rec/T-REC-H.264-202408-S/en , © ITU. New tables in `libs/h264/tables.blood` (field scans, contexts of fields, chroma DC of 4:2:2) are made from its text by `libs/h264/tools/tables.py`.
