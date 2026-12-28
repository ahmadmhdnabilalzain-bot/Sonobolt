"""A set planned from the songs under rules the DJ gives (SONOBOLT-VS-PRO: set builder): which songs (a label), how far
the tempo may step, how far the key may move, and how the energy should go. Every join of the answer is checked against
the rules and every rule it breaks is said.

    python -m djai.lean.booth.setbuild SONGS --energy rise --tempo-step 6 --key-steps 1 --label wedding

Method: orders are grown song by song, the ``BEAM`` best kept (all of them for a small crate, so the answer is then the
best there is by this count): broken rules first, then tempo steps, key steps and how far each song's energy is from what
its place asks. Tempo is compared also at half and double time.

Limits: an order by facts that were noted or measured; nothing is heard, and a good order by these rules can be a dull set.
A song with no key or no energy breaks no rule with it and is said.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..setplan import camelot_distance
from . import library

BEAM = 2000
SHAPES = ("rise", "peak", "flat", "any")
MOST_SONGS = 80


@dataclass(frozen=True)
class Rules:
    tempo_step: float = 8.0             # percent from one song to the next
    key_steps: int = 1                  # on the Camelot wheel
    energy: str = "rise"                # one of SHAPES
    label: str | None = None            # only the songs noted with it: a crate

    def __post_init__(self):
        if self.energy not in SHAPES:
            raise ValueError(f"energy is one of {', '.join(SHAPES)}")
        if not 0 <= float(self.tempo_step) <= 16 or not 0 <= int(self.key_steps) <= 6:
            raise ValueError("a tempo step is 0 to 16 percent, key steps 0 to 6")


def _tempo_step(a: dict, b: dict) -> float:
    return min(abs(b["bpm"] * k / a["bpm"] - 1) for k in (1.0, 2.0, 0.5)) * 100


def _energies(rows: list[dict]) -> dict[str, float]:
    """One scale over the crate: the noted 1-10 where every song has one, else the measured 0-1 where known."""
    if all((r.get("notes") or {}).get("energy") for r in rows):
        return {r["no"]: float(r["notes"]["energy"]) / 10 for r in rows}
    out = {}
    for r in rows:
        found = (r.get("heard") or {}).get("energy")
        if found and found.get("energy") is not None:
            out[r["no"]] = float(found["energy"])
    return out


def _wanted(energies: list[float], shape: str, count: int) -> list[float] | None:
    """The energy each place asks for, made of the crate's own values."""
    if shape == "any" or not energies:
        return None
    values = sorted(energies)
    values = [values[round(k * (len(values) - 1) / max(count - 1, 1))] for k in range(count)]
    if shape == "rise":
        return values
    if shape == "flat":
        return [sorted(values)[len(values) // 2]] * count
    top = max(int(round(count * 0.75)), 1)               # peak: up to three quarters, then down
    low_high = sorted(values, reverse=True)
    falling = low_high[1:count - top + 1]
    rising = sorted(low_high[:1] + low_high[count - top + 1:])
    return rising + falling


def joins(order: list[dict], rules: Rules) -> list[dict]:
    """Every join of an order with its numbers and the rules it breaks."""
    out = []
    for a, b in zip(order, order[1:]):
        step = _tempo_step(a, b)
        keys = camelot_distance(a["camelot"], b["camelot"]) if a.get("camelot") and b.get("camelot") else None
        broken = ([f"tempo steps {step:.1f}%"] if step > rules.tempo_step + 1e-9 else []) + (
            [f"keys {keys} steps apart"] if keys is not None and keys > rules.key_steps else [])
        out.append({"from": a["no"], "to": b["no"], "tempo_step": round(step, 1), "key_steps": keys, "broken": broken})
    return out


def plan(rows: list[dict], rules: Rules = Rules(), *, count: int | None = None, first: str | None = None) -> dict:
    """``{order, joins, broken, unknown, text}`` of ``count`` songs (all of the crate when not given)."""
    crate = [r for r in rows if not rules.label or rules.label.casefold() in
             [str(x).casefold() for x in (r.get("notes") or {}).get("labels") or []]]
    if len(crate) < 2 or len(crate) > MOST_SONGS:
        raise ValueError(f"a set is planned from 2 to {MOST_SONGS} songs; this crate has {len(crate)}")
    count = min(count or len(crate), len(crate))
    if count < 2:
        raise ValueError("a set has at least two songs")
    by = {r["no"]: r for r in crate}
    if first is not None and first not in by:
        raise ValueError(f"no song {first} in this crate")
    energy = _energies(crate)
    wanted = _wanted(list(energy.values()), rules.energy, count)

    def place(no: str, k: int) -> float:
        return abs(energy[no] - wanted[k]) * 10 if wanted and no in energy else 0.0

    def step(a: dict, b: dict) -> tuple[int, float]:
        j = joins([a, b], rules)[0]
        return len(j["broken"]), j["tempo_step"] / 4 + (j["key_steps"] if j["key_steps"] is not None else 1) / 2

    cost = {(a, b): step(by[a], by[b]) for a in by for b in by if a != b}
    beam = sorted(((0, place(no, 0), (no,)) for no in ([first] if first else by)))[:BEAM]
    for k in range(1, count):
        grown = [(broken + cost[line[-1], no][0], soft + cost[line[-1], no][1] + place(no, k), (*line, no))
                 for broken, soft, line in beam for no in by if no not in line]
        beam = sorted(grown)[:BEAM]
    order = [by[no] for no in beam[0][2]]
    found = joins(order, rules)
    unknown = [f"song {r['no']}: no {what}" for r in order for what, known in
               (("key", r.get("camelot")), ("energy", r["no"] in energy)) if not known]
    broken = [f"{j['from']} to {j['to']}: {', '.join(j['broken'])}" for j in found if j["broken"]]
    lines = [f"A SET OF {len(order)} by these rules: tempo steps up to {rules.tempo_step:g}%, keys up to {rules.key_steps} "
             f"apart, energy {rules.energy}" + (f", label {rules.label}" if rules.label else "") + ". Nothing was heard."]
    for k, r in enumerate(order):
        join = "" if not k else f"  (tempo {found[k - 1]['tempo_step']:g}%, keys " \
            f"{'not known' if found[k - 1]['key_steps'] is None else found[k - 1]['key_steps']})"
        level = f", energy {energy[r['no']]:.2f}" if r["no"] in energy else ""
        lines.append(f"  {k + 1}. song {r['no']}: {r['bpm']:g} BPM, {r.get('camelot') or 'key not known'}{level}{join}")
    lines.append("rules broken: " + ("; ".join(broken) or "none"))
    if unknown:
        lines.append("not known: " + "; ".join(unknown))
    return {"order": [r["no"] for r in order], "joins": found, "broken": broken, "unknown": unknown, "text": "\n".join(lines)}


def plan_songs(songs_dir: str | Path, *, count: int | None = None, first: str | None = None, **rules) -> dict:
    return plan(library.rows(songs_dir), Rules(**rules), count=count, first=first)


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.setbuild")
    ap.add_argument("songs")
    ap.add_argument("--tempo-step", type=float, default=Rules.tempo_step)
    ap.add_argument("--key-steps", type=int, default=Rules.key_steps)
    ap.add_argument("--energy", choices=SHAPES, default=Rules.energy)
    ap.add_argument("--label")
    ap.add_argument("--count", type=int)
    ap.add_argument("--first")
    a = ap.parse_args(argv)
    try:
        got = plan_songs(a.songs, count=a.count, first=a.first, tempo_step=a.tempo_step, key_steps=a.key_steps,
                         energy=a.energy, label=a.label)
    except ValueError as exc:
        ap.error(str(exc))
    sys.stdout.write(got["text"] + "\n")


if __name__ == "__main__":
    main()
