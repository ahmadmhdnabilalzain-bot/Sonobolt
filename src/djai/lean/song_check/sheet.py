"""One sheet per finished song: every line a value, its limit, and how it was measured (DJAI-660).

``of_build(report, folder)`` reads the report of ``groove_build`` (its checks were read on the finished MP3) and measures again, on
the MP3 itself, what the build never reads there: every bar of the grid, with a tracker and the low and high hits of the file without its
voice. ``as_text`` is what the DJ reads.

``state``: ``ok``; ``fault``: over its limit; ``unsure``: read, and it does not say; ``not measured``: nothing read it, with the reason. Only
``ok`` is a pass, and nothing here turns a missing reading into one.

Limits: 4/4. A song shifted as a whole by one amount is seen by the tracker alone. The voice taken away for the hits is the song's stem at
the level the file plays it, so its spill stays. Section names and words are estimates of their own stage (``song_map``), which says how sure
each is. No line is a listening verdict.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .. import audio_io, bar_check, bar_mend, groove_deck
from ..groove_types import BEATS

OK, FAULT, UNSURE, MISSING = "ok", "fault", "unsure", "not measured"
INTRO_BARS = 8
PHRASE = 4
ON_FILE, BY_BUILD = "on the finished MP3", "by the build, not on the finished file"
# The build's checks: (heading, what it says in plain words)
CHECKS = {"one_tempo": ("tempo", "one tempo through the file"), "song_drift": ("quantizing", "the song's own drums keep their place"),
          "grid_drift": ("quantizing", "the hits keep their place through the file"), "grid_offset": ("quantizing", "the hits sit on the grid lines"),
          "grid_switch": ("intro", "no step in timing where the song comes in"), "beat_one": ("intro", "the file starts on a beat 1"),
          "switch_on_bar": ("intro", "the song comes in on a 1"), "switch_timing": ("intro", "the hits keep their place over the entry"),
          "intro_end": ("intro", "the intro does not end louder than the song begins"), "intro_steady": ("intro", "the intro's bars are even"),
          "intro_phrase": ("intro", "the intro's chords run into the song's"), "instrumental_start": ("intro", "where the singing starts"),
          "lyric_before_entry": ("intro", "no line of the song is cut or sung before the entry"), "intro_vocal": ("leftover voice", "no voice left in the intro"),
          "intro_crop": ("loop joins", "no note cut at the loop's repeat"), "intro_gaps": ("loop joins", "no gap in the intro"),
          "clicks": ("loop joins", "no click"), "song_gaps": ("the song", "no gap the song does not have itself"), "ending": ("the song", "the end"),
          "loudness": ("level", "loudness of the file"), "intro_level": ("level", "the intro against the song"), "true_peak": ("level", "the loudest peak"),
          "intro_bass": ("bass", "the intro's bass against the song's"), "mono_bass": ("bass", "the bass in mono"),
          "audio": ("the song", "the file can be read")}
HEADINGS = ("tempo", "every bar", "quantizing", "intro", "leftover voice", "loop joins", "level", "bass", "words and sections",
            "mix points", "key", "the song")


@dataclass(frozen=True)
class Line:
    heading: str
    name: str
    state: str
    says: str                         # one plain sentence, with the number and the place
    how: str                          # how and on what it was measured
    value: float | None = None
    limit: float | None = None
    bars: tuple[int, ...] = ()        # of the finished file, from 1


@dataclass(frozen=True)
class Sheet:
    song: str                         # a number, never a title
    file: str = field(repr=False)     # may hold a title: for the machine only
    bpm: float | None
    bars: int
    lines: tuple[Line, ...]

    def faults(self) -> list[Line]:
        return [x for x in self.lines if x.state == FAULT]

    def open(self) -> list[Line]:
        """What is neither right nor wrong: unsure or not measured."""
        return [x for x in self.lines if x.state in (UNSURE, MISSING)]


Track = Callable[[str], tuple]
ON_STEMS = {"song_drift", "intro_vocal", "lyric_before_entry", "instrumental_start"}      # read on the separated parts while building


def _checked(c: dict) -> Line:
    heading, plain = CHECKS.get(c["name"], ("the song", c["name"]))
    state = MISSING if not c["judged"] else OK if c["passed"] else FAULT
    if c["name"] == "loudness" and state == FAULT and c["advisory"]:
        state = UNSURE                                        # a published wish, not a fault of the song
    if state == OK and c["why"].startswith("Warning:"):
        state = UNSURE                                        # the check lets it through and asks for an ear
    bars = (int(c["bar"]),) if c.get("bar") and state != OK else ()
    return Line(heading, c["name"], state, f"{plain}: {c['why']}", BY_BUILD if c["name"] in ON_STEMS else ON_FILE, c["value"], c["limit"], bars)


def _bars(audio: np.ndarray, rate: int, deck, bpm: float, beat1_s: float, track: Track | None, path: str) -> tuple[list[Line], int]:
    """Every bar of the finished file against its own grid."""
    beat = 60.0 / bpm
    count = int((len(audio) / rate - beat1_s) / (BEATS * beat))
    how = f"{ON_FILE}: the low and the high hits of the file" + (" without its voice" if deck is not None else "")
    if deck is None:
        inst = audio
    else:
        voice = np.zeros_like(audio)
        n = min(len(audio), len(deck.vocals))
        voice[:n] = np.asarray(deck.vocals[:n], np.float32)
        inst = audio - voice
    tracked = None
    if track is not None:
        try:
            tracked = np.asarray(track(path)[0], float)
            how += ", and a beat tracker"
        except Exception as exc:  # noqa: BLE001 - one witness fewer, and it is said
            how += f"; the beat tracker could not read it ({type(exc).__name__})"
    verdicts = bar_check.check_bars({"drums": inst, "bass": np.zeros_like(inst)}, rate, bpm, beat1_s, count, tracked=tracked)
    by = {s: [v["bar"] for v in verdicts if v["state"] == s] for s in ("off", "disputed", "not judged", "ok")}
    worst = max((abs(v["off_ms"]) for v in verdicts), default=0.0)
    limit = 1000 * bar_check.OFF_S
    lines = [Line("every bar", "bars_off", FAULT, f"{len(by['off'])} of {count} bars are off the grid, the worst by {worst:.0f} ms: {bar_mend.bar_names(by['off'])}",
                  how, worst, limit, tuple(by["off"]))] if by["off"] else []
    if by["ok"]:
        lines.append(Line("every bar", "bars_on", OK, f"{len(by['ok'])} of {count} bars are confirmed on the grid (within {limit:.0f} ms)", how, len(by["ok"]), None))
    if by["disputed"]:
        lines.append(Line("every bar", "bars_disputed", UNSURE, f"the readings contradict each other in {len(by['disputed'])} bars: {bar_mend.bar_names(by['disputed'])}",
                          how, len(by["disputed"]), None, tuple(by["disputed"])))
    if by["not judged"]:
        lines.append(Line("every bar", "bars_not_judged", MISSING, f"{len(by['not judged'])} bars have too few hits to be judged: "
                          f"{bar_mend.bar_names(by['not judged'])}", how, len(by["not judged"]), None, tuple(by["not judged"])))
    return lines, count


def _words(report: dict) -> list[Line]:
    """Section borders and words, as ``song_map`` read them, against the bars."""
    found, how = (report.get("one_tempo") or {}).get("song_map"), f"{BY_BUILD}: words heard by a speech model, names from repeated lines"
    head = "words and sections"
    if not found or not found.get("sections"):
        why = "; ".join((found or {}).get("warnings") or []) or "the build made no section map"
        return [Line(head, "sections", MISSING, f"verse, chorus and words are not known: {why}", how)]
    shift = INTRO_BARS - int(report["entry_bar"])                   # song bars to bars of the finished file
    lines = []
    for s in found["sections"]:
        first = int(s["start_bar"]) + shift + 1
        state = OK if s.get("level") in groove_deck.SURE else UNSURE
        lines.append(Line(head, f"{s['label']}_{s['index']}", state,
                          f"{s['label']} {s['index']} from bar {first} to {int(s['end_bar']) + shift}, sure: {s.get('level') or 'not said'}", how,
                          s.get("confidence"), None, (first,) if state != OK else ()))
    lyrics = found.get("lyrics") or {}
    lines.append(Line(head, "lyrics", OK if lyrics.get("matched_share") else UNSURE,
                      f"published lyrics: {lyrics.get('status') or 'not looked up'}", how, lyrics.get("matched_share"), None))
    return lines


def _points(report: dict, deck) -> list[Line]:
    """Where a mix may come in and go out."""
    if deck is None:
        return [Line("mix points", "mix_points", MISSING, "no deck of this song was made, so no way in and out of it is known", BY_BUILD)]
    leave = deck.info.get("exit") or {}
    out, sung = int(deck.exit_bar), "no chorus" not in str(leave.get("policy") or "")
    on_phrase = (out - INTRO_BARS) % PHRASE == 0                    # counted from where the song comes in
    return [Line("mix points", "mix_in", OK, f"another song can leave over bars 1 to {INTRO_BARS}; this one comes in at bar {INTRO_BARS + 1}", BY_BUILD),
            Line("mix points", "mix_out", OK if on_phrase and sung else UNSURE,
                 f"it hands over after bar {out}, {'on' if on_phrase else 'NOT on'} a phrase of {PHRASE} bars: {leave.get('policy') or 'no reason given'}", BY_BUILD, out)]


def _key(deck) -> Line:
    code = deck.info.get("camelot") if deck is not None else None
    if not code:
        return Line("key", "key", MISSING, "the key was not read", BY_BUILD)
    cents = deck.info.get("tuning_cents")
    return Line("key", "key", UNSURE, f"{code}" + (f", tuned {cents:+.0f} cents" if cents is not None else ", tuning not read")
                + ". An estimate from the middle of the song; the build does not say how sure it is", BY_BUILD, cents, None)


def of_build(report: dict, *, song: str | None = None, track: Track | None = None) -> Sheet:
    """The sheet of the file ``report["output"]`` names. ``track``: a beat tracker on a file (``grid.estimate_beats``)."""
    number = str(song or report.get("number") or "?")
    out = report.get("output") or {}
    path = Path(out.get("path") or "")
    if not path.is_file():
        why = report.get("reason") or "the build made no file"
        return Sheet(number, str(path), report.get("bpm"), 0, (Line("the song", "file", MISSING, f"there is no finished file to check: {why}", "looked for it"),))
    deck = groove_deck.load(report["deck"]) if report.get("deck") else None
    audio = audio_io.load(path)
    rate, bpm = audio_io.SAMPLE_RATE, float(report["bpm"])
    bars, count = _bars(audio, rate, deck, bpm, float(report["beat1_s"]), track, str(path))
    intro = Line("intro", "intro_bars", OK if report["intro_bars"] == INTRO_BARS else FAULT, f"the intro is {report['intro_bars']} bars long", BY_BUILD,
                 report["intro_bars"], INTRO_BARS)
    lines = [*bars, intro, *(_checked(c) for c in report.get("checks", [])), *_words(report), *_points(report, deck), _key(deck)]
    if report.get("exact") is False:
        lines.append(Line("tempo", "exact_tempo", UNSURE, "the build could not confirm that the whole-number tempo is exact", BY_BUILD))
    missing = CHECKS.keys() - {c["name"] for c in report.get("checks", [])} - {"audio"}
    lines += [Line(CHECKS[name][0], name, MISSING, f"{CHECKS[name][1]}: the build did not check it", "not read") for name in sorted(missing)]
    lines.sort(key=lambda x: HEADINGS.index(x.heading))
    return Sheet(number, str(path), bpm, count, tuple(lines))


def as_text(sheet: Sheet) -> str:
    """The sheet as the DJ reads it."""
    count = {s: sum(x.state == s for x in sheet.lines) for s in (OK, FAULT, UNSURE, MISSING)}
    out = [f"SONG {sheet.song}, {f'{sheet.bpm:g} BPM' if sheet.bpm else 'tempo not known'}, {sheet.bars} bars. "
           + ", ".join(f"{n} {s}" for s, n in count.items())]
    for heading in HEADINGS:
        if rows := [x for x in sheet.lines if x.heading == heading]:
            out.append(heading.upper())
            out += [f"  [{x.state}] {x.name}: {x.says}" + (f" (value {x.value:g}" + (f", limit {x.limit:g}" if x.limit is not None else "") + ")" if x.value is not None else "")
                    + f" | {x.how}" for x in rows]
    return "\n".join(out)


def as_dict(sheet: Sheet) -> dict:
    return asdict(sheet)
