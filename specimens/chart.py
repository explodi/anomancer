"""Draws specimens/chart.png: every cell of the sheet at 4x with the character
it was identified as, coloured by confidence, then every glyph drawn or
composed for the fonts.

    python build.py && python specimens/chart.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

LABEL_FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"   # Latin, kana and kanji
BG, INK, GRID = (18, 16, 24), (245, 238, 220), (50, 44, 60)
COLOURS = {
    "sure": (225, 225, 225),
    "likely": (140, 215, 140),
    "uncertain": (255, 165, 50),
    "unidentified": (255, 85, 85),
    "placeholder": (120, 120, 120),
    "drawn": (90, 200, 255),
    "composed": (200, 150, 255),
}
SCALE, W, H = 4, 76, 92


def fonts():
    try:
        return ImageFont.truetype(LABEL_FONT, 18), ImageFont.truetype(LABEL_FONT, 11), ImageFont.truetype(LABEL_FONT, 15)
    except OSError:
        f = ImageFont.load_default()
        return f, f, f


def slot(d, im, x, y, pixels, top, label, code, colour, big, small):
    """One glyph at 4x in a W x H slot, its pixels placed with `top` rows above."""
    d.rectangle([x + 2, y + 2, x + W - 3, y + 2 + 12 * SCALE + 4], fill=GRID)
    for px, py in pixels:
        X, Y = x + 6 + px * SCALE, y + 4 + (top - 1 - py) * SCALE
        d.rectangle([X, Y, X + SCALE - 1, Y + SCALE - 1], fill=INK)
    d.text((x + W // 2, y + 12 * SCALE + 10), label, font=big, fill=colour, anchor="mt")
    d.text((x + W // 2, y + 12 * SCALE + 32), code, font=small, fill=colour, anchor="mt")


def main():
    big, small, head = fonts()
    glyphs, sheet, cells, placeholders, game, alternates = build.load()
    sheet_im = Image.open(build.SHEET).convert("L")
    back = {alt: ch for ch, alt in alternates.items()}
    extra = sorted((g for g in glyphs if g.source in ("drawn", "composed")),
                   key=lambda g: (g.source, ord(g.char), g.family))
    cols = 13
    extra_rows = -(-len(extra) // cols)
    top_pad = 70
    height = top_pad + 24 * H + 60 + extra_rows * H + 20
    im = Image.new("RGB", (cols * W + 20, height), BG)
    d = ImageDraw.Draw(im)
    d.text((10, 10), "Anomancer sheet: each cell at 4x, as identified", font=head, fill=INK)
    x = 10
    for name in ("sure", "likely", "uncertain", "unidentified", "placeholder", "drawn", "composed"):
        d.text((x, 36), name, font=head, fill=COLOURS[name])
        x += int(d.textlength(name, font=head)) + 18
    for r in range(24):
        for c in range(13):
            x, y = 10 + c * W, top_pad + r * H
            px = {(cx, cy + 4) for cx, cy in build.cell_pixels(sheet_im, r, c)}   # cell at rows 4-11
            grey = {(gx, build.CELL_TOP - 1 - gy + 4)
                    for gy in range(8) for gx in range(8)
                    if 50 < sheet_im.getpixel((c * 8 + gx, r * 8 + gy)) <= 200}
            if (r, c) in placeholders:
                slot(d, im, x, y, px | grey, 12, "×", "placeholder", COLOURS["placeholder"], big, small)
            elif (r, c) in cells:
                ch, family, conf = cells[(r, c)]
                shown = back.get(ch, ch)
                label = shown if shown.isprintable() and not ("" <= shown <= "") else "?"
                code = f"U+{ord(ch):04X}" + (f" ({shown})" if ch in back else "")
                slot(d, im, x, y, px, 12, label, code, COLOURS[conf], big, small)
            else:
                d.rectangle([x + 2, y + 2, x + W - 3, y + 2 + 12 * SCALE + 4], outline=GRID)
    y0 = top_pad + 24 * H + 20
    d.text((10, y0), "Drawn and composed for the fonts", font=head, fill=INK)
    for i, g in enumerate(extra):
        x, y = 10 + i % cols * W, y0 + 30 + i // cols * H
        px = g.pixels()
        if g.family == "sans":
            label = f"{g.char} sans"
        else:
            label = g.char
        slot(d, im, x, y, px, 11, label, f"U+{ord(g.char):04X}", COLOURS[g.source], big, small)
    im.save(ROOT / "specimens" / "chart.png")
    print("wrote specimens/chart.png", im.size)


if __name__ == "__main__":
    main()
