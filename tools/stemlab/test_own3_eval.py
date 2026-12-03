"""tools/stemlab/own3_eval.py on synthetic signals: truth mapping, SDR, paired bootstrap, G1/G2, the directory system, the
reachability probe. No audio files, no models, no network. Run: python -m pytest tools/stemlab/test_own3_eval.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import own3_eval as O  # noqa: E402

rng = np.random.default_rng(1)


def sig(n=4410, a=1.0):
    return (a * rng.standard_normal((n, 2))).astype("float32")


def test_targets_rhythm_is_drums_plus_bass_and_the_stems_sum_to_the_mix():
    st = {"drums": sig(), "bass": sig(), "vocals": sig(), "melody": sig()}
    mix, t = O.targets(st)
    assert np.allclose(t["rhythm"], st["drums"] + st["bass"])
    assert np.allclose(t["drums"], st["drums"]) and np.allclose(t["bass"], st["bass"])
    assert np.allclose(t["rhythm"] + t["vocals"] + t["melody"], mix, atol=1e-5)
    assert np.allclose(t["drums"] + t["bass"] + t["vocals"] + t["melody"], mix, atol=1e-5)


def test_track_without_bass_has_no_bass_score_and_rhythm_is_the_drums():
    st = {"drums": sig(), "vocals": sig(), "melody": sig()}
    mix, t = O.targets(st)
    assert t["bass"] is None and np.allclose(t["rhythm"], st["drums"])
    est = {"drums": t["drums"], "bass": np.zeros_like(mix), "rhythm": t["rhythm"], "vocals": t["vocals"], "melody": t["melody"]}
    sc = O.score(t, est)
    assert sc["bass"] is None and sc["drums"] > 60 and sc["rhythm"] > 60
    assert O.targets({"bass": sig(), "melody": sig()})[1]["drums"] is None


def test_track_without_vocals_has_no_vocals_score_and_melody_is_taken_from_the_remainder():
    st = {"drums": sig(), "melody": sig()}
    mix, t = O.targets(st)
    assert t["vocals"] is None
    est = {"rhythm": t["rhythm"], "vocals": np.zeros_like(mix), "melody": t["melody"]}
    s = O.score(t, {**est, "drums": t["drums"], "bass": None})
    assert s["vocals"] is None and s["rhythm"] > 60 and s["melody"] > 60 and s["bass"] is None
    st2 = {"drums": sig(), "vocals": sig()}          # no melody role: the remainder is silence by construction
    mix2, t2 = O.targets(st2)
    assert np.allclose(t2["melody"], 0, atol=1e-5)


def test_sdr_known_values():
    ref = sig()
    assert O.sdr(ref, ref) > 80
    assert abs(O.sdr(ref, 1.1 * ref) - 20.0) < 0.01          # error energy 1 % of the reference
    assert O.sdr(ref, 3 * ref) < 0


def test_parts_to_stems_sum_to_the_mix():
    mix, d, b, v = sig(), sig(a=0.3), sig(a=0.3), sig(a=0.3)
    e = O.parts_to_stems(d, b, v, mix)
    assert np.allclose(e["rhythm"] + e["vocals"] + e["melody"], mix, atol=1e-5)
    assert np.allclose(e["drums"] + e["bass"] + e["vocals"] + e["melody"], mix, atol=1e-5)
    assert np.allclose(e["rhythm"], d + b)


def test_bootstrap_is_seeded_and_brackets_the_mean():
    d = [0.4, 0.6, 0.5, 0.7, 0.3, 0.55, 0.45, 0.65]
    a, b = O.bootstrap_mean(d), O.bootstrap_mean(d)
    assert a == b and a["n"] == 8 and a["lo"] < a["mean"] < a["hi"]
    assert abs(a["mean"] - np.mean(d)) < 1e-12
    assert O.bootstrap_mean([])["mean"] is None
    one = O.bootstrap_mean([1.0])
    assert one["mean"] == 1.0 and one["lo"] is None


def doc(name, rows):
    """rows: track -> (rhythm, vocals, melody[, bass]); drums is the rhythm value, bass defaults to 9.0."""
    return {"system": name, "tracks": {t: {"rhythm": x[0], "drums": x[0], "bass": x[3] if len(x) > 3 else 9.0, "vocals": x[1],
                                           "melody": x[2], "judge": None} for t, x in rows.items()}, "skipped": []}


TRACKS = [f"t{i}" for i in range(15)]


def pair(dr, dv, dm, base_r=5.0, dleak=0.0, dbass=0.0):
    """R0 and a candidate on 15 tracks; leaks: R0 -40 dB, candidate -40 + dleak on both readings (a list or one number)."""
    base = doc("r0", {t: (base_r, 8.0, 10.0) for t in TRACKS})
    cand = doc("cand", {t: (base_r + dr[i], 8.0 + dv[i], 10.0 + dm[i], 9.0 + dbass) for i, t in enumerate(TRACKS)})
    dl = dleak if isinstance(dleak, list) else [dleak] * 15
    for i, t in enumerate(TRACKS):
        base["tracks"][t]["leak"] = {"re_stem_db": -40.0, "loop_safe_db": -38.0}
        cand["tracks"][t]["leak"] = {"re_stem_db": -40.0 + dl[i], "loop_safe_db": -38.0 + dl[i]}
    return cand, base


def test_paired_diff_uses_only_tracks_both_scored():
    cand, base = pair([1] * 15, [0] * 15, [0] * 15)
    del base["tracks"]["t0"]
    cand["tracks"]["t1"]["vocals"] = None
    assert len(O.paired_diffs(cand, base, "rhythm")) == 14
    assert "t1" not in O.paired_diffs(cand, base, "vocals")


def test_g1_parity_and_each_bar():
    cand, base = pair([-0.4] * 15, [-0.1] * 15, [-0.1] * 15)
    t = O.paired_table(cand, base)
    assert O.g1(t)["pass"]
    cand, base = pair([-0.6] * 15, [0] * 15, [0] * 15)          # rhythm 0.1 below its bar
    r = O.g1(O.paired_table(cand, base))
    assert not r["pass"] and r["stem_ok"] == {"melody": True, "vocals": True, "rhythm": False, "bass": True}
    cand, base = pair([0] * 15, [-0.25] * 15, [0] * 15)         # vocals below -0.2
    assert not O.g1(O.paired_table(cand, base))["pass"]
    cand, base = pair([0] * 15, [0] * 15, [0] * 15, dbass=-0.6)         # bass 0.1 dB below its bar
    r = O.g1(O.paired_table(cand, base))
    assert not r["pass"] and r["stem_ok"]["bass"] is False and r["stem_ok"]["rhythm"] is True
    cand, base = pair([0] * 15, [0] * 15, [0] * 15, dbass=-0.5)
    assert O.g1(O.paired_table(cand, base))["pass"]
    empty = {s: {"mean": None} for s in O.STEMS}
    assert not O.g1(empty)["pass"]


def test_g2_needs_the_mean_and_a_positive_lower_bound():
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)         # mean of (0.8, 0.4) = 0.6 on every track
    r = O.g2(cand, base)
    assert r["pass_core"] and r["lo"] > 0 and r["leak_checked"] is True and r["leak_ok"] and r["pass"]
    cand, base = pair([0.55] * 15, [0] * 15, [0.5] * 15)        # mean 0.525
    assert O.g2(cand, base)["pass_core"]
    cand, base = pair([0.5] * 15, [0] * 15, [0.4] * 15)         # mean 0.45: under the +0.5 bar
    assert not O.g2(cand, base)["pass_core"]
    # a mean of 0.6 whose interval reaches below zero is not a pass
    r_ = [3.0, -2.0, 2.5, -1.5, 3.2, -2.2, 2.8, -1.8, 3.1, -2.1, 2.9, -1.9, 3.3, -2.3, 3.0]
    cand, base = pair(r_, [0] * 15, [0.4] * 15)
    g = O.g2(cand, base)
    assert g["mean"] >= 0.5 and g["lo"] <= 0 and not g["pass_core"]


def test_g2_leak_must_not_be_worse_than_two_db_and_must_be_measured():
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dleak=1.9)
    g = O.g2(cand, base)
    assert g["pass_core"] and g["leak_ok"] and g["pass"] and g["leak_diff_db"]["re_stem_db"]["mean"] == pytest.approx(1.9)
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dleak=2.1)          # the gain is there, the leak is 0.1 dB over
    g = O.g2(cand, base)
    assert g["pass_core"] and g["leak_ok"] is False and not g["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dleak=-3.0)         # a cleaner rhythm stem is fine
    assert O.g2(cand, base)["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)
    for row in cand["tracks"].values():
        row["leak"] = None                                                     # not measured: the gate fails, it is not skipped
    g = O.g2(cand, base)
    assert g["pass_core"] and g["leak_checked"] is False and g["leak_ok"] is None and not g["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)
    for row in cand["tracks"].values():
        row["leak"] = {"re_stem_db": -40.0, "loop_safe_db": -38.0 + 2.5}    # only the loop-safe reading is worse
    assert not O.g2(cand, base)["pass"]


def test_g2_bass_guard_blocks_a_rhythm_gain_bought_with_the_bass():
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dbass=-0.5)
    g = O.g2(cand, base)
    assert g["pass_core"] and g["leak_ok"] and g["bass_ok"] and g["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dbass=-0.6)
    g = O.g2(cand, base)
    assert g["pass_core"] and g["leak_ok"] and g["bass_ok"] is False and not g["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15, dbass=1.0)          # a better bass is fine
    assert O.g2(cand, base)["pass"]
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)
    for row in cand["tracks"].values():
        row["bass"] = None                                                    # bass not scored: the guard fails, it is not skipped
    g = O.g2(cand, base)
    assert g["bass_diff"]["mean"] is None and g["bass_ok"] is False and not g["pass"]


def test_g2_leak_is_also_checked_for_edm_and_indie_separately():
    held = O.held_out_ids()
    edm = [t for t in held if O._genre(t) == "Electronic/EDM"]
    assert edm, "the held-out half has EDM tracks"
    names = held
    base = doc("r0", {t: (5.0, 8.0, 10.0) for t in names})
    cand = doc("cand", {t: (5.8, 8.0, 10.4) for t in names})
    for t in names:                                   # overall mean 1.0 dB worse, but the EDM tracks 6 dB worse
        w = 2.5 if t in edm else 0.0
        base["tracks"][t]["leak"] = {"re_stem_db": -40.0, "loop_safe_db": -38.0}
        cand["tracks"][t]["leak"] = {"re_stem_db": -40.0 + w, "loop_safe_db": -38.0 + w}
    g = O.g2(cand, base)
    assert g["leak_diff_db"]["re_stem_db"]["mean"] < 2.0 < g["leak_diff_db"]["re_stem_db"]["by_genre"]["Electronic/EDM"]["mean_db"]
    assert g["pass_core"] and g["leak_ok"] is False


def test_evaluate_records_the_leak_and_survives_a_failing_leak_function():
    st = {"drums": sig(), "bass": sig(), "vocals": sig(), "melody": sig()}
    mix, truth = O.targets(st)
    cl = [{"track": "a", "mix": mix, "truth": truth}]
    perfect = lambda m, t: {k: truth[k] for k in O.STEMS}                         # noqa: E731
    d = O.evaluate(perfect, cl, "p", use_judge=False, leak_fn=lambda m, e: {"re_stem_db": -41.0, "loop_safe_db": -39.0})
    assert d["tracks"]["a"]["leak"] == {"re_stem_db": -41.0, "loop_safe_db": -39.0}
    assert O.evaluate(perfect, cl, "p", use_judge=False, leak_fn=lambda m, e: None)["tracks"]["a"]["leak"] is None


def test_leak_of_reads_check_fulls_melody_in_drums_pair(monkeypatch):
    import types
    seen = {}

    def fake(mix, stems, **kw):
        seen["keys"] = sorted(stems)
        return {"leak": {"melody_in_drums": {"re_stem_db": -44.5, "loop_safe_db": -41.0, "other": 1}}}
    monkeypatch.setitem(sys.modules, "djai.lean.ears.stemcheck_full", types.SimpleNamespace(check_full=fake))
    est = {"rhythm": sig(), "vocals": sig(), "melody": sig()}
    assert O.leak_of(sig(), est) == {"re_stem_db": -44.5, "loop_safe_db": -41.0}
    assert seen["keys"] == ["drums", "melody", "vocals"]          # rhythm is passed as "drums"


def test_leak_of_runs_the_real_check_full_on_synthetic_stems():
    pytest.importorskip("librosa")
    n = O.RATE * 6
    t = np.arange(n) / O.RATE
    kick = (np.sin(2 * np.pi * 60 * t) * (np.arange(n) % 22050 < 2000))[:, None].repeat(2, 1).astype("float32")
    mel = (0.3 * np.sin(2 * np.pi * 440 * t))[:, None].repeat(2, 1).astype("float32")
    voc = (0.2 * np.sin(2 * np.pi * 880 * t))[:, None].repeat(2, 1).astype("float32")
    mix = kick + mel + voc
    clean = O.leak_of(mix, {"rhythm": kick, "vocals": voc, "melody": mel})
    dirty = O.leak_of(mix, {"rhythm": kick + 0.8 * mel, "vocals": voc, "melody": 0.2 * mel})
    assert clean and dirty and set(clean) == {"re_stem_db", "loop_safe_db"}
    # a smoke test of the plumbing only: pure tones are not what the leak reading was calibrated on, so no ordering is asserted
    assert all(isinstance(v, float) for v in {**clean, **dirty}.values())


def test_head_check_reads_names_and_indices_and_stops_on_a_missing_head(tmp_path, capsys):
    pytest.importorskip("yaml")
    y = tmp_path / "c.yaml"
    y.write_text("training:\n  target_instrument: null\n  instruments: ['a', 'bass', 'drums', 'percussion', 'vocal']\nx: !!python/tuple [1, 2]\n")
    rep = O.head_check(y)
    assert rep["wanted"] == {"drums": 2, "percussion": 3, "bass": 1, "vocal": 4}
    y.write_text("training:\n  target_instrument: null\n  instruments: ['a', 'bass', 'drums', 'vocals']\n")
    with pytest.raises(SystemExit, match=r"no head named \['percussion', 'vocal'\]"):
        O.head_check(y)


def test_r0c_rhythm_leaves_percussion_out_unless_asked(monkeypatch):
    import types
    mix = sig()
    h = {n: sig(a=0.1) for n in O.R0C_HEADS}
    fake_l = types.SimpleNamespace(
        SETTINGS={"overlap": 2.0, "tta": ((0, False, False),)}, MODELS={"mega": {"heads": ("vocal", "bass"), "chunk": 10}},
        load_model=lambda n, c: types.SimpleNamespace(batch=1),
        augmented=lambda model, x, chunk, ov, heads, tta, batch=1: np.stack([h[n].T for n in O.R0C_HEADS]))
    monkeypatch.setitem(sys.modules, "djai.lean.stems_local", fake_l)
    import djai.lean
    monkeypatch.setattr(djai.lean, "stems_local", fake_l, raising=False)
    plain = O.system_r0c()(mix, "t")
    perc = O.system_r0c(percussion=True)(mix, "t")
    assert np.allclose(plain["rhythm"], h["drums"] + h["bass"], atol=1e-6)
    assert np.allclose(plain["drums"], h["drums"], atol=1e-6) and np.allclose(plain["bass"], h["bass"], atol=1e-6)
    assert np.allclose(perc["rhythm"], h["drums"] + h["bass"] + h["percussion"], atol=1e-6)
    assert np.allclose(perc["drums"], h["drums"] + h["percussion"], atol=1e-6) and np.allclose(perc["bass"], h["bass"], atol=1e-6)
    assert np.allclose(plain["rhythm"] + plain["vocals"] + plain["melody"], mix, atol=1e-5)


def test_g2_sum_reading_is_one_constant(monkeypatch):
    cand, base = pair([0.3] * 15, [0] * 15, [0.3] * 15)
    assert not O.g2(cand, base)["pass_core"]                      # mean 0.3
    monkeypatch.setattr(O, "G2_COMBINE", "sum")
    assert O.g2(cand, base)["pass_core"]                          # sum 0.6


def test_compare_markdown_and_write(tmp_path):
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)
    res = O.write(tmp_path, cand, base)
    assert res["g2"]["pass_core"] and res["g1"]["pass"]
    j = json.loads((tmp_path / "own3_cand.json").read_text())
    assert j["vs"]["paired"]["rhythm"]["n"] == 15
    md = (tmp_path / "own3_cand.md").read_text()
    assert "G1 parity: PASS" in md and "G2 gain: PASS" in md and "melody-in-rhythm leak" in md and "not listening" in md


def test_evaluate_scores_a_perfect_and_a_silent_system_and_skips_failed_tracks():
    st = {"drums": sig(), "bass": sig(), "vocals": sig(), "melody": sig()}
    mix, truth = O.targets(st)
    cl = [{"track": "a", "mix": mix, "truth": truth}, {"track": "b", "error": "FileNotFoundError: x"}]
    perfect = lambda m, t: {k: truth[k] for k in O.STEMS}                         # noqa: E731
    d = O.evaluate(perfect, cl, "perfect", use_judge=False)
    assert d["tracks"]["a"]["rhythm"] > 60 and d["tracks"]["a"]["sum_error_db"] < -60
    assert d["skipped"] == [{"track": "b", "why": "FileNotFoundError: x"}]
    zero = lambda m, t: {k: np.zeros_like(m) for k in O.STEMS}                    # noqa: E731
    assert O.evaluate(zero, cl, "zero", use_judge=False)["tracks"]["a"]["rhythm"] == pytest.approx(0, abs=0.01)


def test_directory_system_reads_the_three_stems(tmp_path):
    sf = pytest.importorskip("soundfile")
    mix = sig()
    for k in O.PARTS:
        (tmp_path / "t1").mkdir(exist_ok=True)
        sf.write(str(tmp_path / "t1" / f"{k}.wav"), mix / 3, O.RATE, subtype="FLOAT")
    est = O.system_from_dir(tmp_path)(mix, "t1")
    assert set(est) == {*O.PARTS, "rhythm"} and est["melody"].shape == mix.shape
    assert np.allclose(est["rhythm"], est["drums"] + est["bass"])


def test_held_out_tracks_are_the_fixed_fifteen_and_disjoint_from_tune():
    held, tune = O.ids_of("held-out"), O.ids_of("tune")
    assert len(held) == 15 and len(tune) == 15 and not set(held) & set(tune)
    assert "wainwright-fdt-y" in held and held == sorted(held)


def test_reach_probes_each_host_once_and_reports_the_down_one():
    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return b"{}"

    class Err(OSError):
        code = 403

    def op(url):
        if "zenodo" in url:
            raise Err("HTTP Error 403")
        return Resp()
    r = O.reach(op)
    hosts = {p["host"] for p in r["probes"]}
    assert hosts == {"ia", "freesound", "zenodo"} and not r["ok"] and r["hosts_down"] == ["zenodo"]
    assert sum(len(p["tracks"]) for p in r["probes"]) == 15
    z = next(p for p in r["probes"] if p["host"] == "zenodo")
    assert z["status"] == 403 and not z["ok"]
    assert O.reach(lambda u: Resp())["ok"]


def test_checkpoint_system_without_the_module_stops_with_a_clear_message(monkeypatch):
    monkeypatch.setitem(sys.modules, "djai.lean.stems_sonobolt", None)          # an import of it now raises ImportError
    with pytest.raises(SystemExit, match=r"nonexistent\.pt: djai\.lean\.stems_sonobolt is not in this tree"):
        O.system_checkpoint("nonexistent.pt")


def test_checkpoint_system_with_the_module_but_no_file_names_the_file(monkeypatch, tmp_path):
    import types
    loaded = []
    monkeypatch.setitem(sys.modules, "djai.lean.stems_sonobolt", types.SimpleNamespace(load=lambda c, d=None: loaded.append(c)))
    missing = tmp_path / "missing.pt"
    with pytest.raises(SystemExit, match=r"missing\.pt: checkpoint file not found"):
        O.system_checkpoint(str(missing))
    assert loaded == []                                                           # load() was not even called
    present = tmp_path / "ok.pt"
    present.write_bytes(b"x")
    monkeypatch.setitem(sys.modules, "djai.lean.stems_sonobolt",
                        types.SimpleNamespace(load=lambda c, d=None: (lambda mix: {"rhythm": mix})))
    assert O.system_checkpoint(str(present))(np.zeros((4, 2), "float32"), "t")["rhythm"].shape == (4, 2)


def test_main_compare_and_tracks(tmp_path, capsys):
    cand, base = pair([0.8] * 15, [0] * 15, [0.4] * 15)
    (tmp_path / "c.json").write_text(json.dumps(cand))
    (tmp_path / "b.json").write_text(json.dumps(base))
    assert O.main(["compare", str(tmp_path / "c.json"), str(tmp_path / "b.json"), "--out", str(tmp_path / "o")]) == 0
    assert (tmp_path / "o" / "own3_cand.md").exists()
    assert O.main(["tracks"]) == 0
    assert len(capsys.readouterr().out.split("G2")[0].split()) > 15
