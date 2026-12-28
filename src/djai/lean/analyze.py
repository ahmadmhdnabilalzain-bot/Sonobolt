"""One connected analysis record per track (DJAI-046), cached in a work dir."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import correlate

from . import SAMPLE_RATE, splitter, structure, upgrade
from .analysis import source_quality, spectrum, tempo_level
from .analysis.preflight import preflight
from .audio_io import load, save_wav, write_json
from .ears.stemcheck import stem_check_record
from .filehash import sha256_file
from .grid import Grid, build_grid, estimate_beats, resolve_half_bar_phase
from .lyrics import bar_tokens, transcribe
from .sections import NO_VOCAL_ENTRY, bar_features, first_vocal_bar, mix_points

STEMS = ("drums", "bass", "other", "vocals")
LOSSLESS_SUFFIXES = (".wav", ".flac", ".aif", ".aiff")      # containers that can hold a lossless master


MVSEP_PARTS = {"drums": ("drums",), "bass": ("bass",), "vocals": ("vocals",),
               "other": ("other", "guitar", "piano")}


def _lag(ref: np.ndarray, est: np.ndarray, rate: int, max_lag: int = 8192) -> int:
    """Samples by which ``est`` is delayed relative to ``ref`` (FFT xcorr, mono)."""
    n = min(len(ref), len(est), rate * 60)
    a = ref[:n].mean(axis=1).astype(np.float64)
    b = est[:n].mean(axis=1).astype(np.float64)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    xc = np.fft.irfft(np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size)), size)
    lags = np.concatenate((np.arange(0, max_lag + 1), np.arange(-max_lag, 0)))
    vals = np.concatenate((xc[:max_lag + 1], xc[-max_lag:]))
    return int(lags[np.argmax(vals)])


def import_mvsep(src: Path, mix: np.ndarray, work: Path) -> tuple[dict[str, Path], dict]:
    """Use provider stems (MVSEP BS-RoFormer SW 6-stem: drums, bass, guitar, piano,
    other, vocals) as four groups, aligned to the original by cross-correlation of
    the stem sum against the mix (MP3 encoder delay differs between files)."""
    out = work / "stems" / "mvsep"
    out.mkdir(parents=True, exist_ok=True)
    raw = {f.stem: load(f) for f in sorted(src.glob("*.mp3")) if f.stem != "source"}
    total = sum(raw.values()) if raw else None
    if total is None or not all(k in raw for parts in MVSEP_PARTS.values() for k in parts):
        raise FileNotFoundError(f"incomplete MVSEP stems in {src}")
    n = min(len(x) for x in raw.values())
    total = sum(x[:n] for x in raw.values())
    lag = _lag(mix, total, SAMPLE_RATE)
    paths = {}
    aligned_sum = np.zeros_like(mix)
    for name, parts in MVSEP_PARTS.items():
        x = sum(raw[k][:n] for k in parts)
        y = np.zeros_like(mix)
        if lag >= 0:
            seg = x[lag:lag + len(mix)]
        else:
            seg = np.concatenate((np.zeros((-lag, 2), np.float32), x))[:len(mix)]
        y[:len(seg)] = seg
        aligned_sum += y
        p = out / f"{name}.wav"
        save_wav(p, y)
        paths[name] = p
    err = mix - aligned_sum
    info = {"provider": "MVSEP", "model": "BS-RoFormer SW 6-stem (bs6stem)", "lag_samples": lag,
            "reconstruction_error_db": float(10 * np.log10(np.mean(err.astype(np.float64) ** 2) /
                                                       (np.mean(mix.astype(np.float64) ** 2) + 1e-12)))}
    write_json(out / "import.json", info)
    return paths, info


def separate(path: Path, work: Path) -> dict[str, Path]:
    out = work / "stems"
    found = {s: next(iter(out.glob(f"htdemucs/*/{s}.wav")), None) for s in STEMS}
    if not all(found.values()):
        splitter.split(splitter.command_line_name(), path, out)
        found = {s: next(iter(out.glob(f"htdemucs/*/{s}.wav"))) for s in STEMS}
    return found


def load_stems(paths: dict[str, Path], frames: int) -> dict[str, np.ndarray]:
    stems = {}
    for s, p in paths.items():
        x = load(p)
        if len(x) < frames:
            x = np.concatenate((x, np.zeros((frames - len(x), 2), np.float32)))
        stems[s] = x[:frames]
    return stems


STEM_ALIGN_MAX_MS = 100.0    # stems vs mix lag searched within +-this
STEM_ALIGN_MIN_CORR = 0.5    # sum-of-stems vs mix correlation needed to trust the lag


def align_stems(mix: np.ndarray, stems: dict, rate: int = SAMPLE_RATE, *,
                max_ms: float = STEM_ALIGN_MAX_MS) -> tuple[dict, dict]:
    """Stems lined up sample-exactly with the mix they were separated from.

    The stems sum back to the mix, so the waveform cross-correlation of the two
    (30 s from a third of the way in, +-``max_ms``) gives their offset. Local
    HTDemucs stems of the 31-40 MP3s were 25 ms (1105 samples, the MP3 encoder
    delay) late against the decoded mix: every intro bed (made from stems) then sat
    25 ms behind its own body and the outgoing song (the 25-30 ms flams), and the
    vocal stem subtracted from the mix (``mix._deck_mix``) missed the vocal. Shifted
    (zero-padded) when the lag is >= 1 ms and the correlation trustworthy.
    Returns (stems, record)."""
    n = len(mix)
    w = min(n, 30 * rate)
    a0 = max(0, min(n - w, n // 3))
    x = np.asarray(mix[a0:a0 + w], np.float64).mean(axis=1)
    y = sum(np.asarray(v[a0:a0 + w], np.float64) for v in stems.values()).mean(axis=1)
    m = int(max_ms * rate / 1000)
    rec = {"lag_frames": 0, "lag_ms": 0.0, "corr": None, "applied": False}
    if w <= 4 * m or not np.any(y):
        return stems, rec
    c = correlate(y, x, mode="full", method="fft")          # index n-1 = zero lag; + = stems late
    mid = len(x) - 1
    seg = c[mid - m:mid + m + 1]
    lag = int(np.argmax(seg)) - m
    den = float(np.sqrt(np.dot(x, x) * np.dot(y, y))) + 1e-12
    corr = float(seg[lag + m] / den)
    rec.update(lag_frames=lag, lag_ms=round(1000.0 * lag / rate, 2), corr=round(corr, 3))
    if abs(lag) < rate // 1000 or corr < STEM_ALIGN_MIN_CORR:
        return stems, rec
    out = {}
    for k, v in stems.items():
        v = np.asarray(v)
        z = np.zeros((abs(lag),) + v.shape[1:], v.dtype)
        out[k] = np.concatenate((v[lag:], z)) if lag > 0 else np.concatenate((z, v[:lag]))
    rec["applied"] = True
    return out, rec


def align_to_mix(mix: np.ndarray, paths: dict[str, Path], work: Path) -> tuple[dict[str, Path], dict]:
    """Stem files lined up with ``mix`` (``align_stems``): shifted copies in
    ``stems/aligned`` when a lag was found. The record points at these, so every
    reader of ``stems.paths`` gets aligned audio with no shift of its own; the
    separator's files stay as they are."""
    fixed, rec = align_stems(mix, load_stems(paths, len(mix)))
    if not rec["applied"]:
        return paths, rec
    out = work / "stems" / "aligned"
    out.mkdir(parents=True, exist_ok=True)
    aligned = {k: out / f"{k}.wav" for k in paths}
    for k, p in aligned.items():
        save_wav(p, fixed[k])
    return aligned, rec


def stems_aligned(record: dict) -> bool:
    """Was this record computed on stems lined up with the mix? MVSEP stems always
    were (``import_mvsep``); others say so in ``stems.alignment``."""
    s = record.get("stems") or {}
    return s.get("provider") == "MVSEP" or "alignment" in s


def _words_off_the_late_stem(asr: dict, lag_s: float) -> dict:
    """Word times Whisper took from the unaligned vocal stem, on the aligned one."""
    words = [{**w, "start": max(0.0, w["start"] - lag_s), "end": max(0.0, w["end"] - lag_s)}
             for w in asr["words"]]
    return {**asr, "words": words, "stems_aligned": True}


def stem_model_name(paths: dict[str, Path]) -> str:
    """What made the stems ``separate`` found: ``web.stems.local`` leaves them in the HTDemucs layout."""
    if Path(paths["drums"]).parent.name == "local":
        return "local: SYH Mel-Band vocals, BS-Roformer 4-stem drums on the mix minus them, Mega53 bass"
    if Path(paths["drums"]).parent.name == "aiode":
        return "Aiode Stem Separator (vocals, drums, bass, residual)"
    return "htdemucs"


def ensure_stem_check(record: dict, path: Path, work: Path) -> dict:
    """``stems.check`` on a record cached from before the judge existed, saved once. Stem files gone: unchanged."""
    s = record.get("stems") or {}

    def here(p) -> Path:            # records hold paths relative to the folder they were analysed from
        q = Path(p)
        return work.joinpath(*q.parts[q.parts.index("stems"):]) if not q.exists() and "stems" in q.parts else q

    paths = {k: here(p) for k, p in (s.get("paths") or {}).items()}
    if "check" in s or not paths or not all(p.exists() for p in paths.values()):
        return record
    mix = load(path)
    stems = load_stems(paths, len(mix))
    asr = next((work / n for n in ("asr_mvsep.json", "asr.json") if (work / n).exists()), None)
    words = json.loads(asr.read_text(encoding="utf-8")).get("words") if asr else None
    out = {**record, "stems": {**s, "check": stem_check_record(mix, stems, SAMPLE_RATE, words)}}
    upgrade._write_json_atomic(work / "analysis.json", out)
    return out


def _source_quality(mix: np.ndarray, rate: int, path: Path) -> dict | None:
    """Source-quality flags of the decoded input (never blocks the job)."""
    try:
        return source_quality.compute(mix, rate, path.suffix.lower() in LOSSLESS_SUFFIXES)
    except Exception:
        return None


def _write_spectrum(mix: np.ndarray, rate: int, work: Path) -> None:
    """The spectrogram strip sidecar ``spectrum.json``, served beside the waveform (never blocks the job)."""
    try:
        upgrade._write_json_atomic(work / spectrum.SIDECAR, spectrum.strip_to_json(spectrum.build_strip(mix, rate)),
                                   compact=True)
    except Exception:
        pass


def _levels(mix, rate) -> dict:
    """Loudness block and stereo report for the record (reports only; never stops an analysis)."""
    try:
        from .levelreport import loudness_block, stereo_report
        return {**loudness_block(mix, rate), "stereo": stereo_report(mix, rate)}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def choose_tempo_level(raw: dict, mix: np.ndarray, rate: int) -> dict:
    """``raw`` (the tracker's ``beats.json``) at the pulse level ``tempo_level.choose`` takes for the beat, with its
    answer under ``tempo_level``. When the beats are thinned, the tracker's own stay under ``tracked``."""
    from .one_tempo import onset_envelope      # deferred: one_tempo pulls in soxr and the sparse solvers
    env, t = onset_envelope(mix, rate)
    t0, step = (float(t[0]), float(t[1] - t[0])) if len(t) > 1 else (0.0, 1.0)
    level = tempo_level.choose(raw["beats"], raw["downbeats"], env, t0, step)
    out = {**raw, "beats": level.beats.tolist(), "downbeats": level.downbeats.tolist(),
           "tempo_level": {"factor": level.factor, "certainty": level.certainty,
                           "levels": [round(float(v), 3) for v in level.levels], "min_bar_s": level.min_bar_s}}
    if level.factor != 1.0:
        out["tracked"] = {"beats": raw["beats"], "downbeats": raw["downbeats"]}
    return out


def analyze(path: str | Path, work: str | Path, *, asr_model: str = "large-v3-turbo",
            language: str | None = None, force: bool = False,
            mvsep_dir: str | Path | None = None, given_stems: dict[str, Path] | None = None) -> dict:
    """``given_stems``: ``{drums, bass, other, vocals: path}`` the caller already separated (``intros build --stems``): they are
    aligned to the mix and used as they are, and nothing is separated again."""
    path, work = Path(path), Path(work)
    work.mkdir(parents=True, exist_ok=True)
    record_path = work / "analysis.json"
    old = json.loads(record_path.read_text()) if record_path.exists() else None
    refresh = old is not None and not force
    if refresh and stems_aligned(old):
        return ensure_stem_check(old, path, work)
    if refresh:
        mvsep_dir = None           # same cached stems, only lined up
    rate = SAMPLE_RATE
    try:                                   # flags on the source before load() makes it stereo (never blocks the job)
        pre = preflight(path)
    except Exception:
        pre = None
    mix = load(path)
    duration = len(mix) / rate
    stem_info = {"model": "htdemucs"}
    if mvsep_dir is not None and Path(mvsep_dir).is_dir():
        imported = work / "stems" / "mvsep" / "import.json"
        if imported.exists():
            stem_paths = {k: work / "stems" / "mvsep" / f"{k}.wav" for k in MVSEP_PARTS}
            stem_info = json.loads(imported.read_text())
        else:
            stem_paths, stem_info = import_mvsep(Path(mvsep_dir), mix, work)
    else:
        found = given_stems or separate(path, work)
        stem_info["model"] = "given by the caller" if given_stems else stem_model_name(found)
        stem_paths, stem_info["alignment"] = align_to_mix(mix, found, work)
    stems = load_stems(stem_paths, len(mix))

    beats_path = work / "beats.json"
    if beats_path.exists():
        raw = json.loads(beats_path.read_text())
    else:
        b, d = estimate_beats(str(path))
        raw = {"model": "beat_this final0 (no DBN)", "beats": b.tolist(), "downbeats": d.tolist()}
        hot = getattr(estimate_beats, "last_hot_start", None)
        if hot:
            raw["hot_start"] = hot
    if "tempo_level" not in raw:            # new beats, or a cache from before the level was chosen
        raw = choose_tempo_level(raw, mix, rate)
        write_json(beats_path, raw)
    grid = build_grid(np.array(raw["beats"]), np.array(raw["downbeats"]), duration,
                      min_bar_s=raw["tempo_level"]["min_bar_s"])
    grid, snap = snap_grid_to_drums(grid, stems["drums"], SAMPLE_RATE)

    asr_path = work / ("asr.json" if stem_info.get("provider") != "MVSEP" else "asr_mvsep.json")
    shift = stem_info.get("alignment", {})
    if asr_path.exists():
        asr = json.loads(asr_path.read_text())
        if shift.get("applied") and not asr.get("stems_aligned"):
            asr = _words_off_the_late_stem(asr, shift["lag_frames"] / rate)
            upgrade._write_json_atomic(asr_path, asr)      # Whisper is expensive: no torn write
    else:
        asr = {**transcribe(str(stem_paths["vocals"]), model_size=asr_model, language=language),
               "stems_aligned": bool(shift.get("applied"))}
        write_json(asr_path, asr)

    harmonic = stems["vocals"] + stems["other"] + stems["bass"]
    feat = bar_features(mix, harmonic, stems["vocals"], grid, rate)
    tokens = bar_tokens(asr["words"], grid.bars, vocal_active=feat["vocal_active"])
    try:
        sung = first_vocal_bar(feat, tokens)
    except ValueError:                      # nobody sings: an instrumental, not a failure
        sung = None
        cue, entry = 0, {"note": NO_VOCAL_ENTRY}
    else:
        sung, entry = refine_entry(stems["vocals"], grid, sung, SAMPLE_RATE)
        cue = sung
    chorus = mix_points(feat, tokens, sung)
    record = {
        "source": {"path": str(path), "sha256": sha256_file(path), "frames": len(mix),
                   "sample_rate": rate, "duration_s": duration},
        "stems": {**stem_info, "paths": {k: str(v) for k, v in stem_paths.items()},
                  "check": stem_check_record(mix, stems, rate, asr["words"])},
        "levels": _levels(mix, rate),
        "grid": grid.to_json(),
        "grid_drum_snap": snap,
        "tempo_level": raw["tempo_level"],
        "preflight": pre,
        "source_quality": _source_quality(mix, rate, path),
        "lyrics": {"model": asr["model"], "language": asr["language"],
                   "language_probability": asr["language_probability"],
                   "words": len(asr["words"])},
        "bars": {"mix_db": feat["mix_db"].round(2).tolist(),
                 "vocal_db": feat["vocal_db"].round(2).tolist(),
                 "vocal_active": feat["vocal_active"].astype(int).tolist(),
                 "tokens": [" ".join(t) for t in tokens]},
        "chorus": chorus,
        "lyric_coverage": float(np.mean([bool(t) for t, a in zip(tokens, feat["vocal_active"]) if a]))
        if feat["vocal_active"].any() else 0.0,
        "first_vocal_bar": cue,
        "vocal_entry": entry,
        "limits": [
            "Chorus occurrences are a repetition heuristic (chroma + ASR word overlap + loudness),"
            " not labelled-lyric truth.",
            "Grid assumes one meter; constant-tempo fit used only when residual < 25 ms.",
            "Vocal activity is a stem-level threshold (95th percentile - 15 dB), not phonation truth.",
        ],
    }
    _write_spectrum(mix, rate, work)
    if old is not None and int(old.get("version", 1)) >= 2:
        # promoted: stay on the v2 grid. analysis.json stays as it was until promote_v2
        # replaces it, so a crash here is detected and redone
        write_json(work / upgrade.V1_BACKUP, record)        # read_v1 prefers this file
        upgrade.promote_v2(work, upgrade.upgrade_analysis(work, mix_path=path, force=True))
        record = json.loads(record_path.read_text())
    else:
        write_json(record_path, record)
    if refresh and (work / "structure.json").exists():      # its first-word times moved too
        structure.run_track(work, offline=True)
    return record


def refine_entry(vocals: np.ndarray, grid: Grid, cue: int, rate: int) -> tuple[int, dict]:
    """Locate the first vocal onset (50 ms vocal-stem RMS, 12 dB above the bar's
    floor) and apply the pickup rule: an onset in the second half of the cue bar is
    an anacrusis, so the cue moves to the next bar and the onset plays as a pickup
    over the end of the intro (the vocal then lands right at the handover)."""
    bars = grid.bars
    a, b = int(bars[cue] * rate), int(bars[cue + 1] * rate)
    win = int(0.05 * rate)
    seg = vocals[a:b].mean(axis=1).astype(np.float64)
    n = len(seg) // win
    db = 10 * np.log10(np.mean(seg[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    loud = np.percentile(db, 90)
    on = np.nonzero(db > max(loud - 12, -45))[0]
    onset_s = float(bars[cue] + (on[0] * win / rate if len(on) else 0.0))
    frac = (onset_s - bars[cue]) / (bars[cue + 1] - bars[cue])
    info = {"onset_s": onset_s, "onset_beat": 1 + frac * grid.beats_per_bar, "pickup": False}
    if frac >= 0.5 and cue + 1 < len(bars) - 1:
        cue += 1
        info["pickup"] = True
    info["cue_bar"] = int(cue)
    return cue, info


def snap_grid_to_drums(grid: Grid, drums: np.ndarray, rate: int) -> tuple[Grid, dict]:
    """Shift the whole grid by the median offset between grid beats and the
    strongest drum hits within ±80 ms (so cuts land on the actual transient),
    then settle an undecided half-bar downbeat phase by the kick
    (``grid.resolve_half_bar_phase``)."""
    import librosa      # deferred: librosa is heavy, only the drum-snap path needs it

    sr = 22050
    d = librosa.resample(drums.mean(axis=1), orig_sr=rate, target_sr=sr)
    env = librosa.onset.onset_strength(y=d, sr=sr, hop_length=110)
    times = np.arange(len(env)) * 110 / sr
    thr = np.percentile(env, 90)
    offs = []
    for t in grid.beats:
        lo, hi = np.searchsorted(times, t - 0.08), np.searchsorted(times, t + 0.08)
        if hi - lo >= 5 and env[lo:hi].max() >= thr:
            offs.append(times[lo + int(np.argmax(env[lo:hi]))] - t)
    info = {"drum_hits": len(offs)}
    if len(offs) >= 50:
        off = float(np.median(offs))
        spread = float(np.subtract(*np.percentile(offs, [75, 25])))
        info.update(offset_ms=off * 1000, iqr_ms=spread * 1000)
        if spread < 0.02 and abs(off) <= 0.05:
            grid.beats = np.clip(grid.beats + off, 0, grid.duration)
            info["applied"] = True
    grid, info["half_bar_phase"] = resolve_half_bar_phase(grid, drums, rate)
    return grid, info


def grid_of(record: dict) -> Grid:
    return Grid.from_json(record["grid"])
