"""Record block ``cues``: hot cues, memory cues, loops, mix points and fade markers.

Method (rules, extended from ``phrases.phrase_cues``):

* Every cue, loop end and mix point is a downbeat of the record's ``beat_grid``; loop lengths are counted in grid
  bars (never from the BPM), so 3/4 and irregular bars stay exact.
* A phrase is a section of ``record["sections"]``. Memory cues are the phrase starts. Hot cues A-H: track start,
  first verse, choruses and drops, first breakdown or bridge, first build, outro. A loop is 4, 8 or 16 bars
  inside one phrase; a window without singing is preferred when the vocals block says where it is.
* Without sections the block is built from the bar grid alone (8-bar phrases counted from bar 0), ``uncertain``.
* Mix points are phrase starts that do not fall inside a sung line (when vocals are known).
* Fades come from the mix level (the audio, else the waveform cache): a sustained, nearly monotone ramp of at
  least ``FADE_MIN_S`` between silence and the track's usual level. A quiet intro or a hard stop is not a fade.

Limits: the choice of points is heuristic and only as good as the grid, the sections and the vocal spans. A long
natural ring-out can be reported as a fade out; fade times are approximate (about 1 s) and are not on the grid.
Nothing here was compared with any DJ software or judged by listening.
"""
from __future__ import annotations

import numpy as np

from .. import audio_io, waveform
from .schema import status_block

LOOP_LENGTHS = (16, 8, 4)
FALLBACK_PHRASE_BARS = 8
SUNG_BAR = 0.25             # a bar with at least this sung fraction has singing in it
LINE_THROUGH = 0.5          # ... and the bar before a start this full means the line runs through the start
NO_VOCALS_SHARE = 0.1       # mean sung fraction up to which a loop is called instrumental
FADE_HOP_S = 0.5
FADE_WINDOW_S = 2.0
FADE_MIN_S = 4.0
FADE_MIN_DROP_DB = 15.0
FADE_MIN_SLOPE_S = 1.5      # time spent between -6 and -18 dB; a hard cut smoothed by the window is far quicker
FADE_PLATEAU_S = 4.0        # a fade keeps moving: under 1 dB of change over this long is a held quiet part
METHOD = ("downbeats of the beat grid; sections as phrases; vocal bar shares for loops and mix points; "
          "fades from the mix level (heuristic)")
HOT_SLOTS = "ABCDEFGH"


# ---------------------------------------------------------------- inputs
def _downbeats(grid: dict, duration: float | None) -> list[float]:
    beats = grid.get("beats") or []
    index = grid.get("downbeat_beat_index") or []
    downs = [beats[i] for i in index if 0 <= i < len(beats)] if index else list(grid.get("downbeats") or [])
    downs = [float(t) for t in downs if duration is None or t <= duration + 0.01]
    if any(b <= a for a, b in zip(downs, downs[1:])):
        raise ValueError("downbeats are not increasing")
    per_bar = int(grid.get("beats_per_bar") or 4)
    if downs and index and len(beats) >= 2 and index[len(downs) - 1] + per_bar <= len(beats):
        # the last bar is complete: add its closing bar line so loops can reach the end (same as track_view)
        k = index[len(downs) - 1] + per_bar
        end = float(beats[k]) if k < len(beats) else float(2 * beats[-1] - beats[-2])
        if duration is None or end <= duration + 0.01:
            downs.append(end)
    return downs


def _phrases(sections: list, n_downs: int) -> list[dict]:
    """``[{label, start, end}]`` in bars, clipped to the grid; bad entries are dropped."""
    out = []
    for s in sorted((s for s in sections or [] if isinstance(s, dict)), key=lambda s: s.get("start_bar", 0)):
        a, b, label = s.get("start_bar"), s.get("end_bar"), s.get("label")
        if not (isinstance(a, int) and isinstance(b, int) and isinstance(label, str)):
            continue
        a, b = max(a, out[-1]["end"] if out else 0), min(b, n_downs)
        if a < min(b, n_downs):
            out.append({"label": label, "start": a, "end": b})
    return out


def _bar_share(vocals: dict | None, n_downs: int) -> list[float] | None:
    share = (vocals or {}).get("bar_share") if isinstance(vocals, dict) else None
    if not share or len(share) < n_downs - 1:
        return None
    return [float(x) for x in share]


def _title(label: str) -> str:
    return label.replace("_", " ").capitalize()


def _mid_singing(share: list[float] | None, bar: int) -> bool:
    if share is None or bar <= 0 or bar >= len(share):
        return False
    return share[bar - 1] >= LINE_THROUGH and share[bar] >= SUNG_BAR


def _cue(downs: list[float], bar: int, name: str, reason: str) -> dict:
    return {"name": name, "time_s": round(downs[bar], 4), "bar": bar, "beat": 1, "reason": reason}


# ---------------------------------------------------------------- cues
def _hot(downs: list[float], phr: list[dict], gridonly: bool) -> list[dict]:
    wanted: list[tuple[int, int, str, str]] = [(0, 0, "Start", "first downbeat of the track")]     # (rank, bar, ...)
    if gridonly:
        for k, p in enumerate(phr[1:], 1):
            if p["start"] % 16 == 0:
                wanted.append((k, p["start"], f"Bar {p['start'] + 1}", "16-bar line counted from the first downbeat"))
    else:
        seen: dict[str, int] = {}
        ranks = {"outro": 1, "drop": 2, "chorus": 3, "verse": 4, "breakdown": 5, "bridge": 5, "build": 6}
        for p in phr:
            label = p["label"]
            kind = "break" if label in ("breakdown", "bridge") else label
            if label not in ranks:
                continue
            seen[kind] = seen.get(kind, 0) + 1
            repeats = label in ("chorus", "drop")
            if seen[kind] > 1 and not repeats:
                continue
            name = f"{_title(label)} {seen[kind]}" if repeats else _title(label)
            rank = ranks[label] if seen[kind] == 1 else 7
            why = f"start of {'' if repeats and seen[kind] > 1 else 'the first '}{label.replace('_', ' ')} section"
            wanted.append((rank, p["start"], name, why))
    chosen: dict[int, tuple[str, str]] = {}
    for _, bar, name, why in sorted(wanted, key=lambda w: (w[0], w[1])):
        if bar in chosen:
            chosen[bar] = (chosen[bar][0], f"{chosen[bar][1]}; also {why}")
        elif len(chosen) < len(HOT_SLOTS):
            chosen[bar] = (name, why)
    return [{"slot": HOT_SLOTS[i], **_cue(downs, bar, *chosen[bar])} for i, bar in enumerate(sorted(chosen))]


def _window(p: dict, n_downs: int, share: list[float] | None, max_bars: int,
            latest: bool = False) -> tuple[int, int, float | None] | None:
    """(start bar, bars, sung share) of the best loop inside one phrase: instrumental first, then longer, then
    earlier (later with ``latest``, for an outro). A loop needs its end downbeat, so it stops at the last grid bar line."""
    end = min(p["end"], n_downs - 1)
    found = []
    for size in (s for s in LOOP_LENGTHS if s <= max_bars):
        for a in range(p["start"], end - size + 1, 4):
            sung = None if share is None else float(np.mean(share[a:a + size]))
            if sung is not None and max(share[a:a + size]) >= SUNG_BAR:        # one sung bar is singing
                sung = max(sung, float(np.mean([x for x in share[a:a + size] if x >= SUNG_BAR])))
            found.append(((sung is not None and sung > NO_VOCALS_SHARE, -size, -a if latest else a), (a, size, sung)))
    return min(found, key=lambda f: f[0])[1] if found else None


def _irregular(downs: list[float], a: int, size: int) -> bool:
    lengths = np.diff(downs)
    return bool(np.any(np.abs(lengths[a:a + size] - np.median(lengths)) > 0.15 * np.median(lengths)))


def _loops(downs: list[float], phr: list[dict], share: list[float] | None, gridonly: bool) -> list[dict]:
    if not phr:
        return []
    if gridonly:
        last, span = len(downs) - 1, min(16, len(downs) - 1)
        tail = max(0, (last - span) // FALLBACK_PHRASE_BARS * FALLBACK_PHRASE_BARS)     # stay on the 8-bar lines
        targets = [("Intro loop", [({"start": 0, "end": span}, "opening bars")], 16),
                   ("Outro loop", [({"start": tail, "end": last}, "closing bars")], 16)]
    else:
        def of(label):
            return [(p, f"{label} section") for p in phr if p["label"] == label]

        # intro and outro loops always: without such a section (or one of 4 bars) the nearest phrase that fits
        targets = [("Intro loop", of("intro") + [(p, "opening phrases") for p in phr], 16),
                   ("Chorus loop", of("chorus")[:1], 8), ("Drop loop", of("drop")[:1], 8),
                   ("Breakdown loop", of("breakdown")[:1], 8),
                   ("Outro loop", of("outro")[::-1] + [(p, "closing phrases") for p in phr[::-1]], 16)]
    out, used = [], set()
    for name, candidates, cap in targets:
        got = next(((w, where) for p, where in candidates if (w := _window(p, len(downs), share, cap, name == "Outro loop"))), None)
        if got is None or got[0][:2] in used:
            continue
        (a, size, sung), where = got
        used.add((a, size))
        voice = ("vocals unknown" if sung is None else "no vocals" if sung <= NO_VOCALS_SHARE
                 else f"has vocals ({float(np.mean(share[a:a + size])):.0%} of it sung): no vocal-free window here")
        reason = f"{size} bars inside the {where}; {voice}"
        if _irregular(downs, a, size):
            reason += "; holds a bar of unusual length"
        out.append({"name": name, "start_s": round(downs[a], 4), "end_s": round(downs[a + size], 4),
                    "start_bar": a, "bars": size, "reason": reason})
    return out


def _mix_point(downs: list[float], bar: int, why: str, share: list[float] | None) -> dict:
    if share is None:
        why += "; vocals unknown"
    elif _mid_singing(share, bar):
        why += "; singing runs through this point, no phrase start without it was found"
    else:
        why += "; no sung line runs through it"
    return {"time_s": round(downs[bar], 4), "bar": bar, "reason": why}


def _mix_in(downs: list[float], phr: list[dict], share: list[float] | None) -> dict:
    early = [p["start"] for p in phr if p["start"] <= len(downs) // 4] or [0]
    bar = next((b for b in early if not _mid_singing(share, b)), early[0])
    return _mix_point(downs, bar, "first usable phrase start", share)


def _mix_out(downs: list[float], phr: list[dict], share: list[float] | None, gridonly: bool,
             fade_out: dict | None) -> dict | None:
    last = len(downs) - 1
    starts = [p["start"] for p in phr if 0 < p["start"] <= last - 4]
    if not starts:
        return None
    outro = next((p["start"] for p in phr if p["label"] == "outro" and p["start"] in starts), None)
    if outro is not None:
        order = [b for b in starts if b >= outro] + [b for b in reversed(starts) if outro > b >= last // 2]
        why = "start of the outro or the nearest phrase start to it"
    else:
        target = last - (32 if last >= 96 else 16)
        order = sorted((b for b in starts if b >= last // 2), key=lambda b: (abs(b - target), b))
        why = "phrase start near the end of the track"
    if not order:
        order = starts[::-1]
        why = "latest usable phrase start"
    if fade_out:
        order = [b for b in order if downs[b] <= fade_out["start_s"]] or order
    if gridonly:
        why = "8-bar line near the end of the track (no sections)"
    bar = next((b for b in order if not _mid_singing(share, b)), order[0])
    return _mix_point(downs, bar, why, share)


# ---------------------------------------------------------------- fades
def _smooth_db(power: np.ndarray, step_s: float) -> np.ndarray:
    """Level (dB) every ``FADE_HOP_S`` over a ``FADE_WINDOW_S`` window, from mean-square values ``step_s`` apart."""
    duration = len(power) * step_s
    times = np.arange(int(duration / FADE_HOP_S) + 1) * FADE_HOP_S
    total = np.concatenate(([0.0], np.cumsum(power, dtype=np.float64)))
    lo = np.clip(np.round((times - FADE_WINDOW_S / 2) / step_s).astype(int), 0, len(power))
    hi = np.clip(np.round((times + FADE_WINDOW_S / 2) / step_s).astype(int), 0, len(power))
    width = int(round(FADE_WINDOW_S / step_s))                   # outside the file counts as silence
    return 10 * np.log10(np.maximum((total[hi] - total[lo]) / max(width, 1), 1e-12))


def _ramp_down(level: np.ndarray, ref: float) -> tuple[int, int] | None:
    """(start, end) indices of a fade at the end of ``level``, or None."""
    audible = np.flatnonzero(level > ref - 30.0)
    if not len(audible):
        return None
    end = int(audible[-1])
    start, top = end, level[end]
    while start > 0 and top < ref - 2.0 and level[start - 1] >= top - 1.5:
        start -= 1
        top = max(top, level[start])
    seg = level[start:end + 1]
    if (end - start) * FADE_HOP_S < FADE_MIN_S or top < ref - 6.0 or top - level[end] < FADE_MIN_DROP_DB:
        return None
    slope = np.count_nonzero((seg <= top - 6.0) & (seg >= top - 18.0)) * FADE_HOP_S
    if slope < FADE_MIN_SLOPE_S:
        return None
    hops = int(FADE_PLATEAU_S / FADE_HOP_S)
    low = seg[seg <= top - 4.0]                              # below the usual level a fade never holds still
    if len(low) > hops and np.any(np.abs(low[hops:] - low[:-hops]) < 1.0):
        return None
    return (start, end)


def find_fades(power: np.ndarray, step_s: float) -> tuple[dict | None, dict | None]:
    """(fade_in, fade_out) from the mix's mean-square values taken every ``step_s`` seconds."""
    power = np.asarray(power, np.float64)
    if len(power) * step_s < 3 * FADE_MIN_S:
        return None, None
    level = _smooth_db(power, step_s)
    ref = float(np.percentile(level, 75))
    if ref <= -70.0:
        return None, None
    duration = len(power) * step_s
    out: list[dict | None] = []
    for flip in (True, False):
        found = _ramp_down(level[::-1] if flip else level, ref)
        if found is None:
            out.append(None)
            continue
        a, b = (len(level) - 1 - found[1], len(level) - 1 - found[0]) if flip else found
        word = "rises" if flip else "falls"
        span = round(min(a * FADE_HOP_S, duration), 3), round(min(b * FADE_HOP_S, duration), 3)
        out.append({"start_s": span[0], "end_s": span[1],
                    "reason": f"mix level {word} steadily for {span[1] - span[0]:.0f} s"})
    return out[0], out[1]


def _level_from_audio(path) -> tuple[np.ndarray, float]:
    rate = 8000                                             # level only: a low rate is enough and quick
    x = audio_io.load(path, rate)
    block = rate // 20
    n = len(x) // block
    power = np.mean(np.square(x[:n * block], dtype=np.float64), axis=1).reshape(n, block).mean(axis=1)
    return power, block / rate


def _level_from_waveform(rec: dict) -> tuple[np.ndarray, float]:
    lvl = rec["levels"]["detail"]
    q = waveform.decode_level(rec, "detail").astype(np.float64) / 255.0
    amp = q[:, 0::2] ** (1.0 / float(rec.get("gamma", 0.6))) * float(rec.get("scale", 1.0))      # band RMS
    return np.sum(amp ** 2, axis=1), 1.0 / float(lvl["cols_per_s"])


def _fades(ctx) -> tuple[dict | None, dict | None, str | None]:
    path = getattr(ctx, "audio_path", None)
    if path is not None:
        try:
            return (*find_fades(*_level_from_audio(path)), None)
        except Exception:                                   # fall back to the waveform cache
            pass
    rec = (getattr(ctx, "caches", None) or {}).get("waveform")
    if rec:
        try:
            return (*find_fades(*_level_from_waveform(rec)), None)
        except Exception:
            pass
    return None, None, "no readable audio or waveform: fades not checked"


# ---------------------------------------------------------------- block
def _duration(ctx) -> float | None:
    caches = getattr(ctx, "caches", None) or {}
    for value in (((caches.get("analysis") or {}).get("source") or {}).get("duration_s"),
                  (caches.get("waveform") or {}).get("duration_s")):
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    return None


def _build(ctx, beat_grid: dict, sections: list, vocals: dict | None) -> dict:
    downs = _downbeats(beat_grid, _duration(ctx))
    if len(downs) < 2:
        return status_block("not_run", "the beat grid has fewer than two downbeats")
    phr = _phrases(sections, len(downs))
    gridonly = not phr
    if gridonly:
        phr = [{"label": "phrase", "start": a, "end": min(a + FALLBACK_PHRASE_BARS, len(downs) - 1)}
               for a in range(0, len(downs) - 1, FALLBACK_PHRASE_BARS)]
    share = _bar_share(vocals, len(downs))
    fade_in, fade_out, fade_note = _fades(ctx)
    memory = [_cue(downs, p["start"], f"Bar {p['start'] + 1}" if gridonly else _title(p["label"]),
                   "8-bar line counted from the first downbeat" if gridonly else
                   f"phrase start ({p['label'].replace('_', ' ')})") for p in phr]
    notes = []
    if gridonly:
        notes.append("no sections: phrases are assumed to be 8 bars from the first downbeat")
    if share is None:
        notes.append("no vocal information: loops and mix points may cut into singing")
    if fade_note:
        notes.append(fade_note)
    return {"status": "uncertain" if gridonly else "ok",
            "reason": "; ".join(notes) or "cues placed on the bar grid from the sections and vocals",
            "hot": _hot(downs, phr, gridonly), "memory": memory, "loops": _loops(downs, phr, share, gridonly),
            "mix_in": _mix_in(downs, phr, share), "mix_out": _mix_out(downs, phr, share, gridonly, fade_out),
            "fade_in": fade_in, "fade_out": fade_out, "method": METHOD}


def build(ctx, *, beat_grid: dict, sections: list, vocals: dict | None) -> dict:
    """The ``cues`` block. ``beat_grid`` and ``vocals`` may be status blocks; ``sections`` may be empty."""
    if not isinstance(beat_grid, dict) or not beat_grid.get("beats"):
        return status_block("not_run", "no beat grid: cues need bar lines (beat_grid)")
    try:
        return _build(ctx, beat_grid, sections, vocals)
    except Exception:                                       # the text can quote a path: not copied
        return status_block("failed", "cue placement failed on malformed grid, sections or vocals")
