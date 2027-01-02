"""Which builds pass on THIS song (DJAI-683): each candidate is rendered over the song's own last bars into a plain drop, run
through the checks' ``builds`` line, and only those that pass are offered; the rest are named with why.

Where the song's own music brings old drums under a build, the same kind is tried on the chords alone, and where the
style's rules keep new chords out of a build, with no bed at all.

Two are asked for, for the two builds of a remix: the second is another kind with another shape of the low end (the quiet one
is tried first there), so a remix's two builds differ. One rendering is some 20 seconds, so it stops as soon as it has them.

Limits: the context is a sketch (the song's music and singer, a plain beat), not the producer's remix; "passes" means the
checks' line says ok, not that it sounds good. Nothing here has been heard.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import numpy as np

from . import brief, buildups, gate, sound_registry

TRIAL = 5                        # the remix bar the build begins on in the sketch it is tried in
DROP = 8                         # its drop: long enough to be the loudest 8 bars, as the master reads a remix
MOST_TRIALS = 3                  # for a "builds" list: trials of one place before the nearest is taken,
MOST_CALL_TRIALS = 6             # and of the whole call, but each place has one (some 25 s a trial; the draft has 420 s for
                                 # everything). Counted, not timed: the same song must draft the same score on a busy machine
_TAKES = ("old_drums", "old_drums_trace", "flam")      # what the song's own music can bring under a build
_ROLLS = ("snare", "hand_drums", "toms", "tease", "climb_shaker")      # the kinds made of drum hits: alike to the ear
_PLAIN = {"kick": "X...X...X...X...", "clap": "....X.......X...", "hat": "x.o.x.o.x.o.x.o."}


def pick(build, judge, kinds: list, from_bars: tuple, not_like: list | None = None, again=None, wider=None,
         long: tuple = (), sixteen: tuple | None = None, most: int | None = None, total: int | None = None) -> tuple[list, list]:
    """``(offered, left out)``: a build for each bar of ``from_bars``, never none where one can be written. The first kind that
    ``judge`` passes and that differs from those before. ``build(kind, from_bar, not_like, **more)`` makes one;
    ``judge(built)`` gives ``(passes, what to say)``; ``again(built, said)`` may give another form of a refused one, judged
    in turn until it gives none. A kind refused under one drop is tried under the next only when nothing else passes there.
    ``sixteen``: the ``from_bars`` whose build is 16 bars (None: any), where alone the ``long`` kinds are made; a third build
    and further ones are asked ``later=True``. ``most`` trials of one place and ``total`` of all of
    them, and none past that where a place has had one: then the nearest is taken.
    ``wider(from_bar)`` gives other ``(from_bar, more)`` to try the nearest kinds with, after the ``long`` kinds where
    ``more`` asks for 16 bars. Where none passes, the one with the
    fewest faults is offered, its ``"fault"`` named."""
    offered, left, refused = [], [], {}
    everywhere = [0]
    before = list(not_like or [])
    for k, from_bar in enumerate(from_bars):
        second = bool(k) or any(w.startswith("lows_") for w in not_like or [])           # an earlier build's ingredients
        order = sorted(kinds, key=lambda x: (x in buildups.QUIET) != second)              # a second build: the quiet one first
        order = [x for x in order if x not in before and (x not in long or sixteen is None or from_bar in sixteen)]
        if offered:                              # after a roll something else first, after something else a roll: unlike
            rolled = offered[-1]["build"]["kind"] in _ROLLS
            order.sort(key=lambda x: ((x in buildups.QUIET) != second, (x in _ROLLS) == rolled))
        late = {"later": True} if k >= 2 else {}
        tried: list[tuple] = []                                   # (how many faults, when, kind, built, said)
        calls = [0]
        near_ = offered[-1]["build"] if offered else None          # what the next one is held unlike

        def spent() -> bool:
            return bool(tried) and (most is not None and calls[0] >= most or total is not None and everywhere[0] >= total)

        def ask(built):
            calls[0] += 1
            everywhere[0] += 1
            return judge({**built, "not_like": list(before), "neighbour": near_})

        def attempt(kind, at, more):
            if spent():
                return None
            try:
                built = build(kind, at, not_like=before or None, **late, **more)
                if any(buildups.need_different(one["build"], built) for one in offered):
                    return None
                passes, said_ = ask(built)
                while (not passes and again and (most is None or calls[0] < most) and (total is None or everywhere[0] < total)
                       and (other := again({**built, "not_like": list(before)}, said_))):
                    built = other
                    passes, said_ = ask(built)
            except Exception as exc:  # noqa: BLE001 - one that cannot be tried must not lose the others; it is said
                left.append((kind, f"could not be tried: {type(exc).__name__}: {exc}"))
                return None
            if passes:
                return {"build": built, "said": said_, "not_like": list(before)}
            tried.append((len(said_.split("; ")), len(tried), kind, built, said_))
            return None

        found = None
        for kind in [x for x in order if x not in refused]:
            if found := attempt(kind, from_bar, {}):
                break
            if tried and tried[-1][2] == kind:
                refused[kind] = tried[-1][4]
                left.append((kind, tried[-1][4]))
        if not found:                                             # those refused under an earlier drop: this one may carry them
            found = next((one for kind in order if kind in refused and (one := attempt(kind, from_bar, {}))), None)
        if not found and wider:
            nearest = list(dict.fromkeys(t[2] for t in sorted(tried, key=lambda t: t[:2])))[:3] or order[:3]
            found = next((one for at, more in wider(from_bar)
                          for kind in [*([x for x in long if x not in before] if more.get("bars") == 16 else []), *nearest]
                          if (one := attempt(kind, at, more))), None)
        if not found and tried:
            *_, built, said_ = min(tried, key=lambda t: t[:2])
            found = {"build": built, "said": f"NONE PASSED; this is the nearest, and this is wrong in it: {said_}",
                     "not_like": list(before), "fault": said_}
        if found:
            offered.append(found)
            before = before + found["build"]["ingredients"]
    return offered, left


def spliced(remix: dict, built: dict) -> dict:
    """The remix with ``built`` standing in it as a producer writes it in: its drums and bass stop for those bars, the takes
    stay, the old risers and silences there go, and the bars are a build section. The remix given is not changed."""
    out = copy.deepcopy(remix)
    a, b = built["from"], built["to"]
    known = sound_registry.sounds()

    def stops(track: dict) -> bool:
        role = track.get("role") or (known[track["sound"]].role if track.get("sound") in known else None)
        return "part" not in track and role in ("kick", "snare", "hats", "percussion", "bass")

    for track in out["tracks"]:
        if stops(track):
            track["play"] = [{**p, "from": x, "to": y} for p in track["play"]
                             for x, y in ((p["from"], min(p["to"], a)), (max(p["from"], b), p["to"])) if y - x > 1e-6]
    out["tracks"] = [t for t in out["tracks"] if t["play"]] + copy.deepcopy(built["tracks"])
    names = {t["name"] for t in out["tracks"]}
    for track in out["tracks"]:
        if track.get("duck") and track["duck"]["by"] not in names:
            del track["duck"]
    out["fx"] = [f for f in out.get("fx") or [] if not (f["kind"] in ("riser", "snare_roll", "silence", "downlifter")
                                                        and a <= f.get("from", f.get("at")) < b)] + copy.deepcopy(built["fx"])
    if built["chops"]:
        out["chops"] = {**(out.get("chops") or {}), **built["chops"]}
    sections = []
    for row in out["sections"]:
        x, y = row["from"], row["to"]
        if y <= a or x >= b:
            sections.append(row)
            continue
        if x < a:
            sections.append({**row, "to": a})
        if y > b:
            sections.append({**row, "from": b})
    sections.append({"name": "build", "kind": "build", "from": a, "to": b, "energy": 0.7, "why": built["section_why"]})
    out["sections"] = sorted(sections, key=lambda row: row["from"])
    return out


def near(score: dict, a: float, b: float) -> dict:
    """The score with only what sounds between remix bars ``a`` and ``b``, each kept whole: the renderer makes every track
    over the whole remix, minutes a trial where most of it is far from the build. The score given is not changed."""
    def sounds(p: dict) -> bool:
        start = p["at"] if "take" in p else p["from"]
        end = start + (p["take"][1] - p["take"][0]) * p.get("stretch", 1) if "take" in p else p["to"]
        return end > a and start < b

    tracks = [{**t, "play": [p for p in t["play"] if sounds(p)]} for t in score["tracks"]]
    tracks = [t for t in tracks if t["play"]]
    names = {t["name"] for t in tracks}
    tracks = [{k: v for k, v in t.items() if k != "duck" or v["by"] in names} for t in tracks]
    out = {**score, "tracks": tracks,
           "fx": [f for f in score.get("fx") or [] if f.get("to", f.get("at", 0) + 2) > a and f.get("from", f.get("at")) < b]}
    if score.get("buses"):
        out["buses"] = {k: {**v, "tracks": [n for n in v["tracks"] if n in names]} for k, v in score["buses"].items()
                        if any(n in names for n in v["tracks"])}
    return out


def picture(mono, rate: int, bpm: float) -> np.ndarray:
    """The gate's sound picture of four bars (``gate.Song.picture``): what two builds of a remix are told apart by."""
    bar = 240 / bpm * rate
    return gate.Song.picture(SimpleNamespace(mono=mono, span=lambda a, b: slice(int(a * bar), int(b * bar))), 0, 4)


def prepared(remix: dict, material) -> dict:
    """The remix as its builds are tried in it: every build section marked "no bass", and written out."""
    from . import agent      # deferred: it loads this module

    quiet = [{**s, "why": buildups.NO_BASS} if s["kind"] == "build" else s for s in remix["sections"]]
    return agent.written_out({**remix, "sections": quiet}, material)


def around(bars: int, a: float, b: float) -> tuple[float, float]:
    """The bars a build from ``a`` to its drop ``b`` is heard in, of a remix ``bars`` long."""
    return max(a - 8, 1), min(b + 8, bars + 1)


def _length(bars: float) -> int:
    """The build a section of ``bars`` asks: 8, 12 or 16 (a shorter section takes bars from the one before)."""
    return 8 if bars <= 8 else 12 if bars <= 12 else 16


def _under(remix: dict, bar: float, voice: bool = False) -> float | None:
    """The song bar the remix plays at ``bar``, read from its takes (the singer's where ``voice``); where none plays, the end
    of the last one before (for the singer: two bars of words up to it); None where there is none."""
    takes = [(p["at"], *p["take"]) for t in remix.get("tracks") or [] if "part" in t and (t["part"] == "voice") == voice
             for p in t["play"] if "take" in p]
    covering = [start + bar - at for at, start, end in takes if at <= bar < at + end - start]
    if covering:
        return covering[-1]
    before = [(at + end - start, end) for at, start, end in takes if at + end - start <= bar]
    return max(before)[1] - (2 if voice else 0) if before else None


def _room(remix: dict, drop: float) -> float:
    """Bars a build into ``drop`` may take in ``remix``: back to where the section before the build begins, unless that is a
    drop."""
    before = sorted((s for s in remix.get("sections") or [] if s["from"] < drop), key=lambda s: s["from"])
    back = [s for s in before[-2:] if s["kind"] != "drop"]
    return drop - back[0]["from"] if back else 0


def faults(text: str) -> list[str]:
    """Of what the checks' line said, what refuses a build: not what it only holds worth a look (the low end, and a fall of
    level that a released build has too)."""
    body = text.split(" Read from")[0].split(" Measured")[0].rstrip(".")
    return [x for x in body.split("; ") if x and "lows" not in x and "falls so far)" not in x]


def written(score: dict, built: dict) -> dict:
    """The trial with the build section's "why" as the producer is told to write it, and a "why" of its own: the style is the
    producer's choice, and weighing it plans every style's form on the song, minutes a trial."""
    return {**score, "why": "a trial of one build: its style is not chosen here",
            "sections": [{**s, "why": built["section_why"]} if s["kind"] == "build" else s for s in score["sections"]]}


def ruled(faults_: list, start: float, drop: float) -> list[str]:
    """Of the faults of the score's style rules, those on the build: its tracks or its bars."""
    return [x for x in faults_ if f"b{start:g} " in x or f"(bars {start:g} to {drop:g})" in x]


def brought(lines: list, start: float, drop: float) -> list[str]:
    """Of the lines on old drums in the takes, the faults in the build's own bars."""
    return [f"{x.name}: {x.text.split(' Measured')[0]}" for x in lines if x.state == "fault"
            and (f"b{start:g} " in x.text or (x.bar is not None and start <= x.bar < drop))]


def asked(given: dict, material, music_bar: float, voice_line: list | None, from_bar: float, bars: int, bare: int) -> dict:
    """What the ``build_up`` call of an offer needs to make the very build that was tried."""
    out = {**given, "key": material.key, "music_bar": None if bare or "music" not in material.parts else music_bar,
           "voice_line": voice_line, "chords": None if bare == 2 else buildups.chords_under(material.chords, music_bar, from_bar, bars)}
    return {k: v for k, v in out.items() if v is not None}


def shape_faults(bars: list, jump: float) -> list[str]:
    """``bars``: the level of each bar of the build, dB; the last is the hole. ``jump``: dB the drop stands over the build. The
    gate's one reading of a build (``gate.build_faults``)."""
    return gate.build_faults(list(bars[:-1]), jump, least=gate.BUILD_UNDER_DB)                # a tool aims higher than a check refuses


def said(offered: list, left: list, ask: dict | None = None) -> str:
    """The offers as the producer reads them, each with the call that makes it."""
    rows = ["BUILDS THAT PASS HERE (each rendered over this song's own last bars and run through the checks; nobody has heard them)"]
    for n, one in enumerate(offered, 1):
        built = one["build"]
        asked = one.get("ask", ask or {})
        more = "".join(f", {k}={v!r}" for k, v in asked.items() if k != "beat" and v not in (None, "", 0)).replace("'", '"')
        more += ", beat=<your drum tracks, as here>" if asked.get("beat") else ""
        unlike = f", not_like={one['not_like']!r}".replace("'", '"') if one["not_like"] else ""
        rows.append(f"{n}. {built['kind']} into bar {built['drop_at']:g}: {one['said']}\n   build_up(from_bar={built['from']:g}, "
                    f"bars={built['drop_at'] - built['from']:g}, kind=\"{built['kind']}\"{more}{unlike})")
    if not offered:
        rows.append("none passes: write the build yourself, or try other bars of the song (music_bar)")
    if left:
        rows.append("LEFT OUT: " + "; ".join(f"{kind}: {why}" for kind, why in left)[:2500])
    return "\n".join(rows)


def _sketch(built: dict, material, music_bar: float, bpm: float, style: str, beat: list | None = None) -> dict:
    """A short remix around the build: four bars of the song before it, and a drop after it on the score's beat (``beat``),
    else a plain one."""
    long = built["drop_at"] - built["from"]
    drop, end = TRIAL + long, TRIAL + long + DROP
    made = buildups._MADE.get(style, buildups._MADE["club"])
    kit = {"afro_house": "afro"}.get(style, style)
    pieces = buildups._own_beat(beat, drop) if beat else [
        (piece, {"sound": buildups._first(f"kit.{kit}_{piece}", fallback), "level": buildups.levels(kit)[piece]},
         {"pattern": _PLAIN[piece]}) for piece, fallback in zip(("kick", "clap", "hat"), made)]
    tracks, seen = [], {}
    for piece, one, clip in pieces:
        seen[piece] = seen.get(piece, 0) + 1
        tracks.append({**one, "name": f"sketch {piece}{seen[piece] if seen[piece] > 1 else ''}",
                       "play": [{**clip, "from": a, "to": b} for a, b in
                                (((1, TRIAL), (drop, end)) if piece == "hat" else ((drop, end),))]})      # a verse has no full beat
    root = 36 + buildups._tonic(material.key or "A minor")[0]
    duck = {"duck": {"by": "sketch kick", "depth_db": 7, "beats": 0.5}} if "kick" in seen else {}
    tracks.append({"name": "sketch bass", "sound": "bass.sub", **duck,
                   "play": [{"notes": [[1, s, 2, root, 0.9] for s in (3, 7, 11, 15)], "bars": 1, "from": drop, "to": end}]})
    for part in ("music", "voice"):
        takes = [{"take": [a, a + n], "at": at} for a, at, n in ((music_bar - 4, 1, 4), (music_bar + long, drop, DROP))
                 if a >= 1 and a + n <= material.bars + 1]
        if part in material.parts and takes:
            tracks.append({"name": f"sketch {part}", "part": part, "play": takes})
    sections = [{"name": "before", "kind": "verse", "from": 1, "to": TRIAL, "energy": 0.6},
                {"name": "build", "kind": "build", "from": TRIAL, "to": drop, "energy": 0.7},
                {"name": "drop", "kind": "drop", "from": drop, "to": end, "energy": 1}]
    score = {"style": style, "bpm": bpm, "bars": max(end - 1, 16), "key": material.key or "A minor", "cents": material.cents,
             "sections": sections, "tracks": tracks + built["tracks"], "fx": built["fx"], "master": {"lufs": -14}}
    return {**score, "chops": built["chops"]} if built["chops"] else score


def offers(material, first: float, music_bar: float, second: float = 0, bars: int = 8, voice_line: list | None = None,
           tune: str = "hook", style: str = "club", bpm: float = 0, not_like: list | None = None, second_music_bar: float = 0,
           second_voice_line: list | None = None, beat: list | None = None, remix: dict | None = None,
           room: int = 0, builds: list | None = None) -> tuple[list, list, dict]:
    """``(offered, left out, trial)`` for ``tool``: ``trial(one)`` is the remix an offer was tried in, as a score. A build is
    offered for ``first`` (and ``second``), with its ``"fault"`` named where none passes. ``remix``: the producer's own score:
    each build is then tried inside it, over the bars it will stand in; without it in a short trial remix. ``room``: how
    many bars before a drop a build may take (16 is tried when 8 do not pass; read from ``remix`` where it is given).
    ``builds``: ``[(from_bar, bars, song_bar, voice_line), ...]``, every build section of a form, in the short trial remix:
    one build for EVERY entry, as long as its section (8, 12 or 16 bars; a shorter section gets 8, into the same drop),
    each unlike the one before it by the gate's 2.5 dB, and a "fault" where that cannot be had within the call's trials."""
    from . import buildups_judge, checks, render, style_rules      # deferred: slow

    bpm = float((remix or {}).get("bpm") or bpm or round(material.bpm))
    style = style if brief.optional("styles") and style in brief.optional("styles").names() else "club"
    tune = tune if tune in material.tunes else None
    bars = 16 if bars >= 16 else 8                                      # never under 8 bars
    song = int(material.bars)
    held = lambda bar, long: max(1, min(bar, song + 1 - long))          # a take that long must lie inside the song
    slots: dict = {}                                                   # by the drop: (bars, song bar under it, sung line)
    for row in sorted((s for s in (remix or {}).get("sections") or [] if s["kind"] == "build"), key=lambda s: s["from"]):
        long = _length(row["to"] - row["from"])                        # every build the remix has, at its own length
        start = row["to"] - long
        under, sung = _under(remix, start), _under(remix, start, voice=True)
        slots[row["to"]] = (long, held(int(under) if under else music_bar, long), [sung, sung + 2] if sung else voice_line)
    listed = bool(builds) and remix is None
    if listed:
        for from_bar, asked_bars, song_bar, line in builds:
            long = _length(asked_bars)
            slots[from_bar + asked_bars] = (long, held(int(song_bar or music_bar or 1), long), line or voice_line)
    if not slots:
        slots = {first + bars: (bars, held(music_bar, bars), voice_line)}
        if second:
            slots[second + bars] = (bars, held(second_music_bar or music_bar, bars), second_voice_line or voice_line)
    starts = {drop - long: drop for drop, (long, _, _) in slots.items()}
    given = {"tune": tune, "style": style, "beat": beat}
    laid = {drop: buildups.grooves(beat, drop - long) if beat else None for drop, (long, _, _) in slots.items()}   # going in

    def build(kind, from_bar, not_like=None, drop=None, bare=0, bars_=None, seed=0, later=False):
        """``bare`` 1: no song music under it; 2: no bed at all."""
        drop = drop or (starts[from_bar] if bars_ is None else from_bar + bars_)
        usual, bar, line = slots[drop]
        long = bars_ or usual
        bar = held(bar - (long - usual), long)                                 # the song bar at the drop stays where it was
        at = drop - long if from_bar is None else from_bar
        made = buildups.build(kind, at, long, style, material.key or "A minor", seed=seed, voice_line=line, tune=tune,
                              chords=None if bare == 2 else buildups.chords_under(material.chords, bar, at, long),
                              music_bar=bar if "music" in material.parts and not bare else None, not_like=not_like,
                              beat=laid[drop], song_bars=song, later=later)
        return {**made, "bars": long, "seed": seed, "music": bar, "later": later, **({"bare": bare} if bare else {})}

    def new(kind, from_bar, not_like=None, bars=None, seed=0, later=False):          # as ``pick`` asks for one
        return build(kind, from_bar, not_like, bars_=bars, seed=seed, later=later)

    def other(built, bare):
        return build(built["kind"], built["from"], built["not_like"] or None, drop=built["drop_at"], bare=bare,
                     bars_=built["bars"], seed=built["seed"], later=built["later"])

    def again(built, why):
        """The song's music brings old drums under it: the same kind on the chords alone. The rules refuse new chords
        there: with no bed at all."""
        bare = built.get("bare", 0)
        if not bare and "music" in material.parts and any(f"{name}:" in why for name in _TAKES):
            bare = 1
        elif bare < 2 and "new chords" in why:
            bare = 2
        else:
            return None
        try:
            return other(built, bare)
        except ValueError:              # a kind made of the chords, or a quiet build, has nothing else to play
            return None

    # written out once: writing the bass line renders the whole remix to set its level
    ready = prepared(remix, material) if remix is not None else None

    def trial(built):
        """``(the build, the score it is tried in, the bar it begins on there, the bars rendered)``."""
        if remix is None:
            tried = build(built["kind"], TRIAL, built["not_like"] or None, drop=built["drop_at"], bare=built.get("bare", 0),
                          bars_=built["bars"], seed=built["seed"], later=built["later"])
            score = written(_sketch(tried, material, built["music"], bpm, style, laid[built["drop_at"]]), tried)
            return tried, score, TRIAL, (1, tried["drop_at"] + 4)
        a, b = built["from"], built["to"]
        window = around(ready["bars"], a, b)
        return built, near(written(spliced(ready, built), built), *window), a, window

    bass = style_rules.bass_line(material)

    pictures: dict = {}
    sort_of = lambda b: (b["kind"], b["drop_at"], b.get("seed", 0), b.get("bare", 0))

    def judge(built):
        tried, score, a, window = trial(built)
        long, drop = tried["bars"], a + tried["bars"]
        done = render.render(score, material, bars=window)
        line = checks.check(done, score, material, only=("builds",))[0]
        start = done.at(a)
        found = buildups_judge.figures(done.mix[start:], done.rate, bpm, long, 1)
        bar = int(240 / bpm * done.rate)
        levels = [10 * np.log10(np.mean(done.mix[start + k * bar:start + (k + 1) * bar] ** 2) + 1e-12) for k in range(long)]
        wrong = (faults(line.text) if line.state != "ok" else []) + shape_faults(levels, found["drop_jump_db"])
        wrong += brought(checks.check(done, score, material, only=_TAKES), a, drop)
        wrong += ruled(style_rules.faults(score, material, line=bass), a, drop)
        if listed:                     # neighbours clearly unlike: the gate's reading of the four bars into each drop
            four = done.mix[start + (long - 4) * bar:start + long * bar]
            pictures[sort_of(built)] = here = picture(four.mean(axis=1), done.rate, bpm)
            neighbour = built.get("neighbour")
            if neighbour and (other_ := pictures.get(sort_of(neighbour))) is not None:
                if (apart := float(np.median(np.abs(here - other_)))) < gate.BUILDS_APART_DB:
                    wrong.append(f"only {apart:.1f} dB unlike the build before it ({gate.BUILDS_APART_DB:g} asked)")
        if wrong:
            return False, "; ".join(wrong)
        return True, (f"level fall {found['level_fall_db']} dB, bass {found['bass_under_drop_db']} dB under the drop's, step into "
                      f"the drop {found['drop_jump_db']} dB")

    def wider(from_bar):
        drop = starts[from_bar]
        free = _room(remix, drop) if remix is not None else room
        longer = [(drop - 16, {"bars": 16})] if not listed and slots[drop][0] < 16 and free >= 16 and drop > 16 else []
        return longer + [(from_bar, {"seed": 1}), (from_bar, {"seed": 2})]

    lead, (long, under, line) = min(starts), slots[starts[min(starts)]]
    needs = {"tune": tune, "voice": line, "chords": buildups.chords_under(material.chords, under, lead, long)}
    able = [k for k in buildups.KINDS if k not in buildups.NEEDS or needs[buildups.NEEDS[k]]]
    turn = int(music_bar) % len(able)                # where the trying starts differs from song to song, the same each time
    able = able[turn:] + able[:turn]
    offered, left = pick(new, judge, able, tuple(sorted(starts)), not_like, again, wider, buildups.LONG,
                         tuple(at for at, drop in starts.items() if slots[drop][0] == 16),
                         MOST_TRIALS if listed else None, MOST_CALL_TRIALS if listed else None)
    if listed:                                  # every entry has its build, whatever could be tried
        filled = {one["build"]["drop_at"] for one in offered}
        for drop in sorted(set(slots) - filled):
            why = "; ".join(f"{kind}: {said_}" for kind, said_ in left[-2:]) or "nothing could be tried"
            offered.append({"build": new("toms", drop - slots[drop][0]), "said": f"NOT TRIED: {why}", "not_like": [], "fault": why})
        offered.sort(key=lambda one: one["build"]["from"])
    for one in offered:                                  # each build is asked with its own song bars and chords
        built = one["build"]
        line = slots[built["drop_at"]][2]
        one["ask"] = asked(given, material, built["music"], line, built["from"], built["bars"], built.get("bare", 0))
        if built["seed"]:
            one["ask"]["seed"] = built["seed"]
    return offered, left, lambda one: trial({**one["build"], "not_like": one["not_like"]})[1]


def tool(material, first: float, music_bar: float, second: float = 0, bars: int = 8, voice_line: list | None = None,
         tune: str = "hook", style: str = "club", bpm: float = 0, not_like: list | None = None, second_music_bar: float = 0,
         second_voice_line: list | None = None, beat: list | None = None) -> str:
    """first, second: remix bars where your builds begin; music_bar: the song bar under them; voice_line: [from, to] of the
    loops tool; beat: your drum tracks, which the build carries on. A build of 8 bars or more for each, rendered and checked
    on THIS song (a minute or more each), the second unlike the first, each with its build_up call; one that does not pass is
    offered only where none does, its fault named; those left out are named with why."""
    offered, left, _ = offers(material, first, music_bar, second, bars, voice_line, tune, style, bpm, not_like,
                              second_music_bar, second_voice_line, beat)
    text = said(offered, left)
    if bars < 8:
        text += ("\nA build is 8 bars or more: where your form has a shorter one, take its bars from the end of the section "
                 "before it (the singer carries on into the build).")
    return text
