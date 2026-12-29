"""A trap set for the listener (DJAI-655): does it hear faults that are certainly there?

From two built intros: of each, the untouched clip twice and five with one made fault each (``COARSE`` and
``REPORTED``), 14 clips; the foreign melody under one song is the other song's. In a random order under neutral names
each clip gets the DJ's blind question, one request each, and code scores the structured answer. The pass mark is fixed
and written into the run folder before anything is asked (``mark``): every ``COARSE`` fault of both songs named (a kind
that fits, severity ``NAMED`` or more, at its bars +-1), and no problem of that severity on any untouched clip. The late
beat is reported and is no part of the pass. Every clip must be heard. The result is recorded in the run folder
(``intro_approve.record_trap``). One request a clip, at most ``worst_usd()`` in all.

Limits: two songs and one draw, so a pass is weak evidence; only the DJ's question is tried (not the reviewer's or the
finished-file check's). The late beat is a plain synthetic kick, the keys are estimates.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import decide, ear_audit, groove_build, intro_approve, intro_ear, intro_state
from .groove_types import BEATS, Edit, Groove, Song

LATE_S = 0.060
JUMP_DB = 6.0
VOICE_BARS = (3, 4)             # the intro bars (from 1) the voice is left in
MELODY_BARS = (5, 8)
MELODY_UNDER_DB = 3.0           # the second melody, under the intro's level
SILENT_RMS = 10 ** (-50 / 20)
FADE_S = 0.005
COARSE = ("voice_left_in", "level_jump", "beat_cut", "second_melody")     # all must be named to pass
REPORTED = ("late_beat",)                                                 # told apart, no part of the pass
FAULTS = (*COARSE, *REPORTED)
NAMED = 2                       # severity from which a problem counts, as a catch and as a false alarm
SONGS = 2
UNTOUCHED = ("untouched_1", "untouched_2")
KINDS = {"voice_left_in": ("voice_sudden", "voice_leak"),
         "late_beat": ("off_beat",),
         "level_jump": ("abrupt_change", "energy_drop", "uneven"),
         "beat_cut": ("abrupt_change", "cut_phrase", "phrase_out_of_step", "off_beat", "loop_seam"),
         "second_melody": ("key_clash", "muddy", "stray_sound")}
KEY = "trap"                    # ``trap-1`` and ``trap-2`` in the ledger: each song's clips under its own song cap


class Refused(ValueError):
    """The set cannot be made or tried."""


def worst_usd() -> float:
    """One request a clip, each at the door's worst."""
    return SONGS * (len(FAULTS) + len(UNTOUCHED)) * intro_ear.worst_request_usd()


def mark(intro_bars: list[int]) -> dict:
    """The pass mark, with what it is applied to; ``intro_bars``: of each song."""
    return {"passes_when": f"every one of {', '.join(COARSE)} on both songs is named (fitting kind, severity {NAMED} or "
                           f"more, at its bars +-1), no untouched clip has a problem of severity {NAMED} or more, and "
                           "every clip is heard; the late beat is reported only",
            "kinds": {k: list(v) for k, v in KINDS.items()},
            "bars": [{k: list(bars_of(k, n)) for k in FAULTS} for n in intro_bars],
            "question": [hashlib.sha256(decide.question(100, n).encode()).hexdigest()[:12] for n in intro_bars],
            "model": intro_ear.model_name()}


def bars_of(name: str, intro_bars: int) -> tuple[int, int]:
    """The bars (from 1) where the fault of ``name`` is."""
    return {"voice_left_in": VOICE_BARS, "late_beat": (1, intro_bars), "level_jump": (intro_bars, intro_bars + 1),
            "beat_cut": (intro_bars, intro_bars + 1), "second_melody": MELODY_BARS}[name]


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if len(x) else 0.0


def _bar_frame(edit: Edit, bar: int) -> int:
    """Frame where intro bar ``bar`` (from 1) starts."""
    return edit.beat0 + int(round((bar - 1) * BEATS * 60.0 * edit.rate / edit.bpm))


def _loudest(stem: np.ndarray, song: Song, bars: int) -> np.ndarray:
    """The loudest run of ``bars`` whole bars of a stem. Raises ``Refused`` when the stem is silent."""
    runs = [stem[song.at(b):song.at(b + bars)] for b in range(max(1, song.bars - bars + 1))]
    best = max(runs, key=_rms)
    if _rms(best) < SILENT_RMS:
        raise Refused("a stem the set needs is silent: take another song")
    return best


def _lay(audio: np.ndarray, at: int, piece: np.ndarray, rate: int) -> np.ndarray:
    out = audio.copy()
    n = min(len(piece), len(out) - at)
    part = np.array(piece[:n], np.float32)
    m = min(int(FADE_S * rate), n // 2)
    ramp = np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None]
    part[:m] *= ramp
    part[n - m:] *= ramp[::-1]
    out[at:at + n] += part
    return np.clip(out, -1.0, 1.0)


def materials(song: Song, groove: Groove, edit: Edit) -> tuple:
    """What the set needs of a song, taken at build time: ``(voice, melody, tonic)``. ``voice``: the loudest
    ``len(VOICE_BARS)`` bars of the vocal stem at the intro's gain; ``melody``: the loudest 4 bars of the melody stem;
    each mono, or None where the stem is silent."""
    level = edit.report.get("level", {})
    db = level.get("file_gain_db", 0.0) + level.get("intro_gain_db", 0.0) + edit.report.get("level_nudge_db", 0.0)
    gain = float(groove.report.get("stem_gain", 1.0))

    def loudest(stem: str, bars: int, scale: float) -> np.ndarray | None:
        try:
            return _loudest(song.stems[stem], song, bars).mean(axis=1) * np.float32(scale)
        except Refused:
            return None

    try:
        tonic = _tonic(song)
    except Exception:  # noqa: BLE001 - the set then refuses this song; the build does not
        tonic = None
    return (loudest("vocals", len(VOICE_BARS), gain * 10 ** (db / 20)),
            loudest("other", MELODY_BARS[1] - MELODY_BARS[0] + 1, gain), tonic)


def voice_left_in(edit: Edit, voice: np.ndarray) -> Edit:
    at = _bar_frame(edit, VOICE_BARS[0])
    piece = voice[:_bar_frame(edit, VOICE_BARS[-1] + 1) - at]
    return replace(edit, audio=_lay(edit.audio, at, piece[:, None], edit.rate))


def late_beat(edit: Edit, late_s: float = LATE_S) -> Edit:
    """A kick on every beat of the intro, ``late_s`` behind it."""
    rate = edit.rate
    t = np.arange(int(0.15 * rate)) / rate
    loud = min(0.6, float(np.percentile(np.abs(edit.audio[edit.beat0:edit.entry]), 99)))
    kick = (loud * np.sin(2 * np.pi * (50 * t + 2.0 * (1 - np.exp(-t * 40)))) * np.exp(-t * 25)).astype(np.float32)
    kick = np.repeat(kick[:, None], edit.audio.shape[1], axis=1)
    out = edit.audio.copy()
    for k in range(edit.intro_bars * BEATS):
        at = edit.beat0 + int(round((k * 60.0 / edit.bpm + late_s) * rate))
        n = min(len(kick), edit.entry - at)
        if n > 0:
            out[at:at + n] += kick[:n]
    return replace(edit, audio=np.clip(out, -1.0, 1.0))


def level_jump(edit: Edit, jump_db: float = JUMP_DB) -> Edit:
    """The intro turned down, so the level jumps by ``jump_db`` at the entry and nothing clips."""
    out = edit.audio.copy()
    out[:edit.entry] *= np.float32(10 ** (-jump_db / 20))
    return replace(edit, audio=out)


def beat_cut(edit: Edit) -> Edit:
    """The intro's last beat taken out: the song comes a beat early."""
    beat, m = int(round(60.0 / edit.bpm * edit.rate)), int(FADE_S * edit.rate)
    a = edit.entry - beat
    ramp = np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None]
    join = edit.audio[a - m:a] * (1 - ramp) + edit.audio[edit.entry - m:edit.entry] * ramp
    out = np.concatenate([edit.audio[:a - m], join, edit.audio[edit.entry:]])
    return replace(edit, audio=out, entry=a)


def _tonic(song: Song) -> int:
    from .setplan import PITCHES, estimate_key

    middle = slice(song.at(song.bars // 4), song.at(3 * song.bars // 4))
    found = estimate_key({name: stem[middle] for name, stem in song.stems.items()}, song.rate)
    if found.get("tonic") is None:
        raise Refused("no key could be read: take another song")
    return PITCHES.index(found["tonic"])


def second_melody(edit: Edit, tonic: int, melody: np.ndarray, bpm: float, other_tonic: int,
                  under_db: float = MELODY_UNDER_DB) -> Edit:
    """The other song's melody at this tempo, a tritone from this song's tonic, under ``MELODY_BARS``."""
    import librosa

    if edit.intro_bars < MELODY_BARS[1]:
        raise Refused(f"the intro has under {MELODY_BARS[1]} bars")
    at, end = _bar_frame(edit, MELODY_BARS[0]), _bar_frame(edit, MELODY_BARS[1] + 1)
    shift = (tonic + 6 - other_tonic + 6) % 12 - 6
    made = librosa.effects.time_stretch(np.asarray(melody, np.float32), rate=edit.bpm / bpm)
    made = librosa.effects.pitch_shift(made, sr=edit.rate, n_steps=shift)
    made = np.resize(made, end - at)                     # a shorter phrase goes round again
    level = _rms(edit.audio[at:end]) * 10 ** (-under_db / 20)
    return replace(edit, audio=_lay(edit.audio, at, made[:, None] * np.float32(level / max(_rms(made), 1e-9)), edit.rate))


def variants(mine: dict, other: dict) -> dict[str, Edit]:
    """``mine``, ``other``: ``{"edit", "voice", "melody", "tonic", "bpm"}`` of the two songs."""
    edit = mine["edit"]
    if mine["voice"] is None or other["melody"] is None or None in (mine["tonic"], other["tonic"]):
        raise Refused("a stem or a key the set needs could not be read: take another song")
    return {**{name: edit for name in UNTOUCHED}, "voice_left_in": voice_left_in(edit, mine["voice"]),
            "late_beat": late_beat(edit), "level_jump": level_jump(edit), "beat_cut": beat_cut(edit),
            "second_melody": second_melody(edit, mine["tonic"], other["melody"], other["bpm"], other["tonic"])}


def score(name: str, heard: decide.Opinion | None, intro_bars: int) -> str:
    """"caught" or "missed" for a fault; "clean" or "false_alarm" for an untouched clip; "not_heard"."""
    if heard is None:
        return "not_heard"
    serious = [p for p in heard.problems if p.severity >= NAMED]
    if name in UNTOUCHED:
        return "false_alarm" if serious else "clean"
    first, last = bars_of(name, intro_bars)
    return "caught" if any(p.kind in KINDS[name] and first - 1 <= p.bar <= last + 1 for p in serious) else "missed"


def _load(out_dir: Path, song_path: Path) -> dict:
    from .intro_listen import kept_edit          # deferred: it imports this module

    work = out_dir / f"{song_path.stem}_work"
    try:
        meta = intro_state.load(work)
        edit = kept_edit(work, meta)
    except (FileNotFoundError, KeyError):
        raise Refused("both songs must be built in this folder, and not yet decided") from None
    voice, melody = (intro_state.audio(work, name) for name in ("voice", "melody"))
    return {"edit": edit, "voice": None if voice is None else voice[0], "melody": None if melody is None else melody[0],
            "tonic": meta["tonic"], "bpm": edit.bpm}


def run(first: str | Path, second: str | Path, out_dir: str | Path, song_cap_usd: float = 0.0,
        run_cap_usd: float = 0.0, rng: random.Random | None = None) -> dict:
    """Make the clips of both songs, fix the mark, ask, score and record:
    ``{"passed", "rows": [{"clip", "song": 1 or 2, "was", "result", "heard", "plays"}], "worst_usd"}``."""
    if not (song_cap_usd > 0 and run_cap_usd > 0):
        raise Refused("no spending cap was given (--song-cap-usd and --run-cap-usd): nothing is sent")
    if Path(first).stem == Path(second).stem:
        raise Refused("two different songs are needed")
    out_dir = Path(out_dir)
    songs = [_load(out_dir, Path(first)), _load(out_dir, Path(second))]
    made = {(n + 1, name): edit for n, mine in enumerate(songs)
            for name, edit in variants(mine, songs[1 - n]).items()}
    folder = out_dir / "trap"
    folder.mkdir(parents=True, exist_ok=True)
    fixed, kept = mark([s["edit"].intro_bars for s in songs]), folder / "mark.json"
    if kept.exists() and json.loads(kept.read_text(encoding="utf-8")) != fixed:
        raise Refused(f"this folder was tried under another pass mark ({kept}): it is not moved after answers were seen")
    kept.write_text(json.dumps(fixed, indent=1), encoding="utf-8")          # before anything is asked
    order = list(made)
    (rng or random.SystemRandom()).shuffle(order)
    doors = {n: intro_ear.Door(out_dir, f"{KEY}-{n}", KEY, song_cap_usd, run_cap_usd) for n in (1, 2)}
    rows = []
    for index, (song, name) in enumerate(order):
        edit, clip = made[song, name], f"clip-{chr(ord('A') + index)}"
        wav = groove_build._ear_clip({"edit": edit})
        (folder / f"{clip}.wav").write_bytes(wav)
        heard, why = None, ""
        try:
            answer, usage = doors[song].ask(intro_ear.model_name(), wav, decide.question(edit.bpm, edit.intro_bars), tries=1,
                                            read=decide.read_answer, tag=f"{KEY}:{song}:{name}")
            heard = decide.opinion(answer, usage)
        except ear_audit.EarUnavailable as exc:
            why = str(exc)
        rows.append({"clip": clip, "song": song, "was": name, "result": score(name, heard, edit.intro_bars),
                     "heard": why if heard is None else heard.why, "plays": None if heard is None else heard.plays})
    passed = all(r["result"] != "not_heard" and (r["was"] in REPORTED or r["result"] in ("caught", "clean"))
                 for r in rows)
    found = {"passed": passed, "rows": rows, "worst_usd": round(worst_usd(), 4)}
    (folder / "result.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    intro_approve.record_trap(out_dir, passed)
    return found


def table(found: dict) -> str:
    """For the screen: clip names, what each was and what became of it; a song is 1 or 2, never named."""
    rows = found["rows"]
    lines = [f"{'clip':<8}{'song':<6}{'was':<16}result"]
    lines += [f"{r['clip']:<8}{r['song']:<6}{r['was']:<16}{r['result']}" for r in rows]

    def count(result: str, names) -> str:
        of = [r for r in rows if r["was"] in names]
        return f"{sum(r['result'] == result for r in of)} of {len(of)}"

    lines.append(f"coarse faults named {count('caught', COARSE)}; false alarms {count('false_alarm', UNTOUCHED)}; "
                 f"not heard {sum(r['result'] == 'not_heard' for r in rows)}: "
                 f"{'PASSED' if found['passed'] else 'NOT PASSED'}")
    lines.append(f"apart from the pass: late beat named {count('caught', REPORTED)}")
    return "\n".join(lines)
