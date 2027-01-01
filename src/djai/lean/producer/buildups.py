"""Two worked build-ups for the producer to read: 8 bars that build and the 8 they land in, club and Afro house, written with
the writing tools (DJAI-683). Every track says in "why" which tool made it and what it is there for, and each build opens one
synth's filter with a value move. He asks for one with the tool ``worked_buildup``.

Written for the same made-up song as the finished examples (``examples.SONG``), at A minor. Nobody has heard them: they show
the form of a build, not a good one.
"""
from __future__ import annotations

from . import pattern_tools as pt

BARS, DROP, END = 16, 9, 17
FOUR, BACKBEAT = "X...X...X...X...", "....X.......X..."


def _on(pattern: str, a: float, b: float) -> dict:
    return {"pattern": pattern, "from": a, "to": b}


def _track(name: str, sound: str, why: str, *plays: dict, **more) -> dict:
    return {"name": name, "sound": sound, "why": why, **more, "play": list(plays)}


def _score(style: str, bpm: int, lufs: float, chords: list, tracks: list, why: str) -> dict:
    return {"style": style, "bpm": bpm, "bars": BARS, "key": "A minor", "why": why,
            "sections": [{"name": "build", "kind": "build", "from": 1, "to": DROP, "energy": 0.65},
                         {"name": "drop", "kind": "drop", "from": DROP, "to": END, "energy": 1.0}],
            "chords": chords, "tracks": tracks,
            "fx": [{"kind": "riser", "from": 5, "to": DROP, "level": -4}, {"kind": "silence", "from": 8.75, "to": DROP, "but": ["voice"]},
                   {"kind": "crash", "at": DROP}] + ([{"kind": "impact", "at": DROP}] if style == "club" else []),
            "master": {"lufs": lufs}}


def _voice(to_bar: int, highpass: list | None = None) -> dict:
    moves = {"moves": {"highpass": highpass}} if highpass else {}
    return {"name": "voice", "part": "voice", "why": "the singer is the lead: sung through, never cut up for the build", **moves,
            "play": [{"take": [17, 17 + to_bar - 1], "at": 1}]}


def _duck() -> dict:
    return {"by": "kick", "depth_db": 7, "beats": 0.5}


def club() -> dict:
    chords = [[1, "Am"], [3, "F"], [5, "C"], [7, "G"], [9, "Am"], [11, "F"], [13, "C"], [15, "G"]]
    closed, opened = pt.hat_tracks("xoxoxoxoxoxoxoxo", [3, 7, 11, 15], 1, 7)
    for hat in (closed, opened):
        hat["why"] = "hat_tracks(\"xoxoxoxoxoxoxoxo\", [3, 7, 11, 15]): open on the off-beats, the next closed hit cuts it"
        hat["play"].append({**hat["play"][0], "from": DROP, "to": END})
    roll = pt.roll(beats=4, per_beat=[4, 4, 6, 8], climb=7)
    tracks = [
        _track("kick", "kick.punch", "out for the last two bars of the build; fill(..., every=8, kind=\"stop\") ends the drop",
               _on(FOUR, 1, 7), _on(pt.fill(FOUR, every=8, kind="stop"), DROP, END)),
        _track("clap", "clap.club", "the backbeat, silent while the roll takes over", _on(BACKBEAT, 1, 7), _on(BACKBEAT, DROP, END)),
        _track("roll", "snare.tight", "doubles: euclid(4), euclid(8), euclid(16), then roll(per_beat=[4, 4, 6, 8], climb=7), faster and "
               "higher; the level move grows it",
               _on(pt.euclid(4), 1, 5), _on(pt.euclid(8), 5, 7), _on(pt.euclid(16), 7, 8), {**roll, "from": 8, "to": DROP},
               moves={"level": [[1, -9], [DROP, 0]]}, role="percussion"),
        closed, opened,
        _track("stabs", "chords.supersaw", "chords_clip(chords, 1, 9, \"open\", rhythm=\"x.......x.......\"); the filter opens by the move "
               "values.bright (gets brighter, not louder), and the level move makes it louder",
               pt.chords_clip(chords, 1, DROP, "open", rhythm="x.......x......."),
               moves={"values.bright": [[1, 0.05], [DROP, 0.9, "slow"]], "level": [[1, -7], [8.75, 0]]}, sends={"hall": -12}),
        _track("bass", "bass.festival", "no bass in the build; bass_follow(chords, 9, 17, rhythm=\"x...x...x...x...\", "
               "degrees=[\"1\", \"1\", \"8\"]) in the drop",
               pt.bass_follow(chords, DROP, END, rhythm="x...x...x...x...", degrees=["1", "1", "8"]), duck=_duck()),
        _track("riff", "lead.supersaw", "in the drop the singer stops and the song's riff answers",
               {"tune": "riff", "from": DROP, "to": END}, duck=_duck()),
        _voice(9, [[1, 90], [8.75, 500, "slow"], [DROP, 40, "hold"]]),
    ]
    return _score("club", 128, -9.5, chords, tracks, "Club: the kick and bass are held back, the roll doubles, a filter opens, three beats of the last "
                  "bar sound and the fourth is silence but for the voice; the drop brings kick, bass and riff at once")


def afro_house() -> dict:
    chords = [[1, "Am7"], [5, "G"], [9, "Am7"], [13, "G"]]
    shaker = pt.humanise("xoxoxoxoxoxoxoxo", seed=1, velocity=0.3)
    high = pt.ghost_notes(pt.euclid(5), count=2, seed=2)
    tracks = [
        _track("kick", "kick.afro", "Afro house keeps its kick through the build and leaves only the first beat of bar 8, so the drop gives it back",
               _on(FOUR, 1, 8), _on("X...............", 8, DROP), _on(FOUR, DROP, END)),
        _track("rim", "snare.rim", "the rim backbeat, and in bar 8 a short rim run, which this style takes instead of a snare roll",
               _on("....x.......x...", 1, 8), _on("....x.......xoxX", 8, DROP), _on("....x.......x...", DROP, END)),
        _track("shaker", "shaker.soft", "humanise(\"xoxoxoxoxoxoxoxo\", seed=1, velocity=0.3): uneven accents, swung; grows over the build",
               _on(shaker, 1, END), swing=0.12, moves={"level": [[1, -6], [DROP, 0]]}),
        _track("conga low", "perc.conga_low", "euclid(3, 8), the tresillo, all through", _on(pt.euclid(3, 8), 1, END)),
        _track("conga high", "perc.conga_high", "euclid(5, 16) from bar 3, ghost_notes(..., count=2) from bar 5, double_time of that for bars "
               "7 and 8: the build is more hands, not a roll",
               _on(pt.euclid(5), 3, 5), _on(high, 5, 7), _on(pt.double_time(high), 7, DROP), _on(high, DROP, END), pan=0.25,
               moves={"level": [[3, -6], [DROP, 1]]}),
        _track("open hat", "hat.open", "the off-beat lift arrives half way", _on("..x...x...x...x.", 5, END)),
        _track("pad", "pad.warm", "chords_clip(chords, 1, 9, \"spread\"); the filter opens by the move values.bright, and the level move "
               "makes it louder too", pt.chords_clip(chords, 1, DROP, "spread"),
               moves={"values.bright": [[1, 0.1], [DROP, 0.85, "slow"]], "level": [[1, -6], [DROP, 0]]}, values={"movement": 0}, sends={"hall": -9}),
        _track("bass", "bass.house", "no bass in the build; bass_follow(chords, 9, 17, rhythm=\"..x...xx..x...x.\", approach=True), "
               "between the kicks and leading into each chord",
               pt.bass_follow(chords, DROP, END, rhythm="..x...xx..x...x.", degrees=["1", "1", "5", "1", "8"], approach=True), duck=_duck()),
        _track("hook", "mallet.made_marimba", "the song's hook comes back on wood in the drop", {"tune": "hook", "from": DROP, "to": END}),
        _voice(17),
    ]
    return _score("afro_house", 122, -10, chords, tracks, "Afro house: it builds by adding hands, not by a snare roll; the percussion thickens, a pad "
                  "opens, the last beat is silence but for the voice, and the bass arrives with the drop")


BUILDUPS = {"club": club, "afro_house": afro_house}


def example(style: str) -> dict:
    """The build-up of a style, a fresh copy each time."""
    if style not in BUILDUPS:
        raise ValueError(f"there is no worked build-up for {style!r}: {', '.join(BUILDUPS)}")
    return BUILDUPS[style]()
