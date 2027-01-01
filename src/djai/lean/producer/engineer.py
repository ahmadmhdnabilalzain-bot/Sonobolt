"""The mix and master engineer's loop (DJAI-683): render, measure against the standards, name the trouble, make the moves
in the score, render again. At most four rounds; a round that does not get better is taken back, and the moving ends. The
limiter's cap is a rule, not a weight: if it is still over, the last round asks the master for less loudness.

Every move is written in the score and in the mix notes. What the score cannot set (clip depth, the master's tone, the
reverb returns) is not moved; it stays a fault in the report, for the part that owns it.

    python -m djai.lean.producer.engineer SONGFOLDER SCORE.json OUTFOLDER
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from . import devices_presets, passage, standards, styles
from .render import _channel, render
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
SOFTEN_STEP_DB, SOFTEN_MOST_DB = 4.0, 16.0   # a spiky drum track's peaks, softened a step a round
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
    if "strip" not in track:
        style = score.get("style")
        widths = {"kick": 0.0, "bass": 0.0, **(styles.style(style, score.get("variant")).width if style else {})}
        job = SimpleNamespace(role=role, part=track.get("part"), clock=SimpleNamespace(bpm=float(score.get("bpm") or 124.0)))
        chain = _channel(track, job, style, widths)
        track["strip"] = [{"kind": k, **settings} for k, settings in chain]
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
    track["level"] = round(max(min(float(track.get("level", 0)) + db, 12.0), -30.0), 1)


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
        quiet = worst.get(("loudness", False), 0.0)
        # a dB more loudness costs the limiter more than a dB: the other moves of a round raise peaks too
        step = min(quiet + 0.2, (standards.standard("limiting")["high"] - 0.3 - limiting) / 1.5, 1.5) if quiet else 0.0
        if step < 0.3 or got["master"].get("reached") is False:
            return None                  # louder would only be limited harder, or the master is already holding it back
    new = round(max(min(now + step, -6.0), -14.0), 1)
    if new == now:
        return None

    def change(s):
        s.setdefault("master", {})["lufs"] = new

    why = "the limiter was at work too hard or the drop too loud" if step < 0 else "the drop was under its loudness"
    return ("master", max(f["severity"] for f in faults), f"master lufs {now:g} -> {new:g}: {why}", change)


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
            db = -min(2 * f["off"] + 0.5, 4.0) if f["off"] > 0 else min(1.5 * -f["off"] + 0.5, 4.0)
            among = ("kick", "bass") if region == "50 to 100 Hz" and db > 0 else None
            # every track that holds a real share of the faulty third: the bell then moves the sum by about its own gain,
            # which a bell on one track among many does not
            third = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - hz))
            power = {n: 10 ** (p["tracks"][n]["thirds"][third] / 10) for n in p["tracks"] if among is None or roles[n] in among}
            names = sorted((n for n in power if power[n] >= SHARE * sum(power.values())), key=lambda n: -power[n])
            if region == "50 to 100 Hz":
                low = [n for n in names if roles[n] in ("kick", "bass")] or names
                step = round(max(min(db, 3.0), -3.0) * 0.85, 1)      # a level moves the whole part: a little less than a bell

                def levels(s, names=low, d=step):
                    for n in names:
                        _level(s, n, d)

                add(("tone", region), f, f"{', '.join(low)}: {step:+.1f} dB (the low end of the balance was {f['off']:+g} dB "
                    f"outside at {hz} Hz in {f['where']})", levels)
            elif names and power[names[0]] >= HOLDS * sum(power.values()):
                _drop_level(score, ("tone", region), names[:1], max(min(db, 3.0), -3.0), passages, f,
                            f"{names[0]}: {max(min(db, 3.0), -3.0):+.1f} dB in the drops (it holds most of {hz} Hz, which was "
                            f"{f['off']:+g} dB outside in {f['where']})", add)
            elif names:
                def bells(s, names=names, h=hz, d=db):
                    for n in names:
                        _bell(s, n, roles[n], h, d)

                add(("tone", region), f, f"{', '.join(names)}: {db:+.1f} dB at {hz} Hz ({region} was {f['off']:+g} dB outside in "
                    f"{f['where']})", bells)
        elif kind == "sub":
            for name in _top(p, "sub", roles, n=2):
                add(("sub", name), f, f"{name}: high-pass 40 Hz (too much under 45 Hz in {f['where']})",
                    lambda s, n=name: _device(s, n, roles[n], "eq").update(highpass=40.0, highpass_slope=24))
        elif kind == "slope":
            db = 2.0 if f["off"] < 0 else -2.0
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
    _density_move(score, faults, got, add)
    _soften_move(score, faults, got, add)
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


def _density_move(score: dict, faults: list, got: dict, add) -> None:
    """When the limiter is over its cap: clip the two highest peaks a little, so that it needs to take less."""
    # never for loudness: clipping the hits for it costs their attack, and loudness gives way (measured by the devices part)
    tight = [f for f in faults if f["id"] == "limiting" and f["off"] > 0]
    done = {t["name"] for t in score["tracks"] for d in t.get("strip") or [] if d.get("why") == MARK and d["kind"] == "clip"}
    loud = [n for n, r in got["roles"].items() if r in (*standards.GROUPS["drums"], "voice", "bass") and n in got["peaks"]]
    names = sorted((n for n in loud if n not in done), key=lambda n: -got["peaks"][n])[:2]
    if not tight or not names:
        return

    def change(s, names=tuple(names)):
        for n in names:
            _device(s, n, got["roles"][n], "clip").update(relative=True, ceiling_db=CLIP_FIRST, knee_db=2.0)

    add("density", tight[0], f"{' and '.join(names)}: peaks clipped {-CLIP_FIRST:g} dB (the limiter was over its cap)", change)


def _softened(score: dict, name: str) -> float:
    """How far under its own peaks the engineer's clip on this track cuts, in dB; 0 when it has none."""
    return -next((float(d["ceiling_db"]) for d in _track(score, name).get("strip") or []
                  if d.get("why") == MARK and d["kind"] == "clip"), 0.0)


def _soften_move(score: dict, faults: list, got: dict, add) -> None:
    """One drum track that makes the mix's peaks while it hardly sounds in it: its own peaks are softened a step, until
    its share is normal. The loop takes the step back where the track's own attack suffers."""
    worst: dict = {}
    for f in faults:
        if f["id"] == "one_track_peaks" and f["track"] not in got.get("soften_blocked", ()):
            worst[f["track"]] = max(worst.get(f["track"], f), f, key=lambda g: g["value"])
    for name, f in worst.items():
        depth = _softened(score, name) + SOFTEN_STEP_DB
        if depth > SOFTEN_MOST_DB:
            continue

        def change(s, n=name, d=depth):
            _device(s, n, got["roles"][n], "clip").update(relative=True, ceiling_db=-d, knee_db=2.0)

        add(("soften", name), f, f"{name}: its peaks softened to {depth:g} dB under its own (it made {f['value']:.0%} of the mix's "
            f"highest peaks while {-f['level_db']:g} dB under the mix in {f['where']})", change)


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
    now, deepest = float(master.get("clip_db") or 0.0), standards.standard("clip")["high"]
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
    left = sorted((b for b in held if b not in done and b != "fx" and held[b] > 0.15), key=lambda b: -held[b])
    if not left:
        return
    bus = left[0]
    members = [n for n, r in got["roles"].items() if BUSES.get(r) == bus]
    if not members:
        return

    def change(s, bus=bus, members=tuple(members)):
        buses = s.setdefault("buses", {})
        clip = {"kind": "clip", "why": MARK, "relative": True, "ceiling_db": BUS_CLIP_DB, "knee_db": 2.0}
        theirs = [b for b in buses.values() if set(b["tracks"]) & set(members)]
        for b in theirs:                                  # the producer's own bus over them: the clip goes at its end
            b["strip"] = [*(b.get("strip") or []), clip]
            b["why"] = f"{MARK} {bus}"
        taken = {n for b in theirs for n in b["tracks"]}
        if free := [n for n in members if n not in taken]:
            # a bus of the score's own takes its tracks out of the usual one, so the usual processing is written out first
            usual = [_said(kind, settings) for preset in USUAL_BUS.get(bus, ()) for kind, settings in devices_presets.bus_for(preset)]
            buses[f"{MARK} {bus}"] = {"tracks": free, "strip": [*usual, clip], "why": f"{MARK} {bus}"}

    add(("bus", bus), quiet[0], f"{bus} bus clipped {-BUS_CLIP_DB:g} dB: it holds {held[bus]:.0%} of the highest peaks and the drop "
        f"has {room:.1f} dB of peak over average to spare", change)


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
            track = _track(s, n)
            before = (track.get("moves") or {}).get("level")
            now = float(before[1][1]) if before and len(before) > 1 else 0.0
            ours = [[1, 0.0]] + [point for a, b in spans for point in ([a, now, "hold"], [b, 0.0, "hold"])]
            if before and before != ours:               # the producer's own move stays: the level goes all over instead
                _level(s, n, d)
                continue
            value = round(max(min(now + d, 12.0), -12.0), 1)
            track.setdefault("moves", {})["level"] = [[1, 0.0]] + [point for a, b in spans
                                                                  for point in ([a, value, "hold"], [b, 0.0, "hold"])]

    add((key, "drops"), f, what, change)


def _verse_move(score: dict, faults: list, passages: dict, roles: dict, add) -> None:
    """One move for all the verses that stand wrong the same way: too far under the drop, the singer up; not under it, what
    plays round the singer down. As level moves over those sections; a track that already moves its level is left alone."""
    spans = {(s.get("name") or s["kind"]): (s["from"], s["to"]) for s in score.get("sections") or []}
    faults = [f for f in faults if f["where"] in spans]
    if not faults:
        return
    up = faults[0]["off"] > 0
    db = round(min(max(abs(f["off"]) for f in faults) + 0.3, 2.0) * (1 if up else -1), 1)
    sounding = {n for f in faults for n in passages[f["where"]]["tracks"]}
    names = [n for n in sounding if (roles[n] == "voice") is up and "level" not in (_track(score, n).get("moves") or {})]
    if not names:
        return
    where = sorted(spans[f["where"]] for f in faults)

    def change(s, names=sorted(names), d=db, where=where):
        for n in names:
            points = [[1, 0.0]]
            for a, b in where:
                points += [[a, d, "hold"], [b, 0.0, "hold"]]
            _track(s, n).setdefault("moves", {})["level"] = points

    add("verses", faults[0], f"{', '.join(f['where'] for f in faults)}: {'voice' if up else 'the bed'} {db:+.1f} dB for the section "
        f"(stood {', '.join(format(f['value'], 'g') for f in faults)} dB under the drop)", change)


def apply(score: dict, moves: list) -> dict:
    out = copy.deepcopy(score)
    for _, _, _, change in moves:
        change(out)
    return out


# ------------------------------------------------------------------------------------------------ the loop
def improve(score: dict, material, *, rounds: int = ROUNDS, render_it=render) -> dict:
    """``{"score", "notes", "faults", "weights", "report"}``: the best score found, what was changed and why, what is
    still off, and the fault weight after each render that was kept. ``render_it``: ``render.render`` or a stand-in."""

    def look(s):
        rendered = render_it(s, material)
        got = standards.measure(s, rendered)
        return got, standards.judge(s, got), rendered

    got, faults, rendered = look(score)
    weights, told = [standards.penalty(faults)], []
    used = 0
    first_attack, blocked = _attack_of(got), set()
    while used < rounds - 1:             # the last round is kept for the limiter's cap
        moves = propose(score, faults, got | {"soften_blocked": blocked})
        if not moves:
            break
        # all at once; if that is no better, the tone and balance without the loudness moves (or the heaviest alone); then stop
        quieter = [m for m in moves if m[0] not in ("master", "clip", "density")]
        fallback = quieter if 0 < len(quieter) < len(moves) else moves[:1]
        for trial in ([moves, fallback] if len(moves) > 1 else [moves]):
            if used >= rounds - 1:
                break
            used += 1
            changed = apply(score, trial)
            new_got, new_faults, new_rendered = look(changed)
            now = _attack_of(new_got)
            # a track whose hits cannot even be found any more has lost all its attack
            hurt = {key[1] for key, *_ in trial if key[0] == "soften" and key[1] in first_attack
                    and now.get(key[1], -99.0) < first_attack[key[1]] - SOFTEN_ATTACK_LOST_DB}
            if hurt:                          # softening took its hits: not that track, and the round is proposed anew
                blocked |= hurt
                break
            weight = standards.penalty(new_faults)
            if weight <= weights[-1] - BETTER:
                score, got, faults, rendered = changed, new_got, new_faults, new_rendered
                weights.append(weight)
                told += [f"round {len(weights) - 1}: {note}" for _, _, note, _ in trial]
                break
        else:
            break
        if used >= rounds - 1:
            break
    cap = standards.standard("limiting")["high"]
    while used < rounds and (over := (got["master"].get("max_limiting_db") or 0.0) - cap) > 0:
        used += 1
        now = _lufs(score)
        score = copy.deepcopy(score)
        score.setdefault("master", {})["lufs"] = new = round(max(now - over / LIMITER_PER_DB - 0.2, -14.0), 1)
        got, faults, rendered = look(score)
        weights.append(standards.penalty(faults))
        told.append(f"last: master lufs {now:g} -> {new:g}: the limiter was still {over:g} dB over its cap of {cap:g}; the mix has "
                    "to be denser before it can be louder")
    report = "\n".join([f"standards: weight {weights[0]:g} -> {weights[-1]:g} in {len(weights) - 1} kept round(s). Measured, not heard.",
                        *told, f"still off ({len(faults)}):", *map(standards.line, faults), *standards.notes(got)])
    if told:
        score = copy.deepcopy(score)
        score.setdefault("master", {})["why"] = "; ".join(told)
    return {"score": score, "notes": told, "faults": faults, "weights": weights, "report": report, "rendered": rendered, "measured": got}


# ------------------------------------------------------------------------------------------------ the one call
MARKS = (   # name, figure in ``summary``, what is asked, whether a figure meets it
    ("third octaves within 3 dB of the releases' range", "thirds_beyond_the_range_db", "0 dB beyond", lambda v: v < 0.05),
    ("peak over average in the drop", "peak_over_average_db", "at least 9 dB", lambda v: v >= standards.standard("peak_over_average")["low"]),
    ("limiter", "limiting_db", "at most 5 dB", lambda v: v <= standards.standard("limiting")["high"] + 0.05),
    ("true peak", "true_peak_dbtp", "at most -1 dBTP", lambda v: v <= standards.standard("true_peak")["high"] + 0.005),
    ("side against middle under 120 Hz", "low_side_db", "at most -12 dB", lambda v: v <= standards.standard("low_side")["high"]),
    ("bars where the singer is masked", "masked_bars", "none", lambda v: v == 0),
    ("attack of the hits on the finished mix", "attack_db", "at least 5 dB", lambda v: v >= standards.standard("attack")["low"]),
    ("loudness of the quietest drop", "quietest_lufs", "-11 LUFS or more (aim -9)", lambda v: v >= standards.standard("loudness")["low"]),
)


def table(before: dict, after: dict) -> list[dict]:
    """``before`` and ``after``: two ``summary`` answers. One row a mark: {"mark", "before", "after", "asked", "met"}."""
    rows = []
    for name, key, asked, meets in MARKS:
        now = after.get(key)
        met = None if now is None else bool(meets(now))
        if met is False and key == "quietest_lufs":      # an aim within the floors: under it is said, not failed
            met = "remark"
        rows.append({"mark": name, "before": before.get(key), "after": now, "asked": asked, "met": met})
    return rows


def mend(score: dict, material, *, rounds: int = MEND_ROUNDS, render_it=render) -> dict:
    """The loop as one call, for any score: ``{"score", "table", "unmet", "remarks", "notes", "report"}``. ``table``: every
    mark before and after; ``unmet``: one plain line for each mark it could not meet; ``remarks``: what is only an aim and
    was missed, with its cause; ``score``: the mended one."""
    first = []

    def watched(s, m):
        rendered = render_it(s, m)
        if not first:
            first.append(summary(standards.measure(s, rendered)))
        return rendered

    got = improve(score, material, rounds=min(rounds, MEND_ROUNDS), render_it=watched)
    rows = table(first[0], summary(got["measured"]))
    held = got["measured"]["master"]
    unmet = [f"not met: {r['mark']} is {r['after']} (asked {r['asked']}); the moves a score can make did not get there" for r in rows
             if r["met"] is False]
    cause = (f"the master holds it back: {held['said']}" if held.get("reached") is False and held.get("said")
             else "no move a score can make brought it up within the floors")
    remarks = [f"remark: {r['mark']} is {r['after']} (aimed {r['asked']}); {cause}" for r in rows if r["met"] == "remark"]
    unmet += ["not measured: the score has no drop" for _ in [0] if all(r["met"] is None for r in rows)]
    return {"score": got["score"], "table": rows, "unmet": unmet, "remarks": remarks, "notes": got["notes"], "report": got["report"]}


def summary(got: dict) -> dict:
    """The figures the finish line names, over the drops."""
    drops = [p for p in got["passages"] if p["kind"] == "drop"]
    if not drops:
        return {}
    low, high = standards.third_range()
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
    from . import material

    song = material.load(argv[0])
    score = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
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
