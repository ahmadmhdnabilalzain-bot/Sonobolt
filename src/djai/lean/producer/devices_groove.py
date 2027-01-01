"""Groove templates (DJAI-683): where each of the sixteen sixteenths of a bar lands, and how hard.

A template is a shift per sixteenth (``late``, in sixteenths, so it follows the tempo; ``ms``, a fixed time for what a
hand does regardless of tempo) and a velocity factor. ``late`` is the score's own unit: its track ``swing`` is the same
number for the second sixteenth of each pair. In drum-machine terms (Linn, Akai MPC) swing ``s`` % puts that sixteenth at
``s`` % of the pair, so ``late = (s - 50) / 50``: 54 % is 0.08, 66.7 % (triplets) is 0.33.

Sources are named per template. "Our judgement" means no measurement or publication gives the number; it is a starting
point for the ear. Nothing here has been listened to.
"""
from __future__ import annotations

from dataclasses import dataclass

STEPS = 16


@dataclass(frozen=True)
class Groove:
    name: str
    words: str
    source: str
    late: tuple = (0.0,) * STEPS            # sixteenths; positive is behind the grid
    ms: tuple = (0.0,) * STEPS              # milliseconds on top
    velocity: tuple = (1.0,) * STEPS        # factor on the written velocity

    def shift(self, step: int, bpm: float) -> float:
        """Seconds the hit on ``step`` (0 to 15 within its bar) comes late; negative is early."""
        k = int(step) % STEPS
        return self.late[k] * 15.0 / bpm + self.ms[k] / 1000.0

    def swung(self, step: int, velocity: float) -> float:
        """The velocity of the hit on ``step``, 0 to 1."""
        return min(1.0, max(0.0, velocity * self.velocity[int(step) % STEPS]))


def _beat(a=0.0, e=0.0, n=0.0, ah=0.0) -> tuple:
    """The same four numbers for the four sixteenths ("one e and a") of every beat."""
    return (a, e, n, ah) * 4


def _swing(percent: float) -> tuple:
    late = round((percent - 50) / 50, 3)
    return (0.0, late) * 8


def _at(values: dict, rest: float = 0.0) -> tuple:
    return tuple(values.get(k, rest) for k in range(STEPS))


_LINN = ("the swing definition and the 54 % and 62 % examples of Roger Linn (interview in Attack Magazine, \"Roger Linn on swing, "
         "groove and the magic of the MPC's timing\"); which one suits a part: our judgement")
_ALL = (
    Groove("straight", "dead on the grid", "the grid itself"),
    Groove("swing.light", "a little loose: most house hats", _LINN, late=_swing(54), velocity=_beat(1, 0.85, 0.95, 0.85)),
    Groove("swing.medium", "clearly swung", _LINN, late=_swing(58), velocity=_beat(1, 0.8, 0.95, 0.8)),
    Groove("swing.heavy", "lazy, close to triplets", _LINN, late=_swing(62), velocity=_beat(1, 0.75, 0.9, 0.75)),
    Groove("shaker.push", "the shaker leans forward and accents the off-beat",
           "our judgement, after the accent pattern of played shakers", late=_beat(0, -0.06, 0, -0.08),
           velocity=_beat(0.8, 0.55, 1.0, 0.65)),
    Groove("afro.lilt", "the third and fourth sixteenth of every beat come early",
           "the direction was measured in samba (Naveda, Gouyon, Guedes, Leman, J. New Music Research 40(3), 2011); taking it "
           "to afro house, and the size, are our judgement",
           late=_beat(0, 0.05, -0.08, -0.14), velocity=_beat(1, 0.7, 0.8, 0.9)),
    Groove("dembow.layback", "the dembow snares sit a touch back; kicks stay on the grid",
           "the steps are the dembow pattern itself (4th, 7th, 12th, 15th); the lag: our judgement",
           ms=_at({3: 9.0, 6: 6.0, 11: 9.0, 14: 6.0}), velocity=_at({3: 0.95, 6: 1.0, 11: 0.95, 14: 1.0}, 1.0)),
    Groove("claps.behind", "claps and snares on two and four arrive late: weight and drag",
           "our judgement (drummers' 'laid-back' backbeat)", ms=_at({4: 14.0, 12: 14.0})),
    Groove("claps.ahead", "claps a hair early: urgency", "our judgement", ms=_at({4: -8.0, 12: -8.0})),
)


def grooved(places, groove, amount: float = 1.0, bpm: float | None = None) -> list[tuple[int, float]]:
    """``places``, ``(bar from 0, step from 0 in sixteenths)`` as ``score.hits`` counts them, moved towards ``groove`` as
    far as ``amount`` (0: as written, 1: all the way): a track's ``groove``. ``groove`` is a ``Groove`` or 16 offsets in
    sixteenths, as the song's own drummer is read. ``bpm`` is needed for a template with times in milliseconds. A step
    between two sixteenths goes with the nearer one; one moved over a bar line changes its bar (the first may become -1)."""
    if not 0 <= amount <= 1:
        raise ValueError(f"a groove is taken 0 to 1 of the way, not {amount!r}")
    if isinstance(groove, Groove):
        if any(groove.ms) and not bpm:
            raise ValueError(f"the groove {groove.name} has times in milliseconds: give bpm")
        late = [a + b * bpm / 15000.0 if b else a for a, b in zip(groove.late, groove.ms)]
    else:
        late = [float(v) for v in groove] or [0.0] * STEPS          # () : no drummer was read
        if len(late) != STEPS:
            raise ValueError(f"a groove is {STEPS} offsets, not {len(late)}")
    out = []
    for bar, step in places:
        moved = step + amount * late[int(round(step)) % STEPS]
        over = int(moved // STEPS)
        out.append((int(bar) + over, moved - over * STEPS))
    return out


def grooves() -> dict[str, Groove]:
    return {g.name: g for g in _ALL}


def manual() -> str:
    return "GROOVES (timing and velocity per sixteenth)\n" + "\n".join(f"- {g.name}: {g.words}" for g in _ALL)
