"""Chords per beat and a key track, from the non-vocal stems. Heuristic scores, not probabilities.

Chords. Method: log-compressed CQT chroma (non-vocal, non-drum stems) and a bass chroma, one vector
per beat of the track's grid. Each beat scores 60 states (12 roots x maj, min, 7, m7, maj7, with
overtones in the templates) by cosine similarity plus a bass-note bonus, against a flat "N" (no
chord) score. A Viterbi path picks the sequence; a chord change costs more off the strong beats.
``confidence`` is the margin to the best chord on another root or mode, scaled to 0-1.

Key. Method: per bar, a profile correlation over the 8 bars around it plus a chord-function fit (how
well this bar's chords act as I, IV, V, vi ... of each key, the tonic counting most, which is what
splits relative major from minor). A Viterbi path over the 24 keys gives key changes.

Limits: trust the root and major/minor only. The seventh label is weak: on GuitarSet's tuning players
it found 28% of sevenths and was right 25% of the time it said one; no setting tried passed 25%.
Sus, dim, add and slash chords come out as the nearest of the five qualities; a riff or
unison passage with no thirds has no true major/minor and is decoded anyway; separation bleed from
the vocal enters the chroma; one tuning per song; the grid must be right (a wrong beat smears two
chords). A modal or tonally ambiguous song gets one of the 24 keys regardless: read ``margin``.

Measured on data not used for tuning (validate.py). GuitarSet players 03-05, solo guitar: root 71 %,
major/minor 69 %, key 72 % against 47 % for the song-wide Krumhansl key. Tiny AAM, synthetic: root 99 %,
major/minor 95 %, but key only 30 % against Krumhansl's 50 % (49 % of bars), in songs that change key
every few bars: fast key changes are a weak spot. The tuning players scored much higher (88 %, 80 %,
91 %), so expect the lower numbers. Five of the set's songs against user-submitted chord sheets: 88 % of
bars hold a chord in the sheet (chance 23 %), key right on 4 of 5 (Krumhansl 3 of 5). No beat-aligned
chord truth exists for the set's songs.
"""
from __future__ import annotations

import numpy as np
import librosa

from ..setplan import camelot_code

ROOTS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
QUALITIES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11)}
MINOR_QUALITIES = ("m", "m7")
SR = 22050
HOP = 1024
PARTIALS = 4            # overtones in each chord template
PARTIAL_DECAY = 0.6     # weight of each overtone against the one below
LOG_GAMMA = 10.0        # chroma compression, log(1 + gamma * x)
BASS_BONUS = 0.10       # score added when the bass plays the chord's root
SEVENTH_PENALTY = 0.08  # a triad wins a tie: four notes fit noise better than three
NO_CHORD_SCORE = 0.55   # below this cosine a beat is "N"
SILENT_DB = -35.0       # beat level under the song's 95th percentile that counts as no harmony
CHANGE_COST = {"downbeat": 0.12, "half": 0.22, "other": 0.4}   # score given up to change chord
MARGIN_FULL = 0.15      # margin to the best rival that reads as confidence 1.0
KEY_WINDOW_BARS = 8     # bars of chroma behind each bar's profile correlation
KEY_CHANGE_COST = 4.0   # evidence needed to accept a key change, in per-bar score units
CHORD_FIT_WEIGHT = 1.0

# Albrecht & Shanahan (2013) corpus profiles, index 0 = tonic.
_MAJOR = np.array([.238, .006, .111, .006, .137, .094, .016, .214, .009, .080, .008, .081])
_MINOR = np.array([.220, .006, .104, .123, .019, .103, .012, .214, .062, .022, .061, .052])
# (scale degree of the chord root, is minor) -> how strongly it says "this key", an estimate.
_FIT_MAJOR = {(0, False): 1.0, (7, False): .7, (5, False): .6, (9, True): .4, (2, True): .3, (4, True): .2}
_FIT_MINOR = {(0, True): 1.0, (7, False): .7, (5, True): .5, (8, False): .45, (10, False): .45,
              (3, False): .4, (7, True): .4}
_OFF_KEY = -0.4


def _template(root: int, intervals: tuple[int, ...]) -> np.ndarray:
    t = np.zeros(12)
    for iv in intervals:
        for h in range(1, PARTIALS + 1):
            t[(root + iv + int(round(12 * np.log2(h)))) % 12] += PARTIAL_DECAY ** (h - 1)
    return t / np.linalg.norm(t)


STATES = [(r, q) for r in range(12) for q in QUALITIES]
NO_CHORD = len(STATES)
_TEMPLATES = np.stack([_template(r, QUALITIES[q]) for r, q in STATES])
_ROOT_OF = np.array([r for r, _ in STATES])
_MINOR_OF = np.array([q in MINOR_QUALITIES for _, q in STATES])
_SEVENTH_OF = np.array([q not in ("", "m") for _, q in STATES])


def chord_name(state: int) -> str:
    if state == NO_CHORD:
        return "N"
    r, q = STATES[state]
    return ROOTS[r] + q


def chord_pcs(state: int) -> tuple[int, ...]:
    """Pitch classes of a chord state; empty for N."""
    if state == NO_CHORD:
        return ()
    r, q = STATES[state]
    return tuple((r + i) % 12 for i in QUALITIES[q])


def beat_median(frames: np.ndarray, beats: np.ndarray, end_s: float, hop: int = HOP, sr: int = SR) -> np.ndarray:
    """Median of a (bins, frames) array over each beat; output (bins, n_beats)."""
    edges = np.minimum(librosa.time_to_frames(np.append(beats, end_s), sr=sr, hop_length=hop), frames.shape[1])
    out = np.zeros((frames.shape[0], len(beats)))
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        if a < frames.shape[1]:
            out[:, i] = np.median(frames[:, a:max(b, a + 1)], axis=1)
    return out


def beat_chroma(harmonic: np.ndarray, bass: np.ndarray | None, beats: np.ndarray, end_s: float) -> dict:
    """Beat-synchronous chroma of mono audio at ``SR``. ``bass`` None: the low band of ``harmonic``."""
    tuning = librosa.estimate_tuning(y=harmonic, sr=SR)
    low = harmonic if bass is None else bass
    c = librosa.feature.chroma_cqt(y=harmonic, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C3"),
                                   n_octaves=4, bins_per_octave=36, norm=None, threshold=0.0, tuning=tuning)
    b = librosa.feature.chroma_cqt(y=low, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C1"),
                                   n_octaves=3, bins_per_octave=36, norm=None, threshold=0.0, tuning=tuning)
    c = beat_median(c, beats, end_s)
    b = beat_median(b, beats, end_s)
    level = c.sum(axis=0)
    level_db = 20 * np.log10(level / (np.percentile(level, 95) + 1e-12) + 1e-9)
    treble = np.log1p(LOG_GAMMA * c / (c.max() + 1e-12))
    return {"treble": treble, "bass": b / (b.max(axis=0, keepdims=True) + 1e-9), "level_db": level_db}


def state_scores(treble: np.ndarray, bass: np.ndarray, level_db: np.ndarray) -> np.ndarray:
    """(61, n_beats) score of each chord state on each beat."""
    unit = treble / (np.linalg.norm(treble, axis=0, keepdims=True) + 1e-9)
    s = _TEMPLATES @ unit + BASS_BONUS * bass[_ROOT_OF] - SEVENTH_PENALTY * _SEVENTH_OF[:, None]
    no_chord = np.full(s.shape[1], NO_CHORD_SCORE)
    no_chord[level_db < SILENT_DB] = 10.0
    return np.vstack([s, no_chord])


def viterbi(scores: np.ndarray, change_cost: np.ndarray) -> np.ndarray:
    """Best state path; moving into step t costs ``change_cost[t]``. Uniform moves: O(states x steps)."""
    n, t = scores.shape
    delta = scores[:, 0].copy()
    back = np.zeros((n, t), dtype=np.int32)
    for i in range(1, t):
        best = int(np.argmax(delta))
        move = delta[best] - change_cost[i]
        stay = delta >= move
        back[:, i] = np.where(stay, np.arange(n), best)
        delta = np.where(stay, delta, move) + scores[:, i]
    path = np.zeros(t, dtype=np.int32)
    path[-1] = int(np.argmax(delta))
    for i in range(t - 1, 0, -1):
        path[i - 1] = back[path[i], i]
    return path


def _margins(scores: np.ndarray, path: np.ndarray) -> np.ndarray:
    """Per beat: chosen state's score minus the best state that differs in root or mode."""
    out = np.zeros(len(path))
    chords = scores[:NO_CHORD]
    for i, st in enumerate(path):
        if st == NO_CHORD:
            out[i] = scores[st, i] - chords[:, i].max()
        else:
            rival = (_ROOT_OF != _ROOT_OF[st]) | (_MINOR_OF != _MINOR_OF[st])
            out[i] = scores[st, i] - chords[rival, i].max()
    return out


def decode_chords(chroma: dict, beat_position: np.ndarray, beats_per_bar: int) -> dict:
    """``beat_position``: beat index inside its bar, 0 = downbeat. Returns states and margins per beat."""
    scores = state_scores(chroma["treble"], chroma["bass"], chroma["level_db"])
    pos = np.asarray(beat_position)
    half = beats_per_bar // 2 if beats_per_bar % 2 == 0 else -1
    cost = np.where(pos == 0, CHANGE_COST["downbeat"],
                    np.where(pos == half, CHANGE_COST["half"], CHANGE_COST["other"]))
    path = viterbi(scores, cost)
    return {"states": path, "margin": _margins(scores, path)}


def chord_segments(states: np.ndarray, margin: np.ndarray, beats: np.ndarray, end_s: float,
                   bars_of_beat: np.ndarray) -> list[dict]:
    """Runs of equal chord: times, bar, name, confidence (0-1, heuristic, not a probability)."""
    out = []
    edges = np.append(beats, end_s)
    change = np.flatnonzero(np.diff(states)) + 1
    for a, b in zip(np.r_[0, change], np.r_[change, len(states)]):
        out.append({"start_s": round(float(edges[a]), 3), "end_s": round(float(edges[b]), 3),
                    "bar": int(bars_of_beat[a]), "beats": int(b - a), "chord": chord_name(int(states[a])),
                    "confidence": round(float(np.clip(margin[a:b].mean() / MARGIN_FULL, 0, 1)), 3)})
    return out


def bar_chords(states: np.ndarray, bars_of_beat: np.ndarray) -> list[str]:
    """Longest-held chord of each bar, list index = bar number."""
    out = []
    for b in range(int(bars_of_beat.max()) + 1):
        here = states[bars_of_beat == b]
        out.append(chord_name(int(np.bincount(here).argmax())) if here.size else "N")
    return out


def _key_fit_matrix() -> np.ndarray:
    """(24 keys, 61 chord states) fit; keys are 0-11 major, 12-23 minor; N is 0."""
    m = np.zeros((24, NO_CHORD + 1))
    for k in range(12):
        for s, (r, q) in enumerate(STATES):
            d, minor = (r - k) % 12, q in MINOR_QUALITIES
            m[k, s] = _FIT_MAJOR.get((d, minor), _OFF_KEY)
            m[12 + k, s] = _FIT_MINOR.get((d, minor), _OFF_KEY)
    return m


_KEY_FIT = _key_fit_matrix()
_PROFILES = np.stack([np.roll(_MAJOR, k) for k in range(12)] + [np.roll(_MINOR, k) for k in range(12)])
_PROFILES = _PROFILES - _PROFILES.mean(axis=1, keepdims=True)
_PROFILES /= np.linalg.norm(_PROFILES, axis=1, keepdims=True)


def key_name(k: int) -> str:
    return f"{ROOTS[k % 12]} {'minor' if k >= 12 else 'major'}"


def key_camelot(k: int) -> str:
    return camelot_code(k % 12, "minor" if k >= 12 else "major")


def key_evidence(chroma: dict, states: np.ndarray, bars_of_beat: np.ndarray) -> np.ndarray:
    """(24, n_bars) evidence: windowed chroma-profile correlation + chord-function fit per bar."""
    n_bars = int(bars_of_beat.max()) + 1
    bar_c = np.zeros((12, n_bars))
    fit = np.zeros((24, n_bars))
    combined = chroma["treble"] + chroma["bass"]
    heard = chroma["level_db"] >= SILENT_DB
    for b in range(n_bars):
        sel = bars_of_beat == b
        if sel.any():
            bar_c[:, b] = (combined[:, sel] * heard[sel]).sum(axis=1)
            fit[:, b] = _KEY_FIT[:, states[sel]].mean(axis=1)
    half = KEY_WINDOW_BARS // 2
    ev = np.zeros((24, n_bars))
    for b in range(n_bars):
        w = bar_c[:, max(0, b - half):b + half].sum(axis=1)
        w = w - w.mean()
        nrm = np.linalg.norm(w)
        if nrm > 1e-9:
            ev[:, b] = _PROFILES @ (w / nrm)
    return ev + CHORD_FIT_WEIGHT * fit


def decode_key(chroma: dict, states: np.ndarray, bars_of_beat: np.ndarray) -> dict:
    """Key track over bars. ``margin``: mean per-bar evidence of the song key over its best rival;
    ``relative_margin``: the same against the relative major/minor only. Both heuristic numbers."""
    ev = key_evidence(chroma, states, bars_of_beat)
    path = viterbi(ev, np.full(ev.shape[1], KEY_CHANGE_COST))
    main = int(np.bincount(path, minlength=24).argmax())
    relative = (main + 9) % 12 + 12 if main < 12 else (main - 12 + 3) % 12
    sel = path == main
    totals = ev[:, sel].mean(axis=1)
    change = np.flatnonzero(np.diff(path)) + 1
    segments = [{"start_bar": int(a), "end_bar": int(b), "key": key_name(int(path[a])), "camelot": key_camelot(int(path[a]))}
                for a, b in zip(np.r_[0, change], np.r_[change, len(path)])]
    return {"key": key_name(main), "camelot": key_camelot(main), "tonic_pc": main % 12,
            "mode": "minor" if main >= 12 else "major",
            "margin": round(float(totals[main] - np.delete(totals, main).max()), 3),
            "relative_margin": round(float(totals[main] - totals[relative]), 3),
            "relative": key_name(relative), "segments": segments, "key_changes": len(segments) - 1,
            "bar_share": round(float(sel.mean()), 3)}
