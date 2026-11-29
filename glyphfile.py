"""Reads and writes Anomancer's glyph text format.

A glyph is a header line, then its rows of pixels, top to bottom, '#' lit and
'.' unlit, ended by a blank line:

    glyph U+00C1 Á  advance=7 top=10 family=serif  = A + acute
    ....##
    ...##.
    ......
    ...##.
    (and so on)

`top` is the height of the first row's top edge above the baseline, in pixels:
a glyph whose last row sits on the baseline has top = its number of rows.
`advance` is in pixels. `family` is serif, sans or both (both families draw
it). Text after the fields is a note. Lines starting with '#' between glyphs
are comments.
"""
import re
from dataclasses import dataclass, field

HEADER = re.compile(r"glyph U\+([0-9A-F]{4,6}) ?(\S*)  advance=(\d+) top=(-?\d+) family=(serif|sans|both)(?:  (.*))?$")


@dataclass
class Glyph:
    char: str
    rows: list
    advance: int
    top: int
    family: str = "both"
    note: str = ""
    source: str = field(default="", compare=False)

    def pixels(self):
        """(x, y) of each lit pixel: x in pixels from the origin, y the height of
        the pixel's bottom edge above the baseline."""
        return [(x, self.top - 1 - i) for i, r in enumerate(self.rows) for x, c in enumerate(r) if c == "#"]


def read_glyphs(path, source=""):
    glyphs, lines = [], open(path, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("glyph "):
            m = HEADER.match(line)
            assert m, f"{path}:{i + 1}: bad glyph line {line!r}"
            rows = []
            i += 1
            while i < len(lines) and lines[i].strip():
                assert set(lines[i]) <= {"#", "."}, f"{path}:{i + 1}: bad row {lines[i]!r}"
                rows.append(lines[i])
                i += 1
            width = max(len(r) for r in rows)
            rows = [r.ljust(width, ".") for r in rows]
            glyphs.append(Glyph(chr(int(m.group(1), 16)), rows, int(m.group(3)), int(m.group(4)),
                                m.group(5), (m.group(6) or "").strip(), source))
        else:
            assert line.strip() == "" or line.startswith("#"), f"{path}:{i + 1}: unexpected line {line!r}"
            i += 1
    return glyphs


def write_glyphs(path, glyphs, header):
    out = [f"# {line}".rstrip() for line in header.strip("\n").split("\n")]
    out += ["# Format: see glyphfile.py.", ""]
    for g in glyphs:
        shown = g.char if g.char.isprintable() and not g.char.isspace() else ""
        out.append(f"glyph U+{ord(g.char):04X} {shown}  advance={g.advance} top={g.top} family={g.family}"
                   + (f"  {g.note}" if g.note else ""))
        out.extend(g.rows if g.rows else ["."])
        out.append("")
    open(path, "w", encoding="utf-8").write("\n".join(out))
