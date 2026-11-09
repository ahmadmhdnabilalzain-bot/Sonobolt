"""Contact sheet of the world stills (world_capture.py): one row per page, phone and desktop, English then Arabic where taken.
python site-v3/tools/world_sheet.py OUT_DIR [pattern]   writes OUT_DIR/contact-sheet.jpg (or OUT_DIR/sheet-<pattern>.jpg)"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAGES = ["create-empty", "create-5-songs", "create-zip", "confirm", "progress-1-desk", "progress-2-lanes", "progress-3-driver",
         "ready", "my-mixes", "signup", "terms"]
out = Path(sys.argv[1])
pat = sys.argv[2] if len(sys.argv) > 2 else ""
H = 560
cols = [("en", "phone"), ("en", "desktop"), ("ar", "phone"), ("ar", "desktop")]
rows = []
for p in PAGES:
    cells = []
    for lang, view in cols:
        f = out / f"{p}-{lang}-{view}.jpg"
        cells.append(Image.open(f).convert("RGB") if f.exists() and pat in p else None)
    if any(cells):
        rows.append((p, cells))
font = ImageFont.load_default(size=28)
widths = [0] * len(cols)
for _, cells in rows:
    for i, c in enumerate(cells):
        if c:
            widths[i] = max(widths[i], round(c.width * H / c.height))
widths = [w for w in widths]
W = 300 + sum(w + 20 for w in widths if w)
sheet = Image.new("RGB", (W, 60 + len(rows) * (H + 20)), (11, 11, 12))
d = ImageDraw.Draw(sheet)
x = 300
for (lang, view), w in zip(cols, widths):
    if w:
        d.text((x, 16), f"{lang.upper()} {view}", fill=(200, 200, 200), font=font)
        x += w + 20
for r, (name, cells) in enumerate(rows):
    y = 60 + r * (H + 20)
    d.text((16, y + 10), name, fill=(230, 230, 230), font=font)
    x = 300
    for c, w in zip(cells, widths):
        if not w:
            continue
        if c:
            sheet.paste(c.resize((round(c.width * H / c.height), H), Image.LANCZOS), (x, y))
        x += w + 20
dst = out / (f"sheet-{pat}.jpg" if pat else "contact-sheet.jpg")
if sheet.width > 6000:
    sheet = sheet.resize((6000, round(sheet.height * 6000 / sheet.width)), Image.LANCZOS)
sheet.save(dst, quality=86)
print(dst, sheet.size)
