"""Write guide/BRAND-GUIDE.html and print it to BRAND-GUIDE.pdf through headless Edge.

Called by build_kit.py guide. Every logo comes from the same Logo object as the kit's files, and every
colour comes from tokens.css, so the guide cannot drift from them.
"""
import base64
import html
import io
import json
import random
import re

import build_kit as bk
import check_contrast as cc

CSS = """
@page { size: 1080px 1350px; margin: 0 }
* { box-sizing: border-box; margin: 0; padding: 0 }
html, body { background: var(--color-bg); color: var(--color-text); -webkit-print-color-adjust: exact; print-color-adjust: exact; font-synthesis: none; }
body { font-family: var(--font-body); font-size: 34px; line-height: 1.4; }
.page { position: relative; width: 1080px; height: 1350px; padding: 64px; overflow: hidden; break-after: page; display: flex; flex-direction: column; background: var(--color-bg); color: var(--color-text); }
.page:last-child { break-after: auto }
h1, h2, .mono { font-family: var(--font-headline); font-stretch: 75%; font-weight: 500; }
h1 { font-size: 84px; line-height: 1.04; letter-spacing: -0.03em; text-wrap: balance }
h2 { font-size: 40px; line-height: 1.15; letter-spacing: -0.02em; font-weight: 500 }
p { max-width: 900px; text-wrap: pretty }
.lede { font-size: 38px; line-height: 1.32; margin-top: 24px }
.muted { color: var(--color-text-muted) }
.small { font-size: 30px; line-height: 1.35 }
.num { font-family: var(--font-numbers); font-stretch: 87.5%; font-weight: 400; letter-spacing: -0.01em }
.pn { position: absolute; right: 64px; bottom: 40px; font-size: 28px; color: var(--color-text-muted); z-index: 3 }
svg { display: block }
.grow { flex: 1 }
.row { display: flex; gap: 32px; align-items: center }
.light-foot .pn { color: #55555A }
.seam { position: absolute; inset: 0; background: var(--color-text); clip-path: polygon(0 var(--y), 100% calc(var(--y) + 90px), 100% 100%, 0 100%); }
.on-light { color: #0B0B0C; position: relative; z-index: 2 }

/* Cover */
.cover .logo { margin-top: 64px }
.cover .title { position: absolute; left: 64px; bottom: 72px; right: 64px; z-index: 2; color: #0B0B0C }
.cover h1 { font-size: 110px }
.cover .title p { font-size: 36px; margin-top: 12px }

/* Logo page */
.forms { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 32px; align-items: end; margin-top: 44px }
.forms figure { display: flex; flex-direction: column; gap: 16px; justify-content: flex-end }
figcaption { font-size: 28px; line-height: 1.25; color: inherit }

/* Clear space */
.minis { margin-top: 36px; display: grid; grid-template-columns: 1fr 1fr; gap: 28px 44px; }
.mini { display: flex; flex-direction: column; gap: 12px; border-top: 2px solid var(--color-line); padding-top: 16px }
.mini .sample { height: 84px; display: flex; align-items: center }

/* Do and don't */
.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; margin-top: 28px }
.tile { display: flex; flex-direction: column; gap: 10px }
.tile .box { height: 196px; background: var(--color-surface); display: flex; align-items: center; justify-content: center; overflow: hidden }
.tile.do .box { height: 176px }
.tile b { font-weight: 600 }
.tile span { font-size: 28px; line-height: 1.22 }

/* Icons */
.band { background: var(--color-text); color: #0B0B0C; margin: 28px -64px 0; padding: 36px 64px 30px }
.icons { display: flex; justify-content: space-between; align-items: flex-end }
.icons figure { display: flex; flex-direction: column; gap: 14px }

/* Colour */
.swatches { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 20px }
.swatch { height: 96px; display: flex; align-items: flex-end; padding: 12px; font-size: 25px; line-height: 1; }
.status { display: flex; flex-direction: column; gap: 14px; margin-top: 18px }
.status div { display: flex; justify-content: space-between; gap: 20px; padding: 18px 22px; font-size: 30px; line-height: 1.2 }
.btn { display: inline-flex; align-items: center; justify-content: center; height: 76px; padding: 0 36px; font-size: 32px; font-weight: 600; border: 2px solid transparent; border-radius: var(--radius-sm); white-space: nowrap; }
.btn.primary { background: var(--color-button-bg); color: var(--color-button-text) }
.btn.secondary { border-color: var(--color-text); color: var(--color-text) }
.btn.danger { background: var(--color-danger); color: var(--color-on-danger) }

/* Type */
.scale { margin-top: 28px; display: flex; flex-direction: column; gap: 14px }
.scale div { display: flex; justify-content: space-between; align-items: baseline; gap: 24px; border-top: 2px solid var(--color-line); padding-top: 12px }

/* Motion */
.rules { display: grid; grid-template-columns: 1fr 1fr; gap: 24px 40px; margin-top: 32px }
.rules p { font-size: 30px; line-height: 1.3 }
.frames { margin-top: 36px; display: flex; flex-direction: column; gap: 10px }
.frames div { display: grid; grid-template-columns: 150px 1fr; align-items: center; gap: 24px; border-top: 2px solid var(--color-line); padding-top: 10px }
.frames img { display: block; width: 640px; height: auto }

/* Voice */
.voice { display: flex; flex-direction: column; gap: 40px; margin-top: 64px }
.voice h2 { font-size: 62px; line-height: 1.06; letter-spacing: -0.03em; white-space: nowrap }
.say { display: grid; grid-template-columns: 1fr 1fr; gap: 20px 40px; margin-top: 72px; }
.say > b { font-weight: 600 }
.say > span { border-top: 2px solid var(--color-line); padding-top: 14px; font-size: 34px; line-height: 1.25 }

/* Example screens */
.screen { background: var(--color-bg); border: 2px solid var(--color-line-strong); margin-top: 28px; display: flex; flex-direction: column; overflow: hidden }
.bar { display: flex; align-items: center; justify-content: space-between; padding: 22px 28px; border-bottom: 2px solid var(--color-line) }
.bar .links { display: flex; gap: 32px; font-size: 26px; color: var(--color-text-muted) }
.hero { padding: 36px 28px 30px; display: flex; flex-direction: column; gap: 20px }
.hero h2 { font-size: 62px; line-height: 1.04; letter-spacing: -0.03em }
.track { display: grid; grid-template-columns: 1fr 120px 60px; align-items: center; gap: 16px; padding: 14px 0; border-top: 2px solid var(--color-line); font-size: 26px; line-height: 1.15 }
.wave { display: block; width: 100% }
.msg { padding: 14px 18px; font-size: 26px; line-height: 1.22 }
.phones { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin-top: 28px; flex: 1 }
.phone { background: var(--color-bg); border: 2px solid var(--color-line-strong); border-radius: 44px; padding: 34px 26px 26px; display: flex; flex-direction: column; gap: 18px; overflow: hidden; }
.phone h2 { font-size: 44px; line-height: 1.04; letter-spacing: -0.03em }
.phone .btn { width: 100%; height: 72px; font-size: 28px; padding: 0 }
.note { margin-top: 18px; font-size: 26px; line-height: 1.25; color: var(--color-text-muted); padding-right: 60px }
"""


def mark(logo, form, fill, width=None, height=None, extra=""):
    w, h, body = getattr(logo, form)(fill)
    size = f"width:{width}px;height:{width * h / w:.1f}px" if width else f"height:{height}px;width:{height * w / h:.1f}px"
    return f'<svg viewBox="0 0 {bk.tw.fmt(w)} {bk.tw.fmt(h)}" style="{size};{extra}" role="img" aria-label="Sonobolt">{body}</svg>'


def waves(seed, bars=88, height=56, colour="var(--color-text)"):
    """A made-up waveform: hard bars from a seeded random walk."""
    rng = random.Random(seed)
    level, rects = 0.5, []
    for i in range(bars):
        level = min(1, max(0.12, level + rng.uniform(-0.28, 0.28)))
        h = round(level * height, 1)
        rects.append(f'<rect x="{i * 4}" y="{(height - h) / 2:.1f}" width="2.4" height="{h}"/>')
    return f'<svg class="wave" viewBox="0 0 {bars * 4} {height}" preserveAspectRatio="none" fill="{colour}" style="height:{height}px" aria-hidden="true">{"".join(rects)}</svg>'


def reveal_frames():
    text = (bk.KIT / "motion/logo-reveal.svg").read_text(encoding="utf-8")
    out = []
    for at, label in ((0, "0 ms"), (120, "120 ms"), (240, "240 ms"), (330, "330 ms"), (480, "480 ms")):
        img = bk.reveal_still(text, 1120, 201, at).convert("RGB")
        buf = io.BytesIO()
        img.convert("L").save(buf, "PNG", optimize=True)
        out.append((label, base64.b64encode(buf.getvalue()).decode()))
    return out


def page(content, n, cls=""):
    return f'<section class="page {cls}">{content}<div class="pn num">{n}</div></section>'


def build_html(logo):
    D, L = bk.DARK, bk.LIGHT
    colours = bk.TOKENS["color"]
    dk, lt = colours["dark"], colours["light"]
    r = lambda a, b: f"{cc.ratio(a, b):.1f}:1"
    sym_inline = logo.sym
    pages = []

    # 1 Cover
    pages.append(page(f"""
      <div class="seam" style="--y:940px"></div>
      <div class="logo" style="position:relative;z-index:2">{mark(logo, 'stacked', L, width=952)}</div>
      <div class="title"><h1>Brand guide</h1><p>November 2026</p></div>""", 1, "cover light-foot"))

    # 2 Logo
    pages.append(page(f"""
      <div class="seam" style="--y:800px"></div>
      <div style="position:relative;z-index:2">
        <h1>The logo</h1>
        <p class="lede">The horizontal logo comes first. Use the others when space asks for them.</p>
        <div style="margin-top:48px">{mark(logo, 'horizontal', L, width=860)}</div>
        <div class="forms">
          <figure>{mark(logo, 'stacked', L, height=146)}<figcaption>Stacked</figcaption></figure>
          <figure>{mark(logo, 'wordmark', L, width=220)}<figcaption>Wordmark</figcaption></figure>
          <figure>{mark(logo, 'symbol', L, height=146)}<figcaption>Symbol</figcaption></figure>
        </div>
      </div>
      <div class="grow"></div>
      <div class="on-light">
        <div style="margin-bottom:44px">{mark(logo, 'horizontal', D, width=620)}</div>
        <p class="small">On light grounds the logo turns near-black. It is always one colour.</p>
        <p class="small" style="margin-top:14px;padding-right:50px">No trademark search has been run on the name or logo. Get one before public use.</p>
      </div>""", 2, "light-foot"))

    # 3 Clear space and size
    x = logo.x_height
    w, h, body = logo.horizontal(L)
    tot_w, tot_h = w + 2 * x, h + 2 * x
    clear = (f'<svg viewBox="0 0 {tot_w:.1f} {tot_h:.1f}" style="width:952px;height:{952 * tot_h / tot_w:.1f}px" role="img" aria-label="Clear space around the logo">'
             f'<rect width="{tot_w:.1f}" height="{tot_h:.1f}" fill="{dk["surface-raised"]}"/><rect x="{x:.1f}" y="{x:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{D}"/>'
             f'<g transform="translate({x:.1f} {x:.1f})">{body}</g>'
             + "".join(f'<text x="{tx:.1f}" y="{ty + 6:.1f}" text-anchor="middle" font-family="Martian Mono" font-size="18" fill="{dk["text"]}">x</text>'
                       for tx, ty in ((x / 2, tot_h / 2), (tot_w - x / 2, tot_h / 2), (tot_w / 2, x / 2), (tot_w / 2, tot_h - x / 2))) + '</svg>')
    mins = [("Horizontal", "20 px or 5 mm high", mark(logo, "horizontal", L, height=48)), ("Stacked", "48 px or 12 mm high", mark(logo, "stacked", L, height=84)),
            ("Wordmark", "16 px or 4 mm high", mark(logo, "wordmark", L, height=38)), ("Symbol", "16 px or 4 mm high", mark(logo, "symbol", L, height=64))]
    mini = "".join(f'<div class="mini"><div class="sample">{m}</div><b style="font-weight:600">{n}</b><span class="muted small">{s}</span></div>' for n, s, m in mins)
    pages.append(page(f"""
      <h1>Room and size</h1>
      <p class="lede">Keep one x, the height of the letter o, clear on every side. For the symbol alone, leave half its height.</p>
      <div style="margin-top:32px">{clear}</div>
      <h2 style="margin-top:44px">Smallest sizes</h2>
      <div class="minis" style="margin-top:20px">{mini}</div>
      <p class="muted small" style="margin-top:24px;padding-right:60px">Checked on screen. Not yet test-printed.</p>""", 3))

    # 4 Do and don't
    s = lambda extra="", fill=L, h=128, inner="": f'<svg viewBox="0 0 96 96" style="height:{h}px;width:{h}px;{extra}" aria-hidden="true"><path fill="{fill}" d="{sym_inline}" {inner}/></svg>'
    donts = [
        (s("transform:rotate(90deg)"), "Rotate it"),
        (s(inner=f'stroke="{L}" stroke-width="10" stroke-linejoin="round"', h=112), "Round its corners"),
        (f'<svg viewBox="0 0 96 96" style="height:128px;width:128px" aria-hidden="true"><path fill="{L}" d="{logo.sym_small}"/></svg>', "Fill the slit, except in the 16 px favicon"),
        (s("transform:scaleX(1.5)"), "Stretch it"),
        (s(fill=lt["success"]), "Colour it"),
        (s(fill="#3A3A3E"), "Lose it in the ground"),
    ]
    dont_tiles = "".join(f'<div class="tile"><div class="box">{b}</div><span>{t}</span></div>' for b, t in donts)
    pages.append(page(f"""
      <h1>Do and don't</h1>
      <div class="tiles" style="margin-top:36px">
        <div class="tile do"><div class="box">{mark(logo, 'horizontal', L, width=250)}</div><span>White on near-black</span></div>
        <div class="tile do"><div class="box" style="background:{L}">{mark(logo, 'horizontal', D, width=250)}</div><span>Near-black on off-white</span></div>
        <div class="tile do"><div class="box">{mark(logo, 'symbol', L, height=110)}</div><span>Symbol alone at small sizes</span></div>
      </div>
      <h2 style="margin-top:44px">Don't</h2>
      <div class="tiles" style="margin-top:20px">{dont_tiles}</div>
      <p class="small" style="margin-top:34px;padding-right:50px">Never set two symbols side by side. Never use an "sb" monogram icon. Keep every corner hard, as softer corners move the symbol towards another music brand's icon.</p>""", 4))

    # 5 App icon
    ios = bk.tile(logo, 1024, 620)
    ios_mask = ios.replace("<svg ", '<svg style="width:380px;height:380px;border-radius:85px" ', 1)
    android = bk.tile(logo, 432, 196).replace("<svg ", '<svg style="width:250px;height:250px;border-radius:50%" ', 1)
    fav32 = bk.tile(logo, 32, 30).replace("<svg ", '<svg style="width:96px;height:96px" ', 1)
    fav16 = bk.tile(logo, 16, 16, d=logo.sym_small).replace("<svg ", '<svg style="width:96px;height:96px" ', 1)
    pages.append(page(f"""
      <h1>App icon</h1>
      <p class="lede">The symbol, off-white on near-black. iOS and Android round the tile. The symbol stays hard-edged.</p>
      <div class="band">
        <div class="icons">
          <figure>{ios_mask}<figcaption>iOS, with its mask</figcaption></figure>
          <figure>{android}<figcaption>Android, round mask</figcaption></figure>
          <figure style="gap:12px">{fav32}<figcaption>32 px</figcaption>{fav16}<figcaption>16 px: slit filled</figcaption></figure>
        </div>
      </div>
      <h2 style="margin-top:40px">One file to change it</h2>
      <p class="small" style="margin-top:12px">The symbol is not yet confirmed as final. Every logo, icon and image is built from <span class="num" style="font-size:26px">src/symbol.svg</span>. Replace it and rebuild. Only the favicon's small cut has its own file.</p>
      <h2 style="margin-top:32px">Also in the kit</h2>
      <p class="small" style="margin-top:14px;padding-right:50px">Android adaptive layers, Apple touch icon, Open Graph image, and avatars and banner templates for Instagram, TikTok, YouTube and X.</p>""", 5))

    # 6 Colour
    ramp = [("surface", dk["surface"]), ("raised", dk["surface-raised"]), ("line", dk["line"]), ("muted", dk["text-muted"])]
    swatch = "".join(f'<div class="swatch num" style="background:{c};color:{"#0B0B0C" if cc.ratio(c, "#0B0B0C") > 7 else "#F4F4F2"}">{c}</div>' for _, c in ramp)
    pages.append(page(f"""
      <div style="position:absolute;inset:0;background:{L};clip-path:polygon(0 330px, 100% 420px, 100% 560px, 0 470px)"></div>
      <div style="position:relative;z-index:2;height:290px">
        <h1>Black ground, white type</h1>
        <div class="row" style="margin-top:22px;justify-content:space-between"><p class="num" style="font-size:40px;line-height:1.1">{D}</p><p class="small muted">No accent colour.</p></div>
      </div>
      <div class="on-light" style="height:172px;padding-top:62px"><p class="num" style="font-size:40px;line-height:1">{L}</p></div>
      <div style="position:relative;z-index:2;margin-top:64px">
        <h2>Greys, for surfaces and quiet text</h2>
        <div class="swatches">{swatch}</div>
        <h2 style="margin-top:36px">Red and green, for status only</h2>
        <div class="status">
          <div style="background:var(--color-danger-surface);color:var(--color-danger)"><span>Upload failed. Check the file and try again.</span><span class="num" style="font-size:25px">{dk["danger"]}</span></div>
          <div style="background:var(--color-success-surface);color:var(--color-success)"><span>Saved.</span><span class="num" style="font-size:25px">{dk["success"]}</span></div>
        </div>
        <div class="row" style="margin-top:30px;gap:20px"><span class="btn primary">Primary</span><span class="btn secondary">Secondary</span><span class="btn danger">Delete</span></div>
        <p class="small muted" style="margin-top:24px;padding-right:50px">Contrast on the black ground: text {r(dk["text"], D)}, muted text {r(dk["text-muted"], D)}, red {r(dk["danger"], D)}, green {r(dk["success"], D)}. All {len(cc.PAIRS) * len(colours)} tested pairs pass WCAG AA.</p>
      </div>""", 6))

    # 7 Type
    pages.append(page(f"""
      <h1 style="font-size:124px">Martian Mono</h1>
      <p class="lede">Headlines and numbers. Set at 75% width, weight 500, tight spacing. Numbers line up in columns by design.</p>
      <p class="num" style="font-size:92px;line-height:1;margin-top:32px">124.0 BPM</p>
      <h2 style="font-family:var(--font-body);font-stretch:100%;font-size:110px;font-weight:500;letter-spacing:-0.02em;line-height:1;margin-top:60px">Host Grotesk</h2>
      <p class="lede" style="margin-top:20px">Body text and interface. Weight 400 for reading, 500 and 600 for labels and buttons. Keep lines under 75 characters.</p>
      <div class="scale">
        <div><span class="mono" style="font-size:61px;line-height:1.08">Headline</span><span class="num muted" style="font-size:26px">61 px</span></div>
        <div><span class="mono" style="font-size:39px;line-height:1.1">Section title</span><span class="num muted" style="font-size:26px">39 px</span></div>
        <div><span style="font-size:25px">Interface label</span><span class="num muted" style="font-size:26px">25 px</span></div>
      </div>
      <p class="small muted" style="margin-top:26px;padding-right:50px">Both fonts are under the SIL Open Font License 1.1. Licence texts are in the kit's fonts folder.</p>""", 7))

    # 8 Motion
    frames = "".join(f'<div><span class="num" style="font-size:28px">{t}</span><img src="data:image/png;base64,{b}" alt="Logo reveal at {t}"></div>' for t, b in reveal_frames())
    pages.append(page(f"""
      <h1>Motion</h1>
      <div class="rules">
        <div><h2>Subtle</h2><p class="muted">Move only what changed.</p></div>
        <div><h2>Quick</h2><p class="muted">One beat at most: 480 ms.</p></div>
        <div><h2>Hard-edged</h2><p class="muted">Slide, cut or wipe. No blur, bounce or long fade.</p></div>
        <div><h2>On the beat</h2><p class="muted">Every length is a fraction of a beat at 125 BPM.</p></div>
      </div>
      <h2 style="margin-top:44px">The logo reveal</h2>
      <p class="small muted" style="margin-top:8px">Under 2 KB, with no script. With reduced motion on, the logo just appears.</p>
      <div class="frames">{frames}</div>""", 8))

    # 9 Voice
    pages.append(page(f"""
      <h1>Voice</h1>
      <div class="voice">
        <h2>Say what it does.</h2>
        <h2>Use plain words.</h2>
        <h2>Prove it, or leave it out.</h2>
      </div>
      <div class="say">
        <b>Say</b><b class="muted">Not</b>
        <span>Reads tempo, key and structure.</span><span class="muted">Understands your music like a human.</span>
        <span>Upload failed. Check the file and try again.</span><span class="muted">Oops! Something went wrong.</span>
        <span>Save the mix.</span><span class="muted">Unleash your sound.</span>
      </div>
      <p class="small" style="margin-top:44px;padding-right:50px">No claims like "the first in the world" or "the smartest" until they are proven. Name the product Sonobolt, with a capital S, in text. The lowercase form belongs to the logo.</p>""", 9))

    # 10 Web
    tracks = [("Track A", "124.0", "8A", 11), ("Track B", "126.0", "9A", 23), ("Track C", "122.5", "8B", 37)]
    rows = "".join(f'<div class="track"><div>{n}<div style="margin-top:8px">{waves(sd, height=52)}</div></div><span class="num" style="text-align:right">{b}</span><span class="num" style="text-align:right">{k}</span></div>' for n, b, k, sd in tracks)
    pages.append(page(f"""
      <h1>On the web</h1>
      <div class="screen">
        <div class="bar">{mark(logo, 'horizontal', L, height=36)}<div class="links"><span>Sets</span><span>Library</span><span>Account</span></div></div>
        <div class="hero">
          <h2>Turn tracks into one set.</h2>
          <p style="font-size:30px;line-height:1.3;color:var(--color-text-muted)">Sonobolt reads tempo, key and structure, then builds the transitions.</p>
          <div class="row" style="gap:18px"><span class="btn primary" style="height:68px;font-size:28px">Upload tracks</span><span class="btn secondary" style="height:68px;font-size:28px">See a set</span></div>
        </div>
        <div style="padding:0 28px 22px">
          <div class="track" style="border-top:0;color:var(--color-text-muted)"><span>Tracks</span><span style="text-align:right">BPM</span><span style="text-align:right">Key</span></div>
          {rows}
          <div class="msg" style="margin-top:14px;background:var(--color-success-surface);color:var(--color-success)">Set saved.</div>
        </div>
      </div>
      <p class="note">Example layout. Track names, numbers and buttons are made up to show the style, not a finished screen.</p>""", 10))

    # 11 Mobile
    list_rows = "".join(f'<div class="track" style="grid-template-columns:1fr 92px;font-size:27px"><span>{n}</span><span class="num" style="text-align:right;font-size:23px">{b}</span></div>' for n, b, _, _ in tracks)
    pages.append(page(f"""
      <h1>On a phone</h1>
      <div class="phones">
        <div class="phone">
          {mark(logo, 'horizontal', L, height=34)}
          <h2 style="margin-top:22px">Your tracks</h2>
          <div>{list_rows}</div>
          <div class="msg" style="background:var(--color-danger-surface);color:var(--color-danger)">Track D failed to upload. Check the file and try again.</div>
          <div class="grow"></div>
          <div class="muted" style="font-size:26px;line-height:1.2">Set length</div>
          <div class="num" style="font-size:72px;line-height:1;margin-top:-8px">20:00</div>
          <div class="grow"></div>
          <span class="btn primary">Build the set</span>
          <span class="btn secondary">Upload tracks</span>
        </div>
        <div class="phone">
          {mark(logo, 'symbol', L, height=44)}
          <h2 style="margin-top:22px">Set preview</h2>
          <div class="num" style="font-size:52px;line-height:1;margin-top:6px">124.0</div>
          <div class="muted" style="font-size:26px">BPM, 8A</div>
          <div class="grow"></div>
          <div style="font-size:26px;line-height:1.2">Track A</div>
          {waves(5, height=132)}
          <div class="grow"></div>
          <div class="muted" style="font-size:26px;line-height:1.2">Track B</div>
          {waves(9, height=132, colour="var(--color-text-muted)")}
          <div class="grow"></div>
          <div class="muted" style="font-size:26px;line-height:1.25">Transition from Track A to Track B</div>
          <div class="num" style="font-size:40px;line-height:1">02:14 <span class="muted" style="font-size:26px">of 20:00</span></div>
          <div class="grow"></div>
          <span class="btn secondary">Pause</span>
        </div>
      </div>
      <p class="note">Example layout with made-up content. Web and mobile share the same tokens: colours, type, spacing and motion.</p>""", 11))

    overflow_check = """<pre id="overflow" style="display:none"></pre><script>
document.fonts.ready.then(()=>{const bad=[];document.querySelectorAll('.page').forEach((p,i)=>{
 const r=p.getBoundingClientRect();
 p.querySelectorAll('h1,h2,p,span,div,figure,svg,img').forEach(e=>{if(e.closest('.seam')||e.classList.contains('seam'))return;const b=e.getBoundingClientRect();
  if(b.width&&(b.right>r.right+1||b.bottom>r.bottom+1||b.left<r.left-1))bad.push((i+1)+':'+e.tagName+':'+(e.textContent||'').slice(0,30))});
 p.querySelectorAll('.btn,h1,h2,.track span').forEach(e=>{if(e.scrollWidth>e.clientWidth+1&&e.clientWidth)bad.push((i+1)+':wide:'+(e.textContent||'').slice(0,30))})});
 document.getElementById('overflow').textContent=JSON.stringify({fonts:[...document.fonts].filter(f=>f.status=='loaded').map(f=>f.family),bad})});
</script>"""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Sonobolt brand guide</title>'
            f'<link rel="stylesheet" href="../tokens.css"><style>{CSS}</style></head><body>{"".join(pages)}{overflow_check}</body></html>\n')


def build(logo):
    path = bk.write("guide/BRAND-GUIDE.html", build_html(logo))
    out = bk.edge(path.as_uri(), "--dump-dom", "--allow-file-access-from-files", "--virtual-time-budget=8000", "--window-size=1080,1350").stdout
    found = re.search(r'id="overflow"[^>]*>([^<]*)<', out)
    report = json.loads(html.unescape(found.group(1))) if found and found.group(1) else {"bad": ["no report"], "fonts": []}
    print("fonts loaded:", report["fonts"])
    print("overflow:", report["bad"] or "none")
    pdf = bk.KIT / "BRAND-GUIDE.pdf"
    result = bk.edge(path.as_uri(), f"--print-to-pdf={pdf}", "--no-pdf-header-footer", "--allow-file-access-from-files", "--virtual-time-budget=8000")
    if not pdf.exists():
        raise RuntimeError(result.stderr[-400:])
    print("pdf bytes", pdf.stat().st_size)
