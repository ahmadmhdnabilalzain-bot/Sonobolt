"""The DJAI-241 scoreboard (tools/qa/stems_scoreboard.py) on fixture data: no audio, no model."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa"))
import stems_scoreboard as S  # noqa: E402


def _stemlab():
    clips = [{"id": "m00", "kind": "musdb", "genre": "EDM/electronic", "track": "PR - Oh No"},
             {"id": "m01", "kind": "musdb", "genre": "EDM/electronic", "track": "PR - Happy Daze"},
             {"id": "m02", "kind": "musdb", "genre": "Metal/rock", "track": "Timboz - Pony"},
             {"id": "s30", "kind": "song", "genre": "EDM"}]
    sdr = {"msst-bsroformer-4stem-ep17": {c: {"vocals": [9.0, 8.5], "drums": [10.0 + i, 9.0], "bass": [8.0, 7.0],
                                              "other": [6.0, 5.0], "instrumental": [16.0, 15.0]}
                                          for i, c in enumerate(("m00", "m01", "m02"))},
           "anvuew-bsroformer-vocals-ft1": {c: {"vocals": [12.0, 11.0]} for c in ("m00", "m01", "m02")},
           "avg2:vocals": {c: {"vocals": [12.5, 11.5]} for c in ("m00", "m01", "m02")}}
    judge = {"msst-bsroformer-4stem-ep17|msst-mega53-bsroformer": {"s30": {"score": 7.0}, "m00": {"score": 8.0}},
             "msst-bsroformer-4stem-ep17|anvuew-bsroformer-vocals-ft1": {"s30": {"score": 7.5}}}
    return {"clips": clips, "sdr": sdr, "judge": judge}


def _rows(path: Path):
    rows = []
    for i, (clip, track) in enumerate((("l00", "wainwright-fdt-y"), ("l01", "deadrobot-orion"), ("l02", "pascoe-file-bomb"),
                                       ("l03", "wainwright-sizzle"))):
        for model, drums, bass in (("cascade", 6.0 + i, 9.0 + i), ("ft-drums", 7.0 + i, 9.0 + i), ("ft-bass", 6.0 + i, 8.9 + i + (i % 2) * 0.3),
                                   ("pub-a", 6.5 + i, 9.0 + i), ("pub-b", 5.0 + i, 7.0 + i)):
            for stem, v in (("drums", drums), ("bass", bass)):
                rows.append({"model": model, "clip": clip, "track": track, "genre": "electronic", "set": "licence-safe",
                             "stem": stem, "metric": "sdr", "value": v})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_genres_follow_the_pre_registered_sets_then_the_sources_words():
    assert S.genre_of("electronic", "wainwright-fdt-y") == "Electronic/EDM"
    assert S.genre_of("orchestral / metal chords with 808", "arteshtorm-mirage-or-quantum") == "Rock/metal"
    assert S.genre_of("Metal/rock") == "Rock/metal"
    assert S.genre_of("indie rock / folk (lead and backing vocals)") == "Indie/folk"
    assert S.genre_of("funk / neo-soul (live-played)") == "World/funk"
    assert S.genre_of("Rap/hip-hop") == "Hip-hop/rap"
    assert S.genre_of("Reggae (nearest to reggaeton/latin)") == "Reggae"
    assert S.genre_of("Pop/ballad (quietest drums among Pop/Rock)") == "Pop/ballad"
    assert S.genre_of("unstated (band: vocals, drums)") == "Other"


def test_interval_resamples_tracks_not_clips():
    rng = np.random.default_rng(0)
    assert S.cluster_boot([1.0, 2.0], ["a", "a"], 500, rng) is None          # one track: no interval
    lo, hi = S.cluster_boot([0.0, 0.0, 0.0, 10.0], ["a", "a", "a", "b"], 4000, rng)
    # two tracks: the mean is 0 (only a drawn) or 10 (only b) or 2.5 (both): the interval spans the extremes
    assert lo == pytest.approx(0.0) and hi == pytest.approx(10.0)
    lo, hi = S.cluster_boot([5.0] * 6, list("abcdef"), 500, rng)
    assert lo == hi == 5.0


def test_table_uses_sdr_where_true_stems_exist_and_the_judge_only_where_none_do(tmp_path):
    rows = S.load([_write(tmp_path / "res.json", _stemlab()), _rows(tmp_path / "parts.jsonl")])
    doc = S.build(rows, boot=500)
    cols = {(c["genre"], c["stem"]): c["metric"] for c in doc["columns"]}
    assert cols[("Electronic/EDM", "drums")] == "sdr"        # the song window s30 has no truth, MUSDB EDM does
    assert ("Electronic/EDM", "melody") in cols and ("Rock/metal", "vocals") in cols
    assert all(s in S.STEMS for _, s in cols) and "instrumental" not in str(cols)
    ep17 = doc["table"]["msst-bsroformer-4stem-ep17"]
    edm_drums = ep17["Electronic/EDM|drums"]
    assert edm_drums["metric"] == "sdr" and edm_drums["n"] == 2 and edm_drums["mean"] == 10.5   # m00, m01 (s30 is judge)
    assert ep17["Electronic/EDM|melody"]["mean"] == 6.0                                          # MUSDB other = melody
    assert ep17["Rock/metal|drums"]["ci95"] is None                                              # one track
    assert doc["table"]["cascade"]["Electronic/EDM|drums"]["n"] == 4                             # licence-safe EDM
    assert "avg2:vocals" not in doc["models"]                                                    # combinations are out
    assert "avg2:vocals" in S.build(S.load([tmp_path / "res.json"], combos=True), boot=50)["models"]


def test_a_part_is_named_sonobolt_only_when_it_beats_the_best_public_row(tmp_path):
    rows = S.load([_rows(tmp_path / "parts.jsonl")])
    doc = S.build(rows, boot=1000)
    v = doc["verdicts"]
    d = v["ft-drums"]
    assert d["best_public"] == "pub-a" and d["mean_diff_db"] == 0.5 and d["named"]          # beats pub-a by 0.5 on every clip
    assert d["name"] == "Sonobolt Drums (fine-tuned head)" and d["vs_cascade"]["mean_diff_db"] == 1.0
    assert not v["ft-bass"]["named"] and v["ft-bass"]["best_public"] == "pub-a"
    assert doc["names"]["ft-bass"].startswith("ft-bass (not named: does not beat pub-a")
    assert doc["names"]["ft-drums"] == "Sonobolt Drums (fine-tuned head)"
    assert S.is_public("pub-a") and not S.is_public("cascade") and not S.is_public("tuned") and not S.is_public("avg2:vocals")


def test_the_tuned_configuration_is_named_per_stem_only_above_the_best_public_row(tmp_path):
    rows = S.load([_rows(tmp_path / "parts.jsonl")])
    tuned = []
    for r in rows:
        if r["model"] == "cascade":
            tuned.append({**r, "model": "tuned", "value": r["value"] + (2.0 if r["stem"] == "drums" else 0.0)})
    doc = S.build(rows + tuned, boot=500)
    v = doc["verdicts"]
    assert v["tuned|drums"]["named"] and v["tuned|drums"]["name"] == "Sonobolt Drums (tuned configuration)"
    assert v["tuned|drums"]["mean_diff_db"] == 1.5                     # against pub-a, never against the cascade or ft-*
    assert not v["tuned|bass"]["named"] and v["tuned|bass"]["why"] == "interval reaches zero or below"
    assert doc["names"]["tuned"] == "tuned configuration (ours: Sonobolt Drums (tuned configuration))"


def test_held_out_split_keeps_only_the_clips_no_tuning_choice_saw(tmp_path):
    res = _stemlab()
    res["split"] = {"m00": "held-out", "m01": "tune", "m02": "held-out"}
    rows = S.load([_write(tmp_path / "res.json", res)], split="held-out")
    assert {r["clip"] for r in rows if r["set"] == "musdb"} == {"m00", "m02"}
    parts = S.load([_rows(tmp_path / "parts.jsonl")], split="held-out")
    import stems_split as SP
    side = SP.assign(SP.licence_safe_clips())
    assert {r["track"] for r in parts} == {t for t in ("wainwright-fdt-y", "deadrobot-orion", "pascoe-file-bomb", "wainwright-sizzle")
                                           if side[t] == SP.HELD_OUT}


def test_markdown_is_one_table_with_n_and_intervals_and_the_cli_writes_both_files(tmp_path):
    res = _write(tmp_path / "res.json", _stemlab())
    parts = _rows(tmp_path / "parts.jsonl")
    assert S.main([str(res), str(parts), "--out", str(tmp_path / "sb"), "--boot", "300"]) == 0
    md = (tmp_path / "sb.md").read_text()
    doc = json.loads((tmp_path / "sb.json").read_text())
    assert md.count("| Model |") == 1 and "Electronic/EDM drums (SDR)" in md and " n4" in md and "[" in md
    assert "Sonobolt Drums (fine-tuned head)" in md and "not named" in md and "best public row" in md
    assert len(doc["songs"]) == 8 and doc["method"]["boot"] == 300


def _write(path: Path, obj) -> Path:
    path.write_text(json.dumps(obj))
    return path


def test_eval_clips_writes_licence_safe_windows_in_stemlab_layout(tmp_path, monkeypatch):
    import soundfile as sf
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "stemtrain"))
    import eval_clips as E
    sr, rng = 44100, np.random.default_rng(1)
    files = []
    for role in ("drums", "bass", "melody"):                       # an instrumental: no vocals
        p = tmp_path / "ls" / f"{role}.wav"
        p.parent.mkdir(exist_ok=True)
        sf.write(str(p), (rng.standard_normal((sr * 35, 2)) * 0.3).astype(np.float32), sr, subtype="FLOAT")
        files.append({"path": f"{role}.wav", "role": role})
    track = {"id": "wainwright-fdt-y", "genre": "electronic", "licence_id": "CC-BY-3.0", "attribution": "x", "files": files}
    monkeypatch.setattr(E.LS, "load_index", lambda: [track])
    monkeypatch.setattr(E.LF, "fetch_track", lambda t, root, net: {"id": t["id"], "ok": 3, "missing": []})
    out = tmp_path / "clips"
    out.mkdir()
    meta = E.licence_safe(out, tmp_path / "ls")
    assert meta[0]["kind"] == "ref" and meta[0]["roles"] == ["bass", "drums", "melody"] and meta[0]["track"] == "wainwright-fdt-y"
    d = out / meta[0]["id"]
    x = {k: sf.read(str(d / f"{k}.flac"))[0] for k in ("mixture", "vocals", "drums", "bass", "other")}
    assert not x["vocals"].any() and len(x["mixture"]) == 30 * sr
    assert np.max(np.abs(x["mixture"])) <= 0.99 + 1e-6
    assert np.allclose(x["mixture"], x["drums"] + x["bass"] + x["other"], atol=1e-5)


def test_eval_parts_swaps_only_the_named_head_in_the_cascade():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "stemtrain"))
    import eval_parts as P
    from djai.lean import stems_local as L
    base = P.recipe({})
    assert {k: base[k] for k in ("passes", "vocals", "drums", "bass")} == {k: L.RECIPES["cascade"][k] for k in ("passes", "vocals", "drums", "bass")}
    d = P.recipe({"drums": "ft_drums"})
    assert d["passes"] == (("syh", None), ("ft_drums", "syh.vocals"), ("mega", None)) and d["drums"] == "ft_drums.drums"
    v = P.recipe({"vocals": "ft_vocals", "bass": "ft_bass"})
    assert v["passes"][1] == ("bsr4", "ft_vocals.vocals") and v["bass"] == "ft_bass.bass" and v["vocals"] == {"ft_vocals.vocals": 1.0}
