"""Renders specimen.png and the illustrations in specimens/ from the built font.

    python build.py && python specimens/make.py

Each scene is drawn at one screen pixel per font pixel (some text doubled),
then enlarged with nearest-neighbour filtering, so every pixel stays square.
All text is rendered from fonts/Anomancer.ttf by FreeType (see render.py).
"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render  # noqa: E402

OUT = ROOT / "specimens"
TTF = ROOT / "fonts" / "Anomancer.ttf"
EM = 10          # one font pixel per screen pixel

NIGHT = (14, 12, 26)
DUSK = (34, 26, 52)
PLAIN = (28, 34, 30)
GRASS = (44, 56, 40)
BONE = (240, 228, 200)
MOON = (250, 236, 190)
EYES = (255, 40, 60)
BOLT = (220, 236, 255)
WOOL = (230, 230, 222)
DUST = (150, 120, 90)
MUTED = (130, 120, 150)
EMBER = (255, 170, 60)


def mask(s, scale=1):
    """The text's pixels in a 10-row frame: 3 rows of accent headroom, then the
    7-row capitals, the last row on the baseline."""
    m = render.line(TTF, s, EM).point(lambda v: 255 if v else 0).convert("1")
    return m.resize((m.width * scale, m.height * scale), Image.NEAREST) if scale > 1 else m


def width(s, scale=1):
    return render.advance(TTF, s, EM) * scale


def text(im, xy, s, color, scale=1, shadow=None):
    m = mask(s, scale)
    if shadow:
        im.paste(shadow, (xy[0] + scale, xy[1] + scale), m)
    im.paste(color, xy, m)


def centered(im, y, s, color, scale=1, **kw):
    text(im, ((im.width - width(s, scale)) // 2, y), s, color, scale, **kw)


def sprite(im, xy, art, colors, scale=1):
    for y, row in enumerate(art.strip("\n").split("\n")):
        for x, c in enumerate(row):
            if c in colors:
                for dy in range(scale):
                    for dx in range(scale):
                        im.putpixel((xy[0] + x * scale + dx, xy[1] + y * scale + dy), colors[c])


def sky(im, seed, n, bottom, avoid=()):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y = rnd.randrange(im.width), rnd.randrange(bottom)
        if not any(a - 2 <= x <= c + 2 and b - 2 <= y <= e + 2 for a, b, c, e in avoid):
            im.putpixel((x, y), rnd.choice([(80, 76, 110), (130, 126, 160), (200, 196, 220)]))


def bolt(d, x, y0, y1, seed):
    rnd = random.Random(seed)
    pts, y = [(x, y0)], y0
    while y < y1:
        y += rnd.randint(3, 6)
        x += rnd.choice([-3, -2, 2, 3])
        pts.append((x, min(y, y1)))
    d.line(pts, fill=BOLT)
    return pts


def ground(d, im, y, color=PLAIN, tufts=GRASS, seed=1):
    d.rectangle([0, y, im.width, im.height], fill=color)
    rnd = random.Random(seed)
    for _ in range(im.width // 6):
        x = rnd.randrange(im.width)
        d.line([x, y - 1, x, y - rnd.randint(1, 2)], fill=tufts)


def save(im, name, scale=4):
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(name)
    print("wrote", name.relative_to(ROOT), (im.width * scale, im.height * scale))


SHEEP = """
.wwww..
wwwwwwk
wwwwwwk
.wwww..
.k..k..
"""
CREATURE = """
.k...k.
.kk.kk.
.kkkkk.
.kekek.
..kkk..
.kkkkk.
kk.k.kk
k..k..k
.k...k.
"""
FARMER = """
..hhh.......
.hhhhh......
..fff.......
..fff.......
.cccc.......
ccccccbbbbbb
.cccc.......
.cccc.......
.p..p.......
.p..p.......
"""


def specimen():
    """A storm over the plain, and the alphabet in three languages."""
    im = Image.new("RGB", (264, 116), NIGHT)
    d = ImageDraw.Draw(im)
    sky(im, 3, 60, 96, avoid=[(8, 0, 256, 90)])
    bolt(d, 250, 0, 60, 9)
    centered(im, 0, "ANOMANCER", BONE, 2, shadow=(60, 40, 80))
    text(im, (12, 24), "ABCDEFGHIJKLMNOPQRSTUVWXYZ", BONE)
    text(im, (12, 36), "ÁÉÍÓÚ ÜÑ ÄÖ ¡ ¿", EMBER)
    text(im, (12, 50), "LA NOCHE MÁS OSCURA DEL AÑO", (200, 190, 230))
    text(im, (12, 61), "ÄNDERN ÖFFNEN MENÜ PUNKTESTÄNDE", (200, 190, 230))
    text(im, (12, 72), "PRESS START TO COUNT THE SHEEP", (200, 190, 230))
    ground(d, im, 104, seed=4)
    sprite(im, (220, 94), SHEEP, {"w": WOOL, "k": (40, 36, 40)}, 2)
    sprite(im, (192, 86), CREATURE, {"k": (8, 6, 12), "e": EYES}, 2)
    save(im, ROOT / "specimen.png")


def sheep():
    """Counting sheep, and one of them is not a sheep."""
    im = Image.new("RGB", (240, 100), NIGHT)
    d = ImageDraw.Draw(im)
    sky(im, 5, 60, 64, avoid=[(8, 0, 216, 46)])
    d.ellipse([222, 6, 234, 18], fill=MOON)
    text(im, (10, 0), "CUÁNTAS OVEJAS", BONE, 2)
    text(im, (10, 24), "HOW MANY SHEEP", MUTED)
    text(im, (10, 35), "WIE VIELE SCHAFE", MUTED)
    ground(d, im, 80, seed=7)
    d.line([0, 74, 240, 74], fill=DUST)
    for x in range(4, 240, 12):
        d.line([x, 70, x, 80], fill=DUST)
    for i, x in enumerate((14, 52, 90, 128)):
        sprite(im, (x, 68 - (14 if i == 1 else 0)), SHEEP, {"w": WOOL, "k": (40, 36, 40)}, 2)
    sprite(im, (176, 62), CREATURE, {"k": (6, 4, 10), "e": EYES}, 2)
    text(im, (10, 84), "UNA DOS TRES Y", (180, 170, 150))
    text(im, (10 + width("UNA DOS TRES Y "), 84), "ÄRGER IM STALL", EYES)
    save(im, OUT / "sheep.png")


def farmer():
    """The farmer on the porch, asking the dark a question."""
    im = Image.new("RGB", (280, 100), NIGHT)
    d = ImageDraw.Draw(im)
    sky(im, 8, 60, 70, avoid=[(68, 0, 272, 56)])
    d.rectangle([0, 40, 50, 80], fill=(54, 40, 34))
    d.polygon([(-4, 40), (25, 22), (54, 40)], fill=(74, 50, 40))
    d.rectangle([20, 56, 30, 80], fill=(30, 22, 20))
    d.rectangle([6, 46, 14, 54], fill=EMBER)
    ground(d, im, 80, color=(32, 28, 26), tufts=(54, 46, 36), seed=2)
    sprite(im, (44, 60), FARMER, {"h": (120, 90, 50), "f": (220, 170, 130), "c": (70, 90, 120),
                                  "b": (150, 150, 160), "p": (60, 50, 50)}, 2)
    for x in (240, 246):
        im.putpixel((x, 72), EYES)
    text(im, (72, 2), "QUIÉN ANDA AHÍ", BONE, 2)
    text(im, (72, 26), "WHO GOES THERE", MUTED)
    text(im, (72, 37), "WER IST DA DRAUSSEN", MUTED)
    text(im, (72, 84), "NADIE  SOLO EL VIENTO", (180, 170, 150))
    save(im, OUT / "farmer.png")


def storm():
    """Lightning over the plain; the sheep sleep through it."""
    im = Image.new("RGB", (240, 100), DUSK)
    d = ImageDraw.Draw(im)
    for y in range(0, 64, 5):
        d.line([0, y, 240, y], fill=(30, 22, 46))
    bolt(d, 226, 0, 76, 3)
    bolt(d, 14, 0, 50, 12)
    ground(d, im, 76, seed=9)
    for x in (120, 150, 180):
        sprite(im, (x, 66), SHEEP, {"w": WOOL, "k": (40, 36, 40)}, 2)
        text(im, (x + 10, 46 + (x // 30) % 2 * 3), "Z", MUTED)
    text(im, (36, 0), "TORMENTA", BOLT, 2)
    text(im, (36, 24), "SÜSSE TRÄUME  SCHÄFCHEN", BONE)
    text(im, (12, 84), "SWEET DREAMS  LITTLE SHEEP", (180, 170, 150))
    save(im, OUT / "storm.png")


if __name__ == "__main__":
    specimen()
    sheep()
    farmer()
    storm()
