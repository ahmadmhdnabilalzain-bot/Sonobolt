"""A sound whose card rules it out as a drop's lead (``sound_registry.NOT_FOR``) is refused where it is one (DJAI-683).

It leads a drop where its track counts as a lead (``standards.lead_role``) and neither the singer nor a lead fit for the job
plays with it for at least half its time there: under a recording or a brighter lead it is a layer, and a layer may be dark.
"""
from __future__ import annotations

from . import sound_registry, standards, style_rules

# two to name instead: of a recording where the refused sound is one, of our own synthesis where it is that
RECORDED = ("zither.qanun", "organ.accordion", "strings.violin", "zither.tranh")
MADE = ("synth.pluck_bright", "synth.reed_loud", "lead.rave")


def instead(sound) -> list[str]:
    """Two ready sounds that may lead a drop, to take instead of ``sound``."""
    every = sound_registry.sounds()
    names = MADE if sound.licence == "own synth" else (*RECORDED, *MADE)
    return [n for n in names if n != sound.name and n in every and every[n].ready() and not every[n].not_for][:2]


def _covered(a: float, b: float, spans: list) -> float:
    """How much of ``a`` to ``b`` the ``spans`` cover together."""
    total, at = 0.0, a
    for x, y in sorted(spans):
        x, y = max(x, at), min(y, b)
        if y > x:
            total, at = total + y - x, y
    return total


def faults(score: dict) -> list[str]:
    """For a score that is otherwise playable: every drop led by a sound that may not lead one, in words."""
    out = []
    for s in score.get("sections") or []:
        if s["kind"] != "drop":
            continue
        a, b = s["from"], s["to"]
        fit, unfit = [], []
        for track in score["tracks"]:
            lead = standards.lead_role(track, style_rules._role(track, score))
            if lead not in ("lead", "voice"):
                continue
            spans = [(max(x, a), min(y, b)) for x, y in map(style_rules._span, track.get("play") or []) if min(y, b) > max(x, a)]
            sound = style_rules._sound(track)
            why = sound_registry.unfit(sound, sound_registry.DROP_LEAD, track.get("strip")) if sound and lead == "lead" else ""
            if why and spans:
                unfit.append((track["name"], sound, why, spans))
            else:
                fit += spans
        for name, sound, why, spans in unfit:
            there = sum(y - x for x, y in spans)
            if sum(_covered(x, y, fit) for x, y in spans) >= there / 2:
                continue
            out.append(f"drop {s.get('name') or s['kind']!r} (bars {a:g} to {b:g}): track {name!r} leads it with {sound.name}, which is "
                       f"not a drop lead ({why}). Take {' or '.join(instead(sound))}, or let the singer, a take of the song or a fit "
                       f"lead play with it.")
    return out
