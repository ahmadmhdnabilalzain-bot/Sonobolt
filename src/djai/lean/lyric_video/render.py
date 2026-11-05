"""Our own kinetic-type renderer: words as alpha sprites over a background, YUV 4:2:0 frames streamed to ffmpeg.

Why it is cheap on long mixes: a frame is computed only where something moved. Text is one colour, so a frame is the
background plus one alpha plane over the dirty rectangle; a frame identical to the last (a held line, an instrumental)
isn't composed at all. Sprites live only while their line is on screen, and frames go straight down a pipe, so memory
does not grow with mix length. ``DriftingPhoto`` is the exception: it recomposes every frame, so it is for short pieces.

Why 60 fps: the owner's bar is that the lyrics move with the audio exactly. A word's emphasis sits on the frame nearest
its measured onset, so at 60 fps it can be at most 8.3 ms off. Motion is computed for every frame, never duplicated from
a lower rate. Text at rest repeats a frame and costs almost nothing to encode, so the extra frames are paid for in the
moving parts.

Why no B-frames: without them the video needs no composition offset, so the first frame's time doesn't depend on a player
honouring an edit list. The bit-rate cost is small on this content.

Typography: Pillow's basic layout has no GPOS, so Latin words are set glyph by glyph with the font's own advances and
pair kerning, at 4x, then reduced. Arabic is drawn as one shaped run (``script.visual``) so its joins stay exact.
"""
from __future__ import annotations

import bisect
import math
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .script import direction, script_of, visual
from .timeline import Line

FONTS = Path(__file__).parent / "fonts"
LATIN_FONT = FONTS / "HostGrotesk-Variable.ttf"
ARABIC_FONT = FONTS / "Vazirmatn-Variable.ttf"
PAPER = (0x0B, 0x0B, 0x0C)
INK = (0xF4, 0xF4, 0xF2)
SS = 4                   # text is drawn at this multiple, then reduced
MAX_IMAGE_PIXELS = 50_000_000
MIN_CONTRAST = 7.0       # WCAG AAA for normal text; our type is large, so this is a margin


@dataclass(frozen=True)
class Style:
    """Type and motion. Times in ms, distances in px at the frame's own size."""
    weight: int = 700
    tiers: tuple[int, ...] = (150, 120, 96, 76, 62)
    tracking: float = -0.012    # em, display sizes run tight; Arabic letters join, so never there
    line_height: float = 1.06
    anchor_y: float = 0.47      # block centre, slightly above the middle for the eye
    margin_x: float = 0.08      # inside the 5% title-safe edge (SMPTE ST 2046-1)
    margin_y: float = 0.10
    zone: tuple[float, float] | None = None   # (top, bottom) as frame fractions when part of the frame is taken
    max_rows: int = 2
    enter_ms: float = 420       # cubic-bezier(.16,1,.3,1): quick arrival, long settle
    enter_rise: float = 34
    stagger_ms: float = 28      # per word in reading order ...
    stagger_max_ms: float = 180
    exit_ms: float = 220        # exits run shorter than entrances, the eye has moved on
    exit_fall: float = 18
    ghost: float = 0.26         # a word not yet sung: readable ahead of the voice, clearly not now
    sung: float = 0.86          # a word just sung steps back from the active one
    attack_ms: float = 33       # the light and the pop reach their peak ON the onset frame, so this ramp never reads late
    settle_ms: float = 420      # from the onset the word settles into place
    lit_rise: float = 0.0
    sung_ms: float = 300
    pop_down_ms: float = 260
    pop_scale: tuple[float, float] = (0.03, 0.05)   # at emphasis 0, plus at emphasis 1
    pop_lift: tuple[float, float] = (3.0, 7.0)


CLUB = Style()
# Whispered, bleak: light strokes, words surfacing out of the dark, no bounce. Light itself is the emphasis.
QUIET = Style(weight=400, tiers=(104, 88, 74, 62, 54), tracking=-0.006, line_height=1.14, enter_ms=700, enter_rise=0.0,
              stagger_ms=0, stagger_max_ms=0, exit_ms=500, exit_fall=0, ghost=0.16, sung=0.78, lit_rise=6.0,
              settle_ms=600, sung_ms=900, pop_down_ms=1.0, pop_scale=(0.0, 0.0), pop_lift=(0.0, 0.0), max_rows=3)


# ---------------------------------------------------------------- easing
def _bezier_lut(x1: float, y1: float, x2: float, y2: float, n: int = 512) -> np.ndarray:
    ts = np.linspace(0.0, 1.0, 4096)
    xs = 3 * (1 - ts) ** 2 * ts * x1 + 3 * (1 - ts) * ts ** 2 * x2 + ts ** 3
    ys = 3 * (1 - ts) ** 2 * ts * y1 + 3 * (1 - ts) * ts ** 2 * y2 + ts ** 3
    return np.interp(np.linspace(0.0, 1.0, n), xs, ys)


_OUT = _bezier_lut(0.16, 1.0, 0.3, 1.0)
_IN = _bezier_lut(0.4, 0.0, 1.0, 1.0)
_IN_OUT = _bezier_lut(0.65, 0.0, 0.35, 1.0)


def ease(lut: np.ndarray, p: float) -> float:
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    return float(lut[int(p * (len(lut) - 1))])


# ---------------------------------------------------------------- fonts
class Face:
    """One weight of a font: Pillow for drawing, the font's own metrics and pair kerning for spacing."""

    def __init__(self, path: Path, weight: int):
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        self.path, self.weight = path, weight
        tt = instancer.instantiateVariableFont(TTFont(path), {"wght": weight})
        self.upem = tt["head"].unitsPerEm
        self.cmap = tt.getBestCmap()
        self.hmtx = {g: tt["hmtx"][g][0] for g in tt.getGlyphOrder()}
        self._kern = _kern_subtables(tt)
        self._pair: dict[tuple[str, str], int] = {}

    def has(self, c: str) -> bool:
        return ord(c) in self.cmap

    def advance(self, c: str) -> float:
        return self.hmtx[self.cmap[ord(c)]] / self.upem

    def kern(self, a: str, b: str) -> float:
        key = (self.cmap[ord(a)], self.cmap[ord(b)])
        v = self._pair.get(key)
        if v is None:
            v = self._pair[key] = _pair_value(self._kern, *key)
        return v / self.upem

    @lru_cache(maxsize=16)
    def pil(self, px: int) -> ImageFont.FreeTypeFont:
        f = ImageFont.truetype(str(self.path), px, layout_engine=ImageFont.Layout.BASIC)
        f.set_variation_by_axes([self.weight])
        return f


def _kern_subtables(tt) -> list[list]:
    """The pair-positioning subtables of the ``kern`` feature, one list per lookup."""
    if "GPOS" not in tt:
        return []
    table = tt["GPOS"].table
    idx = sorted({i for fr in table.FeatureList.FeatureRecord if fr.FeatureTag == "kern" for i in fr.Feature.LookupListIndex})
    out = []
    for i in idx:
        subs = []
        for st in table.LookupList.Lookup[i].SubTable:
            st = getattr(st, "ExtSubTable", st)
            if st.LookupType == 2:
                subs.append(st)
        out.append(subs)
    return out


def _pair_value(lookups: list[list], a: str, b: str) -> int:
    """XAdvance adjustment of the first matching subtable of each lookup (OpenType's rule)."""
    total = 0
    for subs in lookups:
        for st in subs:
            if a not in st.Coverage.glyphs:
                continue
            if st.Format == 1:
                ps = st.PairSet[st.Coverage.glyphs.index(a)]
                rec = next((r for r in ps.PairValueRecord if r.SecondGlyph == b), None)
                if rec is None:
                    continue
                total += (rec.Value1.XAdvance or 0) if rec.Value1 else 0
            else:
                c1 = st.ClassDef1.classDefs.get(a, 0)
                c2 = st.ClassDef2.classDefs.get(b, 0)
                v = st.Class1Record[c1].Class2Record[c2].Value1
                total += (v.XAdvance or 0) if v else 0
            break
    return total


@lru_cache(maxsize=8)
def face(path: Path, weight: int) -> Face:
    return Face(path, weight)


def face_for(word: str, weight: int) -> Face | None:
    """The face that can draw the word, or None: such a word is hidden, never shown as empty boxes."""
    script = script_of(word)
    if script == "arabic":
        f = face(ARABIC_FONT, weight)
        return f if all(f.has(c) for c in visual(word, f.has)) else None
    if script == "latin":
        f = face(LATIN_FONT, weight)
        return f if all(f.has(c) for c in word) else None
    return None


def can_draw(word: str, weight: int = 700) -> bool:
    return face_for(word, weight) is not None


def measure(word: str, f: Face, size: float, tracking: float) -> float:
    if f.path == ARABIC_FONT:
        return f.pil(int(size * SS)).getlength(visual(word, f.has)) / SS
    w = 0.0
    for i, c in enumerate(word):
        w += f.advance(c) * size
        if i + 1 < len(word):
            w += (f.kern(c, word[i + 1]) + tracking) * size
    return w


# ---------------------------------------------------------------- sprites and layout
@dataclass(slots=True)
class Sprite:
    alpha: np.ndarray       # uint8, at the frame's scale
    master: Image.Image     # SS x, for scaled drawing
    left: float             # sprite origin relative to the word's pen x and baseline
    top: float


def rasterize(word: str, f: Face, size: int, tracking: float) -> Sprite:
    font = f.pil(size * SS)
    asc, desc = font.getmetrics()
    pad = max(2, size // 8) * SS
    width = measure(word, f, size, tracking) * SS
    img = Image.new("L", (int(math.ceil(width)) + 2 * pad, asc + desc + 2 * pad), 0)
    draw = ImageDraw.Draw(img)
    base = pad + asc
    if f.path == ARABIC_FONT:
        draw.text((pad, base), visual(word, f.has), font=font, fill=255, anchor="ls")
    else:
        x = float(pad)
        for i, c in enumerate(word):
            draw.text((round(x), base), c, font=font, fill=255, anchor="ls")
            x += f.advance(c) * size * SS
            if i + 1 < len(word):
                x += (f.kern(c, word[i + 1]) + tracking) * size * SS
    # keep the reduced size an exact multiple, so master and sprite share a scale
    w4, h4 = img.width // SS * SS, img.height // SS * SS
    img = img.crop((0, 0, w4, h4))
    return Sprite(np.asarray(img.reduce(SS), np.uint8), img, -pad / SS, -(pad + asc) / SS)


@dataclass(slots=True)
class Placed:
    word_index: int
    x: float            # pen x
    baseline: float
    width: float
    face: Face
    sprite: Sprite | None = None


@dataclass(slots=True)
class Block:
    line: Line
    size: int
    placed: list[Placed]


def wrap(widths: list[float], space: float, rows: int) -> list[tuple[int, int]]:
    """Split words into ``rows`` runs as even as possible (least squares against the mean). A sad last row costs."""
    n = len(widths)
    rows = min(rows, n)
    target = (sum(widths) + space * (n - rows)) / rows
    best = {(0, 0): (0.0, None)}
    for r in range(1, rows + 1):
        for j in range(r, n - (rows - r) + 1):
            for i in range(r - 1, j):
                if (r - 1, i) not in best:
                    continue
                w = sum(widths[i:j]) + space * (j - i - 1)
                c = best[(r - 1, i)][0] + (w - target) ** 2
                if (r, j) not in best or c < best[(r, j)][0]:
                    best[(r, j)] = (c, i)
    cuts, j = [], n
    for r in range(rows, 0, -1):
        i = best[(r, j)][1]
        cuts.append((i, j))
        j = i
    return cuts[::-1]


def layout(line: Line, style: Style, frame: tuple[int, int]) -> Block:
    """Largest size whose rows fit the safe area; left-aligned on the margin, right-aligned when the line is RTL."""
    w_f, h_f = frame
    x0, x1 = style.margin_x * w_f, (1 - style.margin_x) * w_f
    top, bottom = style.zone if style.zone else (style.margin_y, 1 - style.margin_y)
    top, bottom = top * h_f, bottom * h_f
    words = [w.text for w in line.words]
    faces = [face_for(t, style.weight) for t in words]
    rtl = direction(" ".join(words)) == "rtl"
    room = x1 - x0
    chosen = None
    sizes = list(style.tiers)
    sizes += [int(sizes[-1] * f) for f in (0.9, 0.8, 0.7, 0.6, 0.5)]    # a very long word still fits
    for size in sizes:
        tr = style.tracking if size >= 90 else 0.0
        widths = [measure(t, f, size, 0.0 if f.path == ARABIC_FONT else tr) for t, f in zip(words, faces)]
        space = size * 0.27
        for k in range(1, style.max_rows + 1):
            rows = wrap(widths, space, k)
            fits_w = all(sum(widths[a:b]) + space * (b - a - 1) <= room for a, b in rows)
            step = size * (style.line_height * (1.25 if rtl else 1.0))
            if fits_w and step * len(rows) <= bottom - top:
                chosen = (size, tr, widths, space, rows, step)
                break
        if chosen:
            break
    if chosen is None:
        raise ValueError("line does not fit the frame at any size")
    size, tr, widths, space, rows, step = chosen
    centre = min(max(style.anchor_y * h_f, top + step * len(rows) / 2), bottom - step * len(rows) / 2)
    y = centre - step * len(rows) / 2 + step * 0.78
    placed = []
    for a, b in rows:
        if rtl:
            x = x1
            for i in range(a, b):
                x -= widths[i]
                placed.append(Placed(i, x, y, widths[i], faces[i]))
                x -= space
        else:
            x = x0
            for i in range(a, b):
                placed.append(Placed(i, x, y, widths[i], faces[i]))
                x += widths[i] + space
        y += step
    return Block(line, size, placed)


# ---------------------------------------------------------------- scene
@dataclass(slots=True)
class Draw:
    sprite: Sprite
    x: float
    y: float
    opacity: float
    scale: float = 1.0


@dataclass(slots=True)
class TitleCard:
    text: str = field(repr=False)
    t0: float
    t1: float


class Scene:
    """What is on screen at time t. A pure function of t: sprites are a cache, dropped when their line has gone."""

    def __init__(self, lines: list[Line], style: Style, frame: tuple[int, int], titles: list[TitleCard] | None = None,
                 fps: int = 60):
        self.lines, self.style, self.frame, self.fps = lines, style, frame, fps
        self.titles = titles or []
        self.enters = [ln.enter for ln in lines]
        self.blocks: dict[int, Block] = {}

    def _block(self, k: int) -> Block:
        b = self.blocks.get(k)
        if b is None:
            for old in [j for j in self.blocks if abs(j - k) > 2]:     # bounded, whatever the mix's length
                del self.blocks[old]
            b = self.blocks[k] = layout(self.lines[k], self.style, self.frame)
        return b

    def active(self, t: float) -> list[int]:
        hi = bisect.bisect_right(self.enters, t)
        return [k for k in range(max(0, hi - 3), hi) if t < self.lines[k].leave + self.lines[k].fade]

    def at(self, t: float) -> list[Draw]:
        out = []
        for k in self.active(t):
            out += self._draw_line(self._block(k), t)
        for card in self.titles:
            if card.t0 <= t < card.t1:
                out += self._title(card, t)
        return out

    def emphasis_time(self, w) -> float:
        """The frame a word peaks on: the one nearest its onset, so the error is half a frame at most."""
        return round(w.start * self.fps) / self.fps

    def _draw_line(self, block: Block, t: float) -> list[Draw]:
        s, ln = self.style, block.line
        tr = s.tracking if block.size >= 90 else 0.0
        out = []
        q = ease(_IN, (t - ln.leave) / max(ln.fade, 1e-3))
        eps = 1e-6                  # a frame time is a float, and the onset frame must count as reached
        for p in block.placed:
            w = ln.words[p.word_index]
            delay = min(p.word_index * s.stagger_ms, s.stagger_max_ms) / 1000
            into = ease(_OUT, (t - ln.enter - delay) / (s.enter_ms / 1000))
            on_t = self.emphasis_time(w)
            on = min(1.0, max(0.0, (t + eps - (on_t - s.attack_ms / 1000)) / (s.attack_ms / 1000)))
            base = s.ghost * into
            light = base + (1.0 - base) * on
            if t >= w.end:
                light = 1.0 + (s.sung - 1.0) * ease(_IN_OUT, (t - w.end) / (s.sung_ms / 1000))
            opacity = light * (1.0 - q)
            if opacity <= 0.002:
                continue
            after = t + eps - on_t
            settle = ease(_OUT, after / (s.settle_ms / 1000)) if after > 0 else 0.0
            pop = on if after <= 0 else 1.0 - ease(_IN_OUT, after / (s.pop_down_ms / 1000))
            amp = s.pop_scale[0] + s.pop_scale[1] * w.emph if w.timed else 0.0
            lift = s.pop_lift[0] + s.pop_lift[1] * w.emph if w.timed else 0.0
            dy = (1.0 - into) * s.enter_rise - q * s.exit_fall - pop * lift + (1.0 - settle) * s.lit_rise
            if p.sprite is None:
                p.sprite = rasterize(w.text, p.face, block.size, 0.0 if p.face.path == ARABIC_FONT else tr)
            out.append(Draw(p.sprite, p.x + p.sprite.left, p.baseline + p.sprite.top + dy, opacity, 1.0 + pop * amp))
        return out

    def _title(self, card: TitleCard, t: float) -> list[Draw]:
        s = self.style
        w_f, h_f = self.frame
        size = max(30, h_f // 24)
        f = face_for(card.text.split()[0], 500) if card.text.split() else None
        if f is None:
            return []
        # one run per word would stagger nothing here: the card is one quiet label on the bottom margin
        op = 0.62 * ease(_OUT, (t - card.t0) / 0.6) * (1.0 - ease(_IN, (t - card.t1 + 0.5) / 0.5))
        out, x = [], s.margin_x * w_f
        y = (1 - s.margin_y) * h_f
        for word in card.text.split():
            fw = face_for(word, 500)
            if fw is None:
                return []
            sp = _title_sprite(word, fw, size)
            out.append(Draw(sp, x + sp.left, y + sp.top, op))
            x += measure(word, fw, size, 0.0) + size * 0.27
        return out


@lru_cache(maxsize=64)
def _title_sprite(word: str, f: Face, size: int) -> Sprite:
    return rasterize(word, f, size, 0.0)


# ---------------------------------------------------------------- colour and backgrounds
def rgb_to_yuv(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """BT.709 limited range."""
    r, g, b = (c / 255 for c in rgb)
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (int(round(16 + 219 * y)), int(round(128 + 224 * (b - y) / 1.8556)), int(round(128 + 224 * (r - y) / 1.5748)))


def _planes_from_rgb(a: np.ndarray, dither: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = a.astype(np.float32) / 255
    y = 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]
    u = (x[..., 2] - y) / 1.8556
    v = (x[..., 0] - y) / 1.5748
    yy = 16 + 219 * y
    if dither is not None:      # dark blurred gradients band in 8 bits without it
        yy = yy + dither
    uu = u[::2, ::2] + u[1::2, ::2] + u[::2, 1::2] + u[1::2, 1::2]
    vv = v[::2, ::2] + v[1::2, ::2] + v[::2, 1::2] + v[1::2, 1::2]
    return (np.clip(np.round(yy), 0, 255).astype(np.uint8),
            np.clip(np.round(128 + 56 * uu), 0, 255).astype(np.uint8),
            np.clip(np.round(128 + 56 * vv), 0, 255).astype(np.uint8))


def relative_luminance(rgb: np.ndarray) -> np.ndarray:
    c = rgb.astype(np.float64) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def contrast_with_ink(rgb: np.ndarray) -> float:
    """WCAG contrast of the ink over the brightest 1% of these pixels: the patch a word could land on at worst."""
    lum = float(np.percentile(relative_luminance(rgb), 99))
    ink = float(relative_luminance(np.array(INK, np.float64)))
    return (ink + 0.05) / (lum + 0.05)


def open_photo(path: str | Path, frame: tuple[int, int], scale: float = 1.0) -> Image.Image:
    """Cover-cropped RGB, EXIF rotation honoured, at ``scale`` x the frame. Only the pixels survive: EXIF and location
    data never reach the video."""
    with Image.open(path) as im:
        if im.width * im.height > MAX_IMAGE_PIXELS:
            raise ValueError("image too large")
        im = ImageOps.exif_transpose(im).convert("RGB")
        return ImageOps.fit(im, (int(frame[0] * scale), int(frame[1] * scale)), Image.Resampling.LANCZOS)


def _graded(photo: Image.Image, dim: float, blur: float, zones: list[tuple] | None) -> np.ndarray:
    a = np.asarray(photo.filter(ImageFilter.GaussianBlur(blur)) if blur else photo, np.float32) * dim
    h, w = a.shape[:2]
    # vignette: the eye stays in the frame, and the corners never fight the type
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    a *= (1.0 - 0.45 * np.clip((d - 0.55) / 0.75, 0, 1) ** 2)[..., None]
    for x0, y0, x1, y1, gain in zones or []:     # a block of the picture pushed further back, feathered
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle((x0 * w, y0 * h, x1 * w, y1 * h), fill=255)
        m = np.asarray(mask.filter(ImageFilter.GaussianBlur(h * 0.02)), np.float32) / 255
        a *= (1.0 - (1.0 - gain) * m)[..., None]
    return a


def fit_dim(photo: Image.Image, blur: float, zones: list[tuple] | None, region: tuple[float, float, float, float],
            start: float, min_contrast: float = MIN_CONTRAST) -> tuple[float, float]:
    """The brightest dim that keeps the ink at ``min_contrast`` where text can land, and the contrast it gives."""
    w, h = photo.size
    box = (int(region[0] * w), int(region[1] * h), int(region[2] * w), int(region[3] * h))
    dim = start
    while dim > 0.05:
        c = contrast_with_ink(_graded(photo, dim, blur, zones)[box[1]:box[3], box[0]:box[2]])
        if c >= min_contrast:
            return dim, c
        dim -= 0.02
    return dim, c


@dataclass
class Background:
    """A still: the frame's three planes. Seam for what comes later (a visualizer, licensed clips): anything with
    ``moving = True`` and ``planes(t)`` works, as ``DriftingPhoto`` does; ``Stage`` needs nothing else."""
    y: np.ndarray
    u: np.ndarray
    v: np.ndarray
    moving: bool = False
    note: dict = field(default_factory=dict)

    def planes(self, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.y, self.u, self.v


def solid_background(frame: tuple[int, int], rgb: tuple[int, int, int] = PAPER) -> Background:
    w, h = frame
    y, u, v = rgb_to_yuv(rgb)
    return Background(np.full((h, w), y, np.uint8), np.full((h // 2, w // 2), u, np.uint8),
                      np.full((h // 2, w // 2), v, np.uint8), note={"kind": "solid"})


def _dither(frame: tuple[int, int]) -> np.ndarray:
    return np.random.default_rng(0).uniform(-0.5, 0.5, (frame[1], frame[0])).astype(np.float32)


IMAGE_SAFETY_NOTE = ("Client image: only decoded pixels are used (EXIF and location data dropped), size capped, deleted "
                     "with the mix. No automated moderation: the client's rights confirmation covers it. Faces are not "
                     "analysed.")


def photo_background(path: str | Path, frame: tuple[int, int], *, blur: float = 14.0, dim: float = 0.5,
                     region: tuple[float, float, float, float] | None = None) -> Background:
    """Still photo behind the text: cover crop, blur, dim, with the dim fixed by the contrast check."""
    photo = open_photo(path, frame)
    region = region or (0.05, 0.1, 0.95, 0.9)
    dim, contrast = fit_dim(photo, blur, None, region, dim)
    a = np.clip(_graded(photo, dim, blur, None), 0, 255)
    y, u, v = _planes_from_rgb(a, _dither(frame))
    return Background(y, u, v, note={"kind": "photo", "dim": round(dim, 3), "blur_px": blur,
                                     "contrast_with_ink_p99": round(contrast, 2), "safety": IMAGE_SAFETY_NOTE})


class DriftingPhoto:
    """A slow push-in on a still, moving between the picture itself and a darker, softer grade as the words need it.
    ``grade`` holds 0..1 per frame. Recomposes every frame (about 80 ms at 1080x1920), so it is for short pieces.

    ``zones``: (x0, y0, x1, y1, gain) blocks of the picture pushed back while the grade is on, such as a baked-in title.
    """
    moving = True

    def __init__(self, path: str | Path, frame: tuple[int, int], grade: np.ndarray, fps: int, *,
                 focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.06, blur: float = 5.0, dim: float = 0.42,
                 zones: list[tuple] | None = None, region: tuple[float, float, float, float] = (0.05, 0.1, 0.95, 0.9)):
        self.frame, self.grade, self.fps, self.focus, self.zoom = frame, grade, fps, focus, zoom
        self.sharp = open_photo(path, frame, scale=1.1)
        dim, contrast = fit_dim(self.sharp, blur * 1.1, zones, region, dim)
        self.soft = Image.fromarray(np.clip(_graded(self.sharp, dim, blur * 1.1, zones), 0, 255).astype(np.uint8))
        self.dither = _dither(frame)
        self.note = {"kind": "drifting_photo", "dim": round(dim, 3), "blur_px": blur, "zoom": zoom,
                     "contrast_with_ink_p99": round(contrast, 2), "safety": IMAGE_SAFETY_NOTE}

    def planes(self, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        n = min(int(round(t * self.fps)), len(self.grade) - 1)
        g = float(self.grade[n])
        img = Image.blend(self.sharp, self.soft, g) if 0.0 < g < 1.0 else (self.soft if g >= 1.0 else self.sharp)
        p = n / max(1, len(self.grade) - 1)
        z = 1.0 + (self.zoom - 1.0) * (p * p * (3 - 2 * p) * 0.25 + p * 0.75)      # barely eases in, never stops
        w, h = self.frame
        sw, sh = img.size
        k = sw / w / z
        cx, cy = self.focus[0] * sw, self.focus[1] * sh
        coeffs = (k, 0.0, cx - cx / z, 0.0, k, cy - cy / z)
        a = np.asarray(img.transform((w, h), Image.Transform.AFFINE, coeffs, Image.Resampling.BICUBIC), np.uint8)
        return _planes_from_rgb(a, self.dither)


def grade_curve(lines: list[Line], n_frames: int, fps: int, *, ramp_s: float = 1.6, merge_gap_s: float = 4.0) -> np.ndarray:
    """0 where the picture may stand alone, 1 under words. Gaps too short to look at the picture stay graded."""
    spans: list[list[float]] = []
    for ln in lines:
        if spans and ln.enter - spans[-1][1] < merge_gap_s:
            spans[-1][1] = ln.leave
        else:
            spans.append([ln.enter, ln.leave])
    t = np.arange(n_frames) / fps
    g = np.zeros(n_frames, np.float32)
    for a, b in spans:
        up = np.clip((t - (a - ramp_s)) / ramp_s, 0, 1)
        down = np.clip(((b + ramp_s) - t) / ramp_s, 0, 1)
        s = np.minimum(up, down)
        g = np.maximum(g, s * s * (3 - 2 * s))
    return g


# ---------------------------------------------------------------- compositing
class Stage:
    """The frame buffer. Everything outside the dirty rectangle is the background, always."""

    def __init__(self, frame: tuple[int, int], background, ink: tuple[int, int, int] = INK):
        self.w, self.h = frame
        self.bg = background
        self.ink = rgb_to_yuv(ink)
        self.buf = bytearray(self.w * self.h * 3 // 2)
        view = np.frombuffer(self.buf, np.uint8)
        n, m = self.w * self.h, self.w * self.h // 4
        self.Y = view[:n].reshape(self.h, self.w)
        self.U = view[n:n + m].reshape(self.h // 2, self.w // 2)
        self.V = view[n + m:].reshape(self.h // 2, self.w // 2)
        y, u, v = background.planes(0.0)
        self.Y[:], self.U[:], self.V[:] = y, u, v
        self.prev: tuple[int, int, int, int] | None = None

    def _box(self, d: Draw) -> tuple[int, int, int, int]:
        if d.scale == 1.0:
            w, h = d.sprite.alpha.shape[1], d.sprite.alpha.shape[0]
            x, y = d.x, d.y
        else:
            w0, h0 = d.sprite.alpha.shape[1], d.sprite.alpha.shape[0]
            w, h = int(round(w0 * d.scale)), int(round(h0 * d.scale))
            x, y = d.x - (w - w0) / 2, d.y - (h - h0) / 2
        x0, y0 = int(math.floor(x)), int(math.floor(y))
        return x0, y0, x0 + w + 2, y0 + h + 2

    def compose(self, draws: list[Draw], t: float) -> None:
        boxes = [self._box(d) for d in draws]
        rect = None
        if boxes:
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
            x0, y0 = max(0, x0 & ~1), max(0, y0 & ~1)
            x1, y1 = min(self.w, (x1 + 1) & ~1), min(self.h, (y1 + 1) & ~1)
            rect = (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None
        by, bu, bv = self.bg.planes(t)
        if self.bg.moving:
            self.Y[:], self.U[:], self.V[:] = by, bu, bv
            dirty = rect
        else:
            dirty = rect if self.prev is None else (self.prev if rect is None else (
                min(rect[0], self.prev[0]), min(rect[1], self.prev[1]), max(rect[2], self.prev[2]), max(rect[3], self.prev[3])))
        if dirty is not None:
            x0, y0, x1, y1 = dirty
            a = np.zeros((y1 - y0, x1 - x0), np.uint8)
            for d in draws:
                _blit(a, x0, y0, d)
            self._blend(self.Y[y0:y1, x0:x1], by[y0:y1, x0:x1], a, self.ink[0])
            half = ((a[::2, ::2].astype(np.uint16) + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) >> 2).astype(np.uint16)
            c = (y0 // 2, y1 // 2, x0 // 2, x1 // 2)
            self._blend(self.U[c[0]:c[1], c[2]:c[3]], bu[c[0]:c[1], c[2]:c[3]], half, self.ink[1])
            self._blend(self.V[c[0]:c[1], c[2]:c[3]], bv[c[0]:c[1], c[2]:c[3]], half, self.ink[2])
        self.prev = rect

    @staticmethod
    def _blend(dst: np.ndarray, bg: np.ndarray, a: np.ndarray, ink: int) -> None:
        b = bg.astype(np.int32)
        dst[:] = (b + ((ink - b) * a.astype(np.int32) + 127) // 255).astype(np.uint8)


def _blit(a: np.ndarray, ax: int, ay: int, d: Draw) -> None:
    """Sprite into the alpha plane at a fractional position; overlapping text takes the larger alpha."""
    if d.scale == 1.0:
        m = d.sprite.alpha.astype(np.uint16)
        x, y = d.x, d.y
    else:
        h0, w0 = d.sprite.alpha.shape
        w, h = max(1, int(round(w0 * d.scale))), max(1, int(round(h0 * d.scale)))
        m = np.asarray(d.sprite.master.resize((w, h), Image.Resampling.BOX), np.uint16)
        x, y = d.x - (w - w0) / 2, d.y - (h - h0) / 2
    ix, iy = int(math.floor(x)), int(math.floor(y))
    fx, fy = int((x - ix) * 256), int((y - iy) * 256)
    if fx >= 4:
        m = np.pad(m, ((0, 0), (0, 1)))
        m[:, 1:] = (m[:, 1:] * (256 - fx) + m[:, :-1] * fx) >> 8
        m[:, 0] = (m[:, 0] * (256 - fx)) >> 8
    if fy >= 4:
        m = np.pad(m, ((0, 1), (0, 0)))
        m[1:, :] = (m[1:, :] * (256 - fy) + m[:-1, :] * fy) >> 8
        m[0, :] = (m[0, :] * (256 - fy)) >> 8
    m = (m * int(round(d.opacity * 256))) >> 8
    px, py = ix - ax, iy - ay
    x0, y0 = max(0, px), max(0, py)
    x1, y1 = min(a.shape[1], px + m.shape[1]), min(a.shape[0], py + m.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    roi = a[y0:y1, x0:x1]
    np.maximum(roi, m[y0 - py:y1 - py, x0 - px:x1 - px].astype(np.uint8), out=roi)


def frame_key(draws: list[Draw]) -> tuple:
    """Two frames with the same key are the same picture over a still background."""
    return tuple((id(d.sprite), round(d.x * 64), round(d.y * 64), round(d.opacity * 255), round(d.scale * 2048)) for d in draws)


# ---------------------------------------------------------------- output
def peak_rss_mb() -> float | None:
    """This process's peak memory. ffmpeg's is its own, see the report."""
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except ImportError:
        pass
    try:
        import ctypes
        from ctypes import wintypes

        class _C(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", ctypes.c_size_t), ("f", ctypes.c_size_t)]
        c = _C()
        c.cb = ctypes.sizeof(c)
        proc = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_C), wintypes.DWORD]
        ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 2 ** 20
    except (OSError, AttributeError, ValueError):
        return None


def encoder_args(frame: tuple[int, int], fps: int, audio: Path, start_s: float, duration_s: float, out: Path,
                 audio_kbps: int = 320) -> list[str]:
    """H.264 and AAC, no audio filter of any kind. Tags are dropped: an upload's tags can hold its lyrics.

    aq-mode 3 spends bits in dark areas, where flat near-black shows blocks first. CRF 19 keeps thin strokes clean; a
    still frame costs almost nothing at any CRF."""
    w, h = frame
    return ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", str(fps),
            "-i", "pipe:0", "-ss", f"{start_s:.6f}", "-t", f"{duration_s:.6f}", "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1", "-map_chapters", "-1", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "19", "-profile:v", "high", "-pix_fmt", "yuv420p", "-bf", "0",
            "-x264-params", f"aq-mode=3:keyint={fps * 10}:min-keyint={fps}:rc-lookahead=20:threads=6",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:a", "aac", "-b:a", f"{audio_kbps}k", "-movflags", "+faststart", "-shortest", str(out)]


def render_video(lines: list[Line], audio: str | Path, out: str | Path, *, frame: tuple[int, int] = (1920, 1080),
                 fps: int = 60, style: Style = CLUB, background=None, titles: list[TitleCard] | None = None,
                 start_s: float = 0.0, duration_s: float, progress=None, should_stop=None) -> dict:
    """Stream the frames of [start_s, start_s + duration_s) to ffmpeg. Written to a temporary name and moved into place,
    so a killed render leaves no half file under the final name."""
    out = Path(out)
    background = background or solid_background(frame)
    scene = Scene(lines, style, frame, titles, fps)
    stage = Stage(frame, background)
    n0, n = int(round(start_s * fps)), int(math.ceil(duration_s * fps))
    tmp = out.with_name(out.stem + ".part" + out.suffix)
    t_begin = time.monotonic()
    stats = {"frames": n, "composed_frames": 0}
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(encoder_args(frame, fps, Path(audio), start_s, duration_s, tmp), stdin=subprocess.PIPE,
                                stderr=err, bufsize=0)
        try:
            last = object()
            view = memoryview(stage.buf)
            for i in range(n):
                t = (n0 + i) / fps
                draws = scene.at(t)
                key = frame_key(draws)
                if background.moving or key != last:
                    stage.compose(draws, t)
                    stats["composed_frames"] += 1
                    last = key
                proc.stdin.write(view)
                if progress and i % (fps * 5) == 0:
                    progress(i / n)
                if should_stop and i % fps == 0 and should_stop():
                    raise InterruptedError("stopped")
            proc.stdin.close()
            if proc.wait() != 0:
                raise OSError("encoder failed")
        except (OSError, InterruptedError, BrokenPipeError):
            proc.kill()
            proc.wait()
            tmp.unlink(missing_ok=True)
            err.seek(0)
            detail = err.read().decode("utf-8", "replace")[-400:]
            raise RuntimeError(f"lyric video encode failed: {detail}") from None
    os.replace(tmp, out)
    stats["wall_s"] = round(time.monotonic() - t_begin, 2)
    stats["python_peak_rss_mb"] = peak_rss_mb()
    stats["bytes"] = out.stat().st_size
    return stats
