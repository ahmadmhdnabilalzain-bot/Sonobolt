"""The trap set through the measured checks only (DJAI-655, 657): free, nothing is asked and nothing is sent.

``run`` takes built songs (the finished MP3 and ``_qa.json``), makes the faults of ``intro_trap`` and their half-strength
forms on the whole finished file, and measures each clip. Two references are taken at build time, before any fault: the
plan (``Edit.plan``: what finishing laid) and the song's own bars at the same places (``intro_source``). They come from the
kept build, or else from building the song again into a throwaway folder (``stems_root``; one build's time a song). A
second build can differ from the delivered file (an older engine, another version chosen), and a reference that is not
this file's reads as faults: unless every bar of the plan lies in the file at its place (``intro_expect.same_file``), the
second build's own file is judged in its place and the table says so. Level, bass and top end are judged against the plan.
A stop, a click, a late beat or an uneven bar is the song's own only when the song has it at that very spot: a fault the
build itself made stays one. A check NAMES a fault when it fires on the faulted file, not on the untouched one,
is one of ``NAMES`` for that fault and is at its bars (+-1; a check of the whole intro has no bar). An untouched file is
clean only when nothing fires. The pass mark is ``MARK``.

Limits: the second melody for a song is the next song's. A note or a level the plan itself has wrong is in the reference
too; the comparisons with the loop's other turns and the song after the entry (``intro_checks``) are only advisory.
A build kept before the song's bars were kept has the plan in their place, so its own stops and clicks go unseen.
``intro_vocal`` and ``lyric_before_entry`` need the build's arrays and are not run.
"""
from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io, ear_audit, file_check, groove_build, intro_checks, intro_expect, intro_source, intro_state, intro_trap
from .groove_types import Edit

HALF = {"level_jump_3db": "level_jump", "late_beat_30ms": "late_beat", "voice_12db_under": "voice_left_in",
        "second_melody_9db": "second_melody"}
HALF_JUMP_DB, HALF_LATE_S, VOICE_UNDER_DB, MELODY_HALF_DB = 3.0, 0.030, 12.0, 9.0
MIN_SONGS = 5
MARK = ("voice left in, level jump, cut beat and second melody named at full strength and the beat 60 ms late named, on "
        f"every song; nothing fires on any untouched file; at least {MIN_SONGS} approved intros")
PASSING = intro_trap.FAULTS                             # the full-strength ones; half strength is reported only
NAMES = {"voice_left_in": ("leftover_vocal", "foreign_sound"),
         "late_beat": ("source_hit", "second_hit", "off_beat", "grid_offset", "grid_switch", "grid_drift", "intro_steady", "switch_timing"),
         "level_jump": ("source_level", "level_step", "abrupt_switch", "intro_quiet", "intro_loud", "intro_level"),
         "beat_cut": ("beat_count", "bar_phase", "grid_switch", "switch_on_bar", "switch_timing", "intro_phrase", "beat_one", "one_tempo",
                      "grid_drift", "dropout"),
         "second_melody": ("foreign_sound", "foreign_tones")}
EAR_KINDS = (*ear_audit.SCREEN, "leftover_vocal", "loop_seam", "abrupt_switch")


@dataclass
class Source:
    """What an intro was made from. ``want``: ``Edit.plan``; ``gain_db``: the level it was then given against the song."""

    want: np.ndarray
    gain_db: float
    song: intro_source.Taken
    steps: dict = field(default_factory=dict)


OTHER_BUILD = ("the delivered file is not what this tree builds now: a second build's own file was judged, NOT the "
               "delivered one")
PLACED = ("off_beat", "dropout", "loop_seam", "click")      # one place each; there may be more behind it
MOST_PLACES = 40            # looked at behind places the song explains; an intro has 32 beats
AGAINST_SOURCE = ("intro_quiet", "weak_bass", "muffled", "intro_level", "intro_bass")       # ``intro_expect.lost``


def _ear(mono: np.ndarray, edit: Edit, voice: np.ndarray | None, kinds, window: tuple | None = None) -> list[dict]:
    """``window``: seconds from beat 1 to look in; the whole intro without it."""
    geo = ear_audit.Geometry(edit.bpm, edit.intro_bars, edit.beat0 / edit.rate)
    found = []
    for kind in kinds:
        end = geo.at(geo.intro_bars) if kind == "dropout" else geo.switch_s - 0.01       # as ``ear_audit.screen``
        start = geo.beat0_s - 0.02
        if window is not None:
            start, end = max(start, geo.beat0_s + window[0]), min(end, geo.beat0_s + window[1])
            if end - start < 0.02:
                continue
        if kind == "leftover_vocal" and voice is None:
            continue
        hit = ear_audit.check(kind, mono, geo, (start, end), edit.rate, voice)
        if hit and hit["hit"]:
            bar = None if kind in ear_audit.GLOBAL else geo.bar_beat(hit["at_s"])[0]
            place = {} if bar is None or kind == "abrupt_switch" else {"at_s": hit["at_s"] - geo.beat0_s, "value": hit["value"]}
            if "end_s" in hit:
                place["end_s"] = hit["end_s"] - geo.beat0_s
            found.append({"check": kind, "bar": bar, "what": hit["text"], **place})
    return found


def _file(audio: np.ndarray, edit: Edit) -> list[dict]:
    checks = [*file_check.check(audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate),
              *groove_build.grid_checks(audio, edit)[1]]
    found = []
    for c in groove_build.failures(checks):
        if c.name in file_check.WARNING_ONLY:
            continue
        # a bar line is looked at from the first sound on, a lone spike's place is counted from the file's first frame
        seam = c.name == "clicks" and " clicks or cuts at bar" in c.why
        late = 0 if c.name != "clicks" else (file_check._first_loud(audio.mean(axis=1), edit.rate) if seam else 0) - edit.beat0
        place = {} if c.at_s is None else {"at_s": c.at_s + late / edit.rate, "value": c.value}
        found.append({"check": c.name, "bar": c.bar, "what": c.why, **place, **({"seam": True} if seam else {})})
    return found


def measured(audio: np.ndarray, edit: Edit, voice: np.ndarray | None, source: Source | None = None) -> list[dict]:
    """``[{"check", "bar" (None: the whole intro), "what"}]``: everything that fires on a finished file. With ``source`` a
    finding carries ``there`` (the file's reading and the song's at the same spot, ``intro_source.read``) where that can be
    read; what the song explains is ``song_own`` and, like the comparisons with the song alone, ``advisory``. ``unmatched``
    says the source is not this file's."""
    mono = audio.mean(axis=1)
    found = _ear(mono, edit, voice, EAR_KINDS) + _file(audio, edit)
    turns = intro_checks.findings(mono, edit.rate, edit.bpm, edit.intro_bars, edit.beat0)
    if source is None:
        return found + turns
    got = mono[edit.beat0:]
    against, unexplained = intro_expect.findings(got, source.want, edit.rate, edit.bpm, edit.intro_bars, source.gain_db)
    if unexplained > intro_expect.MISMATCH:
        return found + turns + [{"check": "unmatched", "bar": None, "what": "the reference is not what this file was made "
                                                                            "from: judged without it"}]
    kept = []
    for f in found:
        if f["check"] in AGAINST_SOURCE:
            continue
        f, there = _read(f, mono, got, edit, source)
        own = bool(there and there["own"])
        kept.append({**f, **({"there": there} if there else {}), **({"song_own": True, "advisory": True} if own else {})})
    kept += against + intro_expect.lost(got, source.want, edit.rate, edit.bpm, edit.intro_bars)
    return kept + [{**f, "advisory": True} for f in turns]


def _read(f: dict, mono: np.ndarray, got: np.ndarray, edit: Edit, source: Source) -> tuple[dict, dict | None]:
    """``(finding, its reading in the song)``. A check names its worst place only: where the song explains that one, the
    rest of the intro is looked at again, so that nothing of ours hides behind it."""
    if f["check"] == "abrupt_switch":
        return f, _jump(got, edit, source)

    def read(one: dict) -> dict | None:
        return intro_source.read(one, got, source.song, edit.intro_bars, source.want)

    first = read(f)
    if first and "bar" in first:                                # a level: the reading has gone through all bars
        return {**f, "bar": first["bar"]}, first
    if not (first and first["own"]) or f["check"] not in PLACED:
        return f, first
    beat_s = 60.0 / edit.bpm

    def beside(one: dict) -> list[tuple]:
        if one["check"] == "off_beat":
            k = intro_source.late_beat(one, edit.bpm)
            return [(-0.02, k * beat_s - 0.001), ((k + 1) * beat_s - 0.001, np.inf)]
        return [(-0.02, one["at_s"] - 0.01), (one.get("end_s", one["at_s"]) + 0.01, np.inf)]

    left = beside(f)
    for _ in range(MOST_PLACES):
        if not left:
            break
        a, b = left.pop()
        for one in _ear(mono, edit, None, [f["check"]], (a, b)):
            there = read(one)
            if not (there and there["own"]):
                return one, there
            left += [(max(a, x), min(b, y)) for x, y in beside(one)]
    return f, first


def _jump(got: np.ndarray, edit: Edit, source: Source) -> dict | None:
    """The level step at the switch, in the file and in the plan: the intro's own level is chosen on purpose, so a step
    the plan has at that size is no fault of the file."""
    geo = ear_audit.Geometry(edit.bpm, edit.intro_bars, 0.0)
    mine, theirs = (ear_audit._jump(x, edit.rate, geo) for x in (got, source.want))
    if mine is None or theirs is None:
        return None
    return {"file": mine["value"], "song": theirs["value"], "unit": "dB step, against the plan", "own": theirs["hit"]}


def variants(mine: dict, other: dict) -> dict[str, Edit]:
    """The set of ``intro_trap.variants`` and the half-strength forms."""
    made = intro_trap.variants(mine, other)
    edit, voice = mine["edit"], mine["voice"]
    intro = edit.audio[edit.beat0:edit.entry]
    under = intro_trap._rms(intro) * 10 ** (-VOICE_UNDER_DB / 20) / max(intro_trap._rms(voice), 1e-9)
    made["voice_12db_under"] = intro_trap.voice_left_in(edit, voice * np.float32(under))
    made["late_beat_30ms"] = intro_trap.late_beat(edit, HALF_LATE_S)
    made["level_jump_3db"] = intro_trap.level_jump(edit, HALF_JUMP_DB)
    if edit.intro_bars >= intro_trap.MELODY_BARS[1]:
        made["second_melody_9db"] = intro_trap.second_melody(edit, mine["tonic"], other["melody"], other["bpm"],
                                                             other["tonic"], MELODY_HALF_DB)
    return made


def kept_source(work: Path) -> Source | None:
    """What a kept build was made from, or None."""
    found, own = intro_state.audio(work, "expected"), intro_state.audio(work, "song")
    if found is None or not (work / intro_state.NOTE).exists():
        return None
    meta = intro_state.load(work)
    want, rate = found
    shape = meta.get("edit") or {}
    if own is not None and meta.get("song_rows"):
        song = intro_source.Taken(own[0], [tuple(r) for r in meta["song_rows"]], shape["bpm"], rate)
    elif shape:
        song = intro_source.of_plan(want, shape["bpm"], rate, shape["intro_bars"])
    else:
        return None
    return Source(want, float(meta.get("expected_gain_db", 0.0)), song, meta.get("steps") or {})


def _of_build(work: Path) -> dict | None:
    """What a kept build gives the set, or None when it holds no source."""
    source = kept_source(work)
    if source is None:
        return None
    audio = {name: intro_state.audio(work, name) for name in ("vocals", "voice", "melody")}
    return {"source": source, "tonic": intro_state.load(work).get("tonic"),
            **{name: None if found is None else found[0] for name, found in audio.items()}}


def _finished(folder: Path, stem: str) -> tuple[Edit, dict]:
    rep = json.loads((folder / f"{stem}_qa.json").read_text(encoding="utf-8"))
    beat0, entry = (int(round(float(rep[k]) * SAMPLE_RATE)) for k in ("beat1_s", "entry_s"))
    audio = audio_io.load(folder / rep["output"]["name"], SAMPLE_RATE)
    return Edit(audio, float(rep["bpm"]), beat0, entry, int(rep["intro_bars"]), SAMPLE_RATE, {}), rep


def _same(edit: Edit, made: dict) -> bool:
    return made["source"].song.bpm == edit.bpm and intro_expect.same_file(
        edit.audio.mean(axis=1)[edit.beat0:], made["source"].want, edit.rate, edit.bpm, edit.intro_bars)


def _load(song_path: Path, out_dir: Path, stems_root: Path | None) -> dict:
    try:
        edit, rep = _finished(out_dir, song_path.stem)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        raise intro_trap.Refused("a song has no finished file and _qa.json in this folder") from None
    made, note = _of_build(out_dir / f"{song_path.stem}_work"), ""
    if made is not None and not _same(edit, made):
        made = None                                             # another version's: worse than none
    if made is None and stems_root is not None and song_path.is_file():
        with tempfile.TemporaryDirectory() as tmp:              # built again only to learn what it is made from
            groove_build.build_song(song_path, stems_root / song_path.stem, tmp, n_bars=edit.intro_bars,
                                    intro=rep.get("intro_choice"), listen=False, four_parts=True)       # only compared, never delivered
            made = _of_build(Path(tmp) / f"{song_path.stem}_work")
            if made is not None and not _same(edit, made):
                edit, note = _finished(Path(tmp), song_path.stem)[0], OTHER_BUILD
                if not _same(edit, made):
                    raise intro_trap.Refused("a second build's file does not hold its own plan: nothing can be compared")
    if made is None or made["voice"] is None:
        raise intro_trap.Refused("a song has no kept build and could not be built again: give its file and --stems")
    return {"edit": edit, "bpm": edit.bpm, "note": note, **made}


def _bars(name: str, intro_bars: int) -> tuple[int, int]:
    return intro_trap.bars_of(HALF.get(name, name), intro_bars)


def _alike(one: dict, two: dict) -> bool:
    """The same finding: two hits a flam apart (``intro_expect.HIT_APART_S``) from each other are not."""
    return (one["check"], one["bar"]) == (two["check"], two["bar"]) and abs(
        one.get("ms", 0.0) - two.get("ms", 0.0)) < 1000 * intro_expect.HIT_APART_S


def judge(name: str, found: list[dict], clean: list[dict], intro_bars: int) -> tuple[bool, list[dict]]:
    """``(passed, what is new against the untouched file)``; for an untouched one, passed means nothing fired."""
    if name in intro_trap.UNTOUCHED:
        return not found, found
    new = [f for f in found if not any(_alike(f, was) for was in clean)]
    first, last = _bars(name, intro_bars)
    fits = NAMES[HALF.get(name, name)]
    return any(f["check"] in fits and (f["bar"] is None or first - 1 <= f["bar"] <= last + 1) for f in new), new


def run(songs: list, out_dir: str | Path, stems_root: str | Path | None = None) -> dict:
    """``{"passed", "mark", "songs", "rows": [{"song": number in the list, "was", "passed", "checks", "advisory"}],
    "notes": {song: what was judged when not the delivered file}, "steps": {song: ``intro_source.steps``}}``, also written to ``<out>/trap/measured.json``; ``passed``: ``MARK``."""
    if len(songs) < 2:
        raise intro_trap.Refused("at least two songs are needed")
    out_dir, stems_root = Path(out_dir), None if stems_root is None else Path(stems_root)
    loaded = [_load(Path(s), out_dir, stems_root) for s in songs]
    rows = []
    for n, mine in enumerate(loaded):
        made = variants(mine, loaded[(n + 1) % len(loaded)])
        bars = mine["edit"].intro_bars

        def read(edit: Edit) -> tuple[list[dict], list[dict]]:
            found = measured(edit.audio, edit, mine["vocals"], mine["source"])      # nothing of the fault is in either
            return [f for f in found if not f.get("advisory")], [f for f in found if f.get("advisory")]

        clean = read(made["untouched_1"])
        for name, edit in made.items():
            found, extra = clean if name in intro_trap.UNTOUCHED else read(edit)
            passed, new = judge(name, found, clean[0], bars)
            rows.append({"song": n + 1, "was": name, "passed": passed, "checks": new, "advisory": extra})
    passed = len(songs) >= MIN_SONGS and all(r["passed"] for r in rows if r["was"] not in HALF) and not any(
        x["note"] for x in loaded)                              # a file built now was approved by nobody
    out = {"passed": passed, "mark": MARK, "songs": len(songs), "rows": rows,
           "notes": {str(n + 1): x["note"] for n, x in enumerate(loaded) if x["note"]},
           "steps": {str(n + 1): x["source"].steps for n, x in enumerate(loaded)}}
    (out_dir / "trap").mkdir(parents=True, exist_ok=True)
    (out_dir / "trap" / "measured.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    return out


def table(found: dict) -> str:
    """One line a clip: the song's number in the command, what was done, pass or miss, and which check at which bar."""
    lines = [f"{'song':<6}{'was':<20}{'result':<8}checks that fire (bar)"]
    for r in found["rows"]:
        untouched = r["was"] in intro_trap.UNTOUCHED
        word = ("clean" if r["passed"] else "FALSE") if untouched else ("pass" if r["passed"] else "miss")
        checks = ", ".join(f"{c['check']} ({'all' if c['bar'] is None else c['bar']})" for c in r["checks"]) or "none"
        lines.append(f"{r['song']:<6}{r['was']:<20}{word:<8}{checks}")
    def count(names) -> str:
        of = [r for r in found["rows"] if r["was"] in names]
        return f"{sum(r['passed'] for r in of)} of {len(of)}"

    lines += [f"song {n}: {note}" for n, note in found.get("notes", {}).items()]
    lines.append(f"full strength named {count(PASSING)}; half strength {count(HALF)}; untouched clean "
                 f"{count(intro_trap.UNTOUCHED)}; songs {found['songs']}")
    lines.append(f"pass mark: {found['mark']}: {'PASSED' if found['passed'] else 'NOT PASSED'}")
    return "\n".join(lines)


def explain(found: dict) -> str:
    """For each alarm on an untouched file, and each reading the song explains: the file's reading and the song's at the
    same spot, and what the build did to that bar. For a person with the audio; it decides nothing."""
    lines = ["untouched files, alarm by alarm (the readings are of the same spot in the file and in the song's own bar):"]
    for r in found["rows"]:
        if r["was"] != intro_trap.UNTOUCHED[0]:
            continue
        steps = found.get("steps", {}).get(str(r["song"]), {})
        alarms = [*((c, "ALARM") for c in r["checks"]), *((c, "the song's own") for c in r["advisory"] if c.get("song_own"))]
        if not alarms:
            lines.append(f"song {r['song']}: no alarm")
        for c, word in alarms:
            at = "" if c.get("at_s") is None else f", {c['at_s']:.2f} s after beat 1"
            bar = "the whole intro" if c["bar"] is None else f"bar {c['bar']}"
            lines.append(f"song {r['song']}: {word}: {c['check']}, {bar}{at}: {c['what']}")
            there = c.get("there")
            if there:
                song = "cannot be read there" if there["song"] is None else f"{there['song']:g}"
                lines.append(f"    file {there['file']:g}, source {song} ({there['unit']})")
            else:
                lines.append("    compared with the plan of the build; no reading of its own in the song's bar")
            did = [*steps.get(str(c["bar"]), []), *steps.get("all", [])]
            lines.append("    build steps there: " + ("; ".join(did) or "none recorded"))
    return "\n".join(lines)
