"""The trap set through the measured checks only (DJAI-655, 657): free, nothing is asked and nothing is sent.

``run`` takes built songs (the finished MP3 and ``_qa.json``; the voice and melody from the kept build or, with
``stems_root``, from the stems), makes the faults of ``intro_trap`` and their half-strength forms on the whole finished
file, and runs ``ear_audit``'s measurements and the build's own checks on each. A check NAMES a fault when it fires on
the faulted file, not on the untouched one, is one of ``NAMES`` for that fault and is at its bars (+-1; a check of the
whole intro has no bar). An untouched file is clean only when nothing that would fail a file fires.

Limits: the second melody for a song is the next song's. The leftover-voice reference of a song is its kept vocal
reference plus the voice the set lays in, the same for all its clips. A check that needs the build's own arrays
(``intro_vocal``, ``lyric_before_entry``) is not run.
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io, ear_audit, file_check, groove_build, intro_state, intro_trap
from .groove_types import BEATS, Edit, Groove, Song

HALF = {"level_jump_3db": "level_jump", "late_beat_30ms": "late_beat", "voice_12db_under": "voice_left_in",
        "second_melody_9db": "second_melody"}
HALF_JUMP_DB, HALF_LATE_S, VOICE_UNDER_DB, MELODY_HALF_DB = 3.0, 0.030, 12.0, 9.0
NAMES = {"voice_left_in": ("leftover_vocal",),
         "late_beat": ("off_beat", "grid_offset", "grid_switch", "grid_drift", "intro_steady", "switch_timing"),
         "level_jump": ("abrupt_switch", "intro_quiet", "intro_loud", "intro_level"),
         "beat_cut": ("grid_switch", "switch_on_bar", "switch_timing", "intro_phrase", "beat_one", "one_tempo",
                      "grid_drift", "dropout"),
         "second_melody": ("clash",)}
EAR_KINDS = (*ear_audit.SCREEN, "leftover_vocal", "loop_seam", "abrupt_switch")


def measured(audio: np.ndarray, edit: Edit, voice: np.ndarray | None) -> list[dict]:
    """``[{"check", "bar" (None: the whole intro), "what"}]``: everything that fires on a finished file."""
    mono = audio.mean(axis=1)
    geo = ear_audit.Geometry(edit.bpm, edit.intro_bars, edit.beat0 / edit.rate)
    found = []
    for kind in EAR_KINDS:
        end = geo.at(geo.intro_bars) if kind == "dropout" else geo.switch_s - 0.01       # as ``ear_audit.screen``
        if kind == "leftover_vocal" and voice is None:
            continue
        hit = ear_audit.check(kind, mono, geo, (geo.beat0_s - 0.02, end), edit.rate, voice)
        if hit and hit["hit"]:
            bar = None if kind in ear_audit.GLOBAL else geo.bar_beat(hit["at_s"])[0]
            found.append({"check": kind, "bar": bar, "what": hit["text"]})
    checks = [*file_check.check(audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate),
              *groove_build.grid_checks(audio, edit)[1]]
    found += [{"check": c.name, "bar": c.bar, "what": c.why} for c in groove_build.failures(checks)
              if c.name not in file_check.WARNING_ONLY]
    return found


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


def _materials_from_stems(stems_dir: Path, rep: dict, edit: Edit) -> tuple:
    """``intro_trap.materials`` from raw stems, at the file's tempo as near as the song already is."""
    files = groove_build.find_stems(stems_dir)
    if files is None:
        raise intro_trap.Refused("the stems of a song are not there")
    stems = {name: audio_io.load(path, SAMPLE_RATE) for name, path in files.items()}
    frames = min(len(x) for x in stems.values())
    stems = {name: x[:frames] for name, x in stems.items()}
    bar = BEATS * 60.0 * SAMPLE_RATE / edit.bpm
    song = Song(sum(stems.values()), stems, edit.bpm, 0, int(frames // bar), SAMPLE_RATE)
    groove = Groove(edit.audio, edit.intro_bars, 0, "mix", 0, 1, {}, rep.get("groove") or {})
    return intro_trap.materials(song, groove, replace(edit, report=rep.get("finish") or {}))


def _load(song_path: Path, out_dir: Path, stems_root: Path | None) -> dict:
    try:
        rep = json.loads((out_dir / f"{song_path.stem}_qa.json").read_text(encoding="utf-8"))
        bpm, bars = float(rep["bpm"]), int(rep["intro_bars"])
        beat0, entry = (int(round(float(rep[k]) * SAMPLE_RATE)) for k in ("beat1_s", "entry_s"))
        audio = audio_io.load(out_dir / rep["output"]["name"], SAMPLE_RATE)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        raise intro_trap.Refused("a song has no finished file and _qa.json in this folder") from None
    edit = Edit(audio, bpm, beat0, entry, bars, SAMPLE_RATE, {})
    work = out_dir / f"{song_path.stem}_work"
    kept = {name: intro_state.audio(work, name) for name in ("vocals", "voice", "melody")}
    if stems_root is not None:
        voice, melody, tonic = _materials_from_stems(stems_root / song_path.stem, rep, edit)
    elif kept["voice"] is not None and (work / intro_state.NOTE).exists():
        voice, melody, tonic = (kept["voice"][0], None if kept["melody"] is None else kept["melody"][0],
                                intro_state.load(work)["tonic"])
    else:
        raise intro_trap.Refused("a song has nothing to make the faults from: give --stems")
    return {"edit": edit, "voice": voice, "melody": melody, "tonic": tonic, "bpm": bpm,
            "reference": None if kept["vocals"] is None else kept["vocals"][0]}


def _reference(mine: dict) -> np.ndarray:
    """The vocal reference of a song's clips: what the build kept, plus the voice the set lays in."""
    edit = mine["edit"]
    out = np.zeros(len(edit.audio), np.float32)
    if mine["reference"] is not None:
        out[:len(mine["reference"])] = mine["reference"][:len(out)]
    silent = replace(edit, audio=np.zeros((len(edit.audio), 1), np.float32))
    return out + intro_trap.voice_left_in(silent, mine["voice"]).audio[:, 0]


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
    """``{"passed", "rows": [{"song": number in the list, "was", "passed", "checks"}]}``, also written to
    ``<out>/trap/measured.json``. ``passed``: every full-strength fault named and every untouched file clean."""
    if len(songs) < 2:
        raise intro_trap.Refused("at least two songs are needed")
    out_dir, stems_root = Path(out_dir), None if stems_root is None else Path(stems_root)
    loaded = [_load(Path(s), out_dir, stems_root) for s in songs]
    rows = []
    for n, mine in enumerate(loaded):
        made = variants(mine, loaded[(n + 1) % len(loaded)])
        reference, bars = _reference(mine), mine["edit"].intro_bars
        clean = measured(made["untouched_1"].audio, made["untouched_1"], reference)
        for name, edit in made.items():
            found = clean if name in intro_trap.UNTOUCHED else measured(edit.audio, edit, reference)
            passed, new = judge(name, found, clean, bars)
            rows.append({"song": n + 1, "was": name, "passed": passed, "checks": new})
    out = {"passed": all(r["passed"] for r in rows if r["was"] not in HALF), "rows": rows}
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
    of = [r for r in found["rows"] if r["was"] in intro_trap.FAULTS]
    lines.append(f"full strength named {sum(r['passed'] for r in of)} of {len(of)}; half strength "
                 f"{sum(r['passed'] for r in found['rows'] if r['was'] in HALF)} of "
                 f"{sum(r['was'] in HALF for r in found['rows'])}; untouched clean "
                 f"{sum(r['passed'] for r in found['rows'] if r['was'] in intro_trap.UNTOUCHED)} of "
                 f"{sum(r['was'] in intro_trap.UNTOUCHED for r in found['rows'])}: "
                 f"{'PASSED' if found['passed'] else 'NOT PASSED'}")
    return "\n".join(lines)
