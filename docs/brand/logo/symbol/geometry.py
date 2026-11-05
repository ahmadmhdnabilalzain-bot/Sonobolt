"""Sonobolt symbols: exact geometry on a 96 x 96 unit artboard, plus tuned, outlined wordmarks.

Every symbol is a filled path computed here from its stated construction. Wordmarks need
fontTools, skia-pathops and the OFL font files in SONOBOLT_FONT_DIR; see README.md.
"""
import math
import os

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
import pathops

FONT_DIR = os.environ.get("SONOBOLT_FONT_DIR", "fonts")


def n(x):
    return str(int(round(x))) if abs(x - round(x)) < 5e-4 else ("%.3f" % x).rstrip("0").rstrip(".")


def pt(p):
    return f"{n(p[0])} {n(p[1])}"


def rot180(p):
    return (96 - p[0], 96 - p[1])


# Quadrant: two opposite quadrants of a radius-48 platter, each slid 12 units along the
# shared diameter. Neck = ledge = 24. Every corner lands on a 12-unit grid.
QUADRANT = "M60 0A48 48 0 0 0 12 48H36V96A48 48 0 0 0 84 48H60Z"
QUADRANT_TOP = "M60 0A48 48 0 0 0 12 48H60Z"
QUADRANT_BOTTOM = "M36 96A48 48 0 0 0 84 48H60V47.7H36Z"  # 0.3 overlap hides the join while moving

TAPER_HI, TAPER_TIP, TAPER_SLOPE = 24.0, 16.0, 0.25


def taper_points(hi=TAPER_HI, tip_x=TAPER_TIP, slope=TAPER_SLOPE, R=48.0, c=48.0):
    """Taper: a radius-48 platter with two crossfade tapers cut in from opposite sides.
    Each taper has a flat edge at y=24, a tip at x=16 and a second edge falling 1 in 4."""
    p1 = (c + math.sqrt(R * R - (c - hi) ** 2), hi)
    t1 = (tip_x, hi)
    a = 1 + slope * slope
    k = hi - slope * tip_x - c
    b = 2 * (slope * k - c)
    d = c * c + k * k - R * R
    x = (-b + math.sqrt(b * b - 4 * a * d)) / (2 * a)
    return p1, t1, (x, hi + slope * (x - tip_x))


def taper():
    p1, t1, p3 = taper_points()
    p4, t2, p5 = rot180(p1), rot180(t1), rot180(p3)
    return f"M{pt(p1)}L{pt(t1)}L{pt(p3)}A48 48 0 0 1 {pt(p4)}L{pt(t2)}L{pt(p5)}A48 48 0 0 1 {pt(p1)}Z"


def taper_wedges():
    """The two cuts as polygons running past the rim, for the reveal animation."""
    _, t1, _ = taper_points()
    a, b = (112, TAPER_HI), (112, TAPER_HI + (112 - TAPER_TIP) * TAPER_SLOPE)
    return (f"M{pt(a)}L{pt(t1)}L{pt(b)}Z",
            f"M{pt(rot180(a))}L{pt(rot180(t1))}L{pt(rot180(b))}Z")


# Seam: a radius-12 tile split by one 8-unit channel, point-symmetric about the centre.
SEAM_LINE = [(96, 24), (24, 36), (72, 60), (0, 72)]
SEAM_W = 8.0
SEAM_R = 12


def _offset(a, b, d):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    return (a[0] + nx * d, a[1] + ny * d), (b[0] + nx * d, b[1] + ny * d)


def _meet(l1, l2):
    (x1, y1), (x2, y2) = l1
    (x3, y3), (x4, y4) = l2
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    u, v = x1 * y2 - y1 * x2, x3 * y4 - y3 * x4
    return ((u * (x3 - x4) - (x1 - x2) * v) / den, (u * (y3 - y4) - (y1 - y2) * v) / den)


def seam_points():
    s = [_offset(SEAM_LINE[i], SEAM_LINE[i + 1], SEAM_W / 2) for i in range(3)]
    return (_meet(s[0], ((96, 0), (96, 96))), _meet(s[0], s[1]), _meet(s[1], s[2]),
            _meet(s[2], ((0, 0), (0, 96))))


def seam_piece_a(r=SEAM_R):
    a, m1, m2, b = seam_points()
    return (f"M{pt(a)}V{r}A{r} {r} 0 0 0 {96 - r} 0H{r}A{r} {r} 0 0 0 0 {r}V{n(b[1])}"
            f"L{pt(m2)}L{pt(m1)}Z")


def seam_piece_b(r=SEAM_R):
    a, m1, m2, b = [rot180(p) for p in seam_points()]
    return (f"M{pt(a)}V{96 - r}A{r} {r} 0 0 0 {r} 96H{96 - r}A{r} {r} 0 0 0 96 {96 - r}V{n(b[1])}"
            f"L{pt(m2)}L{pt(m1)}Z")


def seam():
    return seam_piece_a() + seam_piece_b()


def seam_channel():
    a, m1, m2, b = seam_points()
    c = [rot180(p) for p in (a, m1, m2, b)]
    return f"M{pt(a)}L{pt(m1)}L{pt(m2)}L{pt(b)}L{pt(c[0])}L{pt(c[1])}L{pt(c[2])}L{pt(c[3])}Z"


def ripple(s=24, r0=20, r1=30, R=48):
    """Ripple: Quadrant's silhouette as a core and one wavefront. Radii 20 and 30 to 48."""
    a, b = 48 + s / 2, 48 - s / 2
    return (f"M{n(a)} {48 - r0}A{r0} {r0} 0 0 0 {n(a - r0)} 48H{n(b)}V{48 + r0}"
            f"A{r0} {r0} 0 0 0 {n(b + r0)} 48H{n(a)}Z"
            f"M{n(a)} {48 - R}A{R} {R} 0 0 0 {n(a - R)} 48H{n(a - r1)}A{r1} {r1} 0 0 1 {n(a)} {48 - r1}Z"
            f"M{n(b)} {48 + R}A{R} {R} 0 0 0 {n(b + R)} 48H{n(b + r1)}A{r1} {r1} 0 0 1 {n(b)} {48 + r1}Z")


# Break: one slash of slope 1:2, broken at the centre and offset by 4 units either way.
BREAK = "M46 0H78L54 46H22ZM42 50H74L50 96H18Z"
# Cycle: one filled sine cycle. Two radius-32 half discs on one axis, 32 units apart.
CYCLE = "M0 48A32 32 0 0 1 64 48H96A32 32 0 0 1 32 48Z"

SYMBOLS = {
    "quadrant": dict(name="Quadrant", d=QUADRANT, bbox=(12, 0, 84, 96), grid=12),
    "taper": dict(name="Taper", d=taper(), bbox=(0, 0, 96, 96), grid=8),
    "seam": dict(name="Seam", d=seam(), bbox=(0, 0, 96, 96), grid=6),
    "ripple": dict(name="Ripple", d=ripple(), bbox=(12, 0, 84, 96), grid=12),
    "break": dict(name="Break", d=BREAK, bbox=(18, 0, 78, 96), grid=2),
    "cycle": dict(name="Cycle", d=CYCLE, bbox=(0, 16, 96, 80), grid=16),
}


# ---- wordmarks ---------------------------------------------------------------------------

def _glyph_path(font, name):
    gs = font.getGlyphSet()
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(rec)
    p = pathops.Path()
    rec.replay(p.getPen(glyphSet=gs))
    p.simplify(fix_winding=True)
    return p


def _poly(*pts):
    p = pathops.Path()
    pen = p.getPen()
    pen.moveTo(pts[0])
    for q in pts[1:]:
        pen.lineTo(q)
    pen.closePath()
    return p


def _minus(p, q):
    return pathops.op(p, q, pathops.PathOp.DIFFERENCE)


def wordmark(cfg, text="Sonobolt"):
    """Cap height is always 48 units; caps top at y=0, baseline at y=48."""
    font = TTFont(os.path.join(FONT_DIR, cfg["file"]))
    if cfg.get("axes"):
        font = instancer.instantiateVariableFont(font, cfg["axes"])
    cm, gs = font.getBestCmap(), font.getGlyphSet()
    cap, xh = font["OS/2"].sCapHeight, font["OS/2"].sxHeight
    edit = cfg.get("edit", lambda ch, path, m: path)
    x, out, prev = 0.0, pathops.Path(), None
    for ch in text:
        name = cm[ord(ch)]
        if prev:
            x += cfg.get("kern", {}).get(prev + ch, 0)
        path = edit(ch, _glyph_path(font, name), dict(cap=cap, xh=xh))
        path.draw(TransformPen(out.getPen(), (1, 0, 0, 1, x, 0)))
        x += gs[name].width + cfg.get("track", 0)
        prev = ch
    out.simplify(fix_winding=True)
    b, scale = out.bounds, 48.0 / cap
    sp = SVGPathPen(None, ntos=lambda v: n(round(v, 2)))
    out.draw(TransformPen(sp, (scale, 0, 0, -scale, -b[0] * scale, cap * scale)))
    return dict(d=sp.getCommands(), w=(b[2] - b[0]) * scale, x=xh * scale,
                top=(cap - b[3]) * scale, bottom=(cap - b[1]) * scale)


def _archivo(ch, p, m):
    x0, y0, x1, y1 = p.bounds
    if ch in "bl":  # flat skyline: ascenders trimmed to cap height
        p = _minus(p, _poly((x0 - 5, m["cap"]), (x1 + 5, m["cap"]), (x1 + 5, y1 + 5), (x0 - 5, y1 + 5)))
    return p


def _angle_cut(slope):
    def f(ch, p, m):
        if ch in "blt":
            x0, y0, x1, y1 = p.bounds
            top = m["cap"] if ch != "t" else y1
            p = _minus(p, _poly((x0 - 5, top), (x1 + 5, top - slope * (x1 + 10 - x0)),
                                (x1 + 5, y1 + 50), (x0 - 5, y1 + 50)))
        return p
    return f


WORDMARKS = {
    "quadrant": dict(file="Archivo.ttf", axes={"wdth": 125, "wght": 560}, track=6, edit=_archivo,
                     kern={"So": 6, "on": 4, "no": 6, "ob": 4, "bo": 2, "ol": 4, "lt": -8},
                     font="Archivo", copyright="The Archivo Project Authors",
                     tuned="wdth 125, wght 560; hand kerned; b and l trimmed to cap height"),
    "taper": dict(file="Sora.ttf", axes={"wght": 460}, track=4, edit=_angle_cut(0.25),
                  kern={"So": 4, "on": 2, "no": 4, "ob": 2, "ol": 12, "lt": -2},
                  font="Sora", copyright="The Sora Project Authors",
                  tuned="wght 460; hand kerned; tops of b, l and t cut at the mark's 1-in-4 taper"),
    "seam": dict(file="Saira.ttf", axes={"wdth": 125, "wght": 520}, track=8, edit=_angle_cut(0.21),
                 kern={"So": 2, "lt": -6},
                 font="Saira", copyright="The Saira Project Authors",
                 tuned="wdth 125, wght 520; hand kerned; tops of b, l and t cut at the seam's first angle"),
}
