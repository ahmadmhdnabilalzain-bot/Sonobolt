"""Validation of the music package against outside truth. Prints and returns plain numbers.

python -m djai.lean.music.validate chords|melody|hooks|clash|sheets [--split dev|test|all]

Datasets, all kept under ``$DJAI_WORK/datasets`` and never in git:
* GuitarSet (CC-BY-4.0, zenodo.org/record/3371780): 180 solo-guitar comp excerpts with leadsheet chords,
  beats and key. Players 00-02 were used for tuning (dev), 03-05 only for the reported number (test).
* tiny AAM (CC-BY-4.0, zenodo.org/record/6771120): 20 algorithmically composed multitrack songs with
  chords, keys per segment and melody notes. Tuning used only the first 10 songs; test = last 10.
Neither is pop with singing: they test the decoder, not its quality on the set's songs.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import chords as ch

WORK = Path(os.environ.get("DJAI_WORK", "."))
DATA = WORK / "datasets"
THREADS = 4
_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8,
       "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}
_MAJOR_LIKE = ("maj", "7", "maj7", "maj6", "9", "sus4(b7)")
_MINOR_LIKE = ("min", "min7", "min6", "minmaj7", "min9")


def _load(path, sr=ch.SR):
    import librosa
    return librosa.load(str(path), sr=sr, mono=True)[0]


def _gt_chord(label: str):
    """(root pc, is minor or None when the quality is neither) from 'D#:maj' or 'A#maj'."""
    m = re.match(r"([A-G][#b]?):?([^/]*)", label)
    if not m or m.group(1) not in _PC:
        return None
    q = m.group(2)
    return _PC[m.group(1)], (False if q in _MAJOR_LIKE else True if q in _MINOR_LIKE else None)


def guitarset_items(split: str = "all") -> list[str]:
    files = sorted(glob.glob(str(DATA / "guitarset" / "ann" / "*_comp.jams")))
    keep = {"dev": ("00", "01", "02"), "test": ("03", "04", "05"), "all": ("00", "01", "02", "03", "04", "05")}[split]
    return [f for f in files if Path(f).name[:2] in keep]


def load_guitarset(jams_path: str) -> dict:
    d = json.loads(Path(jams_path).read_text())
    by = {}
    for a in d["annotations"]:
        by.setdefault(a["namespace"], []).append(a)
    bp = by["beat_position"][0]["data"]
    beats = np.array([x["time"] for x in bp])
    pos = np.array([x["value"]["position"] - 1 for x in bp])
    bar = np.array([x["value"]["measure"] for x in bp]) - bp[0]["value"]["measure"]
    dur = float(d["file_metadata"]["duration"])
    sheet = by["chord"][0]["data"]           # first chord annotation = the leadsheet the player was given
    mids = (beats + np.append(beats[1:], dur)) / 2
    gt = []
    for t in mids:
        row = next((c for c in sheet if c["time"] <= t < c["time"] + c["duration"]), None)
        gt.append(_gt_chord(row["value"]) if row else None)
    tonic, mode = by["key_mode"][0]["data"][0]["value"].split(":")
    wav = DATA / "guitarset" / "mic" / (Path(jams_path).stem + "_mic.wav")
    return {"id": Path(jams_path).stem, "audio": _load(wav), "bass": None, "beats": beats, "pos": pos, "bar": bar,
            "end": dur, "bpb": int(bp[0]["value"]["num_beats"]), "gt": gt,
            "keys": [(_PC[tonic], mode == "minor")] * (int(bar.max()) + 1)}


def _arff_rows(path: Path) -> list[list[str]]:
    body = [line for line in path.read_text().splitlines() if line.strip() and not line.startswith("@")]
    return list(csv.reader(body, quotechar="'", skipinitialspace=True))


def aam_ids(split: str = "all") -> list[str]:
    ids = sorted(Path(f).name[:4] for f in glob.glob(str(DATA / "tinyaam" / "x" / "annotations" / "*_beatinfo.arff")))
    return {"dev": ids[:10], "test": ids[10:], "all": ids}[split]


def aam_roles(song: str) -> dict:
    """Instrument -> role from the generator names in the segments file."""
    x = DATA / "tinyaam" / "x"
    roles: dict[str, str] = {}
    for row in _arff_rows(x / "annotations" / f"{song}_segments.arff"):
        instruments = row[4].strip("[]").split(",")
        generators = row[5].strip("[]").split(",")
        for inst, gen in zip(instruments, generators):
            if inst and gen:
                roles.setdefault(inst, gen)
    return roles


def load_aam(song: str) -> dict:
    x = DATA / "tinyaam" / "x"
    rows = _arff_rows(x / "annotations" / f"{song}_beatinfo.arff")
    beats = np.array([float(r[0]) for r in rows])
    pos = np.array([int(r[2]) for r in rows]) - 1
    bar = np.cumsum(pos == 0) - 1       # the file's bar count restarts with each segment
    gt = [_gt_chord(r[3]) if r[3] else None for r in rows]
    seg = _arff_rows(x / "annotations" / f"{song}_segments.arff")
    seg_t = np.array([float(r[0]) for r in seg])
    keys = []
    for b in range(int(bar.max()) + 1):
        t = float(beats[np.argmax(bar == b)])
        k = seg[int(np.searchsorted(seg_t, t + 1e-3, side="right")) - 1][3]
        c = _gt_chord(k)
        keys.append((c[0], bool(c[1])))
    parts, bass = [], []
    for inst, gen in aam_roles(song).items():
        if gen.startswith("Rhythm") or gen.startswith("Melody"):
            continue
        y = _load(x / "audio-multitracks-mp3" / f"{song}_{inst}.mp3")
        (bass if gen.startswith("Bass") else parts).append(y)
    n = max(len(p) for p in parts + bass)
    pad = lambda ys: sum(np.pad(y, (0, n - len(y))) for y in ys) if ys else np.zeros(n)
    bass_y = pad(bass)
    return {"id": song, "audio": pad(parts) + bass_y, "bass": bass_y if bass else None, "beats": beats, "pos": pos,
            "bar": bar, "end": n / ch.SR, "bpb": int(pos.max()) + 1, "gt": gt, "keys": keys}


def score_chords(states: np.ndarray, gt: list) -> dict:
    """Beat-weighted: root recall, and major/minor recall over beats whose truth is major or minor."""
    root_ok = root_n = mm_ok = mm_n = 0
    for s, g in zip(states, gt):
        if g is None:
            continue
        root_n += 1
        hit = s != ch.NO_CHORD and ch.STATES[s][0] == g[0]
        root_ok += hit
        if g[1] is not None:
            mm_n += 1
            mm_ok += hit and (ch.STATES[s][1] in ch.MINOR_QUALITIES) == g[1]
    return {"root_ok": int(root_ok), "root_n": root_n, "mm_ok": int(mm_ok), "mm_n": mm_n}


def _key_index(tonic: int, minor: bool) -> int:
    return tonic + (12 if minor else 0)


def eval_item(item: dict, baseline_key: bool = True) -> dict:
    chroma = ch.beat_chroma(item["audio"], item["bass"], item["beats"], item["end"])
    dec = ch.decode_chords(chroma, item["pos"], item["bpb"])
    res = score_chords(dec["states"], item["gt"])
    key = ch.decode_key(chroma, dec["states"], item["bar"])
    truth = max(set(item["keys"]), key=item["keys"].count)
    res["key_truth"] = ch.key_name(_key_index(*truth))
    res["key"] = key["key"]
    res["key_ok"] = key["key"] == res["key_truth"]
    res["key_margin"] = key["margin"]
    res["n_truth_keys"] = len(set(item["keys"]))
    path = [next(i for i, s in enumerate(key["segments"]) if s["start_bar"] <= b < s["end_bar"]) for b in range(len(item["keys"]))]
    res["key_bar_ok"] = int(sum(key["segments"][p]["key"] == ch.key_name(_key_index(*t)) for p, t in zip(path, item["keys"])))
    res["key_bar_n"] = len(item["keys"])
    res["key_changes"] = key["key_changes"]
    res["truth_changes"] = sum(a != b for a, b in zip(item["keys"][:-1], item["keys"][1:]))
    if baseline_key:
        from ..setplan import estimate_key
        res["ks_key"] = estimate_key(item["audio"], ch.SR)["key"]
    res["id"] = item["id"]
    # reliability of the confidence number
    res["conf"] = [(float(m), bool(g is not None and s != ch.NO_CHORD and ch.STATES[s][0] == g[0]))
                   for m, s, g in zip(dec["margin"], dec["states"], item["gt"]) if g is not None]
    return res


def _run_guitarset(path: str) -> dict:
    return eval_item(load_guitarset(path))


def _run_aam(song: str) -> dict:
    return eval_item(load_aam(song))


def summarize(rows: list[dict]) -> dict:
    tot = {k: sum(r[k] for r in rows) for k in ("root_ok", "root_n", "mm_ok", "mm_n", "key_bar_ok", "key_bar_n")}
    ks = [str(r.get("ks_key", "")).replace("C#", "Db").replace("Db", "Db") for r in rows]
    norm = lambda k: k.replace("C#", "Db").replace("Gb", "F#").replace("D#", "Eb").replace("G#", "Ab").replace("A#", "Bb")
    conf = np.array([c for r in rows for c in r["conf"]], float)
    terc = np.quantile(conf[:, 0], [1 / 3, 2 / 3]) if len(conf) else [0, 0]
    return {"n": len(rows),
            "chord_root_recall": round(tot["root_ok"] / max(tot["root_n"], 1), 3),
            "chord_majmin_recall": round(tot["mm_ok"] / max(tot["mm_n"], 1), 3),
            "key_exact": round(float(np.mean([r["key_ok"] for r in rows])), 3),
            "key_bars_exact": round(tot["key_bar_ok"] / max(tot["key_bar_n"], 1), 3),
            "krumhansl_songwide_key_exact": round(float(np.mean([norm(k) == norm(r["key_truth"]) for k, r in zip(ks, rows)])), 3),
            "key_relative_errors": sum(not r["key_ok"] and r["key"].split()[1] != r["key_truth"].split()[1] for r in rows),
            "root_recall_by_confidence_tercile": [round(float(conf[conf[:, 0] <= terc[0], 1].mean()), 3),
                                                  round(float(conf[(conf[:, 0] > terc[0]) & (conf[:, 0] <= terc[1]), 1].mean()), 3),
                                                  round(float(conf[conf[:, 0] > terc[1], 1].mean()), 3)] if len(conf) else None,
            "truth_key_changes": sum(r["truth_changes"] for r in rows),
            "found_key_changes": sum(r["key_changes"] for r in rows)}


def chords_report(split: str = "test") -> dict:
    with ProcessPoolExecutor(THREADS) as ex:
        gs = list(ex.map(_run_guitarset, guitarset_items(split)))
        aam = list(ex.map(_run_aam, aam_ids(split)))
    return {"split": split, "guitarset": summarize(gs), "aam": summarize(aam), "aam_rows": [
        {k: r[k] for k in ("id", "key", "key_truth", "key_changes", "truth_changes")} for r in aam]}


# Chord sheets the reference build already cites (tools/qa/chorus_ref/refs_raw.py), capo applied so these are
# sounding chords, reduced to root and mode. User-submitted tabs: a rough check, not a transcription.
SHEETS = {"05": {"tonic": "D minor", "chords": ("Dm", "C", "Gm", "Bb", "F", "Am", "G")},
          "11": {"tonic": "Bb minor", "chords": ("Bbm", "Gb", "Ab", "Ebm", "Fm", "F")},
          "16": {"tonic": "F minor", "chords": ("Fm", "Eb", "Db", "Bbm")},
          "17": {"tonic": "E minor", "chords": ("Em", "Am", "Bm", "B")},
          "23": {"tonic": "C# minor", "chords": ("C#m", "F#m", "A", "E", "B", "G#m", "D")}}


def _result(nn: str) -> dict:
    return json.loads((WORK / "out" / f"music_{nn}.json").read_text(encoding="utf-8"))


def _pc_mode(name: str) -> tuple[int, bool] | None:
    """(root, minor) of a chord name; None for N."""
    m = re.match(r"([A-G][#b]?)(.*)", name)
    if not m:
        return None
    return _PC[m.group(1)], m.group(2).startswith("m") and not m.group(2).startswith("maj")


def sheets_report(_split: str = "all") -> dict:
    """Share of bars whose decoded chord is in the song's sheet, against the chance of landing in it."""
    rows = []
    for nn, sheet in SHEETS.items():
        res = _result(nn)
        allowed = {_pc_mode(c) for c in sheet["chords"]}
        heard = [x for x in map(_pc_mode, res["chords"]["per_bar"]) if x is not None]
        tonic, mode = sheet["tonic"].split()
        rows.append({"song": nn, "bars_chord_in_sheet": round(float(np.mean([x in allowed for x in heard])), 3),
                     "chance": round(len(allowed) / 24, 3), "key": res["key"]["key"], "sheet_tonic": sheet["tonic"],
                     "key_ok": _PC[res["key"]["key"].split()[0]] == _PC[tonic] and res["key"]["mode"] == mode,
                     "songwide_krumhansl": (res.get("songwide_key_for_comparison") or {}).get("key")})
    return {"songs": rows, "mean_in_sheet": round(float(np.mean([r["bars_chord_in_sheet"] for r in rows])), 3),
            "mean_chance": round(float(np.mean([r["chance"] for r in rows])), 3),
            "key_ok": sum(r["key_ok"] for r in rows), "n": len(rows)}


def load_aam_melody(song: str) -> dict:
    """Melody-instrument audio, the same mixed with the chord parts, and its notes as (onset s, pitch)."""
    x = DATA / "tinyaam" / "x"
    roles = aam_roles(song)
    tracks = {i: _load(x / "audio-multitracks-mp3" / f"{song}_{i}.mp3") for i, g in roles.items()
              if g.startswith("Melody") or g.startswith("Chord")}
    n = max(map(len, tracks.values()))
    mix = lambda names: sum(np.pad(tracks[i], (0, n - len(tracks[i]))) for i in names)
    melody = [i for i, g in roles.items() if g.startswith("Melody")]
    backing = [i for i, g in roles.items() if g.startswith("Chord")]
    path = x / "annotations" / f"{song}_onsets.arff"
    header = re.compile(r"@ATTRIBUTE 'Onset events of (\w+)'")
    columns = [m.group(1) for m in map(header.match, path.read_text().splitlines()) if m]
    notes = []
    for row in _arff_rows(path):
        pitches = []
        for inst in melody:
            pitches += [int(v) for v in re.findall(r"\d+", row[columns.index(inst) + 1])]
        if len(pitches) == 1:
            notes.append((float(row[0]), pitches[0]))
    beats = np.array([float(r[0]) for r in _arff_rows(x / "annotations" / f"{song}_beatinfo.arff")])
    return {"melody": mix(melody), "mixed": mix(melody + backing), "notes": notes, "beats": beats, "end": n / ch.SR}


def _melody_item(song: str) -> dict:
    from . import melody as mel
    item = load_aam_melody(song)
    edges = mel.step_edges(item["beats"], item["end"])
    idx = np.clip(np.searchsorted(edges, np.array([t for t, _ in item["notes"]]) + 0.03) - 1, 0, len(edges) - 2)
    want = np.array([p for _, p in item["notes"]], float)
    mono = mel.vocal_steps(item["melody"], ch.SR, item["beats"], item["end"])[idx]
    line = mel.riff_steps(item["mixed"], ch.SR, item["beats"], item["end"])[idx]
    has_mono, has_line = np.isfinite(mono), np.isfinite(line)
    return {"song": song, "notes": len(want), "mono_voiced": int(has_mono.sum()),
            "mono_within_half_semitone": int((np.abs(mono[has_mono] - want[has_mono]) <= 0.5).sum()),
            "line_pitch_class": int((np.round(line[has_line]) % 12 == want[has_line] % 12).sum()),
            "line_voiced": int(has_line.sum())}


def _voiced_bar_agreement() -> list[float]:
    """Per song: does a bar with pitch agree with the analysis' own vocal-activity flag?"""
    out = []
    for path in sorted((WORK / "out").glob("music_[0-9][0-9].json")):
        res = json.loads(path.read_text(encoding="utf-8"))
        record = json.loads((WORK / "tracks" / res["track"] / "analysis.json").read_text(encoding="utf-8"))
        steps = np.array([np.nan if v is None else v for v in res["melody"]["vocal_midi_per_step"]])
        beats, bars = np.array(record["grid"]["beats"]), np.array(record["grid"]["bars"])
        starts = np.searchsorted(beats, bars - 1e-3) * res["steps_per_beat"]
        voiced = np.array([np.isfinite(steps[a:b]).mean() > 0.1 if b > a else False for a, b in zip(starts[:-1], starts[1:])])
        active = np.asarray(record["bars"]["vocal_active"], float) > 0.5
        n = min(len(voiced), len(active))
        out.append(float((voiced[:n] == active[:n]).mean()))
    return out


def melody_report(split: str = "test") -> dict:
    """pYIN and the line tracker against known melody notes, at the 16th step holding each onset."""
    with ProcessPoolExecutor(THREADS) as ex:
        rows = list(ex.map(_melody_item, aam_ids(split)))
    tot = {k: sum(r[k] for r in rows) for k in rows[0] if k != "song"}
    agreement = _voiced_bar_agreement()
    return {"split": split, "songs": len(rows), "notes": tot["notes"],
            "melody_alone_within_half_semitone": round(tot["mono_within_half_semitone"] / max(tot["mono_voiced"], 1), 3),
            "melody_alone_voiced_share": round(tot["mono_voiced"] / tot["notes"], 3),
            "line_over_chords_pitch_class": round(tot["line_pitch_class"] / max(tot["line_voiced"], 1), 3),
            "chance_pitch_class": round(1 / 12, 3),
            "real_songs_voiced_bar_agrees_with_vocal_activity": round(float(np.mean(agreement)), 3) if agreement else None,
            "real_songs_n": len(agreement)}


def _import_tool(*parts: str):
    import importlib.util
    path = Path(__file__).resolve().parents[4].joinpath("tools", "qa", *parts)
    spec = importlib.util.spec_from_file_location(parts[-1].replace(".py", "") + "_tool", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chorus_truth() -> dict:
    """Song -> chorus bars. Tuning: tools/qa/chorus_ref (01-30). Held out: gt_chorus.json (31-40)."""
    out = {}
    ref = _import_tool("chorus_ref", "evaluate.py")
    for nn, entry in ref.REF["songs"].items():
        d = WORK / "tracks" / nn
        if entry["source_type"] == "none" or not (d / "structure.json").exists():
            continue
        st = json.loads((d / "structure.json").read_text(encoding="utf-8"))
        spans = [(r["start"], r["end"]) for r in ref.ref_bars(d, entry, False, st)]
        if spans:
            out[nn] = {"set": "dev", "chorus": spans}
    gt = _import_tool("newcorpus", "eval_struct.py")
    for nn, g in gt.GT.items():
        if nn.startswith("_"):
            continue
        rec = json.loads((WORK / "tracks" / nn / "analysis.json").read_text(encoding="utf-8"))
        bars, bpb = np.asarray(rec["grid"]["bars"], float), int(rec["grid"]["beats_per_bar"])
        out[nn] = {"set": "test", "chorus": [(gt.start_bar(a, bars, bpb), gt.end_bar(b, bars, bpb)) for a, b in g["chorus"]]}
    return out


def _hit(start: int, end: int, chorus: list) -> bool:
    """Is at least half of this pick inside the chorus?"""
    inside = sum(any(a <= b < z for a, z in chorus) for b in range(start, end))
    return inside >= 0.5 * (end - start)


def _rescored(rows: list[dict], weights: dict) -> list[dict]:
    total = sum(weights.values())
    return [{**r, "score": sum(w * r[k] for k, w in weights.items()) / total} for r in rows]


def hooks_report(_split: str = "all", weights: dict | None = None) -> dict:
    """Does the top passage land in the labelled chorus? Against plain alternatives and chance.
    ``no_lyric_part`` matters most on 31-40: gt_chorus is defined as the most repeated lyric block."""
    from .hook import WEIGHTS
    weights = weights or WEIGHTS
    variants = {"hook": weights, "no_lyric_part": {k: v for k, v in weights.items() if k != "lyric_repeat"}}
    truth = chorus_truth()
    tally: dict = {}
    rows = []

    def add(group, name, value):
        tally.setdefault(group, {}).setdefault(name, []).append(float(value))

    for nn, t in sorted(truth.items()):
        if not (WORK / "out" / f"music_{nn}.json").exists():
            continue
        res = _result(nn)
        rec = json.loads((WORK / "tracks" / nn / "analysis.json").read_text(encoding="utf-8"))
        st = json.loads((WORK / "tracks" / nn / "structure.json").read_text(encoding="utf-8"))
        mix = np.asarray(rec["bars"]["mix_db"], float)
        loudness = lambda r: float(mix[r["start_bar"]:r["end_bar"]].mean()) if mix[r["start_bar"]:r["end_bar"]].size else -120.0
        row = {"song": nn, "set": t["set"]}
        for pool_name, pool in (("sections", res["hook"]["sections"]), ("windows", res["hook"]["windows_no_structure"])):
            for v_name, w in variants.items():
                top = max(_rescored(pool, w), key=lambda r: r["score"])
                hit = _hit(top["start_bar"], top["end_bar"], t["chorus"])
                add(t["set"], f"{v_name}_{pool_name}", hit)
                row[f"{v_name}_{pool_name}"] = [top["start_bar"], top["end_bar"], hit]
            loud = max(pool, key=loudness)
            add(t["set"], f"loudest_{pool_name}", _hit(loud["start_bar"], loud["end_bar"], t["chorus"]))
            add(t["set"], f"chance_{pool_name}", np.mean([_hit(r["start_bar"], r["end_bar"], t["chorus"]) for r in pool]))
        if st.get("mix_chorus"):
            mc = st["mix_chorus"]
            add(t["set"], "engine_mix_chorus_not_independent", _hit(mc["start_bar"], mc["end_bar"], t["chorus"]))
        rows.append(row)
    summary = {g: {"songs": max(len(v) for v in names.values()),
                   **{k: round(float(np.mean(v)), 3) for k, v in sorted(names.items())}} for g, names in tally.items()}
    return {"summary": summary, "songs": rows}


def _chorus_bars(nn: str) -> list:
    st = json.loads((WORK / "tracks" / nn / "structure.json").read_text(encoding="utf-8"))
    return [(s["start_bar"], s["end_bar"]) for s in st.get("sections", [])
            if s.get("label") == "chorus" and s["end_bar"] - s["start_bar"] >= 8]


def _self_clash(nn: str) -> dict | None:
    from .clash import clash, passage
    spans = _chorus_bars(nn)
    if len(spans) < 2:
        return None
    d = WORK / "tracks" / nn
    a = passage(d, spans[0][0], spans[0][0] + 8, ("other", "bass"))
    b = passage(d, spans[1][0], spans[1][0] + 8, ("other", "bass"))
    return {"song": nn, "by_shift": {n: clash(a, b, n)["clash"] for n in range(-6, 7)}}


def _song_passage(nn: str):
    from .clash import passage
    spans = _chorus_bars(nn)
    return (nn, passage(WORK / "tracks" / nn, spans[0][0], spans[0][0] + 8, ("other", "bass"))) if spans else None


def clash_report(_split: str = "all") -> dict:
    """Self-check only: a chorus against the song's later chorus, shifted. No listener rated any of this."""
    from scipy.stats import spearmanr

    from ..setplan import camelot_distance
    from .clash import clash
    nns = sorted(p.name for p in (WORK / "tracks").iterdir())
    with ProcessPoolExecutor(THREADS) as ex:
        selfs = [r for r in ex.map(_self_clash, nns) if r]
        items = [r for r in ex.map(_song_passage, nns) if r]
    curve = {n: round(float(np.mean([r["by_shift"][n] for r in selfs])), 1) for n in range(-6, 7)}
    below = lambda n: float(np.mean([r["by_shift"][0] < r["by_shift"][n] for r in selfs]))
    keys = {nn: _result(nn)["key"]["camelot"] for nn, _ in items}
    pairs = []
    for i, (na, a) in enumerate(items):
        for nb, b in items[i + 1:]:
            pairs.append((clash(a, b)["clash"], camelot_distance(keys[na], keys[nb]),
                          camelot_distance(a.camelot, b.camelot) if a.camelot and b.camelot else np.nan))
    arr = np.array(pairs, float)
    lo, hi = np.quantile(arr[:, 0], [0.25, 0.75])
    near, far = arr[:, 1] <= 1, arr[:, 1] >= 4
    return {"self_check_songs": len(selfs), "mean_clash_by_semitone_shift": curve,
            "share_unshifted_below_plus_minus_1": round((below(1) + below(-1)) / 2, 3),
            "share_unshifted_below_tritone": round((below(6) + below(-6)) / 2, 3),
            "cross_song_pairs": len(pairs), "cross_song_clash_quartiles": [round(float(lo), 1), round(float(hi), 1)],
            "spearman_clash_vs_camelot_new_key": round(float(spearmanr(arr[:, 0], arr[:, 1]).statistic), 3),
            "spearman_clash_vs_camelot_songwide_key": round(float(spearmanr(arr[:, 0], arr[:, 2], nan_policy="omit").statistic), 3),
            "camelot_compatible_pairs": int(near.sum()),
            "camelot_compatible_but_top_quartile_clash": round(float((arr[near, 0] >= hi).mean()), 3) if near.any() else None,
            "camelot_far_pairs": int(far.sum()),
            "camelot_far_but_bottom_quartile_clash": round(float((arr[far, 0] <= lo).mean()), 3) if far.any() else None}


def main() -> None:
    ap = argparse.ArgumentParser()
    reports = {"chords": chords_report, "melody": melody_report, "hooks": hooks_report, "clash": clash_report, "sheets": sheets_report}
    ap.add_argument("what", choices=list(reports))
    ap.add_argument("--split", default="test", help="dev or test for chords and melody; other reports ignore it")
    a = ap.parse_args()
    out = reports[a.what](a.split)
    print(json.dumps(out, indent=1))
    (WORK / "out" / f"music_validate_{a.what}_{a.split}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
