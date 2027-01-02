"""The mix and master engineer's loop (DJAI-683): render, measure against the standards, name the trouble, make the moves
in the score, render again. At most four rounds; a round that does not get better is taken back, and the moving ends. The
limiter's cap is a rule, not a weight: if it is still over, the last round asks the master for less loudness.

Every move is written in the score and in the mix notes. What the score cannot set (clip depth, the master's tone, the
reverb returns) is not moved; it stays a fault in the report, for the part that owns it.

    python -m djai.lean.producer.engineer SONGFOLDER SCORE.json OUTFOLDER
"""
from __future__ import annotations

import copy
import functools
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from . import devices_master, devices_presets, passage, recorded, render_loud, standards, style_rules, styles, voice_chain, voice_out
from .lead_cures import lead_cures  # noqa: F401  (the agent's loop calls it as engineer.lead_cures)
from .take_away import take_away  # noqa: F401  (the agent's loop calls it as engineer.take_away)
from . import score as sc
from .render import render
from .render_mix import BUSES

ROUNDS = 4
MEND_ROUNDS = 6
BUS_CLIP_DB = -2.0                   # the bus that holds the peaks: its own peaks clipped this far, before the master
HOLDS = 0.6                          # a track holding this much of a faulty third is moved by its level, not by a bell
BETTER = 0.05               # a round must take this much weight off to be kept: a tenth of a dB of loudness counts
SHARE = 0.05                 # a track holding this much of a third is moved with it
CLIP_FIRST = -2.0                    # a part's own peaks clipped this far under them, once, when the limiter is over its cap
IDLE_DB = 1.5                        # the limiter taking less than this is not what flattens a mix
USUAL_BUS = {"drums": ("drums", "drums.parallel"), "music": ("music",), "voice": ("voice",)}
ROOM_DB = 1.5                        # peak over average to spare before a bus is clipped for loudness
BUILD_MOST_DB = 1.5                  # the most a build is lowered for the step into its drop
GIVEN_BACK_MOST_DB = 6.0
ATTACK_ROOM_DB = 1.0
HAIR_DB = 0.3                        # a floor missed by no more than this is given back at the master
SUSTAINED, DUCK_HITS_DB = ("chords", "texture", "lead", "song"), 3.0
LEAD_LOST_DB = 1.0                   # more than this lost against the drums in a pass is given back
UNCOVER_DB, UNCOVER_THIRDS, COVERS_DB = 3.0, 3, 10.0     # the cut, in the tune's strongest thirds, of what is within 10 dB of it
SIDE_STEP_DB, SIDE_MOST_DB, SIDE_Q = 6.0, -24.0, 4.32     # a third octave's sides: a step, the most, its width as a bell
FLOOR_SPARE_DB, FLOOR_MOST_DB = 0.2, 2.0      # the master down for a floor: what is missing and this, this at most
FLOOR_CLIP_DB = 3.0                          # or the drum bus clipped this much less, which is where the peaks go
SUSTAIN_UP_DB, SUSTAIN_DUCK_DB = 1.5, 5.0    # what sustains, up where too little stands between the kicks, ducked this deep
CLEAR_LEAST = 0.50                     # a singer brought down from far over the drums stays at least this clear (the lead)
THIN_OVER_HZ, THIN_SHARE, THIN_MOST_DB = 900, 0.2, 3.0    # what a thin third may be lifted from, who may, how far
VOICE_MARK, ROOM_SHARE, ROOM_DB_SUNG = "engineer voice", 0.25, 3.0   # what covers the singer in a drop, and how far it gives way
GAIN_LEAST, CLEAR_GAIN = 0.3, 0.01       # two kept rounds in a row under this much stop the loop; a room-making step must gain this
VERSE_UP_MOST_DB = 3.0                  # the most a verse's own parts come up in one step
CAP_TRIES = 2                           # the most renders to bring the limiter under its cap
HELD_GAIN = 0.3                        # a held limiter's buses are kept clipped only where this much louder
DRUMS_DOWN_MOST_DB = 2.0               # the most the claps, hats and percussion give way to a lead that ends short
VOICE_MOST_DB = 6.0                    # the most the singer comes up in one step where he leads under the drums
VOICE_PASSES = 2                       # a level move eases in, so one step can fall short of the near edge: one more
LOW_ROOM_HZ, LOW_ROOM_DB, LOW_CUT_MOST_DB = 110.0, 4.0, 3.0   # the bass under the kick; the most off one low part
BASS_REST_HZ, BASS_OUT_HZ = 10.0, 180.0     # the high-pass move: at rest, and over the bar before a drop
SOFTEN_STEP_DB, SOFTEN_MOST_DB = 3.0, 6.0    # a spiky drum track's peaks, a step a round; more than this is another sound's job
SOFTEN_ATTACK_LOST_DB = 1.0          # its own hits may lose this much attack, no more
CLIP_STEP_UP_DB = 1.5                # and goes this much deeper a round while a quiet drop has room
CLIP_STEP_DB = 1.0                   # the master's clipper backs off this much a round when the peaks suffer
LIMITER_PER_DB = 2.0        # what a dB of asked loudness costs the limiter, about: its peak figure moves more than the ask
MARK = "engineer"


# ------------------------------------------------------------------------------------------------ changing a score
def _track(score: dict, name: str) -> dict:
    return next(t for t in score["tracks"] if t["name"] == name)


def _device(score: dict, name: str, role: str, kind: str) -> dict:
    """The engineer's device of ``kind`` at the end of the track's strip; the usual chain is written out first, so that
    nothing else of the sound changes."""
    track = _track(score, name)
    take = recorded.is_take(track, role)
    if "strip" not in track:
        chain = recorded.usual_chain(score, track, role)
        track["strip"] = recorded.clean(score, chain) if take else chain
    if take and kind not in recorded.allowed(score)[0]:
        return {"kind": kind}                   # a recording takes no such device: what is set on this goes nowhere
    for step in track["strip"]:
        if step.get("why") == MARK and step["kind"] == kind:
            return step
    track["strip"].append({"kind": kind, "why": MARK})
    return track["strip"][-1]


def _bell(score: dict, name: str, role: str, hz: float, db: float) -> None:
    eq = _device(score, name, role, "eq")
    bands = eq.setdefault("bands", [])
    for band in bands:
        if band[0] == hz:
            band[1] = round(max(min(band[1] + db, 9.0), -9.0), 1)
            return
    if len(bands) < 8:
        bands.append([hz, round(db, 1), 0.7])              # wide: a narrow bell mends a third and spoils its neighbours


def _level(score: dict, name: str, db: float) -> None:
    track = _track(score, name)
    low, high = sc.TRACK_LEVEL
    if (now := float(track.get("level", 0))) > low:                 # a part at the floor is silent and is never moved
        track["level"] = round(max(min(now + db, high), low), 1)


def _top(p: dict, key: str, roles: dict, among=None, n: int = 1) -> list[str]:
    """The ``n`` tracks of a passage with the most of ``key``."""
    names = [t for t in p["tracks"] if among is None or roles[t] in among]
    return [t for t in sorted(names, key=lambda t: -p["tracks"][t][key])[:n] if p["tracks"][t][key] > 0]


# ------------------------------------------------------------------------------------------------ the moves
def _lufs(score: dict) -> float:
    """The loudness the score's master asks for."""
    style = score.get("style")
    return float((score.get("master") or {}).get("lufs", styles.style(style, score.get("variant")).lufs if style else -9.0))


def _master_move(score: dict, faults: list, got: dict) -> tuple | None:
    """The one loudness figure the score can set, from loudness, limiting, peak over average and true peak together."""
    if not faults:
        return None
    now = _lufs(score)
    worst: dict = {}                     # per standard: how far over (+) and under (-) its range
    for f in faults:
        worst[f["id"], f["off"] > 0] = max(worst.get((f["id"], f["off"] > 0), 0.0), abs(f["off"]))
    limiting = got["master"].get("max_limiting_db") or 0.0
    if limiting <= IDLE_DB:              # an idle limiter squashes nothing: asking for less loudness would change nothing
        worst.pop(("peak_over_average", False), None)
    down = max(worst.get(("limiting", True), -0.5) + 0.5, worst.get(("peak_over_average", False), 0.0) * 0.8,
               worst.get(("loudness", True), 0.0), 0.5 if ("true_peak", True) in worst else 0.0)
    if down:
        step = -min(down + 0.2, 2.5)
    else:
        quiet = worst.get(("loudness", False), 0.0) if not _at_a_floor(got) else 0.0
        # a dB more loudness costs the limiter more than a dB: the other moves of a round raise peaks too
        step = min(quiet + 0.2, (standards.standard("limiting")["high"] - 0.3 - limiting) / 1.5, 1.5) if quiet else 0.0
        if step < 0.3 or got["master"].get("reached") is False:
            return None                  # louder would only be limited harder, or the master is already holding it back
    new = round(max(min(now + step, standards.standard("loudness")["aim"]), -14.0), 1)       # never asked past the aim
    if new == now or step > 0 and new < now:
        return None

    def change(s):
        s.setdefault("master", {})["lufs"] = new

    why = "the limiter was at work too hard or the drop too loud" if step < 0 else "the drop was under its loudness"
    return ("master", max(f["severity"] for f in faults), f"master lufs {now:g} -> {new:g}: {why}", change)


def _at_a_floor(got: dict, room: float = 0.5) -> list[str]:
    """The floors the drops stand at (within ``room``), in words: loudness goes no further there."""
    drops = [p for p in got.get("passages") or [] if p["kind"] == "drop"]
    out = []
    peaks = min((p["mix"]["peak_over_average_db"] for p in drops if "peak_over_average_db" in p.get("mix", {})), default=None)
    hits = min((p["attack"] for p in drops if p.get("attack") is not None), default=None)
    for value, name, words in ((peaks, "peak_over_average", "peak over average"), (hits, "attack", "the hits' attack")):
        floor = standards.standard(name)["low"]
        if value is not None and value < floor + room:
            out.append(f"the floor of {words} ({value:g} dB, {floor:g} at least)")
    return out


def stopped_by(got: dict) -> str:
    """Why the loudest drop stands where it does, in words."""
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    aim, loudest = standards.standard("loudness")["aim"], max(p["lufs"] for p in drops)
    if loudest >= aim - standards.REMARK_SLACK:
        return f"the aim of {aim:g} LUFS is reached"
    if floors := _at_a_floor(got):
        return " and ".join(floors)
    master = got["master"]
    if master.get("reached") is False and master.get("said"):
        return f"the master: {master['said']}"
    if (master.get("max_limiting_db") or 0.0) >= standards.standard("limiting")["high"] - 0.3:
        return "the limiter at its cap"
    return "no floor: no move a score can make brought it closer in the rounds there are"


def propose(score: dict, faults: list, got: dict) -> list[tuple]:
    """(key, weight, note, change) for the faults the score can answer, the heaviest first, one for a kind of fault."""
    roles, out = got["roles"], {}
    passages = {p["name"]: p for p in got["passages"]}
    faults = [f for f in faults if f["severity"] > 0]                   # a remark close to its mark is not chased

    def add(key, f, note, change):
        if key not in out:
            out[key] = (key, f["severity"], note, change)

    if move := _master_move(score, [f for f in faults if f["id"] in ("loudness", "limiting", "peak_over_average", "true_peak")], got):
        out["master"] = move
    for f in faults:
        p, kind = passages.get(f["where"]), f["id"]
        if kind == "tone" or kind == "low_mid":
            region = f["region"] if kind == "tone" else "126 to 317 Hz"
            hz = f["hz"] if kind == "tone" else 200
            # twice the excess on a cut: a lighter part is clipped and limited less, which gives part of the cut back
            if f["off"] <= 0:              # what is over is cut first; a thin third of the presence is lifted a little
                _thin_move(score, f, p, roles, got, add)
                continue
            db = -min(2 * f["off"] + 0.5, 4.0)
            among = ("kick", "bass") if region == "50 to 100 Hz" and db > 0 else None
            # every track that holds a real share of the faulty third: the bell then moves the sum by about its own gain,
            # which a bell on one track among many does not
            third = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - hz))
            power = {n: 10 ** (p["tracks"][n]["thirds"][third] / 10) for n in p["tracks"] if among is None or roles[n] in among}
            names = sorted((n for n in power if power[n] >= SHARE * sum(power.values())), key=lambda n: -power[n])
            if region == "50 to 100 Hz":
                low = [n for n in names if roles[n] in ("kick", "bass")] or names
                # whose is it, the kick's note or the bass: said, and the one that holds it moves alone
                share = {r: sum(v for n, v in power.items() if roles[n] == r) / max(sum(power.values()), 1e-20) for r in ("kick", "bass")}
                if (holder := max(share, key=share.get)) and share[holder] >= HOLDS:
                    low = [n for n in low if roles[n] == holder] or low
                whose = f"at {hz} Hz: kick {share['kick']:.0%}, bass {share['bass']:.0%}".replace("%", " %")
                if db < 0 and _low_room(score, f, low, roles, got, add):
                    continue                     # kick and bass give way to each other in time before either is cut
                # the part that holds most; one already refused (its cut cost something) leaves the next one
                one = next((n for n in sorted(low, key=lambda n: -power[n]) if ("tone", region, n) not in got.get("refused", ())), None)
                step = round(max(min(db, 3.0), -3.0) * 0.85, 1)      # a level moves the whole part: a little less than a bell
                if one and step < 0:
                    taken = got.get("start_levels", {}).get(one, 0.0) - float(_track(score, one).get("level", 0.0))
                    step = round(max(step, min(taken - LOW_CUT_MOST_DB, 0.0)), 1)
                if one and step:

                    def levels(s, n=one, d=step):
                        _level(s, n, d)

                    add(("tone", region, one), f, f"{one}: {step:+.1f} dB (the low end of the balance was {f['off']:+g} dB "
                        f"outside in {f['where']}; {whose}; one part, {LOW_CUT_MOST_DB:g} dB off it at most)", levels)
            elif names and power[names[0]] >= HOLDS * sum(power.values()):
                _drop_level(score, ("tone", region), names[:1], max(min(db, 3.0), -3.0), passages, f,
                            f"{names[0]}: {max(min(db, 3.0), -3.0):+.1f} dB in the drops (it holds most of {hz} Hz, which was "
                            f"{f['off']:+g} dB outside in {f['where']})", add)
            elif names:
                def bells(s, names=names[:1], h=hz, d=db):                   # one cut, on the part that holds most of it
                    for n in names:
                        _bell(s, n, roles[n], h, d)

                add(("tone", region), f, f"{names[0]}: {db:+.1f} dB at {hz} Hz (it holds the most of it; {region} was "
                    f"{f['off']:+g} dB outside in {f['where']})", bells)
        elif kind == "between_kicks" and p:
            _sustain_move(score, f, p, roles, add)
        elif kind == "sub":
            for name in _top(p, "sub", roles, n=2):
                add(("sub", name), f, f"{name}: high-pass 40 Hz (too much under 45 Hz in {f['where']})",
                    lambda s, n=name: _device(s, n, roles[n], "eq").update(highpass=40.0, highpass_slope=24))
        elif kind == "slope" and f["off"] > 0:
            db = -2.0
            for name in _top(p, "air", roles, n=2):
                add(("slope", name), f, f"{name}: high shelf {db:+g} dB (tone slope was {f['value']:g} dB/oct in {f['where']})",
                    lambda s, n=name, d=db: _device(s, n, roles[n], "eq").update(high_shelf_hz=5000.0, high_shelf_db=d))
        elif kind == "low_side":
            for name in _top(p, "low side", roles):
                add(("mono", name), f, f"{name}: mono under 120 Hz (low end was wide in {f['where']})",
                    lambda s, n=name: _device(s, n, roles[n], "width").update(mono_below=120.0))
        elif kind in ("correlation", "mono_loss"):
            for name in _top(p, "side", roles):
                add(("width", name), f, f"{name}: width 0.7 (the sides cancel in mono in {f['where']})",
                    lambda s, n=name: _device(s, n, roles[n], "width").update(width=0.7))
        elif kind == "clip":
            deepest = standards.standard("clip")["high"]
            add("clip", f, f"master clip_db held at {deepest:g} (it had gone to {f['value']:g}: the hits get blunt)",
                lambda s, d=deepest: s.setdefault("master", {}).update(clip_db=d))
        elif kind == "lead_over_drums" and f["off"] > 0:
            continue                      # far over the drums is only a remark: nothing is moved for it
        elif kind in ("lead_over_drums", "leader_loudest") and p:
            who = f["leader"]
            if who == "lead" and (kind == "lead_over_drums" or f["rival"] == "drums"):
                continue                  # a tune under the drums is ``lead_level``'s, after the peaks (see ``improve``)
            names = [n for n in p["tracks"] if roles[n] == who]
            if kind == "leader_loudest" and f["rival"] == "voice" and who == "lead":
                names, db = [n for n in p["tracks"] if roles[n] == "voice"], -min(-f["off"] + 0.5, 4.0)
                what = f"voice {db:+.1f} dB in the drops (it stood over the tune that leads)"
            elif kind == "leader_loudest" and f["rival"] == "bass":
                continue                  # the bass wants harmonics there, not level: the bass tool's
            elif kind == "leader_loudest" and f["rival"] == "rest" and f["off"] < -2.0:
                names = [n for n in p["tracks"] if roles[n] in ("chords", "texture", "song", "fx")]
                db = -min(-f["off"] * 0.5, 3.0)
                what = f"{', '.join(names)}: {db:+.1f} dB in the drops (they stood over what leads them)"
            else:
                db = min(abs(f["off"]) + 0.5, 4.0) * (1 if f["off"] < 0 else -1)
                if kind == "lead_over_drums" and f["off"] < 0 and f.get("top") is not None:
                    # to the near edge and no further, and no bar of it past the far one
                    high = standards.standard("lead_over_drums")["high"]
                    db = min(-f["off"] + 0.3, high - f["top"])
                    if db < 0.1:
                        continue
                what = f"{', '.join(names)}: {db:+.1f} dB in the drops ({'the singer' if who == 'voice' else 'the tune'} leads them)"
            _drop_level(score, "leader" if db > 0 or kind == "lead_over_drums" else "under", names, db, passages, f, what, add)
        elif kind == "kick_over_bass":
            db = min(abs(f["off"]) + 0.5, 3.0) * (1 if f["off"] > 0 else -1)
            names = [n for n, r in roles.items() if r == "bass"]

            def low_end(s, names=names, d=db):
                for n in names:
                    _level(s, n, d)

            add("low end", f, f"bass {db:+.1f} dB (drums stood {f['value']:g} dB against the bass in 40 to 126 Hz)", low_end)
        elif kind in ("voice_over_music", "voice_masked") and passages:
            names = [n for n, r in roles.items() if r == "voice"]
            db = min(abs(f["off"]) + 0.5, 2.0)

            def up(s, names=names, d=db):
                for n in names:
                    _level(s, n, d)

            add("voice", f, f"voice {db:+.1f} dB (the singer was under the music)", up)
            worst = p or max(passages.values(), key=lambda q: standards._group(q, roles, "voice", "voice band"))
            for name in _top(worst, "voice band", roles, standards.GROUPS["other"]):
                add(("room", name), f, f"{name}: -2 dB at 2500 Hz (room for the singer)",
                    lambda s, n=name: _bell(s, n, roles[n], 2500, -2.0))
    _duck_hits_move(score, faults, got, add)
    _mono_move(score, faults, got, add)
    _density_move(score, faults, got, add)
    _soften_move(score, faults, got, add)
    _bass_out_move(score, faults, got, add)
    _later_drop_move(score, faults, passages, roles, add)
    _bus_move(score, faults, got, add)
    _clipper_move(faults, got, out, add)
    # squashed peaks or hits and a clipper at work: it backs off, and the loudness gives way
    clipped = float(got["master"].get("clip_db") or 0.0)
    hurt = [f for f in faults if f["id"] in ("peak_over_average", "attack") and f["off"] < 0]
    if hurt and clipped > 0 and "clip" not in out:
        less = round(max(clipped - CLIP_STEP_DB, 0.0), 1)
        add("clip", hurt[0], f"master clip_db {clipped:g} -> {less:g}: the peaks or the hits were squashed, loudness gives way",
            lambda s, d=less: s.setdefault("master", {}).update(clip_db=d))
    for over in (True, False):
        _verse_move(score, [f for f in faults if f["id"] == "verse_under_drop" and (f["off"] > 0) is over], passages, roles, add)
    return sorted(out.values(), key=lambda m: -m[1])


def _style_bus(score: dict, bus: str) -> list | None:
    """The strip the score's style puts on this bus in place of the desk's own, as its table says."""
    style = score.get("style")
    return styles.style(style, score.get("variant")).buses.get(bus) if style else None


def _clipped_already(score: dict, bus: str, members: set) -> bool:
    """Whether a clipper already stands on the way of these tracks: on their bus (the score's, the style's table or the
    desk's own) or on a strip. Clip depth has one owner and no stage takes over 2 dB: the engineer adds none beyond it."""
    theirs = [b.get("strip") or [] for b in (score.get("buses") or {}).values() if set(b["tracks"]) & members]
    usual = _style_bus(score, bus) or [_said(kind, settings) for preset in USUAL_BUS.get(bus, ())
                                       for kind, settings in devices_presets.bus_for(preset)]
    strips = [t.get("strip") or [] for t in score["tracks"] if t["name"] in members]
    return any(d["kind"] == "clip" for chain in [*theirs, usual, *strips] for d in chain)


def _density_move(score: dict, faults: list, got: dict, add) -> None:
    """When the limiter is over its cap: clip the two highest peaks a little, so that it needs to take less."""
    # never for loudness: clipping the hits for it costs their attack, and loudness gives way (measured by the devices part)
    tight = [f for f in faults if f["id"] == "limiting" and f["off"] > 0]
    done = {t["name"] for t in score["tracks"] for d in t.get("strip") or [] if d.get("why") == MARK and d["kind"] == "clip"}
    loud = [n for n, r in got["roles"].items() if r in (*standards.GROUPS["drums"], "bass") and n in got["peaks"]
            and "part" not in _track(score, n) and not _clipped_already(score, BUSES.get(r), {n})]
    names = sorted((n for n in loud if n not in done), key=lambda n: -got["peaks"][n])[:2]
    if not tight or not names:
        return

    def change(s, names=tuple(names)):
        for n in names:
            _device(s, n, got["roles"][n], "clip").update(relative=True, ceiling_db=CLIP_FIRST, knee_db=2.0)

    add("density", tight[0], f"{' and '.join(names)}: peaks clipped {-CLIP_FIRST:g} dB (the limiter was over its cap)", change)


def _duck_hits_move(score: dict, faults: list, got: dict, add) -> None:
    """Hits that are tight are won at the source: what sustains gives way at 2 to 5 kHz while the kick hits, not the limiter."""
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    attacks = [p["attack"] for p in drops if p.get("attack") is not None]
    kick = next((n for n, r in got["roles"].items() if r == "kick"), None)
    if not faults or not attacks or not kick or min(attacks) >= standards.standard("attack")["low"] + ATTACK_ROOM_DB:
        return
    sounding = {n for p in drops for n, t in p["tracks"].items() if t.get("voice band", 0) > 0 and got["roles"][n] in SUSTAINED}
    names = sorted(n for n in sounding if not any(d.get("why") == MARK and d["kind"] == "dynamic_eq"
                                                  for d in _track(score, n).get("strip") or []))
    if not names:
        return

    def change(s, names=tuple(names), key=kick):
        for n in names:
            _device(s, n, got["roles"][n], "dynamic_eq").update(shape="band", hz=2000.0, top_hz=5000.0, range_db=DUCK_HITS_DB,
                                                                ratio=6.0, threshold_db=-18.0, attack_ms=1.0, release_ms=80.0, key=key)

    add("duck hits", max(faults, key=lambda f: f["severity"]), f"{', '.join(names)}: 2 to 5 kHz give way {DUCK_HITS_DB:g} dB while "
        f"{kick} hits (the attack stands {min(attacks):g} dB)", change)


def _bars_of(play: dict) -> tuple | None:
    """The bars a take or a from-to play covers; None where that cannot be told."""
    if "take" in play and play.get("stretch", 1) == 1 and "at" in play:
        return play["at"], play["at"] + play["take"][1] - play["take"][0]
    if "from" in play and "to" in play:
        return play["from"], play["to"]
    return None


def _splits(track: dict, span: tuple) -> bool:
    """Whether the track's plays inside ``span`` can go apart from the rest with none cut: each lies wholly in or out."""
    found = [_bars_of(p) for p in track.get("play") or []]
    inside = [b for b in found if b and b[0] >= span[0] - 1e-9 and b[1] <= span[1] + 1e-9]
    outside = [b for b in found if b and (b[1] <= span[0] + 1e-9 or b[0] >= span[1] - 1e-9)]
    return None not in found and bool(inside) and len(inside) + len(outside) == len(found)


def _apart(score: dict, name: str, twin: str, span: tuple) -> str:
    """The name of the track that holds ``name``'s plays of that section alone, made from it where it is not there yet; the
    track itself where all it plays lies there."""
    if any(t["name"] == twin for t in score["tracks"]):
        return twin
    track = _track(score, name)
    within = [p for p in track["play"] if _bars_of(p)[0] >= span[0] - 1e-9 and _bars_of(p)[1] <= span[1] + 1e-9]
    if len(within) == len(track["play"]):
        return name
    score["tracks"].insert(score["tracks"].index(track) + 1, copy.deepcopy(track) | {"name": twin, "play": copy.deepcopy(within)})
    track["play"] = [p for p in track["play"] if p not in within]
    return twin


def _mono_move(score: dict, faults: list, got: dict, add) -> None:
    """A third octave that loses more than 1 dB in mono: one track is narrowed in that third alone and in the section that
    fails, a step deeper every round while it still loses: the singer where he holds most of its side, else the instrument
    that puts most into it. A loss no track holds (returns, buses) is left to be said."""
    passages = {p["name"]: p for p in got["passages"]}
    for f in faults:
        if f["id"] != "third_mono_loss":
            continue
        tracks = passages[f["where"]]["tracks"]
        for centre, lost in f["lost"]:
            k = passage.CENTRES.index(centre)
            every = {n: t["side thirds"][k] for n, t in tracks.items() if t["side thirds"][k] > 0}
            side = {n: v for n, v in every.items() if got["roles"][n] != "voice"}
            singer = max((n for n in every if n not in side), key=every.get, default=None)
            order = sorted(side, key=side.get, reverse=True)
            if singer and sum(v for n, v in every.items() if n not in side) >= HOLDS * sum(every.values()):
                order, side = [singer, *order], side | {singer: every[singer]}
            for name in order:
                if side[name] < SHARE * sum(every.values()):
                    break
                hz = float(round(centre))
                twin = f"{name} in {f['where']}"
                held = next((t for t in score["tracks"] if t["name"] == twin), None) or _track(score, name)
                depth = next((b[1] for d in held.get("strip") or [] if d.get("why") == MARK and d["kind"] == "midside"
                              for b in d.get("side_bands", []) if b[0] == hz), 0.0)
                if depth <= SIDE_MOST_DB:
                    continue

                # what the narrowing takes from this third of the track is given back to its middle
                total = 10 ** (tracks[name]["thirds"][k] / 10)
                wide = min(side[name] / max(total, 1e-20), 0.99)                     # the share of it that is side
                give = 10 * np.log10((1 - wide * 10 ** (-SIDE_STEP_DB / 10)) / (1 - wide))

                span = next(((x["from"], x["to"]) for x in score.get("sections") or [] if (x.get("name") or x["kind"]) == f["where"]), None)
                here = held["name"] == twin or (span and _splits(_track(score, name), span))

                def change(s, n=name, h=hz, db=max(depth - SIDE_STEP_DB, SIDE_MOST_DB), give=give, span=span, twin=twin, here=here):
                    role = got["roles"][n]
                    if here:
                        n = _apart(s, n, twin, span)
                    step = _device(s, n, role, "midside")
                    step["side_bands"] = [*(b for b in step.get("side_bands", []) if b[0] != h), [h, db, SIDE_Q]]
                    had = next((b[1] for b in step.get("mid_bands", []) if b[0] == h), 0.0)
                    step["mid_bands"] = [*(b for b in step.get("mid_bands", []) if b[0] != h),
                                         [h, round(float(min(had + give, GIVEN_BACK_MOST_DB)), 1), SIDE_Q]]

                add(("mono third", name, round(centre)), f, f"{name}: its sides {max(depth - SIDE_STEP_DB, SIDE_MOST_DB):+g} dB at "
                    f"{round(centre)} Hz alone, {'in that section' if here else 'all through: a play runs over its border'} "
                    f"({f['where']} lost {-lost:g} dB there in mono)", change)
                break


def uncover(score: dict, faults: list, got: dict) -> list[tuple]:
    """First where a tune lies under the drums: what covers it is cut in the tune's own third octaves, 3 dB and no more
    (pads, the song's parts, the drums' middle; never the kick, the bass or the singer). Moves as ``propose`` gives them."""
    passages = {p["name"]: p for p in got["passages"]}
    out = []
    for f in faults:
        if not (f["id"] == "lead_over_drums" and f.get("leader") == "lead" and f["off"] < 0 and f["where"] in passages):
            continue
        tracks, roles = passages[f["where"]]["tracks"], got["roles"]
        tune = {k: sum(10 ** (t["thirds"][k] / 10) for n, t in tracks.items() if roles[n] == "lead")
                for k, c in enumerate(passage.CENTRES) if 990 <= c <= 4100}
        cuts = []
        for k in sorted(tune, key=tune.get, reverse=True)[:UNCOVER_THIRDS]:
            if tune[k] <= 1e-15 or tune[k] < SHARE * sum(tune.values()):
                continue
            for name, t in tracks.items():
                if roles[name] in ("lead", "voice", "bass", "kick") or 10 * np.log10(10 ** (t["thirds"][k] / 10) / tune[k]) < -COVERS_DB:
                    continue
                strip = _track(score, name).get("strip") or []
                if not any(b[0] == float(round(passage.CENTRES[k])) for d in strip if d.get("why") == MARK and d["kind"] == "eq"
                           for b in d.get("bands", [])):
                    cuts.append((name, float(round(passage.CENTRES[k]))))
        if not cuts:
            continue

        def change(s, cuts=tuple(cuts), roles=roles):
            for name, hz in cuts:
                bands = _device(s, name, roles[name], "eq").setdefault("bands", [])
                if len(bands) < 8 and not any(b[0] == hz for b in bands):
                    bands.append([hz, -UNCOVER_DB, SIDE_Q])

        said = ", ".join(f"{n} at {hz:g} Hz" for n, hz in cuts)
        out.append((("uncover", f["where"]), f["severity"], f"{f['where']}: {UNCOVER_DB:g} dB out of what covers the tune ({said})", change))
    return out


def floor_first(score: dict, faults: list, roles: dict) -> list[tuple]:
    """Where a drop is under its floor of peak over average or of attack, that is cured before anything is gained, and on
    its own, the loudness giving way: the drum bus clips ``FLOOR_CLIP_DB`` less (its clip flattens the very peaks); where
    it clips nothing, the master's ask comes down by what is missing and a little. Moves as ``propose`` gives them."""
    short = [f for f in faults if f["id"] in ("peak_over_average", "attack") and f["severity"] > 0 and not f.get("remark")
             and f.get("off", 0.0) < (-HAIR_DB if f["id"] == "peak_over_average" else 0.0)]          # a hair of the first is
    if not short:                                                                                    # given back at the end
        return []
    worst = min(short, key=lambda f: f["off"])
    why = f"{worst['where']} stood {-worst['off']:g} dB under the floor of {worst['id'].replace('_', ' ')}: the loudness gives way"
    drums = [name for name, bus in (score.get("buses") or {}).items() if any(roles.get(n) == "kick" for n in bus.get("tracks") or [])
             and any(d["kind"] == "clip" and float(d.get("ceiling_db", 0.0)) < 0.0 for d in bus.get("strip") or [])]
    if drums:
        def ease(s, names=tuple(drums)):
            for name in names:
                for step in s["buses"][name]["strip"]:
                    if step["kind"] == "clip":
                        step["ceiling_db"] = round(min(float(step.get("ceiling_db", 0.0)) + FLOOR_CLIP_DB, 0.0), 1)

        return [("floor", worst["severity"], f"{', '.join(drums)} bus clipped {FLOOR_CLIP_DB:g} dB less: {why}", ease)]
    new = round(_lufs(score) - min(-worst["off"] + FLOOR_SPARE_DB, FLOOR_MOST_DB), 1)
    return [("floor", worst["severity"], f"master lufs {_lufs(score):g} -> {new:g}: {why}",
             lambda s, v=new: s.setdefault("master", {}).update(lufs=v))]


def _short(got: dict) -> list[tuple[dict, float]]:
    """The drops whose lead stands under the drums' near edge, and by how much (``standards.lead_share``)."""
    low = standards.standard("lead_over_drums")["low"]
    return [(p, low - p["lead_share"]) for p in got.get("passages", []) if p["kind"] == "drop" and p.get("lead_share") is not None
            and p["lead_share"] < low - 0.05]


def lost_lead(got: dict, new_got: dict) -> str:
    """Words for a step that takes a lead back under the drums where it stood over them; "" where none does."""
    were = {p["name"] for p, _ in _short(got)}
    lost = [p["name"] for p, _ in _short(new_got) if p["name"] not in were]
    return f"the lead under the drums in {', '.join(lost)}" if lost else ""


def drums_under(score: dict, got: dict) -> list[tuple]:
    """Where a drop's lead ends short: the claps, hats and percussion (their sound lies above 500 Hz) come down in that drop
    by what is missing and half a dB, 2 dB at most. Moves as ``propose`` gives them."""
    out = []
    for p, missing in _short(got):
        span = _drop_span(score, p["name"])
        names = sorted(n for n in p["tracks"] if got["roles"].get(n) in ("snare", "hats", "percussion"))
        if not span or not names:
            continue
        db = -round(min(missing + 0.5, DRUMS_DOWN_MOST_DB), 1)

        def change(s, names=tuple(names), span=span, db=db):
            for n in names:
                if not _section_level(s, n, [span], db):
                    _level(s, n, db)

        out.append((("under", p["name"]), missing, f"{p['name']}: {', '.join(names)} {db:+g} dB: the lead stood "
                    f"{p['lead_share']:.1f} dB over the drums", change))
    return out


def lead_over(score: dict, got: dict) -> list[tuple]:
    """Where taking the drums down was not enough: the one who leads comes up in that drop by what is missing, his loudest
    bar never past the far edge."""
    high = standards.standard("lead_over_drums")["high"]
    out = []
    for p, missing in _short(got):
        span, who = _drop_span(score, p["name"]), standards.leader(p, got["roles"])
        names = sorted(n for n in p["tracks"] if got["roles"].get(n) == who)
        top = p.get("lead_top")
        db = round(min(missing + 0.3, high - top if top is not None else VOICE_MOST_DB), 1)
        if not span or not names or db < 0.2:
            continue

        def change(s, names=tuple(names), span=span, db=db):
            for n in names:
                if not _section_level(s, n, [span], db):
                    _level(s, n, db)

        out.append((("leader", p["name"]), missing, f"{p['name']}: {', '.join(names)} {db:+g} dB: the lead stood "
                    f"{p['lead_share']:.1f} dB over the drums", change))
    return out


def voice_room(score: dict, got: dict) -> list[tuple]:
    """In a drop the singer sings in, chords and pads that hold much of his 1 to 5 kHz give way there while he sings. Moves as
    ``propose`` gives them; [] where nothing covers him or that is done."""
    roles, found, key = got.get("roles", {}), set(), None
    for p in got.get("passages", []):
        if p["kind"] != "drop":
            continue
        sung = {n: t.get("voice band", 0.0) for n, t in p["tracks"].items() if roles[n] == "voice"}
        if sum(sung.values()) <= 0:
            continue
        key = key or max(sung, key=sung.get)
        found |= {n for n, t in p["tracks"].items()
                  if roles[n] in ("chords", "texture") and t.get("voice band", 0.0) >= ROOM_SHARE * sum(sung.values())}
    names = sorted(n for n in found if not any(d.get("why") == VOICE_MARK for d in _track(score, n).get("strip") or []))
    if not names:
        return []

    def change(s, names=tuple(names), key=key):
        for n in names:
            _device(s, n, roles[n], "eq")                   # writes the usual chain out where there is none
            _track(s, n)["strip"].append({"kind": "dynamic_eq", "why": VOICE_MARK, "shape": "band", "hz": 1000.0, "top_hz": 5000.0,
                                          "range_db": ROOM_DB_SUNG, "ratio": 4.0, "threshold_db": -18.0, "attack_ms": 5.0,
                                          "release_ms": 150.0, "key": key})

    return [("room for the singer", 1.0, f"{', '.join(names)}: 1 to 5 kHz give way {ROOM_DB_SUNG:g} dB while {key} sings "
             "(they covered him)", change)]


def voice_first(score: dict, faults: list, got: dict) -> list[tuple]:
    """Where the singer (his chops too) leads a drop and sits under the drums, that is the first job, before any other move:
    up by what is missing to the near edge, ``VOICE_MOST_DB`` at most and never so far that his loudest bar passes the far
    one. Moves as ``propose`` gives them."""
    passages = {p["name"]: p for p in got["passages"]}
    high = standards.standard("lead_over_drums")["high"]
    out = []
    for f in faults:
        p = passages.get(f["where"])
        if not (p and f["id"] == "lead_over_drums" and f.get("leader") == "voice" and f["off"] < 0):
            continue
        span = _drop_span(score, f["where"])
        top = p.get("lead_top")
        db = round(min(-f["off"] + 0.3, VOICE_MOST_DB, high - top if top is not None else VOICE_MOST_DB), 1)
        names = sorted(n for n in p["tracks"] if got["roles"][n] == "voice")
        if not span or not names or db < 0.5:
            continue

        def change(s, names=tuple(names), span=span, db=db):
            for n in names:
                if not _section_level(s, n, [span], db):
                    _level(s, n, db)

        out.append((("voice", f["where"]), f["severity"], f"{f['where']}: {', '.join(names)} {db:+g} dB: the singer leads it and "
                    f"stood {f['value']:g} dB over the drums", change))
    return out


def _sustain_move(score: dict, f: dict, p: dict, roles: dict, add) -> None:
    """Too little between the kicks: what sustains comes up in that drop (the chord bed and the pads; the bass's tail where
    there is none), ducked under the kick and back by half a beat. Never the limiter."""
    kick = next((n for n, r in roles.items() if r == "kick"), None)
    names = sorted(n for n in p["tracks"] if roles[n] in ("chords", "texture")) or sorted(n for n in p["tracks"] if roles[n] == "bass")
    span = _drop_span(score, f["where"])
    if not names or not span or not kick:
        return

    def change(s, names=tuple(names), span=span, kick=kick):
        for n in names:
            track = _track(s, n)
            if "duck" not in track:
                track["duck"] = {"by": kick, "depth_db": SUSTAIN_DUCK_DB, "beats": 0.5}
            if not _section_level(s, n, [span], SUSTAIN_UP_DB):
                _level(s, n, SUSTAIN_UP_DB)

    add(("between", f["where"]), f, f"{', '.join(names)}: {SUSTAIN_UP_DB:+g} dB in {f['where']}, ducked under {kick}: between the kicks "
        f"the drop stood {f['value']:g} dB against on them", change)


def _thin_move(score: dict, f: dict, p: dict | None, roles: dict, got: dict, add) -> None:
    """A third octave from ``THIN_OVER_HZ`` up under the releases' low edge: one part that fills it (never a drum or the
    bass) comes up there a little; one already refused leaves the next. Kept only as every step is."""
    if f["id"] != "tone" or not p or f["hz"] < THIN_OVER_HZ:
        return
    third = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - f["hz"]))
    power = {n: 10 ** (t["thirds"][third] / 10) for n, t in p["tracks"].items() if "thirds" in t}
    total = sum(power.values())
    names = sorted((n for n in power if roles[n] not in (*standards.GROUPS["drums"], "bass", "fx") and power[n] >= THIN_SHARE * total),
                   key=lambda n: (roles[n] == "voice", -power[n]))                        # the instruments first, the singer last
    one = next((n for n in names if ("thin", f["region"], n) not in got.get("refused", ())), None)
    if not one or total <= 0:
        return
    db = round(min(-f["off"] + 0.5, THIN_MOST_DB), 1)
    add(("thin", f["region"], one), f, f"{one}: {db:+g} dB at {f['hz']} Hz (it fills most of what is there; {f['region']} was "
        f"{f['off']:+g} dB outside in {f['where']})", lambda s, n=one, h=f["hz"], d=db: _bell(s, n, roles[n], h, d))


def _low_room(score: dict, f: dict, low: list, roles: dict, got: dict, add) -> bool:
    """Where kick and bass are both in too much low end, the bass gives way under each kick (in time, nothing off the whole).
    False where that is done or was refused, and one part is to be cut."""
    key = ("tone", "low room")
    kick = next((n for n in low if roles[n] == "kick"), None) or next((n for n, r in roles.items() if r == "kick"), None)
    basses = [n for n in low if roles[n] == "bass"
              and not any(d.get("why") == MARK and d["kind"] == "dynamic_eq" for d in _track(score, n).get("strip") or [])]
    if not kick or not basses or key in got.get("refused", ()):
        return False

    def change(s, names=tuple(basses), kick=kick):
        for n in names:
            _device(s, n, "bass", "dynamic_eq").update(shape="low", hz=LOW_ROOM_HZ, range_db=LOW_ROOM_DB, ratio=6.0,
                                                       threshold_db=-18.0, attack_ms=1.0, release_ms=120.0, key=kick)

    add(key, f, f"{', '.join(basses)}: under {LOW_ROOM_HZ:g} Hz gives way {LOW_ROOM_DB:g} dB while {kick} hits (the low end "
        f"of the balance was {f['off']:+g} dB outside in {f['where']})", change)
    return True


def _drop_span(score: dict, where: str) -> tuple | None:
    return next(((s["from"], s["to"]) for s in score.get("sections") or []
                 if s["kind"] == "drop" and (s.get("name") or s["kind"]) == where), None)


def _bass_out_move(score: dict, faults: list, got: dict, add) -> None:
    """The low end out for the bar before every drop that keeps it: a high-pass over that bar on the bass and the kick."""
    wanted = [(f, span) for f in faults if f["id"] == "bass_out" and (span := _drop_span(score, f["where"])) and span[0] > 1]
    names = [n for n, r in got["roles"].items() if r in ("bass", "kick")]
    if not wanted or not names:
        return
    bars = sorted({(span[0] - 1, span[0]) for _, span in wanted})

    def change(s):
        for n in names:
            track = _track(s, n)
            values = _sections_of((track.get("moves") or {}).get("highpass") or [], BASS_REST_HZ)
            if values is None:                          # it moves its high-pass already: the level goes instead
                _section_level(s, n, bars, -18.0)
                continue
            _write_sections(track, "highpass", BASS_REST_HZ, values | {bar: BASS_OUT_HZ for bar in bars})

    add("bass out", wanted[0][0], f"{', '.join(names)}: high-pass {BASS_OUT_HZ:g} Hz for the bar before "
        f"{', '.join(f['where'] for f, _ in wanted)} (the low end has to leave before a drop)", change)


def _later_drop_move(score: dict, faults: list, passages: dict, roles: dict, add) -> None:
    """A later drop never quieter than the first: what plays round the singer up in that section alone."""
    from . import gate                  # read here: ``gate`` itself reads this module

    runs = {run[0].get("name") or run[0]["kind"]: run for run in gate.drop_runs(score)}
    for f in faults:
        run = runs.get(f["where"])
        if f["id"] != "later_drop" or not run:
            continue
        span = (run[0]["from"], run[-1]["to"])                          # the whole drop, every section of it
        db = round(min(-f["off"] + 0.2, 2.0), 1)
        inside = [s.get("name") or s["kind"] for s in run]
        names = sorted({n for name in inside if name in passages for n in passages[name]["tracks"] if roles[n] != "voice"})

        def change(s, names=names, db=db, span=span):
            for n in names:
                _section_level(s, n, [span], db)

        add(("later", f["where"]), f, f"{f['where']}: the music {db:+.1f} dB for the section (it stood {f['value']:g} dB "
            "against the first drop)", change)


def _softened(score: dict, name: str) -> float:
    """How far under its own peaks the engineer's clip on this track cuts, in dB; 0 when it has none."""
    return -next((float(d["ceiling_db"]) for d in _track(score, name).get("strip") or []
                  if d.get("why") == MARK and d["kind"] == "clip"), 0.0)


def _soften_move(score: dict, faults: list, got: dict, add) -> None:
    """One drum track that makes the mix's peaks while it hardly sounds in it: its own peaks are softened a step, until
    its share is normal. The loop takes the step back where the track's own attack suffers."""
    worst: dict = {}
    for f in faults:
        if f["id"] == "one_track_peaks" and f["track"] not in got.get("soften_blocked", ()) and "part" not in _track(score, f["track"]):
            worst[f["track"]] = max(worst.get(f["track"], f), f, key=lambda g: g["value"])
    for name, f in worst.items():
        depth = _softened(score, name) + SOFTEN_STEP_DB
        if depth > SOFTEN_MOST_DB:
            continue

        def change(s, n=name, d=depth):
            _device(s, n, got["roles"][n], "clip").update(relative=True, ceiling_db=-d, knee_db=2.0)

        add(("soften", name), f, f"{name}: its peaks softened to {depth:g} dB under its own (it made {f['value']:.0%} of the mix's "
            f"highest peaks while {-f['level_db']:g} dB under the mix in {f['where']})", change)


FLOORS = ("attack", "peak_over_average", "limiting", "true_peak")       # no gain elsewhere buys one of these
SPLIT_EXTRA = 4                          # renders beyond the rounds, for finding which move of a refused round broke it
PEAKS = ("soften", "density", "bus")                                    # the moves on the drums' peaks: before the lead
LOUD = ("master", "clip", "density")                                    # the loudness moves: the first to give way
SAFEST = (("mono third", "mono", "width"), ("voice", "room", "lead", "leader", "under", "later", "uncover"), (),
          ("duck hits", "soften", "density", "bus", "master"))          # a refused batch: in this order, the unnamed third
MARGINS = {"attack": 0.5, "peak over average": 0.5, "loudest 8 bars": 0.3, "singer clarity": 0.03, "drop over build": 0.3}


def _floors_broken(before: list, after: list) -> list:
    """The floors that ``after`` is past and ``before`` was not, or less far."""
    was = {(f["id"], f["where"]): abs(f.get("off", 0.0)) for f in before if f["id"] in FLOORS and not f.get("remark")}
    return [f for f in after if f["id"] in FLOORS and not f.get("remark") and f["severity"] > 0
            and abs(f["off"]) > was.get((f["id"], f["where"]), 0.0) + 0.1]


_BANDS: dict = {}                       # a stretch's band powers, by what it was read from: kept between the rounds
PAD_S = 0.5                             # read beside a section, so that the filters have settled inside it


def _bands_kept(x: np.ndarray) -> np.ndarray:
    key = hashlib.blake2b(np.ascontiguousarray(x).tobytes(), digest_size=16).digest()
    if key not in _BANDS:
        if len(_BANDS) > 600:
            _BANDS.clear()
        _BANDS[key] = voice_out._bands(x)
    return _BANDS[key]


def clear_by_sections(singer: np.ndarray, rest: np.ndarray, spans: list) -> float | None:
    """``voice_out.clarity`` of the whole, read section by section (``spans`` in frames), so that a step that changed one
    section's sound costs that section's filtering and no other's."""
    hop, pad = voice_out.HOP, int(PAD_S * voice_out.RATE) // voice_out.HOP * voice_out.HOP
    level = voice_out.voice._blocks(singer.mean(axis=1), hop)
    if not (level > 1e-5).any():
        return None
    there = level > float(np.percentile(level[level > 1e-5], 95)) * 10 ** (-30 / 20)
    cuts = sorted({0, len(singer), *(min(max(v // hop * hop, 0), len(singer)) for span in spans for v in span)})
    ratios = []
    for a, b in zip(cuts, cuts[1:]):
        here = there[a // hop:b // hop]
        if not here.any():
            continue
        from_, to = max(a - pad, 0), min(b + pad, len(singer))
        v, r = (_bands_kept(x[from_:to])[(a - from_) // hop:][:len(here)] for x in (singer, rest))
        ratios.append(10 * np.log10((v[here[:len(v)]] + 1e-12) / (r[here[:len(v)]] + 1e-12)))
    if sum(map(len, ratios)) < 10:
        return None
    each = np.clip((np.concatenate(ratios) + voice_out.SPAN_DB) / (2 * voice_out.SPAN_DB), 0, 1)
    return float(np.median(each @ np.array(voice_out.WEIGHT)))


def figures(score: dict, got: dict, rendered) -> dict:
    """The five a step may not buy anything with, each None where it cannot be read: the drops' least attack (the gate's
    reading) and least peak over average, the remix's loudest 8 bars, how clear the singer stands over the rest (``voice_out``'s
    index, on the tracks) and the least a drop stands over its build."""
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    least = lambda values: min((v for v in values if v is not None), default=None)
    mix = getattr(rendered, "mix", None)
    loud = render_loud.measure(mix, rendered.rate, float(score.get("bpm") or 124.0))[0] if mix is not None else None
    clear = None
    stems = getattr(rendered, "tracks", None) or {}
    sums: dict = {}
    for n in stems:                                     # summed as they come: a track is placed once and let go
        side = got["roles"].get(n) == "voice"
        x = standards.both(stems[n])
        sums[side] = x if side not in sums else sums[side] + x
    if len(sums) == 2 and rendered.rate == voice_out.RATE:
        spans = [(a, b) for _, _, a, b in standards.sections(score, rendered)]
        clear = clear_by_sections(sums[True], sums[False], spans)
    return {"attack": least(p.get("attack") for p in drops),
            "peak over average": least(p["mix"].get("peak_over_average_db") for p in drops),
            "loudest 8 bars": loud if loud is not None else max((p["lufs"] for p in drops), default=None),
            "singer clarity": clear,
            "drop over build": least(d["lufs"] - b["lufs"] for b, d in zip(got["passages"], got["passages"][1:])
                                     if b["kind"] == "build" and d["kind"] == "drop")}


def _plain(value):
    return value.tolist() if isinstance(value, (np.ndarray, np.generic)) else sorted(value)


def measured(score: dict, material, rendered) -> dict:
    """What the loop reads of a full render of exactly ``score``, as plain JSON: ``mend(..., first=this)`` then starts
    from it and does not render that score again."""
    got = standards.measure(score, rendered)
    got["five"] = figures(score, got, rendered)
    return {"score": score, "got": json.loads(json.dumps(got, default=_plain))}


@functools.cache
def _code() -> bytes:
    """What the producer's code and tables are now: a reading kept by other code is not used again."""
    found = hashlib.blake2b(digest_size=16)
    for file in sorted(p for p in Path(__file__).parent.rglob("*") if p.suffix in (".py", ".toml")):
        found.update(file.read_bytes())
    return found.digest()


def _kept_at(folder: Path, score: dict) -> Path:
    said = json.dumps(score, sort_keys=True, default=_plain).encode()
    return folder / f"{hashlib.blake2b(_code() + said, digest_size=16).hexdigest()}.json"


class _Later:
    """A render that is made only if something reads the audio."""

    def __init__(self, make):
        self._make, self._made = make, None

    def __getattr__(self, name: str):
        if self._made is None:
            self._made = self._make()
        return getattr(self._made, name)


def worse(before: dict, after: dict, free: tuple = ()) -> str:
    """What a step would cost: the figures that got worse by more than their margin, and by how much; "" where none did."""
    told = []
    for name, margin in ((n, m) for n, m in MARGINS.items() if n not in free):
        a, b = (g.get("five", {}).get(name) for g in (before, after))
        if a is not None and b is not None and a - b > margin + 1e-9:
            told.append(f"{name} {a - b:.2f}" if name == "singer clarity" else f"{name} {a - b:.1f} dB")
    return ", ".join(told)


def _cures_a_floor(before: list, after: list) -> bool:
    left = {(f["id"], f["where"]) for f in after if f["id"] in FLOORS and f["severity"] > 0}
    return any((f["id"], f["where"]) not in left for f in before if f["id"] in FLOORS and f["severity"] > 0 and not f.get("remark"))


def _by_kind(trial: list) -> list[list]:
    """The moves in groups of one kind each, those that cannot hurt a hit first and those on the drums' peaks and the
    master last."""
    groups: dict = {}
    for move in trial:
        groups.setdefault(_kind(move[0]), []).append(move)
    rank = lambda kind: next((i for i, kinds in enumerate(SAFEST) if kind in kinds), SAFEST.index(()))
    return [groups[k] for k in sorted(groups, key=rank)]


def _slow(weights: list) -> bool:
    """Whether the last two kept rounds each took under ``GAIN_LEAST`` off the weight: more rounds are not worth their time."""
    return len(weights) > 2 and weights[-3] - weights[-2] < GAIN_LEAST and weights[-2] - weights[-1] < GAIN_LEAST


def _kind(key) -> str:
    """A move's kind: the first word of its key, however deep."""
    while isinstance(key, tuple):
        key = key[0]
    return key


def _attack_of(got: dict) -> dict:
    """The least attack of each drum track's own hits over the drops."""
    out: dict = {}
    for p in got["passages"]:
        for name, d in (p.get("drum_peaks") or {}).items():
            if d["attack"] is not None:
                out[name] = min(out.get(name, d["attack"]), d["attack"])
    return out


def _clipper_move(faults: list, got: dict, out: dict, add) -> None:
    """A quiet drop that the limiter's cap stops, with peak over average and attack still to spare: the master's clipper takes
    a little of the work, to the depth the standard allows."""
    quiet = [f for f in faults if f["id"] == "loudness" and f["off"] < 0]
    master = got["master"]
    now, deepest = float(master.get("clip_db") or 0.0), min(standards.standard("clip")["high"], devices_master.MOST_STAGE_DB)
    if not quiet or "clip" in out or now >= deepest - 0.05:
        return
    if (master.get("max_limiting_db") or 0.0) < standards.standard("limiting")["high"] - 0.3:
        return                                  # the limiter has room: something else holds the loudness back
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    for key, name, room in (("peak_over_average_db", "peak_over_average", 1.0), ("attack", "attack", 1.0)):
        figures = [p["mix"][key] if key.endswith("_db") else p.get(key) for p in drops]
        if any(v is not None and v < standards.standard(name)["low"] + room for v in figures):
            return
    deeper = round(min(now + CLIP_STEP_UP_DB, deepest), 1)
    add("clip", quiet[0], f"master clip_db {now:g} -> {deeper:g}: the limiter is at its cap and the hits have room",
        lambda s, d=deeper: s.setdefault("master", {}).update(clip_db=d))


def _bus_move(score: dict, faults: list, got: dict, add) -> None:
    """A drop under its loudness while its peaks stand well over its average has room to give: the bus that holds the highest
    peaks is clipped a little before the master, which keeps its hits' share. Once a bus."""
    quiet = [f for f in faults if f["id"] == "loudness" and f["off"] < 0]
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    room = min((p["mix"]["peak_over_average_db"] for p in drops), default=0.0) - standards.standard("peak_over_average")["low"]
    if not quiet or room < ROOM_DB:
        return
    held: dict = {}
    for p in drops:
        for bus, share in (p.get("bus_peaks") or {}).items():
            held[bus] = held.get(bus, 0.0) + share / len(drops)
    done = {b["why"].removeprefix(f"{MARK} ") for b in (score.get("buses") or {}).values() if str(b.get("why", "")).startswith(MARK)}
    left = sorted((b for b in held if b not in done and b not in ("fx", "voice") and held[b] > 0.15), key=lambda b: -held[b])
    if not left:
        return
    bus = left[0]
    members = _clippable(score, got, bus)
    if not members:
        return
    add(("bus", bus), quiet[0], f"{bus} bus clipped {-BUS_CLIP_DB:g} dB: it holds {held[bus]:.0%} of the highest peaks and the drop "
        f"has {room:.1f} dB of peak over average to spare", lambda s, b=bus, m=members: _clip_bus(s, b, m))


def _clippable(score: dict, got: dict, bus: str) -> tuple:
    """The tracks a clip on this bus would take: its instruments (recordings stay clean), none where a clipper stands already."""
    members = tuple(n for n, r in got["roles"].items() if BUSES.get(r) == bus and "part" not in _track(score, n))
    return members if members and not _clipped_already(score, bus, set(members)) else ()


def held_clip(score: dict, got: dict) -> list[tuple]:
    """Where the limiter's cap, not a floor, holds the loudness under the style's aim: the drum and bass buses go into the
    master less peaky (their own peaks clipped ``BUS_CLIP_DB`` down, once each) and the aim is asked again."""
    style, master = score.get("style"), got.get("master") or {}
    rule = standards.standard("loudness", style)
    aim, lufs = rule.get("aim"), master.get("lufs")
    if (aim is None or lufs is None or style in rule.get("no_aim_remark", ()) or master.get("held_by_the_hits")
            or (master.get("max_limiting_db") or 0.0) < standards.standard("limiting")["high"] - 0.3
            or lufs >= aim - standards.REMARK_SLACK):
        return []
    buses = [(b, m) for b in ("drums", "bass") if (m := _clippable(score, got, b))]
    if not buses:
        return []

    def change(s, buses=tuple(buses), ask=max(_lufs(score), float(aim))):
        for bus, members in buses:
            _clip_bus(s, bus, members)
        s.setdefault("master", {})["lufs"] = ask

    return [(("held", "bus"), aim - lufs, f"{' and '.join(b for b, _ in buses)} buses clipped {-BUS_CLIP_DB:g} dB: the limiter, "
             f"at its cap, held the loudest 8 bars at {lufs:.1f} LUFS ({aim:g} aimed)", change)]


def _clip_bus(s: dict, bus: str, members: tuple) -> None:
    buses = s.setdefault("buses", {})
    clip = {"kind": "clip", "why": MARK, "relative": True, "ceiling_db": BUS_CLIP_DB, "knee_db": 2.0}
    theirs = [b for b in buses.values() if set(b["tracks"]) & set(members)]
    for b in theirs:                                  # the producer's own bus over them: the clip goes at its end
        b["strip"] = [*(b.get("strip") or []), clip]
        b["why"] = f"{MARK} {bus}"
    taken = {n for b in theirs for n in b["tracks"]}
    if free := [n for n in members if n not in taken]:
        # a bus of the score's own takes its tracks out of the usual one, so the usual processing is written out first
        usual = _style_bus(s, bus) or [_said(kind, settings) for preset in USUAL_BUS.get(bus, ())
                                       for kind, settings in devices_presets.bus_for(preset)]
        buses[f"{MARK} {bus}"] = {"tracks": free, "strip": [*usual, clip], "why": f"{MARK} {bus}"}


def _said(kind: str, settings: dict) -> dict:
    """A preset's step as a score writes a device."""
    if "steps" in settings:
        settings = settings | {"steps": [_said(k, s) for k, s in settings["steps"]]}
    return {"kind": kind, **copy.deepcopy(settings)}


def _drop_level(score: dict, key: str, names: list, db: float, passages: dict, f: dict, what: str, add) -> None:
    """A level for tracks in the drops only, as a level move; a track that already moves its level gets it all over."""
    spans = sorted((s["from"], s["to"]) for s in score.get("sections") or [] if s["kind"] == "drop")
    if not names or not spans:
        return

    names, d = list(names), round(db, 1)

    def change(s):
        for n in names:
            if not _section_level(s, n, spans, d):      # the producer's own level move stays: the level goes all over instead
                _level(s, n, d)

    add((key, "drops"), f, what, change)


def _sections_of(points: list, rest: float) -> dict | None:
    """``{(from, to): value}`` of a move this loop wrote (``rest`` everywhere else); None for anyone else's."""
    if not points:
        return {}
    if len(points) % 2 != 1 or points[0] != [1, rest]:
        return None
    out = {}
    for up, down in zip(points[1::2], points[2::2]):
        if len(up) != 3 or len(down) != 3 or up[2] != "hold" or down[1:] != [rest, "hold"]:
            return None
        out[up[0], down[0]] = up[1]
    return out


def _write_sections(track: dict, kind: str, rest: float, values: dict) -> None:
    track.setdefault("moves", {})[kind] = [[1, rest]] + [point for (a, b), v in sorted(values.items())
                                                        for point in ([a, v, "hold"], [b, rest, "hold"])]


def _section_level(score: dict, name: str, spans: list, db: float) -> bool:
    """``db`` more for ``name`` over ``spans`` (bars), on top of what the loop set there before; False where the track has a
    level move of its own, which is left as it is."""
    track = _track(score, name)
    values = _sections_of((track.get("moves") or {}).get("level") or [], 0.0)
    if values is None:
        return False
    low, high = sc.MOVES["level"]
    for span in spans:
        over = {k: v for k, v in values.items() if k[0] < span[1] and span[0] < k[1]}
        if any(v <= low and k[0] <= span[0] and span[1] <= k[1] for k, v in over.items()):
            continue                                                # silent there: never moved
        if set(over) - {span}:
            return False                                            # half over another span: two of them cannot be written
        values[span] = round(max(min(values.get(span, 0.0) + db, high), low), 1)
    _write_sections(track, "level", 0.0, values)
    return True


def _under_singer(score: dict) -> tuple | None:
    """``(low, high)`` dB the style asks the song's own instruments to lie under the singer; None where it asks nothing."""
    style = score.get("style")
    return styles.style(style, score.get("variant")).rules.get("under_singer_db") if style else None


def _own_take(score: dict, name: str) -> bool:
    track = next((t for t in score["tracks"] if t["name"] == name), {})
    return style_rules._part(track, score) in style_rules.OWN


def keep_balance(start: dict, score: dict, material) -> tuple[dict, list[str]]:
    """The balance between parts belongs to the style: where the pass moved a take of the song against the singer and out of
    the style's range, the take is put back where it stood, in those bars alone. ``(score, what was given back)``."""
    asked = _under_singer(score)
    if not asked or not hasattr(material, "parts"):
        return score, []
    low, high = asked[0] - style_rules.NEVER_DB, asked[1] + style_rules.NEVER_DB
    balance = styles.style(score["style"], score.get("variant")).balance
    stood = lambda s, voice, take, a, b: (style_rules._level(next(t for t in s["tracks"] if t["name"] == voice), s, balance, a, b)
                                          - style_rules._level(next(t for t in s["tracks"] if t["name"] == take), s, balance, a, b))
    names = {t["name"] for t in start["tracks"]}
    out, told = copy.deepcopy(score), []
    for section in score.get("sections") or []:
        if section["kind"] in ("drop", "build"):
            continue
        done = set()
        for a, b, voice in style_rules._sung(score, section):
            for track in score["tracks"]:
                name = track["name"]
                if name in done or name not in names or voice["name"] not in names or not _own_take(score, name) \
                        or not style_rules._plays(track, a, b):
                    continue
                now, was = stood(score, voice["name"], name, a, b), stood(start, voice["name"], name, a, b)
                if abs(now - was) <= style_rules.NEVER_DB or low <= now <= high:
                    continue
                done.add(name)
                up = round(now - was, 1)
                if not _section_level(out, name, [(section["from"], section["to"])], up):
                    _level(out, name, up)
                told.append(f"{section.get('name') or section['kind']}: {name} {up:+g} dB: the pass had it {now:.0f} dB under the "
                            f"singer, the style asks {asked[0]:g} to {asked[1]:g}")
    return (out, told) if told else (score, [])


def _verse_move(score: dict, faults: list, passages: dict, roles: dict, add) -> None:
    """One move for all the verses that stand wrong the same way: too far under the drop, the singer up; not under it, what
    plays round the singer down. As level moves over those sections; a track that already moves its level is left alone."""
    spans = {(s.get("name") or s["kind"]): (s["from"], s["to"]) for s in score.get("sections") or []}
    faults = [f for f in faults if f["where"] in spans]
    if not faults:
        return
    up = faults[0]["off"] > 0
    if up:                                                 # toward the releases' middle, not only back inside the edge
        aim = standards.standard("verse_under_drop")["aim"]
        db = round(min(max(max(f["off"], f["value"] - aim) for f in faults) + 0.3, VERSE_UP_MOST_DB), 1)
    else:
        db = -round(min(max(abs(f["off"]) for f in faults) + 0.3, 2.0), 1)
    sounding = {n for f in faults for n in passages[f["where"]]["tracks"]}
    # the song's own takes stand where the style puts them under the singer: they go up with him, and are not part of the bed
    own = {n for n in sounding if _own_take(score, n)} if _under_singer(score) else set()
    names = [n for n in sounding if ((roles[n] == "voice" or n in own) if up else (roles[n] != "voice" and n not in own))
             and _sections_of((_track(score, n).get("moves") or {}).get("level") or [], 0.0) is not None]
    if not names:
        return
    where = sorted(spans[f["where"]] for f in faults)

    def change(s, names=sorted(names), d=db, where=where):
        for n in names:
            _section_level(s, n, where, d)

    add("verses", faults[0], f"{', '.join(f['where'] for f in faults)}: {'voice' if up else 'the bed'} {db:+.1f} dB for the section "
        f"(stood {', '.join(format(f['value'], 'g') for f in faults)} dB under the drop)", change)


def apply(score: dict, moves: list) -> dict:
    out = copy.deepcopy(score)
    for _, _, _, change in moves:
        change(out)
    return out


# ------------------------------------------------------------------------------------------------ last, the build's step
def build_step(score: dict, got: dict) -> tuple[dict, list[str]]:
    """After bass and levels are set: a drop that stands under ``drop_over_build``'s mark over the build before it has that
    whole build lowered by what is missing, ``BUILD_MOST_DB`` at most, by the section's own "level": the desk levels every
    section, so a build lowered by its tracks comes back up (it eases in over the desk's own ramp). The drop is never raised
    and the singer never moved alone. ``(score, what was done and what the arrangement still lacks)``."""
    want = standards.standard("drop_over_build")["low"]
    sections = score.get("sections") or []
    loud = {p["name"]: p["lufs"] for p in got["passages"]}
    master = got.get("master") or {}
    stands = {r.get("name"): r["lufs"] - master["lufs"] for r in master.get("sections") or []     # dB under the loudest 8 bars
              if r.get("lufs") is not None and master.get("lufs") is not None}
    out, told = copy.deepcopy(score), []
    for i, (build, drop) in enumerate(zip(sections, sections[1:])):
        names = [s.get("name") or s["kind"] for s in (build, drop)]
        if build["kind"] != "build" or drop["kind"] != "drop" or not all(n in loud for n in names):
            continue
        missing = want - (loud[names[1]] - loud[names[0]])
        if missing < 0.1:
            continue
        lower = round(min(missing, BUILD_MOST_DB), 1)
        top = max(loud.values())
        now = stands.get(build.get("name"), build.get("level", loud[names[0]] - top))
        out["sections"][i]["level"] = round(min(max(min(now, 0.0) - lower, sc.SECTION_LEVEL[0]), sc.SECTION_LEVEL[1]), 1)
        told.append(f"{names[0]}: the whole build {lower:g} dB down by its section level, to {out['sections'][i]['level']:g} "
                    f"({names[1]} stood {loud[names[1]] - loud[names[0]]:.1f} dB over it, {want:g} wanted)")
        if missing > BUILD_MOST_DB + 0.05:
            told.append(f"remark, the arrangement: {names[1]} is {missing:.1f} dB short of {want:g} dB over {names[0]}; a level "
                        f"can give {BUILD_MOST_DB:g} of it, the rest is the parts'")
    return out, told


# ------------------------------------------------------------------------------------------------ the loop
def _hold_the_ask(score: dict, got: dict) -> str | None:
    """A loudness the score asks and the desk did not reach comes through as soon as anything frees the master, at the hits'
    cost. So the ask is brought to where it stands, or to the aim where the attack has room. Nothing sounds different."""
    master = got.get("master") or {}
    if master.get("reached") is not False or master.get("lufs") is None:
        return None
    attacks = [p["attack"] for p in got["passages"] if p.get("attack") is not None]
    room = bool(attacks) and min(attacks) >= standards.standard("attack")["low"] + ATTACK_ROOM_DB
    ask = round(max(master["lufs"], standards.standard("loudness")["aim"]) if room else master["lufs"], 1)
    if (now := _lufs(score)) <= ask + 0.5:
        return None
    score.setdefault("master", {})["lufs"] = ask
    return f"master lufs {now:g} -> {ask:g}: {now:g} was not reached, and what frees the master would have cost the hits"


def lead_shares(got: dict) -> dict:
    """dB of each drop's lead against its drums, where the tune leads: ``{drop name: dB}``."""
    out = {}
    for p in got["passages"]:
        if p["kind"] != "drop" or standards.leader(p, got["roles"]) != "lead":
            continue
        parts = standards.over_lead(p, got["roles"])
        if p.get("lead_share") is not None:
            out[p["name"]] = p["lead_share"]
        elif parts["drums"] > 0 and parts["lead"] > 0:
            out[p["name"]] = float(10 * np.log10(parts["lead"] / parts["drums"]))
    return out


def _give_back(score: dict, before: dict, got: dict) -> tuple[dict, list[str]]:
    """A pass never undoes what stood the tune over the drums: where a drop's share fell by more than 1 dB, its lead tracks
    go up by what was lost, in that drop alone (never the drums down)."""
    new, told = copy.deepcopy(score), []
    for name, share in lead_shares(got).items():
        lost = before.get(name, share) - share
        span = _drop_span(score, name)
        if lost <= LEAD_LOST_DB or not span:
            continue
        up = round(min(lost, 4.0), 1)
        tracks = [n for n, r in got["roles"].items() if r == "lead"]
        for track in tracks:
            if not _section_level(new, track, [span], up):
                _level(new, track, up)
        told.append(f"{name}: the tune had lost {lost:.1f} dB against the drums in this pass; {', '.join(tracks)} {up:+g} dB, given back")
    return new, told


def cap_the_lead(score: dict, got: dict) -> tuple[dict, list[str]]:
    """No bar of the one who leads stands more than the far edge over the drums: where one does, it comes down by that much."""
    high = standards.standard("lead_over_drums")["high"]
    new, told = copy.deepcopy(score), []
    for p in got["passages"]:
        top, span = p.get("lead_top"), _drop_span(score, p["name"]) if p["kind"] == "drop" else None
        who = standards.leader(p, got["roles"]) if span else None
        if top is None or not who or top <= high + 0.3:
            continue
        names = [n for n in p["tracks"] if got["roles"][n] == who]
        down = round(max(high - top, -6.0), 1)
        for name in names:
            if not _section_level(new, name, [span], down):
                _level(new, name, down)
        told.append(f"{p['name']}: {', '.join(names)} {down:+g} dB: its loudest bar stood {top:.1f} dB over the drums, {high:g} at most")
    return new, told


def _hurt(moves: list, first_attack: dict, got: dict) -> set:
    """The softened tracks whose own hits lost their attack; one whose hits cannot even be found any more has lost all."""
    now = _attack_of(got)
    return {key[1] for key, *_ in moves if key[0] == "soften" and key[1] in first_attack
            and now.get(key[1], -99.0) < first_attack[key[1]] - SOFTEN_ATTACK_LOST_DB}


def improve(score: dict, material, *, rounds: int = ROUNDS, render_it=render, first: dict | None = None,
            kept: Path | None = None) -> dict:
    """``{"score", "notes", "faults", "weights", "report"}``: the best score found, what was changed and why, what is
    still off, and the fault weight after each render that was kept. ``render_it``: ``render.render`` or a stand-in."""

    def read(s, rendered):
        got = standards.measure(s, rendered)
        got["five"] = figures(s, got, rendered)
        return got

    def look(s):
        file = _kept_at(Path(kept), s) if kept else None
        if file and file.exists():                       # read before this loop was stopped: nothing to render
            s = copy.deepcopy(s)
            got = json.loads(file.read_text(encoding="utf-8"))
            return got, standards.judge(s, got), _Later(lambda: render_it(s, material))
        rendered = render_it(s, material)
        got = read(s, rendered)
        if file:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.with_suffix(".part").write_text(json.dumps(got, default=_plain), encoding="utf-8")
            file.with_suffix(".part").replace(file)       # whole or not there
        return got, standards.judge(s, got), rendered

    score = copy.deepcopy(score)
    cleaned = recorded.clean_takes(score)            # a style's do-not is law, whatever the weights say
    aim = standards.standard("loudness")["aim"]      # the loudness rule, in one place: no score and no style asks more
    if (asked := _lufs(score)) > aim:
        score.setdefault("master", {})["lufs"] = aim
        cleaned = [*cleaned, f"master lufs {asked:g} -> {aim:g}: the loudness rule asks no more than this, whatever a score or a style says"]
    def under(faults):                                   # under the drums, or over the far edge: ``lead_level`` does both
        return any(f["id"] == "lead_over_drums" and f.get("leader") == "lead" for f in faults)

    # a render already measured (``measured``) is taken for the first where it is of this very score and the tune does not
    # lie under the drums (``lead_level`` reads the audio itself)
    if first and first.get("score") == score and not under(standards.judge(score, first["got"])):
        got, rendered = first["got"], None
        faults = standards.judge(score, got)
    else:
        got, faults, rendered = look(score)
    weights, told = [standards.penalty(faults)], list(cleaned)
    start_got = got
    start, first_faults, history = copy.deepcopy(score), faults, [score]      # to keep the style's balance at the end
    if held := _hold_the_ask(score, got):
        told.append(held)
    had = lead_shares(got)
    used = 0
    first_attack, blocked = _attack_of(got), set()
    refused, start_levels = set(), {t["name"]: float(t.get("level", 0.0)) for t in score.get("tracks") or []}

    def cost(new_got, new_faults, free=()):      # read against the start, so that small losses do not add up over the steps
        lost = worse(start_got, new_got, free=(*free, *(("loudest 8 bars",) if _cures_a_floor(faults, new_faults) else ())))
        return ", ".join(x for x in (lost, lost_lead(got, new_got)) if x)       # and no step takes a lead back under
    trials = rounds - 1 - (1 if rounds >= 5 else 0)   # the last rounds are kept for the limiter's cap and the build's step
    lead = []
    # where a tune lies under the drums, the lead's order: the drum peaks first, the tune second (``lead_level``), loudness last
    for _ in range(2):                                   # a floor already broken, before anything is gained
        if used >= trials or not (down := floor_first(score, faults, got.get("roles", {}))):
            break
        used += 1
        changed = apply(score, down)
        new_got, new_faults, new_rendered = look(changed)
        if why := worse(start_got, new_got, free=("loudest 8 bars",)) or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)})):
            told.append(f"not kept: the cure of the floor would have cost {why}")
            break
        if standards.penalty(new_faults) > weights[-1] - BETTER:
            break
        score, got, faults, rendered = changed, new_got, new_faults, new_rendered
        weights.append(standards.penalty(faults))
        history.append(score)
        told += [f"round {len(weights) - 1}: {note}" for _, _, note, _ in down]
        if (loud := got.get("five", {}).get("loudest 8 bars")) is not None:       # the floor's price is paid: from here on
            start_got = {**start_got, "five": {**start_got.get("five", {}), "loudest 8 bars": loud}}
    if used < trials and got.get("five", {}).get("singer clarity") is not None and (room := voice_room(score, got)):   # covers first
        used += 1
        changed = apply(score, room)
        new_got, new_faults, new_rendered = look(changed)
        gain = (new_got["five"].get("singer clarity") or 0.0) - (got["five"].get("singer clarity") or 0.0)
        if why := cost(new_got, new_faults) or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)})):
            told.append(f"not kept: room under the singer would have cost {why}")
        elif gain >= CLEAR_GAIN and standards.penalty(new_faults) <= weights[-1]:
            score, got, faults, rendered = changed, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"round {len(weights) - 1}: {note}, clarity {gain:+.2f}" for _, _, note, _ in room]
    for _ in range(VOICE_PASSES):                        # the singer who leads, before everything else
        if used >= trials or not (lift := voice_first(score, faults, got)):
            break
        used += 1
        changed = apply(score, lift)
        new_got, new_faults, new_rendered = look(changed)
        if why := cost(new_got, new_faults) or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)})):
            told.append(f"not kept: the singer's lift would have cost {why}")
            break
        if standards.penalty(new_faults) > weights[-1] - BETTER:
            break
        score, got, faults, rendered = changed, new_got, new_faults, new_rendered
        weights.append(standards.penalty(faults))
        history.append(score)
        told += [f"round {len(weights) - 1}: {note}" for _, _, note, _ in lift]
    if under(faults) and used < trials and (peaks := [m for m in propose(score, faults, got) if _kind(m[0]) in PEAKS]
                                            + uncover(score, faults, got)):
        used += 1
        changed = apply(score, peaks)
        new_got, new_faults, new_rendered = look(changed)
        hurt = _hurt(peaks, first_attack, new_got)
        blocked |= hurt
        if why := cost(new_got, new_faults):
            told.append(f"not kept: the drum peaks first would have cost {why}")
        elif not hurt and not _floors_broken(faults, new_faults) and standards.penalty(new_faults) <= weights[-1] - BETTER:
            score, got, faults, rendered = changed, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"round {len(weights) - 1}: {note}" for _, _, note, _ in peaks]
    if used < trials and under(faults):
        from . import lead_level                      # read here: ``lead_level`` itself reads this module

        known = material if hasattr(material, "facts") else None
        new, again, lead = lead_level.settle(score, rendered, known, render_it=lambda s, _: render_it(s, material))
        if new is not score:
            used += 1
            if recorded.clean_takes(new):             # a layer it added may be a take
                again = render_it(new, material)
            new_got = read(new, again)
            new_faults = standards.judge(new, new_got)
            said = [a["say"] for a in lead if a.get("kept")]
            if broken := _floors_broken(faults, new_faults):
                told.append(f"not kept: lead_level's lift would have broken a floor ({', '.join(sorted({f['id'] for f in broken}))})")
                new = score                           # a second voice is what dulls hits: the levels alone
                for answer in lead:
                    new = lead_level.apply(new, answer, steps=("level",))
                if new != score and used < trials:
                    used += 1
                    new_got, new_faults, again = look(new)
                    broken = _floors_broken(faults, new_faults)
                    said = [f"lead_level's levels alone, without a second voice ({a['say']})" for a in lead if a.get("kept")]
            if not broken and new != score and (why := cost(new_got, new_faults)):
                told.append(f"not kept: lead_level's lift would have cost {why}")
            elif not broken and new != score:
                score, got, faults, rendered = new, new_got, new_faults, again
                weights.append(standards.penalty(faults))
                history.append(score)
                told += [f"round {len(weights) - 1}: {line}" for line in said]
    most = trials + SPLIT_EXTRA
    while used < trials:
        moves = propose(score, faults, got | {"soften_blocked": blocked, "start_levels": start_levels, "refused": refused})
        moves = [m for m in moves if m[0] not in refused]
        if not moves:
            break
        # all at once; if that is no better, the tone and balance without the loudness moves (or the heaviest alone); then stop
        quieter = [m for m in moves if _kind(m[0]) not in LOUD]
        fallback = quieter if 0 < len(quieter) < len(moves) else moves[:1]
        queue = [moves, fallback] if len(moves) > 1 else [moves]
        settled = costly = split = False
        while queue and used < trials:
            trial = queue.pop(0)
            used += 1
            changed = apply(score, trial)
            new_got, new_faults, new_rendered = look(changed)
            if hurt := _hurt(trial, first_attack, new_got):                          # softening took its hits: not that track, and the round is proposed anew
                blocked |= hurt
                settled = True
                break
            broken = _floors_broken(faults, new_faults)
            if why := f"broken a floor ({', '.join(sorted({f['id'] for f in broken}))})" if broken else cost(new_got, new_faults):
                said = why if broken else f"cost {why}"
                told += [f"not kept: {'; '.join(note.split(' (')[0] for _, _, note, _ in trial)} would have {said}"]
                costly = True
                if len(trial) == 1:
                    refused.add(trial[0][0])          # only what broke it is taken back: the rest is tried on
                else:                  # which of them it was: each kind on its own, one kind in halves
                    groups, half = _by_kind(trial), len(trial) // 2
                    queue = (groups if len(groups) > 1 else [trial[:half], trial[half:]]) + (queue if split else [])
                    split, trials = True, most
                continue
            weight = standards.penalty(new_faults)
            if weight <= weights[-1] - BETTER:
                score, got, faults, rendered = changed, new_got, new_faults, new_rendered
                weights.append(weight)
                history.append(score)
                told += [f"round {len(weights) - 1}: {note}" for _, _, note, _ in trial]
                settled = True
                if not split or _slow(weights):      # the groups still waiting are tried on this one, each once
                    break
        if (not settled and not costly) or _slow(weights):
            break
    cap = standards.standard("limiting")["high"]
    for _ in range(CAP_TRIES):                        # its own tries: the cap holds whatever the rounds spent
        if (over := (got["master"].get("max_limiting_db") or 0.0) - cap) <= 0:
            break
        now = _lufs(score)
        score = copy.deepcopy(score)
        score.setdefault("master", {})["lufs"] = new = round(max(now - over / LIMITER_PER_DB - 0.2, -14.0), 1)
        got, faults, rendered = look(score)
        weights.append(standards.penalty(faults))
        history.append(score)
        told.append(f"last: master lufs {now:g} -> {new:g}: the limiter was still {over:g} dB over its cap of {cap:g}; the mix has "
                    "to be denser before it can be louder")
    lowered, said = build_step(score, got)
    if said:                                          # one render, whatever finding a bad move took from the rounds
        score = lowered
        new_got, new_faults, new_rendered = look(score)
        if why := cost(new_got, new_faults):
            score = history[-1]
            told.append(f"remark: {said[0]} was not kept, it would have cost {why}")
        else:
            got, faults, rendered = new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"last: {line}" for line in said]
    if moves := held_clip(score, got):       # the limiter's cap holds the loudness: here only the floors guard the hits
        again = apply(score, moves)
        new_got, new_faults, new_rendered = look(again)
        why = (cost(new_got, new_faults, free=("peak over average", "attack"))
               or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)})))
        louder = (new_got["five"].get("loudest 8 bars") or -99.0) - (got["five"].get("loudest 8 bars") or 0.0)
        if why or louder < HELD_GAIN:
            told.append(f"remark: {moves[0][2]} was not kept, it would have cost {why or 'nothing and gained nothing'}")
        else:
            score, got, faults, rendered = again, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"last: {moves[0][2]}"]
    # a hair under the floor of peak over average: a tenth or two less asked of the master gives it back
    hair = [f for f in faults if f["id"] == "peak_over_average" and -HAIR_DB <= f.get("off", 0.0) < 0]
    if hair and got["master"].get("lufs") is not None:
        quieter = copy.deepcopy(score)
        quieter.setdefault("master", {})["lufs"] = new = round(got["master"]["lufs"] + min(f["off"] for f in hair) - 0.1, 1)
        new_got, new_faults, new_rendered = look(quieter)
        if not any(f["id"] == "peak_over_average" for f in new_faults) and not _floors_broken(faults, new_faults):
            told.append(f"last: master lufs {got['master']['lufs']:g} -> {new:g}: peak over average stood {-min(f['off'] for f in hair):.2f} dB "
                        "under its floor, given back at the master")
            score, got, faults, rendered = quieter, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
    again, said = _give_back(score, had, got)
    if said:                                             # a correction: rendered once more, whatever the rounds
        new_got, new_faults, new_rendered = look(again)
        if broken := _floors_broken(faults, new_faults):
            told.append(f"remark: {said[0]} was not kept, it would have broken a floor ({', '.join(sorted({f['id'] for f in broken}))})")
        elif why := cost(new_got, new_faults):
            told.append(f"remark: {said[0]} was not kept, it would have cost {why}")
        else:
            score, got, faults, rendered = again, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"last: {line}" for line in said]
    again, said = cap_the_lead(score, got)
    if said:
        new_got, new_faults, new_rendered = look(again)
        spare = lambda g: ("singer clarity",) if (g["five"].get("singer clarity") or 0.0) >= CLEAR_LEAST else ()
        why = cost(new_got, new_faults, free=spare(new_got))  # a singer far over the drums may give up some clarity
        if "drop over build" in why:                        # the drop came down with him: the build comes down too
            lower, more = build_step(again, new_got)
            if more:
                again, said = lower, [*said, *more]
                new_got, new_faults, new_rendered = look(again)
                why = cost(new_got, new_faults, free=spare(new_got))
        if why:
            told.append(f"remark: {said[0]} was not kept, it would have cost {why}")
        elif not _floors_broken(faults, new_faults):
            score, got, faults, rendered = again, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            history.append(score)
            told += [f"last: {line}" for line in said]
    # the lead over the drums, read on the finished render: first the top drums down, then the lead up where that was short
    # (run again after the style's balance below, which may move the drums)
    def settle_lead():
        nonlocal score, got, faults, rendered
        for make in (drums_under, lead_over):
            if not (moves := make(score, got)):
                return
            again = apply(score, moves)
            new_got, new_faults, new_rendered = look(again)
            why = cost(new_got, new_faults) or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)}))
            gained = sum(m for _, m in _short(new_got)) < sum(m for _, m in _short(got)) - 0.05
            if why or not gained:
                told.extend(f"remark: {note} was not kept, it would have cost {why or 'nothing and gained nothing'}" for _, _, note, _ in moves)
                continue
            score, got, faults, rendered = again, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            told.extend(f"last: {note}" for _, _, note, _ in moves)

    # the style's balance, last: what the pass moved out of it is given back; if a cure and the balance exclude each other
    # (a floor breaks), the balance stays and the cure is taken back step by step
    for step, state in enumerate(reversed(history)):
        held, said = keep_balance(start, state, material)
        if step == 0 and not said:
            break
        new_got, new_faults, new_rendered = look(held)
        if not _floors_broken(first_faults, new_faults):
            score, got, faults, rendered = held, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            told += [f"last: {line}" for line in said]
            if step:
                told.append(f"last: {step} kept round(s) taken back: with the style's balance a floor broke")
            break
    again, said = voice_chain.held_s(score, material)          # a lift that brings the singer's s up is held: one step
    if said:
        new_got, new_faults, new_rendered = look(again)
        why = cost(new_got, new_faults) or ", ".join(sorted({f["id"] for f in _floors_broken(faults, new_faults)}))
        if why:
            told += [f"remark: {line}: not kept, it would have cost {why}" for line in said]
        else:
            score, got, faults, rendered = again, new_got, new_faults, new_rendered
            weights.append(standards.penalty(faults))
            told += [f"last: {line}" for line in said]
    settle_lead()
    report = "\n".join([f"standards: weight {weights[0]:g} -> {weights[-1]:g} in {len(weights) - 1} kept round(s). Measured, not heard.",
                        "after each kept round: " + ", ".join(f"{w:.3g}" for w in weights[1:]), *told, f"still off ({len(faults)}):", *map(standards.line, faults), *standards.notes(got)])
    if told:
        score = copy.deepcopy(score)
        score.setdefault("master", {})["why"] = "; ".join(n for n in told if not n.startswith(("not kept", "remark")))
    return {"score": score, "notes": told, "faults": faults, "weights": weights, "report": report, "rendered": rendered, "measured": got, "before": start_got,
            "lead": lead}


# ------------------------------------------------------------------------------------------------ the one call
MARKS = (   # name, figure in ``summary``, what is asked, whether a figure meets it
    ("third octaves within 3 dB of the releases' range", "thirds_beyond_the_range_db", "0 dB beyond", lambda v: v < 0.05),
    ("peak over average in the drop", "peak_over_average_db", "at least 9 dB", lambda v: v >= standards.standard("peak_over_average")["low"]),
    ("limiter", "limiting_db", "at most 5 dB", lambda v: v <= standards.standard("limiting")["high"] + 0.05),
    ("true peak", "true_peak_dbtp", "at most -1 dBTP", lambda v: v <= standards.standard("true_peak")["high"] + 0.005),
    ("side against middle under 120 Hz", "low_side_db", "at most -12 dB", lambda v: v <= standards.standard("low_side")["high"]),
    ("bars where the singer is masked", "masked_bars", "none", lambda v: v == 0),
    ("attack of the hits on the finished mix", "attack_db", "at least 5 dB", lambda v: v >= standards.standard("attack")["low"]),
    ("loudness of the quietest drop", "quietest_lufs", "-11 LUFS or more, -11.5 for Afro house (aim -9)",
     lambda v: v >= standards.standard("loudness")["low"]),
)


def table(before: dict, after: dict, style: str | None = None) -> list[dict]:
    """``before`` and ``after``: two ``summary`` answers. One row a mark: {"mark", "before", "after", "asked", "met"}."""
    rows = []
    for name, key, asked, meets in MARKS:
        now = after.get(key)
        if key == "quietest_lufs":                       # the style's own edge: Afro house passes quieter
            meets = lambda v, low=standards.standard("loudness", style)["low"]: v >= low
        met = None if now is None else bool(meets(now))
        if met is False and key == "quietest_lufs":      # an aim within the floors: under it is said, not failed
            met = "remark"
        rows.append({"mark": name, "before": before.get(key), "after": now, "asked": asked, "met": met})
    return rows


LOW_BEFORE_KICK_DB = -6.5            # the least of seven releases (``devices_room``): under it the low end has left the kick


def low_before_kicks(score: dict, rendered) -> str | None:
    """The devices part's reading of the 100 ms before each kick of the drops; a line when the low end is gone there."""
    from . import devices_room

    kicks = [standards.both(rendered.tracks[n]) for n in rendered.tracks if rendered.report["tracks"][n]["role"] == "kick"]
    spans = [(a, b) for kind, _, a, b in standards.sections(score, rendered) if kind == "drop"]
    if not kicks or not spans:
        return None
    hits = [int(ms * rendered.rate / 1000) for ms in passage.hits(sum(kicks), rendered.rate)]
    try:
        got = devices_room.before_kicks(rendered.mix, spans, hits, rendered.rate)
    except ValueError:                      # no kick lies inside a drop
        return None
    if got["under_120"] >= LOW_BEFORE_KICK_DB:
        return None
    return (f"remark: the 100 ms before each kick hold {got['under_120']:.1f} dB of the drop's low end (seven releases: "
            f"{LOW_BEFORE_KICK_DB:g} dB at least): the bass has left before the kick comes")


# who mends what the desk cannot: the hand the agent's loop gives the score to next
HANDS = {"attack": "kick", "kick_over_bass": "kick", "lead_over_drums": "lead sound", "leader_loudest": "lead sound",
         "one_track_peaks": "drums", "voice_masked": "arrangement", "voice_over_music": "arrangement", "tone": "arrangement",
         "low_mid": "arrangement", "slope": "arrangement", "peak_over_average": "arrangement", "drop_over_build": "arrangement",
         "bass_out": "arrangement", "later_drop": "arrangement", "verse_under_drop": "arrangement", "third_mono_loss": "lead sound"}


def next_hand(score: dict, faults: list, got: dict | None = None) -> list[dict]:
    """``[{"hand", "bars": [from, to] or None, "why"}]`` for what is still off, the heaviest first, one a hand and place; with
    the measures (``got``), a drop whose lead leaves bars bare asks the arrangement for what should sound there."""
    spans = {(s.get("name") or s["kind"]): [s["from"], s["to"]] for s in score.get("sections") or []}
    out: list = []
    for f in sorted(faults, key=lambda f: -f["severity"]):
        if f["severity"] <= 0 or f["id"] not in HANDS:
            continue
        hand = "effect" if f.get("elsewhere") else HANDS[f["id"]]
        bars = spans.get(f["where"])
        if not any(n["hand"] == hand and n["bars"] == bars for n in out):
            more = (f"; over {SOFTEN_MOST_DB:g} dB of softening is another sound's job: take another {f.get('track', 'clap')}"
                    if f["id"] == "one_track_peaks" else "")
            out.append({"hand": hand, "bars": bars, "why": standards.line(f) + more})
    for p in (got or {}).get("passages", []):
        if p["kind"] == "drop" and p.get("bare_bars", 0) >= max(2, p.get("bars", 0) / 4):
            out.append({"hand": "arrangement", "bars": spans.get(p["name"]), "why": f"{p['name']}: nothing leads in {p['bare_bars']} of "
                        f"{p['bars']} bars: something else should play there (the chords' body, the instrument's answer); the lead is "
                        "not raised for them"})
    return out


def mend(score: dict, material, *, rounds: int = MEND_ROUNDS, render_it=render, first: dict | None = None,
         kept: Path | None = None) -> dict:
    """The loop as one call, for any score: ``{"score", "table", "unmet", "remarks", "notes", "report", "next"}``. ``table``: every
    mark before and after; ``unmet``: one plain line for each mark it could not meet; ``remarks``: what is only an aim and
    was missed, with its cause; ``score``: the mended one. ``first``: ``measured`` of a render of ``score`` already made.
    ``kept``: a folder for this song's readings; a mend that was stopped, run again with it, goes on where it was."""
    got = improve(score, material, rounds=min(rounds, MEND_ROUNDS), render_it=render_it, first=first, kept=kept)
    rows = table(summary(got["before"]), summary(got["measured"]), score.get("style"))
    held = got["measured"]["master"]
    unmet = [f"not met: {r['mark']} is {r['after']} (asked {r['asked']}); the moves a score can make did not get there" for r in rows
             if r["met"] is False]
    cause = (f"the master holds it back: {held['said']}" if held.get("reached") is False and held.get("said")
             else "no move a score can make brought it up within the floors")
    remarks = [f"remark: {r['mark']} is {r['after']} (aimed {r['asked']}); {cause}" for r in rows if r["met"] == "remark"]
    under_drums = {f["where"] for f in got["faults"] if f["id"] == "lead_over_drums"}        # the desk's reading decides
    remarks += [f"remark: {a['say']}" for a in got["lead"] if a.get("fault") and a["drop"] in under_drums]
    unmet += ["not measured: the score has no drop" for _ in [0] if all(r["met"] is None for r in rows)]
    if hasattr(got["rendered"], "mix") and (said := low_before_kicks(got["score"], got["rendered"])):
        remarks.append(said)
    loudest = [p["lufs"] for p in got["measured"]["passages"] if p["kind"] == "drop"]
    if loudest:
        remarks.append(f"the loudest drop is {max(loudest):.1f} LUFS (aim {standards.standard('loudness')['aim']:g}); stopped by "
                       f"{stopped_by(got['measured'])}")
    return {"score": got["score"], "table": rows, "unmet": unmet, "remarks": remarks, "notes": got["notes"], "report": got["report"],
            "next": next_hand(got["score"], got["faults"], got["measured"])}


def summary(got: dict) -> dict:
    """The figures the finish line names, over the drops."""
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    if not drops:
        return {}
    low, high = standards.third_range(got.get("style"))
    worst = max((max(lo - v, v - hi, 0.0) for p in drops for v, lo, hi in zip(p["mix"]["thirds_db"], low, high)), default=0.0)
    peak = min(p["mix"]["peak_over_average_db"] for p in drops)
    low_side = max(p["mix"]["low_side_db"] for p in drops)
    limiting, true_peak = got["master"].get("max_limiting_db"), got["master"].get("true_peak_dbtp")
    finish = {"third octaves within 3 dB of the releases' range": worst < 0.05,
              "peak over average at least 9 dB in the drop": peak >= standards.standard("peak_over_average")["low"],
              "limiter at most 5 dB": limiting is not None and limiting <= standards.standard("limiting")["high"] + 0.05,
              "true peak at most -1 dBTP": true_peak is not None and true_peak <= standards.standard("true_peak")["high"] + 0.005,
              "low end mono": low_side <= standards.standard("low_side")["high"],
              "nothing masked under the singer": got["masked_bars"] == 0}
    hits = [p["attack"] for p in drops if p.get("attack") is not None]
    return {"finish_line": finish, "thirds_beyond_the_range_db": round(worst, 1),
            "attack_db": min(hits) if hits else None, "quietest_lufs": round(min(p["lufs"] for p in drops), 1), "peak_over_average_db": peak, "limiting_db": limiting,
            "true_peak_dbtp": true_peak, "low_side_db": low_side, "lufs": [round(p["lufs"], 1) for p in drops],
            "masked_bars": got["masked_bars"], "slope_db_oct": [p["mix"]["slope_db_oct"] for p in drops]}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    from . import agent, material

    song = material.load(argv[0])
    score = agent.read_score(argv[1], song)
    out = Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    first = standards.measure(score, render(score, song))
    got = improve(score, song)
    (out / "score_after.json").write_text(json.dumps(got["score"], indent=1), encoding="utf-8")
    (out / "engineer.json").write_text(json.dumps({"before": summary(first), "after": summary(got["measured"]), "weights": got["weights"],
                                                   "notes": got["notes"], "left": [standards.line(f) for f in got["faults"]]}, indent=1),
                                       encoding="utf-8")
    print(got["report"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
