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

import numpy as np

from . import brief, buildups, gate

TRIAL = 5                        # the remix bar the build begins on in the sketch it is tried in
DROP = 8                         # its drop: long enough to be the loudest 8 bars, as the master reads a remix
_TAKES = ("old_drums", "old_drums_trace", "flam")      # what the song's own music can bring under a build
_PLAIN = {"kick": "X...X...X...X...", "clap": "....X.......X...", "hat": "x.o.x.o.x.o.x.o."}


def pick(build, judge, kinds: list, from_bars: tuple, not_like: list | None = None, again=None) -> tuple[list, list]:
    """``(offered, left out)``: for each bar of ``from_bars`` the first kind that ``judge`` passes and that differs from those
    before. ``build(kind, from_bar, not_like)`` makes one; ``judge(built)`` gives ``(passes, what to say)``; ``again(built,
    said)`` may give another form of a refused one, judged in turn until it gives none. A kind refused once is not tried again."""
    offered, left, refused = [], [], set()
    before = list(not_like or [])
    for k, from_bar in enumerate(from_bars):
        second = bool(k) or any(w.startswith("lows_") for w in not_like or [])           # an earlier build's ingredients
        order = sorted(kinds, key=lambda x: (x in buildups.QUIET) != second)              # a second build: the quiet one first
        for kind in order:
            if kind in refused or kind in before:
                continue
            built = build(kind, from_bar, not_like=before or None)
            if any(buildups.need_different(one["build"], built) for one in offered):
                continue
            passes, said = judge({**built, "not_like": list(before)})
            while not passes and again and (other := again({**built, "not_like": list(before)}, said)):
                built = other
                passes, said = judge({**built, "not_like": list(before)})
            if not passes:
                refused.add(kind)
                left.append((kind, said))
                continue
            offered.append({"build": built, "said": said, "not_like": list(before)})
            before = before + built["ingredients"]
            break
    return offered, left


def faults(text: str) -> list[str]:
    """Of what the checks' line said, what refuses a build: not what it only holds worth a look (the level and the low end,
    which released builds lose too; the level is judged here, inside the build)."""
    body = text.split(" Read from")[0].split(" Measured")[0].rstrip(".")
    return [x for x in body.split("; ") if x and "lows" not in x]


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
           second_voice_line: list | None = None, beat: list | None = None) -> tuple[list, list, dict]:
    """``(offered, left out, trial)`` for ``tool``: ``trial(one)`` is the short remix an offer was tried in, as a score."""
    from . import buildups_judge, checks, render, style_rules      # deferred: slow

    bpm = float(bpm or round(material.bpm))
    style = style if brief.optional("styles") and style in brief.optional("styles").names() else "club"
    tune = tune if tune in material.tunes else None
    bars = max(bars, 8) if style == "club" else bars                    # a club build is 8 bars or more (the owner)
    where = {first: (music_bar, voice_line), second: (second_music_bar or music_bar, second_voice_line or voice_line)}
    given = {"tune": tune, "style": style, "beat": beat}
    laid = {from_bar: buildups.grooves(beat, from_bar) if beat else None for from_bar in where}     # as it plays there

    def build(kind, from_bar, not_like=None, at=None, bare=0):       # bare 1: no song music under it; 2: no bed at all
        bar, line = where[from_bar if at is None else at]
        made = buildups.build(kind, from_bar, bars, style, material.key or "A minor", voice_line=line, tune=tune,
                              chords=None if bare == 2 else buildups.chords_under(material.chords, bar, from_bar, bars),
                              music_bar=bar if "music" in material.parts and not bare else None, not_like=not_like,
                              beat=laid[from_bar if at is None else at])
        return {**made, "bare": bare} if bare else made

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
            return build(built["kind"], built["from"], not_like=built["not_like"] or None, bare=bare)
        except ValueError:              # a kind made of the chords, or a quiet build, has nothing else to play
            return None

    def trial(built):
        tried = build(built["kind"], TRIAL, not_like=built["not_like"] or None, at=built["from"], bare=built.get("bare", 0))
        return tried, _sketch(tried, material, where[built["from"]][0], bpm, style, laid[built["from"]])

    bass = style_rules.bass_line(material)

    def judge(built):
        tried, score = trial(built)
        done = render.render(score, material, bars=(1, tried["drop_at"] + 4))
        line = checks.check(done, score, material, only=("builds",))[0]
        start = done.at(TRIAL)
        found = buildups_judge.figures(done.mix[start:], done.rate, bpm, bars, 0.5 if bars == 4 else 1)
        bar = int(240 / bpm * done.rate)
        levels = [10 * np.log10(np.mean(done.mix[start + k * bar:start + (k + 1) * bar] ** 2) + 1e-12) for k in range(bars)]
        wrong = (faults(line.text) if line.state != "ok" else []) + shape_faults(levels, found["drop_jump_db"])
        wrong += brought(checks.check(done, score, material, only=_TAKES), TRIAL, tried["drop_at"])
        wrong += ruled(style_rules.faults(written(score, tried), material, line=bass), TRIAL, tried["drop_at"])
        if wrong:
            return False, "; ".join(wrong)
        return True, (f"level fall {found['level_fall_db']} dB, bass {found['bass_under_drop_db']} dB under the drop's, step into "
                      f"the drop {found['drop_jump_db']} dB")

    needs = {"tune": tune, "voice": voice_line, "chords": buildups.chords_under(material.chords, music_bar, first, bars)}
    able = [k for k in buildups.KINDS if k not in buildups.NEEDS or needs[buildups.NEEDS[k]]]
    turn = int(music_bar) % len(able)                # where the trying starts differs from song to song, the same each time
    able = able[turn:] + able[:turn]
    offered, left = pick(build, judge, able, (first, second) if second else (first,), not_like, again)
    for one in offered:                                  # each build is asked with its own song bars and chords
        bar, line = where[one["build"]["from"]]
        one["ask"] = asked(given, material, bar, line, one["build"]["from"], bars, one["build"].get("bare", 0))
    return offered, left, lambda one: trial({**one["build"], "not_like": one["not_like"]})[1]


def tool(material, first: float, music_bar: float, second: float = 0, bars: int = 8, voice_line: list | None = None,
         tune: str = "hook", style: str = "club", bpm: float = 0, not_like: list | None = None, second_music_bar: float = 0,
         second_voice_line: list | None = None, beat: list | None = None) -> str:
    """first, second: remix bars where your builds begin; music_bar: the song bar under them; voice_line: [from, to] of the
    loops tool; beat: your drum tracks, which the build carries on. Only builds that pass on THIS song are offered (rendered
    and checked, a minute or more), the second unlike the first, each with its build_up call; those left out are named with
    why."""
    offered, left, _ = offers(material, first, music_bar, second, bars, voice_line, tune, style, bpm, not_like,
                              second_music_bar, second_voice_line, beat)
    text = said(offered, left)
    if bars < 8 and (style == "club" or not brief.optional("styles") or style not in brief.optional("styles").names()):
        text += ("\nA club build is 8 bars or more: where your form has a shorter one, take its bars from the end of the section "
                 "before it (the singer carries on into the build).")
    return text
