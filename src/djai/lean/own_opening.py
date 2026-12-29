"""A song of a groove mix with no made intro: it enters with its own opening (DJAI-658: no customer song is left out
because its intro is held or cannot be built).

The deck keeps the mixer's layout, ``INTRO_BARS`` bars before the song's line. The line is the bar where the voice
first sings (bar ``INTRO_BARS`` of a song nobody sings in), so verse 1 is never skipped; the bars before it are the
song's own opening, on its own bar grid, at its own tempo. A song whose voice starts sooner has silence in front
(``silent_bars``) while the song before it plays out; the first song of a mix starts past that silence. The same deck
is how a song plays in any mix when its own build fails. It is heard for at most ``djedit.MAX_PLAY_S`` (DJAI-075) and
hands over at the end of a phrase.

Without a measured grid in the song's record the beat is read from the mix (``measured_grid``). When nothing reads it,
the deck carries ``no_blend``: the mixer never plays it under another song's beat (``cli``: a plain fade)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, standard_level
from .analyze import NO_VOCAL_ENTRY, grid_of, load_stems
from .djedit import MAX_PLAY_S, load_words
from .audio_io import load
from .grid import Grid, build_grid, estimate_beats
from .limiter import true_peak_db
from .loudness import _lufs
from .mix.deck import ENTRY_BASS_BARS, EXIT_STEM_BARS, INTRO_BARS, Deck

ASSUMED_BPM = 120.0             # only when no beat grid could be measured: said in the reason
BEATS = 4
EXIT_BARS = 32                  # a song with no chorus known hands over this many bars after its line
PHRASE_BARS = 4
LINE_GAP_S = 1.0                # sung words closer together than this are one line
HANDOVER_BARS = 8               # the song stays audible up to this many bars past its hand-over (the next one's intro)
PEAK_DBTP = -1.0
NO_GRID = f"no beat grid could be measured, so a {ASSUMED_BPM:g} BPM grid is assumed and the song is not beat-matched"


def _doubled(t: np.ndarray) -> np.ndarray:
    """``t`` with a beat half way between each pair: a sparse reading counted in double time."""
    return np.sort(np.concatenate((t, (t[1:] + t[:-1]) / 2))) if len(t) > 1 else t


def onset_beats(mix: np.ndarray, rate: int) -> np.ndarray:
    """Beat times from the mix's onsets alone (librosa's tracker): needs no drums and no model."""
    import librosa      # deferred: librosa is heavy, only a song with no grid needs it

    y = librosa.resample(mix.mean(axis=1), orig_sr=rate, target_sr=22050)
    return np.asarray(librosa.beat.beat_track(y=y, sr=22050, units="time")[1], float)


def measured_grid(path: Path, mix: np.ndarray, rate: int) -> Grid | None:
    """A grid read from the mix for a song with none in its record: the beat model's beats, the same counted in double
    time, then the onset tracker's (each also doubled). None when no reading gives a grid."""
    duration = len(mix) / rate
    for read in (lambda: estimate_beats(str(path)), lambda: (onset_beats(mix, rate), np.zeros(0))):
        try:
            beats, downbeats = (np.asarray(x, float) for x in read())
        except MemoryError:
            raise
        except Exception:       # noqa: BLE001 -- a reader that fails is a reading we do not have
            continue
        for t in (beats, _doubled(beats)):
            try:
                return build_grid(t, downbeats, duration)
            except (ValueError, IndexError, ZeroDivisionError):
                continue
    return None


def _lines(grid: Grid | None, duration_s: float) -> tuple[np.ndarray, float, int, bool]:
    """``(bar starts in seconds, bpm, beats per bar, measured)``."""
    if grid is not None:
        bars, period = np.asarray(grid.bars, float), float(grid.bar_period)
        bars = bars[(bars >= 0) & (bars < duration_s)]
        if len(bars) >= 2 and period > 0:
            while bars[-1] + period < duration_s:
                bars = np.append(bars, bars[-1] + period)
            return bars, float(grid.bpm), int(grid.beats_per_bar), True
    period = BEATS * 60.0 / ASSUMED_BPM
    return np.arange(0.0, max(duration_s, period), period), ASSUMED_BPM, BEATS, False


def _record_grid(rec: dict | None) -> Grid | None:
    try:
        return grid_of(rec)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return None


def _line_bar(rec: dict | None, bars: int) -> int:
    """The song bar the made part of the mix hands to the song: where its voice starts, else after eight bars."""
    sung = (rec or {}).get("first_vocal_bar")
    nobody = ((rec or {}).get("vocal_entry") or {}).get("note") == NO_VOCAL_ENTRY
    if sung is None or nobody:
        return min(INTRO_BARS, bars - 1)
    return int(np.clip(sung, 0, bars - 1))


def _last_fit(lines: list[int], cue: int, heard: int, rate: int) -> int:
    """The last bar, whole phrases after the line, whose hand-over still ends inside ``MAX_PLAY_S``, counted from
    ``heard``: the first frame of the song itself (the silence an own opening may have in front is not heard)."""
    top = cue + PHRASE_BARS
    for k in range(cue + PHRASE_BARS, len(lines), PHRASE_BARS):
        if (lines[min(k + HANDOVER_BARS, len(lines) - 1)] - heard) / rate <= MAX_PLAY_S:
            top = k
    return top


def _sung_lines(work: Path | None, rec: dict | None) -> list[tuple[float, float]]:
    """``(start, end)`` in song seconds of every sung line, where the words are known."""
    try:
        words = load_words(work, rec) if work is not None else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        words = []
    out: list[list[float]] = []
    for w in words:
        if out and w["start"] - out[-1][1] < LINE_GAP_S:
            out[-1][1] = max(out[-1][1], w["end"])
        else:
            out.append([w["start"], w["end"]])
    return [(a, b) for a, b in out]


def _last_end(lines: list[int], cue: int, heard: int, rate: int, sung: list[tuple[float, float]], shift: int) -> int:
    """The bar the last song of a mix is cut on: the latest phrase end inside ``MAX_PLAY_S`` that no sung line runs
    across. When every one is inside a line, the latest phrase end."""
    ends = [k for k in range(cue + PHRASE_BARS, len(lines), PHRASE_BARS) if (lines[k] - heard) / rate <= MAX_PLAY_S]
    ends = ends or [min(cue + PHRASE_BARS, len(lines) - 1)]
    for k in reversed(ends):
        at = (lines[k] - shift) / rate
        if not any(a < at < b for a, b in sung):
            return k
    return ends[-1]


def _stems(rec: dict | None, frames: int) -> dict:
    """The song's separated parts; silence for one that is not there (the analysis failed before or after them)."""
    try:
        found = load_stems({k: Path(v) for k, v in rec["stems"]["paths"].items()}, frames)
    except MemoryError:
        raise
    except Exception:          # noqa: BLE001 -- a missing or damaged part costs the part, never the song
        found = {}
    return {k: found.get(k, np.zeros((frames, 2), np.float32)) for k in ("drums", "bass", "vocals")} | {
        "missing": not all(k in found for k in ("drums", "bass", "vocals"))}


def _gain(x: np.ndarray, rate: int) -> float:
    """To the groove mixes' one loudness, never past the peak ceiling."""
    loud = _lufs(x, rate)
    if loud is None or not np.isfinite(loud):
        return 1.0
    gain_db = min(standard_level.TARGET_LUFS - loud, PEAK_DBTP - true_peak_db(x))
    return float(10 ** (gain_db / 20))


def deck(path: Path, rec: dict | None, reason: str, *, last: bool = False, rate: int = SAMPLE_RATE,
         work: Path | None = None) -> Deck:
    """The deck of ``path`` entering with its own opening. ``rec``: its analysis, or None when there is none;
    ``work``: its work folder, for the words where they are known."""
    mix = load(path, rate)
    grid = _record_grid(rec) or measured_grid(path, mix, rate)
    starts, bpm, beats, measured = _lines(grid, len(mix) / rate)
    frames = [int(round(t * rate)) for t in starts]
    line = _line_bar(rec, len(frames))
    first = max(0, line - INTRO_BARS)                # the song bar the deck starts on
    pad = max(0, INTRO_BARS - (line - first))        # silent bars in front, when the voice starts early
    bar = int(round(beats * 60.0 / bpm * rate))
    # with silence in front, what sounds before the first downbeat (a pickup) takes the end of it: nothing is lost
    a = 0 if pad and first == 0 else frames[first]
    lead = max(0, pad * bar - (frames[first] - a))
    stems = _stems(rec, len(mix))
    gain = np.float32(_gain(mix, rate))

    def lay(x: np.ndarray) -> np.ndarray:
        return np.concatenate((np.zeros((lead, 2), np.float32), x[a:])).astype(np.float32) * gain

    pcm, vocals = lay(mix), lay(stems["vocals"])
    shift = lead - a                                  # song frame + shift = deck frame
    lines = [k * bar for k in range(pad)] + [f + shift for f in frames[first:]]
    lines = [n for n in lines if 0 <= n < len(pcm)]
    cue = INTRO_BARS
    while len(lines) < cue + 2:                       # a very short song: silence after it, so the mixer has its bars
        lines.append(lines[-1] + bar)
    if len(pcm) < lines[-1] + bar:
        tail = np.zeros((lines[-1] + bar - len(pcm), 2), np.float32)
        pcm, vocals = np.concatenate((pcm, tail)), np.concatenate((vocals, tail))
    info = {"style": "groove", "own_opening": reason if measured else f"{reason}; {NO_GRID}", "cue_bar": line,
            "pickup_frames": 0, "silent_bars": pad,
            "silent_s": round(lead / rate, 2), "song_gain_db": round(float(20 * np.log10(gain)), 2),
            "no_grid": not measured, "no_blend": not measured or stems["missing"]}
    made = Deck(name=path.stem, mix=pcm, vocals=vocals, bar_frames=lines, bpm=bpm, beats_per_bar=beats, info=info)
    bass, drums = lay(stems["bass"]), lay(stems["drums"])
    if cue + ENTRY_BASS_BARS < len(lines):
        made.entry_bass = {"start": lines[cue], "bass": bass[lines[cue]:lines[cue + ENTRY_BASS_BARS]]}
    if last:
        made.bar_frames = [*lines, len(made.mix)] if lines[-1] < len(made.mix) else lines
        if (len(made.mix) - lead) / rate > MAX_PLAY_S:            # ends on a phrase, its last bar faded out
            end = _last_end(lines, cue, lead, rate, _sung_lines(work, rec), shift)
            stop = lines[end]
            fade = np.linspace(1.0, 0.0, stop - lines[end - 1], dtype=np.float32)[:, None]
            for attr in ("mix", "vocals"):
                x = np.array(getattr(made, attr)[:stop], np.float32)
                x[lines[end - 1]:] *= fade
                setattr(made, attr, x)
            made.bar_frames = lines[:end + 1]
        made.info["played_s"] = round(len(made.mix) / rate, 2)
        return made
    occurrences = ((rec or {}).get("chorus") or {}).get("occurrences") or []
    chorus = occurrences[min(1, len(occurrences) - 1)]["end_bar"] if occurrences else None
    end = chorus if chorus is not None and chorus > line + 4 else line + EXIT_BARS
    out = min(max(cue + (end - line), cue + 1), _last_fit(lines, cue, lead, rate), len(lines) - 1)
    made.exit_bar = out
    x, y = lines[max(cue, out - EXIT_STEM_BARS)], lines[min(out + 1, len(lines) - 1)]
    made.exit_stems = {"start": x, "drums": drums[x:y], "bass": bass[x:y]}
    policy = ("cut to the longest a song plays" if out < cue + (end - line) else
              "end of a chorus" if end == chorus else "no chorus known: a fixed number of bars")
    made.info["exit"] = {"source_bar": line + out - cue, "prepared_bar": out, "style": "groove", "policy": policy}
    made.info["played_s"] = round((lines[out] - lines[0]) / rate, 2)
    return made
