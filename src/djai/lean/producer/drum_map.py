"""The map of the drums (DJAI-683): every drum sound placed by what was measured of one hit of it, so that "the same kick
but shorter and harder" or "a darker clap" is one question.

    python -m djai.lean.producer.drum_map write                  # measure every ready drum: drum_map.json (needs the packs)
    python -m djai.lean.producer.drum_map kit.club_kick shorter harder

Features: ``weight`` (dB: the share of the energy under 120 Hz), ``length`` (seconds to 20 dB under the loudest),
``bright`` (the spectrum's centre, in octaves), ``noise`` (dB: how flat the spectrum is, 0 is noise, far under is a tone),
``punch`` (dB: peak over average of the first 100 ms), ``pitch`` (Hz of the clearest note, none when there is none).
They are measurements, not judgements: "harder" means more peak over average and no more, and nothing here was heard.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from . import sound_registry, sounds_hits

TABLE = Path(__file__).with_name("drum_map.json")
# wish: (feature, which way, how far it has to go to count, and for distances)
WISHES = {"shorter": ("length", -1, 0.25), "longer": ("length", 1, 0.25), "darker": ("bright", -1, 0.4), "brighter": ("bright", 1, 0.4),
          "heavier": ("weight", 1, 1.0), "lighter": ("weight", -1, 1.0), "harder": ("punch", 1, 1.5), "softer": ("punch", -1, 1.5),
          "cleaner": ("noise", -1, 4.0), "noisier": ("noise", 1, 4.0), "higher": ("pitch", 1, 0.12), "lower": ("pitch", -1, 0.12)}
SCALE = {"weight": 3.0, "length": 0.6, "bright": 0.8, "noise": 8.0, "punch": 3.0, "pitch": 0.3}
RELATIVE = ("length", "pitch")          # compared as ratios
# the sound's own values that move a feature: (value, factor or step)
KNOBS = {"shorter": (("length", 0.65), ("decay", 0.6)), "longer": (("length", 1.5), ("decay", 1.6)),
         "harder": (("drive", 0.25), ("snap", 0.25), ("punch", 0.2)), "softer": (("drive", -0.25), ("snap", -0.25), ("punch", -0.2)),
         "brighter": (("click", 0.3), ("snap", 0.3)), "darker": (("click", -0.3), ("snap", -0.3), ("tune", -3)),
         "higher": (("tune", 3),), "lower": (("tune", -3),), "cleaner": (("room", -0.2), ("drive", -0.2)), "noisier": (("room", 0.2),)}
FACTORS = ("length", "decay")


def features(x: np.ndarray, rate: int) -> dict:
    facts = sounds_hits.measure(x, rate)
    mono = np.asarray(x, np.float64).reshape(len(x), -1).mean(axis=1)
    mono = mono[int(np.argmax(np.abs(mono) > 0.02 * np.abs(mono).max())):]
    seg = mono[: max(int((facts["body"] / 1000 + 0.005) * rate), rate // 50)]
    power = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), max(len(seg), 1 << 14))) ** 2
    hz = np.fft.rfftfreq(max(len(seg), 1 << 14), 1 / rate)
    band = power[(hz >= 200) & (hz < 12000)] + 1e-20
    head = mono[: rate // 10]
    return {"weight": round(float(10 * np.log10(facts["low"] + 1e-3)), 1), "length": round(facts["body"] / 1000, 3),
            "bright": round(float(np.log2(max(facts["centroid"], 20))), 2),
            "noise": round(float(10 * np.log10(np.exp(np.mean(np.log(band))) / np.mean(band))), 1),
            "punch": round(float(20 * np.log10(np.abs(head).max() / (np.sqrt(np.mean(head ** 2)) + 1e-12))), 1),
            "pitch": facts["note"] if facts["tone"] >= 0.4 and facts["note"] > 0 else None}


def table() -> dict[str, dict]:
    return json.loads(TABLE.read_text(encoding="utf-8")) if TABLE.exists() else {}


def _gap(a: dict, b: dict, name: str) -> float | None:
    """``b`` against ``a`` in ``name``: a ratio's distance from 1 for the relative ones, else a difference."""
    if a.get(name) is None or b.get(name) is None:
        return None
    return float(b[name] / max(a[name], 1e-3) - 1) if name in RELATIVE else float(b[name] - a[name])


def nearest(like: str, want: Sequence[str] = (), *, table: dict, n: int = 5) -> list[tuple[str, dict]]:
    """The sounds of the same role that are nearest ``like`` among those that differ the wished way."""
    me = table[like]
    wished = {WISHES[w][0] for w in want}
    found = []
    for name, row in table.items():
        if name == like or row["role"] != me["role"]:
            continue
        gaps = {w: _gap(me, row, WISHES[w][0]) for w in want}
        if any(g is None or g * WISHES[w][1] < WISHES[w][2] for w, g in gaps.items()):
            continue
        far = sum((g / SCALE[f]) ** 2 for f in SCALE if f not in wished and (g := _gap(me, row, f)) is not None)
        found.append((far, name, row))
    return [(name, row) for _, name, row in sorted(found, key=lambda x: x[:2])[:n]]


def _said(row: dict) -> str:
    note = f", {row['pitch']:g} Hz" if row.get("pitch") else ""
    return (f"rings {row['length']:.2f} s, weight {row['weight']:g} dB, brightness {row['bright']:g} oct, "
            f"punch {row['punch']:g} dB{note}")


def _knobs(like: str, want: Sequence[str]) -> str:
    sound = sound_registry.sounds()[like]
    now = sound.values()
    new = dict(now)
    for wish in want:
        for name, step in KNOBS.get(wish, ()):
            if name in sound.params:
                p = sound.params[name]
                new[name] = round(float(np.clip(new[name] * step if name in FACTORS else new[name] + step, p.low, p.high)), 2)
    changed = {k: v for k, v in new.items() if v != now[k]}
    return ", ".join(f'"{k}": {v:g} (now {now[k]:g})' for k, v in changed.items())


def find(like: str, want: Sequence[str] = (), n: int = 5) -> str:
    """The answer the producer reads."""
    rows = table()
    if like not in rows:
        return f"no sound {like!r} in the drum map: name a drum sound, as {', '.join(sorted(rows)[:3])}"
    if unknown := [w for w in want if w not in WISHES]:
        return f"{', '.join(map(repr, unknown))} is not a wish: {', '.join(WISHES)}"
    out = [f"{like}: {_said(rows[like])}"]
    if want and like in sound_registry.sounds() and (knobs := _knobs(like, want)):
        out.append(f"the same sound, {' and '.join(want)}: \"values\": {{{knobs}}}")
    ready = {name for name, s in sound_registry.sounds().items() if s.ready()}
    got = nearest(like, want, table={k: v for k, v in rows.items() if k == like or k in ready}, n=n)
    out.append(f"nearest{' and ' + ' and '.join(want) if want else ''}:" if got else "no other ready sound is that")
    out += [f"- {name}: {_said(row)}" for name, row in got]
    return "\n".join(out)


def tool(material, like: str = "", want: Sequence[str] = (), n: int = 5, **_) -> str:
    """The shape the agent's ``TOOLS`` asks: ``(material, **args) -> text``."""
    return find(like, [want] if isinstance(want, str) else list(want), int(n))


def write() -> None:
    rows = {}
    for name, sound in sorted(sound_registry.sounds().items()):
        if sound.kind == "drum" and sound.ready():
            y = sound.make([sound_registry.Event(0.0, 0.5, 0.0, 1.0, 0)], 44100, sound.values())
            rows[name] = {"role": sound.role, **features(y, 44100)}
    TABLE.write_text("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in rows.items()) + "\n}\n", encoding="utf-8")
    sys.stdout.write(f"{len(rows)} drums\n")


def main(argv: list[str]) -> int:
    if argv[:1] == ["write"]:
        write()
    elif argv:
        sys.stdout.write(find(argv[0], argv[1:]) + "\n")
    else:
        sys.stdout.write((__doc__ or "") + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
