"""Reads and writes Anomancer's glyph text format.

A glyph is a header line, then 10 rows of pixels, top to bottom, '#' lit and
'.' unlit:

    glyph U+00C1 Á  advance=7  = A + accent
    ....##
    (10 rows)

Rows 0-2 are the accent headroom, rows 3-9 the 7-pixel cap height; row 9 sits
on the baseline. `advance` is in pixels (the glyph's width plus the 1-pixel
letter gap). Text after the fields is a note. Blank lines and lines starting
with '#' between glyphs are comments.
"""
import re
from dataclasses import dataclass

HEADROOM = 3
CAP = 7
ROWS = HEADROOM + CAP

HEADER = re.compile(r"glyph U\+([0-9A-F]{4,6}) ?(\S*)  advance=(\d+)(?:  (.*))?$")


@dataclass
class Glyph:
    char: str
    rows: list
    advance: int
    note: str = ""

    def pixels(self):
        """(column, row) of each lit pixel, row 0 at the top of the headroom."""
        return [(x, y) for y, r in enumerate(self.rows) for x, c in enumerate(r) if c == "#"]


def read_glyphs(path):
    glyphs, lines = [], open(path, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("glyph "):
            m = HEADER.match(line)
            assert m, f"{path}:{i + 1}: bad glyph line {line!r}"
            rows = lines[i + 1: i + 1 + ROWS]
            assert len(rows) == ROWS and all(set(r) <= {"#", "."} for r in rows), line
            assert len({len(r) for r in rows}) == 1, line
            glyphs.append(Glyph(chr(int(m.group(1), 16)), rows, int(m.group(3)), (m.group(4) or "").strip()))
            i += 1 + ROWS
        else:
            assert line == "" or line.startswith("#"), f"{path}:{i + 1}: unexpected line {line!r}"
            i += 1
    return glyphs


def write_glyphs(path, glyphs, header):
    out = [f"# {line}".rstrip() for line in header.strip("\n").split("\n")]
    out += ["# Format: see glyphfile.py.", ""]
    for g in glyphs:
        shown = g.char if g.char.isprintable() and not g.char.isspace() else ""
        out.append(f"glyph U+{ord(g.char):04X} {shown}  advance={g.advance}" + (f"  {g.note}" if g.note else ""))
        out.extend(g.rows)
        out.append("")
    open(path, "w", encoding="utf-8").write("\n".join(out))
