"""Effects by name and by one move (SONOBOLT-VS-PRO: saved effect chains, an effect on the crossfader, a chosen drop sample).
``expand`` writes all of them out as the plain effects and shots the booth already plays, before anything checks the score.

- ``{"chain": NAME, "at": 9, "beats": 8}`` in any ``fx`` list: the effects of that chain, in its order, over that span.
  NAME is one of ``BUILT_IN`` or one saved in ``SONGS/effect-chains.json`` (``save``).
- ``"fx"`` on a crossfader line (a chain's name, or a list of effects without "at" and "beats"): on play ``a``, the one
  left behind, from the line's first point to its last. An effect whose ``amount`` may move follows the lever.
- ``"drop": {a shot without "at"}`` on an effect: that sample hits where the effect ends (a build into a chosen sample).
  ``"rise": {a shot without "at"; "up": semitones}``: that sample again and again through the span, twice as often in the
  third quarter and four times in the last, climbing ``up`` semitones.

Limits: how any of it sounds is not judged. A chain holds effects and their settings, not moves over bars of one mix.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import fx_registry
from .song import BEATS

FILE = "effect-chains.json"
BUILT_IN = {
    "tunnel": [{"kind": "mod.flanger", "every": 8, "feedback": 0.7}, {"kind": "reverb.hall"}],
    "dub": [{"kind": "delay.dub"}, {"kind": "filter.sweep"}],
    "space": [{"kind": "delay.tape"}, {"kind": "reverb.shimmer"}],
    "zap": [{"kind": "pitch.sweep", "semitones": -12}, {"kind": "delay.taps"}],
    "dark": [{"kind": "filter.sweep", "hz": 500}, {"kind": "reverb.plate"}],
}
PLACE = ("at", "beats", "part")
RISE = ((0.0, 0.5, 0.125, 0), (0.5, 0.75, 0.0625, 1), (0.75, 1.0, 0.03125, 2))     # from, to, gap (shares of the span), step


def saved(songs_dir: str | Path | None) -> dict[str, list]:
    """Every chain by name: the built-in ones, then those kept beside the songs."""
    path = Path(songs_dir) / FILE if songs_dir else None
    own = json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else {}
    return {**BUILT_IN, **own}


def save(songs_dir: str | Path, name: str, chain: list) -> None:
    """Keeps ``chain`` under ``name``; ``ValueError`` when it could not be played."""
    name = str(name).strip()
    if not name or len(name) > 24 or name in BUILT_IN:
        raise ValueError("a chain has a new name of up to 24 characters")
    if not isinstance(chain, list) or not chain or any(not isinstance(m, dict) or set(m) & set(PLACE) for m in chain):
        raise ValueError('a chain is a list of effects and their settings, without "at", "beats" and "part"')
    wrong = fx_registry.check([{**m, "at": 1, "beats": 4} for m in chain], 1, 2)
    if wrong:
        raise ValueError("; ".join(wrong))
    own = {k: v for k, v in saved(songs_dir).items() if k not in BUILT_IN}
    (Path(songs_dir) / FILE).write_text(json.dumps({**own, name: chain}, indent=1), encoding="utf-8")


def _members(chain, known: dict, where: str) -> list[dict]:
    if isinstance(chain, str):
        if chain not in known:
            raise ValueError(f"{where}: no effect chain {chain!r}; there are {', '.join(sorted(known))}")
        return [dict(m) for m in known[chain]]
    if not isinstance(chain, list):
        raise ValueError(f"{where}: fx is a chain's name or a list of effects")
    return [dict(m) for m in chain]


def _samples(item: dict, shots: list) -> None:
    """Takes "drop" and "rise" off an effect and writes them as shots."""
    drop, rise = item.pop("drop", None) if isinstance(item.get("drop"), dict) else None, item.pop("rise", None)
    if drop is None and rise is None:
        return
    at, beats = float(item["at"]), float(item["beats"])
    if drop is not None:
        shots.append({**drop, "at": [at + beats / BEATS]})
    if rise is None:
        return
    rise = dict(rise)
    up = float(rise.pop("up", 0))
    for start, stop, gap, step in RISE:
        each = gap * beats
        hits = [at + (start * beats + k * each) / BEATS for k in range(max(int(round((stop - start) / gap)), 1))]
        shot = {**rise, "beats": max(min(float(rise.get("beats", 1)), each), 0.125), "at": hits}
        if up:
            shot["key"] = round(up * step / 2)
        shots.append(shot)


def expand(score: dict, songs_dir: str | Path | None) -> dict:
    """``score`` with chains, crossfader effects, drops and rises written out; the same score when it has none.
    ``ValueError`` when a chain is not known."""
    lines = score.get("crossfader") or []
    holders = [*score.get("plays", []), *score.get("shots", []), *score.get("scratches", []), score.get("master") or {}]
    used = any("chain" in i or isinstance(i.get("drop"), dict) or "rise" in i
               for h in holders if isinstance(h, dict) for i in h.get("fx", []) or [] if isinstance(i, dict))
    if not used and not any(isinstance(x, dict) and "fx" in x for x in (lines if isinstance(lines, list) else [lines])):
        return score
    known, shots = saved(songs_dir), []

    def chain(items: list, where: str) -> list:
        out = []
        for item in items:
            if not isinstance(item, dict):
                out.append(item)
                continue
            item = dict(item)
            _samples(item, shots)
            if "chain" not in item:
                out.append(item)
                continue
            if set(item) - {"chain", *PLACE} or not {"at", "beats"} <= set(item):
                raise ValueError(f'{where}: a chain takes "chain", "at", "beats" and "part"')
            place = {k: item[k] for k in PLACE if k in item}
            out += [{**m, **place} for m in _members(item["chain"], known, where)]
        return out

    def held(holder):
        return {**holder, "fx": chain(holder["fx"], f"fx of {holder.get('id', 'a sample')}")} \
            if isinstance(holder, dict) and holder.get("fx") else holder

    out = dict(score)
    for key in ("plays", "shots", "scratches"):
        if key in out:
            out[key] = [held(h) for h in out[key]]
    if out.get("master"):
        out["master"] = held(out["master"])
    if lines:
        tied, plain = {}, []
        for line in lines if isinstance(lines, list) else [lines]:
            if isinstance(line, dict) and "fx" in line:
                line = dict(line)
                members, points = _members(line.pop("fx"), known, "crossfader"), line["points"]
                first, last = float(points[0][0]), float(points[-1][0])
                for member in members:
                    effect = fx_registry.effects().get(member.get("kind"))
                    if effect and "amount" in effect.params and effect.params["amount"].movable and "amount" not in member:
                        member["amount"] = [[float(bar), float(side)] for bar, side in points]
                    tied.setdefault(line["a"], []).append({**member, "at": first, "beats": (last - first) * BEATS})
            plain.append(line)
        out["crossfader"] = plain
        out["plays"] = [{**p, "fx": [*p.get("fx", []), *tied[p["id"]]]} if p.get("id") in tied else p
                        for p in out.get("plays", [])]
    if shots:
        out["shots"] = [*out.get("shots", []), *shots]
    return out


def manual() -> str:
    return ('SAVED CHAINS AND ONE-MOVE EFFECTS: in an fx list {"chain": NAME, "at": 9, "beats": 8}; built in: '
            f'{", ".join(BUILT_IN)}; save your own in a "make" answer. On a crossfader line "fx": NAME (or effects without '
            'at and beats) rides the play it leaves. On an effect "drop": {a shot without "at"} hits that sample where the '
            'effect ends, and "rise": {a shot without "at", "up": 3} repeats it faster and higher through the span.')
