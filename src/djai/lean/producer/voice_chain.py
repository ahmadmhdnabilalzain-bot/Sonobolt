"""The singer's chain (DJAI-699, steps 11 to 18 and 41 to 48): what makes the voice sit on a loud new beat.

A voice comes from ``voice.take`` already cleaned (clicks, rumble, what lies between the phrases, s-sounds, level by phrase,
the sides capped). Here it gets the tone, the two gentle compressors, the second de-esser and the space, all with the
devices of ``devices`` and nothing of its own:

``singer``   the chain of a style in the score's notation: ``strip`` and ``sends`` of the voice track, its ``duck`` by the kick
``sing``     the same applied to a take, echo and room included: for hearing and measuring one voice alone
``throws``   the score's ``echo`` move that throws the last word of a phrase into the echo

The echo is the desk's return (on the beat, ping-pong, down under the singer) and the room its short one. The music giving
way to the voice around the middle is the renderer's (``render_mix.ROOM``), not done again here.

Limits: the tone and the evening were set against one human remix of one song (its voice against the original's, both out
of our splitter); the other styles differ from it by judgement. Nobody has listened.
"""
from __future__ import annotations

import numpy as np

from . import devices, voice
from .devices_base import gain

S_OVER = 1.5                    # dB of the s sounds over the vowels

# [hz, dB, q]: tuned so that a cleaned voice through the chain comes near the remixer's tone (docs/handover/20270101-producer-voice.md)
_BODY = [[170, 2.4, 1.0], [500, -2.4, 1.0]]
_AIR = {"high_shelf_hz": 5200, "high_shelf_db": 5.5, "bands": [[2500, 0.6, 1.0], [11000, 2.0, 0.8], [17000, -3.0, 1.0]]}
# per style: dB more or less air than the yardstick, the echo and room sends, the kick's duck of the voice
STYLES = {"club": {"air": 0.5, "echo": -11.0, "room": -13.0, "duck": 2.0},
          "house": {"air": 0.0, "echo": -10.0, "room": -12.0, "duck": 1.5},
          "afro_house": {"air": -0.5, "echo": -8.0, "room": -9.0, "duck": 1.0},
          "amapiano": {"air": -1.0, "echo": -9.0, "room": -8.0, "duck": 0.0},
          "reggaeton": {"air": 0.5, "echo": -13.0, "room": -14.0, "duck": 0.0},
          # long sung parts with no drums over held low notes (the style's builder asked): more space, no kick to duck to
          "future_rave": {"air": 0.5, "echo": -12.0, "room": -12.0, "duck": 0.0}}


def singer(style: str = "house") -> dict:
    """``{"strip", "sends", "duck"}`` of the voice track in a style (an unknown one gets house): ``strip`` and ``sends`` go
    into the score as they are; ``duck`` is None or lacks only ``"by"``, the name of the kick's track."""
    how = STYLES.get(style, STYLES["house"])
    return {"strip": [{"kind": "eq", "highpass": 90, "bands": _BODY},
                      {"kind": "compressor", "ratio": 2.0, "threshold_db": -9, "attack_ms": 15, "release_ms": 160, "knee_db": 10},
                      {"kind": "compressor", "ratio": 2.0, "threshold_db": -4, "attack_ms": 2, "release_ms": 70},
                      {"kind": "eq", **_AIR, "high_shelf_db": _AIR["high_shelf_db"] + how["air"]},
                      {"kind": "deesser", "hz": 5000, "threshold_db": -9, "range_db": 7}],
            "sends": {"echo": how["echo"], "room": how["room"]},
            "duck": {"depth_db": how["duck"], "beats": 0.5} if how["duck"] else None}


S_MOST_DB, LIFT_HZ = 5.0, 3000          # the s sounds may end this much over the singer's own; a lift from here up raises them


def _lifts(step: dict) -> list:
    """What of an EQ step raises the top: ``(where, index)`` of its bells over ``LIFT_HZ``, and its high shelf."""
    if step.get("kind") != "eq":
        return []
    found = [("bands", i) for i, band in enumerate(step.get("bands") or []) if band[0] >= LIFT_HZ and band[1] > 0]
    if step.get("high_shelf_db", 0) > 0 and step.get("high_shelf_hz", 10000) >= LIFT_HZ:
        found.append(("high_shelf_db", None))
    return found


def _lifts_any(strip: list) -> bool:
    return any(_lifts(step) for step in strip)


def hold_s(strip: list, sung: np.ndarray) -> list:
    """``strip`` with its lifts of the top held to what the s sounds bear: a de-esser after the last of them, and the
    lifts halved (three times at most) until the s sounds of ``sung``, the singer's own takes, end no more than
    ``S_MOST_DB`` over where they were. A strip that lifts nothing comes back as it is."""
    lifted = [k for k, step in enumerate(strip) if _lifts(step)]
    if not lifted:
        return strip
    out = [{**step, **({"bands": [list(b) for b in step["bands"]]} if "bands" in step else {})} for step in strip]
    if not any(step["kind"] == "deesser" for step in out[lifted[-1] + 1:]):
        out.insert(lifted[-1] + 1, {"kind": "deesser", "hz": 5000, "threshold_db": -9, "range_db": 7})
    was = voice.sibilance(sung)
    for _ in range(3):
        now = voice.sibilance(devices.run(devices.chain_of(out), sung))
        if was is None or now is None or now - was <= S_MOST_DB:
            break
        for step in out:
            for where, i in _lifts(step):
                if i is None:
                    step[where] = round(step[where] / 2, 1)
                else:
                    step[where][i][1] = round(step[where][i][1] / 2, 1)
    return out


def _usual(track: dict, score: dict) -> list:
    """The strip the renderer gives a singer's track that writes none (the style's finish, else the role's usual chain),
    in the score's notation."""
    from types import SimpleNamespace

    from . import render                                   # deferred: the renderer is not needed to sing one take

    job = SimpleNamespace(role=track.get("role") or "voice", part=track["part"], clock=SimpleNamespace(bpm=score["bpm"]))
    return [{"kind": kind, **settings} for kind, settings in render._channel(track, job, score.get("style"), {})]


def tame_s(strip: list, takes: list) -> list:
    """``strip`` with a de-esser more (two at most) for as long as the s sounds of one of ``takes`` still stand over what
    releases hold against the vowels (``S_OVER``), however sharp the record itself is. Before the room."""
    for _ in range(2):
        got = [devices.run(devices.chain_of(strip), x) for x in takes]
        whole = voice._blocks(np.concatenate(got).mean(axis=1), voice._s(0.01))
        loud = float(np.percentile(whole[whole > 1e-5], 95)) if (whole > 1e-5).any() else 1.0
        over = [v for y in got if (v := voice.sibilance(y, loud)) is not None]
        if not over or max(over) <= S_OVER:
            break
        room = next((k for k, step in enumerate(strip) if step["kind"] == "reverb"), len(strip))
        strip = strip[:room] + [{"kind": "deesser", "hz": 5000, "threshold_db": -9, "range_db": 7}] + strip[room:]
    return strip


RAISED_MOST_DB = 3.5            # dB a line's s sounds may rise over the record's through the strip: the sends and the
EASE = {"kind": "deesser", "hz": 5000, "threshold_db": -14, "range_db": 3}          # master add up to 4 more (measured)


def ease_s(strip: list, song, part: str, places: list, takes: list) -> list:
    """``strip`` with one gentle de-esser before its compressor where it raises the s sounds of a sung line more than
    ``RAISED_MOST_DB`` over what the record itself holds there. ``takes``: the singer's, at the song's tempo, of
    ``places``."""
    record = voice.read_part(song, part, 0, len(song.audio["mix"]))
    got = [devices.run(devices.chain_of(strip), x) for x in takes]

    def loud(x):
        level = voice._blocks(x.mean(axis=1), voice._s(0.01))
        return float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0

    now_loud, was_loud = loud(np.concatenate(got)), loud(record)
    for (a, b), y in zip(places, got):
        lo, hi = int(round(song.at(a))), int(round(song.at(b)))
        for s, e in voice._kept(song, part)[1]:
            s, e = max(s, lo), min(e, hi)
            if e - s < voice._s(0.3):
                continue
            was, now = voice.sibilance(record[s:e], was_loud), voice.sibilance(y[s - lo:e - lo], now_loud)
            if was is not None and now is not None and now - was > RAISED_MOST_DB:
                at = next((k for k, step in enumerate(strip) if step["kind"] in ("compressor", "reverb")), len(strip))
                return strip[:at] + [dict(EASE)] + strip[at:]
    return strip


def held_s(score: dict, material) -> tuple[dict, list[str]]:
    """The score with every singer's track held by ``hold_s`` and ``tame_s`` (read on each of its takes), and what was
    changed, in words. A track with no strip of its own is read through the chain the renderer gives it, and gets one
    written only where something is held."""
    song, out, notes = getattr(material, "song", None), {**score, "tracks": list(score["tracks"])}, []
    for k, track in enumerate(out["tracks"]):
        places = list(dict.fromkeys(tuple(p["take"]) for p in track.get("play") or [] if "take" in p))
        if song is None or track.get("part") not in voice.VOICES or not places:
            continue
        written = "strip" in track
        strip = track["strip"] if written else _usual(track, score)
        takes = [voice.take(song, track["part"], a, b, song.bpm) for a, b in places]
        held, said = strip, []
        if _lifts_any(strip):
            sung = np.concatenate(takes)
            was, now = voice.sibilance(sung), voice.sibilance(devices.run(devices.chain_of(strip), sung))
            if written or (was is not None and now is not None and now - was > S_MOST_DB):
                held = hold_s(strip, sung)
            if held != strip:
                said.append(f"its lift of the top is held so that the s sounds stay within +{S_MOST_DB:g} dB of the singer's own")
        tamed = tame_s(held, takes)
        if tamed != held:
            said.append("its s sounds stood over what releases hold, on this record: a de-esser more")
        if hasattr(song, "at"):
            eased = ease_s(tamed, song, track["part"], places, takes)
            if eased != tamed:
                said.append(f"its chain raised a line's s sounds over the record's by more than {RAISED_MOST_DB:g} dB: eased")
            tamed = eased
        if tamed != strip:
            out["tracks"][k] = {**track, "strip": tamed}
            notes += [f"{track['name']}: {one}" for one in said]
    return out, notes


def dry(x: np.ndarray, style: str = "house") -> np.ndarray:
    """A take through the style's chain alone, without echo or room."""
    return devices.run(devices.chain_of(singer(style)["strip"]), x)


def sing(x: np.ndarray, bpm: float, style: str = "house") -> np.ndarray:
    """A take through the style's chain with its echo and room, as long as the take. No duck: there is no kick here."""
    how = singer(style)
    y = devices.run(devices.chain_of(how["strip"]), x)
    out = y.copy()
    for name, level in how["sends"].items():
        back = devices.returns(name, bpm)
        out += devices.run(back, y * np.float32(gain(level)))[:len(y)]
    return out


def throws(x: np.ndarray, bpm: float, at: float, style: str = "house", up_db: float = 10.0, rest: float = 1.0) -> list:
    """The ``echo`` move of a voice track whose take ``x`` starts at remix bar ``at``: the send goes ``up_db`` over the
    style's for the last word of every phrase that has ``rest`` beats of quiet after it (the move stands for the send, so
    its level between the throws is the style's). [] when no phrase has that room."""
    base = singer(style)["sends"]["echo"]
    beat = 60.0 * voice.RATE / bpm
    sung, onsets = voice.phrases(x), voice.syllables(x)
    points = []
    for k, (a, b) in enumerate(sung):
        after = sung[k + 1][0] if k + 1 < len(sung) else len(x)
        if after - b < rest * beat:
            continue
        inside = onsets[(onsets > max(a, b - beat)) & (onsets < b - 0.1 * beat)]
        start = int(inside[-1]) if len(inside) else max(a, int(b - beat / 2))
        first, last = at + start / beat / 4, at + min(b + 0.25 * beat, after) / beat / 4
        points += [[round(float(first), 3), base, "hold"], [round(float(first) + 1 / 64, 3), base + up_db],
                   [round(float(last), 3), base + up_db], [round(float(last) + 1 / 64, 3), base]]
    return [[max(1.0, at), base], *points] if points else []
