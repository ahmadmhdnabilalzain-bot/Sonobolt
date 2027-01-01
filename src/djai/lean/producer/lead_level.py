"""What to do so that a drop's lead stands over the drums (the lead's rule of 1 January 2027): read above 500 Hz, as the
checks read it (``standards.lead_role``, the louder of the lead tracks and the singer). At least 3 dB over, aim 4, over
10 only a remark. Under 3: first up to 2 dB out of what covers the lead at its strongest band between 1 and 4 kHz, then
the lead up, never above +4 on its track; still short: the sound is too thin for the place. A drop the singer leads is
left alone.

``lead_level`` answers for one drop from its parts (each track's audio before the buses); ``for_render`` for every drop of
a render; ``apply`` writes an answer into a score. The figures come from filtering and scaling the parts: a render after
``apply`` is the proof, and nothing here says how it sounds."""
from __future__ import annotations

import copy

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.devices import rbj
from . import engineer, instrument_fit, sound_registry, standards

RATE = 44_100
WANT_DB = 4.0
CUT_STEPS_DB = (0.5, 1.0, 1.5, 2.0)
RAISE_MOST_DB, TRACK_MOST_DB = 4.0, 4.0           # one answer raises no more, and no lead track ever stands above this
CENTRES = (1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0)
BELL_Q = 1.0
COVER_DB = 10.0               # a track covers the lead where it is no more than this under it in the bell's band
VOICE_PARTS = ("voice", "lead", "backing")


def _role(track: dict) -> str:
    """The role the score gives the track, else its sound's."""
    if "role" in track:
        return track["role"]
    if "part" in track:
        return "voice" if track["part"] in VOICE_PARTS else "song"
    known = sound_registry.sounds().get(track.get("sound", ""))
    return known.role if known else "texture"


def _group(track: dict) -> str:
    """"voice", "lead", "drums", "bass", "chords" or "rest"."""
    part = track.get("part")
    if part in VOICE_PARTS:
        return "voice"
    role = standards.lead_role(track, _role(track))
    if role == "lead":
        return "lead"
    if role in standards.GROUPS["drums"] or part == "drums":
        return "drums"
    if role == "bass" or part == "bass":
        return "bass"
    return "chords" if role == "chords" else "rest"


def _mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def _above(x: np.ndarray, rate: int) -> float:
    return float(np.mean(sosfilt(butter(4, standards.LEAD_OVER_HZ, "highpass", fs=rate, output="sos"), x) ** 2))


def _band_power(x: np.ndarray, rate: int, low: float, high: float) -> float:
    power = np.abs(np.fft.rfft(x)) ** 2
    hz = np.fft.rfftfreq(len(x), 1 / rate)
    return float(power[(hz >= low) & (hz < high)].sum()) / max(len(x), 1) ** 2


def _db(a: float, b: float) -> float:
    return float(10 * np.log10(max(a, 1e-20) / max(b, 1e-20)))


def _level_now(track: dict, bar: float) -> float:
    """The track's level in the drop that starts at ``bar``, dB: its own and what a level move holds there."""
    held = 0.0
    for point in (track.get("moves") or {}).get("level") or []:
        if point[0] <= bar:
            held = float(point[1])
    return float(track.get("level", 0.0)) + held


def lead_level(score: dict, parts: dict, rate: int, drop: dict, material=None) -> dict:
    """``{"drop", "from", "to", "leader", "share_db", "want_db", "moves", "after_db", "thin", "better", "say"}`` for one
    drop. ``parts``: ``{track name: its audio in this drop, before the buses}``. ``moves``: ``{"track", "bell": {"hz",
    "db", "q"}}`` and ``{"track", "level_db"}`` (added in this drop). ``better``: a sound name, where one is known."""
    name, first, end = str(drop.get("name") or drop.get("kind")), drop["from"], drop["to"]
    tracks = {t["name"]: t for t in score.get("tracks") or [] if t["name"] in parts}
    groups: dict = {}
    for track_name, track in tracks.items():
        x = _mono(parts[track_name])
        if np.any(np.abs(x) > 1e-5):                       # a track that is silent here is no part of this drop
            groups.setdefault(_group(track), {})[track_name] = x
    answer = {"drop": name, "from": first, "to": end, "leader": None, "share_db": None, "want_db": WANT_DB, "moves": [],
              "after_db": None, "thin": False, "better": None, "say": ""}
    sums = {g: sum(found.values()) for g, found in groups.items()}
    power = {g: _above(x, rate) for g, x in sums.items()}
    marked = [g for g in ("lead", "voice") if power.get(g, 0) > 1e-9]
    if not marked:
        return answer | {"say": f"{name}: neither a lead track nor the singer sounds; mark or add a lead."}
    leader = max(marked, key=power.get)
    answer["leader"] = leader
    if power.get("drums", 0) <= 1e-9:
        return answer | {"say": f"{name}: no drums, nothing to stand over."}
    share = _db(power[leader], power["drums"])
    answer["share_db"] = answer["after_db"] = round(share, 1)
    if leader == "voice":
        return answer | {"say": f"{name}: the singer leads: left alone."}
    low, high = standards.standard("lead_over_drums")["low"], standards.standard("lead_over_drums")["high"]
    if share >= low - 0.05:
        return answer | {"say": f"{name}: the lead stands {share:+.1f} dB over the drums: nothing to do."
                                + (f" Above {high:g} dB is only a remark." if share > high else "")}
    lead = dict(groups["lead"])
    drums = dict(groups.get("drums", {}))
    said, need = [], WANT_DB - share

    # 1. what covers the lead at its strongest band gives way
    total = sums["lead"]
    centre = max(CENTRES, key=lambda c: _band_power(total, rate, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)))
    band = (centre / 2 ** 0.5, centre * 2 ** 0.5)
    mine = _band_power(total, rate, *band)
    covers = [n for g in ("drums", "chords") for n, x in groups.get(g, {}).items()
              if mine > 0 and _db(_band_power(x, rate, *band), mine) > -COVER_DB]
    if covers:
        for depth in CUT_STEPS_DB:
            bell = rbj("bell", centre, BELL_Q, -depth, rate)[None]
            cut = {n: sosfilt(bell, x) if n in covers else x for n, x in drums.items()}
            now = _db(power["lead"], _above(sum(cut.values()), rate))
            if now - share >= need:
                break
        drums = cut
        answer["moves"] += [{"track": n, "bell": {"hz": centre, "db": -depth, "q": BELL_Q}} for n in covers]
        said.append(f"{depth:g} dB out of {', '.join(covers)} at {centre:g} Hz")
        share_now = now
    else:
        share_now = share

    # 2. the lead comes up
    drum_power = _above(sum(drums.values()), rate)
    want = min(WANT_DB - share_now, RAISE_MOST_DB)
    if want > 0.05:
        raised = {}
        for n, x in lead.items():
            up = round(float(np.ceil(min(want, max(TRACK_MOST_DB - _level_now(tracks[n], first), 0.0)) * 10 - 1e-9) / 10), 1)
            raised[n] = x * 10 ** (up / 20)
            if up > 0:
                answer["moves"].append({"track": n, "level_db": up})
                said.append(f"{n} {up:+g} dB")
        share_now = _db(_above(sum(raised.values()), rate), drum_power)
    answer["after_db"] = round(share_now, 1)
    answer["thin"] = share_now < low - 0.05
    say = f"{name}: the lead stands {share:+.1f} dB over the drums" + (f"; {'; '.join(said)}: {share_now:+.1f} dB." if said else ".")
    if answer["thin"]:
        used = {tracks[n].get("sound") for n in lead}
        found = [c["sound"] for c in instrument_fit.best(material) if c["sound"] not in used] if material is not None else []
        answer["better"] = found[0] if found else None
        say += " The sound is too thin for this place" + (
            f": {'let ' + found[0] + ' play the tune with it' if any('part' in tracks[n] for n in lead) else 'use ' + found[0]}."
            if found else "; the chooser knows no better one for this song.")
    return answer | {"say": say}


def for_render(score: dict, rendered, material=None) -> list[dict]:
    """One answer per drop of a finished render."""
    out = []
    for kind, name, a, b in standards.sections(score, rendered):
        if kind != "drop":
            continue
        drop = next(s for s in score["sections"] if s["kind"] == "drop" and (s.get("name") or s["kind"]) == name)
        parts = {n: x[a:b] for n, x in rendered.tracks.items()}
        out.append(lead_level(score, parts, rendered.rate, drop, material))
    return out


def apply(score: dict, answer: dict) -> dict:
    """A copy of ``score`` with the answer written in: bells on the track's strip (marked as the engineer's; the deeper of
    two stays, so asking twice cuts no more), levels as a move held over this drop only."""
    out = copy.deepcopy(score)
    first, end = answer["from"], answer["to"]
    for move in answer["moves"]:
        track = next(t for t in out["tracks"] if t["name"] == move["track"])
        if bell := move.get("bell"):
            bands = engineer._device(out, track["name"], _role(track), "eq").setdefault("bands", [])
            same = next((b for b in bands if b[0] == bell["hz"]), None)
            if same:
                same[1] = min(same[1], bell["db"])
            elif len(bands) < 8:
                bands.append([bell["hz"], bell["db"], bell["q"]])
            continue
        points = [list(p) for p in (track.get("moves") or {}).get("level") or [[1, 0.0]]]
        if any(len(p) > 2 and p[2] != "hold" for p in points) or any(len(p) == 2 for p in points[1:]):
            engineer._level(out, track["name"], move["level_db"])          # the producer's own ramps stay: all over
            continue
        value = {p[0]: float(p[1]) for p in points}
        at = lambda bar: next((v for b, v in sorted(value.items(), reverse=True) if b <= bar), 0.0)
        value.setdefault(first, at(first))
        value.setdefault(end, at(end))
        for bar in [b for b in value if first <= b < end]:
            value[bar] = round(value[bar] + move["level_db"], 1)
        track.setdefault("moves", {})["level"] = [[b, v, "hold"] if b > 1 else [b, v] for b, v in sorted(value.items())]
    return out
