"""Build the Sonobolt brand kit from tokens.json, src/symbol.svg and src/splice-wordmark-source.svg.

    python tools/build_kit.py            tokens.css, logo SVGs, app and social SVGs, logo reveal
    python tools/build_kit.py raster     also every PNG, through headless Edge
    python tools/build_kit.py guide      also BRAND-GUIDE.pdf

To change the symbol, replace src/symbol.svg and run with raster and guide. Nothing else names its
geometry. Needs Pillow and numpy.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tune_wordmark as tw  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TOKENS = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))
DARK, LIGHT = TOKENS["color"]["dark"]["bg"], TOKENS["color"]["light"]["bg"]

# Wordmark tuning, in units of the approved 746-high source. Reasons are in the README.
GROW = 9.0            # stems go from 87.3 to 105.3
OPTICAL_WHITE = 124.0  # mean white between letters across the x-height band
SYMBOL_GAP = 190.0    # symbol to wordmark in the horizontal lockup
STACK_SYMBOL = 1.5    # stacked symbol height, in wordmark heights
STACK_GAP = 0.42      # stacked gap, in wordmark heights
SCALE = 0.1           # logo SVGs use a coordinate space a tenth of the source

tw.MIN_INK_GAP = 52.0


def write(rel, text):
    path = KIT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def sym_d(path=KIT / "src/symbol.svg"):
    """Every path in a symbol file, joined. This is the only read of the symbol's geometry."""
    return "".join(re.findall(r'\sd="([^"]+)"', path.read_text(encoding="utf-8")))


def edge(url, *args, timeout=120):
    with tempfile.TemporaryDirectory() as profile:
        return subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                               "--no-pdf-header-footer", "--disable-extensions", f"--user-data-dir={profile}", *args, url],
                              capture_output=True, text=True, timeout=timeout, errors="replace")


def symbol_box(d):
    """Measure the symbol's real bounds in the browser, so a replacement symbol needs no constants."""
    page = ('<!doctype html><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><path id="p" d="%s"/></svg><pre id="o"></pre>'
            "<script>const b=document.getElementById('p').getBBox();document.getElementById('o').textContent=[b.x,b.y,b.width,b.height].join(',')</script>") % d
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "m.html"
        f.write_text(page, encoding="utf-8")
        out = edge(f.as_uri(), "--dump-dom", "--virtual-time-budget=2000").stdout
    return tuple(float(v) for v in re.search(r'id="o">([^<]+)<', out).group(1).split(","))


# --- tokens ----------------------------------------------------------------------------------------------

def tokens_css():
    t = TOKENS
    def scheme(name):
        return [f"  --color-{k}: {v};" for k, v in t["color"][name].items() if not k.startswith("$")]
    def group(prefix, values):
        return [f"  --{prefix}-{k}: {v};" for k, v in values.items() if not k.startswith("$")]
    m = t["motion"]
    motion = [f"  --motion-beat: {m['beat']};"]
    motion += [f"  --motion-{k}: calc(var(--motion-beat) * {v['beats']});" for k, v in m["duration"].items()]
    easing = group("motion-ease", m["easing"])
    lines = [
        "/* Sonobolt design tokens. Written by tools/build_kit.py from tokens.json: edit that file, not this one. */",
        "",
        '@font-face { font-family: "Martian Mono"; src: url("fonts/MartianMono-Variable.ttf") format("truetype"); font-weight: 100 800; font-stretch: 75% 112.5%; font-display: swap; }',
        '@font-face { font-family: "Host Grotesk"; src: url("fonts/HostGrotesk-Variable.ttf") format("truetype"); font-weight: 300 800; font-display: swap; }',
        "",
        ":root {",
        "  color-scheme: dark;",
        *scheme("dark"),
        "",
        *group("font", t["type"]["family"]),
        *group("font-stretch", t["type"]["stretch"]),
        *group("font-weight", t["type"]["weight"]),
        *group("text", t["type"]["size"]),
        *group("leading", t["type"]["leading"]),
        *group("tracking", t["type"]["tracking"]),
        "",
        *group("space", t["space"]),
        "",
        *group("radius", t["radius"]),
        "",
        *motion,
        *easing,
        "}",
        "",
        '[data-theme="light"] {',
        "  color-scheme: light;",
        *scheme("light"),
        "}",
        "",
        "/* Setting the beat to zero stops every duration built on it. Hard cuts remain; nothing travels. */",
        "@media (prefers-reduced-motion: reduce) {",
        "  :root {",
        "    --motion-beat: 0ms;",
        "    --motion-ease-snap: linear;",
        "    --motion-ease-exit: linear;",
        "  }",
        "}",
        "",
    ]
    return "\n".join(lines)


# --- logo geometry ---------------------------------------------------------------------------------------

class Logo:
    def __init__(self):
        source = re.search(r'\sd="([^"]+)"', (KIT / "src/splice-wordmark-source.svg").read_text(encoding="utf-8")).group(1)
        first, _ = tw.tune(source, GROW, tw.source_gaps(source))
        self.gaps = tw.optical_gaps(first, OPTICAL_WHITE)
        self.letters, width = tw.tune(source, GROW, self.gaps)
        contours = [c for _, cs in self.letters for c in cs]
        x0, x1, y0, y1 = tw.bbox_all(contours)
        self.word_box = (x0, y0, x1 - x0, y1 - y0)
        self.sym = sym_d()
        self.sb = symbol_box(self.sym)
        # Optional cut for 16 px, where a thin slit in the main symbol blurs. Delete the file to use the main symbol.
        small = KIT / "src/symbol-small.svg"
        self.sym_small = sym_d(small) if small.exists() else self.sym
        self.word_w, self.word_h = (x1 - x0) * SCALE, (y1 - y0) * SCALE
        self.contours = contours
        self.dx, self.dy = -x0, -y0
        # x-height: top of the first o to its bottom.
        ox = tw.bbox_all(self.letters[1][1])
        self.x_height = (ox[3] - ox[2]) * SCALE
        self.stem = (tw.STEM + 2 * GROW) * SCALE

    def word_d(self, x=0.0, y=0.0, scale=1.0, nd=2):
        k = SCALE * scale
        return tw.to_d(self.contours, nd, k, x + self.dx * k, y + self.dy * k)

    def sym_tag(self, x, y, h, fill, d=None):
        """A symbol of height h whose ink starts at x, y."""
        sx, sy, _, sh = self.sb
        k = h / sh
        return f'<path fill="{fill}" transform="translate({tw.fmt(x - sx * k, 3)} {tw.fmt(y - sy * k, 3)}) scale({tw.fmt(k, 5)})" d="{d or self.sym}"/>'

    def sym_w(self, h):
        return self.sb[2] * h / self.sb[3]

    def horizontal(self, fill):
        h = self.word_h
        sw = self.sym_w(h)
        gap = SYMBOL_GAP * SCALE
        return sw + gap + self.word_w, h, self.sym_tag(0, 0, h, fill) + f'<path fill="{fill}" d="{self.word_d(sw + gap)}"/>'

    def stacked(self, fill):
        sh = self.word_h * STACK_SYMBOL
        sw = self.sym_w(sh)
        gap = self.word_h * STACK_GAP
        return self.word_w, sh + gap + self.word_h, self.sym_tag((self.word_w - sw) / 2, 0, sh, fill) + f'<path fill="{fill}" d="{self.word_d(0, sh + gap)}"/>'

    def wordmark(self, fill):
        return self.word_w, self.word_h, f'<path fill="{fill}" d="{self.word_d()}"/>'

    def symbol(self, fill):
        h = 96.0
        return self.sym_w(h), h, self.sym_tag(0, 0, h, fill)


def svg(w, h, body, title="Sonobolt", ground=None):
    rect = f'<rect width="{tw.fmt(w)}" height="{tw.fmt(h)}" fill="{ground}"/>' if ground else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {tw.fmt(w)} {tw.fmt(h)}" role="img" aria-label="{title}">'
            f"<title>{title}</title>{rect}{body}</svg>\n")


FORMS = ("horizontal", "stacked", "wordmark", "symbol")
TONES = (("on-dark", LIGHT), ("on-light", DARK), ("currentcolor", "currentColor"))


def build_logos(logo):
    for form in FORMS:
        for tone, fill in TONES:
            w, h, body = getattr(logo, form)(fill)
            write(f"logo/svg/sonobolt-{form}-{tone}.svg", svg(w, h, body))


def clear_space_svg(logo):
    x = logo.x_height
    w, h, body = logo.horizontal(LIGHT)
    tw_, th = w + 2 * x, h + 2 * x
    guide = (f'<path fill="none" stroke="{TOKENS["color"]["dark"]["line-strong"]}" stroke-width="1" d="M.5 .5H{tw.fmt(tw_ - .5)}V{tw.fmt(th - .5)}H.5Z"/>'
             f'<path fill="none" stroke="{TOKENS["color"]["dark"]["line-strong"]}" stroke-width="1" d="M{tw.fmt(x)} {tw.fmt(x)}H{tw.fmt(x + w)}V{tw.fmt(x + h)}H{tw.fmt(x)}Z"/>'
             f'<rect x="0" y="0" width="{tw.fmt(x)}" height="{tw.fmt(x)}" fill="{TOKENS["color"]["dark"]["surface-raised"]}"/>')
    write("logo/clear-space.svg", svg(tw_, th, guide + f'<g transform="translate({tw.fmt(x)} {tw.fmt(x)})">{body}</g>', "Sonobolt clear space: one x-height on every side", DARK))


# --- app, web and social -----------------------------------------------------------------------------------

def tile(logo, size, sym_h, ground=DARK, fill=LIGHT, title="Sonobolt icon", d=None):
    sw = logo.sym_w(sym_h)
    return svg(size, size, logo.sym_tag((size - sw) / 2, (size - sym_h) / 2, sym_h, fill, d), title, ground)


# (file, tile size, symbol height, ground, ink). Android: the 66dp safe circle is 264px of 432px.
APP = [
    ("app/ios/AppIcon-1024", 1024, 620, DARK, LIGHT),
    ("app/android/adaptive-foreground-432", 432, 196, None, LIGHT),
    ("app/android/adaptive-background-432", 432, 0, DARK, LIGHT),
    ("app/android/adaptive-monochrome-432", 432, 196, None, "#FFFFFF"),
    ("app/android/play-store-512", 512, 310, DARK, LIGHT),
    ("app/web/favicon-16", 16, 16, DARK, LIGHT),
    ("app/web/favicon-32", 32, 30, DARK, LIGHT),
    ("app/web/apple-touch-icon-180", 180, 110, DARK, LIGHT),
    ("app/web/icon-192", 192, 116, DARK, LIGHT),
    ("app/web/icon-512", 512, 310, DARK, LIGHT),
]

# (file, width, height, kind, safe box as x, y, w, h)
# Avatars keep the symbol small enough to survive a round crop.
AVATAR = [("social/instagram/avatar-1080", 1080), ("social/tiktok/avatar-1080", 1080), ("social/youtube/avatar-800", 800), ("social/x/avatar-400", 400), ("social/facebook/avatar-1080", 1080), ("social/linkedin/avatar-400", 400), ("social/soundcloud/avatar-1080", 1080)]
BANNER = [
    ("social/youtube/banner-2560x1440", 2560, 1440, (507, 508, 1546, 423)),
    ("social/x/header-1500x500", 1500, 500, (300, 90, 900, 320)),
    ("social/facebook/cover-1640x624", 1640, 624, (265, 90, 1110, 444)),   # phones crop the sides to 16:9
    ("social/linkedin/cover-1128x191", 1128, 191, (282, 30, 564, 131)),    # the logo tile covers the lower left
    ("social/soundcloud/header-2480x520", 2480, 520, (620, 80, 1240, 360)),  # the avatar covers the left
    ("social/instagram/post-1080x1350", 1080, 1350, (90, 90, 900, 1170)),
    ("social/instagram/story-1080x1920", 1080, 1920, (90, 270, 900, 1380)),
    ("social/tiktok/cover-1080x1920", 1080, 1920, (120, 270, 840, 1100)),
]


def banner_svg(logo, w, h, safe, guides):
    sx, sy, sw, sh = safe
    portrait = h > w
    form = "stacked" if portrait else "horizontal"
    lw, lh, _ = getattr(logo, form)(LIGHT)
    k = min(sw * (0.7 if portrait else 0.8) / lw, sh * 0.6 / lh)
    tw_, th = lw * k, lh * k
    _, _, body = getattr(logo, form)(LIGHT)
    placed = f'<g transform="translate({tw.fmt(sx + (sw - tw_) / 2)} {tw.fmt(sy + (sh - th) / 2)}) scale({tw.fmt(k, 5)})">{body}</g>'
    guide = f'<rect id="safe-zone-guide-delete-before-export" x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="none" stroke="#7C7C82" stroke-width="{max(2, w // 640)}" stroke-dasharray="{w // 64} {w // 64}"/>' if guides else ""
    return svg(w, h, placed + guide, "Sonobolt", DARK)


def og_svg(logo):
    w, h = 1200, 630
    lw, lh, body = logo.horizontal(LIGHT)
    k = 800 / lw
    return svg(w, h, f'<g transform="translate({tw.fmt((w - lw * k) / 2)} {tw.fmt((h - lh * k) / 2)}) scale({tw.fmt(k, 5)})">{body}</g>', "Sonobolt", DARK)


def build_app_svgs(logo):
    write("app/web/favicon.svg", tile(logo, 96, 96, d=logo.sym_small))  # browsers mostly draw this at 16 px
    write("app/icon-source.svg", tile(logo, 1024, 620))
    write("social/open-graph-1200x630.svg", og_svg(logo))
    for name, size in AVATAR:
        write(name + ".svg", tile(logo, size, round(size * 0.56), title="Sonobolt avatar"))
    for name, w, h, safe in BANNER:
        write(name + "-template.svg", banner_svg(logo, w, h, safe, True))


# --- logo reveal ---------------------------------------------------------------------------------------------

def compact_d(contours, k, ox, oy):
    """Relative commands at one decimal, tracking rounding so no error builds up along a contour."""
    out = []
    for segs in contours:
        start = np.round((segs[0][0][0] * k + (ox, oy)) * 10) / 10
        cur = start.copy()
        parts = [f"M{num(start[0])} {num(start[1])}"]
        body = segs[:-1] if segs[-1][1] else segs
        for c, is_line in body:
            pts = c * k + (ox, oy)
            if is_line:
                p = np.round(pts[3] * 10) / 10
                d = p - cur
                parts.append("h" + num(d[0]) if abs(d[1]) < 1e-9 else "v" + num(d[1]) if abs(d[0]) < 1e-9 else f"l{num(d[0])} {num(d[1])}")
                cur = p
            else:
                ps = [np.round(pts[i] * 10) / 10 for i in (1, 2, 3)]
                parts.append("c" + joined([ps[0] - cur, ps[1] - cur, ps[2] - cur]))
                cur = ps[2]
        out.append("".join(parts) + "z")
    return "".join(out)


def num(v):
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    if s in ("-0", ""):
        return "0"
    return s.replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s


def joined(points):
    text = ""
    for x, y in points:
        for v in (x, y):
            n = num(v)
            text += n if not text or n.startswith("-") else " " + n
    return text


def reveal_svg(logo):
    """Two halves of the symbol slide and lock in half a beat, then the letters cut in on 1/16-note thirds.

    Letters sit in their final state by default and only the animation hides them, so with animation off
    the logo is simply there. The b is the o plus a stem, which saves about 200 bytes.
    """
    k = SCALE
    sx, sy, sw_u, sh_u = logo.sb
    h = logo.word_h
    sc = h / sh_u
    wx = sw_u * sc + SYMBOL_GAP * k
    W = wx + logo.word_w
    mid = sy + sh_u / 2
    shift = num(sw_u / 6)
    letters, o_x = [], None
    for i, (name, contours) in enumerate(logo.letters):
        x0, _, y0, y1 = tw.bbox_all(contours)
        x = wx + (x0 + logo.dx) * k
        if name == "o" and o_x is None:
            o_x = x
            letters.append(f'<path id="o" d="{compact_d(contours, k, wx + logo.dx * k, logo.dy * k)}" style="--i:{i}"/>')
        elif name == "o":
            letters.append(f'<use href="#o" x="{num(x - o_x)}" style="--i:{i}"/>')
        elif name == "b":
            letters.append(f'<use href="#o" x="{num(x - o_x)}" style="--i:{i}"/><path d="M{num(x)} 0h{num(logo.stem)}V{num((490 + logo.dy) * k)}H{num(x)}z" style="--i:{i}"/>')
        else:
            letters.append(f'<path d="{compact_d(contours, k, wx + logo.dx * k, logo.dy * k)}" style="--i:{i}"/>')
    css = ("svg{background:#0B0B0C;fill:#F4F4F2}.a,.b{animation:a .24s cubic-bezier(.16,1,.3,1)}.b{animation-name:b}"
           f"@keyframes a{{from{{transform:translate({shift}px)}}}}@keyframes b{{from{{transform:translate(-{shift}px)}}}}"
           "#w>*{animation:c 1ms calc(.24s + var(--i)*30ms) backwards}@keyframes c{from{opacity:0}}"
           "@media(prefers-reduced-motion:reduce){*{animation:none!important}}")
    L, R = num(sx - 40), num(sx + sw_u + 40)
    clips = (f'<clipPath id="t"><path d="M{L} {num(sy - 9)}H{R}V{num(mid + .2)}H{L}z"/></clipPath>'
             f'<clipPath id="u"><path d="M{L} {num(mid)}H{R}V{num(sy + sh_u + 9)}H{L}z"/></clipPath>')
    sym = (f'<g transform="translate({num(-sx * sc)} {num(-sy * sc)}) scale({tw.fmt(sc, 4)})">'
           f'<g class="a" clip-path="url(#t)"><path id="s" d="{logo.sym}"/></g><g class="b" clip-path="url(#u)"><use href="#s"/></g></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -4 {num(W + 8)} {num(h + 8)}" role="img" aria-label="Sonobolt">'
            f'<style>{css}</style>{clips}{sym}<g id="w">{"".join(letters)}</g></svg>\n')


# --- raster --------------------------------------------------------------------------------------------------

def screenshot(svg_text, w, h, background=None):
    """Render through Edge at exactly w x h. Transparent unless a background is given."""
    page = (f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0;background:{background or "transparent"}}}svg{{display:block;width:{w}px;height:{h}px}}</style>' + svg_text)
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "p.html", Path(tmp) / "o.png"
        src.write_text(page, encoding="utf-8")
        result = edge(src.as_uri(), f"--screenshot={out}", f"--window-size={w},{h}", "--default-background-color=00000000")
        if not out.exists():
            raise RuntimeError(result.stderr[-400:])
        img = Image.open(out).convert("RGBA")
        img.load()
    if img.size != (w, h):
        raise RuntimeError(f"Edge returned {img.size}, wanted {(w, h)}")
    return img


def reveal_still(svg_text, w, h, at=None):
    """The reveal frozen at `at` milliseconds, or as reduced motion shows it when at is None."""
    freeze = "" if at is None else "<script>document.getAnimations().forEach(a=>{a.pause();a.currentTime=%d})</script>" % at
    page = f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0;background:{DARK}}}svg{{display:block;width:{w}px;height:{h}px}}</style>{svg_text}{freeze}'
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "p.html", Path(tmp) / "o.png"
        src.write_text(page, encoding="utf-8")
        edge(src.as_uri(), f"--screenshot={out}", f"--window-size={w},{h}", *(["--force-prefers-reduced-motion"] if at is None else []))
        img = Image.open(out).convert("RGBA")
        img.load()
    return img


def master(svg_text, w, h, background=None):
    """Render at least 512 wide (Edge's window has a floor), then reduce with premultiplied alpha."""
    f = 1
    while w * f < 900:
        f *= 2
    img = screenshot(svg_text, w * f, h * f, background)
    return reduce_to(img, w, h) if f > 1 else img


def reduce_to(img, w, h):
    a = np.asarray(img, dtype=np.float32) / 255
    a[..., :3] *= a[..., 3:]
    small = [np.asarray(Image.fromarray(a[..., i]).resize((w, h), Image.BOX)) for i in range(4)]
    out = np.stack(small, axis=-1)
    alpha = np.where(out[..., 3:] > 0, out[..., 3:], 1)
    out[..., :3] /= alpha
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def save(img, rel, opaque=False):
    path = KIT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    (img.convert("RGB") if opaque else img).save(path, optimize=True)


LOGO_PNG = {"horizontal": ("w", [320, 640, 1280, 2560]), "stacked": ("h", [256, 512, 1024]), "wordmark": ("w", [320, 640, 1280, 2560]), "symbol": ("h", [64, 128, 256, 512, 1024])}


def build_raster(logo):
    for form, (axis, sizes) in LOGO_PNG.items():
        for tone, fill in TONES[:2]:
            w, h, body = getattr(logo, form)(fill)
            big = max(sizes)
            bw, bh = (big, round(big * h / w)) if axis == "w" else (round(big * w / h), big)
            img = screenshot(svg(w, h, body), bw, bh)
            for s in sizes:
                sw, sh = (s, round(s * h / w)) if axis == "w" else (round(s * w / h), s)
                save(img if s == big else reduce_to(img, sw, sh), f"logo/png/{form}/sonobolt-{form}-{tone}-{s}{axis}.png")
    for name, size, h, ground, ink in APP:
        text = tile(logo, size, h, ground, ink, d=logo.sym_small if size == 16 else None) if h else svg(size, size, "", "Sonobolt icon background", ground)
        save(master(text, size, size), name + ".png", opaque=bool(ground))
    for name, size in AVATAR:
        save(master((KIT / f"{name}.svg").read_text(encoding="utf-8"), size, size), name + ".png", opaque=True)
    for name, w, h, safe in BANNER:
        save(master(banner_svg(logo, w, h, safe, False), w, h), name + ".png", opaque=True)
    save(master(og_svg(logo), 1200, 630), "social/open-graph-1200x630.png", opaque=True)


# --- main ----------------------------------------------------------------------------------------------------

def copy_fonts():
    source = KIT.parents[3] / "work" / "fonts"
    for folder, ttf, out in (("martianmono", "MartianMono[wdth,wght].ttf", "MartianMono-Variable.ttf"), ("hostgrotesk", "HostGrotesk[wght].ttf", "HostGrotesk-Variable.ttf")):
        if (source / folder / ttf).exists():
            (KIT / "fonts").mkdir(exist_ok=True)
            shutil.copyfile(source / folder / ttf, KIT / "fonts" / out)
            shutil.copyfile(source / folder / "OFL.txt", KIT / "fonts" / f"OFL-{out.split('-')[0]}.txt")


def main():
    stages = set(sys.argv[1:])
    write("tokens.css", tokens_css())
    copy_fonts()
    logo = Logo()
    build_logos(logo)
    clear_space_svg(logo)
    build_app_svgs(logo)
    reveal = reveal_svg(logo)
    write("motion/logo-reveal.svg", reveal)
    print(f"symbol box {logo.sb}; wordmark {logo.word_w:.1f} x {logo.word_h:.1f}; stem {logo.stem:.2f}; x-height {logo.x_height:.1f}; gaps", {k: round(v) for k, v in logo.gaps.items()})
    print(f"logo-reveal.svg {len(reveal.encode())} bytes")
    if "raster" in stages:
        build_raster(logo)
    if "guide" in stages:
        import build_guide
        build_guide.build(logo)


if __name__ == "__main__":
    main()
