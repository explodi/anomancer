"""Builds Anomancer from src/glyphs.txt.

    python build.py

Writes fonts/Anomancer.ttf and fonts/Anomancer.woff2 (pixel outlines: every
pixel a square of 100 font units, 1000 units per em) and fonts/Anomancer-sheet.png
(every glyph, 4x), then renders each glyph from the built TTF and checks it
against the source pixels.
"""
import datetime
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.timeTools import timestampSinceEpoch
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from PIL import Image, ImageDraw

import render
from glyphfile import read_glyphs, ROWS, CAP

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"
FAMILY = "Anomancer"
VERSION = "1.000"
RELEASE_DATE = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
UPM = 1000
PX = 100                       # font units per pixel: the em is 10 pixels
BASELINE_ROW = ROWS - 1        # the last row sits on the baseline
ASCENT = ROWS * PX             # 3 rows of accent headroom over the 7-row cap height
DESCENT = 3 * PX               # as many rows below, as the game lays out a line
COPYRIGHT = "Copyright (c) explodi"
LICENSE = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
           "This license is available with a FAQ at: https://openfontlicense.org")
# Lowercase isn't drawn: these map to the capitals.
LOWER = {c.lower(): c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÜÑÄÖ"}


def glyph_name(ch):
    return "space" if ch == " " else f"uni{ord(ch):04X}"


def outline(pixels):
    """Traces the union of the lit pixels into closed contours, clockwise
    (TrueType's outer direction), in pixels, y up from the baseline."""
    edges = set()
    for x, row in pixels:
        b, t = BASELINE_ROW - row, BASELINE_ROW - row + 1
        for e in (((x, b), (x, t)), ((x, t), (x + 1, t)), ((x + 1, t), (x + 1, b)), ((x + 1, b), (x, b))):
            if (e[1], e[0]) in edges:
                edges.remove((e[1], e[0]))   # shared with a neighbouring pixel: interior
            else:
                edges.add(e)
    out = {}
    for a, b in sorted(edges):
        out.setdefault(a, []).append(b)
    contours = []
    while out:
        start = min(out)
        pts, cur, prev = [start], start, None
        while True:
            nexts = out[cur]
            if len(nexts) > 1 and prev is not None:
                # Two pixels touching at a corner: take the right-hand turn so
                # each pixel group stays its own contour.
                dx, dy = cur[0] - prev[0], cur[1] - prev[1]
                nexts.sort(key=lambda n: -((n[0] - cur[0]) * dy - (n[1] - cur[1]) * dx))
            nxt = nexts.pop(0)
            if not nexts:
                del out[cur]
            prev, cur = cur, nxt
            if cur == start:
                break
            pts.append(cur)
        n = len(pts)   # drop the points in the middle of straight runs
        contours.append([p for i, p in enumerate(pts)
                         if (pts[i - 1][0] - p[0]) * (pts[(i + 1) % n][1] - p[1])
                         != (pts[i - 1][1] - p[1]) * (pts[(i + 1) % n][0] - p[0])])
    return contours


def draw_glyph(contours):
    pen = TTGlyphPen(None)
    for c in contours:
        pen.moveTo((c[0][0] * PX, c[0][1] * PX))
        for x, y in c[1:]:
            pen.lineTo((x * PX, y * PX))
        pen.closePath()
    return pen.glyph()


def build_ttf(glyphs):
    by_char = {g.char: g for g in glyphs}
    order = [".notdef"] + [glyph_name(g.char) for g in glyphs]
    notdef = [(x, y) for y in range(3, 10) for x in range(5) if x in (0, 4) or y in (3, 9)]
    glyf = {".notdef": draw_glyph(outline(notdef))}
    metrics = {".notdef": (6 * PX, 0)}
    for g in glyphs:
        glyf[glyph_name(g.char)] = draw_glyph(outline(g.pixels()))
        metrics[glyph_name(g.char)] = (g.advance * PX, min((x for x, _ in g.pixels()), default=0) * PX)
    cmap = {ord(g.char): glyph_name(g.char) for g in glyphs}
    cmap.update({ord(lo): glyph_name(up) for lo, up in LOWER.items() if up in by_char})
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT, lineGap=0)
    fb.setupNameTable({
        "copyright": COPYRIGHT,
        "familyName": FAMILY,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{VERSION};NONE;{FAMILY}-Regular",
        "fullName": FAMILY,
        "version": f"Version {VERSION}",
        "psName": f"{FAMILY}-Regular",
        "manufacturer": "explodi",
        "designer": "explodi",
        "description": "A 7-pixel serif pixel face of capitals, from La Leyenda del Chupacabra.",
        "vendorURL": "https://github.com/explodi/anomancer",
        "licenseDescription": LICENSE,
        "licenseInfoURL": "https://openfontlicense.org",
    })
    fb.setupOS2(
        version=4, achVendID="NONE", fsType=0, usWeightClass=400, usWidthClass=5,
        fsSelection=0x40 | 0x80,               # REGULAR, USE_TYPO_METRICS
        sTypoAscender=ASCENT, sTypoDescender=-DESCENT, sTypoLineGap=0,
        usWinAscent=ASCENT, usWinDescent=DESCENT,
        sxHeight=CAP * PX, sCapHeight=CAP * PX,
        ulCodePageRange1=1, ulCodePageRange2=0,  # Latin 1
    )
    fb.setupPost(isFixedPitch=0, underlinePosition=-PX, underlineThickness=PX)
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION))
    font = fb.font
    # FreeType hands a TrueType font with no instructions at all to its
    # autohinter, which may nudge rows. One no-op instruction on .notdef keeps
    # it on the TrueType interpreter, which leaves these outlines alone.
    program = ttProgram.Program()
    program.fromAssembly(["SVTCA[0]"])
    font["glyf"][".notdef"].program = program
    font["maxp"].maxSizeOfInstructions = len(program.getBytecode())
    font["OS/2"].recalcUnicodeRanges(font)
    font["head"].created = font["head"].modified = timestampSinceEpoch(int(RELEASE_DATE.timestamp()))
    return font


def check_ttf(glyphs, ttf):
    """Renders each glyph at 10 px (one pixel per font pixel) and compares it
    with the source; lowercase must draw as its capital."""
    for g in glyphs:
        for ch in {g.char} | {lo for lo, up in LOWER.items() if up == g.char}:
            im = render.line(ttf, ch, UPM // PX, pad=2)
            got = [(x - 2, y) for y in range(im.height) for x in range(im.width) if im.getpixel((x, y))]
            assert sorted(got) == sorted(g.pixels()), (ch, got)
    tt = TTFont(ttf)
    for g in glyphs:
        assert tt["hmtx"][glyph_name(g.char)][0] == g.advance * PX


def sheet(glyphs, ttf, path, scale=4):
    """Every glyph, rendered from the TTF, with its advance shaded."""
    cols, cw, ch = 9, 11, 12
    rows = -(-len(glyphs) // cols)
    im = Image.new("RGB", (cols * cw + 3, rows * ch + 3), (20, 16, 24))
    d = ImageDraw.Draw(im)
    for i, g in enumerate(glyphs):
        x, y = 3 + i % cols * cw, 2 + i // cols * ch
        d.rectangle([x, y, x + g.advance - 1, y + ROWS - 1], fill=(44, 36, 52))
        im.paste((240, 228, 200), (x - 1, y), render.line(ttf, g.char, UPM // PX, pad=1))
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


def main():
    glyphs = read_glyphs(ROOT / "src" / "glyphs.txt")
    FONTS.mkdir(exist_ok=True)
    ttf = FONTS / f"{FAMILY}.ttf"
    build_ttf(glyphs).save(ttf, reorderTables=True)
    font = TTFont(ttf)
    font.flavor = "woff2"
    font.save(FONTS / f"{FAMILY}.woff2")
    check_ttf(glyphs, ttf)
    sheet([g for g in glyphs if g.char != " "], ttf, FONTS / f"{FAMILY}-sheet.png")
    print(f"{len(glyphs)} glyphs; wrote {', '.join(sorted(p.name for p in FONTS.iterdir()))}")


if __name__ == "__main__":
    main()
