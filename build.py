"""Builds Anomancer and Anomancer Sans from the sheet and the glyph tables in src/.

    python build.py

Sources, in order of precedence:
- src/game.txt: the serif capitals, accents, ¡ ¿ and space exactly as La Leyenda
  del Chupacabra draws them (v1.000's glyphs, kept pixel for pixel);
- src/drawn.txt: glyphs drawn for characters the sheet lacks;
- upstream/anomancer.gif, read through src/sheet-map.txt: every cell of the
  original sheet;
- src/hanzi.txt: hanzi copied from Fusion Pixel Font (tools/import_hanzi.py);
- glyphs composed here from those: voiced kana (base + ゛ or ゜ in the row above,
  as the sheet sets them), accented Latin letters and Й (base + mark), ‘ „ and
  the sans ¡ ¿ (turned or lowered from their partners);
- the Cyrillic capitals that look like Latin ones, mapped to those glyphs.

Writes fonts/Anomancer.ttf, fonts/AnomancerSans.ttf and their .woff2 (pixel
outlines: 100 font units per pixel, 1000 per em) and fonts/*-sheet.png, then
checks: every outline point and advance on the pixel grid; every glyph,
rendered from the TTF by FreeType, equal to its pixels; every cell of the sheet
in the font, drawn as on the sheet; every hanzi in the kana's 8x8 cell; the
characters in REQUIRED and charsets/ present; and the game's 38 glyphs
identical to v1.000.
"""
import datetime
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import freetype
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.timeTools import timestampSinceEpoch
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from PIL import Image, ImageDraw

from glyphfile import Glyph, read_glyphs

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"
VERSION = "1.500"
RELEASE_DATE = datetime.datetime(2026, 12, 2, tzinfo=datetime.timezone.utc)
UPM = 1000
PX = 100                 # font units per pixel: the em is 10 pixels
ASCENT = 11 * PX         # the voicing marks over the kana reach 11 pixels up
DESCENT = 3 * PX
COPYRIGHT = ("Copyright (c) explodi. Hanzi from Fusion Pixel Font, Copyright (c) 2022, TakWolf, "
             "and MisekiBitmap, Copyright (c) 2023-2024 Mark Li")
LICENSE = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
           "This license is available with a FAQ at: https://openfontlicense.org")
FAMILIES = {"serif": ("Anomancer", "Anomancer"), "sans": ("Anomancer Sans", "AnomancerSans")}

SHEET = ROOT / "upstream" / "anomancer.gif"
CELL = 8
CELL_TOP = 7             # a cell's top edge, in pixels above the baseline (its row 6 sits on it)

KANA = "".join(chr(c) for c in range(0x3041, 0x3097)) + "".join(chr(c) for c in range(0x30A1, 0x30F7))
ACCENTED_UPPER = "ÁÉÍÓÚÜÑÄÖÀÈÌÒÙÂÊÎÔÛÇÃÕËÏŸĄĆĘŃŚŹŻĞŞ"
# Turkish İ has no lowercase of its own (it is i), and the fonts have no Cyrillic
# lowercase, so İ and Й are composed apart from them.
COMPOSED_UPPER = ACCENTED_UPPER + "İЙ"
# Cyrillic capitals drawn as the Latin capitals they look like: the cmap maps
# them to those glyphs, unless the family draws its own (the serif's Н).
CYRILLIC_AS_LATIN = dict(zip("АВЕЁКМНОРСТХ", "ABEËKMHOPCTX"))
CHARSETS = sorted((ROOT / "charsets").glob("*.txt"))


def charset():
    """The characters the fonts must have: everything English, Spanish, German,
    French, Portuguese, Italian, Polish, Turkish and Japanese text needs, the
    Simplified Chinese of the game's labels and the Cyrillic capitals of its
    Russian and Ukrainian labels."""
    return " " + "".join(line.strip() for path in CHARSETS for line in open(path, encoding="utf-8")
                         if line.strip() and not line.startswith("#"))


REQUIRED = (
    "".join(chr(c) for c in range(0x20, 0x7F))
    + COMPOSED_UPPER + ACCENTED_UPPER.lower() + "ß¡¿“”‘’„‚«»"
    + "".join(c for c in KANA if c not in "ゎゐゑゕゖヮヰヱヵヶ" and unicodedata.name(c, ""))
    + "ー「」、。・…゛゜"
)
MARKS = {
    "acute": [".##", "##."],
    "grave": ["##.", ".##"],
    "circumflex": [".##.", "#..#"],
    "tilde": [".##.#", "#.##."],
    "diaeresis": ["##.##"],
    "cedilla": [".#", "##"],
    "ogonek": ["#.", ".##"],
    "dot": ["##"],
    "breve": ["#..#", ".##."],
}
MARK_OF = {"́": "acute", "̀": "grave", "̂": "circumflex", "̃": "tilde",
           "̈": "diaeresis", "̧": "cedilla", "̨": "ogonek", "̇": "dot", "̆": "breve"}
HANGING = ("cedilla", "ogonek")   # marks set under the letter, in the descender rows


# --- Reading the sources -------------------------------------------------------

def is_japanese(ch):
    return (0x3000 <= ord(ch) <= 0x30FF or 0x4E00 <= ord(ch) <= 0x9FFF or 0xFF00 <= ord(ch) <= 0xFFEF
            or 0xE000 <= ord(ch) <= 0xE00F or ch in "®©™…")


def from_pixels(ch, pixels, advance, family, note="", source=""):
    """A Glyph from (x, y) pixels, y the bottom edge's height above the baseline."""
    if not pixels:
        return Glyph(ch, [], advance, 0, family, note, source)
    x1 = max(x for x, _ in pixels)
    y0, y1 = min(y for _, y in pixels), max(y for _, y in pixels)
    rows = ["".join("#" if (x, y) in pixels else "." for x in range(x1 + 1)) for y in range(y1, y0 - 1, -1)]
    return Glyph(ch, rows, advance, y1 + 1, family, note, source)


def read_map():
    cells, placeholders = {}, {}
    for line in open(ROOT / "src" / "sheet-map.txt", encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        r, c = int(parts[0][1:3]), int(parts[0][4:6])
        if parts[1] == "placeholder":
            placeholders[(r, c)] = " ".join(parts[2:])
        else:
            cells[(r, c)] = (chr(int(parts[1][2:], 16)), parts[3], parts[4])
    return cells, placeholders


def cell_pixels(im, r, c):
    """The cell's white pixels, (x, y) with y above the baseline."""
    return {(x, CELL_TOP - 1 - y) for y in range(CELL) for x in range(CELL)
            if im.getpixel((c * CELL + x, r * CELL + y)) > 200}


def sheet_glyphs():
    im = Image.open(SHEET).convert("L")
    assert im.size == (13 * CELL, 24 * CELL), im.size
    cells, placeholders = read_map()
    out, seen = [], {}
    for r in range(24):
        for c in range(13):
            px = cell_pixels(im, r, c)
            if (r, c) in placeholders:
                continue
            assert ((r, c) in cells) == bool(px), f"cell r{r}c{c}: {'unmapped ink' if px else 'mapped but empty'}"
    for (r, c), (ch, family, conf) in sorted(cells.items()):
        px = cell_pixels(im, r, c)
        key = (ch, family)
        if key in seen:   # the sheet repeats a few kanji: the copies must match
            assert seen[key] == px, f"r{r}c{c} {ch} differs from its other cell"
            continue
        seen[key] = px
        if ch in "゛゜":
            # Set in the row above the kana they voice: raise them a cell.
            px = {(x, y + CELL) for x, y in px}
            out.append(from_pixels(ch, px, CELL, family, f"sheet r{r}c{c}", "sheet"))
        elif is_japanese(ch):
            out.append(from_pixels(ch, px, max(CELL, max(x for x, _ in px) + 2), family,
                                   f"sheet r{r}c{c}", "sheet"))
        else:   # Latin: trimmed to the ink, one pixel between letters
            x0 = min(x for x, _ in px)
            px = {(x - x0, y) for x, y in px}
            out.append(from_pixels(ch, px, max(x for x, _ in px) + 2, family, f"sheet r{r}c{c}", "sheet"))
    return out, cells, placeholders


# --- Composing -------------------------------------------------------------------

def shifted(pixels, dx=0, dy=0):
    return {(x + dx, y + dy) for x, y in pixels}


def mark_pixels(name):
    rows = MARKS[name]
    return {(x, len(rows) - 1 - i) for i, r in enumerate(rows) for x, c in enumerate(r) if c == "#"}


def compose_accent(base, mark, anchor=None):
    """Base glyph + mark: over the ink (one row of air), centred on `anchor` (a
    column) or on the ink; or hanging under it: the cedilla centred, the ogonek
    from the foot of the letter's right side, curling right."""
    bpx = set(base.pixels())
    if base.char in "ij":   # drop the dot
        bpx = {(x, y) for x, y in bpx if y < 5}
    mpx = mark_pixels(mark)
    mw = max(x for x, _ in mpx) + 1
    xs = [x for x, _ in bpx]
    centre = anchor if anchor is not None else (min(xs) + max(xs) + 1) / 2
    dx = int(centre - mw / 2 + 0.5)
    if mark == "ogonek":
        foot = max(x for x, y in bpx if y == min(y for _, y in bpx))
        dx = foot - 1
    if mark in HANGING:
        dy = min(y for _, y in bpx) - 1 - max(y for _, y in mpx)
    else:
        dy = max(y for _, y in bpx) + 2
    px = bpx | shifted(mpx, dx, dy)
    left = min(0, min(x for x, _ in px))
    # A mark reaching past either side of the letter widens it, as the
    # letter's own ink would: one blank pixel between letters, always.
    right = max(x for x, _ in px) - left
    return shifted(px, -left), max(base.advance - left, right + 2)


def compose(glyphs):
    """Adds voiced kana, accented letters, ‘ „ and the sans ¡ ¿ to the glyph list."""
    have = {(g.char, g.family): g for g in glyphs}

    def get(ch, family):
        return have.get((ch, family)) or have.get((ch, "both"))

    added = []
    # Voiced kana: the base, and ゛ or ゜ in the row above it, as the sheet sets them.
    for ch in KANA:
        nfd = unicodedata.normalize("NFD", ch)
        if len(nfd) == 2 and nfd[1] in "゙゚" and get(nfd[0], "both"):
            base, mark = get(nfd[0], "both"), get("゛" if nfd[1] == "゙" else "゜", "both")
            px = set(base.pixels()) | set(mark.pixels())
            added.append(from_pixels(ch, px, max(CELL, max(x for x, _ in px) + 2), "both",
                                     f"= {nfd[0]} + {mark.char}", "composed"))
    # Accented letters, for each family's own letters.
    for family, cases in (("serif", COMPOSED_UPPER + ACCENTED_UPPER.lower()), ("sans", COMPOSED_UPPER)):
        for ch in cases:
            if (ch, family) in have:
                continue
            nfd = unicodedata.normalize("NFD", ch)
            base = have[(nfd[0], family)]
            anchor = None
            if family == "serif" and ch.isupper():
                # Over the stroke the game's own accents sit on (its Á É Í Ó Ú).
                acute = have.get((unicodedata.normalize("NFC", nfd[0] + "́"), "serif"))
                if acute is not None and MARK_OF[nfd[1]] not in HANGING:
                    top = max(y for _, y in base.pixels())
                    xs = [x for x, y in acute.pixels() if y > top + 1]
                    anchor = (min(xs) + max(xs) + 1) / 2
            px, advance = compose_accent(base, MARK_OF[nfd[1]], anchor)
            added.append(from_pixels(ch, px, advance, family, f"= {nfd[0]} + {MARK_OF[nfd[1]]}", "composed"))
    # ‘ is ’ turned; „ is ” lowered to the baseline.
    right = get("’", "both")
    px = set(right.pixels())
    x1, y0, y1 = max(x for x, _ in px), min(y for _, y in px), max(y for _, y in px)
    added.append(from_pixels("‘", {(x1 - x, y1 + y0 - y) for x, y in px}, right.advance, "both",
                             "= ’ turned", "composed"))
    close = get("”", "both")
    px = set(close.pixels())
    added.append(from_pixels("„", shifted(px, 0, -1 - min(y for _, y in px)), close.advance, "both",
                             "= ” lowered", "composed"))
    # The sans ¡ ¿: its ! ? turned, standing on the baseline.
    for src, ch in (("!", "¡"), ("?", "¿")):
        g = have[(src, "sans")]
        px = set(g.pixels())
        x1, y0, y1 = max(x for x, _ in px), min(y for _, y in px), max(y for _, y in px)
        added.append(from_pixels(ch, {(x1 - x, y1 + y0 - y) for x, y in px}, g.advance, "sans",
                                 f"= {src} turned", "composed"))
    return glyphs + added


ALTERNATES = 0xE010   # first private-use code point for the sheet's own versions of game glyphs


def load():
    sheet, cells, placeholders = sheet_glyphs()
    game = read_glyphs(ROOT / "src" / "game.txt", "game")
    drawn = read_glyphs(ROOT / "src" / "drawn.txt", "drawn")
    hanzi = read_glyphs(ROOT / "src" / "hanzi.txt", "hanzi")
    # The game redrew a few serif capitals (J Q V X Z). Its versions win, so the
    # game's text stays as it was; the sheet's are kept on private-use code points.
    game_px = {g.char: normalised(set(g.pixels())) for g in game}
    alternates = {}
    for g in sheet:
        if g.family == "serif" and g.char in game_px and normalised(set(g.pixels())) != game_px[g.char]:
            alt = chr(ALTERNATES + len(alternates))
            alternates[g.char] = alt
            g.note += f", the sheet's {g.char}"
            g.char = alt
    for key, (ch, family, conf) in list(cells.items()):
        if family == "serif" and ch in alternates:
            cells[key] = (alternates[ch], family, conf)
    merged = {}
    for g in game + drawn + sheet + hanzi:   # first wins: the sheet's kanji stay
        merged.setdefault((g.char, g.family), g)
    glyphs = compose(list(merged.values()))
    return glyphs, sheet, cells, placeholders, game, alternates


def family_glyphs(glyphs, family):
    """The family's glyphs by character: its own, then those both share, then the
    other family's for anything else that isn't a letter (& in the sans)."""
    other = "sans" if family == "serif" else "serif"
    out = {}
    for fam in (family, "both", other):
        for g in glyphs:
            if g.family == fam and g.char not in out and (fam != other or not g.char.isalpha()):
                out[g.char] = g
    out.setdefault("　", Glyph("　", [], CELL, 0, "both", "ideographic space"))
    # French sets a no-break space inside « » and a narrow one before : ; ! ?
    out.setdefault("\u00a0", Glyph("\u00a0", [], out[" "].advance, 0, "both", "no-break space"))
    out.setdefault("\u202f", Glyph("\u202f", [], out[" "].advance // 2, 0, "both", "narrow no-break space"))
    return out


def cmap_for(family, chars):
    """Characters the font maps to another's glyph: the sans has no lowercase,
    the full-width ASCII forms the sheet doesn't draw take the ASCII glyphs, and
    Cyrillic capitals that look Latin, and that the family doesn't draw, take
    the Latin ones."""
    extra = {cyrillic: latin for cyrillic, latin in CYRILLIC_AS_LATIN.items()
             if latin in chars and cyrillic not in chars}
    if family == "sans":
        for ch in "abcdefghijklmnopqrstuvwxyz" + ACCENTED_UPPER.lower() + "ßæœłı":
            if ch.upper() in chars and ch not in chars:
                extra[ch] = ch.upper()
    for cp in range(0xFF01, 0xFF5F):
        wide, narrow = chr(cp), chr(cp - 0xFEE0)
        if wide not in chars:
            target = extra.get(narrow, narrow)
            if target in chars:
                extra[wide] = target
    return extra


# --- The TTF ---------------------------------------------------------------------

def outline(pixels):
    """Traces the union of the lit pixels into closed clockwise contours, in pixels."""
    edges = set()
    for x, y in pixels:
        for e in (((x, y), (x, y + 1)), ((x, y + 1), (x + 1, y + 1)), ((x + 1, y + 1), (x + 1, y)),
                  ((x + 1, y), (x, y))):
            if (e[1], e[0]) in edges:
                edges.remove((e[1], e[0]))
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
                dx, dy = cur[0] - prev[0], cur[1] - prev[1]
                nexts.sort(key=lambda n: -((n[0] - cur[0]) * dy - (n[1] - cur[1]) * dx))
            nxt = nexts.pop(0)
            if not nexts:
                del out[cur]
            prev, cur = cur, nxt
            if cur == start:
                break
            pts.append(cur)
        n = len(pts)
        contours.append([p for i, p in enumerate(pts)
                         if (pts[i - 1][0] - p[0]) * (pts[(i + 1) % n][1] - p[1])
                         != (pts[i - 1][1] - p[1]) * (pts[(i + 1) % n][0] - p[0])])
    return contours


def draw_glyph(pixels):
    pen = TTGlyphPen(None)
    for c in outline(pixels):
        pen.moveTo((c[0][0] * PX, c[0][1] * PX))
        for x, y in c[1:]:
            pen.lineTo((x * PX, y * PX))
        pen.closePath()
    return pen.glyph()


def glyph_name(ch):
    return "space" if ch == " " else (f"uni{ord(ch):04X}" if ord(ch) <= 0xFFFF else f"u{ord(ch):05X}")


def build_ttf(family, chars):
    name, stem = FAMILIES[family]
    glyf, metrics, cmap = {}, {}, {}
    notdef = {(x, y) for y in range(7) for x in range(5) if x in (0, 4) or y in (0, 6)}
    glyf[".notdef"], metrics[".notdef"] = draw_glyph(notdef), (6 * PX, 0)
    for ch, g in sorted(chars.items(), key=lambda kv: ord(kv[0])):
        px = g.pixels()
        glyf[glyph_name(ch)] = draw_glyph(px)
        metrics[glyph_name(ch)] = (g.advance * PX, min((x for x, _ in px), default=0) * PX)
        cmap[ord(ch)] = glyph_name(ch)
    for lower, upper in cmap_for(family, chars).items():
        cmap[ord(lower)] = glyph_name(upper)
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder([".notdef"] + [glyph_name(ch) for ch in sorted(chars, key=ord)])
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT, lineGap=0)
    fb.setupNameTable({
        "copyright": COPYRIGHT,
        "familyName": name,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{VERSION};NONE;{stem}-Regular",
        "fullName": name,
        "version": f"Version {VERSION}",
        "psName": f"{stem}-Regular",
        "manufacturer": "explodi",
        "designer": "explodi",
        "description": ("A pixel serif" if family == "serif" else "A plain pixel face")
                       + " with kana and kanji, from La Leyenda del Chupacabra.",
        "vendorURL": "https://github.com/explodi/anomancer",
        "licenseDescription": LICENSE,
        "licenseInfoURL": "https://openfontlicense.org",
    })
    fb.setupOS2(
        version=4, achVendID="NONE", fsType=0, usWeightClass=400, usWidthClass=5,
        fsSelection=0x40 | 0x80,               # REGULAR, USE_TYPO_METRICS
        sTypoAscender=ASCENT, sTypoDescender=-DESCENT, sTypoLineGap=0,
        usWinAscent=ASCENT, usWinDescent=DESCENT,
        sxHeight=(5 if family == "serif" else 7) * PX, sCapHeight=7 * PX,
        ulCodePageRange1=(1 << 0) | (1 << 17), ulCodePageRange2=0,   # Latin 1, Japanese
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


# --- Checks ----------------------------------------------------------------------

def rendered(path, ch, size=10):
    """The glyph's pixels as FreeType draws them, unhinted, (x, y) above the
    baseline in font pixels, and its advance in font pixels."""
    face = freetype.Face(str(path))
    face.set_pixel_sizes(0, size)
    face.load_char(ch, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_TARGET_MONO)
    g, bm = face.glyph, face.glyph.bitmap
    px = set()
    for y in range(bm.rows):
        row = bm.buffer[y * bm.pitch:(y + 1) * bm.pitch]
        for x in range(bm.width):
            if row[x >> 3] >> (7 - (x & 7)) & 1:
                px.add((g.bitmap_left + x, g.bitmap_top - 1 - y))
    return px, g.linearHoriAdvance / 65536


def normalised(px):
    if not px:
        return frozenset()
    x0, y0 = min(x for x, _ in px), min(y for _, y in px)
    return frozenset((x - x0, y - y0) for x, y in px)


def check_grid(path):
    font = TTFont(path)
    for name in font.getGlyphOrder():
        adv, lsb = font["hmtx"][name]
        assert adv % PX == 0 and lsb % PX == 0, (path.name, name, adv, lsb)
        g = font["glyf"][name]
        coords = g.getCoordinates(font["glyf"])[0] if g.numberOfContours else []
        assert all(x % PX == 0 and y % PX == 0 for x, y in coords), (path.name, name)


def check_render(path, chars):
    for ch, g in chars.items():
        px, adv = rendered(path, ch)
        assert px == set(g.pixels()), (path.name, ch, sorted(px), sorted(g.pixels()))
        assert abs(adv - g.advance) < 0.01, (path.name, ch, adv, g.advance)


def check_sheet(paths, cells):
    """Every cell of the sheet is in the font(s) of its family, drawn as on the sheet."""
    im = Image.open(SHEET).convert("L")
    count = 0
    for (r, c), (ch, family, _) in cells.items():
        want = normalised(cell_pixels(im, r, c))
        for fam in (["serif", "sans"] if family == "both" else [family]):
            px, _ = rendered(paths[fam], ch)
            assert normalised(px) == want, f"r{r}c{c} {ch!r} is not drawn as on the sheet in {fam}"
        count += 1
    return count


def check_cells(glyphs):
    """Every hanzi fills the kana's 8x8 cell and no more: columns 0-7, rows -1 to 6."""
    for g in glyphs:
        if g.source == "hanzi":
            assert all(0 <= x < CELL and -1 <= y < CELL_TOP for x, y in g.pixels()), f"{g.char} leaves the cell"
            assert g.advance in (CELL, CELL + 1), f"{g.char}: advance {g.advance}"


def check_required(paths):
    """Both families have the characters of charsets/ and the list above, and every
    full-width form the sheet doesn't draw is its ASCII character's glyph."""
    for fam, path in paths.items():
        cmap = TTFont(path).getBestCmap()
        missing = [ch for ch in REQUIRED + charset() if ord(ch) not in cmap]
        assert not missing, f"{fam} lacks {''.join(missing)!r}"
        for cp in range(0xFF01, 0xFF5F):
            if cmap[cp] != f"uni{cp:04X}":
                assert cmap[cp] == cmap[cp - 0xFEE0], (fam, chr(cp))


def check_v1000(path, game):
    """The game's glyphs are exactly v1.000's (read from the v1.000 tag)."""
    try:
        data = subprocess.run(["git", "-C", str(ROOT), "show", "v1.000:fonts/Anomancer.ttf"],
                              check=True, capture_output=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("  (no v1.000 tag here: skipped the v1.000 comparison)")
        return 0
    with tempfile.NamedTemporaryFile(suffix=".ttf") as old:
        old.write(data)
        old.flush()
        for g in game:
            assert rendered(old.name, g.char) == rendered(path, g.char), f"{g.char!r} differs from v1.000"
    return len(game)


# --- Pictures --------------------------------------------------------------------

def sheet_png(chars, path, scale=4):
    """Every glyph of a font, from its pixels, with its advance shaded."""
    items = sorted(chars.values(), key=lambda g: ord(g.char))
    cols, cw, chh = 16, 12, 16
    rows = -(-len(items) // cols)
    im = Image.new("RGB", (cols * cw + 4, rows * chh + 4), (20, 16, 24))
    d = ImageDraw.Draw(im)
    for i, g in enumerate(items):
        x, base = 3 + i % cols * cw, 2 + i // cols * chh + 11
        d.rectangle([x, base - 11, x + g.advance - 1, base + 2], fill=(44, 36, 52))
        for px, py in g.pixels():
            im.putpixel((x + px, base - 1 - py), (240, 228, 200))
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


def main():
    glyphs, sheet, cells, placeholders, game, alternates = load()
    FONTS.mkdir(exist_ok=True)
    paths, families = {}, {}
    for family, (name, stem) in FAMILIES.items():
        chars = family_glyphs(glyphs, family)
        families[family] = chars
        path = FONTS / f"{stem}.ttf"
        build_ttf(family, chars).save(path, reorderTables=True)
        font = TTFont(path)
        font.flavor = "woff2"
        font.save(FONTS / f"{stem}.woff2")
        check_grid(path)
        check_render(path, chars)
        sheet_png(chars, FONTS / f"{stem}-sheet.png")
        paths[family] = path
    n = check_sheet(paths, cells)
    check_cells(glyphs)
    check_required(paths)
    v1 = check_v1000(paths["serif"], game)
    unique = len({ch for ch, _, _ in cells.values()})
    print(f"Anomancer {len(families['serif'])} glyphs, Anomancer Sans {len(families['sans'])}; "
          f"{n} sheet cells ({unique} characters, {len(placeholders)} placeholders left out) all in the fonts; "
          f"{v1} game glyphs identical to v1.000; the sheet's own "
          + ", ".join(f"{ch} at U+{ord(alt):04X}" for ch, alt in alternates.items()))


if __name__ == "__main__":
    main()
