"""tools/stemtrain/tune.py and tools/qa/stems_split.py (DJAI-297): the tuning arithmetic on a fake pod cache. Synthetic
noise only, no model, no network: it shows the search and the split do what they say, not which models win."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "stemtrain"))
sys.path.insert(0, str(ROOT / "tools" / "qa"))
sys.path.insert(0, str(ROOT / "tools" / "stemlab"))
pytest.importorskip("scipy")
import stems_split as SP  # noqa: E402
import tune as T  # noqa: E402
from pod import eligible, run_list  # noqa: E402

SR = 44100


def test_gram_sdr_equals_the_signal_sdr_of_any_combination():
    rng = np.random.default_rng(0)
    r = rng.standard_normal((SR, 2))
    C = [r + rng.standard_normal((SR, 2)) * s for s in (0.3, 0.5, 0.8)]
    flat = np.stack([c.reshape(-1) for c in C])
    rr, b, A = float(r.reshape(-1) @ r.reshape(-1)), flat @ r.reshape(-1), flat @ flat.T
    for w in ([1, 0, 0], [0.5, 0.3, 0.2], [0.2, 0.2, 0.6]):
        est = sum(wi * c for wi, c in zip(w, C))
        assert abs(T.gram_sdr(rr, b, A, np.array(w, float)) - T.sdr(r, est)) < 1e-6


def test_bands_sum_back_and_split_by_frequency():
    t = np.arange(SR * 2) / SR
    x = (np.sin(2 * np.pi * 80 * t) + np.sin(2 * np.pi * 5000 * t))[:, None].repeat(2, 1).astype(np.float32)
    b = T.bands(x)
    assert b.shape == (T.NBANDS, len(x), 2)
    assert np.max(np.abs(b.sum(0) - x)[4096:-4096]) < 1e-4
    low = np.sin(2 * np.pi * 80 * t)[:, None].repeat(2, 1)
    assert T.sdr(low[4096:-4096], b[0][4096:-4096]) > 30           # below 150 Hz: the 80 Hz tone only
    assert np.abs(b[1:4][:, 4096:-4096]).max() < 1e-3                # nothing between 150 Hz and 2 kHz


def test_simplex_and_configs():
    S = T.simplex(3)
    assert len(S) == 66 and np.allclose(S.sum(1), 1) and (S >= 0).all()
    names = [n for n, _ in T.configs(2)]
    assert "single:0" in names and "avg:0.5,0.5" in names and "band150:0<1" in names and "band2000:1<0" in names


def test_eligibility_and_the_model_sets():
    assert eligible({"licence": "MIT License (Music-Source-Separation-Training)"}) and eligible({"licence": "apache-2.0"})
    for lic in ("none found", "cc-by-nc-4.0", "cc-by-nc-sa-4.0", "gpl-3.0", "unknown", "cc-by-sa-4.0"):
        assert not eligible({"licence": lic}), lic
    cat = {m["id"]: m for m in json.loads((ROOT / "tools/stemlab/models.json").read_text())["models"]}
    a, b = run_list(cat, "a"), run_list(cat, "b")
    assert not set(a) & set(b) and "msst-bsroformer-4stem-ep17" in a and "becruily-vocals" in b
    assert "gilliaan-bsroformer-drums-v1" not in a + b and "becruily-deux" not in a + b      # non-commercial: not run


def test_split_is_fixed_by_track_balanced_and_ignores_which_clips_arrived():
    clips = SP.licence_safe_clips()
    side = SP.assign(clips)
    assert set(side.values()) == {SP.TUNE, SP.HELD_OUT}
    n = sum(v == SP.TUNE for v in side.values())
    assert abs(n - (len(side) - n)) <= 1
    assert SP.assign(list(reversed(clips))) == side                       # order of the clips does not matter
    musdb = [{"set": "musdb", "genre": "EDM/electronic", "track": f"t{i}"} for i in range(4)]
    both = SP.assign(musdb + clips)
    assert {t: both[t] for t in side} != {} and sum(both[f"t{i}"] == SP.TUNE for i in range(4)) == 2


def _fake_pod(tmp_path, n_clips=8, seconds=2):
    """Truth = random stems; mA and mB (MIT) = truth + independent noise; mC (no licence) = truth exactly."""
    rng = np.random.default_rng(3)
    work = tmp_path / "w"
    clips, split, sdr_tab = [], {}, {}
    for i in range(n_clips):
        cid = f"c{i}"
        st = {k: (rng.standard_normal((SR * seconds, 2)) * 0.1).astype(np.float32) for k in ("vocals", "drums", "bass", "other")}
        st["mix"] = sum(st.values())
        d = work / "clips" / cid
        d.mkdir(parents=True)
        for k, x in st.items():
            np.save(d / f"{k}.npy", x)
        for src, noise in (("mA", 0.06), ("mB", 0.06), ("mC", 0.0)):
            o = work / "o" / src / cid
            o.mkdir(parents=True)
            for k in ("vocals", "drums", "bass", "other"):
                e = st[k] + (rng.standard_normal(st[k].shape) * noise).astype(np.float32)
                np.save(o / f"{k}.npy", e.astype(np.float16))
                sdr_tab.setdefault(src, {}).setdefault(cid, {})[k] = [round(T.sdr(st[k], e), 2), 0.0]
        clips.append({"id": cid, "kind": "ref", "genre": "house", "track": f"tr{i}", "seconds": seconds})
        split[cid] = SP.TUNE if i % 2 else SP.HELD_OUT
    res = {"clips": clips, "split": split, "sdr": sdr_tab}
    cat = {"mA": {"licence": "mit"}, "mB": {"licence": "apache-2.0"}, "mC": {"licence": "none found"}}
    return work, res, cat


@pytest.mark.slow
def test_tuning_picks_on_the_tune_half_and_reports_only_the_held_out_half(tmp_path):
    work, res, cat = _fake_pod(tmp_path)
    t = T.run(work, res, cat, eligible, workers=2)
    for k in T.STEMS:
        assert set(t["chosen"][k]["sources"]) == {"mA", "mB"}           # mC is better but its licence is not eligible
        assert t["chosen"][k]["name"] != "single:0" and t["chosen"][k]["name"] != "single:1"   # averaging halves the noise
    assert t["selfcheck_max_abs_db"] < 0.05                              # float16 cache: Gram vs signal SDR
    held = {c for c, s in res["split"].items() if s == SP.HELD_OUT}
    assert t["rows"] and {r["clip"] for r in t["rows"]} == held and all(r["split"] == "held-out" for r in t["rows"])
    assert {r["stem"] for r in t["rows"]} == {"vocals", "drums", "bass", "melody"}
    assert t["cleanup"]["chosen"] in t["cleanup"]["tune_mean_drums_melody_sdr"] and t["n_tune"] == 4
    single = np.mean([res["sdr"]["mA"][c]["drums"][0] for c in held])
    assert t["held_out_mean_sdr"]["drums"] > single + 1.5                 # two independent errors: about +3 dB
    md = T.markdown(t)
    assert "held-out half" in md and "| drums |" in md
