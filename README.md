# Anomancer

> Cut from old menu buttons and lit by lightning,
> seven pixels of serif stand along the line like fence posts at midnight.
> They count sheep in Spanish, lose them in German,
> and keep to capitals, because something out there is listening.

![ANOMANCER over a stormy plain: the alphabet, ÁÉÍÓÚ ÜÑ ÄÖ ¡ ¿, LA NOCHE MÁS OSCURA DEL AÑO, ÄNDERN ÖFFNEN MENÜ PUNKTESTÄNDE](specimen.png)

![CUÁNTAS OVEJAS: sheep jumping a fence, one dark shape with red eyes among them. UNA DOS TRES Y ÄRGER IM STALL](specimens/sheep.png)

![QUIÉN ANDA AHÍ: a farmer with a shotgun by a lit farmhouse, two red eyes in the dark. NADIE SOLO EL VIENTO](specimens/farmer.png)

![TORMENTA: lightning over the plain, SÜSSE TRÄUME SCHÄFCHEN, three sheep asleep](specimens/storm.png)

**Español:** Anomancer es la fuente de los menús de La Leyenda del Chupacabra: mayúsculas
con serifa de 7 píxeles, con Á É Í Ó Ú Ü Ñ ¡ ¿ y Ä Ö, libre bajo la SIL Open Font License.

## What it is

Anomancer is the menu font of *La Leyenda del Chupacabra*, the pixel serif its
PRESS START, OPTIONS and SCORE were drawn in, now a font file:

- **A–Z**, capitals 7 pixels tall, most 6 to 8 pixels wide.
- **Á É Í Ó Ú Ü Ñ ¡ ¿** for Spanish and **Ä Ö Ü** for German, their accents in
  three rows of headroom above the capitals.
- **Lowercase isn't drawn**: a–z, á é í ó ú ü ñ ä ö map to the capitals, so any
  text comes out in capitals.

It has no digits and no punctuation besides ¡ and ¿ (no . , : ! ?), as the game
never needed them.

## Metrics

| | Font units | Pixels |
| --- | --- | --- |
| Units per em | 1000 | 10 (one pixel = 100 units) |
| Cap height | 700 | 7 |
| Accent headroom | 700 to 1000 | 3 rows above the capitals |
| Ascent / descent / line gap | 1000 / 300 / 0 | 10 / 3 / 0 |
| Advance | glyph width + 100 | a 1-pixel gap between letters |
| Space | 400 | 5 blank pixels between words |

## Using it as a pixel font

- Draw it at **10 px or a multiple of it** (20, 30, 40…). At 10 px one font pixel
  is one screen pixel.
- Turn **antialiasing and hinting off**, and use **nearest filtering** when the
  text is drawn into a texture that gets scaled.
- Put text at **whole-pixel positions**.

In Godot, import the TTF with Antialiasing *None*, Hinting *None* and Subpixel
Positioning *Disabled*. In a browser:

```css
@font-face { font-family: Anomancer; src: url(Anomancer.woff2) format("woff2"); }
.menu { font: 20px/26px Anomancer; -webkit-font-smoothing: none; font-smooth: never; }
```

## Files

| File | What |
| --- | --- |
| `fonts/Anomancer.ttf`, `fonts/Anomancer.woff2` | The font, as pixel outlines |
| `fonts/Anomancer-sheet.png` | Every glyph, at 4× |
| `src/glyphs.txt` | Every glyph as rows of `#` and `.` |

To rebuild:

```sh
python3 -m venv .venv && .venv/bin/pip install fonttools brotli pillow freetype-py
.venv/bin/python build.py            # fonts/, checked by rendering every glyph from the TTF
.venv/bin/python specimens/make.py   # specimen.png and specimens/, rendered from the TTF
```

## License

Anomancer is licensed under the [SIL Open Font License, Version 1.1](OFL.txt)
(FAQ: <https://openfontlicense.org>). You can use it in games and other software,
commercial or not, embed it, modify it and redistribute it; you can't sell the
font on its own. Include `OFL.txt` when you ship it, or credit it like this:

```
Font: Anomancer (https://github.com/explodi/anomancer)
Copyright (c) explodi
This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is available with a FAQ at: https://openfontlicense.org
```

The build scripts are offered under the same license.
