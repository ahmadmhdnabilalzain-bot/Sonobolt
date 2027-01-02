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

from . import doubling, forms, sound_registry, styles

VOICE_PARTS = ("voice", "lead", "backing")
OWN = ("music", "melody")                     # the song's own instruments
# a recording of one of these is "a real instrument"; everything made ("own synth") is not
REAL = ("strings.", "zither.", "wind.", "reed.", "lute.", "fiddle.", "guitar.", "piano.", "organ.", "mallet.", "brass.", "latin.",
        "keys.", "epiano.", "rack.")
NEVER_DB = 0.5                                # how far a level may miss its mark before it is said
LOOP_BARS = 4                                 # a take this long is the song being sung, a shorter one a loop
LATER_THAN_ANY = 16                           # bars beyond the latest release's first drop before it is a fault
HOLE_MOST = 1.0                               # bars of silence before a drop at most; none is asked
TONES_SHARE = 0.75                            # of a pad's note time on the song's own chord for it to be the song's harmony
BASS_SR, FMIN, FMAX, QUIET_DB = 4000, 30.0, 250.0, 20.0


def bass_line(material) -> np.ndarray | None:
    """``_bass_read`` of the song, made once a run for its files (the pitch of a whole bass takes seconds); a copy each
    time."""
    held = forms.run_cache(material)
    if "bass line" not in held:
        held["bass line"] = _bass_read(material)
    got = held["bass line"]
    return None if got is None else got.copy()


def _bass_read(material) -> np.ndarray | None:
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
    if "rhythm" in track:                   # a hand-drum layer, written out when the studio plays
        return "percussion"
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


def _of_hook(track: dict, score: dict, material, play: dict, figure) -> bool:
    """A take whose song bars are, for half of it or more, bars where the figure plays or, on a lead track, bars where a
    recording can lead (``material.hook_places("record")``: the song's instruments alone)."""
    if "take" not in play or track.get("part") in (*VOICE_PARTS, "drums", None):
        return False
    a, b = play["take"]
    spans = [] if figure is None else [(w, w + figure.bars) for w in figure.where]
    places = getattr(material, "hook_places", None)
    if places is not None and _role(track, score) == "lead":
        spans += [(x, y) for x, y, *_ in places("record")]
    covered, end = 0.0, a
    for x, y in sorted(spans):
        covered, end = covered + max(0.0, min(y, b) - max(x, end)), max(end, min(y, b))
    return b > a and covered >= (b - a) / 2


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


LEAD_GAP_BARS = 1.0         # no longer than this goes by in a drop with nothing leading, the drop's last bar excepted
ONE_BARS = 0.25             # the lead is there on the drop's first beat (or from before it)


def _led(score: dict, material) -> list[tuple[float, float]]:
    """Where something leads: the singer singing (the song's phrases under his takes), a chop, a recording or an instrument that
    leads or plays the song's tune."""
    phrases = sorted(getattr(material, "phrases", None) or [])
    out = []
    for t in score["tracks"]:
        sings, lead = _sings(t, score), _role(t, score) == "lead"
        for p in t.get("play") or []:
            if "take" in p:
                if not (sings or lead):
                    continue
                a, b = p["take"]
                heard = [(max(a, x), min(b, y)) for x, y in phrases if min(b, y) > max(a, x)] if sings and phrases else [(a, b)]
                out += [(p["at"] + (x - a) * p.get("stretch", 1), p["at"] + (y - a) * p.get("stretch", 1)) for x, y in heard]
            elif lead or str(t.get("sound", "")).startswith("chop.") or "tune" in p or "hook" in p:
                out.append((p["from"], p["to"]))
    return sorted(out)


def _lead_gaps(score: dict, material) -> list[str]:
    """A drop (the sections of kind "drop" in a row) starts with a lead and never goes more than a bar without one."""
    runs, before = [], None
    for s in score["sections"]:
        if s["kind"] == "drop":
            if before == "drop":
                runs[-1][1] = s["to"]
            else:
                runs.append([s["from"], s["to"], s["name"]])
        before = s["kind"]
    led, out = _led(score, material), []
    for a, b, name in runs:
        if not any(x <= a + ONE_BARS and y > a + 1e-6 for x, y in led):
            out.append(f"drop {name!r}: nothing leads on its first beat (bar {a:g}); the line, the chop or the riff starts there")
        at = a
        for x, y in led + [(b, b)]:
            end = min(x, b - 1)
            if end - at > LEAD_GAP_BARS + 1e-6:
                out.append(f"drop {name!r}: nothing leads from bar {at:g} to {end:g}, more than a bar; the singer, a chop or an "
                           "instrument answering him goes there")
            at = max(at, y)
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
        records = [(t, p) for t in here for p in _plays(t, a, b) if _of_hook(t, score, material, p, figure)]
        singer = any(_sings(t, score) for t in here)
        real = any(_real(t) and any("tune" in p or p.get("hook") == "lead" for p in _plays(t, a, b)) for t in here)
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
                if all("under" in p for p in _plays(t, x, y)):  # a doubling: the renderer sets it under its take itself
                    under = doubling.UNDER_DB - float(t.get("level", 0))
                else:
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
def _cut(track: dict) -> float:
    """The highest high-pass its strip's equaliser lays on a track, Hz."""
    return max((float(d.get("highpass", 0)) for d in track.get("strip") or [] if d.get("kind") == "eq"), default=0.0)


def _sings(track: dict, score: dict) -> bool:
    """Whether a track is the singer: a take of the voice, or a chop of two bars of their line or more. A shorter chop is an
    instrument made of the voice, and so is one played as colour ("texture", "fx")."""
    if _part(track, score) not in VOICE_PARTS or _role(track, score) in ("texture", "fx"):
        return False
    return "part" in track or (score.get("chops") or {}).get(track.get("sound", "")[5:], {}).get("beats", 8) >= 8


def _sung(score: dict, s: dict) -> list[tuple[float, float, dict]]:
    """``(from, to, voice track)`` of the singing in a section (``_sings``)."""
    return [(max(x, s["from"]), min(y, s["to"]), t) for t in score["tracks"] if _sings(t, score) for p in t["play"] for x, y in [_span(p)] if _over(x, y, s["from"], s["to"]) > 1e-9]


def _song_chord(score: dict, material, bar: float) -> tuple[int, set[int]] | None:
    """``(root, tones)`` of the song's own chord at remix ``bar``: at the song bar a take puts there (the singer's first), else
    the one the last take before it would have reached. None where that cannot be said."""
    from .pattern_tools import _chord

    takes = [(p, _part(t, score) not in VOICE_PARTS) for t in score["tracks"] if t.get("part") not in (None, "drums")
             for p in t["play"] if "take" in p]
    over = sorted((other, k) for k, (p, other) in enumerate(takes) if _span(p)[0] <= bar < _span(p)[1])
    before = sorted((_span(p)[1], -other, k) for k, (p, other) in enumerate(takes) if _span(p)[1] <= bar)
    if not (over or before):
        return None
    play = takes[over[0][1] if over else before[-1][2]][0]
    x, y = _span(play)
    at = play["take"][0] + (bar - x) / play.get("stretch", 1) if over else play["take"][1] + (bar - y)
    chords = sorted(getattr(material, "chords", None) or [], key=lambda c: c[0])
    name = next((n for where, n in reversed(chords) if where <= at + 0.05), chords[0][1] if chords else None)
    try:
        root, intervals, low = _chord(name)
    except (AttributeError, TypeError, ValueError):
        return None
    shift = int(round(play.get("pitch", 0)))
    bottom = root if low is None else low
    return (bottom + shift) % 12, {(root + i + shift) % 12 for i in intervals} | {(bottom + shift) % 12}


def _on_song_chords(track: dict, score: dict, material, a: float, b: float, root: bool = False) -> bool:
    """Whether a new chord or pad track, in bars a to b, plays the chords the song itself has there (no new harmony);
    ``root``: whether a low track holds their roots."""
    from .score import midi

    good, long = 0.0, 0.0
    for play in _plays(track, a, b):
        if "notes" not in play:
            return False
        for turn in range(int(np.ceil((play["to"] - play["from"]) / play["bars"]))):
            for bar, step, length, pitch, *_ in play["notes"]:
                at = play["from"] + turn * play["bars"] + bar - 1 + (step - 1) / 16
                if not a <= at < min(b, play["to"]):
                    continue
                chord = _song_chord(score, material, at)
                if chord is None:
                    return False
                long += length
                good += length * (int(round(midi(pitch))) % 12 in ({chord[0]} if root else chord[1]))
    return bool(long) and good >= TONES_SHARE * long


def _build_layers(score: dict, most: int) -> list[str]:
    """A build holds at most ``most`` tonal layers of ours at a time: chords, a pad, the riff. The song's own takes and a
    doubling under one are not counted."""
    ours = [t for t in score["tracks"] if "sound" in t and _part(t, score) is None and _role(t, score) in ("chords", "texture", "lead")]
    out = []
    for s in score["sections"]:
        if s["kind"] != "build":
            continue
        spans = [(t["name"], max(x, s["from"]), min(y, s["to"])) for t in ours for p in _plays(t, s["from"], s["to"])
                 if ("notes" in p or "tune" in p) and "under" not in p for x, y in [_span(p)]]
        points = sorted({v for _, x, y in spans for v in (x, y)})
        for a, b in zip(points, points[1:]):
            together = sorted({name for name, x, y in spans if x <= a + 1e-9 and y >= b - 1e-9})
            if len(together) > most:
                out.append(f"{' and '.join(repr(n) for n in together)} play together in {s['name']!r} ({_bars(a, b)}): one tonal layer "
                           "in a build (chords, a pad or the riff), never two at once")
                break
    return out


def _the_take_under(material, voice: dict, x: float, y: float) -> str:
    """The very track that cures the singer standing bare from remix bar ``x`` to ``y``, written as the score holds it: the
    song's instruments at the song bars they sing, where the material has a clean take of them; else "" (a pad then, whose
    sound is the producer's choice)."""
    play = next((p for p in voice["play"] if "take" in p and _over(*_span(p), x, y) > 1e-9), None)
    part = next((p for p in OWN if p in material.parts), None)
    if play is None or part is None or not hasattr(material, "clean_take"):
        return ""
    stretch = play.get("stretch", 1)
    a = play["take"][0] + (x - play["at"]) / stretch
    got = material.clean_take(part, a, a + (y - x) / stretch)
    if not got:
        return ""
    take = {"take": [forms._tidy(got[0]), forms._tidy(got[1])], "at": forms._tidy(x), **({"stretch": stretch} if stretch != 1 else {})}
    return f". Write: add {json.dumps({'name': 'song under him', 'part': part, 'play': [take]})}"


def _under(score: dict, material, rules: dict, balance: dict) -> list[str]:
    out, levels = [], rules.get("under_singer_db")
    own = [t for t in score["tracks"] if _part(t, score) in OWN]
    new = [t for t in score["tracks"] if "sound" in t and _part(t, score) is None and _role(t, score) in ("chords", "texture")]
    for s in score["sections"]:
        # new harmony only in the drops; a build may carry the song's own chords, and so may a pad where no take stands
        if "new_chords" in rules and s["kind"] not in rules["new_chords"]:
            for t in new:
                a, b = s["from"], s["to"]
                if not _plays(t, a, b):
                    continue
                # bare where the pad stands: no take of the song sounds under any of its clips there (a take left out for its
                # old drums leaves a gap in a section that has others)
                spans = [(max(x, a), min(y, b)) for x, y in map(_span, _plays(t, a, b))]
                bare = s["kind"] == "build" or not any(_plays(o, x, y) for o in own for x, y in spans) or any(
                    _cut(o) >= forms.CARRIED_FROM and _plays(o, a, b) for o in own)            # a pad carries what was cut
                if not (bare and _on_song_chords(t, score, material, a, b)):
                    out.append(f"track {t['name']!r} plays in {s['name']!r} ({_bars(a, b)}): new harmony only in the drops. A build, or a "
                               "section where no take of the song is clean, may hold the chords the song itself has at that place")
        if levels is None or s["kind"] in ("drop", "build") or not set(OWN) & set(material.parts):
            continue
        low, high = levels
        for x, y, voice in _sung(score, s):
            there = [t for t in own if _plays(t, x, y)]
            if not there and not any(_plays(t, x, y) and _on_song_chords(t, score, material, x, y) for t in new):
                out.append(f"{_bars(x, y)}: the singer has none of the song's own instruments under them (a take of "
                           f"{' or '.join(p for p in OWN if p in material.parts)}, the same song bars as the voice; where none is clean, "
                           f"a pad on the song's chords){_the_take_under(material, voice, x, y)}")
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
    from .bass_line import OWN as WRITTEN       # the tracks that tool writes, the song's own by making (deferred: a cycle)

    out = []
    shifts = {0.0} | {float(p.get("pitch", 0)) for t in score["tracks"] if _part(t, score) in VOICE_PARTS for p in t["play"] if "take" in p}
    for t in score["tracks"]:
        if "sound" not in t or _part(t, score) is not None or _role(t, score) != "bass" or t["name"] in WRITTEN:
            continue
        for p in t["play"]:
            x, y = _span(p)
            if any(s["kind"] == "build" and s["from"] <= x and y <= s["to"] for s in score["sections"]) and _on_song_chords(
                    {**t, "play": [p]}, score, material, x, y, root=True):
                continue                            # a build's held root is the song's harmony, not a bass line
            where = f"track {t['name']!r} ({_bars(x, y)})"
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
    part). Builds are left out (released remixes take the bass away for 2 to 30 bars before a drop), and so is a mix-in or
    mix-out without the singer, as the check on the sound leaves it; a section's "why" naming it ("no bass") excuses it.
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
        if s["kind"] == "build":                    # its bass leaves early, late or stays: the producer's choice
            continue
        beat = any(_role(t, score) == "kick" and _plays(t, a, b) for t in score["tracks"])
        if (beat or sung) and not bass(a, b):
            out.append(f"{here} has {'a beat' if beat else 'the singer'} and no bass: the low end runs through, lighter under the singer "
                       "(write \"bass_line\": true, or say \"no bass\" and why in the section's \"why\")")
    return out


# ---------------------------------------------------------------- the form
def _hits_in(play: dict, a: float, b: float) -> int:
    """How many strokes, notes or takes a play begins in remix bars a to b."""
    if "take" in play:
        return int(a <= play["at"] < b)
    x, y = max(a, play["from"]), min(b, play["to"])
    if y <= x:
        return 0
    if "pattern" in play:
        rows = play["pattern"].split("|")
        return sum(1 for bar in range(int(x), int(np.ceil(y)))
                   for k, c in enumerate(rows[(bar - int(play["from"])) % len(rows)]) if c != "." and x <= bar + k / len(rows[0]) < y)
    events, size = play.get("notes") or play.get("hits") or [], play.get("bars", 1)
    return sum(1 for turn in range(int(np.ceil((play["to"] - play["from"]) / size)))
               for e in events if x <= play["from"] + turn * size + e[0] - 1 + (e[1] - 1) / 16 < y)


def _growing(score: dict, a: float, b: float, sends: dict) -> tuple[set[str], bool]:
    """``(the kinds of things that grow over a build, whether anything in it has a room, hall or echo)``, read from the score
    and from the marks of the build tool where it wrote them."""
    grows, wet, middle = set(), False, (a + b) / 2
    for fx in score.get("fx") or []:
        x = fx.get("from", fx.get("at"))
        if fx["kind"] in ("riser", "snare_roll", "reverse") and x is not None and x < b and fx.get("to", x) >= a:
            grows.add({"snare_roll": "roll"}.get(fx["kind"], fx["kind"]))
    for t in score["tracks"]:
        plays = _plays(t, a, b)
        if not plays:
            continue
        early, late = sum(_hits_in(p, a, middle) for p in plays), sum(_hits_in(p, middle, b) for p in plays)
        if late > 1.25 * early and late - early >= 2:
            grows.add("hits that crowd")
        if any(len(h) == 4 and h[3] > 0 for p in plays for h in p.get("hits") or []):
            grows.add("climb")
        takes = [p["take"][1] - p["take"][0] for p in sorted((p for p in plays if "take" in p), key=lambda p: p["at"])]
        if len(takes) > 2 and takes[-1] <= takes[0] / 2:
            grows.add("loop cut shorter")
        own = t["sends"] if "sends" in t else sends.get(_role(t, score), {})       # as the desk sends it
        wet |= any(v > -40 for k, v in (own or {}).items() if k in ("room", "hall", "echo"))
        for what, points in (t.get("moves") or {}).items():
            first, last = forms._moved(points, a), forms._moved(points, b - 0.01)
            if first is None or last is None:
                continue
            if what in ("room", "hall", "echo"):
                wet = True
                if last > first + 3:
                    grows.add("room that grows")
            elif (what in ("highpass", "lowpass") and last > first * 1.3) or (what == "level" and last > first + 1) or (
                    what == "width" and last > first + 0.15) or (what.startswith("values.") and last > first):
                grows.add(f"{what.removeprefix('values.')} move")
    try:
        from . import buildups
    except ImportError:
        buildups = None
    for made in buildups.builds_in(score) if hasattr(buildups, "builds_in") else []:
        if a <= made["from"] < b:
            found = set(made["ingredients"])
            grows |= {w.replace("_", " ") for w in found if not w.startswith("lows_")}
            wet |= bool(found & {"growing_room", "echo_throw", "reverse_voice"})
    return grows, wet


def _form(score: dict, material, rules: dict, sends: dict) -> list[str]:
    out = []
    voice = sorted(((p["at"], p, t) for t in score["tracks"] if _part(t, score) in VOICE_PARTS for p in t["play"] if "take" in p),
                   key=lambda x: x[0])
    # the song's order is counted from after the hook a form opens on, which its name tells (``forms.OPENING``)
    first = next((s for s in score["sections"] if s["kind"] != "intro"), None)
    opening = first if first and first.get("name") == forms.OPENING else None
    chorus = [(s["from"], s["to"]) for s in getattr(material, "sections", []) if s["kind"] == "chorus"]
    at_bar = lambda x: next((s for s in score["sections"] if s["from"] <= x < s["to"]), {})
    whole = [(at, p["take"]) for at, p, _ in voice if p["take"][1] - p["take"][0] >= LOOP_BARS
             and at_bar(at).get("kind") not in ("drop", "build") and not (opening and opening["from"] <= at < opening["to"])]
    last = None
    for at, (a, b) in whole:
        if last is not None and a < last:
            if str(at_bar(at).get("name")).startswith(("hook", "chorus")) and any(x - 0.5 <= a and b <= y + 0.5 for x, y in chorus):
                continue                    # the chorus again, where the form calls it one: the order goes on from before it
            out.append(f"remix bar {at:g} goes back to song bar {a:g} after bar {last:g}: keep the song's order")
        last = a
    least = rules.get("build_least_bars")
    drop = next((s["from"] for s in score["sections"] if s["kind"] == "drop"), None)
    if (latest := rules.get("first_drop_latest")) and drop is not None:
        intro = 0
        for s in score["sections"]:
            if s["kind"] != "intro":
                break
            intro += s["to"] - s["from"]
        if (after := drop - 1 - intro) > latest + LATER_THAN_ANY:
            out.append(f"the first drop comes {after:g} bars after the intro; in seven released remixes it comes 8 to {latest:g} after theirs, "
                       f"and more than {latest + LATER_THAN_ANY:g} is refused")
    builds = [s for s in score["sections"] if s["kind"] == "build"]
    if least and not builds:
        out.append(f"the score has no build: a drop comes out of one, of {least:g} bars or more")
    for s in builds:
        a, b = s["from"], s["to"]
        here = f"the build ({_bars(a, b)})"
        if least and b - a < least:
            out.append(f"{here}: a build is of {least:g} bars or more")
        if needed := rules.get("build_growing"):
            grows, wet = _growing(score, a, b, sends)
            if len(grows) < needed:
                out.append(f"{here}: a build holds at least {'three' if needed == 3 else f'{needed:g}'} things that grow (a riser, a roll "
                           "or hits that crowd, a climb, a filter or level move, a room that grows, a loop cut shorter); it has: "
                           f"{', '.join(sorted(grows)) or 'none'}")
            if not wet:
                out.append(f"{here} is dry: give something in it a room, hall or echo (\"sends\" or a move)")
        if any(f["kind"] == "silence" and f["from"] < b and f["to"] > a and f["to"] - f["from"] > HOLE_MOST + 1e-6
               for f in score.get("fx") or []):
            out.append(f"{here}: a hole before a drop is a bar at most")
    if "lines_kept" in rules and (share := forms.kept_share(material, [p["take"] for _, p, _ in voice])) is not None:
        if share < rules["lines_kept"]:
            out.append(f"the remix keeps {share:.0%} of the song's singing (sung seconds, a line that comes back once); at least "
                       f"{rules['lines_kept']:.0%}")
    return out


def _others(score: dict, material) -> list[str]:
    """The three styles that suit the song, where the score's is not one of them; else []."""
    try:
        found = styles.suits(material)
    except (AttributeError, KeyError, TypeError, ValueError):       # a song that cannot be read for it: nothing is said
        return []
    three = [x["name"] for x in found["suits"]]
    return [] if score["style"] in three else three


def _chosen(score: dict, material) -> list[str]:
    """A style of the producer's own choice that is not among the three that suit the song needs its reason; one that was
    asked for ("asked" in the score says by whom) is no fault (``remarks``)."""
    if score.get("why") or score.get("asked") or not (three := _others(score, material)):
        return []
    return [f"style {score['style']!r} is not among the styles that suit this song ({', '.join(three)}): choose one of them, or say why "
            "in the score's \"why\""]


def remarks(score: dict, material) -> list[str]:
    """What is worth saying of the score's style and breaks no rule."""
    if not (score.get("style") and score.get("asked")) or not (three := _others(score, material)):
        return []
    return [f"style {score['style']!r} was asked for by {score['asked']}: it is written as asked. By this song the studio would have "
            f"taken {', '.join(three)}"]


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
        out += _lead_gaps(score, material)
    out += _under(score, material, rules, style.balance)
    if "build_tonal_layers" in rules:
        out += _build_layers(score, rules["build_tonal_layers"])
    if "bass_line_match" in rules:
        out += _bass(score, material, rules, bass_line(material) if line is None else line)
    if rules.get("bass_with_beat"):
        out += _bass_with_beat(score)
    out += _form(score, material, rules, style.sends)
    return list(dict.fromkeys(out))
