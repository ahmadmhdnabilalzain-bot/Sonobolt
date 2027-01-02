"""The standards desk (DJAI-712): a render held against ``standards.toml``, which says every target, its range, its source
and how sure it is. A fault says what is off, where, and which word of the engineer's trouble list it belongs to.
``engineer`` picks the moves and renders again.

Drops are judged for tone, dynamics, loudness and width; sung verses for their level under the drop and for the singer.
The tracks' figures are taken where the renderer gives them, before buses and master. Measured, not heard."""
from __future__ import annotations

import hashlib
import json
import tomllib
from functools import cache
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import devices, devices_space, passage, render_loud, sound_registry
from .render_mix import BUSES, loudness

FILE = Path(__file__).with_name("standards.toml")
RELEASES = Path(__file__).resolve().parents[4] / "docs" / "research" / "producer" / "releases-measured.json"
GROUPS = {"voice": ("voice",), "drums": ("kick", "snare", "hats", "percussion"), "bass": ("bass",),
          "other": ("chords", "lead", "texture", "song", "fx")}
# third octaves are judged by region, each by its worst third
REGIONS = {"50 to 100 Hz": (45, 112), "126 to 317 Hz": (112, 355), "400 to 1600 Hz": (355, 1800),
           "2 to 5 kHz": (1800, 5700), "6 to 13 kHz": (5700, 14400)}
REGION_WORDS = {"50 to 100 Hz": ("thin", "boomy"), "126 to 317 Hz": ("thin", "muddy"), "400 to 1600 Hz": ("thin", "muddy"),
                "2 to 5 kHz": ("the voice is buried", "harsh"), "6 to 13 kHz": ("small", "harsh")}
WEIGHT = {"high": 1.0, "medium": 1.0, "low": 0.5}
REMARK_SLACK = 0.5          # a remark this close to its mark weighs nothing: no move is made for it
LEAD_OVER_HZ = 500.0        # who leads a drop is read above this (the lead's rule of 1 January 2027)


def both(x: np.ndarray) -> np.ndarray:
    """``(frames, 2)``: a part that arrives mono is the same in both channels; every reader that adds parts takes it so."""
    x = np.asarray(x)
    return x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)


def part_power(x: np.ndarray, rate: int, over_hz: float = LEAD_OVER_HZ) -> float:
    """The power of a part above ``over_hz`` on both channels, (L² + R²) / 2, never the mono sum (the lead's rule of 2
    January 2027): every comparison of how loud parts are reads it this way; the mono sum is for questions about mono."""
    x = np.asarray(x, np.float64)
    y = sosfilt(butter(4, over_hz, "highpass", fs=rate, output="sos"), x, axis=0)
    return float(np.mean(np.square(y))) if len(y) else 0.0


SOUNDS_DB = -20.0          # a bar where singer and lead are this far under the drums has nothing leading in it


def lead_bars(voice: np.ndarray | None, lead: np.ndarray | None, drums: np.ndarray, rate: int, bar_s: float) -> list[tuple[float, float]]:
    """``(the louder of singer and lead, the drums)``, ``part_power`` of each, for every bar the drums play; 0 for the leader
    where neither sounds."""
    bar = max(int(round(bar_s * rate)), 1)
    out = []
    for a in range(0, len(drums), bar):
        if len(drums) - a < bar // 2 and a:             # a stub at the end says nothing on its own
            break
        leading = max((part_power(x[a:a + bar], rate) for x in (voice, lead) if x is not None), default=0.0)
        out.append((leading, part_power(drums[a:a + bar], rate)))
    floor = max((b for _, b in out), default=0.0) * 10 ** (SOUNDS_DB / 10)              # a bar without the beat has nothing to stand over
    return [(a if a > max(b * 10 ** (SOUNDS_DB / 10), 1e-12) else 0.0, b) for a, b in out if b > max(floor, 1e-12)]


def lead_share(voice: np.ndarray | None, lead: np.ndarray | None, drums: np.ndarray, rate: int, bar_s: float) -> float | None:
    """dB of the one who leads against the drums over one stretch (the lead's rules of 2 January 2027, for this desk and for the
    checks alike): bar by bar the louder of the singer and the lead, and only the bars where one of them sounds, so a chop in
    every second bar is read where it is and not against its own silences. None where nothing leads or no drums sound."""
    heard = [(a, b) for a, b in lead_bars(voice, lead, drums, rate, bar_s) if a > 0]
    leading, under = sum(a for a, _ in heard), sum(b for _, b in heard)
    return float(10 * np.log10(leading / under)) if leading > 1e-12 and under > 1e-12 else None


@cache
def table() -> dict:
    return tomllib.loads(FILE.read_text(encoding="utf-8"))


@cache
def releases() -> dict:
    return json.loads(RELEASES.read_text(encoding="utf-8"))


def standard(name: str, style: str | None = None) -> dict:
    """One row of the table with ``low`` and ``high`` for ``style``; a withdrawn row is still found by name, for a reader outside the desk."""
    row = next(s for s in (*table()["standard"], *table().get("withdrawn", [])) if s["id"] == name)
    if style in row.get("by_style", {}):
        row = row | dict(zip(("low", "high"), row["by_style"][style]))
    return row


def third_range(style: str | None = None) -> tuple[list[float], list[float]]:
    """Per third octave of ``passage.CENTRES``: the lowest and highest level the releases allow. A dance ``style`` may hold
    more at 50 and 63 Hz, as released remixes do (``standards.toml``, [tone])."""
    tone = table()["tone"]
    slack = tone["tolerance_db"]
    low, high = [row[0] - slack for row in releases()["thirds_db"]], [row[2] + slack for row in releases()["thirds_db"]]
    if style in tone["dance_styles"]:
        high[:len(tone["dance_high_db"])] = tone["dance_high_db"]
    return low, high


# ------------------------------------------------------------------------------------------------ measuring a render
def lead_role(track: dict, role: str) -> str:
    """The role ``track`` counts under when who leads a drop is read: "lead" for a take of the song's melody or music and
    for an instrument that plays the song's own tune; a pad or chord sound is a lead in no other way, whatever the score
    calls it. ``role``: the score's role, else the sound's."""
    if role in ("bass", *GROUPS["drums"], "voice"):
        return role
    if any(way in play for play in track.get("play") or [] for way in ("under", "hook", "tune")):
        return "lead"
    if track.get("part") in ("melody", "music") and "role" not in track:
        return "lead"
    sound = sound_registry.sounds().get(track.get("sound", "")) if role == "lead" else None
    return sound.role if sound and sound.role in ("chords", "texture") else role


def sections(score: dict, rendered) -> list[tuple[str, str, int, int]]:
    """(``drop``, ``verse`` or ``build``, its name, first frame, frame after)."""
    out = []
    for s in score.get("sections") or []:
        kind = {"drop": "drop", "verse": "verse", "pre": "verse", "build": "build"}.get(s["kind"])
        a, b = max(rendered.at(s["from"]), 0), min(rendered.at(s["to"]), len(rendered.mix))
        if kind and b - a >= rendered.rate:
            out.append((kind, s.get("name") or s["kind"], a, b))
    return out


def _square(x: np.ndarray) -> float:
    return float(np.mean(np.square(x, dtype=np.float64)))


def _bus_peaks(buses: dict, into: np.ndarray | None) -> dict:
    """Of the highest samples of the mix that goes into the master (the buses summed, where the renderer does not give it),
    the share each bus holds: what to act on to bring the peaks down."""
    if not buses:
        return {}
    total = sum(buses.values()) if into is None else into
    mono = total[:, 0] + total[:, 1]
    at = np.flatnonzero(np.abs(mono) >= np.percentile(np.abs(mono), 99.9))
    way, top = np.sign(mono[at]), float(np.mean(np.abs(mono[at]))) + 1e-12
    return {bus: round(float(np.mean((x[at, 0] + x[at, 1]) * way)) / top, 2) for bus, x in buses.items()}


def _drum_peaks(tracks: dict, total: np.ndarray, rate: int) -> dict:
    """Per drum track of a drop: its share of the highest samples of ``total``, its level against it, and the attack of its
    own hits (so that softening its peaks can be held to what keeps them)."""
    if not tracks or _square(total) <= 0:
        return {}
    mono = total[:, 0] + total[:, 1]
    at = np.flatnonzero(np.abs(mono) >= np.percentile(np.abs(mono), 99.9))
    way, top = np.sign(mono[at]), float(np.mean(np.abs(mono[at]))) + 1e-12
    return {name: {"share": round(float(np.mean((x[at, 0] + x[at, 1]) * way)) / top, 2),
                   "level_db": round(passage.db(_square(x) / _square(total)), 1),
                   "attack": passage.attack(x, passage.hits(x, rate), rate)} for name, x in tracks.items()}


def _low_db(x: np.ndarray, rate: int) -> float:
    hz, power = passage.spectrum((x[:, 0] + x[:, 1]) / 2, rate)
    return passage.db(passage.band(hz, power, 20, passage.LOW_HZ))


def _track_bands(x: np.ndarray, rate: int) -> dict:
    """What one track puts into a passage: power by region, sub and voice band, and its side power."""
    hz, left = passage.spectrum(x[:, 0], rate)
    right = passage.spectrum(x[:, 1], rate)[1]
    power = (left + right) / 2
    side = passage.spectrum((x[:, 0] - x[:, 1]) / 2, rate)[1]
    return {"thirds": passage.thirds(hz, power, 1.0), **{name: passage.band(hz, power, a, b) for name, (a, b) in REGIONS.items()},
            "sub": passage.band(hz, power, 10, 45), "low": passage.band(hz, power, 40, 140),
            "voice band": passage.band(hz, power, 1000, 4000), "over lead": passage.band(hz, power, LEAD_OVER_HZ, 20000), "air": passage.band(hz, power, 5700, 20000),
            "low side": passage.band(hz, side, 20, passage.LOW_HZ), "side": float(side.sum()), "square": _square(x),
            "side thirds": [passage.band(hz, side, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) for c in passage.CENTRES]}


_READ: dict = {}                    # a track's bands in a passage, by what they were read from: kept between the rounds


def _bands_of(x: np.ndarray, rate: int) -> dict:
    """``_track_bands`` of this very audio, read once: a step of the engineer leaves most tracks as they were."""
    key = (hashlib.blake2b(np.ascontiguousarray(x).tobytes(), digest_size=16).digest(), rate)
    if key not in _READ:
        if len(_READ) > 2000:
            _READ.clear()
        _READ[key] = _track_bands(x, rate)
    return dict(_READ[key])


def between_kicks(mix: np.ndarray, rate: int, bpm: float, bars: int = 8) -> float | None:
    """How much of a mix sustains between the blows: dB of the level from a quarter to nine tenths of a beat after each kick
    against the first quarter, the middle of the kicks of the loudest ``bars`` bars. The kicks are found in the mix itself
    (under 150 Hz), so that our render and a released record are read alike. None without four kicks."""
    x = both(mix).astype(np.float32)
    bar, beat = int(240.0 / bpm * rate), 60.0 / bpm
    power = [float(np.mean(np.square(x[a:a + bar], dtype=np.float64))) for a in range(0, max(len(x) - bar + 1, 1), bar)]
    first = max(range(max(len(power) - bars + 1, 1)), key=lambda i: sum(power[i:i + bars]))
    x = x[first * bar:(first + bars) * bar]
    low = sosfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), x, axis=0).astype(np.float32)
    at = [int(ms * rate / 1000) for ms in passage.hits(low, rate)]
    quarter, most = int(0.25 * beat * rate), int(0.9 * beat * rate)
    read = []
    for start, following in zip(at, [*at[1:], len(x)]):
        end = min(start + most, following, len(x))
        if end - start >= 2 * quarter:
            on = _square(x[start:start + quarter])
            read.append(10 * np.log10((_square(x[start + quarter:end]) + 1e-12) / max(on, 1e-12)))
    return round(float(np.median(read)), 2) if len(read) >= 4 else None


def _between_drops(score: dict, rendered, passages: list) -> float | None:
    """``between_kicks`` of every 8-bar block of the drops (a tail of 4 bars or more is a block): each drop's middle one on
    its passage, and the middle of them all."""
    bpm = float(score.get("bpm") or 124.0)
    bar = int(240.0 / bpm * rendered.rate)
    every: list = []
    for p in passages:
        if p["kind"] != "drop":
            continue
        a, b = p["frames"]
        read = [v for s in range(a, b, 8 * bar) if min(b - s, 8 * bar) >= 4 * bar
                and (v := between_kicks(rendered.mix[s:min(s + 8 * bar, b)], rendered.rate, bpm)) is not None]
        if read:
            p["between_kicks_db"] = round(float(np.median(read)), 2)
            every += read
    return round(float(np.median(every)), 2) if every else None


def _gates_attack(score: dict, rendered, passages: list) -> None:
    """Each drop's attack as the gate reads it on the finished mix, with the gate's own functions: its kicks, its drop (from the
    score, on the score's tempo) and its rise; a mark the gate refuses is never one the engineer stops at. Where the gate
    finds no hit, the reading above stays."""
    from . import gate                  # read here: ``gate`` itself reads this module

    drops = [p for p in passages if p["kind"] == "drop"]
    if not drops or rendered.rate != gate.RATE:
        return
    bpm = float(score.get("bpm") or 124.0)
    song = gate.Song(np.asarray(rendered.mix, np.float32), bpm=bpm, scored=True)
    seconds = lambda a, b: (a / gate.RATE, b / gate.RATE)
    theirs = {int(d): (e, gate.hit_rise(song.mono, list(song.kicks), seconds(song.span(d, e).start, song.span(d, e).stop)))
              for d, e in song.drops(gate.drops_of(score | {"bpm": bpm}))}
    for p in drops:
        a, b = p["frames"]
        _, read = theirs.get(int(round(a / rendered.rate / song.bar)), (None, None))
        if read is None:
            read = gate.hit_rise(song.mono, list(song.kicks), seconds(a, b))
        if read is not None:
            p["attack"] = read


def _whole_drops(score: dict, rendered, passages: list) -> None:
    """Which whole drop (``gate.drop_runs``) each drop section belongs to, as ``run``: its first section's name; and on that
    first one ``run_lufs``, the loudest 8 bars of the whole drop."""
    from . import gate                  # read here: ``gate`` itself reads this module

    found = {p["name"]: p for p in passages if p["kind"] == "drop"}
    for run in gate.drop_runs(score):
        names = [s.get("name") or s["kind"] for s in run]
        here = [found[n] for n in names if n in found]
        if not here:
            continue
        for p in here:
            p["run"] = here[0]["name"]
        whole = rendered.mix[here[0]["frames"][0]:here[-1]["frames"][1]]
        bar = 240.0 / float(score.get("bpm") or 124.0)
        loudest = render_loud.measure(whole, rendered.rate, 240.0 / bar)[0]
        here[0]["run_lufs"] = loudest if loudest is not None else here[0]["lufs"]


def measure(score: dict, rendered) -> dict:
    """``{"passages": [{"kind", "name", "mix": figures, "lufs", "tracks": {name: bands}}], "master": the renderer's
    report, "roles": {track: role}, "peaks": {track: its highest sample, dBFS}, "masked_bars": how many}``."""
    rows = rendered.report["tracks"]
    found = sections(score, rendered)
    passages = []
    for kind, name, a, b in found:
        figures = passage.figures(rendered.mix[a:b], rendered.rate)
        if figures:
            passages.append({"kind": kind, "name": name, "frames": (a, b), "mix": figures,
                             "lufs": loudness(rendered.mix[a:b], rendered.rate), "tracks": {}})
    written = {t["name"]: t for t in score.get("tracks") or []}
    roles = {name: lead_role(written.get(name, {}), row["role"]) for name, row in rows.items()}
    # every track is asked for once (the renderer makes it anew each time); per drop the kick's and snare's are summed too,
    # to find where the hits start
    sums = {i: np.zeros((b - a, 2), np.float32)
            for i, (a, b) in enumerate(p["frames"] for p in passages) if passages[i]["kind"] == "drop"}
    buses: dict = {i: {} for i in sums}                 # per drop, each usual bus's tracks summed (before its processing)
    drums: dict = {i: {} for i in sums}                 # per drop, each drum track's own stretch
    groups: dict = {i: {} for i in sums}                # per drop, who stands against whom, summed as they sound together
    whole = [np.zeros((p["frames"][1] - p["frames"][0], 2), np.float32) for p in passages]      # the tracks alone, summed
    for track in rendered.tracks:
        x = both(rendered.tracks[track])
        for i, p in enumerate(passages):
            a, b = p["frames"]
            if i in sums:
                if roles[track] in ("kick", "snare"):
                    sums[i] += x[a:b]
                if roles[track] in GROUPS["drums"] and _square(x[a:b]) > 1e-9:
                    drums[i][track] = np.array(x[a:b])
                if part := next((g for g, who in SIDES.items() if roles[track] in who), None):
                    groups[i].setdefault(part, np.zeros((b - a, 2), np.float32))[:] += x[a:b]
                if bus := BUSES.get(roles[track]):
                    buses[i].setdefault(bus, np.zeros((b - a, 2), np.float32))[:] += x[a:b]
            whole[i] += x[a:b]
            if _square(x[a:b]) > 1e-9:
                p["tracks"][track] = _bands_of(x[a:b], rendered.rate)
    for p, x in zip(passages, whole):
        if p["kind"] in ("drop", "build") and _square(x) > 1e-9:
            p["tracks_lost_db"] = passage.figures(x, rendered.rate)["mono_thirds_db"]
    for i, struck in sums.items():
        a, b = passages[i]["frames"]
        at = passage.hits(struck, rendered.rate) if _square(struck) > 1e-9 else []
        passages[i]["attack"] = passage.attack(rendered.mix[a:b], at, rendered.rate)
        into = getattr(rendered, "into", None)
        passages[i]["bus_peaks"] = _bus_peaks(buses[i], None if into is None else into[a:b])
        passages[i]["drum_peaks"] = _drum_peaks(drums[i], sum(buses[i].values()) if into is None else into[a:b], rendered.rate)
        passages[i]["over_lead"] = {g: part_power(groups[i][g], rendered.rate) if g in groups[i] else 0.0 for g in SIDES}
        if "drums" in groups[i]:
            stretch = (groups[i].get("voice"), groups[i].get("lead"), groups[i]["drums"], rendered.rate, 240.0 / float(score.get("bpm") or 124.0))
            bars = lead_bars(*stretch)
            passages[i]["lead_share"] = lead_share(*stretch)
            passages[i]["lead_top"] = max((10 * np.log10(a / b) for a, b in bars if a > 0 and b > a * 1e-3), default=None)  # real drums
            passages[i]["bare_bars"], passages[i]["bars"] = sum(a == 0 for a, _ in bars), len(bars)
    _gates_attack(score, rendered, passages)
    masked = set()
    for name, row in rows.items():
        if row["role"] == "voice":
            for part in filter(None, str(row.get("masked_bars") or "").split(", ")):
                a, _, b = part.partition("-")
                masked.update(range(int(a), int(b or a) + 1))
    peaks = {name: row["peak_db"] for name, row in rows.items() if row.get("peak_db") is not None}
    bar = 240.0 / float(score.get("bpm") or 124.0)
    _whole_drops(score, rendered, passages)
    for drop in passages:                               # the bar before every whole drop, whatever the section there is called
        start, n = drop["frames"][0], int(bar * rendered.rate)
        if drop["kind"] == "drop" and start >= n and drop.get("run", drop["name"]) == drop["name"]:
            drop["bass_out_db"] = (_low_db(rendered.mix[slice(*drop["frames"])], rendered.rate)
                                   - _low_db(rendered.mix[start - n:start], rendered.rate))
    return {"passages": passages, "master": rendered.report.get("master") or {}, "roles": roles, "peaks": peaks, "style": score.get("style"),
            "masked_bars": len(masked), "between_kicks_db": _between_drops(score, rendered, passages)}


SIDES = {"lead": ("lead",), "voice": ("voice",), "drums": GROUPS["drums"], "bass": ("bass",), "rest": ("chords", "texture", "song", "fx")}


def leader(p: dict, roles: dict) -> str | None:
    """Who leads this drop: the louder of its lead tracks and the singer, as the checks read it; None without either."""
    power = {who: over_lead(p, roles)[who] for who in ("lead", "voice")}
    who = max(power, key=power.get)
    return who if power[who] > 0 else None


def over_lead(p: dict, roles: dict) -> dict:
    """Power above ``LEAD_OVER_HZ`` of the lead, the singer, the drums, the bass and the rest, as ``part_power`` reads each
    group's summed audio (a drop as ``measure`` leaves it); a stand-in drop with only per-track figures gives their sum."""
    if "over_lead" in p:
        return p["over_lead"]
    return {part: sum(b["over lead"] for n, b in p["tracks"].items() if roles[n] in who) for part, who in SIDES.items()}


def _group(p: dict, roles: dict, group: str, key: str) -> float:
    return sum(bands[key] for name, bands in p["tracks"].items() if roles[name] in GROUPS[group])


# ------------------------------------------------------------------------------------------------ judging
def _fault(row: dict, where: str, value: float, **more) -> dict | None:
    low, high = row.get("low"), row.get("high")
    off = value - low if low is not None and value < low else value - high if high is not None and value > high else 0.0
    if abs(off) < 0.05 * min(row["scale"], 1.0):        # a hair, on the row's own scale: a share is judged finer than a dB
        return None
    if off > 0 and row.get("high_remark"):           # said, never moved
        return {"id": row["id"], "where": where, "value": round(float(value), 2), "low": low, "high": high, "off": round(float(off), 2),
                "severity": 0.0, "unit": row.get("unit", ""), "trouble": row.get("high_trouble"), "sure": row["sure"],
                **more, "remark": True}
    if off > 0 and row.get("high_aim"):            # an edge the releases keep: a remark, and moved toward the row's aim
        return {"id": row["id"], "where": where, "value": round(float(value), 2), "low": low, "high": high, "off": round(float(off), 2),
                "severity": round(abs(off) / row["scale"] * WEIGHT[row["sure"]] / 2, 2), "unit": row.get("unit", ""),
                "trouble": row.get("high_trouble"), "sure": row["sure"], **more, "remark": True}
    if off < 0 and row.get("low_remark"):           # an aim within the floors: said with its cause, chased only when far
        weight = 0.0 if -off <= REMARK_SLACK else abs(off) / row["scale"] * WEIGHT[row["sure"]] / 2
        more = {**more, "remark": True}
        return {"id": row["id"], "where": where, "value": round(float(value), 2), "low": low, "high": high, "off": round(float(off), 2),
                "severity": round(weight, 2), "unit": row.get("unit", ""), "trouble": row.get("low_trouble"), "sure": row["sure"], **more}
    return {"id": row["id"], "where": where, "value": round(float(value), 2), "low": low, "high": high, "off": round(float(off), 2),
            "severity": round(abs(off) / row["scale"] * WEIGHT[row["sure"]], 2), "unit": row.get("unit", ""),
            "trouble": row.get("low_trouble" if off < 0 else "high_trouble"), "sure": row["sure"], **more}


def _tone(p: dict, style: str | None = None) -> list[dict]:
    low, high = third_range(style)
    sure = table()["tone"]["sure"]
    out = []
    for region, (a, b) in REGIONS.items():
        offs = [(v - lo if v < lo else v - hi if v > hi else 0.0, c, v, lo, hi)
                for c, v, lo, hi in zip(passage.CENTRES, p["mix"]["thirds_db"], low, high) if a <= c < b]
        off, centre, value, lo, hi = max(offs, key=lambda o: abs(o[0]))
        if abs(off) >= 0.1:              # the range already holds the allowed 3 dB: any step beyond is a fault
            out.append({"id": "tone", "where": p["name"], "region": region, "hz": round(centre), "value": value, "low": round(lo, 1),
                        "high": round(hi, 1), "off": round(off, 1), "severity": round(abs(off) / 2 * WEIGHT[sure], 2), "unit": "dB",
                        "trouble": REGION_WORDS[region][off > 0], "sure": sure})
    return out


def returns_settings(score: dict) -> list[tuple[str, float, float]]:
    """(where, pre-delay ms, high-pass Hz) of every long reverb: the desk's returns the score sends to, and any in a strip."""
    used = {kind for t in score.get("tracks") or [] for kind in [*(t.get("sends") or {}), *(t.get("moves") or {})]
            if kind in ("room", "hall")}
    found = [(f"return {name}", devices.returns(name).set) for name in sorted(used)]
    strips = [*(score.get("tracks") or []), *(score.get("buses") or {}).values()]
    found += [("a strip", {"space": "room", "predelay_ms": -1, "low_hz": 250} | d) for s in strips for d in s.get("strip") or []
              if d.get("kind") == "reverb"]
    out = []
    for where, s in found:
        space = s["space"]
        if space == "room":
            continue
        delay = s["predelay_ms"] if s["predelay_ms"] >= 0 else devices_space.ROOMS[space][2]
        out.append((f"{where} ({space})", float(delay), float(s["low_hz"])))
    return out


def judge(score: dict, got: dict) -> list[dict]:
    """The faults, the worst first."""
    style, roles, out = score.get("style"), got["roles"], []

    def hold(name: str, where: str, value, **more):
        if value is not None and (fault := _fault(standard(name, style), where, value, **more)):
            out.append(fault)

    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    verses = [p for p in got["passages"] if p["kind"] == "verse" and any(roles[n] == "voice" for n in p["tracks"])]
    for p in drops:
        mix, where = p["mix"], p["name"]
        out += _tone(p, style)
        hold("slope", where, mix["slope_db_oct"])
        for name, key in (("low_mid", "low_mid_db"), ("sub", "sub_db"), ("peak_over_average", "peak_over_average_db"),
                          ("low_side", "low_side_db"), ("correlation", "correlation"), ("mono_loss", "mono_loss_db")):
            hold(name, where, mix[key])
        hold("loudness", where, p["lufs"])
        drums, bass = _group(p, roles, "drums", "low"), _group(p, roles, "bass", "low")
        if drums > 0 and bass > 0:
            hold("kick_over_bass", where, passage.db(drums) - passage.db(bass))
        hold("attack", where, p.get("attack"))
        hold("between_kicks", where, p.get("between_kicks_db"))
        spiky = standard("one_track_peaks")
        for name, d in (p.get("drum_peaks") or {}).items():
            if d["level_db"] <= spiky["quiet_db"]:
                hold("one_track_peaks", where, d["share"], track=name, level_db=d["level_db"])
        if who := leader(p, roles):
            parts = over_lead(p, roles)
            if parts["drums"] > 0 and parts[who] > 0:
                share = p.get("lead_share")
                hold("lead_over_drums", where, share if share is not None else passage.db(parts[who]) - passage.db(parts["drums"]),
                     leader=who, top=p.get("lead_top"))
                other = max(v for part, v in parts.items() if part != who)
                if other > 0:
                    hold("leader_loudest", where, passage.db(parts[who]) - passage.db(other), leader=who,
                         rival=max((part for part in parts if part != who), key=lambda part: parts[part]))
    for p in got["passages"]:
        if p["kind"] in ("drop", "build"):
            lost = [(v, c) for c, v in zip(passage.CENTRES, p["mix"].get("mono_thirds_db") or []) if v is not None]
            if lost:
                worst, centre = min(lost)
                low = standard("third_mono_loss")["low"]
                # the tracks alone say whether a track can cure it: an effect item, a return or a bus may make it instead
                theirs = p.get("tracks_lost_db")
                ours = [(c, v) for v, c in lost if v < low and (theirs is None or (theirs[passage.CENTRES.index(c)] or 0.0) < low / 2)]
                hold("third_mono_loss", p["name"], worst, hz=round(centre), lost=ours, elsewhere=not ours)
    for build, drop in zip(got["passages"], got["passages"][1:]):
        if build["kind"] == "build" and drop["kind"] == "drop":
            hold("drop_over_build", drop["name"], drop["lufs"] - build["lufs"])
    for p in drops:
        hold("bass_out", p["name"], p.get("bass_out_db"))
    whole = [p for p in drops if p.get("run", p["name"]) == p["name"]]         # a sung drop is no later drop
    for p in whole[1:]:
        hold("later_drop", p["name"], p.get("run_lufs", p["lufs"]) - whole[0].get("run_lufs", whole[0]["lufs"]))
    # loudness is an aim: under it with nothing else wrong is still worth another dB, as far as the floors let it
    aim = standard("loudness", style).get("aim")
    if aim is not None and drops and style not in standard("loudness").get("no_aim_remark", ()):
        top = max(drops, key=lambda p: p["lufs"])
        if standard("loudness", style)["low"] <= top["lufs"] < aim - REMARK_SLACK:
            off = top["lufs"] - aim
            out.append({"id": "loudness", "where": top["name"], "value": round(float(top["lufs"]), 2), "low": aim, "high": None,
                        "off": round(float(off), 2), "severity": round(-off * 0.25, 2), "unit": "LUFS", "trouble": "small",
                        "sure": standard("loudness")["sure"], "remark": True, "aim": True})
    if drops and verses:
        drop = float(np.median([p["lufs"] for p in drops]))
        for p in verses:
            if any(roles[n] in GROUPS["drums"] for n in p["tracks"]):                 # the edge is read on verses with a beat
                hold("verse_under_drop", p["name"], drop - p["lufs"])
    # the singer stands over the music where the singer leads: a verse, or a drop no lead track plays in
    for p in [*(d for d in drops if leader(d, roles) == "voice"), *verses]:
        voice = _group(p, roles, "voice", "voice band")
        rest = sum(_group(p, roles, g, "voice band") for g in ("drums", "bass", "other"))
        if voice > 1e-9 and rest > 0:
            hold("voice_over_music", p["name"], passage.db(voice) - passage.db(rest))
    hold("voice_masked", "the remix", float(got["masked_bars"]))
    master = got["master"]
    hold("limiting", "the master", master.get("max_limiting_db"))
    hold("true_peak", "the master", master.get("true_peak_dbtp"))
    # the renderer says how deep it clipped; it may go past the style's own where the limiter would pass its cap
    hold("clip", "the master", master.get("clip_db", devices.master_for(style or "house").get("clip_db", 0.0)))
    for where, delay, highpass in returns_settings(score):
        hold("reverb_predelay", where, delay)
        hold("reverb_highpass", where, highpass)
    return sorted(out, key=lambda f: -f["severity"])


def penalty(faults: list[dict]) -> float:
    return round(sum(f["severity"] for f in faults), 2)


def line(f: dict) -> str:
    what = f"{f['region']} at {f['hz']} Hz" if f["id"] == "tone" else standard(f["id"])["what"]
    if f["id"] == "third_mono_loss":
        what += f" ({f['hz']} Hz)"
    allowed = " to ".join(f"{v:g}" for v in (f["low"], f["high"]) if v is not None)
    if f["low"] is None:
        allowed = f"at most {f['high']:g}"
    elif f["high"] is None:
        allowed = f"at least {f['low']:g}"
    said = (f"{f['where']}: {what} is {f['value']:g} {f['unit']} (allowed {allowed}; sure: {f['sure']})"
            + (f", made by {f['track']}" if f.get("track") else "")
            + (", not from a track: an effect item, a return or a bus makes it" if f.get("elsewhere") else ""))
    if f.get("remark"):
        return f"remark: {said}"
    return said + (f" -> {f['trouble']}" if f["trouble"] else "")


def notes(got: dict) -> list[str]:
    """What is allowed and still worth saying."""
    limiting, over = got["master"].get("max_limiting_db"), standard("limiting")["note_over"]
    held = [f"what holds the loudness: {got['master']['said']}"] if got["master"].get("reached") is False and got["master"].get("said") else []
    if (between := got.get("between_kicks_db")) is not None:
        held.append(f"between the kicks the drops stand {between:+.1f} dB against on them (the middle of their 8-bar blocks): "
                    "the less sustains there, the sooner the ceiling is reached")
    if limiting is not None and over < limiting <= standard("limiting")["high"]:
        return [*held, f"the limiter takes {limiting:g} dB, over {over:g}: attacks begin to suffer"]
    return held


def report(score: dict, rendered) -> str:
    """The desk as the text the producer reads."""
    got = measure(score, rendered)
    if not any(p["kind"] == "drop" for p in got["passages"]):
        return "standards: no drop in what was rendered; render the whole remix to judge it"
    faults = judge(score, got)
    head = f"standards: {sum(not f.get('remark') for f in faults)} fault(s), weight {penalty(faults):g}. Measured, not heard."
    return "\n".join([head, *map(line, faults), *notes(got)])
