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

import re
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt

from .. import audio_io, bar_check, bar_mend, beat_layer, count_place, groove_deck, intro_source, new_phase, pulse, slip_profile, song_repair, tempo_grid, uneven
from ..groove_types import BEATS
from ..setplan import KEY_SURE_MARGIN
from ..structure import sung
from . import notes, pattern, plain, residue

OK, FAULT, UNSURE, MISSING = "ok", "fault", "unsure", "not measured"
NOTE = "for a mix only"                    # told, and no fault and no hole: the file is asked for as the same track with an intro
OF_A_MIX, WORDS = ("mix points", "key"), "words and sections"
OF_THE_ENTRY = re.compile(r"sections|verse_1|sung_verses_1|sung_lines")      # what the words say of where the song comes in
INTRO_BARS = 8
PART = {"verses": "verse", "choruses": "chorus"}
PHRASE = 4
COUNTED, RIVAL_COUNT = (68, 140), 0.8      # BPM a song is usually counted at; a rival count repeats nearly as well
VOICE_THERE, VOICE_GONE = 0.5, 0.2                           # the voice's share of its level in the finished file: it is there; it is not
FULL_VOICE_DB, FULL_VOICE, CUT_BEATS = 12.0, 0.35, 0.5       # under the usual singing; the share of a bar sung; beats of singing that may be missing
PHASE_BARS, PHASE_ALIKE = 8, 0.8                             # bars to the end of the song that must lie beside our beat, and the share of them that must agree (both chosen)
NAMED_DB, PLAIN_OVER_DB = 2.0, 4.0                         # dB a sixteenth may differ before it is named (a clean real song reaches 1 to 2 on its loudest kicks), and plainly
KICK_DB, ALONE_DB = -9.0, 15.0                             # a hit of the laid beat as strong as a kick, this far over what the song has there: a beat of its own, not a second hit
ONTO_DB, ONTO_RISE_DB = -8.0, 2.0                          # half a kick more on a hit of the song, and heard as louder: a second hit laid onto it
ON_HIT_S, BESIDE, NAMED = 0.03, 0.35, 8                      # as near as this is the hit itself; beats from a hit that are beside it; places named one by one
NOT_SUNG = ("intro", "instrumental", "break")               # names of parts in which nobody sings
SURE_LIKE = 0.9                     # bars that match the recording less than this on the whole may be compared with the wrong ones
MIN_LINES, ON_BEAT, REST_BEATS = 8, 0.2, 1.0         # sung lines needed to say anything of the beat; beats either way that count as on it
MOST_BARS = 2 / 3                   # confirmed bars from which "steady" is said of the song
ON_FILE, BY_BUILD = "on the finished MP3", "by the build, not on the finished file"
# The build's checks: (heading, what it says in plain words)
CHECKS = {"one_tempo": ("tempo", "one tempo through the file"), "song_drift": ("quantizing", "the song's own drums keep their place"),
          "grid_drift": ("quantizing", "the hits keep their place through the file"), "grid_offset": ("quantizing", "the hits sit on the grid lines (which hit is the 1 is not proven by this)"),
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
PLAIN = "as another program would probably read it"
HEADINGS = (PLAIN, "tempo", "every bar", "quantizing", "intro", "leftover voice", "loop joins", "level", "bass", "words and sections",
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
    intro_only: bool = False          # delivered as the same track with an intro: nothing of a later mix is asked
    heard: object = None              # a ``hearing.Hearing``, when somebody listened

    def faults(self) -> list[Line]:
        return [x for x in self.lines if x.state == FAULT]

    def open(self) -> list[Line]:
        """What is neither right nor wrong: unsure or not measured."""
        return [x for x in self.lines if x.state in (UNSURE, MISSING)]


Track = Callable[[str], tuple]
# What a line that passes still cannot see: he asked for it, so that three passes are not one mistake counted three times
BLIND = {"phase_laid": "a word or a note left out or heard twice between two sounds", "count_place": "chords and bass that are pushed off the beat on purpose all through", "lines_on_beat": "a singer who starts late or early on purpose", "one_tempo": "one bar that is off, for it reads many together, and a count half a beat off", "bars_on": "a song shifted as a whole", "grid_offset": "which hit is the 1", "beat_one": "a strong off-beat looks like a shifted beat",
         "song_beat_one": "half a beat", "slip": "a slip in the first 24 bars, and one that creeps in", "map_moves": "the song's first and last four bar lines, a move under 60 ms, and one longer than about five bars", "uneven_by_us": "bars without struck hits, and a bend slower than 8 bars (the drift line's)", "half_beat": "a count half a beat out that only one of the tracker and the chords hears", "first_beat": "whether that hit is the 1", "switch_on_bar": "a 1 that is wrong in intro and song alike", "intro_vocal": "it was read on the separated voice, before the finish",
         "clicks": "a click under a drum hit", "kicks": "the intro, and the tone of a kick", "intro_crop": "it only suspects: an even fade looks the same", "mix_out": "an instrument in the middle of its line",
         "loudness": "how it sounds", "count": "which count the singer and the dancers feel", "tempo_tag": "a bar in the middle that is off", "plain_grid": "a song that lags as a whole", "source_bars": "a skip in a bar that repeats the one before"}
ON_STEMS = {"song_drift", "intro_vocal", "lyric_before_entry", "instrumental_start"}      # read on the separated parts while building


def _checked(c: dict) -> Line:
    heading, plain = CHECKS.get(c["name"], ("the song", c["name"]))
    state = MISSING if not c["judged"] else OK if c["passed"] else FAULT
    if state == MISSING and c["why"].startswith("Not applicable"):
        state = OK                                            # there is nothing here that could be wrong
    if c["name"] == "loudness" and state == FAULT and c["advisory"]:
        state = UNSURE                                        # a published wish, not a fault of the song
    if state == OK and c["why"].startswith(("Warning:", "Nothing says")):
        state = UNSURE                                        # let through with a doubt, or for want of evidence: no proof
    bars = (int(c["bar"]),) if c.get("bar") and state != OK else ()
    empty = "the check looks at where the chords change and at the hits around the entry, and found no clear sign for or against it. " if c["why"].startswith("Nothing says") else ""
    return Line(heading, c["name"], state, f"{plain}: {empty}{c['why']}", BY_BUILD if c["name"] in ON_STEMS else ON_FILE, c["value"], c["limit"], bars)


def _no_voice(audio: np.ndarray, deck) -> np.ndarray:
    if deck is None:
        return audio
    voice, n = np.zeros_like(audio), min(len(audio), len(deck.vocals))
    voice[:n] = np.asarray(deck.vocals[:n], np.float32)
    return audio - voice


def _tracked_from(track: Track, audio: np.ndarray, rate: int, from_s: float) -> np.ndarray:
    """The tracker's beats on ``audio`` from ``from_s`` on, heard by themselves, in the seconds of the whole."""
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / "song.wav"
        audio_io.save_wav(part, audio[int(from_s * rate):], rate)
        return np.asarray(track(str(part))[0], float) + from_s


def _bars(audio: np.ndarray, rate: int, deck, grid: tempo_grid.TempoGrid, track: Track | None, path: str) -> tuple[list[Line], int]:
    """Every bar of the finished file against its own grid, each stretch of one tempo by its own tempo."""
    parts = grid.parts(len(audio) / rate)
    count = grid.bars_until(len(audio) / rate)
    how = f"{ON_FILE}: the low and the high hits of the file" + (" without its voice" if deck is not None else "")
    inst = _no_voice(audio, deck).mean(axis=1)
    entry_s = grid.time_of(INTRO_BARS)
    tracked = tracked_song = None
    if track is not None:
        try:
            tracked = np.asarray(track(path)[0], float)
            tracked_song = _tracked_from(track, audio, rate, max(entry_s - 0.5, 0.0))
            how += ", and a beat tracker, on the song part by itself"
        except Exception as exc:  # noqa: BLE001 - one witness fewer, and it is said
            tracked = tracked_song = None
            how += f"; the beat tracker could not read it ({type(exc).__name__})"
    how += "; the song is read without the intro, so that no bar of it leans on what the intro is made of"
    verdicts = []
    for part in parts:
        cut, zero = inst[int(part.start_s * rate):int(part.end_s * rate)], part.start_s
        within = [None if t is None else t[(t >= part.start_s) & (t < part.end_s)] - zero for t in (tracked, tracked_song)]
        if part.first_bar == 0 and part.bars > INTRO_BARS:
            read = bar_check.check_song_apart(cut, rate, part.anchor.bpm, part.anchor.at_s - zero, part.bars, INTRO_BARS, *within)
        else:
            read = bar_check.check_bars({"drums": cut, "bass": np.zeros_like(cut)}, rate, part.anchor.bpm, part.anchor.at_s - zero, part.bars, tracked=within[1])
        verdicts += [{**v, "bar": v["bar"] + part.first_bar} for v in read]
    by = {s: [v["bar"] for v in verdicts if v["state"] == s] for s in ("off", "disputed", "not judged", "ok")}
    worst = max((abs(v["off_ms"]) for v in verdicts), default=0.0)
    limit = 1000 * bar_check.OFF_S
    lines = [Line("every bar", "bars_off", FAULT, f"{len(by['off'])} of {count} bars are off the grid, the worst by {worst:.0f} ms: {bar_mend.bar_names(by['off'])}",
                  how, worst, limit, tuple(by["off"]))] if by["off"] else []
    if by["ok"]:
        lines.append(Line("every bar", "bars_on", OK if len(by["ok"]) >= MOST_BARS * count else UNSURE, f"{len(by['ok'])} of {count} bars are steady on the grid (within {limit:.0f} ms). "
                          "This does not prove beat 1: a count half a beat off is as steady", how, len(by["ok"]), None))
    lines += _beside_from(verdicts, how)
    if by["disputed"]:
        lines.append(Line("every bar", "bars_disputed", UNSURE, f"the readings contradict each other in {len(by['disputed'])} bars: {bar_mend.bar_names(by['disputed'])}",
                          how, len(by["disputed"]), None, tuple(by["disputed"])))
    if by["not judged"]:
        lines.append(Line("every bar", "bars_not_judged", MISSING, f"{len(by['not judged'])} bars have too few hits to be judged: "
                          f"{bar_mend.bar_names(by['not judged'])}", how, len(by["not judged"]), None, tuple(by["not judged"])))
    return lines, count


def bars_off_check(report: dict, track: Track | None = None) -> dict:
    """``bars_off`` of a finished build, read on its file as the sheet reads it (``_bars``), in the form of a build's check,
    so that the build itself sees what the sheet will say. Not judged where the file cannot be read this way."""
    check = {"name": "bars_off", "passed": False, "value": None, "limit": 0, "judged": False, "advisory": True}
    path = Path((report.get("output") or {}).get("path") or "")
    try:
        deck = groove_deck.load(report["deck"]) if report.get("deck") else None
        audio = audio_io.load(path)
        lines, count = _bars(audio, audio_io.SAMPLE_RATE, deck, tempo_grid.of_report(report), track, str(path))
    except Exception as exc:  # noqa: BLE001 - not known is said, never 0
        return {**check, "why": f"Not judged: the finished file could not be read bar by bar ({type(exc).__name__}: {exc})."}
    off = next((line for line in lines if line.name == "bars_off"), None)
    if off is None and not any(line.name in ("bars_on", "bars_disputed") for line in lines):
        return {**check, "why": f"Not judged: none of the {count} bars could be read."}
    return {**check, "judged": True, "passed": off is None, "value": len(off.bars) if off else 0, "bars": list(off.bars) if off else [],
            "why": off.why if off else f"No bar of {count} reads off the grid."}


def _beside_from(verdicts: list[dict], how: str) -> list[Line]:
    """Does the song from one bar on, to its end, lie beside our beat by one and the same distance? Then a new phase begins there (``new_phase`` is the order for it)."""
    read = [v for v in verdicts if v["state"] in ("ok", "off")]
    k = len(read)
    while k and read[k - 1]["state"] == "off":
        k -= 1
    run = [v["off_ms"] for v in read[k:]]
    if len(run) < PHASE_BARS:
        return []
    middle = float(np.median(run))
    alike = sum(abs(x - middle) <= 1000 * bar_check.OFF_S for x in run)
    if alike < PHASE_ALIKE * len(run):
        return []
    first = read[k]["bar"]
    return [Line("every bar", "new_phase", UNSURE, f"from bar {first} to the end {alike} of {len(run)} bars that could be read lie {middle:+.0f} ms from our beat, all by the same: "
                 "a new phase of the recording may begin there. A groove that is played differently from there on looks the same", how, round(middle, 1), 1000 * bar_check.OFF_S, (first,))]


def _elsewhere(report: dict, path: str, until_s: float | None = None) -> list[Line]:
    """The file by its own tag alone, one straight grid, as another DJ program draws it (``plain``); of two tempos the first, up to ``until_s``."""
    head, how = PLAIN, "on the finished MP3 alone: its tempo tag, its first strong low hit, and one straight grid; no program was run"
    tag = plain.tempo_tag(path)
    try:
        told = float(tag or "")
    except ValueError:
        told = 0.0
    if not 20 < told < 400:
        return [Line(head, "tempo_tag", FAULT, f"the file has no usable tempo tag ({tag or 'none'})", how)]
    cut, whole = (plain.read_grid(_until(plain.decode(path, trimmed=t), until_s), told) for t in (True, False))
    if cut is None or whole is None:
        return [Line(head, "plain_grid", MISSING, "too few low hits to lay a grid by them", how)]
    lines = []
    drift = max(cut.drift_ms, whole.drift_ms, key=abs)
    soft, hard = 1000 * plain.DRIFT_S, 2000 * plain.DRIFT_S
    lines.append(Line(head, "tempo_tag", OK if abs(drift) <= soft else UNSURE if abs(drift) <= hard else FAULT,
                      f"the tag says {tag} BPM; by it the hits drift {drift:+.0f} ms from start to end"
                      + (f": over {soft:.0f} ms is worth a look, over {hard:.0f} ms is a fault" if abs(drift) > soft else ""), how, round(drift, 1), hard))
    worst = max((cut, whole), key=lambda x: x.worst_ms)
    off = tuple(sorted({*cut.off, *whole.off}))
    late = (f"with the encoder's start delay left in, everything comes {1000 * (whole.first_s - cut.first_s):.0f} ms later and the grid with it: no fault, and our own "
            "mixer cuts it off every file")
    if not cut.judged:
        lines.append(Line(head, "plain_grid", MISSING, "no bar has enough clear hits to be read against a plain grid; " + late, how))
    else:
        lines.append(Line(head, "plain_grid", FAULT if off else OK, "counted from the first strong low hit, not from our beat 1: "
                          f"{cut.judged} of {cut.bars} bars could be read, {len(off)} of them sit more than {1000 * plain.OFF_S:.0f} ms from the song's own pattern"
                          + (f": {bar_mend.bar_names(list(off))}" if off else "") + f"; the worst by {worst.worst_ms:.0f} ms (bar {worst.worst_bar}); " + late,
                          how, round(worst.worst_ms, 1), 1000 * plain.OFF_S, off))
    away = cut.first_s - float(report["beat1_s"])
    on = abs(away) <= plain.FIRST_S
    begins = f"a grid laid by the first low hits begins {1000 * abs(away):.0f} ms {'after' if away >= 0 else 'before'} our beat 1"
    if cut.first_s < 0:
        begins += ", before the sound starts: the file may begin inside a hit"
    lines.append(Line(head, "first_beat", OK if on else UNSURE, begins + (", so on it. That a hit is there does not prove it is the 1" if on else
                      f" ({away * told / 60.0:+.2f} beats). Another program may set its first beat there. A song may leave its 1 empty on purpose; where other readings doubt our count too, "
                      "this one stands with them"),
                      how, round(1000 * away, 1), 1000 * plain.FIRST_S))
    return lines


def _until(mono: np.ndarray, end_s: float | None) -> np.ndarray:
    return mono if end_s is None else mono[:int(end_s * plain.RATE)]


def _tempos(grid: tempo_grid.TempoGrid, exit_bar: int | None) -> list[Line]:
    """A song of two tempos: which bars have which, and whether it is left before the change."""
    if grid.one:
        return []
    change = grid.anchors[1]
    how = f"{BY_BUILD}; every bar is read against the tempo it is in, other programs read the whole file by its tag, the first tempo"
    says, at = f"{grid.told()} ({change.at_s:.1f} s into the file)", change.bar + 1
    if change.bar <= INTRO_BARS:
        return [Line("tempo", "two_tempos", FAULT, f"{says}: the song comes in after its change, so the intro is not in its tempo", how, None, None, (at,))]
    if exit_bar is None:
        return [Line("tempo", "two_tempos", UNSURE, f"{says}; where it is left is not known", how)]
    before = exit_bar < change.bar
    return [Line("tempo", "two_tempos", OK if before else UNSURE, f"{says}; it is left at the start of bar {exit_bar + 1}, " + ("before the change" if before else
                 "not before the change: the next song has to meet the second tempo"), how, None, None, () if before else (at,))]


def _drums(found: pattern.Pattern | None) -> str:
    if found is None:
        return "Where kick and clap come round could not be read"

    def places(beats: tuple[float, ...]) -> str:
        return ", ".join(f"{b:g}" for b in beats) or "none"
    return (f"Kick and clap come round after {found.repeats} of our beats ({found.repeats / BEATS:g} bars); the kick falls on beat {places(found.kicks)} of our bar, "
            f"the clap band on {places(found.claps)}")


def _count(path: str, bpm: float, drums: pattern.Pattern | None = None, until_s: float | None = None) -> Line:
    """The tempo we count, half and double of it, how well the file repeats at each, where its drums come round, and what 8 bars last. He decides which count is right."""
    how = "on the finished MP3: how well its hits repeat after 1, 2, 4 and 8 beats at each tempo, 5 is perfect; the usual range is a choice, not a measurement; the drums by their hits from bar 9 on, over the whole song"
    x, usual = _until(plain.decode(path, trimmed=True), until_s), COUNTED[0] <= bpm <= COUNTED[1]
    here = pulse.score_at(x, plain.RATE, bpm)
    others = [(b, pulse.score_at(x, plain.RATE, b)) for b in (bpm / 2, 2 * bpm)]
    rivals = [b for b, score in others if COUNTED[0] <= b <= COUNTED[1] and score >= RIVAL_COUNT * here]
    says = f"counted at {bpm:g} it repeats {here:.1f} of 5; " + ", ".join(f"at {b:g} {score:.1f}" for b, score in others)
    says += ". " + _drums(drums) + "; " + ", ".join(f"{INTRO_BARS} bars last {INTRO_BARS * 60.0 * BEATS / b:.1f} s at {b:g}" for b in (bpm, bpm / 2, 2 * bpm))
    if rivals and not usual:
        return Line("tempo", "count", UNSURE, f"{says}. {bpm:g} is outside what is usually counted ({COUNTED[0]} to {COUNTED[1]}), {rivals[0]:g} is inside: an intro of 8 bars may be 4 or 16 of "
                    "the song's own", how, round(here, 2), pulse.CLEAR)
    if here < pulse.CLEAR:
        return Line("tempo", "count", UNSURE, says + ": no tempo of these is clear", how, round(here, 2), pulse.CLEAR)
    return Line("tempo", "count", OK, says, how, round(here, 2), pulse.CLEAR)


def _laid(report: dict) -> list[Line]:
    """What came of the bars that were ordered to be laid again (``lay_bars``)."""
    rows = (report.get("one_tempo") or {}).get("laid_bars") or []
    if not rows:
        return []
    shift = INTRO_BARS - int(report["entry_bar"])
    told = "; ".join(f"bars {x['bars'][0] + shift} to {x['bars'][1] + shift}: " + (f"done at {x['speed_pct']:+.1f} % speed, wrong kicks {x['before']} before and {x['after']} after"
                                                                                   if x["done"] else f"NOT done, {x['why']}")
                     + (f", inside the run the worst bar lies {x['drift_ms']:.0f} ms from its beats" if x["done"] and x["drift_ms"] is not None else "") for x in rows)
    loose = [x["drift_ms"] for x in rows if x["done"] and x["drift_ms"] is not None and x["drift_ms"] > 1000 * plain.OFF_S]
    if any(x["done"] for x in rows):
        copies = [bar + shift for bar in (report.get("one_tempo") or {}).get("laid_in_intro") or []]
        told += f"; the intro plays {bar_mend.bar_names(copies)} too and was made again with them" if copies else "; nothing else was changed but the volume of the whole file"
    return [Line("the song", "laid_bars", UNSURE if loose or any(not x["done"] and x["before"] != 0 for x in rows) else OK, told + (". Shorter runs hold a wandering player closer" if loose else ""),
                 f"{BY_BUILD}: kicks counted as on this sheet, against the untouched song", max(loose, default=None), 1000 * plain.OFF_S if loose else None)]


def _phased(report: dict) -> list[Line]:
    """What came of the order to lay the song again from a bar on (``new_phase``)."""
    rows, shift = (report.get("one_tempo") or {}).get("new_phases") or [], INTRO_BARS - int(report.get("entry_bar") or 0)
    if not rows:
        return []
    def seam(x: dict) -> str:
        found = x["seam"]
        beat = "" if found["beat_ms"] is None else f", the beat steps by {found['beat_ms']:+.0f} ms across it"
        measured = f"level jumps {found['level_db']:.1f} dB (its own bar lines up to {found['usual'][0]:.1f}), sound changes {found['spectrum']:.2f} ({found['usual'][1]:.2f}){beat}"
        return (f"NOT whole: {'; '.join(found['faults'])}" if found["faults"] else "as whole as the song's own bar lines") + f": {measured}" + (f"; not measured: {'; '.join(found['open'])}" if found["open"] else "")
    told = "; ".join(f"from bar {x['bar'] + shift} on laid again on its own beat one, {x['moved_beats']:+.2f} beats from where ours was, the join {seam(x)}" if x["done"]
                     else f"ordered from bar {x['ordered_bar'] + shift}, NOT done: {x['why']}" for x in rows)
    joins = [x["seam"] for x in rows if x["done"]]
    state = FAULT if any(j["faults"] for j in joins) else UNSURE if any(j["open"] for j in joins) or not all(x["done"] for x in rows) else OK
    return [Line("the song", "phase_laid", state, told, f"{BY_BUILD}: the join against every other bar line of the song, each part for a sound cut there, the drum strokes on both sides", None, None,
                 tuple(x["bar"] + shift for x in rows if x["done"]))]


def _timed_by_notes(report: dict) -> list[Line]:
    """For a song whose drums cannot time it: whether its stretches keep their place by the starts of its bass and melody notes (``notes``)."""
    drift = next((c for c in report.get("checks", []) if c["name"] == "song_drift"), None)
    if drift is None or drift["judged"]:
        return []
    found = report.get("notes_timing")
    how = f"{BY_BUILD}: starts of bass and melody notes against the sixteenths, {notes.BLOCK} bars at a time, each part against its own middle; a song beside the grid as a whole is not seen"
    if not found or not found["judged"]:
        why = (found or {}).get("why") or "the build did not read its notes"
        return [Line("quantizing", "notes_timing", MISSING, f"not judged: its drums cannot time the song, and {why}. NOTHING says that it keeps its place, so it cannot count as clean", how)]
    worst, bar = float(found["worst_ms"]), int(found["worst_bar"]) + INTRO_BARS
    parts = " and ".join(sorted({notes.NAMES[b["part"]] for b in found["blocks"]}))
    state = OK if abs(worst) <= notes.OK_MS else FAULT if abs(worst) > notes.FAULT_MS and found["both"] else UNSURE
    agree = "" if state == OK else ", bass and melody say the same" if found["both"] else ", but bass and melody do not both say so"
    return [Line("quantizing", "notes_timing", state, f"the drums cannot time this song; by its {parts} notes the stretch from bar {bar} lies {worst:+.0f} ms against the middle of the song, the farthest{agree}",
                 how, worst, notes.FAULT_MS, () if state == OK else (bar,))]


# stages whose error the build goes on from, and what the file then lacks; ``NoLoop`` is the loop stage's own answer
BROKEN = {"groove_loop": "the song's own groove could not be built, so the intro is a made beat",
          "beat_under": "the beat the intro needs could not be laid, so the intro and the verse go without it"}


def _broke(report: dict) -> list[Line]:
    """A crash the build went on from: without this line the file only sounds different. The error's kind alone, for its text may hold a name."""
    rows = [(t["stage"], str(t.get("reason")).split(":")[0]) for t in report.get("trace") or [] if t.get("decision") == "failed" and t.get("stage") in BROKEN]
    return [Line("intro", f"{stage}_broke", FAULT, f"{BROKEN[stage]}: the program broke ({kind})", BY_BUILD) for stage, kind in rows if kind != "NoLoop"]


# What must be read of a song's grid, each by any one of its lines (DJAI-649: a grid that cannot be read is not known)
GRID_READ = {"the tempo": ("one_tempo",), "the song's own drift": ("song_drift", "notes_timing"), "the drift in the finished file": ("grid_drift",),
             "where the hits sit": ("grid_offset", "plain_grid"), "the timing at the entry": ("switch_timing", "grid_switch")}


def _grid_known(lines: list[Line]) -> list[Line]:
    """One line that says "not known", with the reasons, where nothing read a part of the song's grid; none where all of it was read."""
    unread = {what: rows for what, names in GRID_READ.items()
              if (rows := [x for x in lines if x.name in names]) and all(x.state == MISSING for x in rows)}
    if not unread:
        return []
    why = "; ".join(x.says for rows in unread.values() for x in rows)
    return [Line("quantizing", "grid_known", MISSING, f"not known: {', '.join(unread)}. The file is not ready while this line is here. {why}",
                 "the lines that should have read it")]


def _made_from(report: dict) -> list[Line]:
    """Which bar of the untouched song plays in each bar of the intro (``intro_source``)."""
    try:
        rows = intro_source.intro_bars({"intro_bars": report["intro_from"]}) if report.get("intro_from") else []
    except (KeyError, TypeError, ValueError):
        rows = []
    how = f"{BY_BUILD}: found by laying each intro bar over the song; both count from 1"
    if not rows:
        return [Line("intro", "intro_from", MISSING, "which song bars the intro is made from is not known", how)]
    told = ", ".join(f"{bar} from {f'song bar {source}' if source else 'a made beat only'}" for bar, source, _ in rows)
    return [Line("intro", "intro_from", OK, f"intro bar {told}; the song itself goes on with its bar {int(report['entry_bar']) + 1}", how)]


def _made_kicks(report: dict) -> tuple[list[float], set[int]]:
    """``(the record's seconds at which the build says a kick of its own made beat lies, the file's bars from 1 where it laid a made beat and did not say)``."""
    clock = (report.get("one_tempo") or {}).get("source_map") or []
    written, unknown = [], set()
    for run in ((report.get("groove") or {}).get("beat_under") or {}).get("runs") or []:
        if run.get("source") != "made":
            continue
        if "kicks_at_s" in run and len(clock) > 1:
            written += [tempo_grid.source_at(clock, float(t)) for t in run["kicks_at_s"]]
        else:
            first, last = run["bars"]                                          # the song's, from 0, both included
            unknown |= {bar + INTRO_BARS - int(report["entry_bar"]) + 1 for bar in range(int(first), int(last) + 1)}
    return written, unknown


def _placed(report: dict, file: np.ndarray, mono: list, grid: tempo_grid.TempoGrid) -> plain.Kicks:
    """The finished file against the recording (``mono``: it and its drums), from bar 9 on, at the places the build noted."""
    song, origin = report["one_tempo"], report["origin"]
    natives = tempo_grid.natives(song, grid)
    at = report.get("entry_source_s")                              # the build's own clock: where the recording plays what the file has at bar 9
    changed = [] if grid.one else tempo_grid.changes(song)
    later = [there for change in changed if (there := tempo_grid.source_at(song.get("source_map"), float(change["at_s"]))) is not None]
    return plain.compare_song(file, *mono, grid=grid, from_bar=INTRO_BARS, natives=natives, placed=at is not None, later_s=later, seams=new_phase.seams(song, INTRO_BARS - int(report["entry_bar"])),
                              about_s=origin["first_beat_s"] + int(report["entry_bar"]) * 60.0 * BEATS / natives[0] if at is None else float(at),
                              clock=song.get("source_map") or [], made=_made_kicks(report)[0])


def beside_the_recording(report: dict, file: np.ndarray, grid: tempo_grid.TempoGrid) -> tuple[np.ndarray, tuple] | None:
    """The recording (mono at ``plain.RATE``) and where each bar of the song part of ``file`` lies in it; None when it is not at hand."""
    origin = report.get("origin")
    if not origin or not (report.get("one_tempo") or {}).get("native_bpm"):
        return None
    mono = [audio_io.load(p).mean(axis=1) if p else None for p in (origin["source"], origin["drums"])]
    return mono[0], _placed(report, file, mono, grid).walk


def _against_source(report: dict, path: str, grid: tempo_grid.TempoGrid) -> tuple[list[Line], tuple]:
    """Every low drum hit of the source against the same place of the file, and how much of the source each bar takes; and where each bar lies in it."""
    head, origin = "the song", report.get("origin")
    if not origin or not (report.get("one_tempo") or {}).get("native_bpm"):
        return [Line(head, "kicks", MISSING, "the kicks were not compared: the untouched song was not at hand", "not read")], ()
    how = f"the low end of the finished MP3 against the untouched song, from bar {INTRO_BARS + 1} on, at every low drum hit" + (" of its drums" if origin["drums"] else "")
    mono = [audio_io.load(p).mean(axis=1) if p else None for p in (origin["source"], origin["drums"])]
    how += ("; a kick is told only where it reads so both at the place the sound fits and at the place of the build's map, and a hit of the song moved by "
            f"{1000 * plain.MOVED_S:.0f} ms or less is not told as new; a second hit 10 dB under the kick is not seen")
    at, file = report.get("entry_source_s"), plain.decode(path, trimmed=True)
    found = _placed(report, file, mono, grid)
    how += "; the song's place in it as the build noted it" if at is not None else "; the build did not note the song's place in it, so it was looked for by its sound"
    unwritten = _made_kicks(report)[1]                          # a second hit there may be the made beat's own kick
    unsaid = tuple(bar for bar in found.extra if bar in unwritten)
    extra = tuple(bar for bar in found.extra if bar not in unwritten)
    bad = tuple(sorted({*found.gone, *found.weak, *extra}))
    blind = f"; {len(found.blind)} bars found no match in the song and were not compared, which says nothing of their sound: {bar_mend.bar_names(list(found.blind))}" if found.blind else ""
    if not found.compared:
        return [Line(head, "kicks", MISSING, "no low drum hit could be compared" + blind, how, None, None, found.blind)], found.walk
    kinds = [f"{len(bars)} {what} ({bar_mend.bar_names(sorted(set(bars)))})" for bars, what in (
        (found.gone, "are missing"), (found.weak, f"are weaker, the worst by {-found.weakest_db:.0f} dB"), (extra, "have a second hit the song lacks")) if bars]
    says = f"from bar {INTRO_BARS + 1} on, the intro not compared: of {found.compared} low drum hits of the song " + (", ".join(kinds) or "none is missing, weaker or doubled")
    if found.thin:
        says += (f"; {len(found.thin)} more have their stroke but a weaker low end ({bar_mend.bar_names(sorted(set(found.thin)))}): kick and bass can thin each other out when a song is "
                 "stretched, or only a hat is left there")
    if found.stronger:
        says += (f"; {len(found.stronger)} hits of the song are louder in ours, by up to {max(db for _, db in found.stronger):.0f} dB "
                 f"({bar_mend.bar_names(sorted({bar for bar, _ in found.stronger}))}): a level, no second hit")
    if unsaid:
        says += (f"; {len(unsaid)} more have a second hit where the build laid a made beat and did not write down its kicks ({bar_mend.bar_names(sorted(set(unsaid)))}): "
                 "not known whether it is ours")
    says += f". The bars match the untouched song by {found.like:.2f} (1 is the same)"
    lost = at is None and found.like < SURE_LIKE
    if lost:                                                       # compared with the wrong bars, every kick is suspect and none is proven wrong
        says += ". The build did not note where the song lies in the recording and the place found by sound fits badly: this comparison may be of other bars and proves nothing"
    state = UNSURE if lost else FAULT if bad else UNSURE if found.blind or found.thin or unsaid else OK
    lines = [Line(head, "kicks", state, says + blind, how, len(found.gone) + len(found.weak) + len(extra), 0,
                  bad or tuple(sorted({*found.thin, *unsaid})) or found.blind)]
    pace = (f"; the song's bars were {100 * found.pace[0]:.1f} to {100 * found.pace[1]:.1f} % as long as its usual bar before they were put on one tempo" if found.pace else "")
    even = f"every bar takes as much of the untouched song as the bars around it (within {100 * plain.ODD:.0f} %)"
    lines.append(Line(head, "source_bars", UNSURE if found.odd else OK, "something may be skipped, repeated or squeezed: a bar takes clearly more or less of the untouched song "
                      f"than the bars around it: {bar_mend.bar_names(list(found.odd))}{pace}" if found.odd else even + pace, how.split(", at every")[0], len(found.odd), 0, found.odd))
    return [*lines, _low_sixteenths(report, mono[0], mono[1], file, found.walk), *_added(report, mono, file, found.walk, grid)], found.walk


def _low_sixteenths(report: dict, source: np.ndarray, drums: np.ndarray | None, file: np.ndarray, walk: tuple) -> Line:
    """Where the low end of the finished song is louder or weaker than the recording's, a sixteenth at a time: what decides on second hits and on what a laid beat did.

    The coordinator's rule (29 December 2026): the eight bars of intro are not compared, our beat is meant to be there; after them a difference is a fault where nothing was laid and where
    a beat was laid although the song's own drums play; where the song has no drums of its own the laid beat is what was wanted, and its places are named without blame."""
    how = (f"the low end (under 150 Hz) of the finished MP3 against the untouched song from bar {INTRO_BARS + 1} on, every sixteenth at one level for the whole song; the song's drums play in a bar "
           f"when its own drum part has low strokes on {beat_layer.OWN_DRUM_STROKES} of the beats and is no leakage (within {beat_layer.OWN_DRUMS_UNDER_DB:g} dB of the song)")
    read = residue.sixteenths(file, source, walk, plain.RATE)
    if not read:
        return Line("the song", "low_sixteenths", MISSING, "the file could not be laid beside the untouched song", how)
    laid, by, plays = _laid_bars(report), {(x.bar, x.place): x for x in read}, _drums_play(drums, source, walk)
    plainly, slightly, wanted = [], [], []
    for x in read:
        in_laid = x.bar + INTRO_BARS in laid
        if abs(x.over) <= NAMED_DB:
            continue
        before = by.get((x.bar, x.place - 1) if x.place else (x.bar - 1, 15))
        if in_laid and (_is_laid_kick(x) or before is not None and _is_laid_kick(before) and x.file_db < before.file_db):
            continue                                            # a kick of the laid beat where the song has none, and its tail
        told = (x.bar + INTRO_BARS + 1, f"bar {x.bar + INTRO_BARS + 1} beat {x.place // 4 + 1}.{x.place % 4 + 1} {x.over:+.0f} dB ({x.file_db:.0f}, the song {x.song_db:.0f})"
                + (" laid" if in_laid else ""))
        (wanted if in_laid and not plays.get(x.bar, True) else plainly if abs(x.over) >= PLAIN_OVER_DB else slightly).append(told)
    says = [f"{len(rows)} {what}: " + ", ".join(t for _, t in rows[:NAMED]) + (f" and {len(rows) - NAMED} more" if len(rows) > NAMED else "")
            for rows, what in ((plainly, "sixteenths are clearly louder or weaker than in the song"), (slightly, "a little"),
                               (wanted, "are our beat, by the rule: the song's own low drum does not strike in these bars")) if rows]
    bars = tuple(sorted({b for b, _ in plainly or slightly}))
    return Line("the song", "low_sixteenths", FAULT if plainly else UNSURE if slightly else OK, ("; ".join(says) or f"no sixteenth of the low end differs by more than {NAMED_DB:g} dB")
                + ". Beat 2.3 is the third sixteenth of beat 2; levels in dB under a usual kick, \"laid\": in a bar where the build laid a beat", how, len(plainly), 0, bars)


def _drums_play(drums: np.ndarray | None, source: np.ndarray, walk: tuple) -> dict[int, bool]:
    """Bar of the walk, from 0: do the song's own drums play in it? By the engine's own rule (``beat_layer.drums_play``), read on the untouched song."""
    return {} if drums is None else {k: beat_layer.drums_play(drums, source, plain.RATE, int(there * plain.RATE), int((there + long) * plain.RATE)) for k, (_, there, long, _) in enumerate(walk)}


def _is_laid_kick(x: residue.Sixteenth) -> bool:
    return x.file_db >= KICK_DB and x.song_db <= x.file_db - ALONE_DB


def _laid_bars(report: dict) -> set[int]:
    """Bars of the file, from 0, under which the build laid a beat."""
    shift = INTRO_BARS - int(report["entry_bar"])
    return {bar + shift for run in ((report.get("groove") or {}).get("beat_under") or {}).get("runs") or [] if run.get("bars") for bar in range(min(run["bars"]), max(run["bars"]) + 1)}


def _added(report: dict, mono: list, file: np.ndarray, walk: tuple, grid: tempo_grid.TempoGrid) -> list[Line]:
    """Low hits the finished song has over the recording, by what is left when the recording is taken out of it (``residue``): also right beside a kick, where the kick covers them.
    A witness beside ``low_sixteenths``: it sees softer hits, but it has been right and wrong on real songs, so it accuses nobody by itself."""
    how = f"the low end of the finished MP3 from bar {INTRO_BARS + 1} on, with the untouched song laid under it and taken out"
    hits, far = residue.standing_out(file, mono[0], walk, plain.RATE, mono[1])
    if not far:
        return [Line("the song", "added_hits", MISSING, "the file could not be laid over the untouched song", how)]
    own, _ = plain.low_hits(mono[0] if mono[1] is None else mono[1])
    laid = _laid_bars(report)
    beside, doubled, faint, alone, changed = [], [], [], [], []
    for h in hits:
        bar = round(grid.bar_at(h.file_s) * 64) / 64                      # a hair before beat 1 is beat 1
        beat_s = grid.of_bar(bar).bar_s / BEATS
        apart = float(np.abs(own - h.source_s).min()) if len(own) else 9.0
        told = (int(bar) + 1, f"bar {int(bar) + 1} beat {bar % 1 * BEATS + 1:.2f} ({h.db:+.0f} dB, {h.rise_db:+.0f} dB over the song)" + (", where the build laid a beat" if int(bar) in laid else ""))
        onto = h.kind != "weaker" and apart < ON_HIT_S or h.kind == "louder"
        (doubled if onto and h.db >= ONTO_DB and h.rise_db >= ONTO_RISE_DB else changed if onto or h.kind != "extra" else alone if apart > BESIDE * beat_s and int(bar) in laid else beside if h.plain else faint).append((*told, h.kind))

    def named(rows: list) -> str:
        return ", ".join(t for _, t, _ in rows[:NAMED]) + (f" and {len(rows) - NAMED} more" if len(rows) > NAMED else "")
    says = [f"{len(rows)} {what}: {named(rows)}" for rows, what in (
        (beside, "low hits the song does not have, beside its own or in bars where nothing was laid"),
        (doubled, "times a low hit was put onto the song's own hit, which sounds clearly louder and longer than in the recording"),
        (faint, "soft ones that may be the stretch's own trace or a soft second hit"),
        (changed, "of the song's own low hits sound clearly louder, longer or weaker than in the recording"),
        (alone, "hits of the laid beat stand where the song has none, as a laid beat does")) if rows]
    bars = tuple(sorted({b for b, *_ in ([*beside, *doubled] or faint or changed or alone)}))
    return [Line("the song", "added_hits", UNSURE if beside or doubled or faint or changed else OK, ("; ".join(says) or "nothing stands out of the low end that the song does not have") + f". The first dB is against a usual kick; {far}",
                 how, len(beside) + len(doubled), 0, bars if beside or doubled or faint or changed else ())]


def _on_beats(starts: list[float], what: str, how: str) -> Line:
    """Do these places (in beats of the file) lie on our beats, or half a beat beside them? The one reading of singing that sees a count half a beat off."""
    on, half = (sum(abs((b - at + 0.5) % 1.0 - 0.5) <= ON_BEAT for b in starts) / len(starts) for at in (0.0, 0.5))
    state = OK if on >= MOST_BARS and on > 2 * half else FAULT if half >= MOST_BARS and half > 2 * on else UNSURE
    return Line("every bar", "lines_on_beat", state, f"{100 * on:.0f} % {what} start on one of our beats, {100 * half:.0f} % half a beat beside one", how, round(on, 2), round(MOST_BARS, 2))


def _voice_starts(deck) -> Line | None:
    """The same from the voice stem alone, for a song without placed words: where singing begins after a rest."""
    beat, grid = 6000.0 / deck.bpm, groove_deck.grid_of(deck)            # in the 10 ms steps of ``sung``
    voice = song_repair.sung(deck.vocals, audio_io.SAMPLE_RATE)
    rest = int(REST_BEATS * beat)
    starts = [int(k) + 1 for k in np.flatnonzero(voice[1:] & ~voice[:-1]) if k > rest and not voice[k + 1 - rest:k + 1].any()]
    if len(starts) < MIN_LINES:
        return None
    return _on_beats([grid.bar_at(k / 100) * BEATS for k in starts], f"of the {len(starts)} places where singing begins after a rest", "the song's voice stem at the level of the finished file; no words were needed")


def _sung(report: dict, walk: tuple, exit_s: float | None, grid: tempo_grid.TempoGrid, voice_off_s: float | None = None) -> list[Line]:
    """The song's sung lines and parts (``structure.sung``, by the seconds of the untouched song), told in bars of the finished file."""
    folder = (report.get("origin") or {}).get("structure")
    found = sung.lines_and_bars(folder) if folder and walk else None
    if not found:
        return []
    head = "words and sections"
    how = f"{BY_BUILD}: lines and parts from the song's words, their ends followed on its voice part, held words included; no word is shown"

    def bar(source_s: float) -> float | None:
        at = plain.in_file(walk, source_s)
        return None if at is None else grid.bar_at(at) + 1
    lines = []
    for name in ("verses", "choruses"):
        for part in found[name]:
            first, last = bar(part["start_s"]), bar(part["end_s"] - 0.05)
            if first is not None and last is not None:
                lines.append(Line(head, f"sung_{name}_{part['number']}", OK if part["certainty"] == "sure" else UNSURE,
                                  f"{PART[name]} {part['number']} is sung from bar {first:.1f} to bar {last:.1f}, {part['certainty']}", how))
    placed = [(a, z, row["certainty"]) for row in found["lines"] if (a := bar(row["start_s"])) is not None and (z := bar(row["end_s"] - 0.02)) is not None]
    away = len(found["lines"]) - len(placed)
    lines.append(Line(head, "sung_lines", OK if placed else MISSING, f"{len(placed)} of {len(found['lines'])} sung lines are in the song part"
                      + (f" ({away} lie before the entry, or in bars with no match)" if away else "") + ", bar where each starts and ends: "
                      + ", ".join(f"{a:.1f} to {z:.1f}{'' if sure == 'sure' else ' (' + sure + ')'}" for a, z, sure in placed), how, len(placed), None))
    if len(placed) >= MIN_LINES:
        lines.append(_on_beats([(a - 1) * BEATS for a, *_ in placed], "of the sung lines", how))
    if exit_s is not None:
        at = grid.bar_at(exit_s) + 1
        over = [(a, z) for a, z, _ in placed if a < at - 0.05 and z > at + 0.02]
        if over and voice_off_s is not None:
            lines.append(Line("mix points", "mix_out_line", OK if over[0][0] > grid.bar_at(voice_off_s) + 1 - 0.1 else UNSURE,
                              f"the line sung from bar {over[0][0]:.1f} to {over[0][1]:.1f} runs over the way out, but the voice is off from bar {grid.bar_at(voice_off_s) + 1:.1f} on"
                              + ("" if over[0][0] > grid.bar_at(voice_off_s) + 1 - 0.1 else ": the line stops at a rest inside it"), how))
        else:
            lines.append(Line("mix points", "mix_out_line", FAULT if over else OK, f"a sung line runs from bar {over[0][0]:.1f} to {over[0][1]:.1f}, over the way out" if over
                              else "no sung line runs over the way out", how, None, None, (int(at),) if over else ()))
        ends = [(z, name, part["number"]) for name in ("verses", "choruses") for part in found[name] if (z := bar(part["end_s"] - 0.05)) is not None]
        inside = [(name, part["number"]) for name in ("verses", "choruses") for part in found[name]
                  if (a := bar(part["start_s"])) is not None and (z := bar(part["end_s"] - 0.05)) is not None and a < at - 1 and z > at + 1]
        done = max((e for e in ends if e[0] <= at + 1), default=None)
        if inside:
            lines.append(Line("mix points", "mix_out_part", FAULT, f"it leaves in the middle of {PART[inside[0][0]]} {inside[0][1]}", how))
        elif done:
            lines.append(Line("mix points", "mix_out_part", OK, f"it leaves {max(at - done[0], 0):.1f} bars after the end of {PART[done[1]]} {done[2]}; no verse or chorus is under way", how))
    return lines


def _words(report: dict, bars: int) -> list[Line]:
    """Section borders and words, as ``song_map`` read them, against the bars."""
    found, how = (report.get("one_tempo") or {}).get("song_map"), f"{BY_BUILD}: words heard by a speech model, names from repeated lines"
    head = "words and sections"
    if not found or not found.get("sections"):
        why = "; ".join((found or {}).get("warnings") or []) or "the build made no section map"
        return [Line(head, "sections", MISSING, f"verse, chorus and words are not known: {why}", how)]
    shift = INTRO_BARS - int(report["entry_bar"])                   # song bars to bars of the finished file
    lines = []
    for s in found["sections"]:
        first, last = int(s["start_bar"]) + shift + 1, min(int(s["end_bar"]) + shift, bars)
        pickup = first == INTRO_BARS and last > INTRO_BARS           # the map counts the bar of its first words, the song comes in on the next 1
        first = max(first + pickup, INTRO_BARS + 1)
        if last < first:
            continue                                                # before the entry the file plays its intro, whatever the song has there
        state = OK if s.get("level") in groove_deck.SURE else UNSURE
        lines.append(Line(head, f"{s['label']}_{s['index']}", state, f"{s['label']} {s['index']} from bar {first} to {last}"
                          + (f", its first words a pickup in bar {INTRO_BARS}" if pickup else "") + f", sure: {s.get('level') or 'not said'}", how,
                          s.get("confidence"), None, (first,) if state != OK else ()))
    lyrics = found.get("lyrics") or {}
    lines.append(Line(head, "lyrics", OK if lyrics.get("matched_share") else UNSURE,
                      f"published lyrics: {lyrics.get('status') or 'not looked up'}", how, lyrics.get("matched_share"), None))
    return lines


def _level_of(vocals: np.ndarray, rate: int) -> np.ndarray:
    """Per 10 ms: does the voice sing at the level of the song's singing, not the separator's whisper of it?"""
    mono, hop = (vocals.mean(axis=1) if vocals.ndim == 2 else vocals).astype(np.float64), rate // 100
    level = 10 * np.log10(np.mean(np.square(mono[:len(mono) // hop * hop].reshape(-1, hop)), axis=1) + 1e-12)
    heard = level[level > -60]
    return level > np.percentile(heard, 75) - FULL_VOICE_DB if len(heard) else np.zeros(len(level), bool)


def _sings(voice: np.ndarray, a_s: float, b_s: float) -> float:
    part = voice[max(int(a_s * 100), 0):max(int(b_s * 100), 0)]
    return float(part.mean()) if len(part) else 0.0


def _voice_against_words(lines: list[Line], report: dict, deck, file: np.ndarray | None = None) -> list[Line]:
    """What the word reading says of the song's beginning, held against the voice itself. A matched line can be a repeat that was heard more clearly, and a part can be
    called an intro because nobody could read its words: where the voice sings at its full level the sheet says so, and names no later line as the first."""
    if deck is None:
        return lines
    grid, voice = groove_deck.grid_of(deck), _level_of(deck.vocals, audio_io.SAMPLE_RATE)
    count = len(deck.bar_frames) - 1
    sung = [_sings(voice, grid.time_of(k), grid.time_of(k + 1)) >= FULL_VOICE for k in range(count)]
    out = []
    for x in lines:
        if x.name == "lyric_before_entry" and x.value is not None and x.state != FAULT:
            first = next((k for k in range(INTRO_BARS, count - 1) if sung[k] and sung[k + 1]), None)
            out.append(x if first is None or first + 1 > x.value - 1 else _first_voice(x, report, grid, deck, first, file))
        elif (label := x.name.rsplit("_", 1)[0]) in NOT_SUNG and x.heading == "words and sections" and (m := re.search(r"from bar (\d+) to (\d+)", x.says)):
            bars = [k for k in range(int(m[1]) - 1, min(int(m[2]), count)) if sung[k]]
            whole = len(bars) >= max(2, FULL_VOICE * (int(m[2]) - int(m[1]) + 1))
            out.append(replace(x, state=UNSURE, bars=(bars[0] + 1,), says=f"{x.says}. But a voice sings there at full level in {len(bars)} of its bars ({bar_mend.bar_names([k + 1 for k in bars])}): "
                               f"voice here, words not matched, so \"{label}\" is not its name") if whole else x)
        else:
            out.append(x)
    return out


def _first_voice(line: Line, report: dict, grid, deck, bar: int, file: np.ndarray | None) -> Line:
    """``bar`` (from 0): the first bar of the song part in which the voice sings on. The line on what is sung before the entry, told by the voice."""
    voice = song_repair.sung(deck.vocals, audio_io.SAMPLE_RATE)
    at = _phrase_start(voice, grid.time_of(bar), grid.of_bar(bar).bar_s / BEATS)
    starts, entry = grid.bar_at(at) + 1, INTRO_BARS + 1
    lead = (entry - starts) * BEATS
    again = report["one_tempo"].get("gap_words") or {}
    heard = (f"a second listen, to what was left unread, heard {again['words']} words before the first matched line, but no line was matched there" if again.get("words") else "its words were not read")
    says = (f"the voice sings at full level from bar {starts:.1f} on" + (f", {lead:.1f} beats before the entry, as a pickup" if lead > 0.05 else "") + f": voice here, words not matched ({heard}). "
            f"The first MATCHED lyric line is at bar {line.value:.1f}: a later line or a repeat, not the beginning of the singing")
    state, how = UNSURE, line.how + "; and the song's voice stem at the level of the finished file"
    origin = report.get("origin") or {}
    if origin.get("vocals") and report.get("entry_source_s") is not None:
        stem = audio_io.load(origin["vocals"]).mean(axis=1)
        beat = 60.0 / float(report["one_tempo"]["native_bpm"])                                    # of the recording
        pace = grid.anchors[0].bpm / float(report["one_tempo"]["native_bpm"])                    # seconds of the recording in one of the file
        there = float(report["entry_source_s"]) + (at - grid.time_of(INTRO_BARS)) * pace
        begins = _phrase_start(song_repair.sung(stem, audio_io.SAMPLE_RATE), there + 0.02, beat)
        missing = (there - begins) / beat
        how += " and in the untouched recording"
        if missing > CUT_BEATS:                                 # the deck's voice begins later: is it in the finished file all the same?
            zero = float(report["beat1_s"])                      # the deck's clock starts at beat 1
            before = None if file is None else _voice_gain(file, stem, zero + at - (there - begins) / pace, zero + at, begins, there)
            after = None if file is None else _voice_gain(file, stem, zero + at + 0.05, zero + at + 0.05 + 2 * beat / pace, there + 0.05 * pace, there + 0.05 * pace + 2 * beat)
            if before is not None and before >= VOICE_THERE:
                starts, state = starts - missing / BEATS, OK
                says = (f"nothing sung is cut before the entry: in the recording the voice begins {missing:.1f} beats earlier than the bar line, and it is in the finished file there too, at {before:.2f} of its "
                        f"level. ") + says
            elif before is not None and after is not None and after >= VOICE_THERE and before <= VOICE_GONE:
                state = FAULT
                says = f"a line of the song is cut: in the recording the singing starts {missing:.1f} beats earlier, and the finished file does not have it there. " + says
            else:
                says = f"in the recording the singing starts {missing:.1f} beats earlier; whether the finished file has it there could not be read. " + says
        else:
            state = OK
            says = "nothing sung is cut before the entry: in the recording, too, the voice begins there. " + says
    return replace(line, state=state, says=says, how=how, value=round(starts, 2), limit=entry, bars=(int(starts),) if state != OK else ())


def _voice_gain(file: np.ndarray, stem: np.ndarray, a_s: float, b_s: float, from_s: float, to_s: float) -> float | None:
    """At what share of its level the recording's voice sounds in a stretch of the finished file: the voice stem laid under it, moved by up to 30 ms, and measured.
    None where the stretch has no voice to measure."""
    rate, n = audio_io.SAMPLE_RATE, int((b_s - a_s) * audio_io.SAMPLE_RATE)
    slack = int(0.03 * rate)
    a, b = int(a_s * rate), int(from_s * rate)
    if n < rate // 20 or a < 0 or a + n > len(file) or b - slack < 0 or int(to_s * rate) + slack + 2 > len(stem):
        return None
    band = butter(2, (200.0, 4000.0), "bandpass", fs=rate, output="sos")
    x = sosfiltfilt(band, file[a:a + n].astype(np.float64))
    voice = sosfiltfilt(band, stem[b - slack:int(to_s * rate) + slack + 2].astype(np.float64))
    voice = np.interp(np.linspace(0, len(voice) - 1, n + 2 * slack), np.arange(len(voice)), voice)
    if np.sqrt(np.mean(voice ** 2)) < 1e-4:
        return None
    fits = correlate(voice, x, mode="valid", method="fft")
    k = int(np.argmax(fits))
    return float(fits[k] / max(float(voice[k:k + n] @ voice[k:k + n]), 1e-12))


def _phrase_start(voice: np.ndarray, from_s: float, beat_s: float) -> float:
    """Back from ``from_s`` to where the singing under way there began: after a rest of a beat or more. When nobody sings there, on to the next sound."""
    k, rest = min(int(round(from_s * 100)), len(voice) - 1), max(int(beat_s * 100), 1)
    if not voice[max(k - rest, 0):k + 1].any():
        after = np.flatnonzero(voice[k:])
        return (k + int(after[0])) / 100 if len(after) else from_s
    while k > 0 and voice[max(k - rest, 0):k].any():
        k -= 1
    return (k + int(np.flatnonzero(voice[k:])[0])) / 100 if voice[k:].any() else k / 100


def _points(report: dict, deck) -> list[Line]:
    """Where a mix may come in and go out."""
    if deck is None:
        return [Line("mix points", "mix_points", MISSING, "no deck of this song was made, so no way in and out of it is known", BY_BUILD)]
    leave = deck.info.get("exit") or {}
    out, named = int(deck.exit_bar), "no chorus" not in str(leave.get("policy") or "")
    on_phrase = (out - INTRO_BARS) % PHRASE == 0                    # counted from where the song comes in
    grid = groove_deck.grid_of(deck)
    bar_s = grid.of_bar(out - 0.5).bar_s
    over, ago = song_repair.voice_at(song_repair.sung(deck.vocals, audio_io.SAMPLE_RATE), grid.time_of(out))
    voice = ("a sung sound runs over that line" if over else "nothing is sung before it" if ago is None else
             f"the last sung sound before it ends {ago:.1f} s ({ago / bar_s * BEATS:.1f} beats) earlier, held notes included")
    heard = "the song's voice stem at the level of the finished file"
    if (off := leave.get("voice_off_s")) is not None:
        voice = (f"the DJ ordered the voice off: it ends with the last sung sound before that line, at bar {grid.bar_at(off) + 1:.1f}, and the song goes on to the line without it. This is so "
                 "in the mixer's copy, not in the MP3; what the separator leaves of the voice in the other parts stays")
    elif leave.get("voice_off_why"):
        voice += f". He ordered the voice off, it was not done: {leave['voice_off_why']}"
    if over and not song_repair.ways_out(deck.vocals, audio_io.SAMPLE_RATE, grid, INTRO_BARS, len(deck.bar_frames) - 1):
        voice += (f". There is NO phrase line without a voice from bar {INTRO_BARS + song_repair.MIN_BODY_BARS + 1} to the end, so no other line is better. The way out can be played with the voice taken off "
                  f"(\"{song_repair.VOICE_OFF}\"): it stops where the last sung sound before the line ends")
    return [Line("mix points", "mix_in", OK, f"another song can leave over bars 1 to {INTRO_BARS}; this one comes in at bar {INTRO_BARS + 1}", BY_BUILD),
            Line("mix points", "mix_out", OK if on_phrase and not over else FAULT if over else UNSURE,
                 f"it hands over after bar {out}, {'on' if on_phrase else 'NOT on'} a phrase of {PHRASE} bars; {voice}", heard, out),
            Line("mix points", "mix_out_part", OK if named else UNSURE, f"which part of the song has ended there: {leave.get('policy') or 'no reason given'}", BY_BUILD)]


def _key(deck) -> Line:
    code = deck.info.get("camelot") if deck is not None else None
    if not code:
        return Line("key", "key", MISSING, "the key was not read", BY_BUILD)
    cents, margin, second = (deck.info.get(k) for k in ("tuning_cents", "key_margin", "key_second"))
    tuned = f", tuned {cents:+.0f} cents" if cents is not None else ", tuning not read"
    how = f"{BY_BUILD}: the middle half of the song, its bass and music parts; the lead over the next key is a margin, not a probability"
    if margin is None:
        return Line("key", "key", UNSURE, f"{code}{tuned}. The build does not say how sure it is", how, cents, None)
    return Line("key", "key", OK if margin >= KEY_SURE_MARGIN else UNSURE, f"{code}{tuned}; the next best is {second or 'not known'}, {margin:.2f} behind", how, margin, KEY_SURE_MARGIN)


def _place_of_count(report: dict) -> Line:
    """On which sixteenth of our beat the song's bass, chords and the rest fall (``count_place``)."""
    song = report.get("one_tempo") or {}
    read, chosen = song.get("count_place"), song.get("count_chosen")
    how = (f"{BY_BUILD}: starts of bass and melody notes, of sung lines and of low and high drum strokes, and where the chords change, each on the nearest sixteenth, over the song and by "
           f"{count_place.BLOCK} bars; a fault only where bass and chords agree")
    if not read:
        return Line("tempo", "count_place", MISSING, "where in the beat the bass and the chords fall was not read", how)
    state = {"on": OK, "off": FAULT, "split": UNSURE}.get(read["state"], UNSURE)
    says = read["why"] + (f": the count seems {abs(read['sixteenths'])} sixteenth{'s' if abs(read['sixteenths']) > 1 else ''} too {'early' if read['sixteenths'] > 0 else 'late'}"
                          if read["state"] == "off" else "")
    rows = "; ".join(f"{name} {'/'.join(f'{100 * s:.0f}' for s in part['share'])} (n={part['n']})" for name, part in read["parts"].items())
    says += f". Per cent on the beat/a sixteenth after/half a beat beside/a sixteenth before: {rows}" if rows else ""
    says += f". The build moved its first count by {chosen['sixteenths']:+d} sixteenths for this: count_shift by {-chosen['sixteenths']} undoes it" if chosen else ""
    return Line("tempo", "count_place", state, says, how)


def _one_of_the_song(report: dict) -> Line:
    """Beat 1 by all of the song's evidence together, as the grid stage read it (``beat_one``)."""
    read = (report.get("one_tempo") or {}).get("beat_one")
    how = f"{BY_BUILD}: harmony, bass, kick against clap, sung lines and a tracker, over the whole song; half a beat off is not among its answers"
    if not read:
        return Line("every bar", "song_beat_one", MISSING, "which beat of the bar is the 1 was not read", how)
    backers = ", ".join(f"{k.replace('_', ' ')} says beat {int(v) + 1}" for k, v in (read.get("first_choices") or {}).items()) or "the build did not note which readings said so"
    if not read["known"]:
        state, says = UNSURE, "which beat of the bar is the 1 is not known" + (f": {read['open']}" if read.get("open") else "")
    elif read["shift_beats"]:
        state, says = FAULT, f"the 1 is heard {read['shift_beats']} beats after our bar line"
    else:
        state, says = OK, "the 1 is heard on our bar line"
    by_blocks = f"; its readers did not lead by the limit, settled because {read['settled_by']}" if read.get("settled_by") else ""
    return Line("every bar", "song_beat_one", state, f"{says} ({backers}; lead {read['margin']:g}{by_blocks})", how, read["shift_beats"] if read["known"] else None, 0)


def _half_beat(report: dict) -> list[Line]:
    """The build's reading of half a beat (``half_beat.by_drums``). It only accuses: where the tracker and the chord changes both say half a beat beside. Otherwise it tells what was read and
    holds nothing back. Never a fault until it has been tried on every built song."""
    read = (report.get("one_tempo") or {}).get("half_beat_drums")
    if not read:
        return []
    accused, readings = read["verdict"] == "off", read.get("readings") or {}
    says = ("our beats lie half a beat beside the song's, by the tracker and the chord changes both" if accused
            else "nothing accuses the count of half a beat (only the tracker and the chord changes together would)")
    told = []
    for name, words in (("tracker", "tracker"), ("chords", "chords"), ("kick_snare", "kick and snare"), ("hat", "hat")):
        row = readings.get(name) or {}
        count = f" ({row['on']} on : {row['half']} half)" if name in ("tracker", "chords") and "on" in row else ""
        told.append(f"{words} {'nothing' if row.get('says') is None else {'on': 'on', 'off': 'half beside'}[row['says']]}{count}")
    why = read.get("why") or f"{read.get('bars', 0)} bars of a plain groove; {', '.join(told)}"
    how = f"{BY_BUILD}: a tracker's beats and the chord changes on the bars of a plain groove; kick, snare and hats are told and decide nothing"
    return [Line("every bar", "half_beat", UNSURE if accused else OK, f"{says}: {why}", how)]


SLIPS = {1: "a sixteenth", 2: "half a beat", 4: "a beat"}


def _slip(mono: np.ndarray, rate: int, grid: tempo_grid.TempoGrid, count: int) -> Line:
    """Whether the count slips inside the finished file (``slip_profile``): the song against itself, no tracker."""
    found = slip_profile.read(mono, rate, np.array([grid.time_of(k) for k in range(count + 1)]))
    how = f"{ON_FILE}: the rises on the sixteenths of each {slip_profile.BLOCK} bars, in three bands, against the earlier bars; no tracker"

    def named(sizes: list) -> str:
        words = [SLIPS[s] for s in sizes]
        return " or ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)
    if found["verdict"] == "slip":
        late = found["sixteenths"]
        return Line("every bar", "slip", FAULT, f"the count slips: from bar {found['bar']} the sound comes {SLIPS[abs(late)]} {'later' if late > 0 else 'earlier'} against the grid than before",
                    how, float(late), 0, (found["bar"],))
    if found["verdict"] != "ok":
        return Line("every bar", "slip", UNSURE, "a slip inside the song: not known, its drum pattern or its length cannot tell one", how)
    says, untold = f"no slip by {named(found['told'])}", found["untold"]
    if 4 in found["told"]:
        says += " (a whole beat is often not tellable; ok is no guarantee)"
    if untold:
        says += f"; by {named(untold)}: not known, this drum pattern {'repeats on the beat' if untold == [4] else 'cannot tell it'}"
    if 4 not in found["told"]:
        says += "; ok is no guarantee"
    return Line("every bar", "slip", OK, says, how)


def _uneven(report: dict, mono: np.ndarray, rate: int, grid: tempo_grid.TempoGrid, count: int) -> Line:
    """Whether the build made the song's own drums less even than they were played (``uneven.read``): every bar of the song part, and every intro bar whose song bar the build noted."""
    head, how = "every bar", (f"{ON_FILE}: the recording's own drum hits in the recording and in the finished file, each off its own straight line over {' and '.join(map(str, uneven.WINDOWS))} bars; "
                               "the build's map of bar lines says where to look")
    origin, clock = report.get("origin") or {}, (report.get("one_tempo") or {}).get("source_map") or []
    if not (origin.get("source") and origin.get("drums") and len(clock) > 1):
        return Line(head, "uneven_by_us", MISSING, "the recording, its drums part or the build's time map was not at hand", "not read")
    intro = [row[0] for row in (report.get("intro_from") or [])][:INTRO_BARS]      # song bar from 0, None: a made beat only
    laid = {bar for run in ((report.get("groove") or {}).get("beat_under") or {}).get("runs") or [] if run.get("bars")
            for bar in range(min(run["bars"]), max(run["bars"]) + 1) if bar not in (run.get("own_drums_bars") or ())}      # the song's bars where what is heard is not its own drums
    places = []
    for bar in range(count):
        of_song = bar - INTRO_BARS + int(report["entry_bar"]) if bar >= INTRO_BARS else intro[bar] if bar < len(intro) else None
        if of_song is None or of_song in laid or not 0 <= of_song < len(clock) - 1:
            continue
        of_song = int(of_song)
        (a, _), (b, _) = clock[of_song], clock[of_song + 1]
        rec = [tempo_grid.source_at(clock, a + j * (b - a) / BEATS) for j in range(BEATS)]
        places.append((bar + 1, of_song, np.array(rec), np.array([grid.time_of(bar + j / BEATS) for j in range(BEATS)])))
    source, drums = (audio_io.load(origin[k]).mean(axis=1) for k in ("source", "drums"))
    found = uneven.read(source, drums, mono, rate, places)
    judged, read = found["judged"], len(places)
    unread = count - read
    rest = [f"{words} {bar_mend.bar_names(bars)}" for words, bars in (
        ("the recording itself is not even in", found["uneven"]), (f"under {uneven.STRUCK} struck beats in", [u["bar"] for u in found["unknown"]])) if bars]
    told = (f"{judged} of {read} bars judged, the most {found['worst_ms']:.0f} ms" + (f"; not known: {'; '.join(rest)}" if rest else "")
            + (f"; {unread} bars not read (a beat of ours lies there, or no song bar is noted for them)" if unread else "")
            + "; a move under about 12 ms is never seen, and one under 30 ms can be missed where the playing is loose")
    if found["verdict"] == "fault":
        says = "; ".join(f"bar {r['bar']} (song bar {r['song_bar']}) by {r['ms']:.0f} ms" + (f", around it {bar_mend.bar_names(r['around'])}" if r["around"] else "") for r in found["off"])
        return Line(head, "uneven_by_us", FAULT, f"we made it less even than it was played: {says}. {told}", how, found["worst_ms"], None, tuple(r["bar"] for r in found["off"]))
    state = OK if judged >= slip_profile.SPEAKING * read and judged else UNSURE
    return Line(head, "uneven_by_us", state, f"no bar we made less even than it was played: {told}", how, found["worst_ms"], None)


def _map_moves(report: dict, count: int) -> Line:
    """Bar lines the build's map moves and the drummer does not (``uneven.moves``): a fault where that place is heard in the file."""
    head, how = "every bar", f"{BY_BUILD}: the build's map of bar lines against the recording's drums part; the file is not read"
    origin, clock = report.get("origin") or {}, (report.get("one_tempo") or {}).get("source_map") or []
    if not (origin.get("drums") and len(clock) > 1):
        return Line(head, "map_moves", MISSING, "the recording's drums part or the build's time map was not at hand", "not read")
    found = uneven.moves(audio_io.load(origin["drums"]).mean(axis=1), audio_io.SAMPLE_RATE, clock)
    if not found["read"]:
        return Line(head, "map_moves", UNSURE, "not known: no bar line could be read", how)
    entry, intro = int(report["entry_bar"]), [row[0] for row in (report.get("intro_from") or [])][:INTRO_BARS]

    def in_file(song_bar: int) -> int | None:
        """The bar of the file (from 1) that begins with this bar line of the song; None where the file does not hold it."""
        k = song_bar - 1
        if k >= entry and (at := k - entry + INTRO_BARS) < count:
            return at + 1
        return intro.index(k) + 1 if k in intro else None
    heard = [(row, at) for row in found["off"] if (at := in_file(row["song_bar"])) is not None]
    unheard = [row["song_bar"] for row in found["off"] if in_file(row["song_bar"]) is None]
    rest = f"; not heard in this file: song {bar_mend.bar_names(unheard).replace('bars', 'bar') if len(unheard) == 1 else bar_mend.bar_names(unheard)}" if unheard else ""
    if heard:
        says = "; ".join(f"the line that begins song bar {row['song_bar']} (bar {at} of the file) by {row['map_ms']:.0f} ms, the drummer {row['hits_ms']:.0f} ms"
                         + (f", around it song {bar_mend.bar_names(row['around'])}" if row["around"] else "") for row, at in heard)
        return Line(head, "map_moves", FAULT, f"the build's map moves a bar line the drummer does not: {says}{rest}", how,
                    heard[0][0]["map_ms"], 1000 * uneven.MOVE_S, tuple(at for _, at in heard))
    return Line(head, "map_moves", OK, f"no bar line in this file is moved that the drummer does not move: {found['read']} bar lines read{rest}", how)


def _one_run(line: Line, segments: list) -> Line:
    """A cut note is looked for where a loop repeats. An intro played in one run has no such place, whatever the sound at its fifth bar is like."""
    if line.name != "intro_crop" or line.state != UNSURE or len(song_repair.runs(segments or [])) != 1:
        return line
    return replace(line, state=OK, says="the intro is eight bars of the song in one run: nothing repeats, so no note can be cut at a repeat", value=None, limit=None, bars=())


def _in_file_bars(line: Line, entry_bar: int) -> Line:
    """The build tells the first lyric line by the bars and seconds of the song; here by the bars of the file, as every other line."""
    if line.name == "instrumental_start" and line.value is not None and line.state == OK:
        return replace(line, says=f"where the singing starts: {line.value:g} bars into the file" + (f", a pickup of {(INTRO_BARS - line.value) * BEATS:.1f} beats before the entry"
                                                                                                    if line.value < INTRO_BARS else ""))
    if line.name != "lyric_before_entry" or line.value is None:
        return line
    at, limit = line.value + INTRO_BARS - entry_bar + 1, INTRO_BARS + 1
    lead = (limit - at) * BEATS
    where = f"{lead:.1f} beats before the entry" if lead > 0.05 else "not before the entry"
    return replace(line, says=f"no line of the song is cut or sung before the entry: the first matched lyric line starts at bar {at:.1f} of the file, {where}"
                   + (": it is cut or loses its voice" if line.state == FAULT else ", as a pickup" if lead > 0.05 else ""), value=round(at, 2), limit=limit,
                   bars=(int(at),) if line.state != OK and at >= 1 else ())


def _bass_and_chords_hold(place: dict | None) -> bool:
    """Chords and bass each clearly on our beat by ``count_place``: the chords at least twice as often on it as half a beat beside, the bass more often on it than beside, each with enough
    events, over the song and in ``count_place.BLOCKS_AGREE`` of the blocks that hold enough to be read."""
    parts = (place or {}).get("parts") or {}
    for name, clear in (("chords", lambda s: s[0] > 0 and s[0] >= 2 * s[2]), ("bass", lambda s: s[0] > s[2])):
        part = parts.get(name)
        if not part or part["n"] < count_place.MIN_EVENTS[name] or not clear(part["share"]):
            return False
        blocks = [share for _, n, share, *_ in part["blocks"] if n >= count_place.MIN_IN_BLOCK[name]]
        if not blocks or sum(map(clear, blocks)) < count_place.BLOCKS_AGREE * len(blocks):
            return False
    return True


def _weighed(lines: list[Line], place: dict | None = None) -> list[Line]:
    """Lines that only mean something together (what the DJ asked for, 28 December): beat 1 by two readings, the bass beside the level of its intro, the singing beside where bass and
    chords fall (``place``: the build's ``count_place``)."""
    by = {x.name: x for x in lines}
    one, first = by.get("beat_one"), by.get("first_beat")
    level, bass = by.get("intro_level"), by.get("intro_bass")
    lines_on = by.get("lines_on_beat")
    beside = lines_on is not None and lines_on.state == FAULT                           # the singing, too, lies half a beat beside our count
    if beside and one and one.state == OK:                                              # the drums say the count is right: he may sing beside the beat on purpose
        by["lines_on_beat"] = replace(lines_on, state=UNSURE, says=lines_on.says + ". But the drums start on our beat: a singer beside the beat on purpose, or a wrong count")
    if beside and one and one.state == FAULT:
        by["beat_one"] = replace(one, says=f"{one.says} The singing lies beside our beats as well: two readings that do not know of each other")
    elif one and first and one.state == FAULT and first.state == OK:
        by["beat_one"] = replace(one, state=UNSURE, says=f"{one.says} But the first strong low hit stands on our beat 1: half a beat off, or a strong off-beat")
    if level and bass and bass.state == FAULT and None not in (level.value, bass.value, bass.limit) and abs(bass.value - level.value) <= abs(bass.limit):
        by["intro_bass"] = replace(bass, state=UNSURE, says=f"{bass.says} The whole intro is quieter too ({level.value:+.1f} dB against the fullest "
                                   "8 bars), so its bass is not clearly thin beside the rest of it")
    sung_at = by.get("lines_on_beat")
    if sung_at is not None and sung_at.state == FAULT and _bass_and_chords_hold(place):
        by["lines_on_beat"] = replace(sung_at, state=UNSURE, says=sung_at.says + ". But bass and chords keep to our beat: a singer beside the beat on purpose")
    ok = {n for n in ("song_beat_one", "beat_one", "lines_on_beat") if n in by and by[n].state == OK}
    settled = "song_beat_one" in ok and len(ok) > 1 and by["beat_one"].state != FAULT
    if "mix_in" in by and one and not settled:
        by["mix_in"] = replace(by["mix_in"], state=UNSURE, says=by["mix_in"].says + "; beat 1 is not proven, so neither is this")
        for name in ("mix_out", "mix_out_part"):
            if name in by and by[name].state == OK:
                by[name] = replace(by[name], state=UNSURE, says=by[name].says + "; beat 1 is not proven, so neither is the bar")
    return [by[x.name] for x in lines]


def _for_intro(lines: list[Line]) -> list[Line]:
    """Whatever matters to a later mix alone is told as a note."""
    return [replace(x, state=NOTE) if x.heading in OF_A_MIX or x.heading == WORDS and not OF_THE_ENTRY.fullmatch(x.name) else x for x in lines]


def of_build(report: dict, *, song: str | None = None, track: Track | None = None, intro_only: bool = False) -> Sheet:
    """``intro_only``: see ``Sheet``. The sheet of the file ``report["output"]`` names. ``track``: a beat tracker on a file (``grid.estimate_beats``)."""
    number = str(song or report.get("number") or "?")
    out = report.get("output") or {}
    path = Path(out.get("path") or "")
    if not path.is_file():
        why = report.get("reason") or "the build made no file"
        return Sheet(number, str(path), report.get("bpm"), 0, (Line("the song", "file", MISSING, f"there is no finished file to check: {why}", "looked for it"),))
    deck = groove_deck.load(report["deck"]) if report.get("deck") else None
    audio = audio_io.load(path)
    rate, bpm = audio_io.SAMPLE_RATE, float(report["bpm"])
    grid = tempo_grid.of_report(report)
    until = None if grid.one else grid.anchors[1].at_s
    bars, count = _bars(audio, rate, deck, grid, track, str(path))
    intro = Line("intro", "intro_bars", OK if report["intro_bars"] == INTRO_BARS else FAULT, f"the intro is {report['intro_bars']} bars long", BY_BUILD,
                 report["intro_bars"], INTRO_BARS)
    source, walk = _against_source(report, str(path), grid)
    off = (deck.info.get("exit") or {}).get("voice_off_s") if deck is not None else None
    leaves = grid.time_of(int(deck.exit_bar)) if deck is not None and deck.exit_bar is not None else None
    lines = [*_elsewhere(report, str(path), until), *_tempos(grid, None if deck is None else deck.exit_bar), *source,
             _count(str(path), bpm, pattern.read(_no_voice(audio, deck)[:None if until is None else int(until * rate)], rate, grid.time_of(INTRO_BARS), bpm), until), _place_of_count(report), *bars, _one_of_the_song(report), *_half_beat(report), _slip(audio.mean(axis=1), rate, grid, count), _uneven(report, audio.mean(axis=1), rate, grid, count), _map_moves(report, count), intro, *_broke(report), *_made_from(report), *_laid(report), *_phased(report), *_timed_by_notes(report), *(_in_file_bars(_one_run(_checked(c), (report.get("groove") or {}).get("segments")), int(report["entry_bar"])) for c in report.get("checks", [])), *_words(report, count), *_points(report, deck), _key(deck)]
    lines = _voice_against_words(lines, report, deck, audio.mean(axis=1))
    if deck is not None and (heard := _voice_starts(deck)) is not None:
        lines.append(heard)
    known = {x.name: x for x in _sung(report, walk, leaves, grid, None if off is None else off + float(report["beat1_s"]))}              # the song's own words know more of the way out than the build
    lines = [*(x for x in lines if x.name not in known and not (known and x.name == "sections" and x.state == MISSING)), *known.values()]
    if report.get("exact") is False:
        lines.append(Line("tempo", "exact_tempo", UNSURE, "the build could not confirm that the whole-number tempo is exact", BY_BUILD))
    missing = CHECKS.keys() - {c["name"] for c in report.get("checks", [])} - {"audio"}
    lines += [Line(CHECKS[name][0], name, MISSING, f"{CHECKS[name][1]}: the build did not check it", "not read") for name in sorted(missing)]
    if not grid.one:                                                      # the check read the first tempo alone
        lines = [replace(x, says=x.says.replace(CHECKS["one_tempo"][1], f"one tempo up to bar {grid.anchors[1].bar + 1}", 1)) if x.name == "one_tempo" else x for x in lines]
    lines = _weighed(lines, (report.get("one_tempo") or {}).get("count_place"))
    lines += _grid_known(lines)
    if intro_only:
        lines = _for_intro(lines)
    lines.sort(key=lambda x: HEADINGS.index(x.heading))
    return Sheet(number, str(path), bpm, count, tuple(lines), intro_only=intro_only)


def as_text(sheet: Sheet, short: bool = False) -> str:
    """The sheet as the DJ reads it. ``short``: lines that pass, and notes for a mix, are only named."""
    count = {s: sum(x.state == s for x in sheet.lines) for s in (OK, FAULT, UNSURE, MISSING, *([NOTE] if sheet.intro_only else []))}
    out = [f"SONG {sheet.song}, {f'{sheet.bpm:g} BPM' if sheet.bpm else 'tempo not known'}, {sheet.bars} bars. "
           + ", ".join(f"{n} {s}" for s, n in count.items())]
    for heading in HEADINGS:
        passed = [x.name for x in sheet.lines if short and x.heading == heading and x.state in (OK, NOTE)]
        if passed:
            out.append(f"{heading.upper()}, passed or only for a mix, as you read them before: {', '.join(passed)}")
        if rows := [x for x in sheet.lines if x.heading == heading and not (short and x.state in (OK, NOTE))]:
            out.append(heading.upper())
            out += [f"  [{x.state}] {x.name}: {x.says}" + (f" (value {x.value:g}" + (f", limit {x.limit:g}" if x.limit is not None else "") + ")" if x.value is not None else "")
                    + f" | {x.how}" + (f" | cannot see: {BLIND[x.name]}" if x.name in BLIND and x.state in (OK, UNSURE) else "") for x in rows]
    return "\n".join(out)


def as_dict(sheet: Sheet) -> dict:
    return asdict(sheet)
