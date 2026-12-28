"""Is each fault really in its file at the stated strength, and is a clean file clean? Measured from the signals."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

from . import planted
from .planted import RATE


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if len(x) else 0.0


def _db(a: float, b: float) -> float:
    return float(20 * np.log10(max(a, 1e-12) / max(b, 1e-12)))


def lag_s(faulty: np.ndarray, twin: np.ndarray, start_s: float, seconds: float = 8.0) -> float:
    """How much later the song is in ``faulty`` than in ``twin``: the best match of 8 s of the twin from ``start_s``."""
    a = int(start_s * RATE)
    probe = twin[a:a + int(seconds * RATE)]
    hay = faulty[a:a + len(probe) + int(3.0 * RATE)]
    hit = fftconvolve(hay, probe[::-1], mode="valid")
    return float(np.argmax(hit)) / RATE


def onsets_off_grid_ms(mono: np.ndarray, bpm: float, beats: int) -> float:
    """The worst distance of a kick's start from its beat line, over the first ``beats`` beats."""
    low = sosfiltfilt(butter(4, 200, "low", fs=RATE, output="sos"), mono)
    worst = 0.0
    for i in range(beats):
        line = planted.LEAD_S + i * 60.0 / bpm
        a = max(int((line - 0.008) * RATE), 0)
        part = np.abs(low[a:int((line + 0.040) * RATE)])
        rise = np.argmax(part > 0.25 * part.max())
        worst = max(worst, abs((a + rise) / RATE - line) * 1000)
    return worst


def measure(spec: planted.Spec, voice: list[np.ndarray]) -> dict:
    """The measured facts of one file and ``ok``: whether they are what was asked for."""
    got, twin = planted.render(spec, voice), planted.render(spec, voice, faulty=False)
    x, y = planted.mix(got), planted.mix(twin)
    out: dict = {"name": spec.name, "fault": spec.fault, "strength": spec.strength}
    if spec.fault is None:
        phrase = y[int(twin["switch_s"] * RATE):]
        voiced = twin["layers"]["voice"]
        at, seconds = twin["phrase"]
        said = voiced[int(at * RATE):int((at + seconds) * RATE)]
        # on the drums alone: in the full mix a bass note or a voice can be taken for the kick's start (27 Dec 2026)
        out["kick_off_ms"] = round(onsets_off_grid_ms(got["layers"]["drums"], spec.bpm, spec.intro_bars * 4 + 16), 1)
        out["phrase_end_db"] = round(_db(_rms(said[-int(0.04 * RATE):]), _rms(said)), 1)
        out["ok"] = bool(np.array_equal(x, y) and not got["layers"]["extra"].any() and out["kick_off_ms"] < 5
                         and out["phrase_end_db"] < -20 and len(phrase))
    elif spec.fault in ("off_beat", "wrong_bar"):
        want = (planted.OFF_BEAT_S[spec.strength] if spec.fault == "off_beat"
                else planted.LATE_BEATS[spec.strength] * 60.0 / spec.bpm)
        out["late_ms"] = round(1000 * lag_s(x, y, twin["switch_s"]), 1)
        out["asked_ms"] = round(1000 * want, 1)
        out["ok"] = abs(out["late_ms"] - out["asked_ms"]) <= 1.0
    else:
        diff = x.astype(np.float64) - y
        where = np.flatnonzero(np.abs(diff) > 1e-5)
        if not len(where):
            return out | {"ok": False}
        a, b = where[0], where[-1] + 1
        out["from_s"], out["seconds"] = round(a / RATE, 2), round((b - a) / RATE, 2)
        out["bar"] = int((a / RATE - planted.LEAD_S + 0.02) / got["bar_s"]) + 1
        if spec.fault == "cut_word":
            at, seconds = twin["phrase"]
            said = twin["layers"]["voice"][int(at * RATE):int((at + seconds) * RATE)]
            gone = twin["layers"]["voice"][a:b]
            speech_end = int((at + seconds - planted.PAUSE_S) * RATE)
            removed = (speech_end - a) / RATE
            out["speech_removed_ms"] = round(1000 * removed)
            out["removed_db"] = round(_db(_rms(diff[a:max(speech_end, a + 1)]), _rms(said)), 1)
            enough = removed >= 0.25 if spec.strength == "clear" else 0.090 <= removed <= 0.110
            out["ok"] = bool(enough and out["removed_db"] > -20 and len(gone))
        else:
            layer = "chords" if spec.fault == "key_clash" else "bass"
            asked = (planted.KEY_DB if spec.fault == "key_clash" else planted.BASS_DB)[spec.strength]
            added = got["layers"]["extra"][a:b]
            real = got["layers"][layer][a:b]
            # level while each line is sounding: the added bass plays shorter notes than the real one
            out["level_db"] = round(_db(_rms(diff[a:b][np.abs(added) > 1e-5]), _rms(real[np.abs(real) > 1e-5])), 1)
            out["asked_db"] = asked
            out["residual_db"] = round(_db(_rms(diff[a:b] - added), _rms(added)), 1)
            out["ok"] = bool(abs(out["level_db"] - asked) <= 1.0 and out["residual_db"] < -40
                             and out["bar"] == got["fault_bar"])
    out.setdefault("bar", got["fault_bar"])
    out["ok"] = bool(out["ok"])
    return out
