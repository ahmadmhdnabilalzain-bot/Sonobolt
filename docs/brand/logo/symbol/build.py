"""Writes logos/*.svg and board.html from geometry.py.

Run: SONOBOLT_FONT_DIR=<dir with the OFL fonts> python build.py [<dir with tiny PNGs>]
"""
import base64
import html
import io
import os
import sys
import xml.etree.ElementTree as ET

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

import geometry as g

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "logos")
TINY = sys.argv[1] if len(sys.argv) > 1 else None

INK, WHITE = "#000000", "#FFFFFF"
ANODE = "#074029"  # oklch(0.33 0.07 160): anodised green. White on it is 11.8:1.
FINALS = ["quadrant", "taper", "seam"]
WORD = {k: g.wordmark(c) for k, c in g.WORDMARKS.items()}

COPY = {
    "quadrant": dict(
        idea="A platter loses two quadrants; the two left slide along their diameter until they lock. That slide is the handover.",
        grid="96-unit square on a 12-unit grid. Two quadrants, radius 48, centres 24 apart. Neck and ledge both 24. Corners land on whole pixels at 16, 24, 32 and 64 px.",
        why="The arcs are also the crossfade law: equal-power gains obey a² + b² = 1, a quarter circle.",
        motion="The quadrants start as one platter and slide 12 units into the bolt. One step, 0.7 s.",
        readings=[
            ("Doubled", "Two side by side start to read as paired bolts. Never repeat it in a row or a pattern."),
            ("First read", "People may see a bolt before an S. The wordmark carries the name until the mark is known."),
            ("Round crop", "A bolt in a circle has fascist-era and party-political precedents. The domes keep this far from a jagged flash, but keep the round avatar plain and have it checked."),
            ("Arabic", "No letter reading found by me. A native reader should confirm."),
        ],
        alike="Nearest I know of: two-part bolts such as Supabase's. Rounded backs and vertical faces keep it apart.",
    ),
    "taper": dict(
        idea="A jog wheel with two crossfade tapers cut in from opposite sides. What is left is an S.",
        grid="96-unit square on an 8-unit grid. Disc radius 48. Flat cut edges at y=24 and y=72, tips at x=16 and x=80, second edges falling 1 in 4.",
        why="One outgoing fade, one incoming: the shape of a transition, made by removing material as a lathe would.",
        motion="The two cuts slide in from outside the rim and stop at their tips. One step, 0.7 s.",
        readings=[
            ("Doubled", "Two side by side spell a literal SS. Never repeat it in a row. The curves and disc keep it away from runes."),
            ("Sideways", "Turned 90 degrees it loses the S and looks like a sliced disc, so it can spin on a jog wheel but should rest upright."),
            ("Arabic", "No letter reading found by me. A native reader should confirm."),
        ],
        alike="Most crowded of the three: S on a disc. Check against Shazam, SEAT, Seagate, and Beats for the disc-plus-letter format.",
    ),
    "seam": dict(
        idea="Two machined blocks meet at the handover. The gap between them is the bolt and the S.",
        grid="96-unit square on a 6-unit grid. Corner radius 12. Channel 8 wide, centreline (96,24), (24,36), (72,60), (0,72).",
        why="It needs no invented shape: one line cut through a plate, as on a hardware panel.",
        motion="The blocks start closed and part by 8 units, opening the seam. One step, 0.7 s.",
        readings=[
            ("Sideways", "Turned 90 degrees the zigzag steepens toward a Sig rune. It must never rotate, so it cannot spin on a jog wheel."),
            ("Round crop", "Cropped to a circle it reads as a bolt in a disc: close to Opel and to fascist flash-and-circle marks. So only the iOS icon runs full bleed; Android and the avatar keep the tile inside the circle."),
            ("Doubled", "Two side by side make parallel zigzags. Never repeat it. It is the mark I would watch most closely."),
            ("At 16 px", "The channel goes grey. It would need a wider small-size cut."),
        ],
        alike="Bolt in a square is a common icon. Check Opel and general bolt-in-tile registrations.",
    ),
}

SIX = [
    ("quadrant", "Two quadrants of a platter slide until they lock: bolt and S from one circle.", "Finalist. The pick."),
    ("taper", "A jog wheel cut by two crossfade tapers leaves an S.", "Finalist."),
    ("seam", "One cut through a plate. The gap is the bolt.", "Finalist."),
    ("ripple", "Quadrant's silhouette built from a core and a wavefront: a bolt made of sound.", "Cut. Mushy at 16 px and reads as a Wi-Fi fan."),
    ("break", "One slash, broken once and offset: a bolt in two strokes.", "Cut. When the gap closes at small sizes it nears a Sig rune. I would not defend it."),
    ("cycle", "One filled sine cycle: two half discs on one axis.", "Cut. Clean, but wide and low, with no bolt and no S. Weak on a square icon."),
]

CUT_EARLY = ("Dropped before the six: a concave Transient fin (reads as the AI sparkle), a barred S on a rim "
             "(reads as a fish and nears AlphaTheta's swirl), a bolt-shaped cut in a disc (Opel, and fascist "
             "flash-and-circle marks), a stepped Cam disc (Pac-Man), and two plain stroke S shapes with no idea in them.")


# ---- SVG files -------------------------------------------------------------------------

def doc(w, h, body, title, desc=""):
    d = f"<desc>{html.escape(desc)}</desc>" if desc else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g.n(w)} {g.n(h)}" role="img">'
            f"<title>{html.escape(title)}</title>{d}{body}</svg>\n")


def sym(key, x, y, h, fill):
    s = h / 96
    return f'<path fill="{fill}" transform="translate({g.n(x)} {g.n(y)}) scale({g.n(s)})" d="{g.SYMBOLS[key]["d"]}"/>'


def word(key, x, y, cap, fill):
    s = cap / 48
    return f'<path fill="{fill}" transform="translate({g.n(x)} {g.n(y)}) scale({g.n(s)})" d="{WORD[key]["d"]}"/>'


LOCK = {"quadrant": (84, 22), "taper": (78, 26), "seam": (76, 26)}  # symbol height, gap (cap = 48)


def horizontal(key, fill, wfill=None, pad=0):
    sh, gap = LOCK[key]
    b = g.SYMBOLS[key]["bbox"]
    s = sh / 96
    sw = (b[2] - b[0]) * s
    w = WORD[key]
    W = sw + gap + w["w"]
    x0 = pad
    H = sh + 2 * pad
    y_sym = pad
    y_word = pad + (sh - 48) / 2
    body = sym(key, x0 - b[0] * s, y_sym, sh, fill) + word(key, x0 + sw + gap, y_word, 48, wfill or fill)
    return W + 2 * pad, H, body


def stacked(key, fill, pad=0):
    w = WORD[key]
    b = g.SYMBOLS[key]["bbox"]
    sh, gap, cap = 128, 28, 40
    s = sh / 96
    ww = w["w"] * cap / 48
    W = ww + 2 * pad
    body = sym(key, W / 2 - 48 * s, pad, sh, fill) + word(key, pad, pad + sh + gap, cap, fill)
    return W, pad * 2 + sh + gap + cap + 2, body


def icon_mark(key, size, fg, ground):
    """A full-bleed square icon. Seam's channel runs edge to edge; others sit centred."""
    if key == "seam":
        s = size / 96
        return (f'<rect width="{size}" height="{size}" fill="{ground}"/>'
                f'<path fill="{fg}" transform="scale({g.n(s)})" d="{g.seam_channel()}"/>')
    h = size * (0.60 if key == "quadrant" else 0.58)
    return f'<rect width="{size}" height="{size}" fill="{ground}"/>' + sym(key, (size - h) / 2, (size - h) / 2, h, fg)


def avatar_mark(key, size, fg, ground):
    h = size * (0.58 if key == "quadrant" else 0.56 if key == "taper" else 0.5)
    return f'<rect width="{size}" height="{size}" fill="{ground}"/>' + sym(key, (size - h) / 2, (size - h) / 2, h, fg)


def write_logos():
    os.makedirs(OUT, exist_ok=True)
    for key, s in g.SYMBOLS.items():
        name = f"explore-{key}.svg"
        open(os.path.join(OUT, name), "w", encoding="utf-8").write(
            doc(96, 96, f'<path fill="{INK}" d="{s["d"]}"/>', f"Sonobolt symbol exploration: {s['name']}",
                "96 by 96 unit artboard. Concept only, not cleared for use."))
    for key in FINALS:
        name = g.SYMBOLS[key]["name"]
        W = WORD[key]
        files = {
            "symbol": doc(96, 96, f'<path fill="{INK}" d="{g.SYMBOLS[key]["d"]}"/>', f"Sonobolt {name} symbol"),
            "wordmark": doc(W["w"], W["bottom"] - W["top"],
                            word(key, 0, -W["top"], 48, INK), f"Sonobolt wordmark for {name}"),
        }
        w, h, b = horizontal(key, INK)
        files["horizontal"] = doc(w, h, b, f"Sonobolt {name} horizontal lockup")
        w, h, b = stacked(key, INK)
        files["stacked"] = doc(w, h, b, f"Sonobolt {name} stacked lockup")
        w, h, b = horizontal(key, INK)
        files["mono-black"] = doc(w, h, b, f"Sonobolt {name} mono black")
        w, h, b = horizontal(key, WHITE)
        files["mono-white"] = doc(w, h, b, f"Sonobolt {name} mono white (transparent ground)")
        w, h, b = horizontal(key, WHITE, pad=48)
        files["reversed"] = doc(w, h, f'<rect width="{g.n(w)}" height="{g.n(h)}" fill="{ANODE}"/>' + b,
                                f"Sonobolt {name} reversed")
        files["app-ios"] = doc(1024, 1024, icon_mark(key, 1024, WHITE, ANODE),
                               f"Sonobolt {name} iOS icon, square; the store applies the mask")
        files["app-android"] = doc(108, 108, avatar_mark(key, 108, WHITE, ANODE),  # launchers may crop to a circle
                                   f"Sonobolt {name} Android adaptive icon, 108 dp canvas with the mark inside the 66 dp safe zone")
        if key == "seam":
            r = 400 * 0.25
            body = f'<rect width="400" height="400" fill="{ANODE}"/>' + sym(key, r, r, 200, WHITE)
            files["avatar"] = doc(400, 400, body, f"Sonobolt {name} avatar; the tile stays inside the circle crop")
        else:
            files["avatar"] = doc(400, 400, avatar_mark(key, 400, WHITE, ANODE), f"Sonobolt {name} social avatar")
        for suffix, text in files.items():
            open(os.path.join(OUT, f"{key}-{suffix}.svg"), "w", encoding="utf-8").write(text)
    for fn in os.listdir(OUT):
        root = ET.parse(os.path.join(OUT, fn)).getroot()
        tags = {e.tag.split("}")[1] for e in root.iter()}
        assert tags <= {"svg", "title", "desc", "path", "rect"}, (fn, tags)  # no text, no gradients


# ---- board -----------------------------------------------------------------------------

def board_font(wght):
    font = TTFont(os.path.join(g.FONT_DIR, "Archivo.ttf"))
    font = instancer.instantiateVariableFont(font, {"wdth": 100, "wght": wght})
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "tnum", "liga"]
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=list(range(0x20, 0x7F)) + [0xB2, 0xD7, 0x2013, 0x2019])
    sub.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def sprite():
    out = []
    for key, s in g.SYMBOLS.items():
        out.append(f'<symbol id="m-{key}" viewBox="0 0 96 96"><path fill="currentColor" d="{s["d"]}"/></symbol>')
    for key in FINALS:
        w, h, b = horizontal(key, "currentColor")
        out.append(f'<symbol id="h-{key}" viewBox="0 0 {g.n(w)} {g.n(h)}">{b}</symbol>')
        w, h, b = stacked(key, "currentColor")
        out.append(f'<symbol id="s-{key}" viewBox="0 0 {g.n(w)} {g.n(h)}">{b}</symbol>')
    return '<svg width="0" height="0" style="position:absolute" aria-hidden="true">' + "".join(out) + "</svg>"


def use(kind, key, height, label=None, width=None, cls=""):
    if kind == "m":
        w = width or height
    else:
        fw, fh, _ = horizontal(key, "x") if kind == "h" else stacked(key, "x")
        w = width or round(height * fw / fh, 2)
    a = f'role="img" aria-label="{html.escape(label)}"' if label else 'aria-hidden="true"'
    return f'<svg class="{cls}" width="{w}" height="{height}" {a}><use href="#{kind}-{key}"/></svg>'


def construction(key):
    lines = []
    if key == "quadrant":
        step = 12
        extra = ('<circle cx="60" cy="48" r="48"/><circle cx="36" cy="48" r="48"/>'
                 '<path d="M0 48H96"/>')
    elif key == "taper":
        step = 8
        p1, t1, p3 = g.taper_points()
        extra = ('<circle cx="48" cy="48" r="48"/>'
                 f'<path d="M0 24H96M0 72H96M{g.n(t1[0]-16)} {g.n(t1[1]-4)}L96 {g.n(24+(96-16)*0.25)}M96 {g.n(76)}'
                 f'L0 {g.n(96-24-(96-16)*0.25)}"/>')
    else:
        step = 6
        pts = " ".join(f"{x},{y}" for x, y in g.SEAM_LINE)
        extra = f'<polyline points="{pts}"/>'
    for i in range(0, 97, step):
        lines.append(f'<path d="M{i} 0V96M0 {i}H96"/>')
    return (f'<svg class="con" viewBox="-6 -6 108 108" role="img" aria-label="Construction of {g.SYMBOLS[key]["name"]}">'
            f'<path fill="currentColor" d="{g.SYMBOLS[key]["d"]}"/>'
            f'<g class="gridl">{"".join(lines)}</g><g class="geo">{extra}</g></svg>')


def anim(key):
    if key == "quadrant":
        inner = (f'<path class="a a-l12" fill="currentColor" d="{g.QUADRANT_TOP}"/>'
                 f'<path class="a a-r12" fill="currentColor" d="{g.QUADRANT_BOTTOM}"/>')
    elif key == "taper":
        up, low = g.taper_wedges()
        inner = (f'<mask id="taper-mask" maskUnits="userSpaceOnUse" x="-1" y="-1" width="98" height="98">'
                 f'<rect x="-1" y="-1" width="98" height="98" fill="#fff"/>'
                 f'<path class="a a-rin" fill="#000" d="{up}"/><path class="a a-lin" fill="#000" d="{low}"/></mask>'
                 f'<circle cx="48" cy="48" r="48" fill="currentColor" mask="url(#taper-mask)"/>')
    else:
        inner = (f'<path class="a a-d5" fill="currentColor" d="{g.seam_piece_a()}"/>'
                 f'<path class="a a-u5" fill="currentColor" d="{g.seam_piece_b()}"/>')
    return (f'<svg class="anim" tabindex="0" viewBox="0 0 96 96" role="img" '
            f'aria-label="{g.SYMBOLS[key]["name"]} animation, replays on hover or tap">{inner}</svg>')


def tiny_img(key, size, tone):
    if not TINY:
        return ""
    path = os.path.join(TINY, f"{key}-{size}-{tone}.png")
    data = base64.b64encode(open(path, "rb").read()).decode()
    z = {16: 6, 24: 4, 32: 3}[size]
    return (f'<figure class="zoom"><img alt="{size} px render enlarged {z} times" src="data:image/png;base64,{data}" '
            f'width="{size * z}" height="{size * z}"><figcaption>{size} px, {z}x</figcaption></figure>')


def sizes(key):
    def row(cls):
        items = "".join(
            f'<figure>{use("m", key, s, f"{s} pixels")}<figcaption>{s}</figcaption></figure>'
            for s in (16, 24, 32, 64, 128))
        return f'<div class="sizes {cls}">{items}</div>'
    # 1:1 window into the 1024 px render, on its most demanding corner
    ox = {"quadrant": -30, "taper": -560, "seam": -30}[key]
    oy = {"quadrant": -350, "taper": -150, "seam": -300}[key]
    crop = (f'<figure class="crop"><div class="window">'
            f'<svg width="1024" height="1024" style="transform:translate({ox}px,{oy}px)" aria-hidden="true"><use href="#m-{key}"/></svg>'
            f'</div><figcaption>1024 px, one-to-one crop</figcaption></figure>')
    zooms = "".join(tiny_img(key, s, "w") for s in (16, 24, 32))
    return f'<div class="sizerows">{row("on-white")}{row("on-black")}</div><div class="zoomrow">{zooms}{crop}</div>'


def faceplate(key):
    knob = '<span class="knob"></span>'
    return f'''<div class="plate" role="img" aria-label="{g.SYMBOLS[key]["name"]} printed on a mock hardware faceplate">
  <i class="screw tl"></i><i class="screw tr"></i><i class="screw bl"></i><i class="screw br"></i>
  <div class="print">{use("h", key, 14)}</div>
  <div class="jog"><div class="platter"><div class="hub">{use("m", key, 34)}</div></div></div>
  <div class="ctrl"><div class="knobs">{knob * 4}</div><div class="fader"><i></i></div><div class="lab"><span>Hi</span><span>Mid</span><span>Low</span><span>Filter</span></div></div>
  <div class="ctrl"><div class="knobs">{knob * 4}</div><div class="fader"><i class="b"></i></div><div class="lab"><span>Hi</span><span>Mid</span><span>Low</span><span>Filter</span></div></div>
</div>'''


def ui_header(key):
    return f'''<div class="ui" role="img" aria-label="{g.SYMBOLS[key]["name"]} in a dark pro-audio app header">
  <div class="brand">{use("h", key, 20)}</div>
  <div class="deck"><b>A</b><span>Halcyon Drive</span><em>124.00</em></div>
  <div class="deck"><b>B</b><span>Second Light</span><em>124.02</em></div>
  <div class="master"><span>Handover in</span><em>0:32</em></div>
</div>'''


def checks(key):
    rows = [("Upright", ""), ("Turned 90", "transform:rotate(90deg)"), ("Mirrored", "transform:scaleX(-1)")]
    cells = "".join(f'<figure><span style="{t};display:block;width:56px;height:56px">{use("m", key, 56)}</span><figcaption>{n}</figcaption></figure>'
                    for n, t in rows)
    cells += f'<figure><span class="dbl">{use("m", key, 56)}{use("m", key, 56)}</span><figcaption>Doubled, test only</figcaption></figure>'
    notes = "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in COPY[key]["readings"])
    return f'<div class="checks">{cells}</div><dl class="notes">{notes}</dl>'


def final_section(key):
    s, c, cfg = g.SYMBOLS[key], COPY[key], g.WORDMARKS[key]
    fw, fh, _ = horizontal(key, "x")
    return f'''
<section class="final" id="{key}">
  <div class="hero">
    <div class="hero-mark">{use("m", key, 420, f"{s['name']} symbol")}</div>
    <div class="hero-text"><h2>{s["name"]}</h2><p class="idea">{c["idea"]}</p><p>{c["why"]}</p>
    <p class="fontnote">Wordmark: {cfg["font"]} (SIL OFL 1.1), {cfg["tuned"]}.</p></div>
  </div>
  <div class="row two">
    <div><h3>Construction</h3>{construction(key)}<p>{c["grid"]}</p></div>
    <div><h3>Lockups</h3>
      <div class="lock">{use("h", key, 84, "Horizontal lockup")}</div>
      <div class="lock">{use("s", key, 200, "Stacked lockup")}</div></div>
  </div>
  <div class="row"><h3>One colour</h3><div class="monos">
      <div class="on-white">{use("h", key, 56, "Mono black")}<small>Mono black</small></div>
      <div class="on-black">{use("h", key, 56, "Mono white")}<small>Mono white</small></div>
      <div class="on-anode">{use("h", key, 56, "Reversed")}<small>Reversed</small></div>
      <div class="on-white symbolonly">{use("m", key, 96, "Symbol alone")}<small>Symbol alone</small></div></div></div>
  <div class="row two">
    <div><h3>Icons</h3><div class="icons">
      <figure><img class="ios" alt="iOS icon with mask" width="128" height="128" src="{data_uri(key + "-app-ios.svg")}"><figcaption>iOS</figcaption></figure>
      <figure><img class="android" alt="Android adaptive icon, circle mask" width="128" height="128" src="{data_uri(key + "-app-android.svg")}"><figcaption>Android</figcaption></figure>
      <figure><img class="avatar" alt="Social avatar" width="128" height="128" src="{data_uri(key + "-avatar.svg")}"><figcaption>Avatar</figcaption></figure>
    </div></div>
    <div><h3>Motion</h3><div class="motion">{anim(key)}<p>{c["motion"]} Hover or tap to replay. Off under reduced motion.</p></div></div>
  </div>
  <div class="row"><h3>Size test</h3>{sizes(key)}</div>
  <div class="row"><h3>On hardware, about 4 mm tall at 100%</h3>{faceplate(key)}</div>
  <div class="row"><h3>In a dark pro-audio header</h3>{ui_header(key)}</div>
  <div class="row"><h3>Accidental readings</h3>{checks(key)}<p class="alike">{c["alike"]}</p></div>
</section>'''


def data_uri(name):
    raw = open(os.path.join(OUT, name), "rb").read()
    return "data:image/svg+xml;base64," + base64.b64encode(raw).decode()


CSS = """
:root{--ink:#000;--paper:#fff;--anode:%(anode)s;--mute:#55595a;--line:#d9dbdc;--plate:#171818;--plate2:#232425;--label:#b9bcbd;
--ease:cubic-bezier(.22,1,.36,1)}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%%}
body{margin:0;background:var(--paper);color:var(--ink);font:400 18px/1.5 Archivo,system-ui,sans-serif}
h1{font-size:clamp(2.4rem,6vw,4.5rem);line-height:1.02;letter-spacing:-.02em;font-weight:600;margin:0 0 .4em;text-wrap:balance}
h2{font-size:clamp(2.2rem,5vw,4rem);line-height:1;letter-spacing:-.02em;font-weight:600;margin:0 0 .4em}
h3{font-size:1.05rem;font-weight:600;margin:0 0 1rem}
p{max-width:62ch;margin:0 0 1rem;text-wrap:pretty}
svg{display:block}
figure{margin:0}
figcaption,small{display:block;font-size:.8rem;color:var(--mute);margin-top:.5rem}
.wrap{padding:clamp(1.5rem,5vw,4.5rem);max-width:1400px;margin:0 auto}
.lede{font-size:1.3rem;max-width:44ch}
.trio{display:flex;flex-wrap:wrap;gap:clamp(2rem,6vw,6rem);margin:3rem 0 1rem;align-items:flex-end}
.trio a{color:inherit;text-decoration:none;display:block}
.trio b{display:block;font-weight:600;margin-top:.75rem}
.pick{outline:0}
.six{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%%,340px),1fr));gap:3.5rem 3rem;margin-top:2rem}
.six p{font-size:1rem;margin:.75rem 0 .25rem}
.six .v{color:var(--mute);font-size:.95rem}
.six b{font-weight:600;display:block;margin-top:1rem}
.early{margin-top:3rem;color:var(--mute);font-size:1rem}
.final{border-top:1px solid var(--ink)}
.hero{background:#000;color:#fff;display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:clamp(2rem,5vw,5rem);align-items:center;padding:clamp(2rem,6vw,6rem) clamp(1.5rem,5vw,4.5rem)}
.hero-mark svg{width:min(100%%,420px);height:auto;aspect-ratio:1}
.hero .idea{font-size:1.45rem;line-height:1.3;max-width:26ch}
.hero .fontnote{color:#b9bcbd;font-size:.95rem}
.row{padding:clamp(1.5rem,4vw,3rem) clamp(1.5rem,5vw,4.5rem);border-top:1px solid var(--line);max-width:1400px;margin:0 auto}
.row.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);gap:clamp(2rem,5vw,5rem)}
.row p{font-size:1rem}
.con{width:min(100%%,320px);height:auto;margin-bottom:1rem;overflow:visible}
.con .gridl path{stroke:#00000022;stroke-width:.2;fill:none}
.gridl{mix-blend-mode:normal}
.con .geo *{stroke:#E0301E;stroke-width:.45;fill:none}
.con{color:#c7cacb}
.lock{padding:1.5rem 0}
.lock svg{max-width:100%%;height:auto}
.monos{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%%,300px),1fr));gap:1px;background:var(--line);border:1px solid var(--line)}
.monos>div{padding:2.25rem 2rem 1.25rem}
.monos svg{max-width:100%%;height:auto}
.on-white{background:#fff;color:#000}.on-black{background:#000;color:#fff}.on-anode{background:var(--anode);color:#fff}
.on-black small{color:#c9cbcc}.on-anode small{color:#dfe7e3}
.icons{display:flex;flex-wrap:wrap;gap:2rem}
.ios{border-radius:22.37%%}.android{border-radius:50%%}.avatar{border-radius:50%%}
.motion{display:flex;gap:2rem;align-items:center;flex-wrap:wrap}
.motion p{flex:1 1 16rem;margin:0}
.anim{width:160px;height:160px;overflow:visible;cursor:pointer;border-radius:4px}
.anim:focus-visible{outline:2px solid var(--ink);outline-offset:8px}
.a{animation:.7s var(--ease) .15s both}
.a-l12{animation-name:l12}.a-r12{animation-name:r12}.a-rin{animation-name:rin}.a-lin{animation-name:lin}.a-d5{animation-name:d5}.a-u5{animation-name:u5}
.anim:hover .a-l12,.anim:focus .a-l12{animation-name:l12b}.anim:hover .a-r12,.anim:focus .a-r12{animation-name:r12b}
.anim:hover .a-rin,.anim:focus .a-rin{animation-name:rinb}.anim:hover .a-lin,.anim:focus .a-lin{animation-name:linb}
.anim:hover .a-d5,.anim:focus .a-d5{animation-name:d5b}.anim:hover .a-u5,.anim:focus .a-u5{animation-name:u5b}
@keyframes l12{from{transform:translateX(-12px)}}@keyframes l12b{from{transform:translateX(-12px)}}
@keyframes r12{from{transform:translateX(12px)}}@keyframes r12b{from{transform:translateX(12px)}}
@keyframes rin{from{transform:translateX(96px)}}@keyframes rinb{from{transform:translateX(96px)}}
@keyframes lin{from{transform:translateX(-96px)}}@keyframes linb{from{transform:translateX(-96px)}}
@keyframes d5{from{transform:translateY(4px)}}@keyframes d5b{from{transform:translateY(4px)}}
@keyframes u5{from{transform:translateY(-4px)}}@keyframes u5b{from{transform:translateY(-4px)}}
@media (prefers-reduced-motion:reduce){.a{animation:none!important}}
.sizes{display:flex;flex-wrap:wrap;gap:2.5rem;align-items:flex-end;padding:1.75rem 2rem 1.25rem}
.sizes.on-black figcaption{color:#c9cbcc}
.sizes.on-white{box-shadow:inset 0 0 0 1px var(--line)}
.sizerows{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%%,520px),1fr))}
.zoomrow{display:flex;flex-wrap:wrap;gap:2rem;margin-top:2rem;align-items:flex-end}
.zoom img{image-rendering:pixelated;display:block;border:1px solid var(--line)}
.window{width:240px;height:240px;overflow:hidden;background:#fff;border:1px solid var(--line)}
.checks{display:flex;flex-wrap:wrap;gap:2.5rem;align-items:flex-end;margin-bottom:1.5rem}
.dbl{display:flex;gap:4px}
.notes{display:grid;grid-template-columns:max-content minmax(0,62ch);gap:.35rem 1.25rem;margin:0 0 1rem;font-size:1rem}
.notes dt{font-weight:600}.notes dd{margin:0}
.alike{color:var(--mute)}
.plate{max-width:860px;position:relative;background:var(--plate);color:#f2f3f3;border-radius:6px;padding:26px 44px 26px;display:grid;grid-template-columns:auto auto auto;gap:44px;align-items:center;justify-content:start;overflow-x:auto;min-height:228px}
.print{position:absolute;left:44px;top:18px;color:#f2f3f3}
.screw{position:absolute;width:9px;height:9px;border-radius:50%%;background:#3a3c3d}
.screw.tl{left:12px;top:12px}.screw.tr{right:12px;top:12px}.screw.bl{left:12px;bottom:12px}.screw.br{right:12px;bottom:12px}
.jog{margin-top:22px}
.platter{width:148px;height:148px;border-radius:50%%;background:var(--plate2);display:grid;place-items:center;border:1px solid #38393a}
.hub{width:66px;height:66px;border-radius:50%%;background:#0d0d0d;display:grid;place-items:center;color:#f2f3f3;border:1px solid #38393a}
.ctrl{margin-top:22px}
.knobs{display:grid;grid-template-columns:repeat(4,44px);gap:14px}
.knob{width:44px;height:44px;border-radius:50%%;background:var(--plate2);border:1px solid #38393a;position:relative;display:block}
.knob:after{content:"";position:absolute;left:21px;top:5px;width:2px;height:12px;background:#f2f3f3}
.knob:nth-child(2):after{transform:rotate(-35deg);transform-origin:1px 17px}
.knob:nth-child(4):after{transform:rotate(50deg);transform-origin:1px 17px}
.lab{display:grid;grid-template-columns:repeat(4,44px);gap:14px;font-size:10px;color:var(--label);text-align:center;margin-top:10px}
.fader{height:5px;background:#000;margin-top:24px;position:relative;width:218px}
.fader i{position:absolute;left:36%%;top:-9px;width:12px;height:23px;background:#d9dbdc;border-radius:1px}
.fader i.b{left:64%%}
.ui{max-width:860px;background:#0c0d0d;color:#eceded;display:flex;align-items:center;gap:clamp(1rem,3vw,2.5rem);padding:0 1.25rem;height:56px;border-radius:4px;font-size:.82rem;overflow:hidden;white-space:nowrap}
.brand{color:#fff}
.deck{display:flex;gap:.6rem;align-items:baseline;color:#c7c9ca}
.deck b{color:#fff;font-weight:600}
.deck em,.master em{font-style:normal;font-feature-settings:"tnum";color:#fff}
.master{margin-left:auto;display:flex;gap:.6rem;color:#c7c9ca}
footer{padding:2.5rem clamp(1.5rem,5vw,4.5rem);border-top:1px solid var(--ink);font-size:1rem}
@media (max-width:780px){
 .hero,.row.two{grid-template-columns:minmax(0,1fr)}
 .notes{grid-template-columns:minmax(0,1fr)}.notes dd{margin-bottom:.6rem}
 .hide-s,.deck:nth-of-type(3){display:none}
 .plate{grid-template-columns:auto auto auto}
}
"""


def write_board():
    six = "".join(
        f'<div>{use("m", k, 150, g.SYMBOLS[k]["name"])}<b>{g.SYMBOLS[k]["name"]}</b><p>{idea}</p><p class="v">{v}</p></div>'
        for k, idea, v in SIX)
    trio = "".join(
        f'<a href="#{k}">{use("m", k, 120 if k != "quadrant" else 190, g.SYMBOLS[k]["name"])}<b>{g.SYMBOLS[k]["name"]}{" (the pick)" if k == "quadrant" else ""}</b></a>'
        for k in FINALS)
    css = CSS % dict(anode=ANODE)
    fonts = "".join(
        f'@font-face{{font-family:Archivo;font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{board_font(w)}) format("woff2")}}'
        for w in (400, 600))
    page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sonobolt symbol exploration</title><style>{fonts}{css}</style></head><body>{sprite()}
<header class="wrap">
  <h1>Sonobolt: three symbols</h1>
  <p class="lede">Each works alone in one colour and has one idea you can say in a sentence. Quadrant is the one I would put in front of a brand director: it has the most distinctive shape and stays sharpest at 16 px.</p>
  <div class="trio">{trio}</div>
</header>
<section class="wrap" id="six" style="padding-top:0">
  <h2>The six</h2>
  <p>All are exact paths on a 96-unit artboard, each with its own stated grid.</p>
  <div class="six">{six}</div>
  <p class="early">{CUT_EARLY}</p>
</section>
{"".join(final_section(k) for k in FINALS)}
<footer>Internal concept only, nothing here is public. No trademark search has been run: a logo search by a professional is still needed before any use. Accidental-reading notes are my own judgement.</footer>
</body></html>'''
    open(os.path.join(HERE, "board.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    write_logos()
    write_board()
    print("logos", len(os.listdir(OUT)), "board KB", os.path.getsize(os.path.join(HERE, "board.html")) // 1024)
