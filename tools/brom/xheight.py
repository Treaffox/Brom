"""Niedrigere x-Höhe.

Die Kleinbuchstaben werden senkrecht umgeformt, die Oberlänge (Höhe von l) bleibt:

    y <= 0             : unverändert (Unterlängen, Überschwinger unter der Grundlinie)
    0 < y <= x-Höhe    : y × (neue x-Höhe / alte x-Höhe)
    x-Höhe < y <= Ober.: neue x-Höhe + (y − alte x-Höhe) × Streckung
    y > Oberlänge      : unverändert

So bleiben Grundlinie und Oberlänge stehen, nur der Rumpf wird niedriger. Die Schäfte von b d h k l
werden dabei entsprechend länger, die Querstriche unter der x-Höhe rund 4 % dünner. Kursive: entneigt
gerechnet (x' = x + tan × (f(y) − y)), damit die Neigung gleich bleibt.

Betroffen sind Glyphen, deren Basis (Name vor dem ersten Punkt) ein Kleinbuchstabe (Ll) ist, außer
Hoch-/Tiefgestelltem, Zähler/Nenner und eingekreisten/eckigen Formen. Zusammengesetzte Zeichen
(ä á ǻ …) übernehmen die neuen Buchstaben als Komponenten. Akzente auf Kleinbuchstaben rücken um
dieselbe Strecke mit nach unten, Akzente auf Versalien und unter der Grundlinie bleiben, ebenso die
Punkte von i, ä, ö, ü … (die setzt dots.fit_dot_heights).
"""
import math
import unicodedata

from .dots import ACCENT_DOT

EXCLUDED_SUFFIXES = {"sups", "subs", "numr", "dnom", "circled", "squared", "blackCircled", "case"}
LETTER_CATS = {"Ll", "Lu", "Lt", "Lo"}


def _codepoint_category(font, name):
    g = font[name]
    cp = g.unicodes[0] if g.unicodes else None
    if cp is None:
        base = name.split(".")[0]
        if base in font and font[base].unicodes:
            cp = font[base].unicodes[0]
    if cp is None:
        return None
    try:
        return unicodedata.category(chr(cp))
    except ValueError:
        return None


def is_lowercase(font, name):
    parts = name.split(".")
    if set(parts[1:]) & EXCLUDED_SUFFIXES:
        return False
    return _codepoint_category(font, name) == "Ll"


def is_mark(font, name):
    """Akzent/Zeichen statt Buchstabe (Komponente eines zusammengesetzten Zeichens)."""
    cat = _codepoint_category(font, name)
    if cat is None:
        return "comb" in name or "tonos" in name or name.startswith(("acute", "grave", "caron", "circumflex",
                                                                    "tilde", "macron", "breve", "ring", "hook"))
    return cat not in LETTER_CATS


def _mapper(xo, xn, asc):
    k_low = xn / xo
    k_up = (asc - xn) / (asc - xo)

    def f(y):
        if y <= 0 or y >= asc:
            return y
        if y <= xo:
            return y * k_low
        return xn + (y - xo) * k_up
    return f


def lower_xheight(font, drop, italic_angle=0.0):
    """Senkt die x-Höhe des Masters um drop Einheiten. Gibt die Zahl der geänderten Glyphen zurück."""
    tan = math.tan(math.radians(-italic_angle)) if italic_angle else 0.0
    xo = font["x"].getBounds(font)[3]  # flache Oberkante des x
    asc = font["l"].getBounds(font)[3]
    xn = xo - drop
    f = _mapper(xo, xn, asc)
    old = {g.name: g.getBounds(font) for g in font}
    n = 0

    # 1) Buchstaben mit eigenen Konturen
    mapped = set()
    for g in font:
        if not is_lowercase(font, g.name) or not g.contours:
            continue
        for c in g.contours:
            for p in c.points:
                y2 = f(p.y)
                p.x = round(p.x + tan * (y2 - p.y))
                p.y = round(y2)
        for a in g.anchors:
            y2 = f(a.y)
            a.x = round(a.x + tan * (y2 - a.y))
            a.y = round(y2)
        mapped.add(g.name)
        n += 1

    # 2) Zusammengesetzte Zeichen: Akzente über Kleinbuchstaben um dieselbe Strecke nach unten
    done = set()

    def visit(name):
        nonlocal n
        if name in done:
            return
        done.add(name)
        g = font[name]
        for c in g.components:
            if c.baseGlyph in font:
                visit(c.baseGlyph)
        if not g.components:
            return
        bases = [c for c in g.components if not is_mark(font, c.baseGlyph)]
        marks = [c for c in g.components if is_mark(font, c.baseGlyph)]
        changed = False
        top_shift = 0
        for m in marks:
            if ACCENT_DOT.match(m.baseGlyph):
                continue  # Punkte setzt fit_dot_heights
            mb = old.get(m.baseGlyph)
            if mb is None:
                continue
            xx, xy, yx, yy, dx, dy = m.transformation
            if mb[3] * yy + dy < 0.5 * xo:
                continue  # Marke unter der Grundlinie (Punkt unten, Cedille, Ogonek)
            # Welcher Buchstabe steht unter der Marke?
            x0, x1 = mb[0] + dx, mb[2] + dx
            under = []
            for b in bases:
                bb = old.get(b.baseGlyph)
                nb = font[b.baseGlyph].getBounds(font)
                if bb is None or nb is None:
                    continue
                bx = b.transformation[4]
                if bb[2] + bx <= x0 or bb[0] + bx >= x1:
                    continue
                under.append((bb[3] + b.transformation[5], nb[3] - bb[3]))
            if not under:
                under = [(old[b.baseGlyph][3], font[b.baseGlyph].getBounds(font)[3] - old[b.baseGlyph][3])
                         for b in bases if old.get(b.baseGlyph) and font[b.baseGlyph].getBounds(font)]
            if not under:
                continue
            shift = round(max(under)[1])
            if shift == 0:
                continue
            m.transformation = (xx, xy, yx, yy, dx + round(tan * shift), dy + shift)
            top_shift = min(top_shift, shift)
            changed = True
        if changed and g.anchors:
            for a in g.anchors:
                if a.y > 0.5 * xo:
                    a.x = round(a.x + tan * top_shift)
                    a.y = round(a.y + top_shift)
        n += changed

    for g in list(font):
        visit(g.name)

    # 3) Maße
    font.info.xHeight = xn
    blues = list(font.info.postscriptBlueValues or [])
    if len(blues) == 6:  # [-Überschwinger, 0, x-Höhe, x-Höhe+Überschwinger, Oberlänge, Oberlänge+Überschwinger]
        blues[2] = xn
        blues[3] = round(f(xo + (blues[3] - blues[2] if blues[3] > blues[2] else 12)))
        blues[3] = max(blues[3], xn + 1)
        font.info.postscriptBlueValues = blues
    return n
