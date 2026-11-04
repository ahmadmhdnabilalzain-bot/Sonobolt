"""Check the built kit. Run after build_kit.py: python tools/check_kit.py. Exits 1 on any failure."""
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_kit as bk  # noqa: E402
import check_contrast  # noqa: E402
import tune_wordmark as tw  # noqa: E402

KIT = bk.KIT
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def png(rel):
    return Image.open(KIT / rel)


def main():
    # Tokens
    check((KIT / "tokens.css").read_text(encoding="utf-8") == bk.tokens_css(), "tokens.css matches tokens.json")
    check("prefers-reduced-motion" in (KIT / "tokens.css").read_text(encoding="utf-8"), "tokens.css handles reduced motion")
    check(check_contrast.main() == 0, "every contrast pair passes")

    # Wordmark tuning: offsets stay true, l and t stay exact.
    source = re.search(r'\sd="([^"]+)"', (KIT / "src/splice-wordmark-source.svg").read_text(encoding="utf-8")).group(1)
    src = tw.parse(source)
    thick = tw.thicken(src, bk.GROW)
    for name, i in (("o outer", 1), ("o inner", 2), ("n", 3), ("b outer", 6)):
        far = np.vstack([tw.bez(c, np.linspace(0, 1, 30)) for c, _ in thick[i]])
        near = np.vstack([tw.bez(c, np.linspace(0, 1, 300)) for c, _ in src[i]])
        dist = np.linalg.norm(far[:, None] - near[None], axis=2).min(1)
        check(abs(np.median(dist) - bk.GROW) < 0.2 and dist.max() < bk.GROW * 1.5, f"{name} offset is {np.median(dist):.2f} units, wanted {bk.GROW}")
    _, worst = tw.fair_s(src[0])
    check(worst < 3, f"redrawn s stays within {worst:.2f} units of the approved outline")
    logo = bk.Logo()
    stem = tw.STEM + 2 * bk.GROW
    letters = dict((n, c) for n, c in logo.letters)
    box = tw.bbox_all(letters["l"])
    check(abs(box[1] - box[0] - stem) < 1e-6, "l is exactly one stem wide")
    t = tw.bbox_all(letters["t"])
    check(abs(t[1] - t[0] - (2 * stem + 2 * tw.T_REACH)) < 1e-6, "t dislocation is exactly one stem")

    # Reveal
    reveal = (KIT / "motion/logo-reveal.svg").read_bytes()
    check(len(reveal) < 2000, f"logo reveal is {len(reveal)} bytes")
    check(b"<script" not in reveal and b"prefers-reduced-motion" in reveal, "reveal has no script and honours reduced motion")

    # With reduced motion the reveal must simply show the finished logo.
    w, h = 1412, 253
    text = reveal.decode()
    vb = re.search(r'viewBox="([^"]+)"', text).group(1)
    still = bk.reveal_still(text, w, h)
    lockup = re.sub(r'viewBox="[^"]+"', f'viewBox="{vb}"', (KIT / "logo/svg/sonobolt-horizontal-on-dark.svg").read_text(encoding="utf-8"), count=1)
    ref = bk.screenshot(lockup, w, h, bk.DARK)
    diff = np.abs(np.asarray(still.convert("L"), float) - np.asarray(ref.convert("L"), float))
    check((diff > 128).mean() < 0.002, f"reveal's final state matches the lockup ({(diff > 128).mean() * 100:.3f}% of pixels differ)")

    # Symbol: one source, no sb icon
    for f in KIT.rglob("*.svg"):
        if f.name not in ("symbol.svg", "symbol-small.svg", "favicon.svg", "splice-wordmark-source.svg"):
            text = f.read_text(encoding="utf-8")
            if "scale(" in text and "<path" in text and "wordmark" not in f.name and "reveal" not in f.name:
                check(logo.sym in text, f"{f.relative_to(KIT).as_posix()} uses src/symbol.svg")
    names = [f.as_posix().lower() for f in KIT.rglob("*")]
    check(not any(re.search(r"(^|[/_-])sb([/_.-]|$)|splice-icon", n) for n in names), "no sb icon in the kit")

    # Raster, when built
    if (KIT / "app/ios/AppIcon-1024.png").exists():
        ios = png("app/ios/AppIcon-1024.png")
        check(ios.size == (1024, 1024) and ios.mode == "RGB", "iOS icon is 1024 with no alpha")
        fg = png("app/android/adaptive-foreground-432.png").convert("RGBA")
        a = np.asarray(fg)[..., 3]
        ys, xs = np.nonzero(a > 8)
        reach = float(np.hypot(xs - 215.5, ys - 215.5).max())
        check(fg.size == (432, 432) and a[0, 0] == 0 and reach <= 132, f"Android foreground is transparent, ink reaches {reach:.0f}px of the 132px safe circle")
        bg = np.asarray(png("app/android/adaptive-background-432.png").convert("RGB"))
        check((bg == bg[0, 0]).all() and "#%02X%02X%02X" % tuple(bg[0, 0]) == bk.DARK, "Android background is flat near-black")
        for rel, size in (("app/web/favicon-16.png", (16, 16)), ("app/web/favicon-32.png", (32, 32)), ("app/web/apple-touch-icon-180.png", (180, 180)), ("social/open-graph-1200x630.png", (1200, 630))):
            check(png(rel).size == size, f"{rel} is {size[0]}x{size[1]}")
        check(png("app/web/apple-touch-icon-180.png").mode == "RGB", "Apple touch icon has no alpha")
        for name, size in bk.AVATAR:
            check(png(name + ".png").size == (size, size), f"{name}.png is {size} square")
        for name, w, h, _ in bk.BANNER:
            check(png(name + ".png").size == (w, h), f"{name}.png is {w}x{h}")

    # Guide and copy
    guide = KIT / "guide/BRAND-GUIDE.html"
    if guide.exists():
        text = re.sub(r"<[^>]+>", " ", guide.read_text(encoding="utf-8")).lower()
        banned = r"first in the world|world's first|smartest|the best|best-in-class|revolutionary|industry-leading|\bunmatched\b|\bunrivalled\b"
        allowed = "claims like"
        hits = [m.group(0) for m in re.finditer(banned, text) if allowed not in text[max(0, m.start() - 60):m.start()]]
        check(not hits, f"no unproven claims in the guide {hits or ''}")
        check((KIT / "BRAND-GUIDE.pdf").exists(), "BRAND-GUIDE.pdf exists")

    # Fonts and size
    for name in ("MartianMono-Variable.ttf", "HostGrotesk-Variable.ttf", "OFL-MartianMono.txt", "OFL-HostGrotesk.txt"):
        check((KIT / "fonts" / name).exists(), f"fonts/{name} present")
    total = sum(f.stat().st_size for f in KIT.rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    check(total < 15 * 1024 * 1024, f"kit is {total / 1024 / 1024:.2f} MB")
    print(f"failures={len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
