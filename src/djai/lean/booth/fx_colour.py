"""The colour effects as ``fx`` kinds (``colour.flanger`` ...), so that they also go on a shot, a scratch or the mix: the same
device as a play's ``colour`` list, so the same sound."""
from __future__ import annotations

from .colour import KINDS, SWEPT, Colour
from .fx_registry import Fx, Param, register

WORDS = {"flanger": "a jet sweep over a build-up", "phaser": "a softer swirl to lift a loop", "autopan": "the sound walks left and right",
         "bitcrusher": "a crushed, old-machine edge for a break", "distortion": "grit and push before a drop",
         "width": "close to mono to make room, or open wide at the drop (0 mono, 0.5 as it is, 1 twice as wide)"}


def _make(kind: str):
    def make(fx: Fx) -> Colour:
        quarter = fx.value("every") / 4 if kind in SWEPT else 1.0
        length = float(fx.item["beats"])
        marks = [fx.frame(k * quarter) for k in range(int(-(-length // quarter)) + 1)]
        mix = fx.item.get("mix", 1.0)
        points = [(fx.at_frame(float(p[0])), p[1]) for p in mix] if isinstance(mix, list) else [(fx.start, mix)]
        return Colour(kind, fx.start, fx.stop, fx.value("amount"), marks, points)

    return make


for _kind in KINDS:
    register(f"colour.{_kind}", _make(_kind),
             {"amount": Param(0.0, 1.0, 0.5, movable=False), "mix": Param(0.0, 1.0, 1.0),
              **({"every": Param(0.25, 32.0, 4.0, movable=False)} if _kind in SWEPT else {})}, words=WORDS[_kind])
