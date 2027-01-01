"""The rules a style puts on a score beyond what can be played (``[rules]`` of its table): what leads a drop, what plays under
the singer, and the form (DJAI-701, 702, 706).

``faults(score, material) -> [str]``: what breaks a rule, in words the producer can act on; ``[]`` for a style with no rules.
Run it on a score ``score.check`` has accepted. ``bass_line(material)`` is the song's own bass, one pitch a sixteenth, and
``bass_clip(line, a, b)`` writes song bars a to b of it as the notes of a clip.

Read from the score and from what ``material`` already read; nothing is rendered or heard. Levels are the style's balance, the
track's and its bus's ``level`` and ``moves``: the difference as the mix is asked for, not as measured. The bass line is read
from the separated bass, so a clip passes when about half of it agrees.
"""
from __future__ import annotations

import json

import numpy as np

from . import forms, sound_registry, styles

VOICE_PARTS = ("voice", "lead", "backing")
OWN = ("music", "melody")                     # the song's own instruments
# a recording of one of these is "a real instrument"; everything made ("own synth") is not
REAL = ("strings.", "zither.", "wind.", "reed.", "lute.", "fiddle.", "guitar.", "piano.", "organ.", "mallet.", "brass.", "latin.",
        "keys.", "epiano.", "rack.")
NEVER_DB = 0.5                                # how far a level may miss its mark before it is said
LOOP_BARS = 4                                 # a take this long is the song being sung, a shorter one a loop
BARE_BARS = 4                                 # the most a build may go without bass before its drop
WRITTEN = ("bass line", "bass line top")      # the tracks the studio writes for "bass_line": the song's own by making
BASS_SR, FMIN, FMAX, QUIET_DB = 4000, 30.0, 250.0, 20.0


def bass_line(material) -> np.ndarray | None:
    """MIDI pitch of the song's bass, one a sixteenth from song bar 1, against the song's tuning; NaN where it rests.
    None where the song has no bass part to read."""
    song = getattr(material, "song", None)
    if song is None or "bass" not in material.parts:
        return None
    import librosa       # deferred: slow to import

    x = song.read("bass", 0, len(song.audio["bass"])).mean(axis=1)
    y = librosa.resample(x.astype(np.float32), orig_sr=song.rate, target_sr=BASS_SR, res_type="soxr_hq")
    hz = librosa.yin(y, fmin=FMIN, fmax=FMAX, sr=BASS_SR, frame_length=512, hop_length=64)
    edges = [int(round(song.at(1 + i / 16) * BASS_SR / song.rate)) for i in range(material.bars * 16 + 1)]
    pieces = [y[max(a, 0):max(b, 0)] for a, b in zip(edges, edges[1:])]
    db = np.array([10 * np.log10(np.mean(p ** 2) + 1e-12) if len(p) else -120.0 for p in pieces])
    gate = np.percentile(db, 95) - QUIET_DB
    out = np.full(len(pieces), np.nan)
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        frames = hz[max(a, 0) // 64:max(b, 0) // 64 + 1]
        if db[i] > gate and len(frames):
            out[i] = 69 + 12 * np.log2(float(np.median(frames)) / 440) - material.cents / 100
    return out


def bass_clip(line: np.ndarray, a: int, b: int) -> list[list]:
    """Song bars ``a`` to ``b`` (not included) of the bass line as a clip's notes [bar, step, length, pitch, velocity]."""
    from .tunes import named

    out: list[list] = []
    for bar in range(b - a):
        row = line[(a - 1 + bar) * 16:(a + bar) * 16]
        step = 0
        while step < len(row):
            if np.isnan(row[step]):
                step += 1
                continue
            end = step + 1
            while end < len(row) and not np.isnan(row[end]) and round(row[end]) == round(row[step]):
                end += 1
            out.append([bar + 1, step + 1, end - step, named(float(round(row[step]))), 0.9])
            step = end
    return out


# ---------------------------------------------------------------- the score, read
def _span(play: dict) -> tuple[float, float]:
    """Where a play stands, in remix bars."""
    if "take" in play:
        a, b = play["take"]
        return play["at"], play["at"] + (b - a) * play.get("stretch", 1)
    return play["from"], play["to"]


def _over(a: float, b: float, x: float, y: float) -> float:
    return max(0.0, min(b, y) - max(a, x))


def _plays(track: dict, a: float, b: float) -> list[dict]:
    return [p for p in track["play"] if _over(*_span(p), a, b) > 1e-9]


def _sound(track: dict):
    return sound_registry.sounds().get(track.get("sound", ""))


def _part(track: dict, score: dict) -> str | None:
    """The part of the song a track plays: its own, or the one its chop is cut from."""
    if "part" in track:
        return track["part"]
    name = track.get("sound", "")
    return (score.get("chops") or {}).get(name[5:], {}).get("part") if name.startswith("chop.") else None


def _role(track: dict, score: dict) -> str:
    if "role" in track:
        return track["role"]
    part = _part(track, score)
    if part is not None:
        return "voice" if part in VOICE_PARTS else "song"
    sound = _sound(track)
    return sound.role if sound else track["sound"].split(".")[0]


def _real(track: dict) -> bool:
    sound = _sound(track)
    return bool(sound) and sound.licence != "own synth" and sound.name.startswith(REAL)


def _moved(points: list, a: float, b: float) -> float:
    """The mean of a level move over bars a to b."""
    if not points:
        return 0.0
    at, value = [p[0] for p in points], [p[1] for p in points]

    def read(bar: float) -> float:
        k = int(np.searchsorted(at, bar, side="right"))
        if k < len(at) and len(points[k]) == 3 and points[k][2] == "hold":
            return value[max(k - 1, 0)]
        return float(np.interp(bar, at, value))

    return float(np.mean([read(x) for x in np.linspace(a, b, 33)[:-1]]))


def _level(track: dict, score: dict, balance: dict, a: float, b: float) -> float:
    bus = next((float(x.get("level", 0)) for x in (score.get("buses") or {}).values() if track["name"] in x["tracks"]), 0.0)
    return balance[_role(track, score)] + float(track.get("level", 0)) + bus + _moved((track.get("moves") or {}).get("level"), a, b)


def _bars(a: float, b: float) -> str:
    return f"bars {a:g} to {b:g}"


def _of_hook(track: dict, play: dict, figure) -> bool:
    """A take whose song bars are, for half of it or more, bars where the figure plays."""
    if figure is None or "take" not in play or track.get("part") in (*VOICE_PARTS, "drums", None):
        return False
    a, b = play["take"]
    return sum(_over(a, b, w, w + figure.bars) for w in figure.where) >= (b - a) / 2


# ---------------------------------------------------------------- what leads a drop
LIGHT_STRIP = [{"kind": "eq", "highpass": 170}, {"kind": "compressor", "ratio": 2}]      # how the recorded hook is treated


def _light(track: dict, score: dict, rules: dict) -> list[str]:
    from .devices_presets import chain_for

    out, said, light = [], f"track {track['name']!r} (the recorded hook)", rules["light"]
    written = track.get("strip")
    chain = written if written is not None else [{"kind": kind, **settings} for kind, settings in chain_for(_role(track, score), score["style"])]
    colour = [d["kind"] for d in chain if d["kind"] in light["never"]]
    if colour and written is None:
        out.append(f"{said}: the usual chain of its role adds {colour[0]}; write its strip: {json.dumps(LIGHT_STRIP)}")
    elif colour:
        out.append(f"{said}: no {colour[0]} on the recording, it turns it into a synth; an \"eq\" with \"highpass\" and light compression")
    for name, bus in (score.get("buses") or {}).items():
        if track["name"] in bus["tracks"] and (there := [d["kind"] for d in bus.get("strip") or [] if d["kind"] in light["never"]]):
            out.append(f"{said}: its bus {name!r} puts {there[0]} on the recording; keep the recording out of that bus")
    if any(d["kind"] == "compressor" and d.get("ratio", 1) > light["most_ratio"] for d in chain):
        out.append(f"{said}: compress the recording 2:1 at most")
    if (deep := (track.get("duck") or {}).get("depth_db", 0)) > light["most_duck_db"]:
        out.append(f"{said}: ducked {deep:g} dB; the recording bears 2 or 3 dB")
    return out


def _drops(score: dict, material, rules: dict, balance: dict) -> list[str]:
    figure, out, taken = material.tunes.get("riff"), [], False
    if figure is not None and figure.part in VOICE_PARTS:
        figure = None
    sure = figure is not None and getattr(material.tunes.get("hook"), "part", "voice") not in VOICE_PARTS
    drops = [s for s in score["sections"] if s["kind"] == "drop"]
    for s in drops:
        a, b = s["from"], s["to"]
        here = [t for t in score["tracks"] if _plays(t, a, b)]
        records = [(t, p) for t in here for p in _plays(t, a, b) if _of_hook(t, p, figure)]
        singer = any(_part(t, score) in VOICE_PARTS for t in here)
        real = any(_real(t) and any("tune" in p for p in _plays(t, a, b)) for t in here)
        synths = [t["name"] for t in here if "sound" in t and _part(t, score) is None and _role(t, score) == "lead" and not _real(t)]
        taken = taken or bool(records)
        if not (records or singer or real):
            said = (f"drop {s['name']!r} ({_bars(a, b)}): nothing of the song leads it. The lead is, in this order: "
                    f"{', then '.join(rules['drop_lead'])} (a recorded instrument, not a made synth)")
            if synths and figure is not None:
                said += f". A synth lead ({', '.join(synths)}) alone is refused for a song whose hook is a played instrument"
            out.append(said + ".")
        for recording, play in records:
            x, y = _span(play)
            if _role(recording, score) == "song" and sum(_over(x, y, u, v) for u, v, _ in _sung(score, s)) >= (y - x) / 2:
                continue                                            # under the singer it is what he stands on, not the lead
            out += _light(recording, score, rules)
            for t in here:
                if "sound" not in t or not _plays(t, x, y) or _part(t, score) is not None:
                    continue
                if _role(t, score) != "lead" and not any("tune" in p for p in t["play"]):
                    continue
                under = _level(recording, score, balance, x, y) - _level(t, score, balance, x, y)
                if under < rules["layer_under_db"] - NEVER_DB:
                    out.append(f"track {t['name']!r} is only {under:g} dB under the recorded hook in {_bars(x, y)}: an instrument over "
                               f"the recording lies about 9 dB under it (write \"level\": {float(t.get('level', 0)) - (9 - under):g})")
    if sure and drops and not taken:
        x = figure.from_
        out.append(f"the song's hook is a played instrument (its recording: song bars {x:g} to {x + figure.bars:g}) and no drop takes it: "
                   "the recording comes first, a loop of the singer or an instrument over it or after it")
    return out


# ---------------------------------------------------------------- under the singer
def _sung(score: dict, s: dict) -> list[tuple[float, float, dict]]:
    """``(from, to, voice track)`` of the singing in a section."""
    return [(max(x, s["from"]), min(y, s["to"]), t) for t in score["tracks"] if _part(t, score) in VOICE_PARTS
            for p in t["play"] for x, y in [_span(p)] if _over(x, y, s["from"], s["to"]) > 1e-9]


def _under(score: dict, material, rules: dict, balance: dict) -> list[str]:
    out, levels = [], rules.get("under_singer_db")
    own = [t for t in score["tracks"] if _part(t, score) in OWN]
    for s in score["sections"]:
        if "new_chords" in rules and s["kind"] not in rules["new_chords"]:
            out += [f"track {t['name']!r} plays in {s['name']!r} ({_bars(s['from'], s['to'])}): new chords and pads only in the drops; "
                    "under the singer stand the song's own instruments" for t in score["tracks"]
                    if "sound" in t and _part(t, score) is None and _role(t, score) in ("chords", "texture") and _plays(t, s["from"], s["to"])]
        if levels is None or s["kind"] in ("drop", "build") or not set(OWN) & set(material.parts):
            continue
        low, high = levels
        for x, y, voice in _sung(score, s):
            there = [t for t in own if _plays(t, x, y)]
            if not there:
                out.append(f"{_bars(x, y)}: the singer has none of the song's own instruments under them (a take of "
                           f"{' or '.join(p for p in OWN if p in material.parts)}, the same song bars as the voice)")
            for t in there:
                diff = _level(voice, score, balance, x, y) - _level(t, score, balance, x, y)
                if not low - NEVER_DB <= diff <= high + NEVER_DB:
                    out.append(f"track {t['name']!r} lies {diff:.0f} dB under the singer; the song's own instruments lie {low:g} to "
                               f"{high:g} dB under (write \"level\": {float(t.get('level', 0)) + diff - (low + high) / 2:.0f})")
    return out


def _agrees(notes: list, bars: int, line: np.ndarray, shifts: set[float]) -> float:
    """How far a clip is the song's bass: four bars of it at a time are held against the passage of the song that fits them
    best, so that a passage may be looped. Of the sixteenths where either sounds, the share where both sound the same note."""
    from .score import midi

    mine = np.full(bars * 16, np.nan)
    for bar, step, length, pitch, *_ in notes:
        a = int((bar - 1) * 16 + round(step - 1))
        mine[a:a + max(1, int(round(length)))] = midi(pitch)
    same, all_ = 0, 0
    for first in range(0, bars, LOOP_BARS):
        piece = mine[first * 16:(first + LOOP_BARS) * 16]
        long = len(piece) // 16
        best = (0.0, 0, int((~np.isnan(piece)).sum()))
        for start in range(len(line) // 16 - long + 1):
            theirs = line[start * 16:(start + long) * 16]
            either = int((~np.isnan(piece) | ~np.isnan(theirs)).sum())
            both = ~np.isnan(piece) & ~np.isnan(theirs)
            for shift in shifts:
                hit = int((np.abs((piece[both] - theirs[both] - shift + 6) % 12 - 6) < 0.6).sum())
                if either and hit / either > best[0]:
                    best = (hit / either, hit, either)
        same, all_ = same + best[1], all_ + best[2]
    return same / max(all_, 1)


def _bass(score: dict, material, rules: dict, line: np.ndarray | None) -> list[str]:
    out = []
    shifts = {0.0} | {float(p.get("pitch", 0)) for t in score["tracks"] if _part(t, score) in VOICE_PARTS for p in t["play"] if "take" in p}
    for t in score["tracks"]:
        if "sound" not in t or _part(t, score) is not None or _role(t, score) != "bass" or t["name"] in WRITTEN:
            continue
        for p in t["play"]:
            where = f"track {t['name']!r} ({_bars(*_span(p))})"
            if "tune" in p and getattr(material.tunes.get(p["tune"]), "part", None) != "bass":
                out.append(f"{where} is not the song's bass line: the tune {p['tune']!r} was not read on the bass")
            elif "notes" in p and line is not None:
                share = _agrees(p["notes"], p["bars"], line, shifts)
                if share < rules["bass_line_match"]:
                    out.append(f"{where} is not the song's bass line: the nearest passage of the song agrees on {share:.0%} of it. "
                               "Write the song's own bass, its rests too, or take the bass part")
    return out


def _bass_with_beat(score: dict) -> list[str]:
    """The low end runs under a beat and under the singer (DJAI-711; the released remix of store 66 holds it through the sung
    part and the build and takes it away only in the last bar). A mix-in or mix-out without the singer is left out, as the
    check on the sound leaves it; a build may lose it for its last bars; a section's "why" naming it ("no bass") excuses it.
    A score with ``"bass_line": true`` has it written for it."""
    if score.get("bass_line"):
        return []
    out = []

    def bass(a: float, b: float) -> bool:
        return any((_role(t, score) == "bass" or t.get("part") == "bass") and _plays(t, a, b) for t in score["tracks"])

    for s in score["sections"]:
        a, b, why = s["from"], s["to"], str(s.get("why", "")).lower()
        sung = bool(_sung(score, s))
        if "no bass" in why or "no low end" in why or (s["kind"] in ("intro", "outro") and not sung):
            continue
        here = f"{s['name']!r} ({_bars(a, b)})"
        if s["kind"] == "build":
            if b - a > BARE_BARS and not bass(a, b - BARE_BARS):
                out.append(f"{here}: a build of more than {BARE_BARS} bars keeps its bass until the last {BARE_BARS}")
            continue
        beat = any(_role(t, score) == "kick" and _plays(t, a, b) for t in score["tracks"])
        if (beat or sung) and not bass(a, b):
            out.append(f"{here} has {'a beat' if beat else 'the singer'} and no bass: the low end runs through, lighter under the singer "
                       "(write \"bass_line\": true, or say \"no bass\" and why in the section's \"why\")")
    return out


# ---------------------------------------------------------------- the form
def _form(score: dict, material, rules: dict) -> list[str]:
    out = []
    voice = sorted(((p["at"], p, t) for t in score["tracks"] if _part(t, score) in VOICE_PARTS for p in t["play"] if "take" in p),
                   key=lambda x: x[0])
    whole = [(at, p["take"]) for at, p, _ in voice if p["take"][1] - p["take"][0] >= LOOP_BARS
             and not any(s["kind"] in ("drop", "build") and s["from"] <= at < s["to"] for s in score["sections"])]
    for (_, before), (at, after) in zip(whole, whole[1:]):
        if after[0] < before[0]:
            out.append(f"remix bar {at:g} goes back to song bar {after[0]:g} after bar {before[0]:g}: keep the song's order")
    builds = [s for s in score["sections"] if s["kind"] == "build"]
    sizes = rules.get("build_bars")
    if sizes is None:
        builds, allowed = [], ""
    else:
        allowed = f"{', '.join(map(str, sizes[:-1]))} or {sizes[-1]}" if len(sizes) > 1 else str(sizes[0])
    if sizes and not builds:
        out.append(f"the score has no build: a drop comes out of one, of {allowed} bars")
    for s in builds:
        a, b = s["from"], s["to"]
        here = f"the build ({_bars(a, b)})"
        if b - a not in sizes:
            out.append(f"{here}: a build is of {allowed} bars")
        takes = [p for _, p, _ in voice if _over(*_span(p), a, b) > 1e-9]
        starts = [p["take"][0] for p in takes]
        if len(starts) != len(set(starts)):                          # the singer is looped: then cut shorter and shorter
            cuts = {round((p["take"][1] - p["take"][0]) * 4 * p.get("stretch", 1), 3) for p in takes}
            if not any({round(x / 2, 3), round(x / 4, 3)} <= cuts for x in cuts):
                out.append(f"{here}: cut the singer's loop to a half, a quarter and an eighth (takes of 2, 1 and 0.5 beats, say); "
                           f"it has takes of {', '.join(f'{c:g}' for c in sorted(cuts))} beats")
        singer = {t["name"] for t in score["tracks"] if _part(t, score) in VOICE_PARTS}
        if not any(f["kind"] == "silence" and set(f.get("but") or []) <= singer and abs(f["to"] - b) < 0.01
                   and 0.25 - 0.05 <= f["to"] - f["from"] <= 1 for f in score.get("fx") or []):
            out.append(f"{here}: end it in a hole of a beat to a bar, an fx \"silence\" from {b - 0.5:g} to {b:g}")
    if (kept := getattr(material, "kept", None)) and "lines_kept" in rules:
        share = kept([p["take"] for _, p, _ in voice])["lines"]
        if share < rules["lines_kept"]:
            out.append(f"the remix keeps {share:.0%} of the song's distinct lines; at least {rules['lines_kept']:.0%}")
    return out


def _chosen(score: dict, material) -> list[str]:
    """A style that is not among the three that suit the song needs its reason."""
    if score.get("why"):
        return []
    try:
        found = styles.suits(material)
    except (AttributeError, KeyError, TypeError, ValueError):       # a song that cannot be read for it: nothing is said
        return []
    three = [x["name"] for x in found["suits"]]
    if score["style"] in three:
        return []
    return [f"style {score['style']!r} is not among the styles that suit this song ({', '.join(three)}): choose one of them, or say why "
            "in the score's \"why\""]


def faults(score: dict, material, line: np.ndarray | None = None) -> list[str]:
    """What breaks the rules of the score's style, and a section with nothing of its own (``forms.faults``, any style), in
    words; each said once. ``line``: the bass line when it is read already."""
    out = forms.faults(score)
    if not score.get("style"):
        return out
    out += _chosen(score, material)
    style = styles.style(score["style"], score.get("variant"))
    rules = style.rules
    if not rules:
        return out
    if "drop_lead" in rules:
        out += _drops(score, material, rules, style.balance)
    out += _under(score, material, rules, style.balance)
    if "bass_line_match" in rules:
        out += _bass(score, material, rules, bass_line(material) if line is None else line)
    if rules.get("bass_with_beat"):
        out += _bass_with_beat(score)
    out += _form(score, material, rules)
    return list(dict.fromkeys(out))
