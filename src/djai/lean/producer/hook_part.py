"""Where a drop or a hook section has no recording of the hook, the part that is written there instead (DJAI-683).

``write(material, plan, score)`` adds the tracks to the score and says what it did. In this order:

1. the song's own notes of the hook, as they were read, on the recorded instrument ``instrument_fit`` names, where the notes
   are surely read;
2. else the singer's own hook (the recording, looped), else the best voice loop; only audio that holds no old drums;
3. else a plain sentence: nothing leads there.

The level is not written: ``lead_level`` measures it on the render. Nothing here was judged by ear."""
from __future__ import annotations

import math

from . import instrument_fit, sound_registry, styles
from . import score as scores

LEAST_BARS = 1.0                           # less than a bar with no melody is the air before a drop, not a hole
LATE_BARS = 0.125                          # a hole that begins this little after a place on the grid is filled from that place
SINGER_LEADS = ("verses", "more", "hook-lines")
ON_INSTRUMENT, SUNG = "hook on an instrument", "sung hook again"


def surely(material) -> str:
    """"" where the hook's notes are surely read, else why not."""
    figure = material.figure
    if not figure or "riff" not in material.tunes:
        return "no figure on an instrument was read"
    if figure["part"] != "melody":
        return f"the only figure read is the {figure['part']}'s"
    if figure["state"] != "sure":
        return f"the figure's notes are not surely read ({figure['agree']:.0%} of its passes agree on them)"
    return ""


def _bar(x: float) -> float | int:
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 3)


def _sounds_a_tune(track: dict) -> bool:
    known = sound_registry.sounds().get(track.get("sound", ""))
    return (track.get("role") or (known.role if known else None)) == "lead"


def _melody(score: dict) -> list[tuple[float, float]]:
    """Where the score already has the song's tune: a take of its instruments, or a lead playing one."""
    spans = []
    for track in score["tracks"]:
        for play in track.get("play") or []:
            if "take" in play and track.get("part") in ("melody", "music"):
                a, b = play["take"]
                spans.append((play["at"], play["at"] + (b - a) * play.get("stretch", 1)))
            elif "sound" in track and _sounds_a_tune(track) and any(k in play for k in ("tune", "hook", "under", "notes")):
                spans.append((play["from"], play["to"]))
    return sorted(spans)


def _holes(section: dict, melody: list) -> list[tuple[float, float]]:
    at, end, out = section["from"], section["to"], []
    for a, b in [*melody, (end, end)]:
        if min(a, end) - at >= LEAST_BARS - 1e-6:
            out.append((at, min(a, end)))
        at = max(at, min(b, end))
    return out


def _wants_the_hook(section: dict) -> bool:
    if section.get("voice") in SINGER_LEADS:
        return False
    return (section["kind"] == "drop" or "lead" in section["plays"]
            or any("recorded instrument" in line for line in section.get("instead", [])))


def _instrument(material, score: dict, wanted: dict | None = None) -> tuple[str, dict, int]:
    """``(sound, the track's values, octave)``. ``instrument_fit``'s first; where the style's own list is given (``wanted``:
    ``sounds`` in its order, ``octave`` the register it allows), the first on it that the fit names, else the first that is
    ready, and the octave held inside the register. Where neither answers: the first ready sound the style file lists."""
    known = sound_registry.sounds()
    found = instrument_fit.best(material, most=len(known)) if wanted else instrument_fit.best(material)
    low, high = (wanted or {}).get("octave") or (-2, 2)
    held = lambda octave: min(max(octave, low), high)
    if wanted:
        fitting = {row["sound"]: row for row in found}
        if name := next((n for n in wanted["sounds"] if n in fitting), None):
            return name, fitting[name]["values"], held(fitting[name]["octave"])
        if name := next((n for n in wanted["sounds"] if n in known and known[n].ready()), None):
            return name, {}, held(0)
    if found:
        return found[0]["sound"], found[0]["values"], held(found[0]["octave"])
    table = styles.style(score["style"], score.get("variant"))
    names = (instrument_fit.arabic(material) and table.hook.get("arabic")) or table.hook.get("recorded") or table.hook.get("sounds", [])
    return next((n for n in names if n in known and known[n].ready()), scores.USUAL_NOTES["lead"]), {}, 0


def _voice(material) -> tuple[float, float, str] | None:
    """``(from, to, what)`` of the singer's own recording that can carry a drop: the sung hook, else the best loop."""
    wanted = []
    if (hook := material.tunes.get("sung")) is not None and hook.part == "voice":
        wanted.append((float(hook.from_), float(hook.from_) + float(hook.bars), "the singer's own hook"))
    loops = sorted((x for x in material.loops if x.get("strength", 0) > 0),
                   key=lambda x: (not x.get("clean_start"), not x.get("clean_end"), -x["strength"]))
    wanted += [(float(x["bar"]), float(x["bar"] + x["bars"]), "a loop of the singer") for x in loops]
    if "voice" not in material.parts:
        return None
    for a, b, what in wanted:
        if clean := material.clean_take("voice", a, b):
            return clean[0], clean[1], what
    return None


def _on_grid(start: float, place: float = 0.0) -> float:
    """The first bar at or just before ``start`` (plus ``place`` inside the bar) from which a part may come in."""
    return math.ceil(start - place - LATE_BARS - 1e-6) + place


def _looped(a: float, b: float, start: float, end: float) -> list[dict]:
    """Takes of song bars a to b, one after the other from remix bar start to end, each in its own place in the bar."""
    size, at, out = b - a, _on_grid(start, a % 1), []
    while at < end - 1e-6:
        out.append({"take": [_bar(a), _bar(a + min(size, end - at))], "at": _bar(at)})
        at += math.ceil(size - 1e-6)
    return out


def _add(score: dict, track: dict) -> str:
    taken, name, k = {t["name"] for t in score["tracks"]}, track["name"], 2
    while name in taken:
        name, k = f"{track['name']} {k}", k + 1
    score["tracks"].append({**track, "name": name})
    return name


def write(material, plan: dict, score: dict, wanted: dict | None = None) -> list[tuple[str, str, list[str]]]:
    """Fills every hole of a drop or hook section; ``[(what, why, [track names])]``, one line a section that had one.
    ``wanted``: the style's instruments and register, as ``_instrument`` takes them."""
    melody, not_sure = _melody(score), surely(material)
    bare = [(s, holes) for s in plan["sections"] if _wants_the_hook(s) and (holes := _holes(s, melody))]
    if not bare:
        return []
    said, plays, voice = [], {}, None if not not_sure else _voice(material)
    if not not_sure:
        sound, values, octave = _instrument(material, score, wanted)
    for section, holes in bare:
        what = f"hook part {section['name']}"
        bars = ", ".join(f"{_bar(a)}-{_bar(b)}" for a, b in holes)
        if not not_sure:
            key, why = ON_INSTRUMENT, f"bars {bars}: no recording of the hook there; {sound} plays the song's own notes of it"
            plays.setdefault(key, []).extend({"tune": "riff", "octave": octave, "from": _bar(_on_grid(a)), "to": _bar(b)}
                                             for a, b in holes)                  # the figure's bar 1 falls on a bar
        elif voice:
            key, why = SUNG, f"bars {bars}: no recording of the hook there and {not_sure}; {voice[2]} carries it"
            plays.setdefault(key, []).extend(p for a, b in holes for p in _looped(voice[0], voice[1], a, b))
        else:
            key, why = None, (f"bars {bars}: no recording of the hook there, {not_sure}, and no clean sung hook or voice loop: "
                              "nothing leads there")
        said.append((what, why, key))
    names = {}
    if ON_INSTRUMENT in plays:
        track = {"name": ON_INSTRUMENT, "sound": sound, "role": "lead", "play": plays[ON_INSTRUMENT]}
        names[ON_INSTRUMENT] = _add(score, {**track, **({"values": dict(values)} if values else {})})
    if SUNG in plays:
        names[SUNG] = _add(score, {"name": SUNG, "part": "voice", "role": "voice", "play": plays[SUNG]})
    return [(what, why, [names[key]] if key else []) for what, why, key in said]
