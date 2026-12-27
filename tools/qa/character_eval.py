"""Does each figure of ``booth/character.py`` beat chance on songs with known labels? (DJAI-577)

    PYTHONPATH=src python tools/qa/character_eval.py NAME DATA OUT.json [--limit N] [--jobs N]

    energy       DEAM (arousal ratings)        rank correlation of the energy figure with arousal; chance 0
    bright       NSynth test (bright / dark)   chance that a bright note gets the higher figure; chance 0.5
    genre        GTZAN (10 genres)             how often a named genre is the labelled one, chance 0.1; and how often
                                               the 5 nearest songs share the genre, chance 99/999
    sung         Jamendo voice corpus (test)   voice on a beat, on the separated voice part, against hand labels
    groove       Groove MIDI audio             kick pattern against the score, swing against the played style
    instruments  OpenMIC 2018 (test split)     per instrument, chance that a clip with it scores higher; chance 0.5

Licences (DJAI-212: no research-only or non-commercial data, not even for scoring): ``energy`` (DEAM) and ``genre``
(GTZAN) must not be run or quoted until that is cleared; GTZAN has no licence (docs/analysis/OPEN-TEST-DATA.md).

Nothing is fitted or tuned here: every threshold is the module's own, set before the first run. Every interval is a
95 % bootstrap over the clips. Data are evaluation-only and stay outside Git.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import multiprocessing
import tempfile
import zipfile
from pathlib import Path

import numpy as np

SEED = 0
RESAMPLES = 1000


def interval(rows: np.ndarray, stat) -> list[float]:
    rng = np.random.default_rng(SEED)
    values = [stat(rows[rng.integers(0, len(rows), len(rows))]) for _ in range(RESAMPLES)]
    values = [v for v in values if v is not None and np.isfinite(v)]
    return [round(float(np.percentile(values, q)), 3) for q in (2.5, 97.5)] if values else [None, None]


def auc(rows: np.ndarray) -> float | None:
    """``rows``: (score, 0/1). Chance that a positive outscores a negative, ties half."""
    from scipy.stats import rankdata

    score, label = rows[:, 0], rows[:, 1] > 0.5
    pos, neg = int(label.sum()), int((~label).sum())
    if not pos or not neg:
        return None
    return float((rankdata(score)[label].sum() - pos * (pos + 1) / 2) / (pos * neg))


def measured(rows, stat) -> dict:
    rows = np.asarray(rows, float)
    value = stat(rows)
    return {"value": None if value is None else round(float(value), 3), "ci95": interval(rows, stat), "n": len(rows)}


def pick(items: list, limit: int | None) -> list:
    if not limit or limit >= len(items):
        return items
    return [items[i] for i in sorted(np.random.default_rng(SEED).choice(len(items), limit, replace=False))]


def pool_map(fn, items: list, jobs: int) -> list:
    if jobs <= 1:
        return [fn(x) for x in items]
    with multiprocessing.get_context("spawn").Pool(jobs) as pool:
        return pool.map(fn, items, chunksize=4)


def read_audio(path: str, rate: int = 44100) -> np.ndarray:
    from djai.lean import audio_io

    return audio_io.load(path, rate)


# --------------------------------------------------------------------------- energy
def _energy_one(path: str) -> int | None:
    from djai.lean.booth import character

    try:
        return character.energy_of(read_audio(path), 44100, None)["energy"]
    except Exception:  # noqa: BLE001 - a clip that cannot be read is counted as missing
        return None


def run_energy(data: Path, limit, jobs) -> dict:
    from scipy.stats import spearmanr

    with (data / "deam_annotations.csv").open() as f:
        labels = {r["song_id"]: float(r["arousal_mean"]) for r in csv.DictReader(f)}
    files = pick(sorted(p for p in (data / "deam").rglob("*.mp3") if p.stem in labels), limit)
    got = pool_map(_energy_one, [str(p) for p in files], jobs)
    rows = [(v, labels[p.stem]) for p, v in zip(files, got) if v is not None]
    return {"energy_vs_arousal_spearman": measured(rows, lambda a: float(spearmanr(a[:, 0], a[:, 1]).statistic)),
            "chance": 0.0, "unreadable": len(files) - len(rows)}


# --------------------------------------------------------------------------- brightness
def run_bright(data: Path, limit, jobs) -> dict:
    import pyarrow.parquet as pq

    from djai.lean.booth import character

    table = pq.read_table(data / "nsynth_test.parquet", columns=["qualities_str", "audio", "pitch"])
    keep = [i for i, q in enumerate(table["qualities_str"].to_pylist()) if ("bright" in q) != ("dark" in q)]
    keep = pick(keep, limit)
    rows, pitches = [], []
    for i in keep:
        r = table.slice(i, 1).to_pylist()[0]
        x = np.asarray(r["audio"]["array"], np.float32)
        hz = character.energy_of(x, r["audio"]["sampling_rate"], None)["centroid_hz"]
        rows.append((character.brightness(hz), "bright" in r["qualities_str"]))
        pitches.append(r["pitch"])
    rows_a, pitches = np.asarray(rows, float), np.asarray(pitches)
    within = [auc(rows_a[pitches // 12 == o]) for o in np.unique(pitches // 12)]
    return {"bright_over_dark_auc": measured(rows, auc), "chance": 0.5,
            "mean_auc_within_one_octave_of_pitch": round(float(np.mean([v for v in within if v is not None])), 3),
            "bright_notes": int(rows_a[:, 1].sum()), "dark_notes": int(len(rows_a) - rows_a[:, 1].sum())}


# --------------------------------------------------------------------------- genre and likeness
GTZAN = {"blues": "Blues", "classical": "Classical music", "country": "Country", "disco": "Disco",
         "hiphop": "Hip hop music", "jazz": "Jazz", "metal": "Heavy metal", "pop": "Pop music", "reggae": "Reggae",
         "rock": "Rock music"}


def _heard_one(path: str) -> dict | None:
    from djai.lean.booth import character

    try:
        return character.heard(read_audio(path), 44100)
    except Exception:  # noqa: BLE001 - GTZAN has a broken file
        return None


def run_genre(data: Path, limit, jobs) -> dict:
    files = pick(sorted((data / "gtzan").rglob("*.wav")), limit)
    got = pool_map(_heard_one, [str(p) for p in files], jobs)
    have = [(p.parent.name, h) for p, h in zip(files, got) if h]
    sure = [(h["genre"]["names"][0] == GTZAN[g],) for g, h in have if h["genre"]["sure"]]
    named = [(GTZAN[g] in h["genre"]["names"],) for g, h in have if h["genre"]["names"]]
    per = {g: [h["genre"]["names"][0] == GTZAN[g] for t, h in have if t == g and h["genre"]["sure"]] for g in GTZAN}
    emb = np.asarray([h["embedding"] for _, h in have])
    labels = np.asarray([g for g, _ in have])
    sim = emb @ emb.T
    np.fill_diagonal(sim, -np.inf)
    near = np.argsort(-sim, axis=1)[:, :5]
    same = (labels[near] == labels[:, None]).mean(axis=1)
    chance = float(np.mean([(np.sum(labels == g) - 1) / (len(labels) - 1) for g in labels]))
    mean = lambda a: float(a[:, 0].mean())
    return {"sure_genre_is_right": measured(sure, mean), "share_of_songs_named_sure": round(len(sure) / len(have), 3),
            "label_among_the_named": measured(named, mean), "chance": 0.1,
            "right_when_sure_per_genre": {g: [int(sum(v)), len(v)] for g, v in per.items()},
            "nearest5_same_genre": measured(same[:, None], mean), "nearest5_chance": round(chance, 3),
            "unreadable": len(files) - len(have)}


# --------------------------------------------------------------------------- singing
def _labels(path: Path) -> list[tuple[float, float, bool]]:
    rows = (line.split() for line in path.read_text().splitlines() if line.strip())
    return [(float(a), float(b), tag == "sing") for a, b, tag in rows]


def run_sung(data: Path, limit, jobs, seconds: float = 30.0) -> dict:
    """``data``: the unpacked corpus with ``weights/`` holding the pinned voice model. One excerpt a song."""
    from djai.lean import stems_local
    from djai.lean.booth import sheet, song as deck_song

    root = data / "vad" / "jamendo"
    names = [n.strip() for n in (root / "filelists" / "test").read_text().splitlines() if n.strip()]
    settings = {**stems_local.SETTINGS, "weights_dir": str(data / "weights")}
    model = stems_local.load_model("syh", settings)
    spec = stems_local.MODELS["syh"]
    out = []
    for name in pick(names, limit):
        stem = Path(name).stem
        audio = next(p for p in (root / "audio").iterdir() if p.stem == stem)
        labels = _labels(root / "labels" / f"{stem}.lab")
        x = read_audio(str(audio))
        start = max(0.0, min(60.0, len(x) / 44100 - seconds))
        x = x[int(start * 44100):int((start + seconds) * 44100)]
        voice = stems_local.augmented(model, x.T, spec["chunk"], settings["overlap"], 1, settings["tta"],
                                      lambda f: None, 1)[0].T
        bars = int(len(x) / 44100 // 2)                       # bars of 2 s: 120 BPM, four beats of half a second
        song = deck_song.DeckSong(stem, 120.0, 0, bars, {"vocals": voice.astype(np.float32)})
        rows = sheet.sung_rows(sheet._beats_db(song, "vocals"))
        said = np.array([c == "x" for row in rows for c in row])
        truth = np.array([sum(max(0.0, min(b, start + (k + 1) * 0.5) - max(a, start + k * 0.5))
                              for a, b, sing in labels if sing) >= 0.25 for k in range(len(said))])
        out.append({"beats": len(said), "right": int((said == truth).sum()), "sung": int(truth.sum()),
                    "hit": int((said & truth).sum()), "quiet_right": int((~said & ~truth).sum()),
                    "share_said": float(said.mean()), "share_true": float(truth.mean())})
        print(stem, out[-1]["right"], "/", out[-1]["beats"], flush=True)
    rows = np.asarray([[o["hit"], o["sung"], o["quiet_right"], o["beats"] - o["sung"], o["share_said"], o["share_true"]]
                       for o in out], float)
    balanced = lambda a: float((a[:, 0].sum() / max(a[:, 1].sum(), 1) + a[:, 2].sum() / max(a[:, 3].sum(), 1)) / 2)
    return {"beat_balanced_accuracy": measured(rows, balanced), "chance": 0.5,
            "beat_accuracy": round(sum(o["right"] for o in out) / sum(o["beats"] for o in out), 3),
            "always_the_commoner_answer": round(max(p := sum(o["sung"] for o in out) / sum(o["beats"] for o in out), 1 - p), 3),
            "sung_share_mean_error": round(float(np.mean(np.abs(rows[:, 4] - rows[:, 5]))), 3),
            "songs": len(out), "seconds_each": seconds}


# --------------------------------------------------------------------------- groove
KICK, SNARE = {35, 36}, {37, 38, 40}
SWUNG_STYLES, STRAIGHT_STYLES = ("jazz", "swing", "shuffle"), ("rock", "pop", "punk")


def _score_patterns(midi_bytes: bytes, bpm: float) -> dict:
    """What the performance's own notes say: share of beats with a kick, of 2 and 4 with a snare."""
    import mido

    midi = mido.MidiFile(file=io.BytesIO(midi_bytes))
    t, kicks, snares = 0.0, [], []
    for m in midi:
        t += m.time
        if m.type == "note_on" and m.velocity > 0:
            (kicks if m.note in KICK else snares if m.note in SNARE else []).append(t * bpm / 60.0)
    beats = int(t * bpm / 60.0)
    hit = lambda notes, k: any(abs(n - k) <= 0.125 for n in notes)
    on4 = np.mean([hit(kicks, k) for k in range(beats)]) if beats else 0.0
    two_four = np.mean([hit(snares, k) for k in range(1, beats, 2)]) if beats > 1 else 0.0
    return {"beats": beats, "kick_every_beat": float(on4), "snare_2_4": float(two_four)}


def run_groove(data: Path, limit, jobs) -> dict:
    from djai.lean import audio_io
    from djai.lean.booth import character

    with zipfile.ZipFile(data / "groove.zip") as z:
        names = set(z.namelist())
        root = next(n for n in names if n.endswith("info.csv")).rsplit("/", 1)[0]
        rows = [r for r in csv.DictReader(io.TextIOWrapper(z.open(f"{root}/info.csv"), "utf-8"))
                if r["beat_type"] == "beat" and r["time_signature"] == "4-4" and r["audio_filename"]
                and float(r["duration"]) >= 20 and f"{root}/{r['audio_filename']}" in names]
        out = []
        for r in pick(rows, limit):
            with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
                tmp.write(z.read(f"{root}/{r['audio_filename']}"))
                tmp.flush()
                x = audio_io.load(tmp.name, 44100)
            bpm = float(r["bpm"])
            found = character.groove_of(x, 44100, bpm, 0.0)
            truth = _score_patterns(z.read(f"{root}/{r['midi_filename']}"), bpm)
            out.append({**found, **truth, "style": r["style"]})
    result = {"clips": len(out)}
    four = [(o["pattern"] == "four_on_floor", o["kick_every_beat"] >= 0.9) for o in out]
    back = [(o["pattern"] == "backbeat", o["kick_every_beat"] < 0.6 and o["snare_2_4"] >= 0.8) for o in out]
    for name, pairs in (("four_on_floor", four), ("backbeat", back)):
        a = np.asarray(pairs, float)
        said, truly = a[:, 0] > 0.5, a[:, 1] > 0.5
        result[name] = {"said": int(said.sum()), "true": int(truly.sum()),
                        "right_when_said": measured(a[said], lambda v: float(v[:, 1].mean())) if said.any() else None,
                        "chance": round(float(truly.mean()), 3),
                        "found_of_true": round(float(said[truly].mean()), 3) if truly.any() else None}
    result["patterns_said"] = {p: sum(o["pattern"] == p for o in out) for p in {o["pattern"] for o in out} if p}
    swing = []
    for o in out:
        style = o["style"].lower()
        truly = True if any(s in style for s in SWUNG_STYLES) else False if style.split("/")[0] in STRAIGHT_STYLES else None
        if truly is not None:
            swing.append((o["swing_feel"], truly))
    for feel, truly in (("swung", True), ("straight", False)):
        said = [(t == truly,) for f, t in swing if f == feel]
        result[feel] = {"said": len(said), "right_when_said": measured(said, lambda v: float(v[:, 0].mean())) if said else None,
                        "chance": round(float(np.mean([t == truly for _, t in swing])), 3),
                        "found_of_true": round(float(np.mean([f == feel for f, t in swing if t == truly])), 3)}
    result["swing_clips"] = len(swing)
    return result


# --------------------------------------------------------------------------- instruments
OPENMIC = {"mallet percussion": "mallet_percussion"}


def _window_tags(path: str) -> dict | None:
    from djai.lean import genre
    from djai.lean.booth import character

    try:
        x = genre.resample(genre.to_mono(read_audio(path)), 44100, genre.TAG_RATE)
        if genre._TAGGER is None:
            genre._TAGGER = genre.tagger.Cnn14Inference(genre._panns_dir())
        scores = genre._TAGGER.embed(x[:10 * genre.TAG_RATE])[0]
        tags = genre._named(scores, floor=0.0)
        return {n: max(tags.get(label, 0.0) for label in labels) for n, labels in character.INSTRUMENTS.items()}
    except Exception:  # noqa: BLE001 - a clip that cannot be read is counted as missing
        return None


def run_instruments(data: Path, limit, jobs) -> dict:
    from djai.lean.booth import character

    root = data / "openmic" / "openmic-2018"
    test = set((root / "partitions" / "split01_test.csv").read_text().split())
    truth: dict[str, dict[str, bool]] = {}
    with (root / "openmic-2018-aggregated-labels.csv").open() as f:
        for r in csv.DictReader(f):
            if r["sample_key"] in test:
                truth.setdefault(r["sample_key"], {})[r["instrument"]] = float(r["relevance"]) >= 0.5
    keys = pick(sorted(truth), limit)
    got = pool_map(_window_tags, [str(root / "audio" / k[:3] / f"{k}.ogg") for k in keys], jobs)
    result = {}
    for name in character.INSTRUMENTS:
        rows = [(g[name], truth[k][OPENMIC.get(name, name)]) for k, g in zip(keys, got)
                if g and OPENMIC.get(name, name) in truth[k]]
        if not rows:
            result[name] = {"not labelled in this set": True}
            continue
        a = np.asarray(rows, float)
        said = a[a[:, 0] >= character.INSTRUMENT_MIN]
        result[name] = {"auc": measured(rows, auc), "positives": int(a[:, 1].sum()),
                        "said": len(said), "chance": round(float(a[:, 1].mean()), 3),
                        "right_when_said": measured(said, lambda v: float(v[:, 1].mean())) if len(said) else None}
    return {"instruments": result, "clips": len(keys)}


RUNS = {"energy": run_energy, "bright": run_bright, "genre": run_genre, "sung": run_sung, "groove": run_groove,
        "instruments": run_instruments}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", choices=sorted(RUNS))
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    result = RUNS[a.name](a.data, a.limit, a.jobs)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
