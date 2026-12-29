"""A pool entry may not tell the DJ to do what his controls cannot: every control, effect, setting and moved setting an
entry names exists in the booth. Limit: it reads names, not meaning; a right name used for the wrong job passes."""
from __future__ import annotations

import re

import pytest

pytest.importorskip("scipy")
pytest.importorskip("pyloudnorm")

from djai.lean import knowledge as kn  # noqa: E402
from djai.lean import scratch  # noqa: E402
from djai.lean.booth import crossfader, fx_registry, score  # noqa: E402
from djai.lean.booth.song import CONTROLS, SAMPLES  # noqa: E402

EFFECTS = fx_registry.effects()
MOVES = (*CONTROLS, "level", "low", "mid", "high", "hp", "lp", "echo", "reverb")
SETTINGS = {n for e in EFFECTS.values() for n in e.params}
NAMES = (score.KEYS | score.TOP | score.SHOT_KEYS | set(MOVES) | set(SAMPLES) | SETTINGS | set(EFFECTS) | set(score.KINDS)
         | set(score.COLOURS) | set(scratch.TECHNIQUES) | set(scratch.PHRASES) | set(score.MEANT) | set(score.CURVES)
         | set(score.FADE_SHAPES) | set(score.STRETCHERS) | set(crossfader.CURVES)
         | {f"{p}.{c}" for p in CONTROLS for c in score.PART_FX} | {"moves", "part", "spec", "pattern", "chain", "cue_bar"}
         | {"make", "grid"})                                          # what the workshop takes
FAMILIES = "|".join(sorted({k.split(".")[0] for k in EFFECTS}))


def faults(text: str) -> list[str]:
    """What in the advice of an entry names something the booth does not have."""
    out = [f'no control "{name}"' for name in re.findall(r'"([a-z][a-z0-9_.]*)"', text) if name not in NAMES]
    dotted = re.findall(rf"\b(?:{FAMILIES})\.[a-z_]+", text)
    out += [f"no effect {k}" for k in dotted if k not in EFFECTS and k not in NAMES]
    kinds = [k for k in dotted if k in EFFECTS]
    kinds += [f"colour.{c}" for c in re.findall(r'colour "(\w+)"', text) if f"colour.{c}" in EFFECTS]
    if not kinds:
        return out
    has = {n for k in kinds for n in EFFECTS[k].params}
    out += [f"{', '.join(sorted(set(kinds)))} has no {word}" for word in re.findall(r"\b[a-z]+_(?:hz|time|size)\b", text)
            if word not in has]
    moved = re.findall(r"\b(?:mov|bring|rais|ramp|sweep)\w*\s+(?:the\s+)?(\w+)(?:\s+or\s+(\w+))?", text)
    moved = [w for pair in moved for w in pair if w] + re.findall(r"\b(\w+) (?:rising|falling)\b", text)
    out += [f"{k}: {w} cannot move" for w in moved for k in sorted(set(kinds))
            if w in EFFECTS[k].params and not EFFECTS[k].params[w].movable]
    return out


@pytest.mark.parametrize("entry", kn.pool(), ids=lambda e: e.id)
def test_an_entry_names_only_what_the_booth_has(entry):
    assert not faults(" ".join((entry.when, entry.unless, entry.do)))


@pytest.mark.parametrize("text, says", [
    ('fx "delay.tape" with low_hz high.', "has no low_hz"),
    ('colour "bitcrusher" for a bar, bringing amount or mix up.', "amount cannot move"),
    ('fx "colour.distortion", amount rising.', "amount cannot move"),
    ('Set "slowdown": true.', 'no control "slowdown"'),
    ("fx reverb.cathedral on the last hit.", "no effect reverb.cathedral")])
def test_a_planted_wrong_advice_is_caught(text, says):
    assert any(says in f for f in faults(text)), faults(text)
