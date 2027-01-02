"""One song and its stems -> one groove-intro MP3 and one JSON report (``docs/products/INTROS-V3.md``).

``build_song`` runs ``one_tempo.remake`` -> ``groove_loop.build`` (with ``beat_layer`` when the song's own groove is not
enough, and ``stem_clean`` on a loop made of stems) -> ``groove_finish.finish`` -> ``file_check.check`` ->
``groove_export.export``, which checks the decoded MP3
again. ``song_map`` gives verse 1 (else the first sustained sung phrase), ``groove_loop.beat_under`` the beat where the intro
or verse 1 has none, ``render_like`` lays stems out as the intro is. A made beat is only for a song whose own
groove is unusable; a layer that adds nothing, and a later window of a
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

import hashlib
import importlib
import json
import shutil
import time
import zlib
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, replace
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from . import map_retry
from . import SAMPLE_RATE, audio_io, owner_gate, tempo_grid
from .groove_types import BEATS, Check, Edit, Groove, Song

N_BARS = 8  # the reference edits' usual intro length
# The beat laid under the song keeps this much before the entry's bar line, more than the join reaches back
# (``groove_finish.join``: 25 ms to the attack, then the splice), and fades in over ``BEAT_FADE_S`` before that.
BEAT_ACROSS_S = 0.045
BEAT_FADE_S = 0.005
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
            "grid_drift": 4, "grid_offset": 3, "grid_switch": 3, "intro_phrase": 3, "song_drift": 4, "instrumental_start": 3,
            "switch_timing": 3, "intro_end": 3, "song_gaps": 3, "ending": 2, "lyric_before_entry": 6}
# The failed checks each rung can change. A rung none of the failures names is not built: a finish and a check cost
# about 20 s a song. No rung moves the tempo or beat 1 (``one_tempo``, ``beat_one``: the remake owns them).
HELPS = {
    # not intro_phrase: the loop stage already ranks phrases, and swapping its window for that check alone replaced an
    # intro the owner had approved by ear. The check still fails a looped file.
    "next_window": {
        "intro_vocal", "grid_switch", "switch_timing", "intro_end",
        "switch_on_bar", "intro_level", "intro_bass", "intro_steady", "intro_gaps", "clicks", "mono_bass"},
    "opening_four_later": {"intro_steady", "intro_gaps"},
    "straight": {"intro_steady", "intro_gaps", "clicks", "true_peak"},
    "added_beat": {"intro_level", "intro_steady", "intro_gaps"},
    "unvoiced": {"intro_vocal"},
    # a repeated opening that is uneven, thin or out of step; not intro_vocal: its own voice has the rung above
    "song_loop": {"intro_level", "intro_bass", "intro_steady", "intro_gaps", "intro_phrase", "intro_end"},
    "in_step": {"intro_phrase"},   # only a loop at least as good on every count: ``loops_no_worse``
}
GRID_CHECKS = ("grid_drift", "grid_offset", "grid_switch")      # grid_view.verdict
STEM_GAIN_MAX_DB = 6.0  # a larger fitted stem gain is not a separator's level change: these are not the song's stems
STEM_MISS_MAX_DB = -40.0  # what the levelled stems may miss of the mix; a pure level change leaves under -90 dB
SECTION_MIN = 0.45  # song_map's "medium": under it verse 1 is the first sustained sung phrase (DJAI-483)
FIRST_LINE_WORDS = 3    # the first real line has this many words
PAIR_S = 15.0           # ... and the next one starts this soon
VOICE_LOOK_S = 2.0      # a line without heard words needs a voice in the stem within this
SHORT_OPENING_BARS = 4  # under one phrase of the song may stay after the entry's bar line before the first line
SCENE_WORDS = 15        # DJAI-487: this many heard words in no lyric line make a scene
SCENE_BARS = 4          # ... or a voice this long while the music is missing
MUSIC_GONE_DB = 25.0    # missing: drums, bass and other each this far under the music's fullest bars
VOICE_UNDER_DB = 30.0   # a bar holds a voice: within this of the fullest music
GAP_STEP_S = 0.5        # window the vocal stem is measured in when looking for voice without words
GAP_UNDER_DB = 20.0     # voiced: this close to the stem's loud windows (soft singing is well inside it)
GAP_FLOOR_DB = -50.0    # ... and never under this, which is leak
GAP_PAD_S = 0.3         # room kept around words and clips
GAP_JOIN_S = 1.5        # breaths shorter than this do not end a stretch
GAP_MIN_S = 4.0         # shorter is a shout or leak, not a passed-over line
GAP_CHUNK_S = 28.0      # one decoding window of the transcriber
GAP_LEVEL_DB = -20.0    # every clip is transcribed at this level
LESS_ROOM = (0.3, 0.0)  # the melody's thinning when the full strength costs one of these checks (DJAI-505)
MELODY_STEP = 0.2       # one "thinner" or "fuller" asked for one song (DJAI-531), in ``melody_room``'s amount
ROOM_COSTS = {"intro_level", "intro_steady", "intro_bass", "intro_vocal"}  # a thinner melody hides a leftover voice less
NO_VOICE_DB = -60.0     # the reading of a bar without any leftover voice
VOCAL_CUT_S = 0.1       # as ``ear_audit``'s "vocal_cut" looks before the switch
LINE_TOL_BEATS = 0.5    # ... and the same allowance in the check that no lyric line is before the entry
START_LIMIT_BARS = 9  # beat 1 to the first sung phrase (DJAI-478): our 8 bars and one of pickup
WHISPER_MODEL = "large-v3-turbo"  # song_map's own default
PICKUP_BREAK_DB = 20.0  # a voice this far under the pick-up's own level is a pause: what is sung before it is not the pick-up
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


def _scene(song: Song) -> dict:
    """``opening_from=`` for ``groove_loop.build`` after a scene: where the song's own opening starts."""
    start = song.report.get("opening_from")
    return {} if start is None else {"opening_from": start}


def _verse(song: Song) -> dict:
    """``verse_bar=`` for ``groove_loop`` when the section map is sure enough of verse 1."""
    bar = song.report.get("verse_bar")
    return {} if bar is None else {"verse_bar": bar}


def line_entry(at: float, *agreeing: int | None) -> int:
    """The entry for a lyric line starting ``at`` (bars): the bar it starts in, or the next one when the line is a
    pickup into it. A pickup a little over the usual reach counts when the sung-phrase detector or the section map
    (``agreeing``) puts the entry on that next bar too: one heard word time wanders by that much."""
    reach = getattr(_module("groove_loop"), "PICKUP_MAX_BEATS", 2.0)
    bar = int(at)
    lead = (bar + 1 - at) * BEATS
    if lead <= reach + 1e-6 or (lead <= reach + LINE_TOL_BEATS and bar + 1 in agreeing):
        return bar + 1
    return bar


def voiced_at(vocals: np.ndarray, rate: int, at_s: float) -> bool:
    """Whether the vocal stem holds a voice in the ``VOICE_LOOK_S`` seconds from ``at_s``."""
    mono = vocals.mean(axis=1) if vocals.ndim == 2 else vocals
    n = int(GAP_STEP_S * rate)
    here = mono[int(at_s * rate): int((at_s + VOICE_LOOK_S) * rate)]
    if len(mono) < n or len(here) < n:
        return False
    return bool(_window_db(here, n).max() > max(np.percentile(_window_db(mono, n), 90) - GAP_UNDER_DB, GAP_FLOOR_DB))


def first_real_line(lines: list[dict], vocals: np.ndarray, rate: int) -> dict | None:
    """The first of two consecutive real lines of the fitted lyrics, each heard or with a voice in the stem at its
    time. The first has three words or more (two are a call: "let's go"). Calls and interjections between two lines
    (no words) are passed over only when the first is heard: unheard lines around shouting prove nothing."""
    def there(line: dict) -> bool:
        return line["heard"] or voiced_at(vocals, rate, line["s"])

    real = [i for i, line in enumerate(lines) if line["words"] > 0]
    for i, j in zip(real, real[1:]):
        a, b = lines[i], lines[j]
        if (a["tokens"] >= FIRST_LINE_WORDS and a["words"] >= 2 and b["words"] >= 2 and b["s"] - a["s"] <= PAIR_S
                and (a["heard"] or j == i + 1) and there(a) and there(b)):
            return a
    return None


def scene_end(song: Song, section: dict, entry: int) -> int | None:
    """DJAI-487: the bar a scene before ``entry`` ends on, or None when the opening is the song's own. A scene is
    ``SCENE_WORDS`` or more words heard that are in no lyric line, or a voice for ``SCENE_BARS`` bars or more while the
    song's music is missing. Wordless singing and a few calls over the music are the opening."""
    words = section.get("unmatched_words")
    if words is None or entry < 1:
        return None
    starts = [song.at(k) / song.rate for k in range(entry + 1)]
    before = [(a, b) for a, b in words if a < starts[entry] - 0.25]
    levels = {name: np.array([_rms_db(song.stems[name][song.at(k):song.at(k + 1)]) for k in range(song.bars)])
              for name in ("drums", "bass", "other", "vocals")}
    music = sum(10.0 ** (levels[n] / 10.0) for n in ("drums", "bass", "other"))
    full = float(np.percentile(10.0 * np.log10(music + 1e-12), 90))
    lost = [all(levels[n][k] <= full - MUSIC_GONE_DB for n in ("drums", "bass", "other"))
            and levels["vocals"][k] > full - VOICE_UNDER_DB for k in range(entry)]
    run = end = longest = 0
    for k, gone in enumerate(lost):
        run = run + 1 if gone else 0
        longest = max(longest, run)
        if run >= SCENE_BARS:
            end = k + 1
    if len(before) < SCENE_WORDS and longest < SCENE_BARS:
        return None
    if len(before) >= SCENE_WORDS:
        states = _module("beat_layer").drum_states(song)
        for a, b in before:                       # talk over the full groove is a call, not where the scene ends
            bar = int(np.searchsorted(starts, a, side="right")) - 1
            if 0 <= bar < entry and states[bar] != "full":
                end = max(end, int(np.searchsorted(starts, b, side="left")))
    return min(end, entry)


def _rms_db(x: np.ndarray) -> float:
    return float(10.0 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def _source_bars(groove: Groove) -> list[int]:
    """The song bars the intro is made of, from 0; none where it is a made beat."""
    segments = (groove.report or {}).get("segments")
    if segments:
        return sorted({(groove.entry_bar - int(k) if source == "lead" else int(w)) + i
                       for w, k, source in segments for i in range(int(k))})
    if groove.window_bar is None:
        return []
    return list(range(groove.window_bar, groove.window_bar + groove.window_bars))


def _unmatched_lyrics(song: Song, groove: Groove, reach: float) -> Check:
    """``lyric_before_entry`` with no matched line: not judged where the song is sung before the entry (the pickup kept
    there aside) or in the intro's own bars, not applicable (reported only, holds nothing) where it is not."""
    def result(why: str, applies: bool = True) -> Check:
        return Check("lyric_before_entry", False, None, groove.entry_bar, why, judged=False, advisory=not applies)

    kept = (groove.report.get("entry") or {}).get("pickup_beats") or 0.0
    spans = [(-(10 ** 6), groove.entry_bar * BEATS - int(np.ceil(max(reach, kept))))]
    spans += [(b * BEATS, (b + 1) * BEATS) for b in _source_bars(groove)]
    try:
        sung_between = _module("groove_loop").sung_between
        sung = any([sung_between(song, a, b) for a, b in spans])
    except Exception as exc:  # noqa: BLE001 - unread is not the same as silent
        return result(f"Not judged: the song's voice could not be read ({type(exc).__name__}: {exc}).")
    if sung:
        return result("Not judged: there is singing in the intro's bars or before the entry, and no lyric line was matched "
                      "to say whether one is cut.")
    return result("Not applicable, no singing in the intro's bars or before the entry.", applies=False)


def lyric_check(song: Song, groove: Groove, edit: Edit) -> Check:
    """DJAI-489: no matched lyric line is sung before the entry (where it is cut, or its voice removed). Without a
    matched line it says why it was not judged; it is never left out."""
    line = song.report.get("first_real")
    reach = getattr(_module("groove_loop"), "PICKUP_MAX_BEATS", 2.0)
    if not line:
        return _unmatched_lyrics(song, groove, reach)
    lead = (groove.entry_bar - line["at"]) * BEATS
    kept = (groove.report.get("entry") or {}).get("pickup_beats") or 0.0
    passed = bool(lead <= max(reach, kept) + LINE_TOL_BEATS)
    clock = f"{int(line['s'] // 60)}:{int(line['s'] % 60):02d}"
    where = f"bar {int(line['at'])} ({clock})"
    if not passed:
        why = (f"A lyric line is sung at {where}, {lead:.1f} beats before the entry at bar {groove.entry_bar}: "
               "it is cut or loses its voice.")
    elif lead > kept + LINE_TOL_BEATS:
        why = f"The first lyric line starts at {where}, {lead:.1f} beats before the entry, as a pickup: listen to it."
    else:
        why = f"The first lyric line heard, at {where}, is not before the entry."
    return Check("lyric_before_entry", passed, line["at"], groove.entry_bar, why, line["s"], int(line["at"]) + 1)


def own_opening(song: Song, entry: int, talk_end: int) -> bool:
    """Whether the song's REAL opening stands between the scene and verse 1: the 8 bars before the entry are after the
    last talk and carry the song's own drums."""
    first = entry - N_BARS
    if first < 0 or talk_end > first:
        return False
    states = _module("beat_layer").drum_states(song)[first:entry]
    return sum(x != "full" for x in states) <= getattr(_module("groove_loop"), "LEAD_DRUM_GAPS", 0)


def voiced_gaps(vocals: np.ndarray, rate: int, words: list[dict], until_s: float) -> list[tuple[float, float]]:
    """Stretches before ``until_s`` where the vocal stem holds a voice and no word was transcribed: a soft verse that
    the transcriber passed over on the whole song."""
    mono = vocals[: int(until_s * rate)].mean(axis=1) if vocals.ndim == 2 else vocals[: int(until_s * rate)]
    n = int(GAP_STEP_S * rate)
    if len(mono) < n or not len(vocals):
        return []
    whole = vocals.mean(axis=1) if vocals.ndim == 2 else vocals
    loud = np.percentile(_window_db(whole, n), 90) - GAP_UNDER_DB
    voiced = _window_db(mono, n) > max(loud, GAP_FLOOR_DB)
    for w in words:
        voiced[max(int((w["start"] - GAP_PAD_S) / GAP_STEP_S), 0): int(np.ceil((w["end"] + GAP_PAD_S) / GAP_STEP_S))] = False
    runs: list[list[int]] = []
    for k in np.flatnonzero(voiced):
        if runs and k - runs[-1][1] <= GAP_JOIN_S / GAP_STEP_S:
            runs[-1][1] = k + 1
        else:
            runs.append([k, k + 1])
    out = []
    for a, b in runs:
        if (b - a) * GAP_STEP_S >= GAP_MIN_S:
            t, end = a * GAP_STEP_S, b * GAP_STEP_S
            while end - t > 0:
                out.append((round(t, 2), round(min(t + GAP_CHUNK_S, end), 2)))
                t += GAP_CHUNK_S
    return out


def _window_db(x: np.ndarray, n: int) -> np.ndarray:
    frames = x[: len(x) // n * n].reshape(-1, n)
    return 10.0 * np.log10(np.mean(np.square(frames, dtype=np.float64), axis=1) + 1e-12)


def gap_words(vocals: np.ndarray, rate: int, gaps: list, work: Path, digest: str, warnings: list) -> list[dict]:
    """The words of each gap transcribed alone, the clip raised to one level; cached like the whole song's words."""
    cache = work / f"gaps_{digest}.json"
    done = json.loads(cache.read_text(encoding="utf-8")) if cache.is_file() else {}
    found: list[dict] = []
    for a, b in gaps:
        key = f"{a:g}-{b:g}"
        if key not in done:
            start = max(a - GAP_PAD_S, 0.0)
            clip = np.array(vocals[int(start * rate): int((b + GAP_PAD_S) * rate)], np.float32)
            rms = float(np.sqrt(np.mean(np.square(clip))) + 1e-9)
            clip *= min(10.0 ** (GAP_LEVEL_DB / 20.0) / rms, 0.99 / (float(np.abs(clip).max()) + 1e-9))
            path = work / "gap.wav"
            audio_io.save_wav(path, clip, rate)
            try:
                heard = _module("lyrics").transcribe(str(path), model_size=WHISPER_MODEL)["words"]
            except Exception as exc:
                warnings.append(f"a voiced stretch was not transcribed: {type(exc).__name__}")
                continue
            done[key] = [{**w, "start": w["start"] + start, "end": w["end"] + start} for w in heard]
            path.unlink(missing_ok=True)
        found += done[key]
    cache.write_text(json.dumps(done, default=_plain), encoding="utf-8")
    return found


def _decide_entry(song: Song, result: dict) -> str:
    """The entry from the first real lyric line, its time fitted to this file; only without one does the detector (and a
    line heard earlier than it) decide. Then whether what is before the entry is a scene. Fills ``song.report``."""
    bar, sure = result.get("verse1_bar"), result.get("verse1_confidence") or 0.0
    detector = _module("groove_loop").choose_entry(song)["entry_bar"]
    fit = result.get("fit")
    real = first_real_line(result.get("timed_lines") or [], song.stems["vocals"], song.rate) if fit else None
    if real is not None:
        used = line_entry(real["at"], detector, bar)
        note = f"the first lyric line is sung at bar {int(real['at'])} (the file's times fitted by {fit['offset_s']} s)"
        if detector < used < SHORT_OPENING_BARS:
            used, note = detector, f"{note}: under a phrase after bar {detector}, which stays the entry"
    else:
        used, real = detector, result.get("first_line")
        note = "no fitted lyric times: the first sung phrase"
        if real and line_entry(real["at"]) < detector:
            used, note = line_entry(real["at"]), f"a lyric line is heard at bar {int(real['at'])}, before the sung phrase"
    if used != detector:
        used = min(max(used, 0), max(song.bars - 3, 0))
    end = scene_end(song, result, used)
    if end is not None:
        own = own_opening(song, used, end)
        song.report.update(verse_bar=used, scene={"end_bar": end, "old_bar": detector, "new_bar": used},
                           opening_from=end if own else used)
        note += f"; a scene before it up to bar {end}: " + (
            "the song's own opening stands after it" if own else "the intro comes from the song after it")
    elif used != detector:
        song.report["verse_bar"] = used
    song.report["first_real"] = real
    song.report["entry_table"] = {
        "detector": detector, "map": bar, "map_confidence": sure, "used": used, "first_line": real["at"] if real else None,
        "first_line_s": real["s"] if real else None, "offset_s": fit["offset_s"] if fit else None,
        "agreeing": fit["agreeing"] if fit else 0, "matched": fit["matched"] if fit else 0, "reason": note}
    return note


def section_map(song: Song, song_path: Path, work: Path, length_s: float, trace: list, warnings: list, *, one_answer: bool = False) -> None:
    """``song_map`` on the remade song (verse 1 from lyrics matched to the file), its result in ``song.report``. The
    transcribed words are cached in ``work`` by the hash of the vocal audio; ``one_answer``: the map too, for the builds of one round. A map that fails or is missing is no error:
    verse 1 is then the first sustained sung phrase."""
    words, unread = None, None                  # ``unread``: why no words could be read at all
    try:
        with _stage(trace, "song_map") as line:
            maps = _module("song_map")
            work.mkdir(parents=True, exist_ok=True)
            mix, vocals = work / "mix.wav", work / "vocals.wav"
            audio_io.save_wav(mix, song.mix, song.rate)
            audio_io.save_wav(vocals, song.stems["vocals"], song.rate)
            digest = hashlib.sha1(np.ascontiguousarray(song.stems["vocals"]).tobytes()).hexdigest()[:16]
            cache = work / f"words_{digest}.json"
            started = time.perf_counter()
            if cache.is_file():
                words = json.loads(cache.read_text(encoding="utf-8"))
            else:
                try:
                    words = _module("lyrics").transcribe(str(vocals), model_size=WHISPER_MODEL)["words"]
                    cache.write_text(json.dumps(words, default=_plain), encoding="utf-8")
                except Exception as exc:
                    warnings.append(f"no words for the section map: {type(exc).__name__}")
                    words, unread = [], type(exc).__name__
            starts = [song.at(k) / song.rate for k in range(song.bars)]
            names = {"title": song.report.get("title", ""), "artist": song.report.get("artist", ""), "duration_s": length_s}

            def mapped(words: list) -> dict:             # the lyrics index may answer otherwise the next time: one answer for one question
                asked = json.dumps([digest, starts, words, names], default=_plain)
                kept = work / f"map_{hashlib.sha1(asked.encode()).hexdigest()[:16]}.json"
                if one_answer and kept.is_file():
                    return json.loads(kept.read_text(encoding="utf-8"))
                found = maps.song_map(mix, vocals, starts, words=words, **names)
                if one_answer and not str((found.get("lyrics") or {}).get("status")).startswith("lookup failed"):
                    kept.write_text(json.dumps(found, default=_plain), encoding="utf-8")
                return found
            result = mapped(words)
            if (result.get("lyrics") or {}).get("status") != "not looked up":
                begins = result.get("first_line")
                until = begins["s"] if begins else length_s / 2
                stem = song.stems["vocals"]
                gaps = voiced_gaps(stem, song.rate, words, until)
                more = gap_words(stem, song.rate, gaps, work, digest, warnings) if gaps else []
                if more:
                    words = sorted([*words, *more], key=lambda w: w["start"])
                    result = mapped(words)
                song.report["gap_words"] = {"stretches": gaps, "words": len(more)}
            heard_s = round(time.perf_counter() - started, 1)
            mix.unlink(missing_ok=True)
            vocals.unlink(missing_ok=True)
            song.report["song_map"], song.words = result, words
            note = _decide_entry(song, result)
            table = song.report["entry_table"]
            lyrics = (result.get("lyrics") or {}).get("status") or "not looked up"
            if lyrics.startswith("lookup failed"):
                warnings.append(f"lyrics {lyrics}: the entry rests on the heard words alone")
            line.update(decision=f"verse bar {table['used']}" if "verse_bar" in song.report else "first sung phrase",
                        reason=f"{note}; map verse 1 at bar {table['map']}, confidence {table['map_confidence']:.2f}, "
                               f"{result.get('source')}; lyrics {lyrics}; words in {heard_s:g} s")
    except Exception as exc:  # recorded in the trace by _stage
        warnings.append(f"no section map: {type(exc).__name__}")
        if words is None:
            unread = type(exc).__name__
    if unread and _has_singing(song):
        song.report["words_missing"] = (
            f"the words of this song could not be read ({unread}), so where the intro ends was chosen without them: "
            "build it again when the speech model loads")


def _has_singing(song: Song) -> bool:
    """Does the vocal stem hold a voice? The level ``song_map`` calls silent, so an instrumental is not held."""
    vocals = song.stems["vocals"]
    mono = vocals.mean(axis=1) if vocals.ndim == 2 else vocals
    n = int(GAP_STEP_S * song.rate)
    return len(mono) >= n and float(np.percentile(_window_db(mono, n), 95)) >= _module("song_map").SILENT_VOCAL_DB


def _laid_by_loop(groove: Groove) -> bool:
    """The loop stage already says what beat this intro needs (or that it is the song's own opening): no other layer."""
    report = groove.report
    return bool(report.get("continuous") or report.get("tier") == "o" or report.get("needs_beat_bars")
                or report.get("verse_needs_beat_bars"))


def beat_from_entry(layer: np.ndarray, at: int, rate: int) -> np.ndarray:
    """A copy of ``layer`` (a beat on the song's clock) that is silent well before frame ``at``, the entry, and whole from
    ``BEAT_ACROSS_S`` before it. A hit starts a little before its bar line: cut off at the line itself, the beat
    jumps in mid-wave there, which clicks."""
    out = np.array(layer, np.float32)
    whole = max(at - int(BEAT_ACROSS_S * rate), 0)
    start = max(whole - int(BEAT_FADE_S * rate), 0)
    out[:start] = 0.0
    out[start:whole] *= np.linspace(0.0, 1.0, whole - start, endpoint=False, dtype=np.float32)[:, None]
    return out


def lay_beat(song: Song, groove: Groove, trace: list) -> tuple[Groove, Song]:
    """``groove`` and ``song`` with ``groove_loop.beat_under``'s beat: under the intro, and under the song from the entry
    on (``beat_from_entry``). Both unchanged when no bar needs one (or for a made beat)."""
    if not (groove.report.get("needs_beat_bars") or groove.report.get("verse_needs_beat_bars")):
        return groove, song
    try:
        with _stage(trace, "beat_under") as line:
            under = _module("groove_loop").beat_under(song, groove)
            runs = under["report"].get("runs") or []
            line.update(decision=f"{len(runs)} stretch(es)", reason=", ".join(
                f"song bars {r['bars'][0]}-{r['bars'][-1]} {r.get('source', '')}".strip() for r in runs) or None)
    except Exception:  # recorded in the trace by _stage
        return groove, song
    if not runs:
        return groove, song
    intro = under["intro"].astype(np.float32)
    after = beat_from_entry(under["song"], song.at(groove.entry_bar), song.rate)
    layers = {**groove.layers, "beat": groove.layers.get("beat", 0.0) + intro}
    laid = replace(groove, audio=groove.audio + intro, layers=layers,
                   report={**groove.report, "beat_under": under["report"]})
    stems = {**song.stems, "drums": song.stems["drums"] + after}
    return laid, replace(song, mix=song.mix + after, stems=stems)


def soften(checks: list, song: Song, groove: Groove) -> list:
    """``intro_phrase`` only warns for the song's own bars running into the entry (owner approved such an intro). One the
    measurement could not judge passes when the intro is proven to be those bars (``intro_phrase_rule``)."""
    if not groove.report.get("continuous"):
        return checks

    def read(c: Check) -> Check:
        if c.name != "intro_phrase" or c.passed and c.judged:
            return c
        if c.judged:
            return replace(c, passed=True, why=f"Warning: {c.why}")
        bars = _module("intro_phrase_rule").own_bars(song, groove)
        if bars is None:
            return c
        return replace(c, passed=True, judged=True,
                       why=f"In phrase by construction: the intro is song bars {bars[0] + 1} to {bars[1] + 1}, running into "
                           f"the entry on a phrase line. (Measured: {c.why})")

    return [read(c) for c in checks]


DECIDED = ("switch_timing", "grid_switch", "intro_phrase")      # ``intro_decide``'s


def _decided(checks: list, audio, edit: Edit, song: Song, groove: Groove, laid: Groove | None) -> list:
    """``intro_decide`` on the checks of a finished file (its audio or path); a reading that fails leaves them as they are."""
    if laid is None or all(c.judged or c.name not in DECIDED for c in checks):
        return checks
    try:
        x = audio_io.load(audio, edit.rate) if isinstance(audio, (str, Path)) else audio
        return _module("intro_decide").decide(checks, x, edit, song, groove, laid, lambda: lay_beat(song, groove, [])[1])
    except Exception as exc:  # noqa: BLE001 - the checks then stay "not judged", and say why
        return [replace(c, why=f"{c.why} (Read with the song: {type(exc).__name__}: {exc})")
                if not c.judged and c.name in DECIDED else c
                for c in checks]


def _window_key(window) -> tuple:
    """What tells two loop choices apart, from a candidate dict or a groove."""
    report = window.report if isinstance(window, Groove) else window
    if report.get("segments"):
        return tuple(tuple(x) for x in report["segments"])
    got = window if isinstance(window, Groove) else None
    return ((got.window_bar, got.window_bars, got.source) if got
            else (window["window_bar"], window["window_bars"], window["source"]))


def _made_kick(laid: Groove):
    """``(the made beat's layer, its kick hits)`` of an intro, or None when nothing made lies under it."""
    layer = laid.layers.get("beat", laid.layers.get("kick"))
    if layer is None:
        return None
    hits = _module("beat_layer")._Drums(layer, SAMPLE_RATE).onsets("kick")[0]
    return (layer, hits) if len(hits) >= 2 else None


def _kick_hits(song: Song, groove: Groove, laid: Groove):
    """``(beats 0-3 that are judged, intro hit frames, verse hit frames)`` of a made beat, or None. Beats 1 and 3 where the
    made kick plays them, else where it plays at all; a beat without a kick is never averaged in."""
    made = _made_kick(laid)
    if made is None:
        return None
    step = song.bar / BEATS
    played = sorted({int(round(h / step)) % BEATS for h in made[1]})
    beats = [p for p in played if p in (0, 2)] or played
    intro = np.array([int(round((BEATS * bar + p) * step)) for bar in range(laid.n_bars) for p in beats])
    under = sorted(b for b in groove.report.get("verse_needs_beat_bars", []) if b >= groove.entry_bar)
    verse = np.array([song.at(b) + int(round(p * step)) for b in under for p in beats], int)
    return beats, intro, verse


def kick_reading(song: Song, groove: Groove, laid: Groove, sounding: Song) -> dict:
    """What code knows of the drums: the song's own drum stem against its mix, and how the made kick shows in its attack
    and its low end (``beat_layer.KICK_BANDS``), in the intro and in the first 8 bars of the verse apart."""
    beat = _module("beat_layer")
    under = beat._db(song.stems["drums"]) - beat._db(song.mix)
    found = {"drums_db": round(float(under), 1), "own_drums": bool(under > -beat.NO_DRUMS_DB), "beats": [], "intro": None,
             "verse": None}
    hits = _kick_hits(song, groove, laid)
    if hits is not None:
        beats, intro, verse = hits
        step = song.bar / BEATS
        found["beats"] = [p + 1 for p in beats]
        found["intro"] = beat.kick_reading(laid.audio, song.rate, intro, step)
        if len(verse):
            found["verse"] = beat.kick_reading(sounding.mix, song.rate, verse[:8 * len(beats)], step)
    return found


def _weak_parts(found: dict | None) -> dict:
    """``{"intro" | "verse": what is missing}`` for a made kick under a song without drums of its own."""
    if not found or found["own_drums"]:
        return {}
    missing = {part: _module("beat_layer").kick_missing(found[part]) for part in ("intro", "verse")}
    return {part: what for part, what in missing.items() if what}


def _with_clear_kick(song: Song, groove: Groove, laid: Groove, sounding: Song, trace: list) -> tuple[Groove, Song]:
    """The intro and the verse with the made kick raised in whichever of the two it is too weak, for what is missing."""
    beat = _module("beat_layer")
    weak = _weak_parts(kick_reading(song, groove, laid, sounding))
    if not weak:
        raise ValueError("no made kick that is too weak")
    beats, intro, verse = _kick_hits(song, groove, laid)
    step, reports = song.bar / BEATS, {}
    with _stage(trace, "clear_kick") as line:
        if "intro" in weak:
            layer = _made_kick(laid)[0]
            audio, reports["intro"] = beat.clear_kick(laid.audio, song.rate, intro, step, beat=layer, fix=weak["intro"])
            name = "beat" if "beat" in laid.layers else "kick"
            laid = replace(laid, audio=audio, layers={**laid.layers, name: layer + (audio - laid.audio)})
        if "verse" in weak:
            a, b = song.at(groove.entry_bar), min(int(verse[-1] + song.bar), len(sounding.mix))
            audio, reports["verse"] = beat.clear_kick(sounding.mix[a:b], song.rate, verse - a, step, fix=weak["verse"])
            mix, drums = sounding.mix.copy(), sounding.stems["drums"].copy()
            drums[a:b] += audio - mix[a:b]
            mix[a:b] = audio
            sounding = replace(sounding, mix=mix, stems={**sounding.stems, "drums": drums})
        line.update(decision=", ".join(f"{k}: {'met' if r['reached'] else 'not met'}" for k, r in reports.items()),
                    reason=str(reports))
    return replace(laid, report={**laid.report, "kick_made_clear": reports}), sounding


def bar_facts(best: dict) -> dict:
    """How the intro's bars are made, whether the phrase is confirmed and every check that was not judged, in plain words
    (DJAI-532): what a listener would notice before any number."""
    groove, facts = best["groove"], {}
    report = getattr(groove, "report", {})
    segments = report.get("segments")
    if segments:
        bars = [w + i + 1 for w, length, _ in segments for i in range(int(length))]
    elif groove.window_bar is not None and groove.window_bars:
        bars = [groove.window_bar + i % groove.window_bars + 1 for i in range(groove.n_bars)]
    else:
        bars = []
    doubled = sorted({a for a, b in zip(bars, bars[1:]) if a == b})
    if bars:
        facts["the intro bars are made of song bars"] = (
            f"{', '.join(map(str, bars))} ({len(set(bars))} different bars in {len(bars)}"
            + (f"; bar {', '.join(map(str, doubled))} played twice in a row" if doubled else "") + ")")
    elif groove.source == "beat":
        facts["the intro bars are"] = "a made beat, none of the song's bars"
    checks = {c.name: c for c in best.get("checks", ())}
    built = checks.get("intro_phrase")               # the file's own check, calibrated; ``phrase_ok`` only ranks loops
    loose = report.get("phrase_ok")
    if built is not None and built.judged:
        facts["phrase"] = ("the built intro's chords are in step with the song at the switch" if built.passed
                           else "the built intro's chords are OUT of step with the song at the switch")
    else:
        facts["phrase"] = "not judged on the built intro"
    if loose is not None:
        facts["the loop stage's rougher phrase reading"] = "agrees" if loose else "does not agree"
    unjudged = [c.name for c in best.get("checks", ()) if not c.judged and not c.advisory]
    if unjudged:
        facts["could not be measured (neither a pass nor a fault)"] = ", ".join(unjudged)
    out_of_step = not built.passed if built is not None and built.judged else loose is False
    if doubled or out_of_step:
        facts["note"] = "a doubled bar or a phrase out of step is a strong reason to try another window"
    return facts


def song_facts(song: Song, best: dict, styles) -> dict:
    """What the deciding step tells the model of a song before it listens. Never a name or title."""
    facts = {"tempo": f"{best['edit'].bpm:g} BPM", "intro bars": best["edit"].intro_bars,
             "intro made from": best["groove"].source}
    if styles:
        facts["style"] = styles[0]
    if song.report.get("language") == "ar":
        facts["vocals"] = "Arabic"
    facts.update(bar_facts(best))
    room = best.get("room")
    if room:
        facts["melody between the hits"] = (f"{room['middle_db']} dB before thinning, {room.get('after_db', room['middle_db'])} "
                                            f"dB now; the references have {room['limit_db']} dB or lower (lower leaves more "
                                            "room for another record)")
    found = best.get("kick")
    if not found:                                        # facts that could not be measured are left out
        return facts
    facts["the song's own drums"] = (f"{'present' if found['own_drums'] else 'none'} (drum stem {-found['drums_db']:.0f} dB "
                                     "under the music)")
    for part in ("intro", "verse") if not found["own_drums"] else ():      # a song's own kick is not a made one
        reading = found[part]
        if reading:
            missing = _module("beat_layer").kick_missing(reading)
            facts[f"made kick in the {part}"] = (
                f"on beats {', '.join(map(str, found['beats']))}; attack {reading['attack']} dB, low end {reading['low end']} "
                f"dB over half a beat later; missing: {' and '.join('the ' + m for m in missing) or 'neither'}")
    if found["intro"] and not found["own_drums"]:
        facts["a small speaker"] = "shows the attack and little below 150 Hz"
    return facts


def _need(answer: dict) -> str:
    """The verdict of ``beat_layer.needs``."""
    return answer["action"] if answer.get("action") in NEEDS else "none"


def _beat_groove(song: Song, n_bars: int, entry_bar: int | None, seed: int) -> Groove:
    """A made beat as the whole intro: the last resort when the song has no groove of its own."""
    made = _module("beat_layer").make_beat(song, n_bars, seed=seed)
    if entry_bar is None:
        entry_bar = _module("groove_loop").choose_entry(song, **_verse(song))["entry_bar"]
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
    return _module("groove_loop").build(song, n_bars=groove.n_bars, window=candidate, **_verse(song), **_scene(song))


def _cleaned(song: Song, groove: Groove, trace: list) -> Groove:
    """A loop made of stems with its plain stem sum replaced by ``stem_clean``'s instrumental. A loop of the mix is
    left alone; a cleaner that fails leaves the plain sum and says so in the trace."""
    if "rest" in groove.layers or groove.window_bar is None or groove.report.get("continuous"):
        return groove
    if song.played:
        return _without_leak(song, groove, trace)
    try:
        with _stage(trace, "stem_clean") as line:
            gain = np.float32(groove.report.get("stem_gain", 1.0))
            stems = {s: x * (gain if s != "vocals" else np.float32(1.0)) for s, x in song.stems.items()}
            full = (stems["drums"] + stems["bass"] + stems["other"]).astype(np.float32)
            spans = set()
            for w, length, source in groove.report["segments"]:
                start = (song.at(groove.entry_bar) - int(round(length * song.bar))) if source == "lead" else song.at(w)
                # one bar more in front: the join's crossfade reads what precedes the part
                spans.add((max(start - int(round(song.bar)), 0),
                           min(max(start, 0) + int(np.ceil(length * song.bar)) + 1, len(song.mix))))
            for a, b in sorted(spans):
                made = _module("stem_clean").clean_instrumental(song.mix, stems, song.rate, a, b, song.bar)
                full[a:b] = made["audio"]
            audio = _module("groove_loop").render_like(full, song, groove)
            line.update(decision=made["source"], reason=f"vocal residue {made['report'].get('residue_db')} dB")
    except Exception:  # recorded in the trace by _stage
        return groove
    # the difference goes into "other": finishing treats a layer it does not know as a beat of its own
    layers = {**groove.layers, "other": groove.layers.get("other", 0.0) + (audio - groove.audio)}
    return replace(groove, audio=audio, layers=layers, report={**groove.report, "stem_clean": made["report"]})


def _without_leak(song: Song, groove: Groove, trace: list) -> Groove:
    """A loop made of the played cuts, which are the song without its voice already: only what the splitter left of the
    voice is taken out, and only where a short stretch of it can be heard (``groove_loop.voice_left``)."""
    loops = _module("groove_loop")
    voice = loops.render_like(song.stems["vocals"], song, groove) * np.float32(groove.report.get("stem_gain", 1.0))
    left = loops.voice_left(groove.audio, voice, song.rate)
    if left <= loops.VOICE_LEFT_DB:
        return groove
    with _stage(trace, "stem_clean") as line:
        audio = _module("stem_clean").cancel_leak(groove.audio, voice).astype(np.float32)
        after = loops.voice_left(audio, voice, song.rate)
        line.update(decision="played cuts, leak cancelled", reason=f"voice left {left:.1f} dB, now {after:.1f} dB")
    layers = {**groove.layers, "other": groove.layers.get("other", 0.0) + (audio - groove.audio)}
    return replace(groove, audio=audio, layers=layers)


def _pickup_frames(song: Song, groove: Groove) -> int:
    """The end of a continuous intro where the song's own vocal pickup is heard."""
    beats = groove.report.get("pickup_in_audio_beats") or 0.0
    if not groove.report.get("continuous") or beats <= 0:
        return 0
    pad = getattr(_module("groove_loop"), "PICKUP_PAD_BEATS", 0.0)
    return min(int(round((beats + pad) * song.bar / BEATS)), int(song.bar) - 1)


def _vocal_residues(song: Song, groove: Groove) -> list[float]:
    """Every intro bar's leftover vocal: the most any short stretch of the bar holds (``groove_loop.voice_left``), as the
    finished file is read. A sum over the bar hid the end of a sung line that stops in its first half."""
    if groove.window_bar is None:
        return []
    loops = _module("groove_loop")
    vocals = loops.render_like(song.stems["vocals"], song, groove)
    vocals = vocals * np.float32(groove.report.get("stem_gain", 1.0))
    out = []
    for i in range(groove.n_bars):
        a, b = int(round(i * song.bar)), int(round((i + 1) * song.bar))
        if i == groove.n_bars - 1:
            b -= _pickup_frames(song, groove)                   # the voice leading into verse 1 is meant to be there
            if b - a < song.bar / BEATS:                          # all of the bar is that voice: nothing is left over in it
                out.append(NO_VOICE_DB)
                continue
        out.append(loops.voice_left(groove.audio[a:b], vocals[a:b], song.rate))
    return out


def carrying_layers(song: Song, groove: Groove) -> dict[str, tuple[float, float]]:
    """Per layer of the intro, at its worst bar over the leftover-voice limit: ``(how much of the layer moves with the
    vocal stem, dB under the layer; the same against the whole intro there)``. The second says whether the layer carries
    the voice: a layer near silent moves with anything and puts nothing in the intro."""
    loops = _module("groove_loop")
    vocals = loops.render_like(song.stems["vocals"], song, groove) * np.float32(groove.report.get("stem_gain", 1.0))
    residues = _vocal_residues(song, groove)
    over = [i for i, v in enumerate(residues) if v > VOCAL_LIMIT_DB] or [int(np.argmax(residues))]
    power = lambda x: float(np.mean(np.square(x.mean(axis=1), dtype=np.float64))) + 1e-20
    out = {}
    for name in ("drums", "bass", "other"):
        if name not in groove.layers:
            continue
        found = []
        for i in over:
            a, b = int(round(i * song.bar)), int(round((i + 1) * song.bar))
            if i == groove.n_bars - 1:
                b -= _pickup_frames(song, groove)
            x = groove.layers[name][a:b]
            raw = float(loops.voice_left(x, vocals[a:b], song.rate))
            found.append((raw + 10 * np.log10(power(x) / power(groove.audio[a:b])), raw))
        into, raw = max(found)
        out[name] = (round(raw, 1), round(float(into), 1))
    return out


def _with_layer(groove: Groove, melody: np.ndarray, how: str) -> Groove:
    """The intro with ``melody`` as its melody layer: the drums and bass of the same bars, what is in no layer left out
    with the old melody. The switch is then a join, as for a loop."""
    layers = {name: groove.layers[name] for name in ("drums", "bass")}
    layers["other"] = melody.astype(np.float32)
    entry = groove.report.get("entry") or {}
    report = {**groove.report, "continuous": False, "pickup_beats": entry.get("pickup_beats", 0.0),
              "pickup_in_audio_beats": 0.0, "melody": how}
    return replace(groove, audio=layers["drums"] + layers["bass"] + layers["other"], layers=layers, source="stems",
                   report=report)


def _without_melody(song: Song, groove: Groove) -> Groove:
    """The melody left out of every bar alike (DJAI-479, 481)."""
    return _with_layer(groove, np.zeros_like(groove.layers["other"]),
                       "dropped: a voice comes in with it, drums and bass carry the intro")


def _with_donors(song: Song, groove: Groove, donors: dict[int, np.ndarray]) -> Groove:
    """The melody of the intro bars in ``donors`` (0 = first) swapped for another bar's; the other bars stay."""
    melody = groove.layers["other"].astype(np.float32).copy()
    fade = int(0.01 * song.rate)
    for i, audio in donors.items():
        a, b = int(round(i * song.bar)), int(round((i + 1) * song.bar))
        audio = audio[: b - a]
        melody[a:b] = np.pad(audio, ((0, b - a - len(audio)), (0, 0)))
        if a >= fade and i - 1 not in donors:
            melody[a - fade: a] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        if len(melody) >= b + fade and i + 1 not in donors:
            melody[b: b + fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    return _with_layer(groove, melody, f"intro bars {', '.join(str(i + 1) for i in sorted(donors))} of other bars of the "
                                       f"song with the same chords and no voice")


def _donor_said(bar: int, source: int, donor: int | None, seen: dict) -> str:
    """One intro bar's search (``groove_loop.donor_bar``) in words, every bar counted from 1."""
    who = f"intro bar {bar + 1} (song bar {source + 1})"
    if donor is not None:
        return f"{who}: song bar {donor + 1}"
    near = seen["nearest"]
    near = "" if near is None else f", the nearest {near[0]:.1f} dB at song bar {near[1] + 1}"
    return (f"{who}: none of {seen['bars']} bars: {seen['chords']} other chords, {seen['level']} level over "
            f"{_module('groove_loop').DONOR_LEVEL_DB:g} dB apart, {seen['voice']} with the voice{near}")


def _ear_says(song: Song, attempt: dict, ear) -> str | None:
    """What the ear says of the melody layer around every bar over the limit: a remark only where each place passes,
    "" where it answered and did not clear one, None where nothing is known (off, no money, no usable answer)."""
    groove = attempt.get("laid") or attempt.get("groove")
    if ear is None or groove is None or "other" not in groove.layers:
        return None
    residues = _vocal_residues(song, groove)
    over = [i for i, v in enumerate(residues) if v > VOCAL_LIMIT_DB] or [int(np.argmax(residues))]
    starts, covered = [], set()
    for i in over:
        if i not in covered:
            starts.append(max(min(i - 1, groove.n_bars - 3), 0))       # the failing bar with its neighbours, about 9 s
            covered |= set(range(starts[-1], starts[-1] + 3))
    said = None
    for start in starts:
        clip = groove.layers["other"][int(round(start * song.bar)): int(round((start + 3) * song.bar))].mean(axis=1)
        voice, step = song.stems["vocals"].mean(axis=1), max(int(song.bar), 1)
        loudest = max(range(0, max(len(voice) - len(clip), 0) + 1, step),
                      key=lambda a: float(np.mean(np.square(voice[a: a + len(clip)]))))
        said = ear.remark(clip.astype(np.float32), voice[loudest: loudest + len(clip)].astype(np.float32), song.rate)
        if not said:
            break
    return said


def _remarked(attempt: dict, said: str) -> dict:
    """``attempt`` with its leftover-voice line as a remark: let through with its reading and what the ear named."""
    checks = [replace(c, passed=True, why=f"Warning: {said}. {c.why}") if c.name == "intro_vocal" else c for c in attempt["checks"]]
    return {**attempt, "checks": checks, "score": score(checks)}


def _leave_out(song: Song, best: dict, tried: list, loop: Groove | None, trace: list, seed: int, debug: Path | None,
               sung: tuple, ear=None) -> tuple[dict, list]:
    """``(best, tried)``. Where every attempt still holds a voice and only the melody layer carries it, in this order:
    that layer of the failing bars from a donor bar (``groove_loop.donor_bar``); the ear with its control, which may turn
    the line into a remark (``voice_ear``); the intro without the layer, only where the ear answered and did not clear it.
    With the ear off nothing is known about what the layer holds and the fault stays. An attempt is taken only when the
    voice is gone and no fault has come that ``best`` does not have."""
    if loop is None or "other" not in getattr(loop, "layers", {}) or not tried or not all(voice_left_over(t) for t in tried):
        return best, tried
    carried = carrying_layers(song, loop)
    heavy = [name for name, (_, into) in carried.items() if into > VOCAL_LIMIT_DB]
    figures = ", ".join(f"{name} {raw} dB of itself, {into} dB of the intro" for name, (raw, into) in carried.items())
    trace.append({"stage": "singer_layer", "seconds": 0.0,
                  "decision": "the melody layer carries it" if heavy == ["other"] else "left as it is", "reason": figures})
    if heavy != ["other"]:
        return best, tried
    had = {c.name for c in failures(best["checks"])}

    def taken(label: str, make) -> dict | None:
        nonlocal tried
        try:
            attempt = _attempt(label, make, "auto", song, trace, seed, debug, sung=sung)
        except Exception as exc:  # noqa: BLE001 - this way cannot be built: the next one, or the intro as it was
            trace.append({"stage": f"attempt:{label}", "seconds": 0.0, "decision": "skipped",
                          "reason": f"{type(exc).__name__}: {exc}"})
            return None
        tried = [*tried, attempt]
        failed = {c.name for c in failures(attempt["checks"])}
        if not voice_left_over(attempt) and not failed - had:
            return attempt
        trace.append({"stage": f"attempt:{label}", "seconds": 0.0, "decision": "not taken",
                      "reason": f"voice still there or a new fault: {', '.join(sorted(failed)) or 'none'}"})
        return None

    loops = _module("groove_loop")
    residues = _vocal_residues(song, loop)
    over = [i for i, v in enumerate(residues) if v > VOCAL_LIMIT_DB] or [int(np.argmax(residues))]
    entry = loop.entry_bar
    segments = loop.report.get("segments") or []
    sources = [(entry - int(k) if src == "lead" else w) + j for w, k, src in segments for j in range(int(k))]
    seen = {i: {} for i in over if i < len(sources)}
    donors = {i: loops.donor_bar(song, sources[i], VOCAL_LIMIT_DB, seen[i]) for i in seen}
    if donors:
        trace.append({"stage": "donor_bar", "seconds": 0.0,
                      "decision": "no donor" if None in donors.values() else "a donor",
                      "reason": "; ".join(_donor_said(i, sources[i], w, seen[i]) for i, w in donors.items())})
    if donors and all(w is not None for w in donors.values()):
        gain = np.float32(loop.report.get("stem_gain", 1.0))
        audio = {i: song.stems["other"][song.at(w): song.at(w + 1)] * gain for i, w in donors.items()}
        if got := taken("donor_melody", lambda: _with_beat(song, _with_donors(song, loop, audio), trace, seed, swap=False)):
            return got, tried
    said = _ear_says(song, best, ear)
    if said is None:
        trace.append({"stage": "voice_ear", "seconds": 0.0, "decision": "the fault stays", "reason": "no listener's answer"})
        return best, tried
    if said:
        trace.append({"stage": "voice_ear", "seconds": 0.0, "decision": "a remark", "reason": said})
        got = _remarked(best, said)
        return got, [got if t is best else t for t in tried]
    if got := taken("without_melody", lambda: _with_beat(song, _without_melody(song, loop), trace, seed, swap=False)):
        return got, tried
    return best, tried


def loops_no_worse(candidates: list[dict]) -> list[dict]:
    """The ranked loops that may replace the first one for its chord phrase alone: in step with the verse and at least as
    good as it on every other count (voice taken out, cropped melody, level, a sparse groove, cost). Swapping for a
    worse loop replaced an intro the owner had approved by ear."""
    if not candidates or "parts" not in candidates[0]:
        return []
    own = candidates[0]
    sparse = _module("groove_loop").SPARSE_BADNESS
    return [c for c in candidates[1:]
            if c["phrase_ok"] and not c["cropped"] and (c["level_ok"] or not own["level_ok"])
            and (c["source"] == "mix" or own["source"] != "mix")
            and (c["parts"]["missing"] <= sparse or own["parts"]["missing"] > sparse) and c["total"] <= own["total"]]


def _file_passes(song: Song, groove: Groove, *, bass: bool = True) -> bool:
    """The finished file's own chord-phrase and beat-1 checks on this loop followed by the song from the entry: one
    fault is not traded for the other. ``bass=False``: the drums alone have to show beat 1."""
    checker = _module("file_check")
    after = song.mix[song.at(groove.entry_bar): song.at(groove.entry_bar + groove.n_bars + checker.PHRASE_SONG_BARS)]
    x = resample_poly(np.concatenate((groove.audio, after)).mean(axis=1), checker.ASR, song.rate).astype(np.float32)
    phrase = checker.check_phrase(x, song.bpm, groove.n_bars)
    return bool(phrase.judged and phrase.passed and checker.check_start(x, song.bpm, bass=bass).passed)


def vocal_check(song: Song, groove: Groove) -> Check:
    """The worst intro bar's leftover vocal (``_vocal_residues``: what the vocal stem explains of the groove), against ``VOCAL_LIMIT_DB``. The chosen pickup is added later by finishing and is not part of the groove. It cannot
    see a voice the separator left out of the vocal stem."""
    worst, bar_no = -60.0, 1
    residues = _vocal_residues(song, groove)
    if not residues:
        why = "Nothing to measure: the intro plays none of the song's bars."
        return Check("intro_vocal", False, None, VOCAL_LIMIT_DB, why, judged=False, advisory=True)
    for i, value in enumerate(residues):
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
            if _laid_by_loop(groove):
                line.update(decision="none", reason="the loop stage decides the beat for this intro (beat_under)")
                return groove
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


PART_LAYERS = {"drums": ("drums", "beat"), "bass": ("bass",), "melody": ("other",), "voice": ("rest",)}


def part_levels(song: Song, laid: Groove, edit: Edit) -> tuple[list[dict], float]:
    """``(per intro bar, unexplained dB)``: each part's level in the BUILT intro against the same stem in the song's full
    groove (its reference bars). The finished bar is fitted as a sum of the laid intro's parts, each with its own gain
    (least squares, none negative); what finishing's filters change within a part is not told apart, and the second number
    says how much of the built intro the fit leaves unexplained (dB under it)."""
    from scipy.optimize import nnls

    reference = [b for b in laid.report.get("reference_bars") or [] if 0 <= b < song.bars] or [laid.entry_bar]
    stems = {"drums": "drums", "bass": "bass", "melody": "other", "voice": "vocals"}
    full = {part: float(np.sqrt(np.mean([np.mean(np.square(song.stems[name][song.at(b) : song.at(b + 1)].mean(axis=1)))
                                         for b in reference]) + 1e-12)) for part, name in stems.items()}
    scale = edit.rate / song.rate
    built = edit.audio[edit.beat0 :].mean(axis=1) if edit.audio.ndim == 2 else edit.audio[edit.beat0 :]
    parts = {part: sum((laid.layers[k] for k in keys if k in laid.layers), np.zeros_like(laid.audio)).mean(axis=1)
             for part, keys in PART_LAYERS.items()}
    bar = 240.0 / edit.bpm * edit.rate
    out, left, total = [], 0.0, 0.0
    for i in range(edit.intro_bars):
        a, b = int(round(i * bar)), int(round((i + 1) * bar))
        y = built[a:b].astype(float)
        x = np.stack([np.interp(np.arange(len(y)) / scale + a / scale, np.arange(len(p)), p) for p in parts.values()], axis=1)
        gain, miss = nnls(x, y) if len(y) else (np.zeros(x.shape[1]), 0.0)
        left, total = left + miss**2, total + float(np.sum(y**2))
        row = {"bar": i + 1}
        for k, part in enumerate(parts):
            level = float(np.sqrt(np.mean(np.square(gain[k] * x[:, k])) + 1e-12))
            row[part] = round(max(20 * float(np.log10(level / full[part])), -60.0), 1)
        out.append(row)
    return out, round(10 * float(np.log10((total + 1e-9) / (left + 1e-9))), 1)


def built_facts(song: Song, best: dict) -> dict:
    """What the finished intro of one choice measures: per intro bar and part its level, and every check by name."""
    checks = [c for c in best["checks"] if not c.advisory]
    levels, explained = part_levels(song, best["laid"], best["edit"])
    return {"levels_db": levels, "fit_db": explained, **not_clean(usability(best)),
            "passed": [c.name for c in checks if c.judged and c.passed], "warnings": [c.why for c in checks
                                                                                    if c.why.startswith("Warning:")]}


NO_LYRIC_CHECK = "lyric_before_entry: lyric check did not run: no matched lyric line"


def usability(best: dict) -> dict:
    """What one build's checks allow to be said of it. "usable" needs no failed check and a lyric check that ran or does
    not apply: a check that did not run is named, never read as passed."""
    checks = [c for c in best["checks"] if not c.advisory]
    failed = [c for c in checks if c.judged and not c.passed]
    not_judged = [c.name for c in checks if not c.judged]
    reasons = [f"{c.name}: {c.why}" for c in failed]
    lyric = next((c for c in best["checks"] if c.name == "lyric_before_entry"), None)
    unheard = lyric is None or not (lyric.judged or lyric.advisory)
    if unheard:
        not_judged += [] if "lyric_before_entry" in not_judged else ["lyric_before_entry"]
        reasons.append(NO_LYRIC_CHECK)
    return {"usable": not failed and not unheard, "failed": [c.name for c in failed], "not_judged": not_judged,
            "reasons": reasons}


def not_clean(facts: dict) -> dict:
    """``facts`` with a plain sentence added where nothing failed but something was not judged: nobody may read it as
    clean."""
    if facts["not_judged"] and not facts["failed"]:
        facts["reasons"].append("not clean: nothing failed, but these checks were not judged: "
                                + ", ".join(facts["not_judged"]))
    return facts


def entry_facts(song: Song, bar: int, built: dict | None, *, n_bars: int = N_BARS, seed: int = 0,
                engine_bar: int | None = None) -> dict:
    """Whether the song may be entered on ``bar`` (from 1): the engine's intro is built in front of it (or ``built``,
    what that build measured) and takes every check of any build. A check not judged is named, never counted as passed.
    On a sung song no bar after ``engine_bar`` is usable, whatever the checks say: the engine enters on the first sung
    phrase, and ``lyric_before_entry`` only runs where lyrics were matched."""
    if built is None:
        try:
            best, _, _ = best_edit(song, [], n_bars=n_bars, seed=seed, intro={"entry_bar": bar - 1})
        except Exception as exc:  # noqa: BLE001 - a bar that cannot be built is a bar that fails, with the reason
            return {"usable": False, "failed": ["not_built"], "not_judged": [], "reasons": [f"could not be built: {exc}"]}
    else:
        best = built
    out = usability(best)
    if engine_bar is not None and bar > engine_bar and best["sung"][1] is not None:
        out["usable"] = False
        out["failed"].append("singing_started")
        out["reasons"].append(f"singing_started: the song is already singing from bar {engine_bar}, the engine's entry")
    return not_clean(out)


def build_choice(song_path, stems_dir, out_dir, listing: list[dict], candidate_id: int, *, beat: str = "auto",
                 melody: bool | None = None, entry_bar: int | None = None, **kwargs) -> dict:
    """Build one intro of ``listing`` (``rep["intros"]``), as ``build_song`` does. ``beat``: "auto", "added" or "none".
    ``melody``: override the listed one. ``entry_bar``: enter the song on this bar, counted from 1 (an ``entries`` value).
    The default with nothing changed is the default build."""
    entry = next((e for e in listing if e["id"] == candidate_id), None)
    if entry is None:
        raise ValueError(f"no intro {candidate_id} in the listing")
    choice = entry["choice"]
    if choice is None and entry_bar is not None and beat == "auto" and melody is None:
        return build_song(song_path, stems_dir, out_dir, intro={"entry_bar": int(entry_bar) - 1}, **kwargs)
    if choice is None and (beat != "auto" or melody is not None):
        choice = {"tier": entry["tier"], "segments": entry["segments"], "melody": entry["melody"] == "kept",
                  "chosen": True}
    if choice is not None:
        choice = {**choice, "beat": beat}
        if melody is not None:
            choice["melody"] = bool(melody)
        if entry_bar is not None:
            choice["entry_bar"] = int(entry_bar) - 1
    return build_song(song_path, stems_dir, out_dir, intro=choice, **kwargs)


def first_groove(
    song: Song, n_bars: int, trace: list, seed: int, intro: dict | None = None
) -> tuple[Groove, Groove | None]:
    """``(groove, loop)``: the intro to try first and the song's own loop it came from (None when there is none).
    ``intro``: ``{"entry_bar": n}`` alone asks for the engine's own intro in front of another entry bar. Else it is the
    ``choice`` of an entry of ``groove_loop.list_intros``, with an optional ``"beat"``: "auto" (as the
    engine lays one, the default), "added" (a beat laid under the song's drums) or "none". A choice that cannot be built
    is an error, never silently another intro."""
    loop = None
    given = {"entry_bar": intro["entry_bar"]} if intro and "entry_bar" in intro else {}
    if intro is not None and "segments" in intro:
        with _stage(trace, "groove_loop") as line:
            loop = _module("groove_loop").build(song, n_bars=n_bars, window=intro, **_verse(song), **_scene(song),
                                                **given)
            line.update(decision=f"the chosen intro: {intro['segments']}", reason=loop.report.get("why"))
        beat = intro.get("beat", "auto")
        if beat not in ("auto", "added", "none"):
            raise ValueError(f"unknown beat choice {beat!r}")
        clean = _cleaned(song, loop, trace)
        if beat == "none":
            return clean, loop
        if beat == "added":
            return _module("beat_layer").reinforce(clean, song), loop
        return _with_beat(song, clean, trace, seed, swap=False), loop
    try:
        with _stage(trace, "groove_loop") as line:
            loop = _module("groove_loop").build(song, n_bars=n_bars, **_verse(song), **_scene(song), **given)
            start = song.report.get("opening_from")
            if start is not None:                         # no retry may go back into the scene
                loop.report["candidates"] = [
                    c for c in loop.report.get("candidates", [])
                    if min(w for w, *_ in c.get("segments") or [[c["window_bar"]]]) >= start]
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
    """The checks that were judged and did not pass. Advisory ones (DJAI-435) are reported, never counted."""
    return [c for c in checks if c.judged and not c.passed and not c.advisory]


def grid_checks(path_or_audio, edit: Edit) -> tuple[dict | None, list]:
    """``grid_view``'s measurement and its three checks, unjudged ones marked so. A measurement that fails gives three
    unjudged checks, never silence."""
    try:
        view = _module("grid_view")
        if edit.one_tempo_until_s is None:
            measured = view.measure(path_or_audio, bpm=edit.bpm, beat1_s=edit.beat0 / edit.rate, intro_bars=edit.intro_bars,
                                    rate=edit.rate)
            checks = view.verdict(measured)
        else:
            sound = path_or_audio if isinstance(path_or_audio, np.ndarray) else audio_io.load(path_or_audio, edit.rate)
            measured, checks = _by_part(sound, edit.grid, edit.rate, edit.intro_bars)
    except Exception as exc:
        why = f"Not judged: the grid measurement failed ({type(exc).__name__}: {exc})."
        return None, [Check(name, False, None, None, why, judged=False) for name in GRID_CHECKS]
    return measured, [replace(c, judged=False) if c.value is None and c.why.startswith("Not judged") else c
                      for c in checks]


def _by_part(sound: np.ndarray, grid: tempo_grid.TempoGrid, rate: int, intro_bars: int, drums: bool = False) -> tuple[dict, list]:
    """``grid_view`` on each stretch of one tempo. The measurement of the first is returned, and its checks; where a later stretch
    fails a check the first passes, that failure stands, named with its bar."""
    view = _module("grid_view")
    first, *later = grid.parts(len(sound) / rate)

    def read(part: tempo_grid.Part, intro: int) -> dict:
        from_s = max(part.start_s - (0.05 if part is not first else 0.0), 0.0)            # its first hit whole
        cut = sound[int(from_s * rate):int(part.end_s * rate)]
        return view.measure(cut, bpm=part.anchor.bpm, beat1_s=part.anchor.at_s - from_s, intro_bars=intro, rate=rate, **({"drums": cut} if drums else {}))
    measured = read(first, intro_bars)
    checks = {c.name: c for c in view.verdict(measured)}
    for part in later:
        try:
            found = {c.name: c for c in view.verdict(read(part, 0))}
        except ValueError:                                # a last stretch too short to be timed
            continue
        for name in ("grid_drift", "grid_offset"):
            c, had = found.get(name), checks.get(name)
            if c and had and c.judged and not c.passed and c.value is not None and had.passed:
                checks[name] = replace(c, why=f"From bar {part.first_bar + 1} on, at {part.anchor.bpm:g} BPM: {c.why}", bar=part.first_bar + 1, at_s=part.start_s)
    return measured, list(checks.values())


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


def song_drift(song: Song, record: dict[str, np.ndarray] | np.ndarray | None = None) -> Check:
    """``grid_view``'s drift on the remade song's own drums, on the song's timeline and so with its tighter limit for a
    stem. Silent or sparse drums cannot be timed and are not judged. ``record``: the recording's own parts (or its drums
    alone), where the song still lies on its time map: what the recording has itself is then a remark, not a fault."""
    try:
        view = _module("grid_view")
        if song.report.get("tempo_after"):
            checks = _by_part(song.stems["drums"], song.grid, song.rate, 0, drums=True)[1]
        else:
            measured = view.measure(song.stems["drums"], bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                    drums=song.stems["drums"], rate=song.rate)
            checks = view.verdict(measured)
        drift = next(c for c in checks if c.name == "grid_drift")
    except Exception as exc:
        why = f"Not judged: the drums could not be timed ({type(exc).__name__}: {exc})."
        return Check("song_drift", False, None, None, why, judged=False)
    judged = drift.judged and drift.value is not None
    read = replace(drift, name="song_drift", why=f"In the song's own drums: {drift.why}", judged=judged)
    if song.report.get("tempo_after") or not measured.get("windows"):
        return read
    if isinstance(record, np.ndarray):
        record = {"drums": record}
    recorded = _recorded_kick(song, None if record is None else record["drums"], measured["windows"])
    if judged and drift.passed:
        check, asked = _kick_under(song, read, measured["windows"], recorded)
    else:
        check, asked = _by_single_attacks(song, read, measured["windows"], recorded)
    if record is None or not song.report.get("source_map") or not check.judged or check.passed:
        return check
    return _against_recording(song, check, record, measured["windows"], asked)


def _against_recording(song: Song, check: Check, record: dict[str, np.ndarray], windows: list[dict], asked: str) -> Check:
    """``drift_witness.decide`` where the file failed: every reading taken on the file and on the untouched recording."""
    try:
        witness = _module("drift_witness")
        beat1_s = song.beat0 / song.rate
        length_s = len(song.stems["drums"]) / song.rate
        names = ["stretches", *(n for n in witness.ORDER if n in record and n in song.stems or n == "kick")]
        read = {name: (witness.readings(song.stems, song.rate, song.bpm, beat1_s, windows, name),
                       witness.record_readings(record, song.rate, song.report["source_map"], song.bpm, beat1_s, length_s, windows, name))
                for name in names}
        if asked not in read:
            raise KeyError(asked)
        said = witness.decide(read, asked)
    except Exception as exc:  # noqa: BLE001 - the file's own reading stands, and the why says the recording was not read
        return replace(check, why=f"{check.why} (the recording could not be compared: {type(exc).__name__})")
    if said.passed is None:
        return replace(check, passed=False, value=None, judged=False, at_s=None, bar=None, why=f"Not judged: {said.why}")
    why = f"{check.why} {said.why}" if not said.passed else f"The file alone reads {check.value:g} ms. {said.why}"
    return replace(check, passed=said.passed, value=said.value, limit=said.limit, at_s=None, bar=None, why=why)


def _recorded_kick(song: Song, record: np.ndarray | None, windows: list[dict]):
    """Where the recording's own kick lies in the same stretches; None where it cannot be said (every move then counts)."""
    if record is None or not song.report.get("source_map"):
        return None
    try:
        witness = _module("drift_witness")
        beats = witness.every_beat(song.report["source_map"], song.bpm, song.beat0 / song.rate)
        return witness.record_places(witness.kick_attacks(record, song.rate), beats, song.bpm, windows)
    except Exception:  # noqa: BLE001 - the stricter reading stands
        return None


def _kick_under(song: Song, read: Check, windows: list[dict], recorded) -> tuple[Check, str]:
    """``drift_witness.of_kick``: drum stretches that pass can hold a kick that does not; the kick is read on its own."""
    try:
        said = _module("drift_witness").of_kick(windows, song.stems, song.rate, song.bpm, song.beat0 / song.rate, recorded)
    except Exception as exc:  # noqa: BLE001 - the stretches' own reading stands, and the why says the kick was not read
        return replace(read, why=f"{read.why} (the kick could not be read: {type(exc).__name__})"), "stretches"
    if said is None:
        return read, "stretches"
    if said.passed:
        return replace(read, why=f"{read.why} {said.why}"), "stretches"
    return replace(read, passed=False, value=said.value, limit=said.limit, at_s=None, bar=None, why=f"In the song's own kick: {said.why}"), "kick"


def _by_single_attacks(song: Song, read: Check, windows: list[dict], recorded) -> tuple[Check, str]:
    """``drift_witness``: where the drum stretches put the song over the limit or cannot read it, what its single attacks say."""
    try:
        witness = _module("drift_witness")
        second = witness.weigh(windows, read.limit, witness.parts(song.stems, song.rate), song.bpm, song.beat0 / song.rate, recorded)
    except Exception as exc:  # noqa: BLE001 - the stretches' own reading stands, and the why says the second one broke
        return replace(read, why=f"{read.why} (the single attacks could not be read: {type(exc).__name__})"), "stretches"
    if second is None:
        return read, "stretches"
    if second.passed is None:
        return replace(read, why=f"{read.why} And {second.why}"), "stretches"
    return replace(read, passed=second.passed, value=second.value, limit=second.limit or read.limit, judged=True, at_s=None, bar=None,
                   why=f"In the song's own parts: {second.why}"), second.source or "stretches"


def _notes_timing(song: Song, entry_bar: int, trace: list) -> dict | None:
    from .song_check import notes                             # deferred: only a song without readable drums needs it
    try:
        with _stage(trace, "notes_timing") as line:
            found = notes.read(song.stems, song.rate, np.array([song.grid.time_of(k) for k in range(entry_bar, song.bars + 1)]))
            line.update(decision=f"{found.worst_ms} ms at most" if found.judged else "not judged", reason=found.why or None)
            return found.as_dict()
    except Exception:  # recorded in the trace by _stage: the sheet then says that nothing timed the song
        return None


def _count_read(song: Song) -> Song:
    """``song`` with ``report["count_place"]``: where in the beat its bass and chords fall. Without the reading nothing is claimed."""
    try:
        found = _module("count_place").read(song.stems, song.rate, np.array([song.grid.time_of(k) for k in range(song.bars + 1)]), song.report.get("beat_one")).as_dict()
    except Exception as exc:  # noqa: BLE001 - one reading fewer, and the sheet says so
        found = {"state": "not known", "sixteenths": 0, "chooses": False, "why": f"it could not be read ({type(exc).__name__})", "parts": {}}
    return replace(song, report={**song.report, "count_place": found})


def _half_beat_read(song: Song, heard: Song) -> Song:
    """``song`` with ``report["half_beat_drums"]`` (``half_beat.by_drums``), read on ``heard``, the song as it is played,
    with the tracker's beats ``bar_mend.checked`` left in the report; those are taken off."""
    report = dict(song.report)
    tracked = report.pop("tracked_beats", None)
    try:
        found = _module("half_beat").by_drums(heard.stems, heard.rate, heard.beat0 / heard.rate, 60.0 / heard.bpm, heard.bars, tracked)
    except Exception as exc:  # noqa: BLE001 - one reading fewer, and it accuses nothing
        found = {"verdict": "not known", "bars": 0, "readings": {}, "why": f"it could not be read ({type(exc).__name__})"}
    return replace(song, report={**report, "half_beat_drums": found})


def _one_read(song: Song, witnesses: dict) -> Song:
    """``song`` with beat 1 read on its present count by every witness the grid stage had: the played parts and the
    tracker's downbeats, where the build has them."""
    stems = {**song.stems, **witnesses.get("stems", {})}
    one = _module("beat_one").read(stems, song.rate, song.beat0 / song.rate, 60.0 / song.bpm, song.bars,
                                   witnesses.get("downbeats"))
    said = {"shift_beats": one.shift, "margin": one.margin, "known": one.known, "first_choices": one.first_choices}
    return replace(song, report={**song.report, "beat_one": said})


def _counted_anew(song: Song, beats_later: float) -> Song:
    """``song`` with its count moved, and which beat is the 1 read again on the new count."""
    song = _module("song_repair").move_count(song, beats_later)
    beat0, beat = song.beat0 / song.rate, 60.0 / song.bpm
    one, side = (_module(m).read(song.stems, song.rate, beat0, beat, song.bars) for m in ("beat_one", "half_beat"))
    said = {"beat_one": {"shift_beats": one.shift, "margin": one.margin, "known": one.known, "first_choices": one.first_choices}, "half_beat": {"verdict": side.verdict, "leans": side.leans}}
    return _count_read(replace(song, report={**song.report, **said}))


def _offset_s(song: Song) -> float:
    """Seconds the drums sit after the grid lines (``grid_view``'s median, as the finished file's ``grid_offset``); 0 where
    it cannot be read."""
    try:
        read = _module("grid_view").measure(song.stems["drums"], bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                            drums=song.stems["drums"], rate=song.rate)["median_offset_ms"]
    except ValueError:
        return 0.0
    return 0.0 if read is None else float(read) / 1000.0


def _votes(choices: dict[str, int]) -> list[int]:
    """How many of the build's readers of beat 1 begin the bar on each beat; a kick against a clap speaks for both beats of
    its pair."""
    votes = [0] * BEATS
    for name, beat in choices.items():
        for k in ((beat, (beat + 2) % BEATS) if name == "kick_and_clap" else (beat,)):
            votes[k] += 1
    return votes


def _most_say(choices: dict[str, int]) -> int | None:
    """The beat most readers name, two at least and alone. None without one."""
    votes = _votes(choices)
    most = max(votes)
    return votes.index(most) if most >= 2 and votes.count(most) == 1 else None


def _halves(choices: dict[str, int]) -> tuple[int, int | None] | None:
    """``(beat, the beat most readers name or None)`` where the readers are split between ``beat`` and the one half a bar on:
    those two lead the others, and both are named. None otherwise."""
    votes = _votes(choices)
    top = sorted(range(BEATS), key=lambda k: -votes[k])[:2]
    most = _most_say(choices)
    beat = most if most is not None else min(top)
    other = (beat + 2) % BEATS
    split = votes[beat] >= 2 and votes[other] >= 2 and max(votes[(beat + 1) % BEATS], votes[(beat + 3) % BEATS]) < votes[other]
    return (beat, most) if split else None


def _bar_halves_read(song: Song) -> Song:
    """``song`` with ``report["bar_half"]``: the rarer events on the beats of its present count (``bar_half``). Recorded for
    every song, so that songs whose 1 is certain show what it would have said."""
    stems = {k: song.stems.get(k) for k in ("drums", "bass", "vocals", "other")}
    if any(v is None for v in stems.values()):
        return song
    try:
        found = {"counts": _module("bar_half").counts(stems, song.rate, song.beat0 / song.rate, 60.0 / song.bpm)}
    except Exception as exc:  # noqa: BLE001 - one witness fewer, and the record says so
        found = {"counts": {}, "why": f"it could not be read ({type(exc).__name__})"}
    return replace(song, report={**song.report, "bar_half": found})


def _settled(song: Song) -> Song:
    """A reading of beat 1 that is not sure, settled where the chords, block by block (``count_place.block_witness``),
    begin the bar on the beat most readers name. No limit of the reading itself is lowered."""
    song = _bar_halves_read(song)
    one = song.report.get("beat_one") or {}
    if one.get("known"):
        return song
    choices = one.get("first_choices") or {}
    most = _most_say(choices)
    witness = _module("count_place").block_witness(song.report.get("count_place") or {})
    if witness is None or witness[0] != most:
        witness = None
        if (halves := _halves(choices)) and (found := (song.report.get("bar_half") or {}).get("counts")):
            verdict, why = _module("bar_half").judge(found, halves[0])
            if verdict is not None and halves[1] in (None, verdict):       # never against the beat most readers name
                witness = (verdict, why)
    if witness is None:
        return song
    said = {**one, "shift_beats": witness[0], "known": True, "settled_by": witness[1]}
    return replace(song, report={**song.report, "beat_one": said})


def _open_after_move(one: dict) -> dict:
    """``one``, the reading after a move, kept open where a reader still begins the bar half a bar from our line: the move
    proves the pair of beats, not which of the two is the 1. A kick against a clap names both, so it does not count."""
    half = [k.replace("_", " ") for k, v in (one.get("first_choices") or {}).items() if v == BEATS // 2 and k != "kick_and_clap"]
    if not half:
        return one
    why = f"half a bar from our line by {', '.join(half)}: the 1 or the 3 of the bar is open"
    return {**{k: v for k, v in one.items() if k != "settled_by"}, "known": False, "open": why}


def _one_moved(song: Song, witnesses: dict) -> Song:
    """The count moved by whole beats onto the 1 the build's own reading hears elsewhere, where that reading leads by its
    limit and the chords do not turn against it; kept only if beat 1 then reads "on our bar line". ``report["one_move"]``
    says what was tried."""
    one = song.report.get("beat_one") or {}
    shift = one.get("shift_beats")
    if not shift or not one.get("known"):
        return song
    tried = {"beats": shift, "done": False}
    if against := _module("count_place").turns_against(song.report.get("count_place") or {}, shift):
        return replace(song, report={**song.report, "one_move": {**tried, "why": against}})
    moved = _counted_anew(song, shift if shift <= BEATS // 2 else shift - BEATS)
    late = _module("one_tempo").grid_offset(moved.stems["drums"], moved.rate, moved.bpm, moved.beat0)
    if late:
        moved = _counted_anew(moved, late * moved.bpm / 60.0)
    moved = _settled(_one_read(moved, witnesses))
    new = moved.report["beat_one"]
    if not new["known"] or new["shift_beats"]:
        why = "moved there, the new reading does not say on our bar line: the count stays"
        return replace(song, report={**song.report, "one_move": {**tried, "why": why, "after": new}})
    why = f"the 1 was heard {shift} beat(s) after our bar line: the count was moved onto it"
    return replace(moved, report={**moved.report, "beat_one": _open_after_move(new),
                                  "one_move": {**tried, "done": True, "why": why, "before": one},
                                  "reasons": [*moved.report.get("reasons", []), why]})


def one_unsettled(report: dict) -> str | None:
    """Why beat 1 is not settled, from the song's final readings, or None. Such a song is held."""
    one = report.get("beat_one") or {}
    if shift := one.get("shift_beats"):
        tried = (report.get("one_move") or {}).get("why")
        sure = "" if one.get("known") else " (its readers do not agree)"
        return f"beat 1 is not settled: the 1 is heard {shift} beat(s) after our bar line{sure}" + (f"; {tried}" if tried else "")
    place = report.get("count_place") or {}
    turn = place.get("sixteenths") or 0
    if place.get("state") == "off" and turn and turn % BEATS == 0:          # whole beats: the chords begin the bar elsewhere
        return f"beat 1 is not settled: {place.get('why')}"
    return None


def _count_chosen(song: Song, witnesses: dict | None = None) -> Song:
    """The first build's count, moved where the bass and the chords agree on another place in every block and beat 1 then carries the chords (``count_place``): by sixteenths, and then by
    whole beats where the chords turn on another beat. The DJ sees it and may undo it."""
    song = _count_read(song)
    moves, before = [], song.report["count_place"]
    while (found := song.report["count_place"])["chooses"] and len(moves) < 2:
        moved = _counted_anew(song, found["sixteenths"] / 4)
        after = moved.report["count_place"]
        if after["state"] != "on" and not after["chooses"] or after["sixteenths"] == -found["sixteenths"]:      # it did not bring them there: the count stays
            break
        moves.append(found)
        song = moved
    witnesses = {**(witnesses or {}), "downbeats": song.report.pop("tracked_downbeats", None)}
    if not moves:
        return _one_moved(_settled(song), witnesses)
    # a move by whole sixteenths leaves what the hits sit off a sixteenth: the lines are set on them again
    late = _offset_s(song)
    if late:       # moved once, by the reading the sheet makes, and kept only if that reading then stands nearer
        again = _counted_anew(song, late * song.bpm / 60.0)
        if abs(_offset_s(again)) < abs(late):
            song = again
    total, why = sum(f["sixteenths"] for f in moves), "; then ".join(f["why"] for f in moves)
    song = replace(song, report={**song.report, "count_chosen": {"sixteenths": total, "why": why, "before": {k: v["share"] for k, v in before["parts"].items()}},
                                 "reasons": [*song.report.get("reasons", []), f"the count was moved by {total:+d} sixteenths: {why}"]})
    if witnesses.get("stems") or witnesses["downbeats"] is not None:
        song = _one_read(song, witnesses)                  # the moves above read beat 1 without these witnesses
    return _one_moved(_settled(song), witnesses)


def sung_from(song: Song, groove: Groove, loop: Groove | None) -> tuple[bool, float | None]:
    """``(known, vocal_onset_bar)`` as ``groove_loop`` found it; None when the song is not sung.

    With matched lyrics it is the first real line, so a film scene or called-out words before it are not the singing. A
    line can also start late: the song sings on the entry bar without words the lyrics match ("oh", a repeated call, a
    line written to start a bar in). The song's own vocal stem then says so: a voice held from the entry to that line.
    Not after a scene, where what is heard before the line is the talk."""
    if song.report.get("first_real"):
        line = float(song.report["first_real"]["at"])
        intro = loop or groove
        pickup = (intro.report.get("entry") or {}).get("pickup_beats") or 0.0
        held = None if song.report.get("scene") else _module("groove_loop").held_voice(song, intro.entry_bar, line, pickup)
        return True, line if held is None else held
    try:
        entry = (loop or groove).report.get("entry") or _module("groove_loop").choose_entry(song, **_verse(song))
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


def unjudged(checks: list) -> list:
    """The checks that did not run and should have: no pass. Advisory ones (and "not applicable") are not among them."""
    return [c for c in checks if not c.judged and not c.advisory]


def order(attempt: dict) -> tuple:
    """Smaller is better: ``score``'s worst and number of failed checks, then how many were not judged, then how far."""
    worst, count, excess = attempt["score"]
    return worst, count, len(unjudged(attempt.get("checks") or [])), excess


def score(checks: list) -> tuple:
    """Smaller is better: the worst failed check, then how many failed, then how far past their limits (relative)."""
    failed = failures(checks)
    excess = sum(min(abs(c.value - c.limit) / max(abs(c.limit), 1.0), 10.0)
                 for c in failed if c.value is not None and c.limit is not None)
    return (max((severity(c.name) for c in failed), default=0), len(failed), round(float(excess), 3))


def ladder(song: Song, groove: Groove, loop: Groove | None, trace: list, seed: int, given: dict | None = None):
    """``(label, groove maker, shape)`` of the attempts after the first one fails, in the order they are tried. ``given``:
    ``{"entry_bar": n}`` where another entry was asked for: every loop built again stands in front of that one."""
    if song is not None and loop is not None and (opening := _module("song_repair").four_later(groove, song.bar)) is not None:      # the smallest change first
        yield ("opening_four_later", lambda: _with_beat(song, _cleaned(song, _window_groove(song, loop, opening), trace), trace, seed, swap=False), "auto")
    if loop is not None:
        own = _window_key(loop)
        others = [c for c in loop.report.get("candidates", []) if _window_key(c) != own]
        if others:
            yield (
                "next_window",
                lambda: _with_beat(
                    song, _cleaned(song, _window_groove(song, loop, others[0]), trace), trace, seed, swap=False
                ),
                "auto",
            )
    if loop is not None and loop.report.get("tier") == "o":
        sung = [i for i, v in enumerate(_vocal_residues(song, loop)) if v > VOCAL_LIMIT_DB]
        if sung:                              # a faint voice the loop stage took for an instrument: take it out too
            yield (
                "unvoiced",
                lambda: _with_beat(
                    song, _module("groove_loop").build(song, n_bars=loop.n_bars, unvoiced=sung, **_verse(song),
                                                       **_scene(song), **(given or {})), trace, seed, swap=False
                ),
                "auto",
            )
        if len(loop.report.get("segments") or []) > 1 and not loop.report.get("chosen"):   # a short opening repeated
            yield (
                "song_loop",
                lambda: _with_beat(
                    song, _cleaned(song, _module("groove_loop").build(
                        song, n_bars=loop.n_bars, own_opening=False, **_verse(song), **_scene(song), **(given or {})),
                        trace),
                    trace, seed, swap=False
                ),
                "auto",
            )
    elif loop is not None and loops_no_worse(loop.report.get("candidates", [])):
        def in_step():
            others = [_window_groove(song, loop, c) for c in loops_no_worse(loop.report["candidates"])]
            for bass in (False, True):        # a DJ counts the drums: first a loop whose drums alone show beat 1
                for again in others:
                    if _file_passes(song, again, bass=bass):
                        return _with_beat(song, _cleaned(song, again, trace), trace, seed, swap=False)
            raise ValueError("no loop at least as good is in step")

        yield ("in_step", in_step, "auto")
    if not groove.report.get("continuous"):
        yield ("straight", lambda: groove, "straight")
    if loop is not None and groove.source not in ("stems+beat", "beat") and not _laid_by_loop(groove):
        yield (
            "added_beat",
            lambda: _module("beat_layer").reinforce(_cleaned(song, loop, trace), song),
            "auto",
        )


def _finished(label: str, laid: Groove, amount: float, shape: str, song: Song, sounding: Song, groove: Groove, trace: list,
              seed: int, level_db: float, sung: tuple, bands: dict | None = None) -> dict:
    """The file with ``amount`` of the melody's thinning in its intro, and its checks."""
    rooms = _module("melody_room")
    with _stage(trace, f"melody_room:{label}") as line:
        laid, room = rooms.make_room(laid, sounding, amount=amount, **({"bands": bands} if bands else {}))
        line.update(decision="thinned" if room["cuts_db"] else "left", reason=str(room))
    with _stage(trace, f"groove_finish:{label}") as line:
        edit = _module("groove_finish").finish(laid, sounding, shape=shape, seed=seed, level_nudge_db=level_db)
        if song.report.get("tempo_after"):
            edit = replace(edit, grid=tempo_grid.of_file(song.grid, groove.entry_bar, edit.beat0 / edit.rate, edit.intro_bars))
        line.update(decision=edit.report.get("shape", shape), reason=edit.report.get("reason"))
    with _stage(trace, f"file_check:{label}") as line:
        checks = _module("file_check").check(
            edit.audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate, source=song.mix, source_at_s=edit.source_at_s,
            loudness_capped=edit.report.get("loudness", {}).get("capped", False),
            **({} if edit.one_tempo_until_s is None else {"one_tempo_until_s": edit.one_tempo_until_s}),
        )
        checks = [*soften(checks, song, groove), vocal_check(sounding, laid), *grid_checks(edit.audio, edit)[1]]
        checks = _decided(checks, edit.audio, edit, song, groove, laid)
        checks.append(instrumental_start(sung, edit, groove.entry_bar))
        checks.append(lyric_check(song, groove, edit))
        failed, open_ = failures(checks), unjudged(checks)
        line.update(
            decision=("pass" if not failed and not open_ else
                      f"{len(failed)} failed" + (f", {len(open_)} not judged" if open_ else "")),
            reason="; ".join(c.why for c in [*failed, *open_]) or None,
        )
    return {"laid": laid, "edit": edit, "checks": checks, "score": score(checks), "thinned": bool(room["cuts_db"]),
            "room": {**room, "amount": amount, **({"bands": bands} if bands else {})}}


def _attempt(label: str, make, shape: str, song: Song, trace: list, seed: int, debug: Path | None,
             level_db: float = 0.0, sung: tuple = (False, None), melody: dict | None = None) -> dict:
    """``melody``: ``{"amount", "bands"}`` asked for this song (``melody_room.make_room``), built as asked with no
    step back; None: the default of every song."""
    groove = make()
    laid, sounding = lay_beat(song, groove, trace)
    if getattr(groove, "report", {}).get("clear_kick"):
        laid, sounding = _with_clear_kick(song, groove, laid, sounding, trace)
    try:
        kick = kick_reading(song, groove, laid, sounding)
    except Exception:  # noqa: BLE001 - no reading: the deciding step then knows nothing of the kick
        kick = None

    def finished(amount: float, bands: dict | None = None) -> dict:
        return _finished(label, laid, amount, shape, song, sounding, groove, trace, seed, level_db, sung,
                         **({"bands": bands} if bands else {}))

    out = finished(**melody) if melody else finished(_module("melody_room").AMOUNT)
    if melody is None and out["thinned"] and ROOM_COSTS & {c.name for c in failures(out["checks"])}:
        for amount in LESS_ROOM:                             # a quiet intro cannot spare as much of its melody
            less = finished(amount)
            if order(less) < order(out):
                out = less
            if not failures(out["checks"]):
                break
    if debug is not None:
        audio_io.save_wav(debug / f"02_groove_{label}.wav", out["laid"].audio, song.rate)
        audio_io.save_wav(debug / f"03_edit_{label}.wav", out["edit"].audio, out["edit"].rate)
    del out["thinned"]
    return {"label": label, "groove": groove, "shape": shape, "level_db": level_db, "sung": sung, "melody": melody,
            "kick": kick, **out}


def voice_left_over(attempt: dict) -> bool:
    """Whether the intro still holds a voice that can be heard: the one alarm that lets it be made of the splitter's played
    cuts (``Song.played``) and not of the stems. An intro without that fault stays as it is, byte for byte."""
    return any(c.name == "intro_vocal" for c in failures(attempt["checks"]))


def best_edit(
    song: Song,
    trace: list,
    *,
    n_bars: int = N_BARS,
    seed: int = 0,
    debug: Path | None = None,
    intro: dict | None = None,
) -> tuple[dict, list, Groove | None]:
    """``(best attempt, all attempts, loop)``: the first that passes every check, else the least bad one."""
    groove, loop = first_groove(song, n_bars, trace, seed, intro)
    sung = sung_from(song, groove, loop)
    tried: list[dict] = []
    # an intro built from verse 1 on has no lead-in from the bar before the entry: that bar belongs to the scene
    after_scene = song.report.get("opening_from") is not None and song.report["opening_from"] == song.report["verse_bar"]
    steps = [("first", lambda: groove, "straight" if after_scene and not groove.report.get("continuous") else "auto")]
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
            # an intro on other chords (no value: ``intro_decide``) is the DJ's to judge, no reason to swap a loop
            failed = {c.name for c in failures(tried[-1]["checks"])
                      if not (c.name == "intro_phrase" and c.value is None)} if tried else None
            given = {"entry_bar": intro["entry_bar"]} if intro and "entry_bar" in intro else {}
            steps += [rung for rung in ladder(song, groove, loop, trace, seed, given)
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
    return min(tried, key=order), tried, loop                        # ties: the earlier rung


def summarise(attempt: dict) -> dict:
    return {"label": attempt["label"], "score": list(attempt["score"]),
            "failed": [c.name for c in failures(attempt["checks"])]}


def _kept_voice_frames(song: Song, groove: Groove, edit: Edit) -> int:
    """How much before the entry is verse 1's own pick-up, which is sung there and stays (DJAI-481, 489)."""
    beats = min(float(groove.report.get("pickup_beats") or 0.0), getattr(_module("groove_finish"), "PICKUP_MAX_BEATS", 2.0))
    pad = getattr(_module("groove_loop"), "PICKUP_PAD_BEATS", 0.0)
    laid = int(round((beats + pad) * edit.rate * 60.0 / edit.bpm)) if beats > 0 else 0
    kept = max(laid, _pickup_frames(song, groove))
    if kept and groove.report.get("continuous"):
        kept += _sung_on(song, song.at(groove.entry_bar) - kept, song.at(groove.entry_bar))
    return min(kept, edit.entry - edit.beat0)


def _sung_on(song: Song, start: int, entry: int) -> int:
    """How many frames before ``start`` the pick-up ``[start, entry)`` is already being sung, without a break: it is placed
    by beats and can begin up to one beat before the beat that was counted. A voice with a pause after it is not of it."""
    step, stop = int(0.02 * song.rate), max(start - int(song.bar / BEATS), 0)
    voice = song.stems["vocals"]
    least = float(np.mean(np.square(voice[max(start, 0):entry], dtype=np.float64))) * 10 ** (-PICKUP_BREAK_DB / 10)
    a = start
    while a - step >= stop and least > 0 and float(np.mean(np.square(voice[a - step:a], dtype=np.float64))) > least:
        a -= step
    return start - a


def vocal_track(song: Song, groove: Groove, edit: Edit, trim_db: float) -> np.ndarray:
    """The song's vocal stem laid out as the finished file is, frame for frame and at the file's gains: the reference
    with which code measures how much of it the file really holds (``ear_audit``). A made beat has none. Verse 1's own
    pick-up before the entry is left out of the reference: it is meant to be there. ``trim_db``: the export's gain."""
    level = edit.report.get("level", {})
    rest_db = level.get("file_gain_db", 0.0) + trim_db
    intro_db = rest_db + level.get("intro_gain_db", 0.0) + edit.report.get("level_nudge_db", 0.0)
    out = np.zeros((len(edit.audio), 2), np.float32)
    after = song.stems["vocals"][song.at(groove.entry_bar):][:len(out) - edit.entry]
    gain = groove.report.get("stem_gain", 1.0)
    out[edit.entry:edit.entry + len(after)] = after * np.float32(gain * 10 ** (rest_db / 20))
    if groove.window_bar is not None and groove.report.get("segments"):
        loop = _module("groove_loop").render_like(song.stems["vocals"], song, groove)
        if "rest" not in groove.layers:                 # built without the voice: no voice to cut at the switch
            loop[-int(VOCAL_CUT_S * edit.rate):] = 0.0
        loop = loop * np.float32(gain * 10 ** (intro_db / 20))
        out[edit.beat0:edit.entry] = loop[:edit.entry - edit.beat0]
        # the lead-in as ``groove_finish.preroll`` takes it: what precedes the window, or else the loop's own end
        start, lead = song.at(groove.window_bar), edit.beat0
        before = song.stems["vocals"][start - lead:start] * np.float32(gain * 10 ** (intro_db / 20))
        if start < int(0.2 * edit.rate):
            before = loop[int(round(song.bar)) - lead:int(round(song.bar))]
        fade = np.linspace(0.0, 1.0, lead, endpoint=False, dtype=np.float32)[:, None]
        out[:lead] = before * fade if groove.source == "mix" else 0.0
        # finishing bends the lead-in's last milliseconds to meet beat 1, so that it cannot click: the same here
        meet = int(getattr(_module("groove_finish"), "PREROLL_MEET_S", 0.0) * edit.rate)
        if meet and lead >= meet and groove.source == "mix":
            bend = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, meet, dtype=np.float32)))[:, None]
            out[lead - meet:lead] += (out[lead] - out[lead - 1]) * bend
    # where finishing laid the song's own last beats over the loop, the song's voice of those beats is the reference
    over = int(round(edit.report.get("added", {}).get("lead_beats", 0) * 60.0 / edit.bpm * edit.rate))
    over = min(over, edit.entry - edit.beat0, song.at(groove.entry_bar))
    if over > 0:
        before_entry = song.stems["vocals"][song.at(groove.entry_bar) - over:song.at(groove.entry_bar)]
        out[edit.entry - over:edit.entry] = before_entry * np.float32(gain * 10 ** (intro_db / 20))
    if (pickup := _kept_voice_frames(song, groove, edit)) > 0:
        out[edit.entry - pickup:edit.entry] = 0.0
    return out


def listen_once(path: str, edit: Edit, ear_dir: Path, vocals: np.ndarray | None = None, blocked: str | None = None) -> dict:
    """``ear_audit.verify`` on the MP3, asked once: a listen is paid for. The listener promises never to raise, so an
    exception from it, or its own "the audit itself failed", is a programming error, reported in ``internal_error``.
    ``blocked``: why this audio may not be sent (``owner_gate``); what code measures is still measured."""
    try:
        ear, door = _module("ear_audit"), _module("intro_ear")
        ask = None
        if not blocked:
            try:
                ask = door.current().limited()
            except door.ear_audit.EarUnavailable as exc:
                blocked = str(exc)
        if blocked:
            def refuse(*_args, **_kwargs):
                raise ear.EarUnavailable(blocked)
        result = ear.verify(path, bpm=edit.bpm, intro_bars=edit.intro_bars, out_dir=ear_dir, vocals=vocals,
                            model=door.MODEL, ask=ask or refuse)
        if blocked:
            result = {**result, "switched_off": True}
        elif result.get("cost_usd") is None:                  # ``ear_audit`` has no price for the listener's model
            result = {**result, "cost_usd": ask.cost_usd}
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
    """The findings worth rebuilding for: heard_faults only, and of those the ones ``ear_audit.is_fault`` counts."""
    if ear.get("status") != "heard_faults":
        return []
    return [f for f in ear.get("findings", []) if _module("ear_audit").is_fault(f)]


def describe(finding: dict) -> str:
    words = next((finding[k] for k in ("what", "why", "type") if finding.get(k)), "a fault")
    at = finding.get("at_s")
    source = "measured, not heard" if finding.get("status") == "measured only" else "heard"
    return f"{source}: {words}" + (f" at {at:.2f} s" if isinstance(at, (int, float)) else "")


class Rebuilder:
    """Turns an ear finding's ``action`` into the next attempt; remembers what was already tried."""

    def __init__(self, song: Song, loop: Groove | None, tried: list, trace: list, seed: int, debug: Path | None):
        self.song, self.loop, self.trace, self.seed, self.debug = song, loop, trace, seed, debug
        self.windows = {_window_key(t["groove"]) for t in tried}
        self.runner_up: dict | None = None          # the second-best attempt of whoever chose; the reviewer compares with it
        self.budget = _module("song_budget").SongBudget()      # the song's listening requests, DJ and reviewer together

    def _window(self, ranked: list[dict]):
        """A groove maker for the first of ``ranked`` not built yet, or None."""
        for c in ranked:
            key = _window_key(c)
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

    def can(self, current: dict) -> list[str]:
        """The actions ``plan`` can do on ``current`` now. Asking uses no window up."""
        used, found = set(self.windows), []
        for action in _module("decide").DOES:
            if self.plan(action, current) is not None:
                found.append(action)
            self.windows = set(used)
        return found

    def plan(self, action: str, current: dict):
        """``(groove maker, shape, level_db)`` for ``action`` on ``current``, or None when there is nothing to try. A
        fourth item is the melody's thinning asked for this song, kept by the actions that keep the passage."""
        groove, shape, level = current["groove"], current["shape"], current["level_db"]
        same = lambda: groove
        melody = current.get("melody")
        kept = (melody,) if melody else ()
        if action in ("thin_melody_more", "thin_melody_less"):
            asked = self.melody_step(current, MELODY_STEP if action == "thin_melody_more" else -MELODY_STEP)
            return None if asked is None else (same, shape, level, asked)
        ranked = self.loop.report.get("candidates", []) if self.loop is not None else []
        if action in ("try_next_window", "retime"):
            make = self._window(ranked)
            return None if make is None else (make, shape, level)
        if action == "clean_vocal":
            here = [{"window_bar": groove.window_bar, "window_bars": groove.window_bars, "source": "stems"}]
            if groove.report.get("segments"):
                parts = [[w, k, "stems" if src == "mix" else src] for w, k, src in groove.report["segments"]]
                here = [{**here[0], "segments": parts}]
            quietest = sorted(ranked, key=lambda c: c.get("vocal_max_db", 0.0))
            make = self._window((here if groove.source == "mix" else []) + quietest)
            return None if make is None else (make, shape, level)
        if action == "straight_shape":
            done = current["edit"].report.get("shape") in ("straight", "continuous")
            return None if done else (same, "straight", level, *kept)
        if action == "add_beat":
            more = None if groove.source == "beat" or _laid_by_loop(groove) else self._add_beat(groove)
            return None if more is None else (lambda: more, shape, level, *kept)
        if action == "clear_kick":
            if groove.report.get("clear_kick") or not _weak_parts(current.get("kick")):
                return None
            clearer = replace(groove, report={**groove.report, "clear_kick": True})
            return lambda: clearer, shape, level, *kept
        if action in ("level_up", "level_down"):
            return (same, shape, level + (LEVEL_STEP_DB if action == "level_up" else -LEVEL_STEP_DB), *kept)
        if action == "longer_loop":
            make = self._window(_module("song_repair").longer_loops(ranked, groove))
            return None if make is None else (make, shape, level)
        if action == "opening_four_later":
            opening = _module("song_repair").four_later(groove, self.song.bar) if self.loop is not None else None
            make = None if opening is None else self._window([opening])
            return None if make is None else (make, shape, level)
        if action in ("ring_over", "declick", "even_bars"):
            fix = _module("song_repair")
            mended = (fix.ring_over(self.song, groove) if action == "ring_over" else fix.declick(groove, self.song.rate) if action == "declick"
                      else fix.even_bars(groove, self.song.rate, self.song.bar))
            return None if mended is None else (lambda: mended, shape, level, *kept)
        return None

    def repairs(self, current: dict) -> list[str]:
        """Which of ``song_repair``'s ways to change the intro lead somewhere on ``current``. Asking uses no window up."""
        used, found = set(self.windows), []
        for action in ("longer_loop", "opening_four_later", "ring_over", "declick", "even_bars"):
            if self.plan(action, current) is not None:
                found.append(action)
            self.windows = set(used)
        return found

    def melody_step(self, current: dict, step: float) -> dict | None:
        """The thinning one ``step`` from the version at hand, or None at either end."""
        room = current.get("room")
        if room is None or (step > 0 and not room["more"]) or (step < 0 and not room["cuts_db"]):
            return None
        top = _module("melody_room").MAX_AMOUNT
        amount = round(min(max(room["amount"] + step, 0.0), top), 2)
        bands = (current.get("melody") or {}).get("bands")
        return None if amount == room["amount"] else {"amount": amount, **({"bands": bands} if bands else {})}

    def next(self, ear: dict, current: dict, round_no: int):
        """``(action, attempt)`` for the first finding that leads somewhere, else None."""
        for finding in faults(ear):
            action = finding.get("action", "none")
            planned = self.plan(action, current)
            if planned is None:
                self.trace.append({"stage": "ear_action", "seconds": 0.0, "decision": f"{action}: not applied",
                                   "reason": describe(finding)})
                continue
            attempt = self.build(f"listen{round_no}_{action}", planned, current)
            if attempt is not None:
                return action, attempt
        return None

    def build(self, label: str, planned: tuple, current: dict) -> dict | None:
        """The attempt ``plan`` described, or None when it cannot be built (the trace says why)."""
        make, shape, level, *melody = planned
        try:
            return _attempt(label, make, shape, self.song, self.trace, self.seed, self.debug, level, sung=current["sung"],
                            **({"melody": melody[0]} if melody else {}))
        except Exception as exc:
            self.trace.append({"stage": f"attempt:{label}", "seconds": 0.0, "decision": "skipped",
                               "reason": f"{type(exc).__name__}: {exc}"})
            return None


def _ear_span(edit) -> tuple[float, float, float]:
    """Where an edit's intro starts, where its song starts, and where what the ear is sent ends, in seconds."""
    start, bar = edit.beat0 / edit.rate, BEATS * 60.0 / edit.bpm
    switch = edit.entry / edit.rate                     # where the song is, also when a beat is missing before it
    return start, switch, switch + _module("decide").SONG_BARS * bar


def _ear_clip(attempt: dict, gain_db: float = 0.0) -> bytes:
    """An attempt's intro and first bars of the song, as the ear is sent them."""
    ear, edit = _module("ear_audit"), attempt["edit"]
    start, _, end = _ear_span(edit)
    return ear.wav_bytes(edit.audio.mean(axis=1) * np.float32(10 ** (gain_db / 20)), edit.rate, start, end)


def _matched_gains(*attempts: dict) -> list[float]:
    """dB for each clip so that the song part, which they share, is equally loud: the louder ones come down. A judge tends to
    prefer the louder clip, and level is for the checks to decide (DJAI-499)."""
    levels = []
    for attempt in attempts:
        edit = attempt["edit"]
        _, switch, end = _ear_span(edit)
        song = edit.audio[int(switch * edit.rate):int(end * edit.rate)].mean(axis=1)
        levels.append(_module("loudness")._lufs(song, edit.rate))
    if any(v is None for v in levels):                                # silence has no level to match
        return [0.0 for _ in levels]
    return [min(levels) - v for v in levels]


_SPENDING: ContextVar[tuple] = ContextVar("spending", default=(None, 0))     # (the song's budget, what is kept back)


@contextmanager
def spending(budget, reserve: int = 0):
    """Every ``_ask_ear`` inside counts against ``budget``, leaving ``reserve`` requests for the reviewer."""
    token = _SPENDING.set((budget, reserve))
    try:
        yield
    finally:
        _SPENDING.reset(token)


def _ask_ear(wav, prompt: str, read, *, budget=None, reserve: int = 0, tries: int | None = None) -> tuple[dict, dict]:
    """One question with audio, to the listener through ``intro_ear``, within the song's ``budget``: ``(answer, calls and
    cost)``. Raises ``decide.NotHeard``."""
    judge, ear, door = _module("decide"), _module("ear_audit"), _module("intro_ear")
    if budget is None:
        budget, reserve = _SPENDING.get()

    def send(allowed: int) -> tuple[dict, dict]:
        return door.current().ask(door.MODEL, wav, prompt, tries=allowed, read=read)

    try:
        answer, usage = (send(tries or ear.MAX_CALLS) if budget is None
                         else budget.ask("dj", door.MODEL, send, reserve=reserve, tries=tries))
    except ear.EarUnavailable as exc:
        raise judge.NotHeard(str(exc)) from exc
    return answer, {"calls": usage["attempts"], "cost_usd": usage.get("cost_usd")}


def hear_edit(attempt: dict) -> "Opinion":  # noqa: F821  (``decide`` is imported when first used)
    """What the ear says of an attempt's intro and first bars of the song. Raises ``decide.NotHeard``."""
    judge, edit = _module("decide"), attempt["edit"]
    asked = judge.question(edit.bpm, edit.intro_bars)
    return judge.opinion(*_ask_ear(_ear_clip(attempt), asked, judge.read_answer))


def rank_actions(question: str) -> tuple[dict, dict]:
    """A question of the deciding step in words alone (which entries fit; the plan; how to rank the actions): the DJ
    agent answers it in a file (``written``; it raises ``Waiting`` or ``Refused``)."""
    judge, ear = _module("decide"), _module("ear_audit")
    try:
        door = _module("intro_ear").current()
    except ear.EarUnavailable as exc:
        raise judge.NotHeard(str(exc)) from exc
    answer = door.words(question, lambda found: judge.check_words(question, found))
    return answer, {"calls": 0, "cost_usd": 0.0}


def compare_edits(one: dict, two: dict) -> "Choice":  # noqa: F821
    """Which of two versions of the song the ear would rather play, ``one`` sent first, both at one loudness; one try."""
    judge, edit = _module("decide"), one["edit"]
    clips = [_ear_clip(a, g) for a, g in zip((one, two), _matched_gains(one, two))]
    return judge.choice(*_ask_ear(clips, judge.compare_question(edit.bpm, edit.intro_bars), judge.read_choice, tries=1))


def choose_by_ear(best: dict, rebuild: Rebuilder, rep: dict, *, owner_heard: bool = False,
                  hear_rebuilds: bool = False, reserve: int = 0) -> dict:
    """``decide.decide`` over this song's attempts; the decision goes to the trace and to ``rep["decision"]``. ``best`` is
    the build the owner may have heard; audio goes out as ``owner_gate`` allows."""
    count = 0

    def make(action: str, current: dict) -> dict | None:
        nonlocal count
        planned = rebuild.plan(action, current)
        if planned is None:
            return None
        count += 1
        attempt = rebuild.build(f"decide{count}_{action}", planned, current)
        if attempt is not None:
            made.append(attempt)
        return attempt

    judge, made = _module("decide"), []

    def allowed(new_audio: bool) -> None:
        if blocked := owner_gate.refusal(owner_heard, new_audio=new_audio, hear_rebuilds=hear_rebuilds):
            raise judge.NotHeard(blocked)

    def hear(version: dict):
        allowed(version["edit"] is not best["edit"])
        return hear_edit(version)

    def compare(one: dict, two: dict):
        allowed(True)                       # one of the two is another version than the one built
        return compare_edits(one, two)

    genre = str(rebuild.song.report.get("genre", "")).strip().lower()     # the file's tag, when the pool knows that word
    styles = [genre] if genre in _module("knowledge").STYLES else []
    facts = song_facts(rebuild.song, best, styles)
    with _stage(rep["trace"], "decide") as line, spending(rebuild.budget, reserve):
        chosen, rep["decision"] = judge.decide(best, hear, make, offered=rebuild.can,
                                               rank=rank_actions,
                                               compare=compare, styles=styles, facts=facts)
        line.update(decision=rep["decision"]["outcome"], reason=rep["decision"]["reason"])
    others = [a for a in (best, *reversed(made)) if a["edit"] is not chosen["edit"]]      # the one built first leads
    rebuild.runner_up = others[0] if others else None
    return chosen


WAITING = "not heard: waiting for the owner"      # as ``owner_gate.WAITING``
COVERED = "the DJ and the reviewer heard the song: not asked again"


def deliverable(status: str, reason: str | None, unmet: list[str]) -> tuple[str, str | None]:
    """``(deliver, why)``: "hold" without a file or when the delivered version, the best there is, did not meet a hard
    file check (``unmet``: failed, not judged or over the peak limit); "ok_with_note" when the checks are met but the report
    has something to say (``reason``); else "ok"."""
    if status == "refused":
        return "hold", reason
    if unmet:
        return "hold", "no version passed the file checks: " + "; ".join(unmet)
    return ("ok_with_note", reason) if reason else ("ok", None)


def rank(heard: dict) -> tuple:
    """Smaller is better: measured severity and count first, then the ear's verdict."""
    worst, count, excess = heard["attempt"]["score"]
    ear = heard["ear"]
    return (worst, count, len(unjudged(heard.get("final") or [])), EAR_RANK.get(ear.get("status"), 2), len(faults(ear)), excess)


def listen_and_fix(best: dict, rebuild: Rebuilder, song_path: Path, work: Path, rep: dict, *, number: int | None,
                   suffix: bool, listen: bool, built: Edit | None = None, owner_heard: bool = False,
                   hear_rebuilds: bool = False, covered: str = "") -> tuple[dict, list]:
    """Export and hear ``best``, rebuild on confirmed faults, and return ``(the attempt to deliver, all heard)``. ``built``:
    the edit the build first made (``best``'s when not given), which the owner may have heard; anything else is new audio,
    and without ``hear_rebuilds`` nothing is rebuilt (``owner_gate``)."""
    built = best["edit"] if built is None else built
    heard: list[dict] = []
    attempt, action = best, None
    for round_no in range(1, MAX_RELISTENS + 2):
        folder = work / f"{round_no}_{attempt['label']}"
        with _stage(rep["trace"], f"groove_export:{attempt['label']}") as line:
            out = _module("groove_export").export(attempt["edit"], song_path, folder, number=number, suffix=suffix,
                                                   song_audio=rebuild.song.mix)
            line.update(decision=out["name"], reason=f"true peak {out['true_peak_dbtp']} dBTP, trim {out['trim_db']} dB")
        with _stage(rep["trace"], f"ear:{attempt['label']}") as line:
            blocked = covered or owner_gate.refusal(owner_heard, new_audio=attempt["edit"] is not built,
                                                    hear_rebuilds=hear_rebuilds)
            ear = (listen_once(out["path"], attempt["edit"], folder / "ear",
                               vocal_track(rebuild.song, attempt["groove"], attempt["edit"], out["trim_db"]), blocked) if listen
                   else {"status": "not_heard", "reason": "listening was switched off", "findings": [],
                         "switched_off": True})
            line.update(decision="internal_error" if ear.get("internal_error") else ear["status"],
                        reason="; ".join(describe(f) for f in faults(ear)) or ear.get("reason"))
        ours = ("intro_vocal", "instrumental_start", "lyric_before_entry")
        own = [c for c in attempt["checks"] if c.name in ours]                               # not the file's
        final = soften(out.pop("checks") or [], rebuild.song, attempt["groove"])
        final = [*final, *own]
        with _stage(rep["trace"], f"grid_view:{attempt['label']}") as line:
            measured, grid = grid_checks(out["path"], attempt["edit"])
            line.update(decision=f"{len(failures(grid))} failed, {sum(not c.judged for c in grid)} not judged",
                        reason="; ".join(c.why for c in grid if not c.judged or not c.passed) or None)
        final = _decided([*final, *grid], out["path"], attempt["edit"], rebuild.song, attempt["groove"], attempt.get("laid"))
        # what is delivered is judged on the MP3, not on the array before it
        attempt = {**attempt, "score": score(final)}
        heard.append({"attempt": attempt, "action": action, "out": out, "final": final, "ear": ear, "grid": measured})
        if ear["status"] != "heard_faults" or round_no > MAX_RELISTENS or not hear_rebuilds:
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


@map_retry.on_grid_faults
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
    sections: bool = True,
    decide: bool = False,
    deck: bool = False,
    review: bool | dict = False,
    owner_heard: bool = False,
    hear_rebuilds: bool = False,
    intro: dict | None = None,
    intro_list: int = 0,
    mend: bool = True,
    song_cap_usd: float = 0.0,
    run_cap_usd: float = 0.0,
    keep: bool = True,
    rebuild: bool = False,
    replay: dict | None = None,
    remade: str | Path | None = None,
    four_parts: bool = False,
    new_phase: int | None = None,
    grid_map: list | Callable | None = None,
) -> dict:
    """``song_path`` + stems -> ``NN - Artist - Title.mp3`` and ``<stem>_qa.json`` in ``out_dir``. ``beats``:
    ``(beats_s, downbeats_s)`` to skip the tracker. ``debug``: each stage's audio as WAV in ``<stem>_debug/``.
    ``sections``: run ``song_map`` (it transcribes the vocal stem and sends title, artist and length to LRCLIB).
    ``decide``: let the ear choose between versions first (``decide.py``; off: not yet measured on whole builds). The report
    then also says ``deliver``: "ok", "ok_with_note" or "hold", with ``deliver_reason`` (``deliverable``).
    ``owner_heard``, ``hear_rebuilds``: what may be sent to a listening model (``owner_gate``, DJAI-476). Without them no
    audio leaves and the ear says "not heard: waiting for the owner".
    ``review``: a second role hears the version and may ask for another (``reviewer.py``; off: nothing of it is
    measured). A dict is handed to ``reviewer.review_intro`` (``references``). Its account is ``rep["review"]``.
    ``four_parts``: the caller has only drums, bass, vocals and other: without this a folder lacking the splitter's
    instrumental and beat_bass is refused, as is a file of another length than the song.
    ``new_phase``: the DJ's order to lay the song again from this bar, on its own beat one (``new_phase``).
    ``deck``: also save the song as a deck for the mixer (``groove_deck.save``) in ``<stem>_deck/``, named in ``rep["deck"]``.
    ``listen``: have ``ear_audit`` hear the MP3 (it has its own switch for whether anything may be sent).
    ``status``: ``ok`` (every check passed on the MP3 and the ear heard no fault), ``ok_with_issues`` (file written,
    ``reason`` says what failed), ``needs_words`` (file written, but the song is sung and its words could not be read;
    ``deliver`` is "hold") or ``refused`` (no file; ``reason`` says at which stage).
    ``intro_list``: only list up to that many different intros (``rep["intros"]``, ``status`` "listed"; no audio is made).
    ``intro``: build the ``choice`` of one of them (``first_groove``); None builds as ever (DJAI-533).
    ``song_cap_usd``, ``run_cap_usd``: the money stop (``song_budget.Ledger``); without both no audio is sent. A question in
    words stops the build with ``written.Waiting`` until the DJ has answered it. With ``listen``, ``decide`` and ``review``
    off no model is asked anything; the song can be heard later (``hear_song``) from what ``keep`` saved in ``<stem>_work``
    (the song at its tempo with its stems: hundreds of MB; off where nobody will hear it from this folder).
    A song the DJ agent has decided (DJAI-655, ``hear_song``) is not built again: its report is returned as it is,
    unless ``rebuild``. ``replay``: build again what was kept (``intro_state``): ``{"beats", "actions", "history"}``,
    the tracked beats and the versions the DJ asked for, in turn.
    ``remade``: a folder (``remade.py``) the song at its tempo is kept in: read when it is there, else made and saved, so that a repair
    starts from the same samples as the build it repairs.
    ``mend``: check every bar of the remade song against what is played and put the ones off back (``bar_mend``,
    DJAI-538). On for every new build; False builds as before. An approved intro's file is kept, never built again."""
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
    if not rebuild and (kept := _decided_report(song_path, out_dir)) is not None:
        kept["warnings"].append("already decided: not built again (ask for a rebuild to build it anew)")
        return kept
    try:
        if replay is None:
            _module("intro_state").drop(out_dir / f"{song_path.stem}_work")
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
            sections,
            decide,
            deck,
            {"owner_heard": owner_heard, "hear_rebuilds": hear_rebuilds},
            review,
            {"song_cap_usd": song_cap_usd, "run_cap_usd": run_cap_usd},
            keep,
            **({"replay": replay} if replay is not None else {}),
            **({"intro": intro, "intro_list": intro_list} if intro is not None or intro_list else {}),
            **({} if mend else {"mend": False}),
            **({} if remade is None else {"remade": Path(remade)}),
            **({"four_parts": True} if four_parts else {}),
            **({"grid_map": grid_map} if grid_map is not None else {}),
            **({"new_phase": new_phase} if new_phase is not None else {}),
        )
    except (
        Exception
    ) as exc:  # never a crash, never a silent drop: a refusal that says where it failed
        _refuse(rep, exc)
    return _write_report(rep, out_dir, song_path, decide or review, started)


def _decided_report(song_path: Path, out_dir: Path) -> dict | None:
    """The report of a song already decided in ``out_dir``, or None."""
    work = out_dir / f"{song_path.stem}_work"
    state = _module("intro_state")
    if not (work / state.DECIDED).exists():
        return None
    decision = state.decided(work, _module("intro_ear").song_key(song_path))
    if decision is None:
        return None
    try:
        return json.loads((out_dir / f"{song_path.stem}_qa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"song": song_path.name, "status": "refused", "warnings": [], "trace": [], "deliver": "hold",
                "reason": f"already {decision}, and its report is missing: ask for a rebuild",
                "deliver_reason": "no report"}


def _refuse(rep: dict, exc: Exception) -> None:
    failed = next((t["stage"] for t in reversed(rep["trace"]) if t["decision"] == "failed"), "build")
    rep.update(status="refused", reason=f"error in {failed}: {type(exc).__name__}: {exc}")


def _write_report(rep: dict, out_dir: Path, song_path: Path, verdict: bool, started: float) -> dict:
    if verdict and "deliver" not in rep:                              # refused: the build did not get to its verdict
        rep["deliver"], rep["deliver_reason"] = deliverable("refused", rep["reason"], [])
    rep["seconds"] = round(time.perf_counter() - started, 2)
    (out_dir / f"{song_path.stem}_qa.json").write_text(
        json.dumps(rep, indent=1, ensure_ascii=False, default=_plain), encoding="utf-8"
    )
    return rep


def hear_song(song_path: str | Path, out_dir: str | Path, *, decide: bool = False, review: bool | dict = False,
              owner_heard: bool = False, hear_rebuilds: bool = False, song_cap_usd: float = 0.0,
              run_cap_usd: float = 0.0, deck: bool = False, dj_approves: bool = False,
              stems_dir: str | Path | None = None, by_sheet: bool = False) -> dict:
    """Hear a song ``build_song`` built earlier in ``out_dir``. The switches are those of ``build_song``; the report
    replaces the build's. Raises ``written.Waiting`` or ``written.Refused`` for a question in words; run it again once
    answered (what was heard is kept and not paid for twice).

    ``dj_approves`` (DJAI-655, these intros only): the owner does not hear them; the DJ agent decides from what was kept
    of the build (``intro_listen``), and the stems are read only to build a version it asks for. Without it the owner's
    gate stands as ever and the song is first built again from its stems, the same way (one build's time each run).

    A decided song is not heard again; only whether its approval counts is brought up to date. A build that kept nothing
    is heard from its MP3 and ``_qa.json`` (``intro_listen.adopt``); ``stems_dir``: its stems, to build another version
    from (also where kept stems have moved). What is missing is said in the report returned, never raised.
    ``by_sheet`` (with ``dj_approves``): nobody listens, the DJ agent decides from measurements and nothing is sent."""
    song_path, out_dir = Path(song_path), Path(out_dir)
    if (kept := _decided_report(song_path, out_dir)) is not None:
        if "verdict" in kept:
            _module("intro_approve").apply_trap(kept, out_dir, True)
            (out_dir / f"{song_path.stem}_qa.json").write_text(
                json.dumps(kept, indent=1, ensure_ascii=False, default=_plain), encoding="utf-8")
        return kept
    stems_dir = None if stems_dir is None else Path(stems_dir)
    state, heard = _module("intro_state"), _module("intro_listen")
    work = out_dir / f"{song_path.stem}_work"
    try:
        if not (work / state.NOTE).exists():
            heard.adopt(song_path, out_dir, stems_dir)
        meta = state.load(work)
    except heard.Missing as exc:
        return _not_heard(song_path, str(exc))
    if stems_dir is not None and find_stems(stems_dir) is not None:
        meta["stems"] = str(stems_dir.resolve())
    usable = meta["stems"] is not None and find_stems(Path(meta["stems"])) is not None

    def again(meta: dict, actions: list, history: list, **how) -> dict:
        return build_song(meta["source"], meta["stems"], out_dir, **meta["request"],
                          replay={"beats": meta["beats"], "actions": actions, "history": history}, rebuild=True, **how)

    caps = {"song_cap_usd": song_cap_usd, "run_cap_usd": run_cap_usd}
    if not (dj_approves or by_sheet):
        if not usable:
            return _not_heard(song_path, "its stems are needed to hear it this way (--stems, or --dj-approves)")
        return again(meta, meta["actions"], meta["history"], listen=True, decide=decide, review=review, deck=deck,
                     owner_heard=owner_heard, hear_rebuilds=hear_rebuilds, **caps)

    def next_version(meta: dict, action: str, history: list) -> dict | None:
        report = out_dir / f"{song_path.stem}_qa.json"
        before = report.read_text(encoding="utf-8")
        if meta["stems"] is None or find_stems(Path(meta["stems"])) is None:
            return None
        if stems_dir is not None and find_stems(stems_dir) is not None:
            meta = {**meta, "stems": str(stems_dir.resolve())}
        made = again(meta, [*meta["actions"], action], history, listen=False)
        if made["status"] == "refused":
            report.write_text(before, encoding="utf-8")          # the version there was stays the song's
            return None
        return made

    rep = json.loads((out_dir / f"{song_path.stem}_qa.json").read_text(encoding="utf-8"))
    return heard.listen(song_path, out_dir, rep, next_version, review=bool(review), caps=caps, by_sheet=by_sheet)


def _not_heard(song_path: Path, reason: str) -> dict:
    return {"song": song_path.name, "status": "refused", "reason": reason, "warnings": [], "trace": [],
            "deliver": "hold", "deliver_reason": reason}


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
    sections: bool,
    decide: bool,
    deck: bool,
    gate: dict,
    review: bool | dict,
    caps: dict,
    keep: bool,
    intro: dict | None = None,
    intro_list: int = 0,
    mend: bool = True,
    replay: dict | None = None,
    remade: Path | None = None,
    four_parts: bool = False,
    new_phase: int | None = None,
    grid_map: list | Callable | None = None,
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
    if why := _module("played_cuts").problem(song_path, stems_dir, files, four_parts):
        rep["reason"] = f"incomplete_stems: {why}"
        trace.append({"stage": "load", "seconds": 0.0, "decision": "failed", "reason": rep["reason"]})
        return
    with _stage(trace, "load") as line:
        mix, stems = load_audio(song_path, files)
        line.update(decision=f"{len(mix) / SAMPLE_RATE:.1f} s")
    stems = level_stems(mix, stems, trace, warnings)
    times, downs = _track(song_path, beats if replay is None else replay["beats"], trace, warnings)
    debug_dir = None
    if debug:
        debug_dir = out_dir / f"{song_path.stem}_debug"
        debug_dir.mkdir(exist_ok=True)
    ordered = [*([_module("new_phase").name(new_phase)] if new_phase is not None else []), *(replay["actions"] if replay is not None else [])]
    asked = list(ordered)
    if any(w.startswith("beat_tracker_failed") for w in warnings):
        rep["grid_final"] = False
        warnings.append("the beat tracker failed: the grid is not final")
    with _stage(trace, "one_tempo") as line:
        song = _module("remade").load(remade) if remade is not None else None
        kept = song is not None
        witnesses: dict = {}
        if kept:
            witnesses = {"stems": {name: song.stems.pop(name) for name in _module("played_cuts").NAMES if name in song.stems}}
        if not kept and mend:
            track = None if beats is not None else _module("grid").estimate_beats
            cuts = _module("played_cuts").read(stems_dir, mix, stems["vocals"])      # as the DJ's deck reads them
            rep["inputs"] = _module("played_cuts").digests(song_path, stems_dir)
            if cuts is None:
                warnings.append("built without the played files: grid not final")
                rep["grid_final"] = False
            song = grid_map() if callable(grid_map) else _module("bar_mend").remake_mended(
                mix, stems, times, downs, SAMPLE_RATE, extra=cuts, track=track,
                **({} if grid_map is None else {"others": grid_map}))
            # read for the grid only: what follows works on the four stems, and a move of beat 1 listens to these again
            witnesses = {"stems": {name: song.stems.pop(name) for name in cuts or () if name in song.stems}}
        elif not kept:
            song = _module("one_tempo").remake(mix, stems, times, downs, SAMPLE_RATE)
        if not kept:
            song = _count_chosen(song, witnesses)
        cuts_heard = witnesses.get("stems") or {}
        if remade is not None and not kept:
            _module("remade").save(remade, replace(song, stems={**song.stems, **cuts_heard}))
            if replay is not None:
                warnings.append("the song was put on its tempo again for this repair: bars outside the repair may differ from the build before")
        line.update(
            decision=f"{song.bpm:g} BPM, {song.bars} bars, confidence {song.report.get('confidence')}" + (", kept from the build before" if kept else ""),
            reason="; ".join(song.report.get("reasons", [])) or None,
        )
    laid = None                                          # the song with the bars laid again; ``song`` stays without them, for its intro
    if asked:                                            # what the DJ orders of the song itself comes before its intro
        fix, bars, phase = _module("song_repair"), _module("lay_bars"), _module("new_phase")
        for action in asked:                             # in his order: bars are named by the count he read them on
            if (beats_later := fix.count_beats(action)) is not None:
                song = _counted_anew(song, beats_later)
            elif action in fix.TEMPO:
                song = fix.recount(song, fix.TEMPO[action])
            elif runs := bars.runs_of(action):
                with _stage(trace, "lay_bars") as line:
                    done = bars.lay(replace(song, **laid) if laid else song, mix, stems, runs)
                    laid, song = {"mix": done.mix, "stems": done.stems}, replace(song, report=done.report)
                    line.update(decision=f"{sum(x['done'] for x in song.report['laid_bars'][-len(runs):])} of {len(runs)} runs laid again")
            elif (from_bar := phase.bar_of(action)) is not None:
                with _stage(trace, "new_phase") as line:
                    cuts = _module("played_cuts").read(stems_dir, mix, stems["vocals"])
                    done = phase.lay(song, from_bar, _module("bar_mend").remake_mended, mix, stems, times, downs, extra=cuts)
                    if done.bar is not None:
                        if laid:                         # what was laid by hand before the seam stays
                            laid = phase.with_rest(replace(song, **laid), done)
                        else:
                            laid = {"mix": done.after.mix, "stems": done.after.stems}
                    song = done.before
                    line.update(decision=song.report["new_phases"][-1]["why"])
        if any(a in fix.TEMPO or phase.bar_of(a) is not None for a in asked):      # read again on the song as it now is
            song = replace(song, report=_count_read(replace(song, **laid) if laid else song).report)
        song.report["after_beat_db"] = fix.LESS_BEAT_DB * asked.count(fix.LESS_BEAT)
        song.report["leave_steps"] = sum(fix.EXIT.get(a, 0) for a in asked)
        song.report["leave_voice_off"] = fix.VOICE_OFF in asked
        asked = [a for a in asked if not fix.of_the_song(a) and bars.runs_of(a) is None and phase.bar_of(a) is None]
    song.report.pop("tracked_downbeats", None)          # a song laid again brings them along; no reader left needs them
    song = _half_beat_read(song, replace(song, **laid) if laid else song)
    song.report.update(tag_hints(song_path, warnings))
    with _stage(trace, "song_drift") as line:
        # bars laid again by hand are no longer on the time map, so the recording cannot answer for them
        drift = song_drift(replace(song, **laid)) if laid else song_drift(song, record=stems)
        line.update(decision="not judged" if not drift.judged else "pass" if drift.passed else "failed", reason=drift.why)
    length_s = len(mix) / SAMPLE_RATE
    del mix, stems  # the remade copies are the only ones needed from here
    work = out_dir / f"{song_path.stem}_work"           # words, every exported attempt and what the ear drew for it
    if sections:
        section_map(song, song_path, work / "map" if remade is None else remade / "map", length_s, trace, warnings, one_answer=remade is not None)
    warnings += [f"one_tempo: {r}" for r in song.report.get("reasons", [])]
    rep["one_tempo"] = song.report
    rep["exact"] = song.report.get("exact")              # a warning, never a failure of the file
    if rep["exact"] is False:
        warnings.append("one_tempo could not confirm the whole-number tempo to be exact: check the grid by ear")
    if debug_dir is not None:
        audio_io.save_wav(debug_dir / "01_remade.wav", song.mix, song.rate)
    seed = zlib.crc32(song_path.stem.encode())
    if intro_list:                                        # DJAI-533: the intros the song offers, for whoever chooses
        with _stage(trace, "intro_list") as line:
            rep["intros"] = _module("groove_loop").list_intros(song, n_bars=n_bars, limit=intro_list, **_verse(song),
                                                               **_scene(song))
            line.update(decision=f"{len(rep['intros'])} intros", reason=None)
        for entry in rep["intros"]:                       # what the built file of each one says
            with _stage(trace, f"intro:{entry['id']}") as line:
                built, _, _ = best_edit(song, [], n_bars=n_bars, seed=seed, intro=entry["choice"])
                entry["built"] = built_facts(song, built)
                if entry["choice"] is None:
                    default = built
                line.update(decision=f"built, {len(entry['built']['failed'])} failed", reason=None)
        engine, *others = rep["intros"][0]["entries"]
        engine.update(entry_facts(song, engine["bar"], default))
        for other in others:                              # every phrase bar, each through the same checks
            with _stage(trace, f"entry:{other['bar']}") as line:
                other.update(entry_facts(song, other["bar"], None, n_bars=n_bars, seed=seed, engine_bar=engine["bar"]))
                line.update(decision="usable" if other["usable"] else f"failed {other['failed']}", reason=None)
        rep.update(status="listed", reason=None)
        return
    if intro is not None:
        rep["intro_choice"] = intro

    def versions(of: Song) -> tuple[dict, list, Groove | None]:
        best, tried, loop = best_edit(of, trace, n_bars=n_bars, seed=seed, debug=debug_dir, intro=intro)
        if asked:
            best, tried = _asked_versions(best, tried, loop, asked, of, trace, seed, debug_dir)
        return best, tried, loop

    def singer_left_out(of: Song, best: dict, tried: list, loop: Groove | None) -> tuple[dict, list]:
        """The last way, after every other; what the DJ ordered is then made on it."""
        if not voice_left_over(best):
            return best, tried
        got, more = _leave_out(of, best, tried, loop, trace, seed, debug_dir, sung_from(of, tried[0]["groove"], loop),
                               _module("voice_ear").from_environment(work / "voice_ear"))
        if asked and got is not best and got["label"] != best["label"]:
            got, more = _asked_versions(got, more, loop, asked, of, trace, seed, debug_dir)
        return got, more

    best, tried, loop = versions(song)
    if cuts_heard and not laid and voice_left_over(best):
        with _stage(trace, "played_cuts") as line:
            heard = replace(song, played=cuts_heard)
            other = versions(heard)
            if better := not voice_left_over(other[0]) and order(other[0]) < order(best):
                song, (best, tried, loop) = heard, other
            line.update(decision="the intro is made of the played cuts" if better else "the intro stays made of the stems",
                        reason="the voice was still heard in it")
    best, tried = singer_left_out(song, best, tried, loop)
    if laid:                                             # an order changes the bars it names: the intro stays, unless it plays them
        after, bars, phases = replace(song, **laid), _module("lay_bars"), [x["bar"] for x in song.report.get("new_phases") or [] if x["done"]]
        if phases and sections and best["groove"].entry_bar + 1 >= min(phases):      # the words lie elsewhere now: the entry is chosen on the song as it is
            section_map(after, song_path, work / "map" if remade is None else remade / "map", length_s, trace, warnings, one_answer=remade is not None)
        changed = [*(song.report.get("laid_bars") or []), *({"done": True, "bars": (first, song.bars)} for first in phases)]
        if copies := bars.played(changed, [*_source_bars(best["groove"]), best["groove"].entry_bar - 1]):
            best, tried, loop = versions(after)
            best, tried = singer_left_out(after, best, tried, loop)
        else:
            best = {**best, "edit": bars.into(best["edit"], song, after, best["groove"].entry_bar)}
        song = after
        song.report["laid_in_intro"] = copies
    slim = [{k: t[k] for k in ("label", "score", "checks", "groove")} for t in tried]     # without their whole-song audio
    state = {"song": song, "best": best, "tried": slim, "loop": loop, "drift": drift, "seed": seed, "debug_dir": debug_dir,
             "number": number, "suffix": suffix, "rep": rep, "meta": None}
    if keep:                                             # enough to build it again; the audio is added when it is out
        state["meta"] = {
            "song": _module("intro_ear").song_key(song_path), "source": str(song_path.resolve()),
            "stems": str(stems_dir.resolve()), "beats": [times.tolist(), downs.tolist()],
            "request": {"n_bars": n_bars, "number": number, "suffix": suffix, "intro": intro, "mend": mend,
                        "sections": sections, **({"four_parts": True} if four_parts else {})},
            "actions": ordered, "history": list(replay["history"]) if replay else []}
        if replay is None:
            _module("intro_state").note(work, state["meta"])
    _hear(state, song_path, out_dir, listen, decide, deck, gate, review, caps)


def _asked_versions(best: dict, tried: list, loop, actions: list, song: Song, trace: list, seed: int,
                    debug_dir: Path | None) -> tuple[dict, list]:
    """The versions the DJ asked for, built in turn: ``(the last one, all attempts)``."""
    rebuild = Rebuilder(song, loop, tried, trace, seed, debug_dir)
    for number, action in enumerate(actions, 2):
        planned = rebuild.plan(action, best)
        best_next = None if planned is None else rebuild.build(f"dj{number}_{action}", planned, best)
        if best_next is None:
            raise RuntimeError(f"the version the DJ asked for ({action}) could not be built")
        best, tried = best_next, [*tried, best_next]
    return best, tried


def _hear(state: dict, song_path: Path, out_dir: Path, listen: bool, decide: bool, deck: bool, gate: dict,
          review: bool | dict, caps: dict) -> None:
    """From the built attempts to the delivered file and its report: everything that may ask a model."""
    rep, song, best, tried = state["rep"], state["song"], state["best"], state["tried"]
    door = _module("intro_ear")
    with door.opened(door.Door(out_dir, door.song_key(song_path), _module("intro_label").label(song_path, state["number"]),
                               **caps)):
        _deliver(state, rep, song, best, tried, song_path, out_dir, listen, decide, deck, gate, review)


def _deliver(state: dict, rep: dict, song: Song, best: dict, tried: list, song_path: Path, out_dir: Path, listen: bool,
             decide: bool, deck: bool, gate: dict, review: bool | dict) -> None:
    trace, warnings = rep["trace"], rep["warnings"]
    drift, number, suffix, debug = state["drift"], state["number"], state["suffix"], state["debug_dir"] is not None
    work = out_dir / f"{song_path.stem}_work"
    rebuild = Rebuilder(song, state["loop"], tried, trace, state["seed"], state["debug_dir"])
    built = best["edit"]                                 # what the owner may have heard: anything else is new audio
    if decide:
        reserve = _module("song_budget").REVIEWER_RESERVE if review else 0
        best = choose_by_ear(best, rebuild, rep, reserve=reserve, **gate)
    if review:
        best = _module("reviewer").review_intro(best, rebuild, rep, **gate, **(review if isinstance(review, dict) else {}))
    approve = _module("intro_approve")

    covered = COVERED if approve.both_roles(approve.heard_of(rep, best["label"])) else ""      # verify adds nothing
    chosen, heard = listen_and_fix(best, rebuild, song_path, work, rep, number=number, suffix=suffix, listen=listen,
                                   built=built, covered=covered, **gate)
    if decide or review:
        rep["listening_budget"] = rebuild.budget.account()
    attempt, out, ear = chosen["attempt"], chosen["out"], chosen["ear"]
    final = [*chosen["final"], drift]
    laid = attempt["laid"]
    made = laid.report.get("beat") or {}                                # what beat_layer had to guess
    warnings += [f"beat_layer: {w}" for w in made.get("warnings", [])]
    target = out_dir / out["name"]
    if target.exists() and target.samefile(song_path):  # original audio is never overwritten, whatever the spelling
        target = target.with_name(f"{target.stem} (Intro).mp3")
    shutil.move(out["path"], target)
    out.update(path=str(target), name=target.name)
    for h in heard:                                     # the other exports are not deliveries: keep reports, drop audio
        if h is not chosen and not debug:
            Path(h["out"]["path"]).unlink(missing_ok=True)

    edit: Edit = attempt["edit"]
    rep.update(chosen=attempt["label"], bpm=edit.bpm, intro_bars=edit.intro_bars, entry_bar=attempt["groove"].entry_bar,
               source=laid.source, groove=laid.report, finish=edit.report, output=out)
    if deck:
        rep["deck"] = _save_deck(song, attempt, out["trim_db"], out_dir / f"{song_path.stem}_deck", trace, warnings)
    rep["number"] = _module("intro_label").label(song_path, number)
    rep["entry_table"] = song.report.get("entry_table")
    rep["entry_source"] = ("section map" if "verse_bar" in song.report
                           else (laid.report.get("entry") or {}).get("verse_source", "first sustained sung phrase"))
    rep["beat_added"] = beat_added(laid)
    rep["beat1_s"], rep["entry_s"] = edit.beat0 / edit.rate, edit.entry / edit.rate
    rep["beat_s"], rep["bar_s"] = 60.0 / edit.bpm, BEATS * 60.0 / edit.bpm          # of the first tempo: bars are placed by ``tempo_grid``
    if not drift.judged:                                  # its drums cannot say whether it keeps its place: its notes may
        rep["notes_timing"] = _notes_timing(song, attempt["groove"].entry_bar, trace)
    rep["entry_source_s"] = song.source_at(song.at(attempt["groove"].entry_bar) / song.rate)
    lies = edit.grid or tempo_grid.TempoGrid((tempo_grid.Anchor(0, rep["beat1_s"], float(edit.bpm)),))
    rep["tempo_grid"] = lies.as_dict()
    beats = out_dir / f"{song_path.stem}_beats.json"
    beats.write_text(json.dumps(tempo_grid.beat_data(lies, target.name, len(edit.audio) / edit.rate), indent=1, ensure_ascii=False), encoding="utf-8")
    rep["beat_data"] = str(beats)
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
    # bars off the grid, read on the finished file as the sheet will read it: ``map_retry`` builds another map on a fault
    from .song_check.sheet import bars_off_check          # deferred: the sheet pulls the bar readers and the tracker
    rep["checks"].append(bars_off_check(rep, None if beats is not None else _module("grid").estimate_beats))
    measured = chosen["grid"]
    if measured is not None:
        rep["grid"] = {k: measured.get(k) for k in ("median_offset_ms", "drift_ms", "switch_step_ms", "windows_judged",
                                                    "share_within_10ms", "source")}
    rep["grid_picture"] = _grid_picture(measured, target, out_dir / f"{song_path.stem}_grid.png", edit, warnings)
    rep["reference_match"] = _reference_match(target, edit, trace)  # information only (DJAI-495)
    warnings += [c.why for c in final if c.why.startswith("Warning:")]
    only_warn = getattr(_module("file_check"), "WARNING_ONLY", ())
    unmet = unmet_checks(final, out)                      # the file checks' own verdict
    failed = [u for u in unmet if not u.startswith("the true peak")]
    warnings += [f"note: {c.why}" for c in final if (c.advisory and not c.passed) or (c.name in only_warn and not c.judged)]
    if any(c.name in ("grid_drift", "song_drift") for c in failures(final)):
        failed.append("a rebuild does not cure drift: the tempo map is made by one_tempo")
    if song.report.get("confidence") == "low":
        doubts = "; ".join(song.report.get("reasons", [])) or "no reason given"
        failed.insert(0, f"the tempo grid is not certain: {doubts}")
    failed += guesses(attempt["groove"], trace)
    if not out["peak_ok"]:
        failed.append(unmet[-1])
    issues = list(failed)                                        # what is wrong apart from what is heard
    found = approve.heard_of(rep, attempt["label"], ear)         # by every listener that had this version
    named = approve.blockers(found)
    if ear["status"] == "heard_faults":
        failed += [describe(f) for f in faults(ear)] or ["the ear reported a fault"]
        if any(f.get("action") == "retime" for f in faults(ear)):
            tried_windows = any(h["action"] == "retime" for h in heard)
            failed.append("still off the beat"
                          + (" after trying another loop window" if tried_windows else " and no other loop window to try")
                          + "; the song's tempo map is not changed at this stage")
    elif ear["status"] != "heard_ok":
        if approve.heard(found):                                 # the DJ or the reviewer heard it: say what they said
            rep["heard"] = "heard_faults" if named else "heard_ok"
            failed += named
        else:
            failed.append(f"nobody has heard this file yet ({ear.get('reason')})")
    rep["status"] = "ok_with_issues" if failed else "ok"
    rep["reason"] = "; ".join(failed) or None
    if decide or review:
        rep["deliver"], rep["deliver_reason"] = deliverable(rep["status"], rep["reason"] or (WAITING if decide and not gate.get("owner_heard") else None), unmet)
    unsettled = one_unsettled(song.report)
    if unsettled:                                        # written for the sheet, never delivered
        rep.update(reason="; ".join(filter(None, [unsettled, rep.get("reason")])), deliver="hold", deliver_reason=unsettled)
        rep["status"] = "ok_with_issues" if rep["status"] == "ok" else rep["status"]
    missing = song.report.get("words_missing")
    if missing:                                          # the file is written, but it is not a normal build
        rep.update(status="needs_words", reason="; ".join([missing, *failed]), deliver="hold", deliver_reason=missing)
    if review:
        rep["deliver"], rep["deliver_reason"] = _module("reviewer").delivery(rep, rep["deliver"], rep["deliver_reason"])
    unmet = [*unmet, *([unsettled] if unsettled else []), *([missing] if missing else [])]
    rep["verdict"] = approve.verdict(attempt["label"], found, unmet, None)
    approve.apply_trap(rep, out_dir, False)
    if (meta := state["meta"]) is not None:
        can = [a for a in rebuild.can(attempt) if a not in _module("decide").LEVEL]
        meta.update(can=can, repairs=rebuild.repairs(attempt), unmet=unmet, issues=issues)
        try:
            _module("intro_listen").keep(work, meta, song, attempt, out)
        except Exception as exc:  # noqa: BLE001 - the file is built; only hearing it later needs a new build
            warnings.append(f"not kept for a later listen: {type(exc).__name__}: {exc}")
    if not debug:
        _module("intro_state").tidy(work)


def unmet_checks(final: list, out: dict) -> list[str]:
    """The hard file checks the exported version does not meet: failed, not judged, or over the peak limit."""
    only_warn = getattr(_module("file_check"), "WARNING_ONLY", ())
    unmet = [c.why for c in failures(final)]
    unmet += [f"{c.name} was not judged, so it is not a pass: {c.why}"
              for c in final if not c.judged and not c.advisory and c.name not in only_warn]
    if not out["peak_ok"]:
        unmet.append(f"the true peak is {out['true_peak_dbtp']} dBTP, over the limit of -1 dBTP")
    return unmet


def _save_deck(song: Song, attempt: dict, trim_db: float, folder: Path, trace: list, warnings: list) -> str | None:
    """The delivered version as a deck of the mixer, or None with the reason: the file itself is good without one."""
    from . import (
        groove_deck,  # deferred: the mixer pulls the effects library, needed for a mix only
    )
    from .setplan import estimate_key
    with _stage(trace, "deck") as line:
        try:
            edit: Edit = attempt["edit"]
            middle = slice(song.at(song.bars // 4), song.at(3 * song.bars // 4))
            key = estimate_key({name: stem[middle] for name, stem in song.stems.items()}, song.rate)
            made = groove_deck.deck_of(folder.name.removesuffix("_deck"), song,
                                       replace(edit, audio=edit.audio * np.float32(10 ** (trim_db / 20))),
                                       entry_bar=attempt["groove"].entry_bar, camelot=key.get("camelot"),
                                       tuning_cents=key.get("tuning_cents"), laid=attempt["laid"],
                                       pickup_beats=attempt["laid"].report.get("pickup_beats") or 0.0)
            made.info.update(key_margin=key.get("confidence"), key_second=(key.get("runner_up") or {}).get("camelot"))
            line.update(decision=f"hands over at song bar {made.info['exit']['source_bar']}", reason=made.info["exit"]["policy"])
            return str(groove_deck.save(made, folder))
        except Exception as exc:  # not "failed": that word names the stage a refusal is blamed on
            line.update(decision="no deck", reason=f"{type(exc).__name__}: {exc}")
            warnings.append(f"no deck for the mixer: {exc}")
            return None


def beat_added(groove: Groove) -> str:
    """What was laid under this intro and the verse after it, in one phrase."""
    if groove.source == "beat":
        return "made beat"
    runs = (groove.report.get("beat_under") or {}).get("runs") or []
    if runs:
        return "under bars " + ", ".join(f"{r['bars'][0]}-{r['bars'][-1]} ({r.get('source', '?')})" for r in runs)
    return "kick/clap layer" if (groove.report.get("beat_layer") or {}).get("added") else "none"


def _reference_match(audio: Path, edit: Edit, trace: list) -> dict:
    """The delivered file beside the reference intros. It never changes the build: an error is recorded as the result."""
    with _stage(trace, "reference_match") as line:
        try:
            result = _module("reference_match").compare(
                audio_io.load(audio, edit.rate), edit.rate, edit.bpm, edit.beat0 / edit.rate, edit.intro_bars)
            summary = result["summary"]
            line.update(decision=f"{summary['inside']} of {summary['measured']} inside",
                        reason=", ".join(summary["outside"]) or None)
        except Exception as exc:  # not "failed": that word names the stage a refusal is blamed on
            result = {"error": f"{type(exc).__name__}: {exc}"}
            line.update(decision="not compared", reason=result["error"])
    return result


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
    """One line for the screen: the song's number only, never its title, artist or file name."""
    words = _module("intro_label")
    song, out = Path(rep["song"]), Path((rep.get("output") or {}).get("name") or "")
    tags = rep.get("one_tempo") or {}
    who = rep.get("number") or words.label(song)
    hide = (song.name, song.stem, out.name, out.stem, tags.get("title"), tags.get("artist"),
            *out.stem.split(" - ")[1:])
    warn = f"  WARNING {'; '.join(rep['warnings'])}" if rep.get("warnings") else ""
    if found := rep.get("verdict"):
        by = f" by {found['by']}" if found["by"] else ""
        note = " (NOT HEARD)" if found.get("heard") is False else ""
        note += "" if found.get("counts", True) else " (does not count: trap set)"
        warn = f"  VERDICT {found['decision']}{by}{note}{warn}"
    if rep["status"] == "refused":
        return words.scrub(f"{who}: REFUSED {rep['reason']}{warn}", hide)
    if rep.get("decided_by") == "agent":                 # DJAI-536: never worded as accepted by the owner
        note = f", note: {rep['deliver_reason']}" if rep.get("deliver_reason") else ""
        issues = f"HELD: {rep.get('deliver_reason')}" if rep.get("deliver") == "hold" else f"chosen by the agent{note}"
    else:
        issues = "checks passed, heard ok" if rep["status"] == "ok" else f"ISSUES {rep['reason']}"
    if budget := rep.get("listening_budget"):
        money = "price unknown" if budget["cost_usd"] is None else f"US${budget['cost_usd']:.3f}"
        issues += f" [{budget['requests']} of {budget['limit']} requests, {budget['tokens']} tokens, {money}]"
    return words.scrub(f"{who}: {rep['bpm']:g} BPM, {rep['intro_bars']} bars from {rep['source']}, {issues}{warn}", hide)
