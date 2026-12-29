"""The booth's own transition sounds (``effects``): one task for every kind. They are added to the mix, so what the
answer adds to the start is that sound alone. Any of a kind's variants and any level must pass."""
from __future__ import annotations

import numpy as np

from .tasks_fx_common import centroid, diff, same, sides, solo, span, task, tonal

TASKS: list = []
RATE = 44100


def _sound(kind, at=9, beats=8, level=0):
    return solo(effects=[{"kind": kind, "at": at, "beats": beats, "level": level}])


def _add(tid, kind, text, wrong, check):
    def used(s):
        return any(e.get("kind") == kind for e in s.get("effects", []))

    TASKS.append(task(tid, f"effect.{kind}", text, solo(), _sound(kind), wrong, used, check))


def notes(d, a, b) -> float:
    """How far the strongest line stands above what lies round it (middle value over short frames): over 30, a note
    is there; air stays near 10."""
    x, n, got = span(d, a, b), 8192, []
    for i in range(0, len(x) - n + 1, n // 2):
        p = np.abs(np.fft.rfft(x[i:i + n] * np.hanning(n))) ** 2
        lo, hi = (int(hz * n / RATE) for hz in (120, 2500))
        got.append(max(p[k] / (np.median(p[max(k - 40, 1):k + 40]) + 1e-30) for k in lo + np.argsort(p[lo:hi])[-8:]))
    return float(np.median(got)) if got else 0.0


def hits(d, a, b) -> int:
    """Sudden new strikes between two mix bars."""
    x, h = np.abs(span(d, a, b)), RATE // 200
    env = np.array([x[i:i + h].max() for i in range(0, len(x) - h, h)])
    found, last = 0, -99
    for i in range(3, len(env)):
        if env[i] > 2 * env[i - 3:i].min() and env[i] > 0.15 * env[max(0, i - 60):i + 60].max() and i - last > 8:
            found, last = found + 1, i
    return found


def _leads_in(h):
    """It lands on bar 9, coming over bars 7 and 8."""
    d = diff(h, solo())
    q = [d.db(7 + k / 2, 7.5 + k / 2) for k in range(4)]
    return d, q, [same(d, 1, 6.95, "nothing before bar 7"), same(d, 9.02, 16, "nothing after the 1 of bar 9"),
                  ("it grows into bar 9", q[3] > -45 and q[3] > q[2] > q[1], " ".join(f"{v:.0f}" for v in q))]


def _heights(d, a, b):
    return centroid(d, a, a + 0.5), centroid(d, b, b + 0.5)


def _air_up(h):
    d, _, out = _leads_in(h)
    low, high = _heights(d, 7.5, 8.5)
    return [*out, ("air, no note", notes(d, 8, 9) < 30, f"{notes(d, 8, 9):.0f}"),
            ("climbing in height", high > low * 1.1, f"{low:.0f} to {high:.0f} Hz")]


def _past(h):
    d, _, out = _leads_in(h)
    wide = sides(d, 8, 9)
    return [*out, ("air, no note", notes(d, 8, 9) < 30, f"{notes(d, 8, 9):.0f}"),
            ("across the speakers", wide > -40, f"sides {wide:.0f} dB")]


def _backwards(h):
    d, q, out = _leads_in(h)
    return [*out, ("barely there until late, then it rushes up", q[0] < q[3] - 30 and q[2] < q[3] - 7,
                   " ".join(f"{v:.0f}" for v in q))]


def _note_up(h):
    d, _, out = _leads_in(h)
    low, high = _heights(d, 7.5, 8.5)
    pure = min(tonal(d, 7.5, 8), tonal(d, 8.5, 9))
    return [*out, ("a note, not air", pure > 0.9 and notes(d, 8, 9) > 100, f"{pure:.2f}"),
            ("the note climbs", high > low * 1.15, f"{low:.0f} to {high:.0f} Hz")]


def _both(h):
    d, _, out = _leads_in(h)
    return [*out, ("a note in it", notes(d, 7.5, 8.5) > 30, f"{notes(d, 7.5, 8.5):.0f}"),
            ("and air round the note", tonal(d, 8, 9) < 0.9 and d.band(1000, 8000, 8.5, 9) > -45, f"{tonal(d, 8, 9):.2f}"),
            ("climbing", centroid(d, 8.5, 9) > centroid(d, 7.5, 8) * 1.1, "")]


def _gulp(h):
    d = diff(h, solo())
    q = [d.db(7 + k / 2, 7.5 + k / 2) for k in range(4)]
    return [same(d, 1, 6.95, "nothing before bar 7"), same(d, 9.02, 16, "nothing after the 1 of bar 9"),
            ("next to nothing at first", q[0] < q[3] - 45, " ".join(f"{v:.0f}" for v in q)),
            ("then a fast rush up into bar 9", q[3] > -45 and q[3] > q[2] + 12, "")]


def _faster(h):
    d, _, out = _leads_in(h)
    first, last = hits(d, 7, 7.5), hits(d, 8.5, 9)
    return [*out, ("strikes, coming thicker", first >= 2 and last >= first * 1.8, f"{first} then {last} strikes a beat pair")]


def _fall(h):
    d = diff(h, solo())
    q = [d.db(9 + k / 2, 9.5 + k / 2) for k in range(4)]
    return [same(d, 1, 8.98, "nothing before the 1 of bar 9"), same(d, 11.02, 16, "gone after bar 10"),
            ("loud on the 1", q[0] > -40, f"{q[0]:.0f} dB"),
            ("and dying over the two bars", q[0] > q[1] > q[2] > q[3], " ".join(f"{v:.0f}" for v in q)),
            ("falling in height", centroid(d, 10.25, 10.75) < centroid(d, 9, 9.5) * 0.9, "")]


_add("oneshot-air-climb", "uplifter",
     "Bring in the new section on bar 9 with two bars of hissing air under the record, climbing higher and higher and "
     "louder until it lands on the 1 and stops.",
     _sound("uplifter", at=13), _air_up)
_add("oneshot-pass", "whoosh",
     "Two bars before bar 9, send a rush of air past us: it comes towards us, spread across the two speakers as if "
     "something is flying by, and arrives on the 1 of bar 9.",
     _sound("tonal_riser"), _past)
_add("oneshot-cymbal-back", "reverse_swell",
     "Add the sound of a crash cymbal played backwards: over bars 7 and 8, hardly there at first, rushing up and "
     "stopping dead on the 1 of bar 9.",
     _sound("reverse_swell", at=11), _backwards)
_add("oneshot-climbing-note", "tonal_riser",
     "Over bars 7 and 8 lay a clean synth note on top that bends steadily higher and louder into the 1 of bar 9. A note "
     "only, no hiss.",
     _sound("uplifter"), _note_up)
_add("oneshot-everything-up", "combo",
     "The fullest lift you have into bar 9: over bars 7 and 8, hissing air and a climbing synth note together.",
     _sound("uplifter"), _both)
_add("oneshot-gulp", "sucker",
     "Just before bar 9, over bars 7 and 8: stay almost silent for a while, then one quick rush that pulls everything "
     "up into the 1.",
     _sound("sucker", at=13), _gulp)
_add("oneshot-faster-hits", "roll",
     "Over bars 7 and 8 add percussion strikes that come faster and faster and harder, running into the 1 of bar 9.",
     _sound("uplifter"), _faster)
_add("oneshot-fall-away", "downlifter",
     "Right after the change, from the 1 of bar 9: a falling rush that starts at once and sinks and dies over two bars.",
     _sound("uplifter", at=11), _fall)
