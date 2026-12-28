"""The trap set through the measured checks only (DJAI-655, 657): free, nothing is asked and nothing is sent.

``run`` takes built songs (the finished MP3 and ``_qa.json``), makes the faults of ``intro_trap`` and their half-strength
forms on the whole finished file, and measures each clip. The reference is what the build made the intro from
(``intro_expect``), taken at build time, before any fault: from the kept build, or else from building the song again
into a throwaway folder (``stems_root``; one build's time a song). Level, bass, top end and clicks are judged against that
source, not against the fuller song. A check NAMES a fault when it fires on the faulted file, not on the untouched one,
is one of ``NAMES`` for that fault and is at its bars (+-1; a check of the whole intro has no bar). An untouched file is
clean only when nothing fires. The pass mark is ``MARK``.

Limits: the second melody for a song is the next song's. A fault the plan itself holds is in the reference too; the
comparisons with the loop's other turns and the song after the entry (``intro_checks``) are then only advisory. Without
a reference (no kept build, no stems) the older comparisons with the song are used and the song says so.
``intro_vocal`` and ``lyric_before_entry`` need the build's arrays and are not run.
"""
from __future__ import annotations

import json
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io, ear_audit, file_check, groove_build, intro_checks, intro_expect, intro_state, intro_trap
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


SOURCE_TOO = ("click", "loop_seam", "dropout", "off_beat", "abrupt_switch", "clicks")    # the source's own count
AGAINST_SOURCE = ("intro_quiet", "weak_bass", "muffled", "intro_level", "intro_bass")       # ``intro_expect.lost``


def _ear(mono: np.ndarray, edit: Edit, voice: np.ndarray | None, kinds) -> list[dict]:
    geo = ear_audit.Geometry(edit.bpm, edit.intro_bars, edit.beat0 / edit.rate)
    found = []
    for kind in kinds:
        end = geo.at(geo.intro_bars) if kind == "dropout" else geo.switch_s - 0.01       # as ``ear_audit.screen``
        if kind == "leftover_vocal" and voice is None:
            continue
        hit = ear_audit.check(kind, mono, geo, (geo.beat0_s - 0.02, end), edit.rate, voice)
        if hit and hit["hit"]:
            bar = None if kind in ear_audit.GLOBAL else geo.bar_beat(hit["at_s"])[0]
            found.append({"check": kind, "bar": bar, "what": hit["text"]})
    return found


def _file(audio: np.ndarray, edit: Edit) -> list[dict]:
    checks = [*file_check.check(audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate),
              *groove_build.grid_checks(audio, edit)[1]]
    return [{"check": c.name, "bar": c.bar, "what": c.why} for c in groove_build.failures(checks)
            if c.name not in file_check.WARNING_ONLY]


def measured(audio: np.ndarray, edit: Edit, voice: np.ndarray | None, source: tuple | None = None) -> list[dict]:
    """``[{"check", "bar" (None: the whole intro), "what"}]``: everything that fires on a finished file. ``source``:
    ``(expected, planned intro gain in dB)`` of ``intro_expect``; with it what the source does too is the song's own,
    and the comparisons with the song alone are ``advisory``. ``unmatched`` says the source is not this file's."""
    mono = audio.mean(axis=1)
    found = _ear(mono, edit, voice, EAR_KINDS) + _file(audio, edit)
    turns = intro_checks.findings(mono, edit.rate, edit.bpm, edit.intro_bars, edit.beat0)
    if source is None:
        return found + turns
    want, gain_db = source
    got = mono[edit.beat0:]
    against, unexplained = intro_expect.findings(got, want, edit.rate, edit.bpm, edit.intro_bars, gain_db)
    if unexplained > intro_expect.MISMATCH:
        return found + turns + [{"check": "unmatched", "bar": None, "what": "the reference is not what this file was made "
                                                                            "from: judged without it"}]
    theirs = replace(edit, audio=np.repeat(want[:, None], 2, axis=1), beat0=0)
    own = _ear(want, theirs, None, [k for k in EAR_KINDS if k in SOURCE_TOO])
    own += [f for f in _file(theirs.audio, theirs) if f["check"] in SOURCE_TOO]

    def songs_own(f: dict) -> bool:
        return f["check"] in SOURCE_TOO and any(
            o["check"] == f["check"] and (o["bar"] is None or f["bar"] is None or abs(o["bar"] - f["bar"]) <= 1) for o in own)

    found = [f for f in found if f["check"] not in AGAINST_SOURCE and not songs_own(f)]
    found += against + intro_expect.lost(got, want, edit.rate, edit.bpm, edit.intro_bars)
    return found + [{**f, "advisory": True} for f in turns]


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


def kept_source(work: Path) -> tuple | None:
    """``(expected, gain_db)`` of a kept build, or None."""
    found = intro_state.audio(work, "expected")
    if found is None or not (work / intro_state.NOTE).exists():
        return None
    return found[0], float(intro_state.load(work).get("expected_gain_db", 0.0))


def _of_build(work: Path) -> dict | None:
    """What a kept build gives the set, or None when it holds no source."""
    source = kept_source(work)
    if source is None:
        return None
    audio = {name: intro_state.audio(work, name) for name in ("vocals", "voice", "melody")}
    return {"source": source, "tonic": intro_state.load(work).get("tonic"),
            **{name: None if found is None else found[0] for name, found in audio.items()}}


def _load(song_path: Path, out_dir: Path, stems_root: Path | None) -> dict:
    try:
        rep = json.loads((out_dir / f"{song_path.stem}_qa.json").read_text(encoding="utf-8"))
        bpm, bars = float(rep["bpm"]), int(rep["intro_bars"])
        beat0, entry = (int(round(float(rep[k]) * SAMPLE_RATE)) for k in ("beat1_s", "entry_s"))
        audio = audio_io.load(out_dir / rep["output"]["name"], SAMPLE_RATE)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        raise intro_trap.Refused("a song has no finished file and _qa.json in this folder") from None
    made = _of_build(out_dir / f"{song_path.stem}_work")
    if made is None and stems_root is not None and song_path.is_file():
        with tempfile.TemporaryDirectory() as tmp:              # built again only to learn what it is made from
            groove_build.build_song(song_path, stems_root / song_path.stem, tmp, n_bars=bars,
                                    intro=rep.get("intro_choice"), listen=False)
            made = _of_build(Path(tmp) / f"{song_path.stem}_work")
    if made is None or made["voice"] is None:
        raise intro_trap.Refused("a song has no kept build and could not be built again: give its file and --stems")
    return {"edit": Edit(audio, bpm, beat0, entry, bars, SAMPLE_RATE, {}), "bpm": bpm, **made}


def _bars(name: str, intro_bars: int) -> tuple[int, int]:
    return intro_trap.bars_of(HALF.get(name, name), intro_bars)


def judge(name: str, found: list[dict], clean: list[dict], intro_bars: int) -> tuple[bool, list[dict]]:
    """``(passed, what is new against the untouched file)``; for an untouched one, passed means nothing fired."""
    if name in intro_trap.UNTOUCHED:
        return not found, found
    there = {(f["check"], f["bar"]) for f in clean}
    new = [f for f in found if (f["check"], f["bar"]) not in there]
    first, last = _bars(name, intro_bars)
    fits = NAMES[HALF.get(name, name)]
    return any(f["check"] in fits and (f["bar"] is None or first - 1 <= f["bar"] <= last + 1) for f in new), new


def run(songs: list, out_dir: str | Path, stems_root: str | Path | None = None) -> dict:
    """``{"passed", "mark", "songs", "rows": [{"song": number in the list, "was", "passed", "checks", "advisory"}]}``,
    also written to ``<out>/trap/measured.json``; ``passed``: ``MARK``."""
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
    passed = len(songs) >= MIN_SONGS and all(r["passed"] for r in rows if r["was"] not in HALF)
    out = {"passed": passed, "mark": MARK, "songs": len(songs), "rows": rows}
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

    lines.append(f"full strength named {count(PASSING)}; half strength {count(HALF)}; untouched clean "
                 f"{count(intro_trap.UNTOUCHED)}; songs {found['songs']}")
    lines.append(f"pass mark: {found['mark']}: {'PASSED' if found['passed'] else 'NOT PASSED'}")
    return "\n".join(lines)
