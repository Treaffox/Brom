"""Zu kurze Oberlängen: der Schaft von t und Verwandten reicht bis zur Höhe von l.

Geist zeichnet das t absichtlich kürzer als b d h k l (Regular 654 gegen 710). Bei Brom soll es gleich
hoch sein. Gleiches gilt für ʈ ʦ ʨ ȶ, ψ, ѣ und ҍ, deren Schaft ebenfalls bei rund 650
endet. Die zwei Punkte an der flachen Schaftoberkante rücken auf die Höhe von l, entlang der Neigung.
Komposita (ţ ț ŧ ƫ ѱ …) übernehmen das; Akzente über dem Schaft (ṫ ẗ) steigen um dieselbe Strecke.
"""
import math

# Zeichen mit eigener Schaftkontur (per Unicode gesucht) und Teilglyphen ohne Codepoint
CODEPOINTS = (0x74, 0x288, 0x2A6, 0x2A8, 0x3C8, 0x463, 0x48D)
PART_NAMES = ("_part.tcurl_base",)


def raise_short_stems(font, italic_angle=0.0):
    """Gibt {Glyphname: (alte Oberkante, neue Oberkante)} der angehobenen Glyphen zurück."""
    tan = math.tan(math.radians(-italic_angle)) if italic_angle else 0.0
    if "l" not in font:
        return {}
    target = font["l"].getBounds(font)[3]
    u2n = {u: g.name for g in font for u in g.unicodes}
    names = [u2n[cp] for cp in CODEPOINTS if cp in u2n] + [n for n in PART_NAMES if n in font]
    old = {g.name: g.getBounds(font) for g in font}
    raised = {}
    for name in names:
        g = font[name]
        if not g.contours:
            continue
        top = max(p.y for c in g.contours for p in c.points)
        if top >= target:
            continue
        pts = [p for c in g.contours for p in c.points if p.y >= top - 1]
        if len(pts) != 2 or any(p.type != "line" for p in pts):
            continue  # kein einfacher flacher Schaft
        d = target - top
        for p in pts:
            p.x = round(p.x + tan * d)
            p.y = target
        for a in g.anchors:
            if abs(a.y - top) <= 3:
                a.x = round(a.x + tan * d)
                a.y = target
        raised[name] = (top, target)

    # Akzente über dem angehobenen Schaft mit nach oben
    for g in font:
        comps = list(g.components)
        bases = [c for c in comps if c.baseGlyph in raised]
        if not bases:
            continue
        for m in comps:
            if m.baseGlyph in raised or m.baseGlyph not in old or old[m.baseGlyph] is None:
                continue
            mb = old[m.baseGlyph]
            xx, xy, yx, yy, dx, dy = m.transformation
            for b in bases:
                otop, ntop = raised[b.baseGlyph]
                bb = old[b.baseGlyph]
                bx = b.transformation[4]
                if mb[3] * yy + dy < otop - 20:
                    continue  # Marke reicht nicht bis zur Schaftoberkante (Strich, Haken, Cedille unten)
                if mb[2] + dx <= bb[0] + bx or mb[0] + dx >= bb[2] + bx:
                    continue  # steht nicht über dem Buchstaben
                shift = ntop - otop
                m.transformation = (xx, xy, yx, yy, dx + round(tan * shift), dy + shift)
                break
    return raised
