"""One song and its stems -> one groove-intro MP3 and one JSON report (``docs/products/INTROS-V3.md``).

``build_song`` runs ``one_tempo.remake`` -> ``groove_loop.build`` (with ``beat_layer`` when the song's own groove is not
enough, and ``stem_clean`` on a loop made of stems) -> ``groove_finish.finish`` -> ``file_check.check`` ->
``groove_export.export``, which checks the decoded MP3
again. A made beat is only for a song whose own groove is unusable; a layer that adds nothing, and a later window of a
usable song, keep the song's groove. Title, artist, genre and language tags go into ``song.report`` for ``beat_layer``.
When a check fails, a short fixed ladder is tried and the attempt with the fewest and least severe failures is
kept. Then ``ear_audit.verify`` listens to the MP3; a confirmed fault rebuilds it the way the finding asks, at most
``MAX_RELISTENS`` more times. A file nobody heard is delivered as ``ok_with_issues`` and says so. Failures are written
out in plain sentences. ``grid_view`` times the beats against the grid (on every attempt and on the MP3) and draws
``<stem>_grid.png``; a check that could not be judged is never a pass. No rebuild cures drift, which is also
read once on the remade song's own drums (``song_drift``), nor a vocal that comes too late (``instrumental_start``,
DJAI-478, from ``groove_loop``'s vocal onset). The report's
``trace`` lists every stage with its time, decision and reason, so a fault can be located without rerunning.

Limits: it never raises; a song is refused only when no file at all could be made (no stems, unreadable audio, a stage
error that the fallback cannot get round), and the refusal names the stage. The checks are measurements; "heard_ok" is
a model's verdict, not a person's. A "retime" finding gets another loop window; the song's tempo map belongs to
``one_tempo`` and is not changed here, so a fault that stays is reported as such.
"""

from __future__ import annotations

import importlib
import json
import shutil
import time
import zlib
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io
from .groove_types import BEATS, Check, Edit, Groove, Song

N_BARS = 8  # the reference edits' usual intro length
STEM_FILES = {
    "drums": ("drums",),
    "bass": ("bass",),
    "vocals": ("vocals",),
    "other": ("other", "melody"),
}
# How bad a failed check is for a DJ, by ``file_check``'s name for it. Drift first (the files that could not be used at
# an event), then what is heard at once, then everything else (1).
SEVERITY = {"one_tempo": 4, "beat_one": 4, "audio": 4, "switch_on_bar": 3, "intro_level": 3, "intro_bass": 3,
            "intro_steady": 3, "intro_gaps": 3, "clicks": 3, "true_peak": 2, "intro_vocal": 3,
            "grid_drift": 4, "grid_offset": 3, "grid_switch": 3, "song_drift": 4, "instrumental_start": 3}
# The failed checks each rung can change. A rung none of the failures names is not built: a finish and a check cost
# about 20 s a song. No rung moves the tempo or beat 1 (``one_tempo``, ``beat_one``: the remake owns them).
HELPS = {
    "next_window": {
        "intro_vocal", "grid_switch",
        "switch_on_bar", "intro_level", "intro_bass", "intro_steady", "intro_gaps", "clicks", "mono_bass"},
    "straight": {"intro_steady", "intro_gaps", "clicks", "true_peak"},
    "added_beat": {"intro_level", "intro_steady", "intro_gaps"},
}
GRID_CHECKS = ("grid_drift", "grid_offset", "grid_switch")      # grid_view.verdict
STEM_GAIN_MAX_DB = 6.0  # a larger fitted stem gain is not a separator's level change: these are not the song's stems
STEM_MISS_MAX_DB = -40.0  # what the levelled stems may miss of the mix; a pure level change leaves under -90 dB
START_LIMIT_BARS = 9  # beat 1 to the first sung phrase (DJAI-478): our 8 bars and one of pickup
VOCAL_LIMIT_DB = -20.0  # leftover vocal per intro bar, dB under the groove (INTROS-V3 acceptance 5)
NEEDS = ("none", "reinforce", "beat")        # beat_layer.needs()["action"]
MAX_RELISTENS = 1  # one rebuild is heard again: each listen is paid for, so two ``verify`` calls a track at most
LEVEL_STEP_DB = 1.5                          # one "level_up" / "level_down": clearly audible, inside the 0-3 dB window
AUDIT_FAILED = "the audit itself failed"
EAR_RANK = {"heard_ok": 0, "heard_faults": 1, "not_heard": 2}
CLAIMS = ("implemented; measured on this song by file_check; 'heard' is a listening model's verdict; "
          "listening accepted by a person: none")


def _module(name: str):
    """A stage module, imported when first used (they pull scipy, soxr and more)."""
    return importlib.import_module(f"{__package__}.{name}")


def _plain(value):
    """JSON fallback for numpy values and anything else a stage report may hold."""
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    return str(value)


@contextmanager
def _stage(trace: list, name: str):
    """One trace line per stage: the block sets ``decision`` and ``reason``; an error is recorded and re-raised."""
    line = {"stage": name, "seconds": 0.0, "decision": None, "reason": None}
    start = time.perf_counter()
    try:
        yield line
    except Exception as exc:
        line.update(decision="failed", reason=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        line["seconds"] = round(time.perf_counter() - start, 2)
        trace.append(line)


def find_stems(stems_dir: Path) -> dict[str, Path] | None:
    """``{stem: file}`` for drums, bass, vocals and other (or melody), or None when one is missing."""
    by_name: dict[str, Path] = {}
    for p in sorted(Path(stems_dir).glob("*")):
        if p.is_file():
            by_name.setdefault(p.stem.lower(), p)
    found = {
        stem: next((by_name[n] for n in names if n in by_name), None)
        for stem, names in STEM_FILES.items()
    }
    return None if None in found.values() else found


def load_audio(
    song: Path, files: dict[str, Path]
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Mix and stems at ``SAMPLE_RATE``, the stems cut or zero-padded to the mix's length."""
    mix = audio_io.load(song)
    stems = {}
    for name, path in files.items():
        x = audio_io.load(path)[: len(mix)]
        stems[name] = (
            np.pad(x, ((0, len(mix) - len(x)), (0, 0))) if len(x) < len(mix) else x
        )
    return mix, stems


def _need(answer: dict) -> str:
    """The verdict of ``beat_layer.needs``."""
    return answer["action"] if answer.get("action") in NEEDS else "none"


def _beat_groove(song: Song, n_bars: int, entry_bar: int | None, seed: int) -> Groove:
    """A made beat as the whole intro: the last resort when the song has no groove of its own."""
    made = _module("beat_layer").make_beat(song, n_bars, seed=seed)
    if entry_bar is None:
        entry_bar = _module("groove_loop").choose_entry(song)["entry_bar"]
    return Groove(
        audio=made["audio"],
        n_bars=n_bars,
        entry_bar=int(entry_bar),
        source="beat",
        window_bar=None,
        window_bars=n_bars,
        layers=made.get("layers", {}),
        report={"usable": True, "beat": made.get("report", {})},
    )


def _window_groove(song: Song, groove: Groove, candidate: dict) -> Groove:
    """The loop stage's groove again from another of its ranked windows."""
    return _module("groove_loop").build(song, n_bars=groove.n_bars, window=candidate)


def _cleaned(song: Song, groove: Groove, trace: list) -> Groove:
    """A loop made of stems with its plain stem sum replaced by ``stem_clean``'s instrumental. A loop of the mix is
    left alone; a cleaner that fails leaves the plain sum and says so in the trace."""
    if "rest" in groove.layers or groove.window_bar is None:
        return groove
    try:
        with _stage(trace, "stem_clean") as line:
            gain = np.float32(groove.report.get("stem_gain", 1.0))
            stems = {s: x * (gain if s != "vocals" else np.float32(1.0)) for s, x in song.stems.items()}
            # one bar more in front: the loop's wrap crossfade reads what precedes the window
            a = song.at(max(groove.window_bar - 1, 0))
            b = min(song.at(groove.window_bar + groove.window_bars) + 1, len(song.mix))
            made = _module("stem_clean").clean_instrumental(song.mix, stems, song.rate, a, b, song.bar)
            full = (stems["drums"] + stems["bass"] + stems["other"]).astype(np.float32)
            full[a:b] = made["audio"]
            audio = _module("groove_loop").render_loop(full, song, groove.window_bar, groove.window_bars, groove.n_bars)
            line.update(decision=made["source"], reason=f"vocal residue {made['report'].get('residue_db')} dB")
    except Exception:  # recorded in the trace by _stage
        return groove
    # the difference goes into "other": finishing treats a layer it does not know as a beat of its own
    layers = {**groove.layers, "other": groove.layers.get("other", 0.0) + (audio - groove.audio)}
    return replace(groove, audio=audio, layers=layers, report={**groove.report, "stem_clean": made["report"]})


def vocal_check(song: Song, groove: Groove) -> Check:
    """The worst intro bar's leftover vocal (``stem_clean.residue_db``: what the vocal stem explains of the groove),
    against ``VOCAL_LIMIT_DB``. The chosen pickup is added later by finishing and is not part of the groove. It cannot
    see a voice the separator left out of the vocal stem."""
    worst, bar_no = -60.0, 1
    if groove.window_bar is not None:
        vocals = _module("groove_loop").render_loop(song.stems["vocals"], song, groove.window_bar, groove.window_bars,
                                                    groove.n_bars)
        vocals = vocals * np.float32(groove.report.get("stem_gain", 1.0))
        residue_db = _module("stem_clean").residue_db
        for i in range(groove.n_bars):
            a, b = int(round(i * song.bar)), int(round((i + 1) * song.bar))
            value = residue_db(groove.audio[a:b], vocals[a:b], song.rate)
            if value > worst:
                worst, bar_no = value, i + 1
    passed = bool(worst <= VOCAL_LIMIT_DB)
    why = (f"Leftover vocal in the intro: {-worst:.0f} dB under the groove at bar {bar_no} "
           f"(it must be at least {-VOCAL_LIMIT_DB:.0f} dB under).")
    if passed:
        why = "No leftover vocal above the limit in the intro."
    return Check("intro_vocal", passed, round(float(worst), 1), VOCAL_LIMIT_DB, why,
                 round((bar_no - 1) * BEATS * 60.0 / song.bpm, 2), bar_no)


def _with_beat(song: Song, groove: Groove, trace: list, seed: int, *, swap: bool = True) -> Groove:
    """``groove`` with the beat stage's verdict applied. A stage that fails or adds nothing leaves the groove as it is.
    ``swap`` allows a made beat for "beat": only the song's first groove, never a later window of a usable song."""
    try:
        with _stage(trace, "beat_layer") as line:
            beat = _module("beat_layer")
            answer = beat.needs(groove, song)
            need = _need(answer)
            line.update(decision=need, reason=answer.get("reason"))
            if need == "reinforce":
                return beat.reinforce(groove, song)
            if need == "beat" and swap:
                return _beat_groove(song, groove.n_bars, groove.entry_bar, seed)
    except Exception:  # recorded in the trace by _stage
        pass
    return groove


def first_groove(
    song: Song, n_bars: int, trace: list, seed: int
) -> tuple[Groove, Groove | None]:
    """``(groove, loop)``: the intro to try first and the song's own loop it came from (None when there is none)."""
    loop = None
    try:
        with _stage(trace, "groove_loop") as line:
            loop = _module("groove_loop").build(song, n_bars=n_bars)
            usable = bool(loop.report.get("usable", True))
            line.update(
                decision=(
                    f"window bar {loop.window_bar}+{loop.window_bars} ({loop.source}), entry bar {loop.entry_bar}"
                    if usable
                    else "not usable"
                ),
                reason=loop.report.get("why"),
            )
    except Exception:  # recorded in the trace; the made beat takes over
        loop = None
    if loop is not None and loop.report.get("usable", True):
        groove = _with_beat(song, _cleaned(song, loop, trace), trace, seed)
        return groove, None if groove.source == "beat" else loop       # unusable: no other window is tried
    with _stage(trace, "beat_layer") as line:
        groove = _beat_groove(
            song, n_bars, None if loop is None else loop.entry_bar, seed
        )
        line.update(decision="beat", reason="the song has no usable groove of its own")
    return groove, None


def severity(name: str) -> int:
    return SEVERITY.get(name, 1)


def failures(checks: list) -> list:
    """The checks that were judged and did not pass."""
    return [c for c in checks if c.judged and not c.passed]


def grid_checks(path_or_audio, edit: Edit) -> tuple[dict | None, list]:
    """``grid_view``'s measurement and its three checks, unjudged ones marked so. A measurement that fails gives three
    unjudged checks, never silence."""
    try:
        view = _module("grid_view")
        measured = view.measure(path_or_audio, bpm=edit.bpm, beat1_s=edit.beat0 / edit.rate, intro_bars=edit.intro_bars,
                                rate=edit.rate)
        checks = view.verdict(measured)
    except Exception as exc:
        why = f"Not judged: the grid measurement failed ({type(exc).__name__}: {exc})."
        return None, [Check(name, False, None, None, why, judged=False) for name in GRID_CHECKS]
    return measured, [replace(c, judged=False) if c.value is None and c.why.startswith("Not judged") else c
                      for c in checks]


def level_stems(mix: np.ndarray, stems: dict, trace: list, warnings: list) -> dict:
    """The stems at the mix's level: ``stem_clean.stem_gain`` fitted once, here, for every later stage (a separator may
    lower a loud file before working). An absurd fit leaves them as they are, with a warning."""
    try:
        with _stage(trace, "stem_level") as line:
            gain = _module("stem_clean").stem_gain(mix, stems)
            gain_db = float(20 * np.log10(max(gain, 1e-9)))
            total = sum(stems.values()).mean(axis=1, dtype=np.float64)
            mono = mix.mean(axis=1, dtype=np.float64)
            power = float(np.mean(mono**2))
            miss_db = float(10 * np.log10(max(np.mean((mono - gain * total) ** 2), 1e-20) / max(power, 1e-20)))
            found = f"fitted gain {gain_db:+.2f} dB, the stems then miss the mix by {miss_db:.0f} dB"
            if abs(gain_db) > STEM_GAIN_MAX_DB or miss_db > STEM_MISS_MAX_DB:
                line.update(decision="not applied", reason=found)
                warnings.append(f"stems left at their own level: {found}; check that they belong to this file")
                return stems
            line.update(decision=f"{gain_db:+.2f} dB", reason=found)
    except Exception as exc:  # recorded in the trace by _stage
        warnings.append(f"stems left at their own level: {type(exc).__name__}: {exc}")
        return stems
    return {name: x * np.float32(gain) for name, x in stems.items()}


def guesses(groove: Groove, trace: list) -> list[str]:
    """What a made beat stands on that nobody should take as a clean ``ok``."""
    found = []
    crash = next((t for t in trace if t["stage"] == "groove_loop" and t["decision"] == "failed"), None)
    if groove.source == "beat" and crash:
        found.append(f"the song's own groove could not be built ({crash['reason']}), so the intro is a made beat")
    if groove.source == "beat" and (groove.report.get("beat") or {}).get("pattern") == "genre:neutral":
        found.append("the genre is not known, so the intro is a neutral pulse: tag the genre or language and listen")
    return found


def tag_hints(song_path: Path, warnings: list) -> dict:
    """``title``, ``artist``, ``genre`` and ``language`` from the file's tags, only those that are there:
    ``beat_layer`` reads them from ``song.report`` so that it does not guess a genre."""
    try:
        found = _module("groove_export").read_tags(song_path)
    except Exception as exc:
        warnings.append(f"tags could not be read: {type(exc).__name__}: {exc}")
        return {}
    hints = {k: found[k] for k in ("title", "artist", "genre") if found.get(k)}
    language = str(found.get("language") or "").strip().lower()
    if language.split("-")[0] in ("ar", "ara", "arabic"):
        hints["language"] = "ar"
    elif language not in ("", "und", "unknown"):
        hints["language"] = language
    return hints


def song_drift(song: Song) -> Check:
    """``grid_view``'s drift on the remade song's own drums, on the song's timeline and so with its tighter limit for a
    stem. Silent or sparse drums cannot be timed and are not judged."""
    try:
        view = _module("grid_view")
        measured = view.measure(song.stems["drums"], bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                drums=song.stems["drums"], rate=song.rate)
        drift = next(c for c in view.verdict(measured) if c.name == "grid_drift")
    except Exception as exc:
        why = f"Not judged: the drums could not be timed ({type(exc).__name__}: {exc})."
        return Check("song_drift", False, None, None, why, judged=False)
    judged = drift.judged and drift.value is not None
    return replace(drift, name="song_drift", why=f"In the song's own drums: {drift.why}", judged=judged)


def sung_from(song: Song, groove: Groove, loop: Groove | None) -> tuple[bool, float | None]:
    """``(known, vocal_onset_bar)`` as ``groove_loop`` found it; None when the song is not sung."""
    try:
        entry = (loop or groove).report.get("entry") or _module("groove_loop").choose_entry(song)
        return True, entry["vocal_onset_bar"]
    except Exception:
        return False, None


def instrumental_start(sung: tuple[bool, float | None], edit: Edit, entry_bar: int) -> Check:
    """How long the finished file plays before the singing starts (DJAI-478)."""
    known, onset = sung
    if onset is None:
        why = ("Not judged: the song has no sung phrase to wait for." if known
               else "Not judged: where the singing starts could not be found.")
        return Check("instrumental_start", False, None, START_LIMIT_BARS, why, judged=False)
    bars = edit.intro_bars + onset - entry_bar
    at = edit.beat0 / edit.rate + bars * BEATS * 60.0 / edit.bpm
    clock = f"{int(max(at, 0) // 60)}:{int(max(at, 0) % 60):02d}"
    passed = bool(bars <= START_LIMIT_BARS)
    why = (f"The singing starts {bars:.0f} bars into the file ({clock})." if passed else
           f"The file plays {bars:.1f} bars before the singing starts ({clock}); "
           f"a DJ edit should reach the vocal within {START_LIMIT_BARS} bars.")
    return Check("instrumental_start", passed, round(float(bars), 2), START_LIMIT_BARS, why, round(float(at), 2),
                 int(bars // 1) + 1)


def score(checks: list) -> tuple:
    """Smaller is better: the worst failed check, then how many failed, then how far past their limits (relative)."""
    failed = failures(checks)
    excess = sum(min(abs(c.value - c.limit) / max(abs(c.limit), 1.0), 10.0)
                 for c in failed if c.value is not None and c.limit is not None)
    return (max((severity(c.name) for c in failed), default=0), len(failed), round(float(excess), 3))


def ladder(song: Song, groove: Groove, loop: Groove | None, trace: list, seed: int):
    """``(label, groove maker, shape)`` of the attempts after the first one fails, in the order they are tried."""
    if loop is not None:
        others = [
            c
            for c in loop.report.get("candidates", [])
            if (c["window_bar"], c["window_bars"])
            != (loop.window_bar, loop.window_bars)
        ]
        if others:
            yield (
                "next_window",
                lambda: _with_beat(
                    song, _cleaned(song, _window_groove(song, loop, others[0]), trace), trace, seed, swap=False
                ),
                "auto",
            )
    yield ("straight", lambda: groove, "straight")
    if loop is not None and groove.source not in ("stems+beat", "beat"):
        yield (
            "added_beat",
            lambda: _module("beat_layer").reinforce(_cleaned(song, loop, trace), song),
            "auto",
        )


def _nudge_level(edit: Edit, db: float) -> Edit:
    """``edit`` with the intro ``db`` louder or quieter, back to 0 dB over the beat before the switch so the song is
    untouched. The export keeps the true peak in bounds."""
    beat = int(round(60.0 / edit.bpm * edit.rate))
    ramp = max(edit.entry - beat, 0)
    gain = np.ones(len(edit.audio), np.float32)
    gain[:ramp] = 10 ** (db / 20)
    gain[ramp:edit.entry] = np.linspace(10 ** (db / 20), 1.0, edit.entry - ramp, dtype=np.float32)
    report = {**edit.report, "level_nudge_db": db}
    return replace(edit, audio=edit.audio * gain[:, None], report=report)


def _attempt(label: str, make, shape: str, song: Song, trace: list, seed: int, debug: Path | None,
             level_db: float = 0.0, sung: tuple = (False, None)) -> dict:
    groove = make()
    with _stage(trace, f"groove_finish:{label}") as line:
        edit = _module("groove_finish").finish(groove, song, shape=shape, seed=seed)
        line.update(decision=edit.report.get("shape", shape), reason=edit.report.get("reason"))
    if level_db:
        edit = _nudge_level(edit, level_db)
    with _stage(trace, f"file_check:{label}") as line:
        checks = _module("file_check").check(
            edit.audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate
        )
        vocal = vocal_check(song, groove)
        checks = [*checks, vocal]
        checks += grid_checks(edit.audio, edit)[1]
        checks.append(instrumental_start(sung, edit, groove.entry_bar))
        failed = failures(checks)
        line.update(
            decision="pass" if not failed else f"{len(failed)} failed",
            reason="; ".join(c.why for c in failed) or None,
        )
    if debug is not None:
        audio_io.save_wav(debug / f"02_groove_{label}.wav", groove.audio, song.rate)
        audio_io.save_wav(debug / f"03_edit_{label}.wav", edit.audio, edit.rate)
    return {
        "label": label,
        "groove": groove,
        "edit": edit,
        "checks": checks,
        "score": score(checks),
        "shape": shape,
        "level_db": level_db,
        "sung": sung,
    }


def best_edit(
    song: Song,
    trace: list,
    *,
    n_bars: int = N_BARS,
    seed: int = 0,
    debug: Path | None = None,
) -> tuple[dict, list, Groove | None]:
    """``(best attempt, all attempts, loop)``: the first that passes every check, else the least bad one."""
    groove, loop = first_groove(song, n_bars, trace, seed)
    sung = sung_from(song, groove, loop)
    tried: list[dict] = []
    steps = [("first", lambda: groove, "auto")]
    ladder_added = False
    while steps:
        label, make, shape = steps.pop(0)
        try:
            tried.append(_attempt(label, make, shape, song, trace, seed, debug, sung=sung))
        except (
            Exception
        ) as exc:  # one rung that cannot be built is not the song's failure
            trace.append(
                {
                    "stage": f"attempt:{label}",
                    "seconds": 0.0,
                    "decision": "skipped",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
        if tried and tried[-1]["score"][1] == 0:
            break
        if not ladder_added:
            failed = {c.name for c in failures(tried[-1]["checks"])} if tried else None
            steps += [rung for rung in ladder(song, groove, loop, trace, seed)
                      if failed is None or HELPS[rung[0]] & failed]          # a first try that broke runs them all
            ladder_added = True
    if not tried:
        raise RuntimeError(
            "no attempt produced a file: "
            + "; ".join(
                t["reason"]
                for t in trace
                if t["decision"] in ("failed", "skipped") and t["reason"]
            )
        )
    return min(tried, key=lambda t: t["score"]), tried, loop          # ties: the earlier rung


def summarise(attempt: dict) -> dict:
    return {"label": attempt["label"], "score": list(attempt["score"]),
            "failed": [c.name for c in failures(attempt["checks"])]}


def vocal_track(song: Song, groove: Groove, edit: Edit, trim_db: float) -> np.ndarray:
    """The song's vocal stem as it sits in the finished file, frame for frame and at the file's gains, so the listener's
    code can measure it. In the intro only a loop of the mix (``rest`` layer) carries the singer; a loop of the stems or a
    made beat is silent. The pickup finishing laid over the last beats is chosen, so it is left out. ``trim_db``: the
    export's gain."""
    level = edit.report.get("level", {})
    rest_db = level.get("file_gain_db", 0.0) + trim_db
    intro_db = rest_db + level.get("intro_gain_db", 0.0) + edit.report.get("level_nudge_db", 0.0)
    out = np.zeros((len(edit.audio), 2), np.float32)
    after = song.stems["vocals"][song.at(groove.entry_bar):][:len(out) - edit.entry]
    gain = groove.report.get("stem_gain", 1.0)
    out[edit.entry:edit.entry + len(after)] = after * np.float32(gain * 10 ** (rest_db / 20))
    if "rest" in groove.layers:
        loop = _module("groove_loop").render_loop(song.stems["vocals"], song, groove.window_bar, groove.window_bars,
                                                  groove.n_bars)
        pickup = int(round(edit.report.get("added", {}).get("pickup_beats", 0.0) * 60.0 / edit.bpm * edit.rate))
        if pickup:
            loop[-pickup:] = 0.0
        loop = loop * np.float32(gain * 10 ** (intro_db / 20))
        out[edit.beat0:edit.entry] = loop[:edit.entry - edit.beat0]
        # the lead-in as ``groove_finish.preroll`` takes it: what precedes the window, or else the loop's own end
        start, lead = song.at(groove.window_bar), edit.beat0
        before = song.stems["vocals"][start - lead:start] * np.float32(gain * 10 ** (intro_db / 20))
        if start < int(0.2 * edit.rate):
            before = loop[int(round(song.bar)) - lead:int(round(song.bar))]
        fade = np.linspace(0.0, 1.0, lead, endpoint=False, dtype=np.float32)[:, None]
        out[:lead] = before * fade if groove.source == "mix" else 0.0
    return out


def listen_once(path: str, edit: Edit, ear_dir: Path, vocals: np.ndarray | None = None) -> dict:
    """``ear_audit.verify`` on the MP3, asked once: a listen is paid for. The listener promises never to raise, so an
    exception from it, or its own "the audit itself failed", is a programming error, reported in ``internal_error``."""
    try:
        result = _module("ear_audit").verify(path, bpm=edit.bpm, intro_bars=edit.intro_bars, out_dir=ear_dir,
                                             vocals=vocals)
        status, reason = result["status"], str(result.get("reason") or "")
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        return {"status": "not_heard", "reason": f"internal error in the listener: {error}", "findings": [],
                "internal_error": error}
    if status in ("heard_ok", "heard_faults"):
        return result
    if AUDIT_FAILED in reason:
        return {**result, "status": "not_heard", "reason": f"internal error in the listener: {reason}",
                "internal_error": reason}
    return {**result, "status": "not_heard", "reason": reason or "the ear did not answer"}


def listening_total(heard: list[dict]) -> dict:
    """What the track's listens used: ``verify`` calls, model calls and the listener's own cost estimate in USD."""
    return {"verify_calls": sum(not h["ear"].get("switched_off") for h in heard),
            "calls": sum(h["ear"].get("calls") or 0 for h in heard),
            "cost_usd": round(sum(h["ear"].get("cost_usd") or 0.0 for h in heard), 5)}


def faults(ear: dict) -> list[dict]:
    """The findings worth rebuilding for: heard_faults only, never one the code measured as absent."""
    if ear.get("status") != "heard_faults":
        return []
    return [f for f in ear.get("findings", []) if f.get("status") != "not confirmed"]


def describe(finding: dict) -> str:
    words = next((finding[k] for k in ("what", "why", "type") if finding.get(k)), "a fault")
    at = finding.get("at_s")
    return f"heard: {words}" + (f" at {at:.2f} s" if isinstance(at, (int, float)) else "")


class Rebuilder:
    """Turns an ear finding's ``action`` into the next attempt; remembers what was already tried."""

    def __init__(self, song: Song, loop: Groove | None, tried: list, trace: list, seed: int, debug: Path | None):
        self.song, self.loop, self.trace, self.seed, self.debug = song, loop, trace, seed, debug
        self.windows = {(t["groove"].window_bar, t["groove"].window_bars, t["groove"].source) for t in tried}

    def _window(self, ranked: list[dict]):
        """A groove maker for the first of ``ranked`` not built yet, or None."""
        for c in ranked:
            key = (c["window_bar"], c["window_bars"], c["source"])
            if key not in self.windows:
                self.windows.add(key)
                again = lambda: _cleaned(self.song, _window_groove(self.song, self.loop, c), self.trace)
                return lambda: _with_beat(self.song, again(), self.trace, self.seed, swap=False)
        return None

    def _add_beat(self, groove: Groove) -> Groove | None:
        """``groove`` with a forced layer, or None when nothing can be added: the song's groove then stays."""
        try:
            more = _module("beat_layer").reinforce(groove, self.song, force=True)
        except Exception as exc:
            self.trace.append({"stage": "beat_layer", "seconds": 0.0, "decision": "failed",
                               "reason": f"{type(exc).__name__}: {exc}"})
            return None
        return more if more.report.get("beat_layer", {}).get("added") else None

    def plan(self, action: str, current: dict):
        """``(groove maker, shape, level_db)`` for ``action`` on ``current``, or None when there is nothing to try."""
        groove, shape, level = current["groove"], current["shape"], current["level_db"]
        same = lambda: groove
        ranked = self.loop.report.get("candidates", []) if self.loop is not None else []
        if action in ("try_next_window", "retime"):
            make = self._window(ranked)
            return None if make is None else (make, shape, level)
        if action == "clean_vocal":
            here = [{"window_bar": groove.window_bar, "window_bars": groove.window_bars, "source": "stems"}]
            quietest = sorted(ranked, key=lambda c: c.get("vocal_max_db", 0.0))
            make = self._window((here if groove.source == "mix" else []) + quietest)
            return None if make is None else (make, shape, level)
        if action == "straight_shape":
            return None if current["edit"].report.get("shape") == "straight" else (same, "straight", level)
        if action == "add_beat":
            more = None if groove.source == "beat" else self._add_beat(groove)
            return None if more is None else (lambda: more, shape, level)
        if action in ("level_up", "level_down"):
            return same, shape, level + (LEVEL_STEP_DB if action == "level_up" else -LEVEL_STEP_DB)
        return None

    def next(self, ear: dict, current: dict, round_no: int):
        """``(action, attempt)`` for the first finding that leads somewhere, else None."""
        for finding in faults(ear):
            action = finding.get("action", "none")
            planned = self.plan(action, current)
            if planned is None:
                self.trace.append({"stage": "ear_action", "seconds": 0.0, "decision": f"{action}: not applied",
                                   "reason": describe(finding)})
                continue
            make, shape, level = planned
            label = f"listen{round_no}_{action}"
            try:
                return action, _attempt(label, make, shape, self.song, self.trace, self.seed, self.debug, level,
                                        sung=current["sung"])
            except Exception as exc:
                self.trace.append({"stage": f"attempt:{label}", "seconds": 0.0, "decision": "skipped",
                                   "reason": f"{type(exc).__name__}: {exc}"})
        return None


def rank(heard: dict) -> tuple:
    """Smaller is better: measured severity and count first, then the ear's verdict."""
    worst, count, excess = heard["attempt"]["score"]
    ear = heard["ear"]
    return (worst, count, EAR_RANK.get(ear.get("status"), 2), len(faults(ear)), excess)


def listen_and_fix(best: dict, rebuild: Rebuilder, song_path: Path, work: Path, rep: dict, *, number: int | None,
                   suffix: bool, listen: bool) -> tuple[dict, list]:
    """Export and hear ``best``, rebuild on confirmed faults, and return ``(the attempt to deliver, all heard)``."""
    heard: list[dict] = []
    attempt, action = best, None
    for round_no in range(1, MAX_RELISTENS + 2):
        folder = work / f"{round_no}_{attempt['label']}"
        with _stage(rep["trace"], f"groove_export:{attempt['label']}") as line:
            out = _module("groove_export").export(attempt["edit"], song_path, folder, number=number, suffix=suffix)
            line.update(decision=out["name"], reason=f"true peak {out['true_peak_dbtp']} dBTP, trim {out['trim_db']} dB")
        with _stage(rep["trace"], f"ear:{attempt['label']}") as line:
            ear = (listen_once(out["path"], attempt["edit"], folder / "ear",
                               vocal_track(rebuild.song, attempt["groove"], attempt["edit"], out["trim_db"])) if listen
                   else {"status": "not_heard", "reason": "listening was switched off", "findings": [],
                         "switched_off": True})
            line.update(decision="internal_error" if ear.get("internal_error") else ear["status"],
                        reason="; ".join(describe(f) for f in faults(ear)) or ear.get("reason"))
        own = [c for c in attempt["checks"] if c.name in ("intro_vocal", "instrumental_start")]   # not the file's
        final = [*(out.pop("checks") or []), *own]
        with _stage(rep["trace"], f"grid_view:{attempt['label']}") as line:
            measured, grid = grid_checks(out["path"], attempt["edit"])
            line.update(decision=f"{len(failures(grid))} failed, {sum(not c.judged for c in grid)} not judged",
                        reason="; ".join(c.why for c in grid if not c.judged or not c.passed) or None)
        final += grid
        # what is delivered is judged on the MP3, not on the array before it
        attempt = {**attempt, "score": score(final)}
        heard.append({"attempt": attempt, "action": action, "out": out, "final": final, "ear": ear, "grid": measured})
        if ear["status"] != "heard_faults" or round_no > MAX_RELISTENS:
            break
        step = rebuild.next(ear, attempt, round_no)
        if step is None:
            break
        action, attempt = step
    return min(heard, key=rank), heard


def _track(
    song: Path, beats, trace: list, warnings: list
) -> tuple[np.ndarray, np.ndarray]:
    with _stage(trace, "beats") as line:
        if beats is not None:
            times, downs = beats
            line.update(decision=f"{len(times)} beats", reason="given by the caller")
        else:
            try:
                times, downs = _module("grid").estimate_beats(str(song))
                line.update(decision=f"{len(times)} beats", reason="tracked")
            except (
                Exception
            ) as exc:  # no tracker is not a reason for no intro: remake guesses the grid itself
                times, downs = np.zeros(0), np.zeros(0)
                warnings.append(f"beat_tracker_failed: {type(exc).__name__}: {exc}")
                line.update(decision="none", reason=warnings[-1])
    return np.asarray(times, float), np.asarray(downs, float)


def build_song(
    song_path: str | Path,
    stems_dir: str | Path,
    out_dir: str | Path,
    *,
    beats=None,
    n_bars: int = N_BARS,
    number: int | None = None,
    suffix: bool = False,
    debug: bool = False,
    listen: bool = True,
) -> dict:
    """``song_path`` + stems -> ``NN - Artist - Title.mp3`` and ``<stem>_qa.json`` in ``out_dir``. ``beats``:
    ``(beats_s, downbeats_s)`` to skip the tracker. ``debug``: each stage's audio as WAV in ``<stem>_debug/``.
    ``listen``: have ``ear_audit`` hear the MP3 (it has its own switch for whether anything may be sent).
    ``status``: ``ok`` (every check passed on the MP3 and the ear heard no fault), ``ok_with_issues`` (file written,
    ``reason`` says what failed) or ``refused`` (no file; ``reason`` says at which stage)."""
    song_path, out_dir = Path(song_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace: list[dict] = []
    rep: dict = {
        "song": song_path.name,
        "status": "refused",
        "reason": None,
        "claims": CLAIMS,
        "warnings": [],
        "trace": trace,
    }
    started = time.perf_counter()
    try:
        _build(
            song_path,
            Path(stems_dir),
            out_dir,
            rep,
            beats,
            n_bars,
            number,
            suffix,
            debug,
            listen,
        )
    except (
        Exception
    ) as exc:  # never a crash, never a silent drop: a refusal that says where it failed
        failed = next(
            (t["stage"] for t in reversed(trace) if t["decision"] == "failed"), "build"
        )
        rep.update(
            status="refused", reason=f"error in {failed}: {type(exc).__name__}: {exc}"
        )
    rep["seconds"] = round(time.perf_counter() - started, 2)
    (out_dir / f"{song_path.stem}_qa.json").write_text(
        json.dumps(rep, indent=1, ensure_ascii=False, default=_plain), encoding="utf-8"
    )
    return rep


def _build(
    song_path: Path,
    stems_dir: Path,
    out_dir: Path,
    rep: dict,
    beats,
    n_bars: int,
    number: int | None,
    suffix: bool,
    debug: bool,
    listen: bool,
) -> None:
    trace, warnings = rep["trace"], rep["warnings"]
    files = find_stems(stems_dir)
    if files is None:
        rep["reason"] = "no_stems: drums, bass, vocals and other (or melody) are needed"
        trace.append(
            {
                "stage": "load",
                "seconds": 0.0,
                "decision": "failed",
                "reason": rep["reason"],
            }
        )
        return
    with _stage(trace, "load") as line:
        mix, stems = load_audio(song_path, files)
        line.update(decision=f"{len(mix) / SAMPLE_RATE:.1f} s")
    stems = level_stems(mix, stems, trace, warnings)
    times, downs = _track(song_path, beats, trace, warnings)
    debug_dir = None
    if debug:
        debug_dir = out_dir / f"{song_path.stem}_debug"
        debug_dir.mkdir(exist_ok=True)
    with _stage(trace, "one_tempo") as line:
        song = _module("one_tempo").remake(mix, stems, times, downs, SAMPLE_RATE)
        line.update(
            decision=f"{song.bpm:g} BPM, {song.bars} bars, confidence {song.report.get('confidence')}",
            reason="; ".join(song.report.get("reasons", [])) or None,
        )
    song.report.update(tag_hints(song_path, warnings))
    with _stage(trace, "song_drift") as line:
        drift = song_drift(song)
        line.update(decision="not judged" if not drift.judged else "pass" if drift.passed else "failed", reason=drift.why)
    del mix, stems  # the remade copies are the only ones needed from here
    warnings += [f"one_tempo: {r}" for r in song.report.get("reasons", [])]
    rep["one_tempo"] = song.report
    if debug_dir is not None:
        audio_io.save_wav(debug_dir / "01_remade.wav", song.mix, song.rate)
    seed = zlib.crc32(song_path.stem.encode())
    best, tried, loop = best_edit(song, trace, n_bars=n_bars, seed=seed, debug=debug_dir)
    work = out_dir / f"{song_path.stem}_work"           # every exported attempt and what the ear drew for it
    rebuild = Rebuilder(song, loop, tried, trace, seed, debug_dir)
    chosen, heard = listen_and_fix(best, rebuild, song_path, work, rep, number=number, suffix=suffix, listen=listen)
    attempt, out, ear = chosen["attempt"], chosen["out"], chosen["ear"]
    final = [*chosen["final"], drift]
    made = attempt["groove"].report.get("beat") or {}                   # what beat_layer had to guess
    warnings += [f"beat_layer: {w}" for w in made.get("warnings", [])]
    target = out_dir / out["name"]
    if target.resolve() == song_path.resolve():         # original audio is never overwritten
        target = target.with_name(f"{target.stem} (Intro).mp3")
    shutil.move(out["path"], target)
    out.update(path=str(target), name=target.name)
    for h in heard:                                     # the other exports are not deliveries: keep reports, drop audio
        if h is not chosen and not debug:
            Path(h["out"]["path"]).unlink(missing_ok=True)

    edit: Edit = attempt["edit"]
    rep.update(chosen=attempt["label"], bpm=edit.bpm, intro_bars=edit.intro_bars, entry_bar=attempt["groove"].entry_bar,
               source=attempt["groove"].source, groove=attempt["groove"].report, finish=edit.report, output=out)
    rep["beat1_s"], rep["entry_s"] = edit.beat0 / edit.rate, edit.entry / edit.rate
    rep["beat_s"], rep["bar_s"] = 60.0 / edit.bpm, BEATS * 60.0 / edit.bpm
    seen = {t["label"] for t in tried}
    rep["attempts"] = [summarise(t) for t in tried] + [summarise(h["attempt"]) for h in heard
                                                        if h["attempt"]["label"] not in seen]
    rep["listening"] = [{"label": h["attempt"]["label"], "action": h["action"], "status": h["ear"]["status"],
                         "reason": h["ear"].get("reason"), "findings": h["ear"].get("findings", []),
                         "failed_checks": [c.name for c in failures(h["final"])]} for h in heard]
    rep["heard"] = ear["status"]
    rep["listening_total"] = listening_total(heard)
    broken = sorted({h["ear"]["internal_error"] for h in heard if h["ear"].get("internal_error")})
    if broken:
        rep["internal_errors"] = [f"ear_audit: {e}" for e in broken]
        warnings += rep["internal_errors"]
    rep["checks"] = [asdict(c) for c in final]
    rep["checks_before_mp3"] = [asdict(c) for c in attempt["checks"]]
    measured = chosen["grid"]
    if measured is not None:
        rep["grid"] = {k: measured.get(k) for k in ("median_offset_ms", "drift_ms", "switch_step_ms", "windows_judged",
                                                    "share_within_10ms", "source")}
    rep["grid_picture"] = _grid_picture(measured, target, out_dir / f"{song_path.stem}_grid.png", edit, warnings)
    failed = [c.why for c in failures(final)]
    failed += [f"{c.name} was not judged, so it is not a pass: {c.why}" for c in final if not c.judged]
    if any(c.name in ("grid_drift", "song_drift") for c in failures(final)):
        failed.append("a rebuild does not cure drift: the tempo map is made by one_tempo")
    if song.report.get("confidence") == "low":
        doubts = "; ".join(song.report.get("reasons", [])) or "no reason given"
        failed.insert(0, f"the tempo grid is not certain: {doubts}")
    failed += guesses(attempt["groove"], trace)
    if not out["peak_ok"]:
        failed.append(f"the true peak is {out['true_peak_dbtp']} dBTP, over the limit of -1 dBTP")
    if ear["status"] == "heard_faults":
        failed += [describe(f) for f in faults(ear)] or ["the ear reported a fault"]
        if any(f.get("action") == "retime" for f in faults(ear)):
            tried_windows = any(h["action"] == "retime" for h in heard)
            failed.append("still off the beat"
                          + (" after trying another loop window" if tried_windows else " and no other loop window to try")
                          + "; the song's tempo map is not changed at this stage")
    elif ear["status"] != "heard_ok":
        failed.append(f"nobody has heard this file yet ({ear.get('reason')}): listen to it before use")
    rep["status"] = "ok_with_issues" if failed else "ok"
    rep["reason"] = "; ".join(failed) or None


def _grid_picture(measured: dict | None, audio: Path, png: Path, edit: Edit, warnings: list) -> str | None:
    """The delivered file against its grid, beside the QA JSON. A picture that cannot be drawn is only a warning."""
    if measured is None:
        warnings.append("no grid picture: the grid could not be measured")
        return None
    try:
        return str(_module("grid_view").picture(measured, str(audio), png, rate=edit.rate))
    except Exception as exc:
        warnings.append(f"no grid picture: {type(exc).__name__}: {exc}")
        return None


def format_build(rep: dict) -> str:
    warn = f"  WARNING {'; '.join(rep['warnings'])}" if rep.get("warnings") else ""
    if rep["status"] == "refused":
        return f"{rep['song']}: REFUSED {rep['reason']}" + warn
    issues = "checks passed, heard ok" if rep["status"] == "ok" else f"ISSUES {rep['reason']}"
    return (
        f"{rep['song']}: {rep['output']['name']}, {rep['bpm']:g} BPM, {rep['intro_bars']} bars from {rep['source']}, "
        f"{issues}" + warn
    )
