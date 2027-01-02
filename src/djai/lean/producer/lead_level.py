"""What to do so that a drop's lead stands over the drums (the lead's rules of 1 January 2027): read above 500 Hz, as the
checks read it (``standards.lead_role``, the louder of the lead tracks and the singer). At least 3 dB over, aim 3.5 so that
the rendered file lands over 3, over 10 only a remark. Under 3:

1. up to 2 dB out of the drums and chords where they cover the lead at its strongest band between 1 and 4 kHz;
2. a thin lead (less than a quarter of its power above 500 Hz) gets a second instrument with the same notes;
3. the lead comes up, at most 4 dB on top of the level the score has;
4. where that is used up and it is still under 3, the second instrument, if it did not come before.

The second instrument is chosen by what suits the song first (one the score already plays, then ``instrument_fit``'s
order), and only then by whether it does the job; it adds 1.5 to 5 dB and is a track of its own in the drop. Nothing is
raised or added where the singer sings. A drop the singer leads is left alone. Still under 3 after all of it: an open fault.

The limiter is judged after: ``settle`` renders again and keeps the change when the limiter takes no more than before or
no more than 5.0 dB, whichever is larger; else it is undone and says why. The order for whoever calls it: drum peaks
first, the lead second, loudness last.

``lead_level`` answers for one drop from its parts (each track's audio before the buses); ``for_render`` for every drop of
a render; ``apply`` writes an answer into a score; ``settle`` does all of it. The second instrument is rendered and
measured before it is offered; the rest is figured by filtering and scaling the parts, and the render after is the proof.
Nothing here says how it sounds."""
from __future__ import annotations

import copy

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.devices import rbj
from . import engineer, instrument_fit, sound_registry, standards

WANT_DB = 3.5                          # the floor is the standard's 3 dB
CUT_STEPS_DB = (0.5, 1.0, 1.5, 2.0)
RAISE_MOST_DB = 4.0                    # on top of the level the score has, in this drop
DOUBLE_DB = (1.5, 5.0)                 # what a second instrument may add to the lead
THIN_DB = -6.0                         # a lead with less of its power above 500 Hz than this is thin
SINGS_DB = 12.0                        # the singer sings in a drop where the voice is no more than this under the lead
TRIED = 3                              # second instruments heard alone before the most suiting one is taken anyway
AT_CAP = "the limiter was at the cap before I came: lower what drives it (the drum peaks), then run lead_level again"
CENTRES = (1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0)
BELL_Q = 1.0
COVER_DB = 10.0               # a track covers the lead where it is no more than this under it in the bell's band
VOICE_PARTS = ("voice", "lead", "backing")
DOUBLE = "lead double"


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


def _partners(score: dict, lead: list[dict], drop: dict, material) -> list[dict]:
    """Second instruments for the lead tracks of this drop, each a track of its own, the most suiting first: what the
    score already plays elsewhere and the chooser offers, then the chooser's order. A take of the song's melody gets an
    instrument under it; a lead with notes gets the same notes."""
    if material is None:
        return []
    used = {t.get("sound") for t in lead}
    chosen = {t.get("sound") for t in score.get("tracks") or [] if t.get("play")} - used
    offered = [c for c in instrument_fit.best(material) if c["sound"] not in used]
    first, end, out = drop["from"], drop["to"], []
    for found in sorted(offered, key=lambda c: c["sound"] not in chosen):
        plays = []
        for p in (p for t in lead if "sound" in t for p in t.get("play") or [] if "under" not in p):
            a, b = max(p.get("from", first), first), min(p.get("to", end), end)
            if b > a and "take" not in p:
                plays.append(dict(p, **{"from": a, "to": b}))
        if not plays:
            if not any(t.get("part") in ("melody", "music") for t in lead):
                continue
            plays = [dict(found["play"], **{"from": first, "to": end})]
        out.append({"name": f"{DOUBLE} {drop.get('name') or first}", "sound": found["sound"], "role": "lead",
                    "values": dict(found.get("values") or {}), "play": plays})
    return out


def _play_alone(score: dict, track: dict, material, drop: dict) -> np.ndarray:
    """What ``track`` alone sounds like in this drop: rendered without everything else."""
    from .render import render          # the renderer imports much; only a doubling needs it here

    alone = {k: v for k, v in score.items() if k not in ("tracks", "buses", "fx", "master")} | {"tracks": [track]}
    got = render(alone, material)
    return got.tracks[track["name"]][got.at(drop["from"]):got.at(drop["to"])]


def lead_level(score: dict, parts: dict, rate: int, drop: dict, material=None, *, play_alone=None) -> dict:
    """``{"drop", "from", "to", "leader", "share_db", "want_db", "moves", "after_db", "thin", "fault", "double", "say"}``
    for one drop. ``parts``: ``{track name: its audio in this drop, before the buses}``. ``moves``: ``{"track", "bell":
    {"hz", "db", "q"}}``, ``{"track", "level_db"}`` (added in this drop) and ``{"add": track}`` (the second instrument,
    also named in ``double``). ``play_alone(track)``: a second instrument's audio in the drop (rendered when not given)."""
    name, first, end = str(drop.get("name") or drop.get("kind")), drop["from"], drop["to"]
    tracks = {t["name"]: t for t in score.get("tracks") or [] if t["name"] in parts}
    groups: dict = {}
    for track_name, track in tracks.items():
        x = _mono(parts[track_name])
        if np.any(np.abs(x) > 1e-5):                       # a track that is silent here is no part of this drop
            groups.setdefault(_group(track), {})[track_name] = x
    answer = {"drop": name, "from": first, "to": end, "leader": None, "share_db": None, "want_db": WANT_DB, "moves": [],
              "after_db": None, "thin": False, "fault": False, "double": None, "say": ""}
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
    total = sums["lead"]
    drums = dict(groups.get("drums", {}))
    said = []

    # 1. what covers the lead at its strongest band gives way
    centre = max(CENTRES, key=lambda c: _band_power(total, rate, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)))
    band = (centre / 2 ** 0.5, centre * 2 ** 0.5)
    mine = _band_power(total, rate, *band)
    covers = [n for g in ("drums", "chords") for n, x in groups.get(g, {}).items()
              if mine > 0 and _db(_band_power(x, rate, *band), mine) > -COVER_DB]
    now = share
    if covers:
        for depth in CUT_STEPS_DB:
            bell = rbj("bell", centre, BELL_Q, -depth, rate)[None]
            cut = {n: sosfilt(bell, x) if n in covers else x for n, x in drums.items()}
            now = _db(power["lead"], _above(sum(cut.values()), rate))
            if now >= WANT_DB:
                break
        drums = cut
        answer["moves"] += [{"track": n, "bell": {"hz": centre, "db": -depth, "q": BELL_Q}} for n in covers]
        said.append(f"{depth:g} dB out of {', '.join(covers)} at {centre:g} Hz")
    drum_power = _above(sum(drums.values()), rate)
    voice = power.get("voice", 0)
    held_back = "the singer sings here" if voice > power["lead"] * 10 ** (-SINGS_DB / 10) else None
    of_all = _db(power["lead"], float(np.mean(total ** 2)))
    answer["thin"] = of_all < THIN_DB

    second = None                          # the second instrument's audio, once it is in

    def sound() -> np.ndarray:
        return sum(lead.values()) + (second if second is not None else 0)

    def double() -> None:
        nonlocal second, now
        ours, tried = _above(sum(lead.values()), rate), []
        for track in _partners(score, [tracks[n] for n in lead], drop, material)[:TRIED]:
            x = _mono((play_alone or (lambda t: _play_alone(score, t, material, drop)))(track))[:len(total)]
            x = np.pad(x, (0, len(total) - len(x)))
            if (theirs := _above(x, rate)) <= 1e-12:
                continue
            adds = float(np.clip(WANT_DB - now, *DOUBLE_DB))
            level = round(float(np.clip(10 * np.log10(ours * (10 ** (adds / 10) - 1) / theirs), -40, 12)), 1)
            heard = x * 10 ** (level / 20)
            tried.append((_db(_above(sum(lead.values()) + heard, rate), drum_power), track | {"level": level}, heard))
            if tried[-1][0] >= low:
                break
        if not tried:
            said.append("the chooser offers no second instrument")
            return
        before = now
        now, track, second = next((found for found in tried if found[0] >= low), tried[0])
        answer["moves"].append({"add": track})
        answer["double"] = track["sound"]
        kind = "made by computer" if sound_registry.sounds()[track["sound"]].licence == "own synth" else "a recording"
        said.append(f"{track['sound']} ({kind}) plays with the lead, {now - before:+.1f} dB")

    # 2, 3, 4: a thin lead is doubled first; then the level; then the second instrument if still short
    if held_back is None:
        if answer["thin"] and now < low:
            double()
        want = WANT_DB - now
        if now < low and want > 0:
            for n in lead:
                held = _level_now(tracks[n], first) - float(tracks[n].get("level", 0.0))
                up = round(float(np.ceil(min(want, max(RAISE_MOST_DB - held, 0.0)) * 10 - 1e-9) / 10), 1)
                if up > 0:
                    lead[n] = lead[n] * 10 ** (up / 20)
                    answer["moves"].append({"track": n, "level_db": up})
                    said.append(f"{n} {up:+g} dB")
            now = _db(_above(sound(), rate), drum_power)
        if now < low and second is None and "the chooser offers no second instrument" not in said:
            double()
    else:
        now = _db(_above(sound(), rate), drum_power)
    answer["after_db"] = round(now, 1)
    answer["fault"] = now < low - 0.05
    say = f"{name}: the lead stands {share:+.1f} dB over the drums" + (f"; {'; '.join(said)}" if said else "")
    say += f". {'Now' if said else 'It stays at'} {now:+.1f} dB."
    if answer["thin"]:
        say += f" It is thin: {100 * 10 ** (of_all / 10):.0f} % of its power is over 500 Hz."
    if answer["fault"]:
        say += f" Open fault: under {low:g} dB" + (f", and nothing more is raised or added because {held_back}." if held_back else ".")
    return answer | {"say": say}


def for_render(score: dict, rendered, material=None, *, play_alone=None) -> list[dict]:
    """One answer per drop of a finished render."""
    out = []
    for kind, name, a, b in standards.sections(score, rendered):
        if kind != "drop":
            continue
        drop = next(s for s in score["sections"] if s["kind"] == "drop" and (s.get("name") or s["kind"]) == name)
        parts = {n: x[a:b] for n, x in rendered.tracks.items()}
        out.append(lead_level(score, parts, rendered.rate, drop, material, play_alone=play_alone))
    return out


def _limiting(rendered) -> float | None:
    return ((getattr(rendered, "report", None) or {}).get("master") or {}).get("max_limiting_db")


def limiter_allows(before: float | None, after: float | None) -> bool:
    """Whether a change is kept: the limiter takes no more than before, or no more than the cap, whichever is larger."""
    if after is None:
        return True
    return after <= max(before or 0.0, standards.standard("limiting")["high"]) + 1e-6


def settle(score: dict, rendered, material, *, render_it=None, play_alone=None) -> tuple[dict, object, list[dict]]:
    """``(score, render, answers)``: every drop's answer written in, rendered again and kept where the limiter allows it;
    else the score and render that came in, each answer that moved something saying why it was undone (``"kept"``)."""
    answers = for_render(score, rendered, material, play_alone=play_alone)
    new = score
    for answer in answers:
        new = apply(new, answer)
    if new == score:
        return score, rendered, [a | {"kept": False} for a in answers]
    if render_it is None:
        from .render import render as render_it
    again = render_it(new, material)
    before, after = _limiting(rendered), _limiting(again)
    if limiter_allows(before, after):
        return new, again, [a | {"kept": bool(a["moves"])} for a in answers]
    cap = standards.standard("limiting")["high"]
    why = AT_CAP if before is not None and before >= cap else f"the limiter would take {after:.1f} dB, over {cap:g}"
    return score, rendered, [a | {"kept": False, "fault": a["fault"] or bool(a["moves"]),
                                  "say": a["say"] + (f" Undone: {why}." if a["moves"] else "")} for a in answers]


def apply(score: dict, answer: dict) -> dict:
    """A copy of ``score`` with the answer written in, as the engineer writes: bells on the track's strip (a recording's
    strip gets nothing its style forbids; the deeper of two bells stays, so asking twice cuts no more), levels in the one
    move by sections; a track that moves its level in its own way keeps that and gets the step on "level"."""
    out = copy.deepcopy(score)
    span = (answer["from"], answer["to"])
    for move in answer["moves"]:
        if added := move.get("add"):
            if not any(t["name"] == added["name"] for t in out["tracks"]):
                out["tracks"].append(copy.deepcopy(added))
            continue
        name = move["track"]
        track = next(t for t in out["tracks"] if t["name"] == name)
        if bell := move.get("bell"):
            bands = engineer._device(out, name, _role(track), "eq").setdefault("bands", [])
            same = next((b for b in bands if b[0] == bell["hz"]), None)
            if same:
                same[1] = min(same[1], bell["db"])
            elif len(bands) < 8:
                bands.append([bell["hz"], bell["db"], bell["q"]])
        elif not engineer._section_level(out, name, [span], move["level_db"]):
            engineer._level(out, name, move["level_db"])
    return out
