"""Writes compose.blood: which letter and mark make one character (Unicode, canonical composition).
python3 compose.py > ../compose.blood    The data is that of Python's unicodedata, from the Unicode Character Database."""
import unicodedata as u

rows = []
for c in range(0xC0, 0x3000):
    d = u.decomposition(chr(c))
    if not d or d.startswith("<"):
        continue
    p = [int(x, 16) for x in d.split()]
    if len(p) == 2 and 0x300 <= p[1] <= 0x36F and u.normalize("NFC", chr(p[0]) + chr(p[1])) == chr(c):
        rows.append((p[0], p[1], c))
rows.sort()
print(f"/// Letters with marks, made by tools/compose.py from the Unicode Character Database {u.unidata_version}. Do not edit.")
print("namespace titles\n")
print("/// Letter, mark and the one character for both, in order of the first two.")
print(f"const COMPOSED: [(u32, u32, u32); {len(rows)}] = [")
for i in range(0, len(rows), 6):
    print("    " + " ".join("(%d, %d, %d)," % r for r in rows[i:i + 6]))
print("]\n")
print("""/// The character that stands for a letter and the mark after it, if there is one.
pub fn compose(letter: u32, mark: u32) -> Option<u32> {
    if mark < 0x300 || mark > 0x36F { return .None }
    let lo: u64 = 0
    let hi = COMPOSED.len()
    while lo < hi {
        let m = (lo + hi) / 2
        let (a, b, c) = COMPOSED[m]
        if a == letter && b == mark { return .Some(c) }
        if a < letter || a == letter && b < mark { lo = m + 1 } else { hi = m }
    }
    .None
}""")
