"""Tune the approved Splice wordmark: thicken the outline, redraw l and t exactly, respace.

Thickening offsets every contour away from the ink by `grow` units, fitting a cubic to the true
offset of each segment. l and t are straight strokes, so they are rebuilt from the stem width to
keep the t's dislocation at exactly one stroke, which a plain offset would break.
"""
import math
import re

import numpy as np

SMOOTH_DEG = 8.0  # joins flatter than this are treated as smooth
FIT_TOL = 0.15    # units on the 746-high master


def _line(a, b):
    return np.array([a, a + (b - a) / 3, a + (b - a) * 2 / 3, b])


def parse(d):
    """Return closed contours as lists of (4x2 cubic array, is_line)."""
    contours = []
    for sub in re.findall(r"M[^M]+", d):
        toks = re.findall(r"[MCLHVZ]|-?\d+\.?\d*", sub)
        segs, cur, i, start = [], None, 0, None
        while i < len(toks):
            c = toks[i]
            i += 1
            if c == "M":
                cur = start = np.array([float(toks[i]), float(toks[i + 1])])
                i += 2
            elif c == "C":
                while i < len(toks) and toks[i] not in "MCLHVZ":
                    p = np.array([float(x) for x in toks[i:i + 6]]).reshape(3, 2)
                    i += 6
                    segs.append((np.vstack([cur, p]), False))
                    cur = p[2]
            elif c == "L":
                while i < len(toks) and toks[i] not in "MCLHVZ":
                    p = np.array([float(toks[i]), float(toks[i + 1])])
                    i += 2
                    segs.append((_line(cur, p), True))
                    cur = p
            elif c == "Z":
                if np.linalg.norm(cur - start) > 1e-6:
                    segs.append((_line(cur, start), True))
                cur = start
        contours.append(segs)
    return contours


def bez(c, t):
    t = np.asarray(t)[..., None]
    return (1 - t) ** 3 * c[0] + 3 * (1 - t) ** 2 * t * c[1] + 3 * (1 - t) * t ** 2 * c[2] + t ** 3 * c[3]


def dbez(c, t):
    t = np.asarray(t)[..., None]
    return 3 * (1 - t) ** 2 * (c[1] - c[0]) + 6 * (1 - t) * t * (c[2] - c[1]) + 3 * t ** 2 * (c[3] - c[2])


def split(c, t):
    a = c[0] + (c[1] - c[0]) * t
    b = c[1] + (c[2] - c[1]) * t
    e = c[2] + (c[3] - c[2]) * t
    ab = a + (b - a) * t
    be = b + (e - b) * t
    m = ab + (be - ab) * t
    return np.array([c[0], a, ab, m]), np.array([m, be, e, c[3]])


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n == 0, 1, n)


def end_tangents(c):
    d0 = c[1] - c[0] if np.linalg.norm(c[1] - c[0]) > 1e-6 else c[2] - c[0]
    d1 = c[3] - c[2] if np.linalg.norm(c[3] - c[2]) > 1e-6 else c[3] - c[1]
    return unit(d0), unit(d1)


def offset_cubic(c, dist):
    """Fit cubics to the true offset along the normal (dy, -dx), times dist."""
    ts = np.linspace(0, 1, 49)
    tan = unit(dbez(c, ts))
    tan[0], tan[-1] = end_tangents(c)
    q = bez(c, ts) + dist * np.stack([tan[:, 1], -tan[:, 0]], axis=1)
    return _fit(q, tan[0], tan[-1], FIT_TOL)


def poly(segs, n=24):
    return np.vstack([bez(c, np.linspace(0, 1, n)[:-1]) for c, _ in segs])


def signed_area(segs):
    pts = poly(segs)
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def inside(pt, pts):
    x, y = pt
    hit = False
    x0, y0 = pts[-1]
    for x1, y1 in pts:
        if (y1 > y) != (y0 > y) and x < (x0 - x1) * (y - y1) / (y0 - y1) + x1:
            hit = not hit
        x0, y0 = x1, y1
    return hit


def seg_cross(p, q):
    """Last crossing along p of two polylines, as fractional indices."""
    found = None
    for i in range(len(p) - 1):
        a, b = p[i], p[i + 1]
        for j in range(len(q) - 1):
            c, d = q[j], q[j + 1]
            den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
            if abs(den) < 1e-9:
                continue
            s = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
            u = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den
            if 0 <= s <= 1 and 0 <= u <= 1:
                found = (i + s, j + u)
    return found


def _shift_line(c, dist):
    t = unit(c[3] - c[0])
    n = np.array([t[1], -t[0]])
    return _line(c[0] + n * dist, c[3] + n * dist)


def _move_end(group, m):
    c, is_line = group[-1]
    c = c.copy()
    if is_line:
        c = _line(c[0], m)
    else:
        c[2] += m - c[3]
        c[3] = m
    group[-1] = (c, is_line)


def _move_start(group, m):
    c, is_line = group[0]
    c = c.copy()
    if is_line:
        c = _line(m, c[3])
    else:
        c[1] += m - c[0]
        c[0] = m
    group[0] = (c, is_line)


def offset_contour(segs, dist):
    groups = [[(f, ln) for f in ([_shift_line(c, dist)] if ln else offset_cubic(c, dist))] for c, ln in segs]
    n = len(groups)
    for i in range(n):
        _, ta = end_tangents(segs[i][0])
        tb, _ = end_tangents(segs[(i + 1) % n][0])
        cross = ta[0] * tb[1] - ta[1] * tb[0]
        angle = math.degrees(math.atan2(abs(cross), float(ta @ tb)))
        A, B = groups[i], groups[(i + 1) % n]
        pa, pb = A[-1][0][3], B[0][0][0]
        if angle < SMOOTH_DEG:
            m = (pa + pb) / 2
            _move_end(A, m)
            _move_start(B, m)
            continue
        s = ((pb[0] - pa[0]) * tb[1] - (pb[1] - pa[1]) * tb[0]) / cross
        miter = pa + s * ta
        if cross * dist > 0:  # the offset opens a gap: extend both sides to the miter
            if A[-1][1]:
                _move_end(A, miter)
            else:
                A.append((_line(pa, miter), True))
            if B[0][1]:
                _move_start(B, miter)
            else:
                B.insert(0, (_line(miter, pb), True))
        else:  # the offsets overlap: cut both at their crossing
            ca, cb = A[-1][0], B[0][0]
            ts = np.linspace(0, 1, 300)
            hit = seg_cross(bez(ca, ts), bez(cb, ts))
            if hit is None:
                _move_end(A, miter)
                _move_start(B, miter)
                continue
            A[-1] = (split(ca, hit[0] / 299)[0], A[-1][1])
            B[0] = (split(cb, hit[1] / 299)[1], B[0][1])
            _move_start(B, A[-1][0][3])
    return [s for g in groups for s in g]


def _solve(q, u, t0, t1):
    b1 = 3 * (1 - u) ** 2 * u
    b2 = 3 * (1 - u) * u ** 2
    base = np.outer((1 - u) ** 3 + b1, q[0]) + np.outer(u ** 3 + b2, q[-1])
    a1, a2 = b1[:, None] * t0, -b2[:, None] * t1
    A = np.array([[(a1 * a1).sum(), (a1 * a2).sum()], [(a1 * a2).sum(), (a2 * a2).sum()]])
    resid = q - base
    r = np.array([(a1 * resid).sum(), (a2 * resid).sum()])
    chord = np.linalg.norm(q[-1] - q[0])
    try:
        al, be = np.linalg.solve(A, r)
    except np.linalg.LinAlgError:
        al = be = chord / 3
    if al <= chord * 1e-3 or be <= chord * 1e-3:
        al = be = chord / 3
    return np.array([q[0], q[0] + al * t0, q[-1] - be * t1, q[-1]])


def _fit(q, t0, t1, tol):
    """Schneider's curve fit: least squares with fixed end tangents, reparameterised, split at peak error."""
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    u /= u[-1]
    for _ in range(6):
        f = _solve(q, u, t0, t1)
        d1 = 3 * (f[1:] - f[:-1])
        d2 = 2 * (d1[1:] - d1[:-1])
        for _ in range(1):
            p = bez(f, u) - q
            uu = u[:, None]
            dp = (1 - uu) ** 2 * d1[0] + 2 * (1 - uu) * uu * d1[1] + uu ** 2 * d1[2]
            ddp = (1 - uu) * d2[0] + uu * d2[1]
            den = (dp * dp).sum(1) + (p * ddp).sum(1)
            u = np.clip(u - np.where(np.abs(den) > 1e-9, (p * dp).sum(1) / den, 0), 0, 1)
            u = np.maximum.accumulate(u)
    f = _solve(q, u, t0, t1)
    dist = np.linalg.norm(bez(f, u) - q, axis=1)
    if dist.max() <= tol or len(q) < 12:
        return [f]
    k = int(np.clip(dist.argmax(), 5, len(q) - 6))
    tm = unit(q[k + 4] - q[k - 4])
    return _fit(q[: k + 1], t0, tm, tol) + _fit(q[k:], tm, t1, tol)


def simplify(segs, tol):
    """Refit each smooth run of curves with as few cubics as tol allows. Corners and lines stay."""
    n = len(segs)
    breaks = []
    for i in range(n):
        a, a_line = segs[i - 1]
        b, b_line = segs[i]
        _, ta = end_tangents(a)
        tb, _ = end_tangents(b)
        angle = math.degrees(math.atan2(abs(ta[0] * tb[1] - ta[1] * tb[0]), float(ta @ tb)))
        if angle >= SMOOTH_DEG or a_line or b_line:
            breaks.append(i)
    if not breaks:  # a closed smooth contour: break at its quarter points
        breaks = [0, n // 2]
    out = []
    for j, start in enumerate(breaks):
        end = breaks[(j + 1) % len(breaks)]
        count = (end - start) % n or n
        run = [segs[(start + m) % n] for m in range(count)]
        if len(run) == 1 and run[0][1]:
            out.append(run[0])
            continue
        q = np.vstack([bez(c, np.linspace(0, 1, 40)[:-1]) for c, _ in run] + [run[-1][0][3]])
        t0 = end_tangents(run[0][0])[0]
        t1 = end_tangents(run[-1][0])[1]
        out += [(f, False) for f in _fit(q, t0, t1, tol)]
    return out


def _fit_one(q, t0, t1):
    """One cubic through q, with reparameterisation, however large the error."""
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    u /= u[-1]
    for _ in range(8):
        f = _solve(q, u, t0, t1)
        ts = np.linspace(0, 1, 400)
        curve = bez(f, ts)
        u = ts[np.argmin(np.linalg.norm(q[:, None] - curve[None], axis=2), axis=1)]
        u = np.maximum.accumulate(u)
        u[0], u[-1] = 0, 1
    return _solve(q, u, t0, t1)


def fair_s(segs):
    """Redraw the s with nodes only at its extremes and the spine, as a type designer would.

    The approved outline came from a trace and has small wobbles and a kink beside each terminal.
    Terminal cuts and overall shape are kept; each side becomes six cubics. Returns (segments, max deviation).
    """
    lines = [i for i, (_, ln) in enumerate(segs) if ln]
    assert len(lines) == 2, "expected two terminal cuts"
    out, worst = [], 0.0
    for a, b in ((lines[0], lines[1]), (lines[1], lines[0])):
        out.append(segs[a])
        run = [segs[(a + 1 + m) % len(segs)] for m in range((b - a - 1) % len(segs))]
        q = np.vstack([bez(c, np.linspace(0, 1, 60)[:-1]) for c, _ in run] + [run[-1][0][3]])
        # Light smoothing for finding directions only; the fit still runs on the real points.
        kernel = np.hanning(25); kernel /= kernel.sum()
        pad = np.vstack([np.repeat(q[:1], 12, 0), q, np.repeat(q[-1:], 12, 0)])
        smooth = np.stack([np.convolve(pad[:, i], kernel, "valid") for i in (0, 1)], axis=1)
        n = len(q)
        goes_up_first = q[n // 8, 1] < q[0, 1]
        if goes_up_first:  # terminal, top, left, spine, right, bottom, terminal
            t = int(q[:, 1].argmin())
            l = t + int(q[t:, 0].argmin())
            r = l + int(q[l:, 0].argmax())
            e = r + int(q[r:, 1].argmax())
            ext = [t, l, r, e]
        else:  # terminal, bottom, right, spine, left, top, terminal
            e = int(q[:, 1].argmax())
            r = e + int(q[e:, 0].argmax())
            l = r + int(q[r:, 0].argmin())
            t = l + int(q[l:, 1].argmin())
            ext = [e, r, l, t]
        mid = (ext[1] + ext[2]) // 2
        nodes = [0, ext[0], ext[1], mid, ext[2], ext[3], n - 1]
        axis = {ext[0]: "h", ext[1]: "v", ext[2]: "v", ext[3]: "h"}
        def tangent(k):
            if k in axis:
                d = smooth[min(k + 40, n - 1)] - smooth[max(k - 40, 0)]
                return np.array([np.sign(d[0]), 0.0]) if axis[k] == "h" else np.array([0.0, np.sign(d[1])])
            if k == 0:
                return unit(smooth[60] - smooth[0])
            if k == n - 1:
                return unit(smooth[-1] - smooth[-61])
            return unit(smooth[k + 40] - smooth[k - 40])
        for i, j in zip(nodes, nodes[1:]):
            f = _fit_one(q[i:j + 1], tangent(i), tangent(j))
            out.append((f, False))
            curve = bez(f, np.linspace(0, 1, 300))
            worst = max(worst, float(np.linalg.norm(q[i:j + 1][:, None] - curve[None], axis=2).min(1).max()))
    # Keep the source's contour start: rotate so it stays a valid closed path.
    return out, worst


def thicken(contours, grow):
    polys = [poly(s) for s in contours]
    out = []
    for i, segs in enumerate(contours):
        is_hole = any(j != i and inside(polys[i][0], polys[j]) for j in range(len(contours)))
        # With y down, positive area means the normal (dy, -dx) points out of the contour.
        dist = grow if (signed_area(segs) > 0) != is_hole else -grow
        out.append(offset_contour(segs, dist))
    return out


def bbox(segs):
    p = np.vstack([bez(c, np.linspace(0, 1, 40)) for c, _ in segs])
    return p[:, 0].min(), p[:, 0].max(), p[:, 1].min(), p[:, 1].max()


def bbox_all(contours):
    b = [bbox(s) for s in contours]
    return min(i[0] for i in b), max(i[1] for i in b), min(i[2] for i in b), max(i[3] for i in b)


def translate(segs, dx, dy=0.0):
    return [(c + np.array([dx, dy]), ln) for c, ln in segs]


def closed(points):
    pts = [np.array(p, float) for p in points]
    return [(_line(pts[i], pts[(i + 1) % len(pts)]), True) for i in range(len(pts))]


def t_contour(top, bar_top, bar_bot, base, stem, reach):
    """The upper stem starts exactly at the lower stem's right edge: a one-stroke dislocation."""
    a, b, c = 0.0, stem, 2 * stem
    left, right = a - reach, c + reach
    return closed([(a, base), (b, base), (b, bar_bot), (right, bar_bot), (right, bar_top), (c, bar_top), (c, top),
                   (b, top), (b, bar_top), (left, bar_top), (left, bar_bot), (a, bar_bot)])


def fmt(v, nd=2):
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".") if nd else f"{v:.0f}"
    return "0" if s in ("-0", "") else s


def to_d(contours, nd=2, scale=1.0, dx=0.0, dy=0.0):
    out = []
    for segs in contours:
        p = lambda q: f"{fmt(q[0] * scale + dx, nd)} {fmt(q[1] * scale + dy, nd)}"
        parts = ["M" + p(segs[0][0][0])]
        for c, is_line in segs[:-1] if segs[-1][1] else segs:
            parts.append("L" + p(c[3]) if is_line else f"C{p(c[1])} {p(c[2])} {p(c[3])}")
        out.append("".join(parts) + "Z")
    return "".join(out)


# Letter order in the source contours.
LETTERS = [("s", [0]), ("o", [1, 2]), ("n", [3]), ("o", [4, 5]), ("b", [6, 7]), ("o", [8, 9]), ("l", [10]), ("t", [11])]
STEM, BAR, T_REACH = 87.3, 77.0, 84.0  # measured from the approved source


def tune(source_d, grow, gaps):
    """Return (letters as [(name, contours)], total width). Each pair gap is ink to ink."""
    src = parse(source_d)
    src[0], _ = fair_s(src[0])
    thick = thicken(src, grow)
    stem = STEM + 2 * grow
    bar = BAR + 2 * grow
    top, base = -grow, 740 + grow
    bar_top = 240 - grow
    laid, x, prev = [], 0.0, None
    for name, idx in LETTERS:
        if name == "l":
            contours = [closed([(0, top), (stem, top), (stem, base), (0, base)])]
        elif name == "t":
            contours = [t_contour(top, bar_top, bar_top + bar, base, stem, T_REACH)]
        else:
            contours = [thick[i] for i in idx]
        x0, x1, _, _ = bbox_all(contours)
        if prev:
            x += gaps[prev + name]
        laid.append((name, [translate(c, x - x0) for c in contours]))
        x += x1 - x0
        prev = name
    return laid, x


def _edge_profile(contours, rows, side):
    """Outermost ink x per row, clipped to BAND_DEPTH from the letter's extreme edge."""
    pts = np.vstack([poly(c, 60) for c in contours])
    extreme = pts[:, 0].max() if side > 0 else pts[:, 0].min()
    prof = np.full(len(rows), extreme - side * BAND_DEPTH)
    for i, y in enumerate(rows):
        near = pts[np.abs(pts[:, 1] - y) < 5, 0]
        if near.size:
            edge = near.max() if side > 0 else near.min()
            prof[i] = edge if side * (edge - prof[i]) > 0 else prof[i]
    return prof - extreme


BAND_DEPTH = 130.0  # how far into a letter the eye counts white space
MIN_INK_GAP = 44.0  # no two letters come closer than this


def optical_gaps(laid, target):
    """Set each pair's ink gap so the mean white across the x-height band equals target."""
    rows = np.linspace(240, 735, 60)
    out = {}
    for (a, ca), (b, cb) in zip(laid, laid[1:]):
        white = _edge_profile(cb, rows, -1) - _edge_profile(ca, rows, 1)
        out[a + b] = max(MIN_INK_GAP, float(target - white.mean()))
    return out


def source_gaps(source_d):
    src = parse(source_d)
    boxes = [bbox_all([src[i] for i in idx]) for _, idx in LETTERS]
    names = [n for n, _ in LETTERS]
    return {names[i] + names[i + 1]: float(boxes[i + 1][0] - boxes[i][1]) for i in range(len(names) - 1)}
