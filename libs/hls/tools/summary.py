"""Sorts the rows of check_make.py: summary.py ROWS.jsonl...

A row is "same" if nothing differs from ffmpeg's files, and "as the source" if something does, but all packets,
times and keyframe flags are those of the input file, and the segments start at keyframes where they should."""
import collections
import json
import sys

for name in sys.argv[1:]:
    kinds, rest = collections.Counter(), []
    for line in open(name, encoding="utf8"):
        row = json.loads(line)
        notes = row["notes"]
        source = [n for n in row.get("source", ["?"]) if "decodes differently" not in n and "content" not in n]
        own = [n for n in notes if n.startswith(("segment", "a segment", "script")) or n.startswith("decoder") and "same with" not in n]
        if not notes:
            kind = "same"
        elif notes[0].startswith("refused"):
            kind = "refused"
        elif not source and not own:
            kind = "as the source"
        else:
            kind = "other"
            rest.append((row["file"], row["form"], notes, row.get("source")))
        kinds[kind] += 1
    print(name, dict(kinds))
    for r in rest:
        print("  ", r[0], r[1], "; ".join(r[2])[:260], "| SOURCE", "; ".join(r[3] or [])[:200])
