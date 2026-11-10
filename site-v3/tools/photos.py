"""Grades the site's photographs into the brand and writes them for the web.

    python3 tools/photos.py ORIGINALS_DIR

ORIGINALS_DIR holds each source named by its "file" in assets/photos/photos.json (.jpg, .jpeg, .png or .webp). The originals
stay out of Git. For each photo: crop, blur any region listed (a sign or a logo), grade (mostly monochrome, deep blacks, the
brand's cobalt in the shadows and copper in the highlights, both faint), then AVIF and WebP at 480, 960, 1600 and 2400 px
wide (no wider than the source), and a 24 px placeholder that the page shows blurred while the photo loads. Writes the
results into photos.json "out", which the build reads. Needs Pillow with AVIF (Pillow 11.3 or later).
"""
import base64, io, json, os, sys
from PIL import Image, ImageFilter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'assets', 'photos')
WIDTHS = [480, 960, 1600, 2400]
INK = np.array([11, 11, 12]) / 255
COBALT = np.array([0x6E, 0x9B, 0xF0]) / 255
COPPER = np.array([0xE0, 0x91, 0x5A]) / 255


def grade(im):
    a = np.asarray(im.convert('RGB')).astype(np.float32) / 255
    lum = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    grey = lum[..., None].repeat(3, 2)
    a = grey + (a - grey) * 0.22                     # most of the colour out: the photos sit in a black and white site
    l = np.clip(lum, 0, 1)[..., None]
    curve = np.clip((l - 0.035) / 0.93, 0, 1) ** 1.18  # deep blacks, highlights kept
    a = a * (curve / np.maximum(l, 1e-4))
    sh = (1 - l) ** 3 * 0.10                          # cobalt in the shadows, copper in the highlights, faintly
    hi = l ** 3 * 0.10
    a = a * (1 - sh - hi) + COBALT * sh * np.maximum(a.mean(2, keepdims=True), 0.08) * 2.2 + COPPER * hi
    a = np.maximum(a, INK)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def main(src_dir):
    path = os.path.join(OUT, 'photos.json')
    man = json.load(open(path, encoding='utf-8'))
    out = {}
    for s in man['sources']:
        f = next((os.path.join(src_dir, s['file'] + e) for e in ('.jpg', '.jpeg', '.png', '.webp') if os.path.exists(os.path.join(src_dir, s['file'] + e))), None)
        if not f:
            print('missing original', s['file'], '- skipped'); continue
        im = Image.open(f).convert('RGB')
        W, H = im.size
        x0, y0, x1, y1 = s.get('crop', [0, 0, 1, 1])
        im = im.crop((round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H)))
        W, H = im.size
        for bx0, by0, bx1, by1 in s.get('blur', []):
            box = (round(bx0 * W), round(by0 * H), round(bx1 * W), round(by1 * H))
            im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(radius=W / 90)), box)
        im = grade(im)
        widths = [w for w in WIDTHS if w <= W] or [W]
        for w in widths:
            r = im.resize((w, round(H * w / W)), Image.LANCZOS)
            r.save(os.path.join(OUT, f"{s['id']}-{w}.avif"), quality=58 if w <= 960 else 52, speed=4)
            r.save(os.path.join(OUT, f"{s['id']}-{w}.webp"), quality=74, method=6)
        ph = im.resize((24, round(H * 24 / W)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))
        b = io.BytesIO(); ph.save(b, 'WEBP', quality=40)
        out[s['id']] = {'w': W, 'h': H, 'widths': widths, 'ph': 'data:image/webp;base64,' + base64.b64encode(b.getvalue()).decode()}
        print(s['id'], W, H, widths)
    man['out'] = out
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2); fh.write('\n')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
