"""Copies hanzi from Fusion Pixel Font's 8 px Simplified Chinese into src/hanzi.txt.

    python tools/import_hanzi.py path/to/fusion-pixel-8px-proportional-zh_hans.ttf TEXT_OR_LABELS ...

Each argument after the font is text, or a labels.json whose strings are read
(a game's locales/zh-Hans/labels.json). Every hanzi in them that the fonts lack
is copied pixel for pixel: Fusion Pixel Font (github.com/TakWolf/fusion-pixel-font,
SIL OFL 1.1) draws its 8 px Simplified hanzi from MisekiBitmap in an 8×8 cell,
-100 to 700 units at 100 units per pixel, which is Anomancer's kana cell. The
sheet's kanji stay as they are. Rewrites src/hanzi.txt, in code point order.
"""
import json
import sys
import unicodedata
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import CELL, PX, load  # noqa: E402
from glyphfile import Glyph, read_glyphs, write_glyphs  # noqa: E402

HANZI = ROOT / "src" / "hanzi.txt"
HEADER = """\
Hanzi for Simplified Chinese, copied pixel for pixel from Fusion Pixel Font
(github.com/TakWolf/fusion-pixel-font, 8 px proportional, zh_hans), whose
8 px Simplified hanzi come from MisekiBitmap; both SIL OFL 1.1. Each fills
the kana's 8x8 cell (top=7, 8 rows). Written by tools/import_hanzi.py."""


def is_hanzi(ch):
    return unicodedata.name(ch, "").startswith("CJK UNIFIED IDEOGRAPH")


def wanted(args):
    text = ""
    for arg in args:
        if arg.endswith(".json"):
            labels = json.loads(Path(arg).read_text(encoding="utf-8"))
            text += "".join(v for k, v in labels.items() if isinstance(v, str) and not k.endswith("@description"))
        else:
            text += arg
    return {ch for ch in text if is_hanzi(ch)}


def cell_rows(font, ch, version):
    """The glyph's 8 rows, top (y = 6) to bottom (y = -1), read from its pixel outline."""
    name = font.getBestCmap()[ord(ch)]
    pen = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    contours, current = [], []
    for op, points in pen.value:
        assert op in ("moveTo", "lineTo", "closePath", "endPath"), f"{ch}: {op} is no pixel outline"
        assert all(x % PX == 0 and y % PX == 0 for x, y in points), f"{ch}: a point off the pixel grid"
        if op == "moveTo":
            current = [points[0]]
        elif op == "lineTo":
            current.append(points[0])
        else:
            contours.append(current)

    def lit(x, y):   # nonzero winding at the pixel's centre
        cx, cy, winding = (x + 0.5) * PX, (y + 0.5) * PX, 0
        for c in contours:
            for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
                if (y0 <= cy) != (y1 <= cy) and cx < x0 + (cy - y0) * (x1 - x0) / (y1 - y0):
                    winding += 1 if y1 > y0 else -1
        return winding != 0

    xs = [x for c in contours for x, _ in c]
    ys = [y for c in contours for _, y in c]
    assert min(xs) >= 0 and max(xs) <= CELL * PX and min(ys) >= -PX and max(ys) <= 7 * PX, f"{ch} leaves the cell"
    rows = ["".join("#" if lit(x, y) else "." for x in range(CELL)) for y in range(6, -2, -1)]
    right = max(x for r in rows for x, c in enumerate(r) if c == "#")
    return Glyph(ch, rows, max(CELL, right + 2), 7, "both", f"Fusion Pixel Font {version}")


def main():
    font = TTFont(sys.argv[1])
    version = font["name"].getDebugName(5)
    kept = read_glyphs(HANZI, "hanzi") if HANZI.exists() else []
    others = {g.char for g in load()[0] if g.source != "hanzi"}
    new = sorted(wanted(sys.argv[2:]) - others - {g.char for g in kept})
    missing = [ch for ch in new if ord(ch) not in font.getBestCmap()]
    assert not missing, f"Fusion Pixel Font lacks {''.join(missing)}"
    glyphs = sorted(kept + [cell_rows(font, ch, version) for ch in new], key=lambda g: ord(g.char))
    write_glyphs(HANZI, glyphs, HEADER)
    print(f"src/hanzi.txt: {len(glyphs)} hanzi, {len(new)} new: {''.join(new)}")


if __name__ == "__main__":
    main()
