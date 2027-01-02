"""Where a drop or a hook section has no recording of the hook, the part that is written there instead (DJAI-683).

``write(material, plan, score)`` adds the tracks to the score and says what it did. The ways, in this order:

1. the song's own notes of the instrument figure, on the recorded instrument, where they are surely read;
2. the singer's hook PLAYED by the instrument, where its notes are surely read (``tunes.sure_line``);
3. the singer's own hook (the recording, looped), else the best voice loop; only audio that holds no old drums; with the
   instrument answering in his gaps where 2 is possible;
4. else a plain sentence: nothing leads there.

The biggest drop, the last among equals, takes the first way there is; another drop takes the next one, so that two drops are
not led alike. Where the hook's notes are surely read (1 or 2), that biggest drop plays them on the instrument for its whole
length, though the singer leads it in the form: his takes there stay only where they are a bar or less and the line rests. Where the singer leads every drop and 2 is possible, the instrument answers in the gaps of the biggest. Nothing
is written that was not read from the song.

The level is not written: ``lead_level`` measures it on the render. Nothing here was judged by ear."""
from __future__ import annotations

import math

import numpy as np

from . import instrument_fit, sound_registry, styles, tunes, voice_loops
from . import score as scores

LEAST_BARS = 1.0                           # less than a bar with no melody is the air before a drop, not a hole
LEAST_PIECE = 0.25                         # of a bar: a shorter last piece of a loop is not written
LATE_BARS = 0.125                          # a hole that begins this little after a place on the grid is filled from that place
SINGER_LEADS = ("verses", "more", "hook-lines")
SUNG_REST_BARS = 4.0                      # a drop he leads may rest less than this; a longer stretch with nothing is filled (our judgement)
ON_INSTRUMENT, SUNG, ANSWERS = "hook on an instrument", "sung hook again", "instrument answering him"
ALONE = "the song's instruments alone"


def surely(material) -> str:
    """"" where the hook's notes are surely read, else why not."""
    figure = material.figure
    if not figure or "riff" not in material.tunes:
        return "no figure on an instrument was read"
    if figure["part"] != "melody":
        return f"the only figure read is the {figure['part']}'s"
    if figure["state"] != "sure":
        failed = "; ".join(figure.get("why") or []) or f"{figure['agree']:.0%} of its passes agree on them"
        return f"the figure's notes are not surely read ({failed})"
    return ""


def sung_line(material):
    """The singer's hook where its notes are surely read (``tunes.sure_line``), else None."""
    hook = material.tunes.get("sung")
    sure = getattr(tunes, "sure_line", None)
    return sure(hook) if sure and hook is not None and hook.part == "voice" else None


def _drop_of(sections: list, i: int) -> int:
    """The drop a section belongs to: sections of kind "drop" that follow one another are one drop."""
    while i and sections[i]["kind"] == "drop" and sections[i - 1]["kind"] == "drop":
        i -= 1
    return i


def _by_size(sections: list, drops) -> list[int]:
    """The drops, the biggest (by energy, the last among equals) at the end."""
    size = lambda d: max(s.get("energy", 0) for k, s in enumerate(sections) if s["kind"] == "drop" and _drop_of(sections, k) == d)
    return sorted(drops, key=lambda d: (size(d), d))


def _answers(material, take: dict, octave: int) -> dict | None:
    """The play of the sung hook in the singer's gaps where his ``take`` lies; None where no note falls in one."""
    a, b = take["take"]
    first, last = math.floor(a + 1e-6), math.ceil(b - 1e-6)
    at = take["at"] - (a - first)
    if at < 1 or take.get("stretch", 1) != 1 or not instrument_fit.gaps(material, {"octave": octave}, [first, last], at):
        return None
    return {"hook": "gaps", "song": [first, last], "from": _bar(at), "to": _bar(at + last - first), "octave": octave}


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


WITNESS_VOICED, WITNESS_DB = 0.6, 12.0          # material's witness of a sung passage (``tunes.witnessed``)


def sung_there(material, a: float, b: float) -> bool:
    """Whether he surely sings from song bar ``a`` to ``b``: heard in 60 % of it or more, within 12 dB of his middle sung
    level. True where there is no audio to say."""
    song = getattr(material, "song", None)
    if song is None or not hasattr(song, "audio"):
        return True
    from . import voice

    read = song.__dict__.get("_sung_levels")            # the whole voice, once a song: hundreds of places are asked
    if read is None:
        quiet = voice.quiet_of(song, "voice")
        level = voice._blocks(voice._kept(song, "voice")[0].mean(axis=1), voice._s(0.01))
        n = min(len(quiet), len(level))
        quiet, level = quiet[:n], level[:n]
        read = song.__dict__["_sung_levels"] = quiet, level, None if quiet.all() else float(np.median(level[~quiet]))
    quiet, level, middle = read
    at = lambda bar: int(song.at(bar)) // voice._s(0.01)
    here = ~quiet[at(a):at(b)]
    if not here.size or here.mean() < WITNESS_VOICED or middle is None:
        return False
    return abs(20 * np.log10((float(np.median(level[at(a):at(b)][here])) + 1e-12) / (middle + 1e-12))) <= WITNESS_DB


def cuts(material, a: float, b: float) -> dict | None:
    """How the singer lies at the two cuts of song bars ``a`` to ``b`` (voice's reading: ``start``, ``end``, ``fade``);
    None where there is no audio to say."""
    song = getattr(material, "song", None)
    if song is None or not hasattr(song, "audio"):
        return None
    return voice_loops._cuts(song, a, b)


def _voice(material) -> tuple[float, float, str, list, bool] | None:
    """``(from, to, what, fade, cut)`` of the singer's own recording that can carry a drop: the sung hook, cleanest return
    first, else the best loop; only from bars he surely sings in (``sung_there``); None where none serves. A place whose
    ends cut no word comes before any that does (``cut``: every place that serves cuts one); ``fade`` is the take's own."""
    wanted = []
    order = getattr(voice_loops, "hook_order", None)
    if order is not None and getattr(material, "song", None) is not None and "voice" in material.parts:
        try:
            wanted += [(float(x["from"]), float(x["to"]), "the singer's own hook") for x in order(material)]
        except Exception:  # noqa: BLE001 - no order for this song: the hook's returns as they are
            pass
    if (hook := material.tunes.get("sung")) is not None and hook.part == "voice":
        places = dict.fromkeys(float(w) for w in [hook.from_, *(getattr(hook, "where", None) or [])])
        wanted += [(w, w + float(hook.bars), "the singer's own hook") for w in places]
    loops = sorted((x for x in material.loops if x.get("strength", 0) > 0),
                   key=lambda x: (not x.get("clean_start"), not x.get("clean_end"), -x["strength"]))
    wanted += [(float(x["bar"]), float(x["bar"] + x["bars"]), "a loop of the singer") for x in loops]
    if "voice" not in material.parts:
        return None
    cut = None
    for a, b, what in wanted:
        if not ((clean := material.clean_take("voice", a, b)) and sung_there(material, *clean)):
            continue
        read = cuts(material, *clean) or {}
        found = (clean[0], clean[1], what, list(read.get("fade") or []))
        if "through" not in (read.get("start"), read.get("end")):
            return (*found, False)
        cut = cut or (*found, True)
    return cut


def _alone(material, read_clean: bool = False) -> tuple[float, float, str] | None:
    """``(from, to, part)``: the longest passage of the song where its instruments stand alone or play their figure
    (``hook_places("record")``) that has a clean take, in whole fours; None where there is none. ``read_clean``: only a
    passage whose old drums are read and read clean (``take_drums``), which is more than one not refused."""
    places = getattr(material, "hook_places", None)
    for a, b, part in sorted(places("record") if places else [], key=lambda p: (p[0] - p[1], p[0])):
        if part in material.parts and (clean := material.clean_take(part, a, b)):
            a, b = clean
            if read_clean and (not (drums := getattr(material, "take_drums", None)) or drums(part, a, b)["state"] != "ok"):
                continue
            return a, a + (4 * int((b - a) // 4) or b - a), part
    return None


def _on_grid(start: float, place: float = 0.0) -> float:
    """The first bar at or just before ``start`` (plus ``place`` inside the bar) from which a part may come in."""
    return math.ceil(start - place - LATE_BARS - 1e-6) + place


def _looped(material, a: float, b: float, fade: list, start: float, end: float) -> list[dict]:
    """Takes of song bars a to b, one after the other from remix bar start to end, each in its own place in the bar. A
    last piece the hole is too short for ends where no word is cut (a quarter of a bar at a time, a bar at least), else it
    is left out, unless it is the only one."""
    size, at, out = b - a, _on_grid(start, a % 1), []
    own = {"fade": list(fade)} if any(fade) else {}
    while at < end - 1e-6:
        long = min(size, end - at)
        if long < size - 1e-6:
            ends = [long, *(k / 4 for k in range(int(long * 4 + 1e-6), 3, -1))]
            clean = next((x for x in ends if (cuts(material, a, a + x) or {}).get("end") != "through"), None)
            if clean is None and out:
                break
            long = long if clean is None else clean
            if long < LEAST_PIECE and out:                  # a blip of a note, not a piece of the line
                break
        out.append({"take": [_bar(a), _bar(a + long)], "at": _bar(at), **own})
        at += math.ceil(size - 1e-6)
    return out


def _sounding(tune, start: float, a: float, b: float) -> bool:
    """Whether the played line, begun at remix bar ``start`` and looped, sounds anywhere from bar ``a`` to ``b``."""
    loop = int(tune.bars) * 16
    held = [((n[0] - 1) * 16 + n[1] - 1, n[2]) for n in tune.notes]
    return any(any(at <= i % loop < at + long for at, long in held)
               for i in range(math.floor((a - start) * 16 + 1e-6), math.ceil((b - start) * 16 - 1e-6)))


def _long(play: dict) -> float:
    return (play["take"][1] - play["take"][0]) * play.get("stretch", 1)


def _sung_to(material, a: float, b: float) -> float:
    """The song bar in ``a`` to ``b`` at which he stops singing: where the last sung phrase there ends; ``b`` where none is read."""
    ends = [min(y, b) for x, y in getattr(material, "phrases", None) or [] if x < b - 1e-6 and y > a + 1e-6]
    return max(ends, default=b)


def _own_lines(material, score: dict) -> list[tuple[float, float]]:
    """Where the singer already sings a line of his own: his takes of more than a bar, each to where he stops singing in it."""
    return sorted((p["at"], p["at"] + (_sung_to(material, *p["take"]) - p["take"][0]) * p.get("stretch", 1))
                  for t in score["tracks"] if t.get("part") == "voice"
                  for p in t.get("play") or [] if "take" in p and _long(p) > 1 + 1e-6)


def _only_the_loop(score: dict, free: list) -> None:
    """His short pieces where the loop plays would be a second voice at once: they are taken out."""
    for track in score["tracks"]:
        if track.get("part") == "voice":
            track["play"] = [p for p in track.get("play") or [] if not ("take" in p and _long(p) <= 1 + 1e-6
                             and any(p["at"] < b - 1e-6 and p["at"] + _long(p) > a + 1e-6 for a, b in free))]


def _only_answers(score: dict, tune, holes: list) -> int:
    """In bars the instrument plays the line, a take of the singer stays only as an answer: a bar or less, where the line
    rests. Returns how many were taken out."""
    gone = 0
    if not getattr(tune, "notes", None):                    # nothing is known of where it rests: nothing is taken out
        return 0
    for track in score["tracks"]:
        if track.get("part") != "voice":
            continue
        kept = []
        for play in track.get("play") or []:
            if "take" in play:
                a = play["at"]
                b = a + (play["take"][1] - play["take"][0]) * play.get("stretch", 1)
                here = next((h for h in holes if a < h[1] - 1e-6 and b > h[0] + 1e-6), None)
                if here and (b - a > 1 + 1e-6 or _sounding(tune, _on_grid(here[0]), a, b)):
                    gone += 1
                    continue
            kept.append(play)
        track["play"] = kept
    return gone


def _add(score: dict, track: dict) -> str:
    taken, name, k = {t["name"] for t in score["tracks"]}, track["name"], 2
    while name in taken:
        name, k = f"{track['name']} {k}", k + 1
    score["tracks"].append({**track, "name": name})
    return name


def write(material, plan: dict, score: dict, wanted: dict | None = None) -> list[tuple[str, str, list[str]]]:
    """Fills every hole of a drop or hook section; ``[(what, why, [track names])]``, one line a section that had one.
    ``wanted``: the style's instruments and register, as ``_instrument`` takes them."""
    melody, not_sure, line = _melody(score), surely(material), sung_line(material)
    sections = plan["sections"]
    every = _by_size(sections, {_drop_of(sections, k) for k, s in enumerate(sections) if s["kind"] == "drop"})
    main = every[-1] if every and (not not_sure or line is not None) else None           # it plays the hook, whoever sings
    in_main = lambda k: sections[k]["kind"] == "drop" and _drop_of(sections, k) == main
    any_take = [(p["at"], p["at"] + _long(p)) for t in score["tracks"] if t.get("part") == "voice" for p in t.get("play") or [] if "take" in p]
    wants = lambda k: _wants_the_hook(sections[k]) or in_main(k)
    unled = lambda s: [h for h in _holes(s, sorted([*melody, *any_take])) if h[1] - h[0] >= SUNG_REST_BARS - 1e-6]
    bare = [(k, s, holes) for k, s in enumerate(sections)       # and a drop he leads, where neither he nor the tune is for long
            if (holes := _holes(s, melody) if wants(k) else unled(s) if s["kind"] == "drop" else [])]
    voice = _voice(material) if bare else None
    ways = [way for way, there in (("figure", not not_sure), ("sung", line is not None), ("voice", voice)) if there]
    alone = _alone(material) if bare and not ways else None
    ways = ways or (["alone"] if alone else [])                  # the last of all: the song's instruments, as recorded
    drops = _by_size(sections, {_drop_of(sections, k) for k, s, _ in bare if s["kind"] == "drop" and wants(k)}
                     or {_drop_of(sections, k) for k, s, _ in bare if s["kind"] == "drop"})
    said, plays, played = [], {}, False
    sound = values = octave = None
    if not not_sure or line is not None:
        sound, values, octave = _instrument(material, score, wanted)
    for k, section, holes in bare:
        what = f"hook part {section['name']}"
        bars = f"bars {', '.join(f'{_bar(a)}-{_bar(b)}' for a, b in holes)}: no recording of the hook there"
        other = section["kind"] == "drop" and _drop_of(sections, k) != drops[-1] and len(ways) > 1
        way = ways[1 if other else 0] if ways else None
        if not wants(k) and voice:                          # between his own lines it is his own voice again
            way = "voice"
        left, no_record, instead = "", "", False
        if wants(k) and way == "voice" and line is None and section["kind"] == "drop" and _drop_of(sections, k) == drops[-1]:
            if record := _alone(material, read_clean=True):        # a clean recording before a loop of him alone
                way, alone, instead = "alone", record, True
            else:
                no_record = "; no passage of the song's instruments reads clean of old drums"
        if in_main(k) and way in ("figure", "sung") and sound_registry.sounds()[sound].licence != "own synth":
            gone = _only_answers(score, material.tunes["riff"] if way == "figure" else line, holes)
            left = ("; the main drop: the instrument carries it" + (f", {gone} take{'s' if gone > 1 else ''} of the singer left out"
                    if gone else ""))
        if way == "figure":
            why = f"{bars}; {sound} plays the song's own notes of it{left}"
            plays.setdefault(ON_INSTRUMENT, []).extend(
                {"tune": "riff", "octave": octave, "from": _bar(_on_grid(a)), "to": _bar(b)} for a, b in holes)  # bar 1 on a bar
            used, played = [ON_INSTRUMENT], True
        elif way == "sung":
            why = f"{bars}; {sound} plays the sung hook, the notes that are surely read{left}"
            plays.setdefault(ON_INSTRUMENT, []).extend(
                {"hook": "lead", "octave": octave, "from": _bar(_on_grid(a)), "to": _bar(b)} for a, b in holes)
            used, played = [ON_INSTRUMENT], True
        elif way == "voice":
            sung = _own_lines(material, score)
            free = [h for a, b in holes for h in _holes({"from": a, "to": b}, sung)]
            if not free:
                continue                                   # his own lines lead it: a loop over them is a second voice
            _only_the_loop(score, free)
            takes = [p for a, b in free for p in _looped(material, voice[0], voice[1], voice[3], a, b)]
            plays.setdefault(SUNG, []).extend(takes)
            why, used = f"{bars}; {voice[2]} carries it" + (f" ({not_sure})" if not_sure else "") + no_record, [SUNG]
            if voice[4]:
                why += "; every place of it is cut into a word"
            answered = [x for x in (_answers(material, t, octave) for t in takes) if x] if line is not None else []
            if answered:
                plays.setdefault(ANSWERS, []).extend(answered)
                why, used, played = f"{why}, and {sound} answers in his gaps", [SUNG, ANSWERS], True
        elif way == "alone":
            sung = _own_lines(material, score)
            free = [h for a, b in holes for h in _holes({"from": a, "to": b}, sung)]
            if not free:
                continue
            a, b, part = alone
            if instead:                                    # in place of the loop of him: his short pieces go with it
                _only_the_loop(score, free)
            plays.setdefault(ALONE, []).extend(p for x, y in free for p in _looped(None, a, b, [], x, y))   # no voice to read cuts of
            why, used = f"{bars}; the song's instruments alone ({part}, song bars {_bar(a)} to {_bar(b)}) carry it", [ALONE]
        else:
            why, used = (f"{bars}, {not_sure}, the sung hook is not surely read and there is no clean voice loop: no bar of "
                         "his singing is sure enough to loop, so nothing leads there"), []
        said.append((what, why, used))

    tune_in_a_drop = any(a < s["to"] and b > s["from"] for s in sections if s["kind"] == "drop" for a, b in melody)
    if line is not None and every and not played and not tune_in_a_drop:       # he leads every drop: answer him in the biggest
        inside = [s for k, s in enumerate(sections) if s["kind"] == "drop" and _drop_of(sections, k) == every[-1]]
        takes = [p for t in score["tracks"] if t.get("part") == "voice" for p in t.get("play") or [] if "take" in p
                 and any(s["from"] <= p["at"] < s["to"] for s in inside)]
        if answered := [x for x in (_answers(material, t, octave) for t in takes) if x]:
            plays[ANSWERS] = answered
            said.append((f"hook part {inside[0]['name']}", f"no drop holds a melody: {sound} plays the sung hook in the "
                         "singer's gaps in the biggest", [ANSWERS]))

    names = {}
    if SUNG in plays:
        names[SUNG] = _add(score, {"name": SUNG, "part": "voice", "role": "voice", "play": plays[SUNG]})
    if ALONE in plays:
        names[ALONE] = _add(score, {"name": ALONE, "part": alone[2], "role": "lead", "play": plays[ALONE]})
    for key in (ON_INSTRUMENT, ANSWERS):
        if key in plays:
            track = {"name": key, "sound": sound, "role": "lead", "play": plays[key]}
            names[key] = _add(score, {**track, **({"values": dict(values)} if values else {})})
    return [(what, why, [names[key] for key in used]) for what, why, used in said]
