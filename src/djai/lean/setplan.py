"""Set planning: per-song key/energy profiles and a song order for a DJ set.

DJ rules encoded here (user requirements, playlist #24 work):

* **BPM is a hard constraint.** Adjacent songs are blendable only when their
  tempos are at most ``MAX_BPM_GAP`` (10) BPM apart; the mixer meets at the
  midpoint (``mix.plan``). Half/double time counts as compatible (83 vs 166 has
  a gap of 0 in the doubled frame): ``mix.plan`` blends such a pair in the fast
  song's frame (``mix.tempo_frames``: one slow bar = two fast bars). Direct joins
  are preferred (half/double pairs score ``HALF_DOUBLE_PENALTY`` lower).
* **Every client song plays** (DJAI-064): a joint the blend cannot handle (more
  than ``MAX_BPM_GAP`` apart in every relation, or half/double time across
  meters) is not a reason to leave a song out. It becomes a *tempo cut*
  (``mix.plan(allow_cuts=True)``: echo-out + filter sweep on the outgoing song's
  last bars, then a clean cut on the one into the incoming intro, no two beats
  ever playing together). Cuts cost ``BREAK_PENALTY`` each, so the planner uses
  the fewest the songs allow; each one is listed in ``tempo_cuts`` with a
  plain-language note for the client (``client_notes``).
* **Order is reasoned** (``reason.setlogic``): every pairing costs named terms, each
  with its source and reason: tempo step, measured chord clash when trusted, energy
  role, word link. The plan's ``reasons`` holds them per pairing with one plain
  sentence, the worst pair and what could not be avoided.
* **Key** alone never decides the order: it is reported per joint, and only
  ``mix`` and the critics act on it.
* **Energy** usually builds from low to high with the highest song last;
  the customer's two choices are ``energy_shape`` ``build`` (low to high, ends on a peak) and
  ``descend`` (high to low); both order by energy and BPM together. The other shapes
  (``start_high``, ``peak_end``, ``low_end``, ``peak_middle``, ``as_given``) stay for the
  command line and the reasoning/critic code. Fixed ``start``/``end`` songs are supported.
  Adjacent songs may not drop energy by more than ``max_energy_drop`` (default
  ``MAX_ENERGY_DROP``) nor jump by more than ``max_energy_jump`` against the
  shape's direction (mirrored for ``descend``); a violating joint costs
  ``ENERGY_RULE_PENALTY`` + ``ENERGY_RULE_SLOPE`` x excess, so it is used only when the BPM limit
  leaves no other chain, and it is reported in ``energy_violations``.
* Song energy comes from ``djai.lean.energy`` (stem/mix descriptors fitted to
  published energy values, optional online lookup when the audio estimate is
  unsure). The older ``estimate_energy`` heuristic is kept as
  ``energy_heuristic`` for comparison.

Everything here is heuristic. The key estimate scores tuning-corrected chroma,
bass and triads with weights fitted on labelled audio (``analysis.key_model``);
its "confidence" is only the lead of the best key over the second; the energy scores are
regressions/weighted sums of audio descriptors, not probabilities or
perceptual measurements.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import random
import subprocess
from pathlib import Path

import numpy as np

from . import energy as en
from . import timbre
from .audio_io import to_mono

log = logging.getLogger("djai.lean.setplan")     # not __name__: under python -m that is __main__

ANALYSIS_RATE = 22050          # all profile analysis runs at 22.05 kHz mono
MAX_BPM_GAP = 10.0             # blend limit (mix.plan max_tempo_gap_bpm)
MAX_ENERGY_DROP = 0.10         # build: next song may be at most this much less energetic (energy MAE ~0.08)
ENERGY_NOISE = 0.08            # energy.py: nested leave-one-out mean absolute error
MAX_ENERGY_JUMP = 0.25         # build: ... and at most this much more energetic
ENERGY_RULE_PENALTY = 5.0      # per violating joint (+ ENERGY_RULE_SLOPE x excess); BPM breaks cost 100
ENERGY_RULE_SLOPE = 110.0      # so a 0.5 drop (calm song after a peak) costs 5 + 55: a calm song
                               # straight after a peak (DJAI-071) outweighs a tidier rank order
PROFILE_VERSION = 2            # 2: fitted key estimate (DJAI-491); older cached keys are measured again
TUNING_GAP_CENTS = 25.0        # two songs tuned this far apart sound out of tune together, whatever their keys say (18 against the
                               # rest: 38 cents). A first line, not heard yet
KEY_SURE_MARGIN = 0.2          # key confidence from which a key relation counts in full
PITCHES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")

# Key profiles, index 0 = tonic. Krumhansl & Kessler (1982) probe-tone ratings;
# Temperley (1999, "What's key for key?") revised profiles.
KEY_PROFILES = {
    "krumhansl": (
        np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]),
        np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]),
    ),
    "temperley": (
        np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0]),
        np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0]),
    ),
}

# ---------------------------------------------------------------- Camelot

def camelot_code(tonic_pc: int, mode: str) -> str:
    """Camelot code of a key: C major = 8B, A minor = 8A, G major = 9B ..."""
    pc = int(tonic_pc) % 12
    if mode == "minor":
        pc = (pc + 3) % 12              # relative major shares the number
    num = (8 + 7 * pc) % 12 or 12
    return f"{num}{'A' if mode == 'minor' else 'B'}"


def parse_camelot(code) -> tuple[int, str]:
    if isinstance(code, (tuple, list)):
        return int(code[0]), str(code[1]).upper()
    s = str(code).strip().upper()
    num, letter = int(s[:-1]), s[-1]
    if not 1 <= num <= 12 or letter not in "AB":
        raise ValueError(f"not a Camelot code: {code!r}")
    return num, letter


def camelot_distance(a, b) -> int:
    """Steps on the Camelot wheel: circular number distance (0..6) plus 1 when
    the letter (minor A / major B) differs. same = 0, ±1 or relative = 1,
    diagonal (±1 and A/B switch) = 2, ..."""
    (na, la), (nb, lb) = parse_camelot(a), parse_camelot(b)
    d = abs(na - nb) % 12
    return min(d, 12 - d) + (la != lb)


def tuning_apart(a, b) -> float | None:
    """Cents between two tunings (0 to 50: a tuning is known within a semitone only); None when one was not measured."""
    if a is None or b is None:
        return None
    apart = abs(float(a) - float(b)) % 100.0
    return round(min(apart, 100.0 - apart), 1)


def camelot_relation(a, b) -> str:
    """'same', 'adjacent' (±1, same letter), 'relative' (same number, A<->B),
    'diagonal' (±1 with A<->B), otherwise 'clash+N' (N wheel steps)."""
    (na, la), (nb, lb) = parse_camelot(a), parse_camelot(b)
    d = abs(na - nb) % 12
    d = min(d, 12 - d)
    if d == 0:
        return "same" if la == lb else "relative"
    if d == 1:
        return "adjacent" if la == lb else "diagonal"
    return f"clash+{camelot_distance(a, b)}"


KEY_RELATION_SCORE = {"same": 1.0, "adjacent": 0.85, "relative": 0.8, "diagonal": 0.4}


# ---------------------------------------------------------------- audio helpers

# ---------------------------------------------------------------- key

def estimate_key(stems_or_mix, rate: int, *, profile: str = "fitted",
                 hop_length: int = 2048) -> dict:
    """Estimate the global key.

    ``stems_or_mix``: either a dict of stems (``other`` + ``bass`` are summed
    when present: the harmonic stems, without drums and vocal vibrato) or a mix
    array (frames,) / (frames, channels).

    ``profile="fitted"`` (default) is ``analysis.key_model``: tuning-corrected
    peak chroma, bass chroma and triad votes scored by weights fitted on openly
    licensed labelled audio. ``"krumhansl"`` and ``"temperley"`` keep the older
    CQT chroma x key-profile correlation (``hop_length`` applies to it only).

    ``confidence`` = how far the best key is ahead of the second (0-1). It is a
    heuristic margin, not a probability. ``mode_certain`` is False when the
    material does not behave like a major or minor scale; the tonic is then the
    useful part of the answer.
    """
    if isinstance(stems_or_mix, dict):
        parts = [stems_or_mix[k] for k in ("other", "bass") if k in stems_or_mix]
        if not parts:
            parts = list(stems_or_mix.values())
        n = min(len(p) for p in parts)
        y = sum(to_mono(p)[:n] for p in parts)
    else:
        y = to_mono(stems_or_mix)
    y = en.to_rate(np.asarray(y, np.float32), rate)
    if profile == "fitted":
        return _fitted_key(y)
    return _profile_key(y, profile, hop_length)


def _silent_key() -> dict:
    return {"key": None, "tonic": None, "mode": None, "camelot": None, "confidence": 0.0,
            "correlation": 0.0, "runner_up": None, "method": "silent input"}


def _key_result(best: tuple, second: tuple, confidence: float, vec: np.ndarray, method: str) -> dict:
    """The shared return shape; ``best`` and ``second`` are (correlation, tonic, mode)."""
    (r1, t1, m1), (r2, t2, m2) = best, second
    return {"key": f"{PITCHES[t1]} {m1}", "tonic": PITCHES[t1], "mode": m1,
            "camelot": camelot_code(t1, m1), "confidence": round(confidence, 4),
            "correlation": round(r1, 4),
            "runner_up": {"key": f"{PITCHES[t2]} {m2}", "camelot": camelot_code(t2, m2),
                          "correlation": round(r2, 4)},
            "chroma": [round(float(v), 4) for v in vec / vec.max()],
            "method": method}


def _fitted_key(y: np.ndarray) -> dict:
    from .analysis import key_model as km      # deferred: scipy filters load only for key detection

    if not np.any(np.abs(y) > 1e-6):
        return _silent_key()
    blocks = km.blocks_of(km.spectral_peaks(y))
    summary = km.pool(blocks)
    if summary is None:
        return _silent_key()
    share = km.softmax(km.key_scores(summary)).ravel()
    order = np.argsort(-share)
    vec = summary["chroma"] + 0.6 * summary["bass"]
    major, minor = KEY_PROFILES["krumhansl"]
    picks = []
    for i in order[:2]:
        t, mode = int(i % 12), ("major" if i < 12 else "minor")
        r = float(np.corrcoef(vec, np.roll(major if mode == "major" else minor, t))[0, 1])
        picks.append((r, t, mode))
    out = _key_result(picks[0], picks[1], float(share[order[0]] - share[order[1]]), vec,
                      "tuning-corrected peak chroma, bass chroma and triad votes x fitted weights "
                      "(analysis.key_model); confidence = best-minus-second margin (heuristic)")
    evidence = km.mode_evidence(summary, blocks, picks[0][1], picks[0][2])
    out.update({"tuning_cents": round(float(blocks["tuning_cents"]), 1),
                "mode_certain": evidence["certain"], "mode_evidence": evidence})
    return out


def _profile_key(y: np.ndarray, profile: str, hop_length: int) -> dict:
    import librosa     # deferred: librosa is heavy, only key detection needs it

    chroma = librosa.feature.chroma_cqt(y=y, sr=ANALYSIS_RATE, hop_length=max(512, hop_length),
                                        bins_per_octave=36, norm=None)
    vec = chroma.sum(axis=1)
    if not np.any(vec > 0):
        return _silent_key()
    major, minor = KEY_PROFILES[profile]
    scores = []
    for mode, prof in (("major", major), ("minor", minor)):
        for t in range(12):
            scores.append((float(np.corrcoef(vec, np.roll(prof, t))[0, 1]), t, mode))
    scores.sort(key=lambda s: -s[0])
    return _key_result(scores[0], scores[1], scores[0][0] - scores[1][0], vec,
                       f"chroma_cqt (36 bins/oct, hop {max(512, hop_length)}) x {profile} profiles; "
                       "confidence = best-minus-second correlation margin (heuristic)")


# ---------------------------------------------------------------- energy

# Fixed normalisation ranges (component value -> 0..1, clipped). Fixed rather than
# set-relative so a song's score does not change with the rest of the playlist.
ENERGY_RANGES = {
    "loudness_lufs": (-20.0, -8.0),     # integrated loudness of the played section
    "onset_rate": (1.0, 7.0),           # drum-stem onsets per second
    "centroid_hz": (1500.0, 2900.0),    # RMS-weighted mean spectral centroid of the mix
    "bpm": (80.0, 130.0),               # grid tempo (half-time feel not modelled)
    "chorus_lift_db": (0.0, 5.0),       # median chorus bar level minus verse bar level
}
ENERGY_WEIGHTS = {"loudness_lufs": 0.30, "onset_rate": 0.25, "centroid_hz": 0.15,
                  "bpm": 0.20, "chorus_lift_db": 0.10}


def energy_score(components: dict) -> tuple[float, dict]:
    """Weighted sum of clipped, linearly normalised components (weights sum to 1).
    A missing component is dropped and the remaining weights renormalised."""
    norm, total, wsum = {}, 0.0, 0.0
    for k, w in ENERGY_WEIGHTS.items():
        v = components.get(k)
        if v is None or not np.isfinite(v):
            continue
        lo, hi = ENERGY_RANGES[k]
        norm[k] = float(np.clip((v - lo) / (hi - lo), 0.0, 1.0))
        total += w * norm[k]
        wsum += w
    return (round(total / wsum, 4) if wsum else 0.0), {k: round(v, 3) for k, v in norm.items()}


def played_section(record: dict) -> tuple[int, int]:
    """Bars a set actually plays: first vocal bar -> end of chorus 2 (or the last
    detected chorus; the song's last bar when none)."""
    nbars = len(record["grid"]["bars"])
    first = int(record.get("first_vocal_bar") or 0)
    occ = record.get("chorus", {}).get("occurrences") or []
    end = occ[min(1, len(occ) - 1)]["end_bar"] if occ else nbars - 1
    end = int(min(max(end, first + 1), nbars - 1))
    return first, end


def _structure_span(structure: dict | None) -> tuple[int, int] | None:
    """Bars a DJ edit plays: verse 1 (or chorus 1 when the song opens with it) -> end
    of chorus 2 (``djedit.chorus_two``)."""
    from .djedit import chorus_two, song_start_bar      # deferred: djedit loads the intro audio code
    st = structure or {}
    choruses = sorted(st.get("choruses") or [], key=lambda c: c["start_bar"])
    mixc = chorus_two(st.get("verse1"), choruses)[0]
    if mixc is None:
        return None
    return song_start_bar(st.get("verse1"), choruses), int(mixc["end_bar"])


def section_bpm(record: dict, structure: dict | None = None) -> float:
    """Tempo of the part a set plays (played_section), from the median bar length:
    the planner's BPM limit must hold for the tempo actually blended, not the
    whole-file average of a song that speeds up or drifts (cf. grid.played_bpm)."""
    g = record["grid"]
    bars = np.asarray(g["bars"], float)
    span = _structure_span(structure)
    first, end = span if span else played_section(record)
    end = min(end, len(bars) - 1)
    d = np.diff(bars[first:end + 1])
    d = d[d > 0]
    if len(d) < 2:
        return round(float(g["bpm"]), 2)
    return round(float(60.0 * int(g.get("beats_per_bar", 4)) / np.median(d)), 2)


def entry_exit_bpm(record: dict, structure: dict | None = None) -> tuple[float, float]:
    """(entry, exit) tempo of the part a DJ edit plays, from the median bar length
    (cf. ``mix.entry_exit_bpm`` on the prepared deck): entry = the 8 bars from
    verse 1, or the opening chorus (what follows the intro at the incoming
    cue), exit = the last 8 bars of the mix chorus (the outgoing overlap). A song
    whose tempo changes (Tití Me Preguntó: 103 -> 111 BPM) is joined at the tempo
    of each end. Without a structure: first/last 8 bars of ``played_section``."""
    g = record["grid"]
    bars = np.asarray(g["bars"], float)
    bpb = int(g.get("beats_per_bar", 4))
    span = _structure_span(structure)
    first, end = span if span else played_section(record)
    end = min(end, len(bars) - 1)

    def med(a, b):
        a, b = max(0, a), min(b, len(bars) - 1)
        d = np.diff(bars[a:b + 1])
        d = d[d > 0]
        return round(float(60.0 * bpb / np.median(d)), 2) if len(d) else round(float(g["bpm"]), 2)
    return med(first, first + 8), med(end - 8, end)


def _read_structure(tdir: Path) -> dict | None:
    f = Path(tdir) / "structure.json"
    try:
        return json.loads(f.read_text()) if f.exists() else None
    except (OSError, ValueError):
        return None


def chorus_lift_db(record: dict) -> float | None:
    first, end = played_section(record)
    mix_db = np.asarray(record["bars"]["mix_db"], float)
    active = np.asarray(record["bars"].get("vocal_active", [1] * len(mix_db)), bool)
    chorus = np.zeros(len(mix_db), bool)
    for o in record.get("chorus", {}).get("occurrences") or []:
        chorus[o["start_bar"]:o["end_bar"]] = True
    span = np.zeros(len(mix_db), bool)
    span[first:end] = True
    ch = mix_db[span & chorus]
    verse = mix_db[span & ~chorus & active]
    if len(verse) < 4:
        verse = mix_db[span & ~chorus]
    if len(ch) == 0 or len(verse) == 0:
        return None
    return float(np.median(ch) - np.median(verse))


def estimate_energy(record: dict, mix: np.ndarray, stems: dict, rate: int) -> dict:
    """Energy score (0..1) of the played section plus its components.

    ``mix`` and ``stems`` must already be cut to the played section (first vocal
    bar -> end of chorus 2) at sample rate ``rate`` (stereo or mono).

    Components and weights (``ENERGY_WEIGHTS``): integrated loudness 0.30
    (BS.1770 via pyloudnorm, partly reflects mastering era), drum-stem onset
    rate 0.25, spectral centroid 0.15, BPM 0.20, chorus-vs-verse lift 0.10.
    Heuristic: no perceptual or listener validation.
    """
    import librosa                  # deferred: audio libraries load only when a song is profiled
    import pyloudnorm               # deferred: same reason (heavy, only profiling needs it)

    m = np.asarray(mix, np.float32)
    m2 = m if m.ndim == 2 else m[:, None]
    m2 = np.stack([en.to_rate(m2[:, c], rate) for c in range(m2.shape[1])], axis=1)
    lufs = float(pyloudnorm.Meter(ANALYSIS_RATE).integrated_loudness(m2.astype(np.float64)))
    y = m2.mean(axis=1)
    seconds = len(y) / ANALYSIS_RATE

    hop = 1024
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    cent = librosa.feature.spectral_centroid(S=S, sr=ANALYSIS_RATE)[0]
    rms = librosa.feature.rms(S=S, frame_length=2048)[0]
    centroid = float(np.sum(cent * rms) / (np.sum(rms) + 1e-12))
    mix_rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))

    onset_rate, drums_rel = None, None
    if stems and "drums" in stems:
        d = en.to_rate(to_mono(stems["drums"]), rate)
        dhop = 512
        env = librosa.onset.onset_strength(y=d, sr=ANALYSIS_RATE, hop_length=dhop)
        on = librosa.onset.onset_detect(onset_envelope=env, sr=ANALYSIS_RATE, hop_length=dhop)
        frame_rms = librosa.feature.rms(y=d, frame_length=2048, hop_length=dhop)[0]
        gate = mix_rms * 10 ** (-30 / 20)          # ignore separation bleed 30 dB below the mix
        on = [i for i in on if i < len(frame_rms) and frame_rms[i] > gate]
        onset_rate = len(on) / max(seconds, 1e-6)
        drums_rel = en.power_db(float(np.mean(d.astype(np.float64) ** 2))) - en.power_db(mix_rms ** 2)

    comps = {"loudness_lufs": round(lufs, 2),
             "onset_rate": None if onset_rate is None else round(onset_rate, 3),
             "centroid_hz": round(centroid, 1),
             "bpm": section_bpm(record),
             "chorus_lift_db": None if (lift := chorus_lift_db(record)) is None else round(lift, 2)}
    score, norm = energy_score(comps)
    return {"energy": score, "components": comps, "normalised": norm,
            "extra": {"drums_rel_db": None if drums_rel is None else round(drums_rel, 2),
                      "section_s": round(seconds, 2)},
            "weights": ENERGY_WEIGHTS, "ranges": ENERGY_RANGES,
            "method": "heuristic weighted sum of normalised descriptors, not a probability"}


# ---------------------------------------------------------------- song profile

def _title(nn: str, work: Path) -> str:
    p = work / "inputs" / "playlist24-inputs.json"
    try:
        for f in json.loads(p.read_text())["files"]:
            if int(f["order"]) == int(nn):
                name = Path(f["filename"]).stem
                head, _, rest = name.partition(". ")
                return rest if head.isdigit() and rest else name
    except (OSError, ValueError, KeyError):
        pass
    return str(nn)


def _read_section(path: Path, t0: float, t1: float) -> tuple[np.ndarray, int]:
    """Read [t0, t1) seconds. WAV via soundfile (partial read); anything else via
    FFmpeg decoded straight to 22.05 kHz stereo."""
    if path.suffix.lower() == ".wav":
        import soundfile as sf      # deferred: audio library, loaded only when a WAV is read
        info = sf.info(str(path))
        a, b = int(t0 * info.samplerate), int(t1 * info.samplerate)
        x, sr = sf.read(str(path), start=a, stop=b, dtype="float32", always_2d=True)
        return x, sr
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{t1 - t0:.4f}", "-i", str(path),
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(ANALYSIS_RATE), "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy(), ANALYSIS_RATE


def _artist(path: Path) -> str | None:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=artist",
                              "-of", "json", str(path)], capture_output=True, text=True, timeout=30)
        return json.loads(out.stdout).get("format", {}).get("tags", {}).get("artist")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _attach_energy(prof: dict, nn: str, work: Path, energy: str, provider, force: bool) -> dict:
    """Keep the old heuristic as ``energy_heuristic``; with ``energy='audio'``
    replace ``energy`` by ``djai.lean.energy.song_energy`` (+ lookup). Also attaches the song's
    saved exit and entry chords (``setlogic.saved_harmony``), read fresh, not cached in profile.json."""
    from .reason.setlogic import saved_harmony      # deferred: reason.setlogic imports this module (cycle)
    prof["harmony"] = saved_harmony(work / "tracks" / nn)
    prof["energy_heuristic"] = prof["energy"]
    if energy == "heuristic":
        prof["energy_source"], prof["energy_conf"] = "heuristic_v1", None
        return prof
    artist = None
    if provider is not None:
        rec = json.loads((work / "tracks" / nn / "analysis.json").read_text())
        artist = _artist(en.resolve_path(rec["source"]["path"], work))
    try:
        e = en.song_energy(nn, work, title=prof.get("title"), artist=artist, provider=provider,
                           force=force)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        prof["energy_source"], prof["energy_conf"] = f"heuristic_v1 (audio energy failed: {exc})", None
        return prof
    prof.update(energy=e["energy"], energy_conf=e["confidence"], energy_source=e["source"],
                energy_audio=e["audio_energy"])
    if e.get("lookup") and e["lookup"].get("energy") is not None:
        prof["energy_lookup"] = {k: e["lookup"].get(k) for k in ("energy", "url", "match")}
    return prof


def _attach_timbre(prof: dict, tdir: Path, record: dict, force: bool) -> dict:
    """Add ``prof["timbre"]`` (mean Cnn14 embedding, cached in ``tracks/NN/timbre.json``) when the local tagger is
    installed or a cache exists; otherwise the profile has no embedding and ordering ignores timbre."""
    t = timbre.track_timbre(tdir, record, force=force)
    if t:
        prof["timbre"] = {k: t[k] for k in ("embedding", "windows", "method", "limits")}
    return prof


def song_profile(nn, work_dir: str | Path, *, force: bool = False,
                 energy: str = "audio", provider=None) -> dict:
    """Profile of analysed song ``nn`` (key, energy, BPM), cached as
    ``work_dir/tracks/<NN>/profile.json`` (recomputed when the source hash or
    ``PROFILE_VERSION`` changes, or with ``force``).

    ``energy``: 'audio' (default, ``djai.lean.energy``; ``provider`` enables the
    online lookup for low-confidence songs) or 'heuristic' (the v1 weighted sum).
    The v1 value is always kept as ``energy_heuristic``."""
    if energy not in ("audio", "heuristic"):
        raise ValueError("energy must be 'audio' or 'heuristic'")
    work = Path(work_dir)
    nn = f"{int(nn):02d}"
    tdir = work / "tracks" / nn
    record = json.loads((tdir / "analysis.json").read_text())
    cache = tdir / "profile.json"
    sha = record["source"]["sha256"]
    if cache.exists() and not force:
        prof = json.loads(cache.read_text())
        grid_bpm = section_bpm(record, _read_structure(tdir))
        if (prof.get("version") == PROFILE_VERSION and prof.get("source_sha256") == sha
                and abs(float(prof.get("bpm", grid_bpm)) - grid_bpm) < 0.01):
            # cheap: re-derive the score so weight/range edits need no audio pass
            # (a re-analysed grid with a new tempo invalidates the cache above)
            prof["energy"], prof["normalised"] = energy_score(prof["components"])
            prof["beats_per_bar"] = int(record["grid"].get("beats_per_bar") or 4)   # half/double meter check
            prof["bpm_in"], prof["bpm_out"] = entry_exit_bpm(record, _read_structure(tdir))
            return _attach_timbre(_attach_energy(prof, nn, work, energy, provider, force), tdir, record, False)
    bars = record["grid"]["bars"]
    first, end = played_section(record)
    t0, t1 = float(bars[first]), float(bars[end])
    if t1 - t0 < 60:                       # key needs enough material; extend short sections
        t1 = min(float(record["source"]["duration_s"]), t0 + 60)
    paths = record["stems"]["paths"]
    stems, srate = {}, None
    for k in ("drums", "bass", "other"):
        x, srate = _read_section(en.resolve_path(paths[k], work), t0, t1)
        stems[k] = en.to_rate(to_mono(x), srate)
    mix, mrate = _read_section(en.resolve_path(record["source"]["path"], work), t0, t1)
    key = estimate_key({"other": stems["other"], "bass": stems["bass"]}, ANALYSIS_RATE)
    est = estimate_energy(record, mix, stems, mrate)
    prof = {"id": nn, "title": _title(nn, work), "bpm": section_bpm(record, _read_structure(tdir)),
            "beats_per_bar": int(record["grid"].get("beats_per_bar") or 4),
            **dict(zip(("bpm_in", "bpm_out"), entry_exit_bpm(record, _read_structure(tdir)))),
            "key": key["key"], "camelot": key["camelot"], "key_conf": key["confidence"],
            "energy": est["energy"], "components": est["components"],
            "normalised": est["normalised"], "extra": est["extra"],
            "key_detail": {k: key[k] for k in ("correlation", "runner_up", "method", "tuning_cents", "mode_certain") if k in key},
            "section": {"first_bar": first, "end_bar": end, "start_s": round(t0, 3),
                        "end_s": round(t1, 3)},
            "version": PROFILE_VERSION, "source_sha256": sha,
            "limits": ["Key: chroma/profile correlation on other+bass stems of the played section; "
                       "key_conf is a correlation margin, not a probability.",
                       "Energy: weighted heuristic of loudness, drum onset rate, brightness, BPM, "
                       "chorus lift; not listener-validated."]}
    cache.write_text(json.dumps(prof, indent=1, ensure_ascii=False))
    return _attach_timbre(_attach_energy(prof, nn, work, energy, provider, force), tdir, record, force)


# ---------------------------------------------------------------- transitions

ALLOW_HALF_DOUBLE = True    # mix.plan renders half/double-time blends (mix.tempo_frames)
HALF_DOUBLE_PENALTY = 0.1   # bpm-part score cost of a half/double join: a direct join is preferred


def bpm_gap(a: float, b: float) -> tuple[float, str]:
    """Smallest tempo gap allowing half/double time: compares b with a, 2a, a/2.
    The gap is measured in the faster frame (|2a - b|, not |a - b/2|), the
    conservative choice. Returns (gap, 'direct' | 'double' | 'half')."""
    options = [(abs(a - b), "direct")]
    if ALLOW_HALF_DOUBLE:
        options += [(abs(2 * a - b), "double"), (abs(a - 2 * b), "half")]
    return min(options, key=lambda o: (o[0], o[1] != "direct"))


def bpm_feasible(a: float, b: float, max_gap: float = MAX_BPM_GAP) -> bool:
    return bpm_gap(a, b)[0] <= max_gap + 1e-9


def bpm_in(p: dict) -> float:
    """Entry tempo of a profile (``bpm_in``; ``bpm`` when absent)."""
    return float(p.get("bpm_in") or p["bpm"])


def bpm_out(p: dict) -> float:
    """Exit tempo of a profile (``bpm_out``; ``bpm`` when absent)."""
    return float(p.get("bpm_out") or p["bpm"])


def pair_gap(a: dict, b: dict) -> tuple[float, str]:
    """``bpm_gap`` of a blend a -> b: a's exit tempo against b's entry tempo (as
    ``mix.plan`` meets them). A half/double relation counts only when both songs
    have the same meter (``beats_per_bar``, 4 when unknown): a 3/4 slow bar is 1.5
    bars of a 4/4 fast song, so ``mix.plan`` cannot phrase-align it."""
    ao, bi = bpm_out(a), bpm_in(b)
    gap, mode = bpm_gap(ao, bi)
    if mode != "direct" and int(a.get("beats_per_bar") or 4) != int(b.get("beats_per_bar") or 4):
        return abs(ao - bi), "direct"
    return gap, mode


def pair_feasible(a: dict, b: dict, max_gap: float = MAX_BPM_GAP) -> bool:
    """Whether ``mix.plan`` blends a -> b: within ``max_gap`` and in the same meter (it
    cuts a cross-meter join at any tempo: a 3-beat bar cannot lie on a 4-beat bar)."""
    return (int(a.get("beats_per_bar") or 4) == int(b.get("beats_per_bar") or 4)
            and pair_gap(a, b)[0] <= max_gap + 1e-9)


def _energy_term(step: float, direction: int) -> float:
    """1 for the preferred energy step, falling off otherwise.
    direction +1 (build): 0..+0.12 ideal, drops cost 1 per 0.15, big jumps mildly.
    direction -1 (descend): mirror image. 0: similar energy preferred."""
    if direction == 0:
        return max(0.0, 1.0 - abs(step) / 0.3)
    x = direction * step
    if x < 0:
        return max(0.0, 1.0 + x / 0.15)
    if x <= 0.12:
        return 1.0
    return max(0.3, 1.0 - (x - 0.12) / 0.4)


TRANSITION_WEIGHTS = {"bpm": 0.40, "key": 0.35, "energy": 0.25}
TIMBRE_WEIGHT = 0.10    # added to a feasible score x timbre.similarity (0..1) when both songs have an embedding; else 0.
                        # Soft preference, author's judgement, not fitted; never decides feasibility.


def energy_rule_excess(step: float, direction: int, max_drop: float | None = MAX_ENERGY_DROP,
                       max_jump: float | None = MAX_ENERGY_JUMP) -> float:
    """How far an energy step breaks the adjacent-song rule (0 = allowed).
    direction +1: step must lie in [-max_drop, +max_jump]; -1: mirrored;
    0 (as_given): no rule. ``None`` disables that side."""
    if direction == 0:
        return 0.0
    x = direction * step
    over = 0.0
    if max_drop is not None and x < -max_drop:
        over = -max_drop - x
    if max_jump is not None and x > max_jump:
        over = x - max_jump
    return float(over)


def energy_rule_cost(step: float, direction: int, max_drop, max_jump) -> float:
    ex = energy_rule_excess(step, direction, max_drop, max_jump)
    return ENERGY_RULE_PENALTY + ENERGY_RULE_SLOPE * ex if ex > 1e-9 else 0.0


def transition_score(a: dict, b: dict, direction: int = 1, *,
                     max_energy_drop: float | None = MAX_ENERGY_DROP,
                     max_energy_jump: float | None = MAX_ENERGY_JUMP) -> dict:
    """Score of blending profile ``a`` into ``b`` (0..1 when feasible).

    bpm: 1 - gap/10 (half/double pairs -0.1, they need a half-time blend);
    key: Camelot relation (same 1, adjacent .85, relative .8, diagonal .4, else 0),
    pulled toward 0.5 when either key confidence < ``KEY_SURE_MARGIN`` (or unknown);
    energy: ``_energy_term`` for the step b - a in ``direction``;
    timbre: ``TIMBRE_WEIGHT`` x ``timbre.similarity`` (cosine of the songs' mean Cnn14 embeddings), added only when both
    profiles carry an embedding, so a feasible score can reach 1 + TIMBRE_WEIGHT; absent embedding = no term.
    An infeasible pair (> 10 BPM even with half/double, or different meters) has
    feasible=False and score -inf. ``energy_rule_ok`` / ``energy_rule_excess`` report the adjacent
    energy rule (``energy_rule_excess``); its penalty is applied by the planner,
    not included in ``score``.
    """
    gap, mode = pair_gap(a, b)
    feasible = pair_feasible(a, b)
    s_bpm = max(0.0, 1.0 - gap / MAX_BPM_GAP) - (HALF_DOUBLE_PENALTY if mode != "direct" else 0.0)
    ca, cb = a.get("camelot"), b.get("camelot")
    if ca and cb:
        rel, dist = camelot_relation(ca, cb), camelot_distance(ca, cb)
        s_key = KEY_RELATION_SCORE.get(rel, 0.0)
        conf = min(float(a.get("key_conf") or 0.0), float(b.get("key_conf") or 0.0))
        s_key = 0.5 + min(1.0, conf / KEY_SURE_MARGIN) * (s_key - 0.5)
    else:
        rel, dist, s_key = "unknown", None, 0.5
    step = float(b["energy"]) - float(a["energy"])
    s_en = _energy_term(step, direction)
    w = TRANSITION_WEIGHTS
    s_tim = timbre.similarity(a, b)
    score = (w["bpm"] * s_bpm + w["key"] * s_key + w["energy"] * s_en
             + (TIMBRE_WEIGHT * s_tim if s_tim is not None else 0.0)) if feasible else -math.inf
    return {"from": a["id"], "to": b["id"], "bpm_a": a["bpm"], "bpm_b": b["bpm"],
            "bpm_out_a": round(bpm_out(a), 2), "bpm_in_b": round(bpm_in(b), 2),
            "bpm_gap": round(gap, 2), "bpm_mode": mode, "meet_bpm": None if not feasible else
            round((bpm_out(a) * (2 if mode == "double" else 1) +
                   bpm_in(b) * (2 if mode == "half" else 1)) / 2, 2),
            "feasible": feasible, "camelot_a": ca, "camelot_b": cb, "camelot_relation": rel,
            "camelot_distance": dist, "energy_a": a["energy"], "energy_b": b["energy"],
            "energy_step": round(step, 3),
            "energy_rule_excess": round(ex := energy_rule_excess(step, direction, max_energy_drop,
                                                                 max_energy_jump), 3),
            "energy_rule_ok": ex <= 1e-9,
            "parts": {"bpm": round(s_bpm, 3), "key": round(s_key, 3), "energy": round(s_en, 3),
                      **({"timbre": round(s_tim, 3)} if s_tim is not None else {})},
            "score": score if not feasible else round(score, 4)}


# ---------------------------------------------------------------- ordering

SHAPES = ("build", "start_high", "peak_end", "low_end", "descend", "peak_middle", "as_given")
SHAPE_WEIGHT = 6.0      # cost per unit |energy - positional target energy| (rising curve by rank)
RANK_WEIGHT = 25.0      # x ((energy rank - position) / (n - 1))^2 per song: rising trend, low enough that noise-level energy swaps do not outvote chords
BPM_SHAPE_WEIGHT = 5.0  # cost per 10 BPM |bpm - positional target bpm|: tempo follows the energy curve (rising for
                        # build, falling for descend) as a strong co-key (was 0.4; measured in docs/PROGRESS.md)
BREAK_PENALTY = 1000.0  # per big gap (setlogic.tempo_cost): dominates every other term except DIRECTION_PENALTY
DIRECTION_PENALTY = 1e5  # x how far build/descend's energy trend (Spearman, in the chosen direction) falls below 0:
                         # the customer's direction is never traded for fewer big gaps (a few of them cost less)
FORBID_PENALTY = 1e6    # a pair taken out to see what avoiding it costs (setlogic.explain)
MAX_RUNNING_DROP = 0.15 # a song may sit at most this far below the running peak (rising stretch)
MAX_WINDOW_DROP = 0.20  # ... and at most this far below the highest of the last few songs
RUNNING_WINDOW = 4      # window length for MAX_WINDOW_DROP (incl. the current song)
RUNNING_PENALTY = 5.0   # per song breaking either, + RUNNING_SLOPE x excess (as ENERGY_RULE_PENALTY)
RUNNING_SLOPE = 40.0
DECLINE_EPS = 0.08         # a song is "in a decline" when this much below the running peak
DECLINE_RUN_WEIGHT = 2.0   # x sum over declining runs of (length - 1)^2: one-song dips are free,
                           # a 6-song slide costs 50
COOLDOWN = {"peak_end": 1, "low_end": 2}   # final songs allowed to come down after the peak


def _targets(energies: list[float], shape: str, cooldown: int | None = None
             ) -> tuple[list[float], list[int]]:
    """Positional target energies and per-position transition direction (index k
    = direction of the transition INTO position k; 0 = free joint).

    build: ascending, highest last. start_high: the second most energetic song
    opens (a hook), the joint after it is free, then ascending to the highest.
    peak_end / low_end: ascending to the highest song, then the last
    ``cooldown`` songs (default 1 / 2) step down. descend: mirror of build.
    peak_middle: rise then fall. as_given: the input order, no direction."""
    e = sorted(energies)
    n = len(e)
    if shape == "build":
        return e, [1] * n
    if shape == "start_high":
        if n < 3:
            return e, [1] * n
        return [e[-2]] + e[:-2] + e[-1:], [1, 0] + [1] * (n - 2)
    if shape in ("peak_end", "low_end"):
        c = COOLDOWN[shape] if cooldown is None else int(cooldown)
        c = max(0, min(c, (n - 1) // 2))
        if c == 0:
            return e, [1] * n
        top = e[n - (2 * c + 1):]
        t = e[:n - (2 * c + 1)] + top[0::2] + top[1::2][::-1]
        peak = n - c - 1
        return t, [1 if k <= peak else -1 for k in range(n)]
    if shape == "descend":
        return e[::-1], [-1] * n
    if shape == "peak_middle":
        left, right = [], []
        for i, v in enumerate(e):
            (left if i % 2 == 0 else right).append(v)
        t = left + right[::-1]
        peak = int(np.argmax(t))
        return t, [1 if k <= peak else -1 for k in range(n)]
    return list(energies), [0] * n


def _rank_targets(energies: list[float], shape: str, cooldown: int | None = None) -> list[float]:
    """Target position of each song (by index): where its energy value sits in
    the shape's positional target curve (ties share the mean position)."""
    t, _ = _targets(energies, shape, cooldown)
    if shape == "as_given":
        return list(range(len(energies)))
    pos_of = {}
    for k, v in enumerate(t):
        pos_of.setdefault(v, []).append(k)
    return [float(np.mean(pos_of[v])) for v in energies]


def _bpm_targets(bpms: list[float], shape: str) -> list[float]:
    """Secondary tempo arc: ascending for the rising shapes, descending for
    'descend', rise-and-fall for 'peak_middle'."""
    if shape == "descend":
        return sorted(bpms, reverse=True)
    if shape == "peak_middle":
        return _targets(bpms, "peak_middle")[0]
    if shape == "as_given":
        return list(bpms)
    return sorted(bpms)


def running_drops(energies: list[float], dirs: list[int], window: int | None = RUNNING_WINDOW
                  ) -> list[float]:
    """Per position: how far the song falls below the highest of the previous
    ``window - 1`` songs of the same rising stretch (``window`` None = since the
    stretch began, i.e. the drop from the running peak). Mirrored (rise above the
    running minimum) inside falling stretches; 0 at free joints."""
    n = len(energies)
    out = [0.0] * n
    for k in range(1, n):
        d = dirs[k]
        if d == 0:
            continue
        s = k - 1
        while s >= 1 and dirs[s] == d:
            s -= 1
        lo = s if window is None else max(s, k - window + 1)
        prev = energies[lo:k]
        out[k] = max(0.0, (max(prev) - energies[k]) if d > 0 else (energies[k] - min(prev)))
    return out


def decline_runs(energies: list[float], dirs: list[int], window: int | None = None,
                 eps: float = DECLINE_EPS) -> list[int]:
    """Lengths of the runs of consecutive songs that sit more than ``eps`` below
    the running peak of their rising stretch (``window`` songs back instead when
    given; mirrored in falling stretches): a long run is a sustained decline or
    a long stretch under an early peak, a run of 1 a short dip."""
    w = running_drops(energies, dirs, window)
    runs, cur = [], 0
    for d in w:
        if d > eps + 1e-9:
            cur += 1
        elif cur:
            runs.append(cur)
            cur = 0
    if cur:
        runs.append(cur)
    return runs


def decline_cost(energies, dirs, weight=DECLINE_RUN_WEIGHT) -> float:
    return weight * sum((r - 1) ** 2 for r in decline_runs(energies, dirs))


def running_cost(energies, dirs, max_drop=MAX_RUNNING_DROP, window=RUNNING_WINDOW) -> float:
    if max_drop is None:
        return 0.0
    return sum(RUNNING_PENALTY + RUNNING_SLOPE * (d - max_drop)
               for d in running_drops(energies, dirs, window) if d > max_drop + 1e-9)


class _Problem:
    def __init__(self, profiles: list[dict], shape: str, cfg: dict):
        from .reason import setlogic      # deferred: reason.setlogic imports this module (cycle)
        self.p = profiles
        self.n = len(profiles)
        self.cfg = cfg
        self.energy = [float(x["energy"]) for x in profiles]
        self.target, self.dirs = _targets(self.energy, shape, cfg.get("cooldown"))
        self.bpm_target = _bpm_targets([float(x["bpm"]) for x in profiles], shape)
        # energies inside the measurement error count as equal, so the rank term has no opinion between them
        self.rank_target = _rank_targets([round(e / ENERGY_NOISE) for e in self.energy], shape, cfg.get("cooldown"))
        self.trans = {}
        for d in set(self.dirs):
            m = [[0.0] * self.n for _ in range(self.n)]
            for i in range(self.n):
                for j in range(self.n):
                    if i != j:
                        m[i][j] = -setlogic.pair_cost(profiles[i], profiles[j], d, cfg)
                        if (profiles[i]["id"], profiles[j]["id"]) == cfg.get("forbid"):
                            m[i][j] -= FORBID_PENALTY
            self.trans[d] = m
        self.pos = [[-sum(self.position_costs(j, k)) for k in range(self.n)] for j in range(self.n)]
        self.slots = np.arange(self.n) - (self.n - 1) / 2
        self.rank_dev = np.asarray(self.rank_target) - np.mean(self.rank_target)
        self.trend_scale = float(np.linalg.norm(self.rank_dev) * np.linalg.norm(self.slots))
        self.hold_direction = shape in ("build", "descend") and self.trend_scale > 0

    def position_costs(self, j: int, k: int) -> tuple[float, float]:
        """What song ``j`` costs at position ``k``: (energy role, BPM arc)."""
        cfg = self.cfg
        return (cfg["shape_weight"] * abs(self.energy[j] - self.target[k])
                + cfg.get("rank_weight", RANK_WEIGHT) * ((self.rank_target[j] - k) / max(1, self.n - 1)) ** 2,
                cfg["bpm_weight"] * abs(float(self.p[j]["bpm"]) - self.bpm_target[k]) / 10.0)

    def running(self, order: list[int]) -> float:
        e = [self.energy[j] for j in order]
        return (running_cost(e, self.dirs, self.cfg["run_drop"], None)
                + running_cost(e, self.dirs, self.cfg["win_drop"], self.cfg["run_window"])
                + decline_cost(e, self.dirs, self.cfg["decline_weight"]))

    def edge(self, i: int, j: int, k: int) -> float:       # transition into position k
        return self.trans[self.dirs[k]][i][j]

    def direction_cost(self, order: list[int]) -> float:
        """0 while the energy trend runs the chosen way; ``DIRECTION_PENALTY`` x its shortfall below 0 otherwise.
        The trend is the Spearman correlation of the songs' energy ranks (``rank_target``, noise-level ties shared)
        with position, signed for the shape. Only build and descend hold it: the customer chose that direction."""
        if not self.hold_direction:
            return 0.0
        trend = float(self.rank_dev[order] @ self.slots) / self.trend_scale
        return DIRECTION_PENALTY * max(0.0, -trend)

    def objective(self, order: list[int]) -> float:
        """Positional terms + joints (edge-decomposable) - running-drop and direction cost (not
        decomposable: handled by the local search, not by the DP)."""
        s = sum(self.pos[j][k] for k, j in enumerate(order))
        s += sum(self.edge(order[k - 1], order[k], k) for k in range(1, len(order)))
        return s - self.running(order) - self.direction_cost(order)


def _solve_dp(pr: _Problem, start: int | None, end: int | None) -> list[int]:
    n = pr.n
    full = (1 << n) - 1
    NEG = -math.inf
    dp = [[NEG] * n for _ in range(1 << n)]
    par = [[-1] * n for _ in range(1 << n)]
    for j in range(n):
        if (start is None or j == start) and (end is None or j != end or n == 1):
            dp[1 << j][j] = pr.pos[j][0]
    pop = [bin(m).count("1") for m in range(1 << n)]
    for mask in range(1, full + 1):
        row = dp[mask]
        k = pop[mask]
        if k >= n:
            continue
        for j in range(n):
            v = row[j]
            if v == NEG:
                continue
            for x in range(n):
                if mask >> x & 1:
                    continue
                if end is not None and x == end and k != n - 1:
                    continue
                nv = v + pr.edge(j, x, k) + pr.pos[x][k]
                nm = mask | (1 << x)
                if nv > dp[nm][x]:
                    dp[nm][x] = nv
                    par[nm][x] = j
    ends = [end] if end is not None else range(n)
    last = max(ends, key=lambda j: (dp[full][j], -j))
    order, mask = [], full
    while last != -1:
        order.append(last)
        prev = par[mask][last]
        mask ^= 1 << last
        last = prev
    return order[::-1]


def _beam(pr: _Problem, starts: list[int], end: int | None, width: int) -> list[int]:
    """Beam search over partial orders, keeping the best ``width`` (deduplicated
    by (set, last song) like the DP); ties broken by the order itself."""
    n = pr.n
    beam = {(1 << j, j): (pr.pos[j][0], (j,)) for j in starts}
    for k in range(1, n):
        nxt = {}
        for (mask, last), (val, order) in beam.items():
            for x in range(n):
                if mask >> x & 1 or (end is not None and x == end and k != n - 1):
                    continue
                v = val + pr.edge(last, x, k) + pr.pos[x][k]
                key = (mask | 1 << x, x)
                if key not in nxt or (v, order) > (nxt[key][0], nxt[key][1]):
                    nxt[key] = (v, order + (x,))
        beam = dict(sorted(nxt.items(), key=lambda kv: (-kv[1][0], kv[1][1]))[:width])
    return list(max(beam.values(), key=lambda vo: (vo[0], [-i for i in vo[1]]))[1])


def _block_moves(pr: _Problem, o: list[int], ok) -> tuple[list[int], float]:
    """Move any contiguous block (any length, kept in order) elsewhere; first
    improvement, until none improves. O(n^3) per pass: used as a final polish."""
    n, val = len(o), pr.objective(o)
    improved = True
    while improved:
        improved = False
        for i in range(n):
            for j in range(i + 1, n + 1):
                blk, rest = o[i:j], o[:i] + o[j:]
                for p in range(len(rest) + 1):
                    if p == i:
                        continue
                    c = rest[:p] + blk + rest[p:]
                    if ok(c) and (v := pr.objective(c)) > val + 1e-9:
                        o, val, improved = c, v, True
                        break
                if improved:
                    break
            if improved:
                break
    return o, val


def _improve(pr: _Problem, o: list[int], ok) -> tuple[list[int], float]:
    """Best-improvement 2-opt (segment reversal) + or-opt (move a block of 1-3,
    forward or reversed) until no move improves the objective."""
    n = len(o)
    val = pr.objective(o)
    while True:
        best_c, best_v = None, val + 1e-9
        for i in range(n - 1):
            for j in range(i + 1, n):
                c = o[:i] + o[i:j + 1][::-1] + o[j + 1:]
                if ok(c) and (v := pr.objective(c)) > best_v:
                    best_c, best_v = c, v
        for L in (1, 2, 3):
            for i in range(n - L + 1):
                rest = o[:i] + o[i + L:]
                for blk in ((o[i:i + L], o[i:i + L][::-1]) if L > 1 else (o[i:i + 1],)):
                    for p in range(len(rest) + 1):
                        c = rest[:p] + blk + rest[p:]
                        if c != o and ok(c) and (v := pr.objective(c)) > best_v:
                            best_c, best_v = c, v
        if best_c is None:
            return o, val
        o, val = best_c, best_v


def _anneal(pr: _Problem, o: list[int], ok, *, iters: int, seed: int = 0,
            t0: float = 4.0, t1: float = 0.02) -> tuple[list[int], float]:
    """Seeded simulated annealing on the full objective (block moves of any
    length, segment reversals, swaps); returns the best order seen."""
    rng = random.Random(seed)
    n = len(o)
    cur, cur_v = list(o), pr.objective(o)
    best, best_v = list(cur), cur_v
    if n < 3:
        return best, best_v
    for it in range(iters):
        t = t0 * (t1 / t0) ** (it / max(1, iters - 1))
        r = rng.random()
        i, j = sorted(rng.sample(range(n), 2))
        if r < 0.5:                                  # move block cur[i:j+1] elsewhere
            blk, rest = cur[i:j + 1], cur[:i] + cur[j + 1:]
            p = rng.randrange(len(rest) + 1)
            if rng.random() < 0.2:
                blk = blk[::-1]
            c = rest[:p] + blk + rest[p:]
        elif r < 0.8:
            c = cur[:i] + cur[i:j + 1][::-1] + cur[j + 1:]
        else:
            c = list(cur)
            c[i], c[j] = c[j], c[i]
        if c == cur or not ok(c):
            continue
        v = pr.objective(c)
        if v >= cur_v or rng.random() < math.exp((v - cur_v) / t):
            cur, cur_v = c, v
            if v > best_v + 1e-9:
                best, best_v = list(c), v
    return best, best_v


def _solve_local(pr: _Problem, start: int | None, end: int | None, *,
                 beam_width: int = 400, kicks: int = 60, seed: int = 0) -> list[int]:
    """Greedy seeds (every allowed start) + a beam-search seed, each polished by
    ``_improve``; then iterated local search: ``kicks`` deterministic random
    double-bridge perturbations of the incumbent, kept when they end better.
    Seeded RNG, so the result is reproducible; still not guaranteed optimal."""
    n = pr.n

    def ok(o):
        return (start is None or o[0] == start) and (end is None or o[-1] == end)

    def greedy(first):
        order, left = [first], set(range(n)) - {first}
        while left:
            k = len(order)
            cand = [x for x in sorted(left) if not (end is not None and x == end and len(left) > 1)]
            nxt = max(cand, key=lambda x: (pr.edge(order[-1], x, k) + pr.pos[x][k], -x))
            order.append(nxt)
            left.discard(nxt)
        return order

    starts = [start] if start is not None else [j for j in range(n) if j != end or n == 1]
    seeds = sorted((greedy(s) for s in starts), key=lambda o: -pr.objective(o))[:3]
    seeds.append(_beam(pr, starts, end, width=beam_width))
    best, best_val = None, -math.inf
    for o in seeds:
        o, val = _improve(pr, o, ok)
        if val > best_val:
            best, best_val = o, val
    rng = np.random.default_rng(seed)
    lo, hi = (1 if start is not None else 0), (n - 1 if end is not None else n)
    if hi - lo >= 4:
        for _ in range(kicks):
            a, b, c = sorted(rng.choice(np.arange(lo + 1, hi), size=3, replace=False).tolist())
            o = best[:a] + best[b:c] + best[a:b] + best[c:]      # double bridge
            o, val = _improve(pr, o, ok)
            if val > best_val + 1e-9:
                best, best_val = o, val
    anneal = pr.cfg.get("anneal_iters", (6000 if n > 12 else 1500) * n)
    for r in range(pr.cfg.get("anneal_restarts", 2) if anneal else 0):
        o, val = _anneal(pr, best, ok, iters=anneal, seed=seed + 1 + r)
        o, val = _improve(pr, o, ok)
        if val > best_val + 1e-9:
            best, best_val = o, val
    while True:                                   # polish: long block moves, then 2-opt/or-opt again
        o, val = _block_moves(pr, best, ok)
        o, val = _improve(pr, o, ok)
        if val <= best_val + 1e-9:
            return best
        best, best_val = o, val


def _solve(profiles: list[dict], shape: str, start, end, cfg: dict) -> tuple[list[int], str]:
    ids = [p["id"] for p in profiles]
    si = ids.index(start) if start is not None else None
    ei = ids.index(end) if end is not None else None
    if shape == "as_given":
        return list(range(len(profiles))), "as_given"
    pr = _Problem(profiles, shape, cfg)

    def ok(o):
        return (si is None or o[0] == si) and (ei is None or o[-1] == ei)
    kicks = cfg.get("kicks", 30)
    local = _solve_local(pr, si, ei, kicks=kicks)
    if pr.n <= 12:
        dp, _ = _improve(pr, _solve_dp(pr, si, ei), ok)
        best = max((dp, local), key=lambda o: (round(pr.objective(o), 6), [-i for i in o]))    # a tie keeps the input order
        return best, "dp_subsets (edge terms) + local search on the full objective"
    return local, (f"greedy+beam seeds, 2-opt/or-opt, iterated ({kicks} kicks), "
                   "simulated annealing, block-move polish")


def _reasons(chosen: list[dict], shape: str, start, end, cfg: dict) -> dict | None:
    """``setlogic.explain`` of the final order, with what avoiding its worst pair would cost."""
    if not chosen:
        return None
    from .reason import setlogic      # deferred: reason.setlogic imports this module (cycle)
    pr = _Problem(chosen, shape, cfg)
    ids = [p["id"] for p in chosen]

    def avoid(a: str, b: str):
        # ponytail: over 12 songs (no exact DP) a short search, so "costs N more" can overstate
        alt, _ = _solve(chosen, shape, start if start in ids else None, end if end in ids else None,
                        {**cfg, "kicks": 5, "anneal_iters": 0, "forbid": (a, b)})
        names = [ids[i] for i in alt]
        if shape == "as_given" or (a, b) in zip(names, names[1:]):
            return None
        big = sum(setlogic.tempo_cost(chosen[x], chosen[y])[3] for x, y in zip(alt, alt[1:]))
        return names, pr.objective(list(range(pr.n))) - pr.objective(alt), big
    return setlogic.explain(chosen, shape, pr, avoid)


def _split(order: list[dict]) -> list[list[dict]]:
    segs = [[order[0]]]
    for a, b in zip(order, order[1:]):
        if pair_feasible(a, b):
            segs[-1].append(b)
        else:
            segs.append([b])
    return segs


def _reason(p: dict, chain: list[dict], everyone: list[dict], start, end) -> str:
    partners = [q for q in everyone if q is not p and (pair_feasible(p, q) or pair_feasible(q, p))]
    if not partners:
        near = min((q for q in everyone if q is not p),
                   key=lambda q: min(pair_gap(p, q)[0], pair_gap(q, p)[0]))
        g, mode = min(pair_gap(p, near), pair_gap(near, p))
        return (f"no song within {MAX_BPM_GAP:g} BPM (incl. half/double); nearest {near['id']} "
                f"({near['bpm']:g} BPM, gap {g:.1f} {mode})")
    in_chain = [q["id"] for q in partners if q in chain]
    if not in_chain:
        return ("tempo-compatible only with songs outside the chosen chain: "
                + ", ".join(q["id"] for q in partners))
    fixed = " or the fixed start/end" if start is not None or end is not None else ""
    return (f"compatible with {', '.join(in_chain)} but cannot be inserted without a "
            f">{MAX_BPM_GAP:g} BPM jump{fixed}")


def set_metrics(ordered: list[dict], energy_shape: str = "build", *,
                max_energy_drop: float | None = MAX_ENERGY_DROP,
                max_energy_jump: float | None = MAX_ENERGY_JUMP, cooldown: int | None = None) -> dict:
    """Shape/flow numbers of an ordered list of profiles (any order, e.g. a
    rendered set): Spearman(energy, position), largest drop below the running
    peak (whole rising stretch) and below the peak of the last
    ``RUNNING_WINDOW`` songs, adjacent-rule violations, BPM gaps/step-downs and
    key clashes (Camelot relation 'clash+N')."""
    from scipy.stats import spearmanr      # deferred: scipy loads only when metrics are computed
    e = [float(p["energy"]) for p in ordered]
    n = len(e)
    shape = energy_shape if energy_shape != "as_given" else "build"
    _, dirs = _targets(e, shape, cooldown)
    run = running_drops(e, dirs, None)
    win = running_drops(e, dirs, RUNNING_WINDOW)
    bpms = [float(p["bpm"]) for p in ordered]
    gaps = [abs(b - a) for a, b in zip(bpms, bpms[1:])]
    rels = [camelot_relation(a["camelot"], b["camelot"]) if a.get("camelot") and b.get("camelot")
            else "unknown" for a, b in zip(ordered, ordered[1:])]
    steps = [b - a for a, b in zip(e, e[1:])]
    viol = sum(energy_rule_excess(st, d, max_energy_drop, max_energy_jump) > 1e-9
               for st, d in zip(steps, dirs[1:]))
    rho = float(spearmanr(np.arange(n), e).statistic) if n > 2 else float("nan")
    worst = int(np.argmax(run)) if n else 0
    return {"n": n, "spearman_energy_position": round(rho, 3),
            "max_running_drop": round(max(run, default=0.0), 3),
            "max_running_drop_at": ordered[worst]["id"] if n else None,
            f"max_drop_window{RUNNING_WINDOW}": round(max(win, default=0.0), 3),
            "songs_below_running_peak_by_0.15": sum(d > 0.15 + 1e-9 for d in run),
            "longest_decline_run": max(decline_runs(e, dirs), default=0),
            "adjacent_rule_violations": int(viol),
            "max_adjacent_drop": round(-min(steps, default=0.0), 3),
            "bpm_max_gap": round(max(gaps, default=0.0), 2),
            "bpm_mean_gap": round(float(np.mean(gaps)) if gaps else 0.0, 2),
            "bpm_over_10": sum(g > MAX_BPM_GAP + 1e-9 for g in gaps),
            "bpm_step_downs": sum(b < a - 0.5 for a, b in zip(bpms, bpms[1:])),
            "bpm_down_total": round(sum(max(0.0, a - b) for a, b in zip(bpms, bpms[1:])), 1),
            "key_clashes": sum(r.startswith("clash") for r in rels),
            "key_compatible": sum(r in ("same", "adjacent", "relative") for r in rels)}


TEMPO_CUT = "tempo_cut"     # transition type of a joint the blend cannot handle (mix: 'cut')
BLEND = "blend"


def _tempo_cut_row(t: dict, by_id: dict) -> dict:
    a, b = by_id[t["from"]], by_id[t["to"]]
    direct = abs(bpm_out(a) - bpm_in(b))
    ta, tb = a.get("title") or a["id"], b.get("title") or b["id"]
    meter = t["bpm_gap"] <= MAX_BPM_GAP + 1e-9        # close enough in tempo: the meters differ
    return {"from": t["from"], "to": t["to"], "from_title": ta, "to_title": tb,
            "bpm_out": round(bpm_out(a), 1), "bpm_in": round(bpm_in(b), 1),
            "bpm_gap": round(direct, 1), "best_relation_gap": t["bpm_gap"], "best_relation": t["bpm_mode"],
            "transition": TEMPO_CUT,
            "reason": (f"different meters ({a.get('beats_per_bar') or 4} vs {b.get('beats_per_bar') or 4} "
                       "beats per bar): no blend" if meter else
                       f"{direct:.0f} BPM apart ({bpm_out(a):.0f} -> {bpm_in(b):.0f}"
                       + (f"; {t['bpm_mode']} time still {t['bpm_gap']:.0f} apart" if t["bpm_mode"] != "direct"
                          else "") + f"): no blend within {MAX_BPM_GAP:g} BPM"),
            "note": (f"\"{ta}\" and \"{tb}\" have different beats per bar" if meter else
                     f"\"{ta}\" ({bpm_out(a):.0f} BPM) and \"{tb}\" ({bpm_in(b):.0f} BPM) are too far apart "
                     "in tempo") + (" to blend, so the first song echoes out and the next one drops in "
                                    "cleanly on the beat (a tempo change, the way DJs switch tempo).")}


def client_notes(plan: dict) -> list[str]:
    """Plain-language notes for the client about a plan: every tempo-gap join and every
    song that is not in the mix (with the reason)."""
    notes = [c["note"] for c in plan.get("tempo_cuts") or []]
    for u in plan.get("unplaced") or []:
        notes.append(f"\"{u.get('title') or u['id']}\" is not in the mix: {u['reason']}.")
    return notes


def _validated_profiles(profiles, energy_shape: str, start, end) -> list[dict]:
    """The profiles as a list, after the request's checks: a known ``energy_shape``, unique song ids,
    fixed ``start``/``end`` songs that are in the set and differ."""
    if energy_shape not in SHAPES:
        raise ValueError(f"energy_shape must be one of {SHAPES}")
    profiles = list(profiles)
    if not profiles:
        return profiles
    ids = [p["id"] for p in profiles]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate song ids")
    for s in (start, end):
        if s is not None and s not in ids:
            raise ValueError(f"fixed song {s!r} not in the set")
    if start is not None and start == end and len(profiles) > 1:
        raise ValueError("start and end must differ")
    return profiles


def _longest_blendable_chain(segs: list[list[dict]], profiles: list[dict], energy_shape: str, start, end,
                             cfg: dict, method: str) -> tuple[list[dict], str, list[str]]:
    """Legacy ``require_feasible``: the blend-connected chain that holds the fixed start/end songs
    (else the longest), re-planned on its own. Returns (chain, method, notes on fixed songs left out)."""
    notes = []

    def rank(seg):
        has = sum(x is not None and any(p["id"] == x for p in seg) for x in (start, end))
        return (has, len(seg), -segs.index(seg))
    chosen = max(segs, key=rank)
    cids = {p["id"] for p in chosen}
    s2 = start if start in cids else None
    e2 = end if end in cids else None
    for name, fixed in (("start", start), ("end", end)):
        if fixed is not None and fixed not in cids:
            notes.append(f"fixed {name} {fixed} could not be kept in a feasible chain")
    if energy_shape != "as_given":
        sub = [p for p in profiles if p["id"] in cids]
        sidx, method = _solve(sub, energy_shape, s2, e2, cfg)
        chosen = [sub[i] for i in sidx]
        if len(_split(chosen)) > 1:        # fixed endpoints forced a break inside the chain
            parts = _split(chosen)
            chosen = max(parts, key=lambda s: (any(p["id"] in (s2, e2) for p in s), len(s)))
    return chosen, method, notes


def _score_joints(chosen: list[dict], energy_shape: str, cfg: dict
                  ) -> tuple[list[dict], list[int], list[dict], list[dict], float]:
    """Score every joint of the final order: (transitions, per-position energy directions, tempo cuts,
    adjacent energy-rule violations, summed energy-rule penalty)."""
    max_energy_drop, max_energy_jump = cfg["max_drop"], cfg["max_jump"]
    if energy_shape == "as_given":
        dirs = [0] * len(chosen)
    else:
        _, dirs = _targets([float(p["energy"]) for p in chosen], energy_shape, cfg["cooldown"])
    by_id = {p["id"]: p for p in chosen}
    transitions = [transition_score(a, b, dirs[k + 1], max_energy_drop=max_energy_drop,
                                    max_energy_jump=max_energy_jump)
                   for k, (a, b) in enumerate(zip(chosen, chosen[1:]))]
    for t in transitions:
        t["transition"] = BLEND if t["feasible"] else TEMPO_CUT
    cuts = [_tempo_cut_row(t, by_id) for t in transitions if not t["feasible"]]
    violations = [{"from": t["from"], "to": t["to"], "energy_step": t["energy_step"],
                   "excess": t["energy_rule_excess"]} for t in transitions if not t["energy_rule_ok"]]
    rule_pen = sum(energy_rule_cost(t["energy_step"], d, max_energy_drop, max_energy_jump)
                   for t, d in zip(transitions, dirs[1:]))
    return transitions, dirs, cuts, violations, rule_pen


def _shape_report(chosen: list[dict], dirs: list[int], energy_shape: str, cfg: dict
                  ) -> tuple[float, float, list[dict]]:
    """How far the order sits from the energy/BPM shape and its running-drop rules:
    (shape penalty, running penalty, songs that break a running rule)."""
    if energy_shape == "as_given":
        return 0.0, 0.0, []
    energies = [float(p["energy"]) for p in chosen]
    cooldown, window = cfg["cooldown"], cfg["run_window"]
    max_running_drop, max_window_drop = cfg["run_drop"], cfg["win_drop"]
    tg, _ = _targets(energies, energy_shape, cooldown)
    bt = _bpm_targets([float(p["bpm"]) for p in chosen], energy_shape)
    rt = _rank_targets(energies, energy_shape, cooldown)
    shape_pen = sum(cfg["shape_weight"] * abs(float(p["energy"]) - tg[k])
                    + cfg["rank_weight"] * ((rt[k] - k) / max(1, len(chosen) - 1)) ** 2
                    + cfg["bpm_weight"] * abs(float(p["bpm"]) - bt[k]) / 10.0
                    for k, p in enumerate(chosen))
    run_pen = (running_cost(energies, dirs, max_running_drop, None)
               + running_cost(energies, dirs, max_window_drop, window)
               + decline_cost(energies, dirs, cfg["decline_weight"]))
    rd = running_drops(energies, dirs, None)
    wd = running_drops(energies, dirs, window)
    run_list = [{"id": chosen[k]["id"], "below_running_peak": round(d, 3),
                 f"below_peak_of_last_{window}": round(w, 3)}
                for k, (d, w) in enumerate(zip(rd, wd))
                if (max_running_drop is not None and d > max_running_drop + 1e-9)
                or (max_window_drop is not None and w > max_window_drop + 1e-9)]
    return shape_pen, run_pen, run_list


def _describe_order(chosen: list[dict], profiles: list[dict], segs: list[list[dict]], energy_shape: str,
                    start, end, require_feasible: bool, cfg: dict, method: str, notes: list[str]) -> dict:
    """The plan dict for a finished order: joints, penalties, reasons, metrics, unplaced songs, notes."""
    by_id = {p["id"]: p for p in profiles}
    order_ids = [p["id"] for p in chosen]
    transitions, dirs, cuts, violations, rule_pen = _score_joints(chosen, energy_shape, cfg)
    unplaced = [{"id": p["id"], "title": p.get("title"), "bpm": p["bpm"],
                 "reason": _reason(p, chosen, profiles, start, end)}
                for p in profiles if p["id"] not in order_ids] if require_feasible else []
    tsum = sum(t["score"] for t in transitions if t["feasible"])
    shape_pen, run_pen, run_list = _shape_report(chosen, dirs, energy_shape, cfg)
    breaks = sum(not t["feasible"] for t in transitions)
    return {"order": order_ids, "titles": [by_id[i].get("title") for i in order_ids],
            "energy_shape": energy_shape, "method": method, "start": start, "end": end,
            "feasible": len(segs) == 1, "breaks": breaks,
            "reasons": _reasons(chosen, energy_shape, start, end, cfg),
            "transitions": transitions, "tempo_cuts": cuts,
            "transition_types": {BLEND: len(transitions) - len(cuts), TEMPO_CUT: len(cuts)},
            "max_energy_drop": cfg["max_drop"], "max_energy_jump": cfg["max_jump"],
            "max_running_drop": cfg["run_drop"], "max_window_drop": cfg["win_drop"],
            "running_window": cfg["run_window"],
            "energy_violations": violations, "energy_rule_penalty": round(rule_pen, 4),
            "running_violations": run_list, "running_penalty": round(run_pen, 4),
            "metrics": set_metrics(chosen, energy_shape, max_energy_drop=cfg["max_drop"],
                                   max_energy_jump=cfg["max_jump"], cooldown=cfg["cooldown"]),
            "segments": [[p["id"] for p in s] for s in segs],
            "unplaced": unplaced,
            "transition_score_sum": round(tsum, 4), "shape_penalty": round(shape_pen, 4),
            "total_score": round(tsum - shape_pen - rule_pen - run_pen - BREAK_PENALTY * breaks, 4),
            "client_notes": client_notes({"tempo_cuts": cuts, "unplaced": unplaced}),
            "notes": notes + ["Heuristic: scores rank options; they do not certify a musical result.",
                              "Half/double-time joints are blended in the fast song's frame "
                              "(mix.tempo_frames: one slow bar = two fast bars)."]}


def _config(*, max_energy_drop: float | None = MAX_ENERGY_DROP, max_energy_jump: float | None = MAX_ENERGY_JUMP,
            max_running_drop: float | None = MAX_RUNNING_DROP, max_window_drop: float | None = MAX_WINDOW_DROP,
            running_window: int = RUNNING_WINDOW, decline_run_weight: float = DECLINE_RUN_WEIGHT,
            shape_weight: float = SHAPE_WEIGHT, rank_weight: float = RANK_WEIGHT,
            bpm_shape_weight: float = BPM_SHAPE_WEIGHT, cooldown: int | None = None, kicks: int = 30) -> dict:
    """``plan_order``'s limits and weights under the names the solver uses."""
    return {"rank_weight": rank_weight, "max_drop": max_energy_drop, "max_jump": max_energy_jump,
            "run_drop": max_running_drop, "win_drop": max_window_drop, "run_window": running_window,
            "decline_weight": decline_run_weight, "shape_weight": shape_weight, "bpm_weight": bpm_shape_weight,
            "cooldown": cooldown, "kicks": kicks}


def _in_order(profiles: list[dict], ids: list[str]) -> list[dict]:
    """The profiles in the order of ``ids``, which must name every song once."""
    by_id = {p["id"]: p for p in profiles}
    if sorted(ids) != sorted(by_id) or len(by_id) != len(profiles):
        raise ValueError("an order names every song of the set once")
    return [by_id[i] for i in ids]


def order_cost(profiles: list[dict], ids: list[str], shape: str, **limits) -> float:
    """What a given order costs the solver (``reasons["set_cost"]`` of ``score_order``), without its sentences."""
    pr = _Problem(_in_order(profiles, ids), shape, _config(**limits))
    return -pr.objective(list(range(pr.n)))


def score_order(profiles: list[dict], ids: list[str], shape: str = "build", *, start: str | None = None,
                end: str | None = None, **limits) -> dict:
    """The plan of a given order, scored in the shape asked for (``as_given`` would score it as ``build``): the dict
    ``plan_order`` returns, written by the same code, plus ``cost``, ``big_gaps`` and ``violations``. ``limits`` are
    ``plan_order``'s. ``ValueError`` when ``ids`` is not every song once."""
    from .reason import setlogic      # deferred: reason.setlogic imports this module (cycle)
    chosen = _in_order(profiles, ids)
    cfg = _config(**limits)
    plan = _describe_order(chosen, chosen, _split(chosen), shape, start, end, False, cfg, "given", [])
    return {**plan, "cost": plan["reasons"]["set_cost"], "violations": plan["energy_violations"],
            "big_gaps": sum(setlogic.tempo_cost(a, b)[3] for a, b in zip(chosen, chosen[1:]))}


def even_pick(order: list[str], played: dict[str, float], minutes: float) -> list[str]:
    """Fewest songs, spread evenly over the planned order (first and last kept),
    whose played minutes reach ``minutes``: a shortened set keeps the whole energy
    curve (calm start, peak, calm ending) instead of only its first part."""
    n = len(order)
    for k in range(2, n + 1):
        idx = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
        pick = [order[i] for i in idx]
        if sum(played[s] for s in pick) >= minutes:
            return pick
    return list(order)


def shorten(profiles: list[dict], played: dict[str, float], res: dict, *, minutes: float, end: str | None,
            replan) -> tuple[dict, list[str]]:
    """``(plan, order)`` of a set cut to ``minutes``: ``even_pick`` of the planned order, re-planned by
    ``replan(profiles)``, so the shortened set still has the asked energy curve. A subset that does not come back
    whole takes songs in planned order instead, keeping a requested last song."""
    order = list(res["order"])
    pick = even_pick(order, played, minutes)
    if len(pick) < len(order):
        res2 = replan([p for p in profiles if p["id"] in set(pick)])
        if len(res2["order"]) == len(pick):
            return res2, list(res2["order"])
    chosen, total = [], 0.0
    for sid in order:
        chosen.append(sid)
        total += played[sid]
        if total >= minutes:
            break
    if end and end in order and end not in chosen and len(chosen) >= 2:
        # keep the requested closer: replan the shortened set with it fixed last
        res2 = replan([p for p in profiles if p["id"] in set(chosen[:-1]) | {end}])
        if len(res2["order"]) >= 2:
            return res2, list(res2["order"])
    elif len(chosen) < len(order):
        res = dict(res, order=chosen)
    return res, chosen


def plan_order(profiles: list[dict], *, energy_shape: str = "build", start: str | None = None,
               end: str | None = None, require_feasible: bool = False,
               max_energy_drop: float | None = MAX_ENERGY_DROP,
               max_energy_jump: float | None = MAX_ENERGY_JUMP,
               max_running_drop: float | None = MAX_RUNNING_DROP,
               max_window_drop: float | None = MAX_WINDOW_DROP,
               running_window: int = RUNNING_WINDOW,
               decline_run_weight: float = DECLINE_RUN_WEIGHT,
               shape_weight: float = SHAPE_WEIGHT, rank_weight: float = RANK_WEIGHT,
               bpm_shape_weight: float = BPM_SHAPE_WEIGHT,
               cooldown: int | None = None, kicks: int = 30, forbid: tuple[str, str] | None = None) -> dict:
    """Order songs for an energy shape under the hard 10 BPM neighbour limit.

    Priorities: (1) as few joints as the songs allow that the mixer can't blend
    (``BREAK_PENALTY`` each); (2) the energy shape's hard limits and joints over 8 %;
    (3) the rest of the terms in ``reason.setlogic``.

    Objective (maximised) = minus the sum of ``setlogic.pair_cost`` over the joints
      - ``shape_weight`` x |energy - positional target| per song: the targets
        are the set's own energies arranged for the shape (sorted ascending for
        'build'), i.e. a rising curve by rank; plus ``rank_weight`` x
        ((target position of the song - its position) / (n - 1))^2, which is
        what Spearman(energy, position) measures;
      - ``bpm_shape_weight`` x |bpm - positional BPM target| / 10 (ascending
        BPM for the rising shapes);
      - adjacent rule, inside ``pair_cost``: a joint dropping more than ``max_energy_drop``
        or rising more than ``max_energy_jump`` (in the shape's direction) costs
        ``ENERGY_RULE_PENALTY`` + ``ENERGY_RULE_SLOPE`` x excess;
      - running rules (no long declines): a song more than ``max_running_drop``
        below the running peak of its rising stretch, or more than
        ``max_window_drop`` below the highest of the previous
        ``running_window - 1`` songs, costs ``RUNNING_PENALTY`` +
        ``RUNNING_SLOPE`` x excess (each rule). The cooldown songs of
        'peak_end'/'low_end' and the joint after the 'start_high' hook are
        exempt; falling stretches are mirrored. Plus ``decline_run_weight`` x
        sum of (run length - 1)^2 over runs of consecutive songs more than
        ``DECLINE_EPS`` below the running peak (``decline_runs``): short dips
        are cheap, sustained stretches below a peak are not.
    ``None`` disables a rule. Fixed ``start``/``end`` songs are honoured. ``forbid``: a pair ``(a, b)`` the search
    keeps apart unless nothing else can be done; the report prices the order without that penalty.

    Search: local search (greedy + beam seeds, 2-opt/or-opt, ``kicks`` seeded
    double-bridge kicks) on the full objective; for <= 12 songs an exact DP on
    the edge-decomposable terms is a further seed. Deterministic, not guaranteed
    optimal. 'as_given' keeps the input order and only scores it.

    When the set cannot be chained without a >10 BPM jump (default, DJAI-064:
    every client song plays): ``order`` holds every song, using as few tempo
    cuts as the songs allow (``BREAK_PENALTY`` each); those joints have
    ``transition`` = 'tempo_cut' (``feasible`` False), are listed in
    ``tempo_cuts`` with a reason and a client note, and ``client_notes`` holds
    the plain-language notes; ``unplaced`` is empty. Legacy ``require_feasible``:
    the returned ``order`` is the best feasible chain (the one holding the fixed
    start/end song if given, else the longest), re-planned on its own; every song
    outside it is in ``unplaced`` with a reason. ``segments`` = the
    blend-connected chains of the full order.
    ``metrics`` = ``set_metrics`` of the result. ``reasons`` = ``setlogic.explain``. The older
    ``transitions`` scores, ``transition_score_sum`` and ``total_score`` are reported only: the
    order comes from the costs in ``reasons``.
    """
    profiles = _validated_profiles(profiles, energy_shape, start, end)
    if not profiles:
        return {"order": [], "transitions": [], "segments": [], "unplaced": [], "total_score": 0.0}
    cfg = _config(max_energy_drop=max_energy_drop, max_energy_jump=max_energy_jump, max_running_drop=max_running_drop,
                  max_window_drop=max_window_drop, running_window=running_window, decline_run_weight=decline_run_weight,
                  shape_weight=shape_weight, rank_weight=rank_weight, bpm_shape_weight=bpm_shape_weight,
                  cooldown=cooldown, kicks=kicks)
    idx, method = _solve(profiles, energy_shape, start, end, {**cfg, "forbid": forbid} if forbid else cfg)
    chosen = [profiles[i] for i in idx]
    segs = _split(chosen)
    notes = []
    if len(segs) > 1 and require_feasible:
        chosen, method, notes = _longest_blendable_chain(segs, profiles, energy_shape, start, end, cfg, method)
    return _describe_order(chosen, profiles, segs, energy_shape, start, end, require_feasible, cfg, method, notes)


# ---------------------------------------------------------------- CLI

def profile_table(profiles: list[dict]) -> str:
    rows = ["| id | title | bpm | key | camelot | key_conf | energy | conf | source | v1 heuristic |"
            " LUFS | onsets/s |",
            "| --- | --- | ---: | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |"]
    for p in profiles:
        c = p["components"]
        conf = "" if p.get("energy_conf") is None else f"{p['energy_conf']:.2f}"
        rows.append(f"| {p['id']} | {p['title']} | {p['bpm']:.1f} | {p['key']} | {p['camelot']} | "
                    f"{p['key_conf']:.3f} | {p['energy']:.3f} | {conf} | "
                    f"{p.get('energy_source', 'heuristic_v1')} | "
                    f"{p.get('energy_heuristic', p['energy']):.3f} | {c['loudness_lufs']} | "
                    f"{c['onset_rate']} |")
    return "\n".join(rows)


def order_table(plan: dict, profiles: list[dict]) -> str:
    by = {p["id"]: p for p in profiles}
    rows = ["| # | id | title | bpm | camelot | energy | from prev: BPM gap | key relation | energy step | score |",
            "| ---: | --- | --- | ---: | --- | ---: | --- | --- | ---: | ---: |"]
    for k, i in enumerate(plan["order"]):
        p = by[i]
        if k == 0:
            tail = "| | | | |"
        else:
            t = plan["transitions"][k - 1]
            gap = f"{t['bpm_gap']:.1f}" + ("" if t["bpm_mode"] == "direct" else f" ({t['bpm_mode']})")
            sc = "TEMPO CUT" if not t["feasible"] else f"{t['score']:.3f}"
            flag = "" if t.get("energy_rule_ok", True) else " (rule!)"
            tail = f"| {gap} | {t['camelot_relation']} | {t['energy_step']:+.3f}{flag} | {sc} |"
        rows.append(f"| {k + 1} | {i} | {p['title']} | {p['bpm']:.1f} | {p['camelot']} | "
                    f"{p['energy']:.3f} {tail}")
    out = "\n".join(rows)
    out += f"\n\nTotal score {plan['total_score']} (transitions {plan['transition_score_sum']}, " \
           f"shape penalty {plan['shape_penalty']}, energy-rule penalty " \
           f"{plan.get('energy_rule_penalty', 0)}; method {plan['method']})."
    if plan.get("metrics"):
        m = plan["metrics"]
        out += (f"\n\nShape: Spearman(energy, position) {m['spearman_energy_position']}, max drop "
                f"below running peak {m['max_running_drop']} (at {m['max_running_drop_at']}), "
                f"max drop within {RUNNING_WINDOW} songs {m[f'max_drop_window{RUNNING_WINDOW}']}; "
                f"BPM max gap {m['bpm_max_gap']}, step-downs {m['bpm_step_downs']} "
                f"({m['bpm_down_total']} BPM in total); key clashes {m['key_clashes']}.")
    if plan.get("energy_violations"):
        out += f"\n\nEnergy-rule joints (drop > {plan['max_energy_drop']} or jump > " \
               f"{plan['max_energy_jump']}): " + ", ".join(
                   f"{v['from']}->{v['to']} {v['energy_step']:+.3f}" for v in plan["energy_violations"])
    if len(plan["segments"]) > 1:
        out += "\n\nFeasible chains (split at >10 BPM joints): " + \
               " / ".join(" ".join(s) for s in plan["segments"])
    for u in plan["unplaced"]:
        out += f"\n* Unplaced {u['id']} {u['title']} ({u['bpm']:g} BPM): {u['reason']}"
    why = plan.get("reasons")
    if why and why["pairs"]:
        out += "\n\n### Why each pairing\n\n" + "\n".join(f"* {p['sentence']}" for p in why["pairs"])
        out += f"\n\nWorst pair: {why['worst_pair']['sentence']}"
        out += "".join(f"\n* {note}" for note in why["unavoidable"])
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.setplan",
                                 description="Profile analysed songs and propose a set order.")
    ap.add_argument("--work", required=True, help="work directory holding tracks/<NN>/analysis.json")
    ap.add_argument("--songs", nargs="*", help="song numbers (default: every analysed song)")
    ap.add_argument("--shape", choices=SHAPES, default="build")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--drop-infeasible", action="store_true",
                    help="legacy: keep only the longest blendable chain (default: every song plays, "
                         ">10 BPM joints become tempo cuts)")
    ap.add_argument("--force", action="store_true", help="recompute cached profiles")
    ap.add_argument("--energy", choices=("audio", "heuristic"), default="audio")
    ap.add_argument("--lookup", choices=("none", "reccobeats"), default="none",
                    help="online energy lookup for low-confidence songs (cached per sha256)")
    ap.add_argument("--max-energy-drop", type=float, default=MAX_ENERGY_DROP)
    ap.add_argument("--max-energy-jump", type=float, default=MAX_ENERGY_JUMP)
    ap.add_argument("--max-running-drop", type=float, default=MAX_RUNNING_DROP)
    ap.add_argument("--cooldown", type=int, help="songs after the peak for peak_end/low_end")
    ap.add_argument("--out", help="also write the tables as Markdown to this path")
    args = ap.parse_args(argv)
    work = Path(args.work)
    songs = args.songs or sorted(p.parent.name for p in (work / "tracks").glob("*/analysis.json"))
    provider = None
    if args.lookup == "reccobeats":
        provider = en.ReccoBeatsProvider()
    profiles = []
    for s in songs:
        nn = f"{int(s):02d}"
        if not (work / "tracks" / nn / "analysis.json").exists():
            log.warning("skip %s: no analysis.json", nn)
            continue
        profiles.append(song_profile(nn, work, force=args.force, energy=args.energy,
                                     provider=provider))
    norm = lambda x: None if x is None else f"{int(x):02d}"
    plan = plan_order(profiles, energy_shape=args.shape, start=norm(args.start), end=norm(args.end),
                      require_feasible=args.drop_infeasible,
                      max_energy_drop=args.max_energy_drop, max_energy_jump=args.max_energy_jump,
                      max_running_drop=args.max_running_drop, cooldown=args.cooldown)
    text = (f"## Song profiles ({len(profiles)} songs)\n\n{profile_table(profiles)}\n\n"
            f"## Proposed order (shape: {args.shape})\n\n{order_table(plan, profiles)}\n")
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)


if __name__ == "__main__":
    main()
