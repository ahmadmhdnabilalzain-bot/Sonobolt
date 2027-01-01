"""The reference desk: our render beside two human remixes, per passage (drop, and the beat under the singer) and per
part, at equal loudness, said in words with the move that closes the difference.

The human figures are ``docs/research/producer/remix-parts.json``: two remixes split by our splitter. Ours come from the
render's own tracks, which have no leakage and stand before the buses and the master; the whole mix comes from the
mastered file. So a part differs for those two reasons too, and a difference is a place to look, not a verdict.
Measured, not heard. Depth (front, middle, back) has no figure here."""
from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parents[4] / "docs" / "research" / "producer" / "remix-parts.json"
DROP, SINGER = "drop", "beat under the singer"
PARTS = {"vocals": ("voice",), "drums": ("kick", "snare", "hats", "percussion"), "bass": ("bass",),
         "other": ("chords", "lead", "texture", "song", "fx")}
SINGER_KINDS = ("verse", "pre", "chorus", "bridge", "break")
PRESENT_DB = {"vocals": -40.0, "drums": -20.0}   # this close to the whole, both are there: a buried voice still counts
SIDES = {"under_120": (20, 120), "120_500": (120, 500), "500_2k": (500, 2000), "2k_8k": (2000, 8000), "over_8k": (8000, 20000)}
# third octaves are judged in regions: one third alone moves with the key of the song
REGIONS = {"under 45 Hz": (40, 45), "50 to 100 Hz": (50, 100), "126 to 200 Hz": (126, 200), "250 to 500 Hz": (250, 500),
           "630 to 1600 Hz": (630, 1600), "2 to 5 kHz": (2000, 5000), "6 to 13 kHz": (6300, 12800)}
TOLERANCE = {"level_db": 2.0, "region": 3.0, "side": 3.0, "peak_over_rms_db": 1.5}
QUIET = -30.0               # a part or a region this far under the passage carries nothing worth a remark
LEAKY_UNDER = 200           # the splitter puts the kick's low end into "other": nothing under this is asked of it
SIDE_PARTS = ("mix", "drums", "other")      # a voice and a bass stand in the middle; their human side figures are mostly leakage


@cache
def human() -> dict:
    """The centres and, per passage kind, part -> the figures of each of the two remixes."""
    told = json.loads(FILE.read_text(encoding="utf-8"))
    out: dict = {DROP: {}, SINGER: {}}
    for remix in told["remixes"].values():
        for passage, parts in remix.items():
            for kind in out:
                if passage.startswith(kind):
                    for part, figures in parts.items():
                        out[kind].setdefault(part, []).append(figures)
    return {"centres": told["centres_hz"], **out}


def _spectrum(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies and the power in each bin of one channel, averaged over windows."""
    size = 16384
    if len(x) < size:
        x = np.concatenate((x, np.zeros(size - len(x), np.float32)))
    window = np.hanning(size).astype(np.float32)
    power = np.zeros(size // 2 + 1)
    starts = range(0, len(x) - size + 1, size // 2)
    for a in starts:
        power += np.abs(np.fft.rfft(x[a:a + size] * window)) ** 2
    return np.fft.rfftfreq(size, 1 / rate), power * 2 / (len(starts) * size * float((window ** 2).sum()))


def _db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


def figures(x: np.ndarray, whole: float, rate: int) -> dict:
    """The figures of ``(frames, 2)`` against ``whole``, the mean square of the passage it stands in."""
    hz, left = _spectrum(x[:, 0], rate)
    _, right = _spectrum(x[:, 1], rate)
    power = (left + right) / 2
    mid = _spectrum((x[:, 0] + x[:, 1]) / 2, rate)[1]
    side = _spectrum((x[:, 0] - x[:, 1]) / 2, rate)[1]

    def band(values: np.ndarray, low: float, high: float) -> float:
        return float(values[(hz >= low) & (hz < high)].sum())

    square = float(np.mean(np.square(x, dtype=np.float64)))
    return {"level_db": round(_db(square / whole), 1),
            "thirds_db": [round(_db(band(power, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) / whole), 1) for c in human()["centres"]],
            "peak_over_rms_db": round(20 * float(np.log10(np.abs(x).max() + 1e-12)) - _db(square), 1),
            "side_db": {k: round(_db(band(side, a, b)) - _db(band(mid, a, b)), 1) for k, (a, b) in SIDES.items()}}


def region(thirds: list, centres: list, low: float, high: float) -> float:
    return _db(sum(10 ** (v / 10) for c, v in zip(centres, thirds) if low <= c <= high))


def _grouped(rendered, spans: list) -> list[dict]:
    """Each passage's tracks added up by part. A track is asked for once: the renderer makes it anew each time."""
    rows = rendered.report["tracks"]
    out = [{part: np.zeros((b - a, 2), np.float32) for part in PARTS} for a, b in spans]
    for name in rendered.tracks:
        part = next((p for p, roles in PARTS.items() if rows[name]["role"] in roles), None)
        if part:
            track = rendered.tracks[name]
            for into, (a, b) in zip(out, spans):
                into[part] += track[a:b]
    return out


def measure(score: dict, rendered) -> list[dict]:
    """Every passage of the score that has a human counterpart: its drops, and the sections where the voice sings over
    drums. Each: {"kind", "section", "parts": {"mix", "vocals", "drums", "bass", "other"}}; a silent part is left out."""
    sections, spans = [], []
    for section in score.get("sections") or []:
        if section["kind"] != DROP and section["kind"] not in SINGER_KINDS:
            continue
        a, b = max(rendered.at(section["from"]), 0), min(rendered.at(section["to"]), len(rendered.mix))
        if b - a >= rendered.rate:
            sections.append(section)
            spans.append((a, b))
    out, drop_square = [], None
    for section, (a, b), parts in zip(sections, spans, _grouped(rendered, spans)):
        mix = rendered.mix[a:b]
        square = float(np.mean(np.square(mix, dtype=np.float64)))
        total = sum(parts.values())
        whole = float(np.mean(np.square(total, dtype=np.float64)))
        if square <= 0 or whole <= 0:
            continue
        there = {p: x for p, x in parts.items() if float(np.mean(np.square(x, dtype=np.float64))) > whole * 1e-5}
        kind = DROP
        if section["kind"] != DROP:
            share = {p: _db(float(np.mean(np.square(x, dtype=np.float64))) / whole) for p, x in there.items()}
            if any(share.get(part, -99) < floor for part, floor in PRESENT_DB.items()):
                continue
            kind = SINGER
        elif drop_square is None:
            drop_square = square
        told = {"mix": figures(mix, square, rendered.rate)}
        told |= {p: figures(x, whole, rendered.rate) for p, x in there.items()}
        out.append({"kind": kind, "section": section.get("name") or section["kind"], "square": square, "parts": told})
    for p in out:                                    # the mix's level is its level against the first drop
        square = p.pop("square")
        p["parts"]["mix"]["level_db"] = None if drop_square is None else round(_db(square / drop_square), 1)
    return out


def _span(values: list[float], slack: float) -> tuple[float, float]:
    return min(values) - slack, max(values) + slack


def _beyond(ours: float, theirs: list[float], slack: float) -> float:
    """How far ``ours`` lies outside what the two remixes show, with ``slack``; 0 inside."""
    low, high = _span(theirs, slack)
    return ours - low if ours < low else ours - high if ours > high else 0.0


def _move(part: str, what: str, more: bool) -> str:
    """The move for ``part`` having too much (``more``) or too little of ``what``."""
    if what == "level":
        return f"{'lower' if more else 'raise'} the {part} (the tracks' level, or their bus's)"
    if what == "side":
        return f"{'narrow' if more else 'widen'} it (width, doubler, pan); under 120 Hz stays in the middle"
    if what == "peak":
        return ("compress or clip the peaks a little (clip, glue, compressor)" if more else
                "less compression, clipping or limiting; shorter sounds; a transient device")
    low = what in ("under 45 Hz", "50 to 100 Hz")
    if more:
        return ("highpass higher, shorter tails, duck" if low else "cut there with eq, or lower the part that carries it")
    return ("heavier kick or lower bass note, more level" if low else
            "raise the part that carries it, a sound with more there, or saturation; cut less there")


def _and(values) -> str:
    told = [f"{v:.0f}" if abs(v) >= 10 else f"{v:g}" for v in values]
    return f"the two remixes {' and '.join(told)}" if len(told) > 1 else f"the one remix with it {told[0]}"


def _differences(where: str, kind: str, part: str, ours: dict, them: list, centres: list) -> list[str]:
    """One part of one passage against the remixes' figures for it."""
    said = []
    for key, what, unit in (("level_db", "level", "level"), ("peak_over_rms_db", "peak", "peak over rms")):
        if ours[key] is None or (part == "mix" and key == "level_db" and kind == DROP):
            continue
        if off := _beyond(ours[key], [t[key] for t in them], TOLERANCE[key]):
            said.append(f"{where}, {part}: {unit} {ours[key]:g} dB, {_and(t[key] for t in them)}; {_move(part, what, off > 0)}")
    for name, (low, high) in REGIONS.items():
        if part == "other" and high <= LEAKY_UNDER:
            continue
        mine = region(ours["thirds_db"], centres, low, high)
        theirs = [region(t["thirds_db"], centres, low, high) for t in them]
        if max(mine, *theirs) < QUIET or not (off := _beyond(mine, theirs, TOLERANCE["region"])):
            continue
        amount = "next to nothing there" if mine < QUIET else f"{off:+.0f} dB outside ({mine:.0f})"
        said.append(f"{where}, {part}: {name} {amount}, {_and(round(v) for v in theirs)}; {_move(part, name, off > 0)}")
    if part in SIDE_PARTS:
        for band, value in ours["side_db"].items():
            low, high = SIDES[band]
            if (band == "under_120" and value < 0) or region(ours["thirds_db"], centres, low, min(high, 12800)) < QUIET:
                continue                                                    # a mono low end is never a fault
            if off := _beyond(value, [t["side_db"][band] for t in them], TOLERANCE["side"]):
                said.append(f"{where}, {part}: side against middle {low} to {high} Hz {value:g} dB, "
                            f"{_and(t['side_db'][band] for t in them)}; {_move(part, 'side', off > 0)}")
    return said


def compare(score: dict, rendered) -> dict:
    """``{"passages": [...], "said": [...]}``: our figures, and every difference as one line with its move."""
    centres = human()["centres"]
    passages, said = measure(score, rendered), []
    for p in passages:
        theirs, where = human()[p["kind"]], f"{p['section']} ({p['kind']})"
        for part, ours in p["parts"].items():
            # a remix with next to nothing of a part here says nothing about it
            them = [f for f in theirs.get(part, []) if part == "mix" or f["level_db"] > QUIET]
            if them:
                said += _differences(where, p["kind"], part, ours, them, centres)
        said += _low_end(where, p, theirs, centres)
        if p["kind"] == SINGER and (level := p["parts"]["mix"]["level_db"]) is not None and level < -2.0:
            said.append(f"{where}: {-level:g} dB under the drop; both remixes keep the sung passage with the beat at the drop's "
                        "level (+0.1 and 0.0 dB): fuller bed under the voice, or the voice and drums up")
    return {"passages": passages, "said": said}


def _low_end(where: str, p: dict, theirs: dict, centres: list) -> list[str]:
    """Kick and drums against bass in 40 to 126 Hz."""
    if "drums" not in p["parts"] or "bass" not in p["parts"]:
        return []

    def apart(a: dict, b: dict) -> float:
        return region(a["thirds_db"], centres, 40, 126) - region(b["thirds_db"], centres, 40, 126)

    mine = apart(p["parts"]["drums"], p["parts"]["bass"])
    them = [apart(d, b) for d, b in zip(theirs["drums"], theirs["bass"])]
    if not (off := _beyond(mine, them, TOLERANCE["region"])):
        return []
    return [f"{where}, low end: the drums stand {mine:+.0f} dB against the bass in 40 to 126 Hz, in the two remixes "
            f"{' and '.join(f'{v:+.0f}' for v in them)}; {'bass up or kick down' if off > 0 else 'kick up or bass down'}"]


def report(score: dict, rendered) -> str:
    """The comparison as the text the producer reads."""
    got = compare(score, rendered)
    if not got["passages"]:
        return "reference: no drop and no sung passage with drums in this score; nothing to compare"
    head = (f"reference: {len(got['passages'])} passage(s) beside two human remixes, {len(got['said'])} difference(s). "
            "Measured, not heard; parts are taken before buses and master; depth is not measured.")
    return "\n".join([head, *got["said"]])
