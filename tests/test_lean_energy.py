"""Synthetic tests for djai.lean.energy and the set planner's energy rule.

They establish software behaviour (a dense loud drum loop scores above a soft
sparse one; the adjacent energy rule; offline/cached lookup), not how well the
energy estimate matches listeners on real recordings.
"""
import json

import numpy as np
import pytest

from djai.lean import energy as en
from djai.lean.setplan import (energy_rule_excess, plan_order, running_drops, set_metrics,
                               transition_score)

SR = 22050


def _hit(n, rng, decay, level):
    t = np.arange(n) / SR
    return level * rng.standard_normal(n) * np.exp(-t / decay)


def drum_loop(bpm, seconds, per_beat, level, seed=0):
    """Noise hits ``per_beat`` times per beat + a kick on every beat."""
    rng = np.random.default_rng(seed)
    y = np.zeros(int(seconds * SR))
    step = 60.0 / bpm / per_beat
    k = 0
    while (pos := int(k * step * SR)) < len(y) - SR // 4:
        n = SR // 8
        y[pos:pos + n] += _hit(n, rng, 0.03, level)
        if k % per_beat == 0:
            t = np.arange(n) / SR
            y[pos:pos + n] += level * 1.5 * np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.08)
        k += 1
    return y.astype(np.float32)


def pad(seconds, level):
    t = np.arange(int(seconds * SR)) / SR
    return (level * (np.sin(2 * np.pi * 220 * t) + 0.5 * np.sin(2 * np.pi * 330 * t))).astype(np.float32)


@pytest.fixture(scope="module")
def loud_and_soft():
    dense = drum_loop(128, 30, 4, 0.5, seed=1)
    loud_mix = dense + pad(30, 0.05)
    sparse = drum_loop(70, 30, 1, 0.02, seed=2)
    sparse[: int(0.5 * SR)] = 0
    soft_mix = sparse + pad(30, 0.03)
    return (loud_mix, {"drums": dense}, 128.0), (soft_mix, {"drums": sparse}, 70.0)


def test_dense_loud_loop_scores_higher_than_soft_sparse(loud_and_soft):
    (lm, ls, lb), (sm, ss, sb) = loud_and_soft
    loud = en.estimate(lm, ls, SR, lb)
    soft = en.estimate(sm, ss, SR, sb)
    assert loud["energy"] > soft["energy"] + 0.1
    assert 0.0 <= soft["energy"] <= 1.0 and 0.0 <= loud["energy"] <= 1.0
    assert loud["features"]["drum_onset_rate"] > 3 * soft["features"]["drum_onset_rate"]
    assert loud["features"]["flatness"] > soft["features"]["flatness"]
    assert 0.0 <= loud["confidence"] <= 1.0


def test_without_stems_uses_hpss_and_caps_confidence(loud_and_soft):
    (lm, _, lb), (sm, _, sb) = loud_and_soft
    loud, soft = en.estimate(lm, None, SR, lb), en.estimate(sm, None, SR, sb)
    assert loud["features"]["_drum_source"] == "hpss"
    assert loud["confidence"] <= 0.5 and soft["confidence"] <= 0.5
    assert loud["energy"] > soft["energy"]


def test_stereo_and_rate_conversion(loud_and_soft):
    (lm, ls, lb), _ = loud_and_soft
    from scipy.signal import resample_poly
    st = np.stack([lm, lm], axis=1)
    up = resample_poly(st, 2, 1, axis=0).astype(np.float32)
    a = en.audio_features(st, ls, SR, lb)
    b = en.audio_features(up, {"drums": resample_poly(ls["drums"], 2, 1)}, 2 * SR, lb)
    assert abs(a["lufs"] - b["lufs"]) < 0.5
    assert abs(a["drum_onset_rate"] - b["drum_onset_rate"]) < 0.5


def test_model_constants_are_consistent():
    used = set()
    for m in en.MODEL.values():
        used |= set(m["coef"])
    assert used and used <= set(en.FEATURES)
    assert all(k in en.FEATURE_MEAN and en.FEATURE_STD[k] > 0 for k in used)
    assert en.CALIBRATION["nested_loo_spearman"] > en.CALIBRATION["heuristic_v1_spearman"]


# ---------------------------------------------------------------- lookup

class CountingProvider(en.StaticProvider):
    name = "test"

    def __init__(self, table):
        super().__init__(table)
        self.calls = 0

    def lookup(self, title, artist, duration_s):
        self.calls += 1
        return super().lookup(title, artist, duration_s)


def _audio(conf):
    return {"energy": 0.7, "confidence": conf}


def test_lookup_only_when_unsure_and_cached_per_sha(tmp_path):
    table = {"Zina": {"energy": 0.35, "url": "https://example.org/zina",
                      "match": {"duration_mismatch": 0.02}}}
    prov = CountingProvider(table)
    sure = en.resolve_energy(_audio(0.9), provider=prov, sha256="ab" * 32, cache_dir=tmp_path,
                             title="Zina")
    assert sure["source"] == "audio" and prov.calls == 0
    unsure = en.resolve_energy(_audio(0.2), provider=prov, sha256="ab" * 32, cache_dir=tmp_path,
                               title="Zina")
    assert unsure["energy"] == 0.35 and unsure["source"] == "lookup:test" and prov.calls == 1
    assert (tmp_path / f"{'ab' * 32}.json").exists()
    # offline afterwards: no provider, served from the cache
    again = en.resolve_energy(_audio(0.2), provider=None, sha256="ab" * 32, cache_dir=tmp_path,
                              title="Zina")
    assert again["energy"] == 0.35 and prov.calls == 1


def test_offline_without_cache_keeps_audio_and_misses_are_cached(tmp_path):
    out = en.resolve_energy(_audio(0.1), provider=None, sha256="cd" * 32, cache_dir=tmp_path,
                            title="Unknown")
    assert out["source"] == "audio" and out["energy"] == 0.7
    prov = CountingProvider({})
    en.resolve_energy(_audio(0.1), provider=prov, sha256="cd" * 32, cache_dir=tmp_path, title="Unknown")
    en.resolve_energy(_audio(0.1), provider=prov, sha256="cd" * 32, cache_dir=tmp_path, title="Unknown")
    assert prov.calls == 1
    assert json.loads((tmp_path / f"{'cd' * 32}.json").read_text())["result"] is None


def test_provider_errors_are_not_cached(tmp_path):
    class Down:
        name = "down"

        def lookup(self, *a):
            raise OSError("no network")
    out = en.resolve_energy(_audio(0.1), provider=Down(), sha256="ef" * 32, cache_dir=tmp_path,
                            title="X")
    assert out["source"] == "audio" and "error" in out["lookup"]
    assert not (tmp_path / f"{'ef' * 32}.json").exists()


def test_duration_mismatch_rejects_lookup(tmp_path):
    prov = en.StaticProvider({"Nuevayol": {"energy": 0.2, "match": {"duration_mismatch": 0.18}}})
    out = en.resolve_energy(_audio(0.1), provider=prov, sha256="12" * 32, cache_dir=tmp_path,
                            title="NUEVAYoL")
    assert out["source"] == "audio" and "duration mismatch" in out["lookup_rejected"]


def test_clean_title():
    assert en.clean_title("Give Me Everything (feat. Nayer)") == "Give Me Everything"
    assert en.clean_title("Enter Sandman - Remastered 2021") == "Enter Sandman"
    assert en.clean_title("Alabina - Original 1996") == "Alabina"
    assert en.clean_title("Escapism.") == "Escapism."


# ---------------------------------------------------------------- planner rule

def P(i, bpm, energy, cam="8A"):
    return {"id": i, "title": i, "bpm": float(bpm), "energy": float(energy), "camelot": cam,
            "key_conf": 0.1}


def test_energy_rule_excess():
    assert energy_rule_excess(-0.05, 1, 0.1, 0.25) == 0.0
    assert energy_rule_excess(-0.30, 1, 0.1, 0.25) == pytest.approx(0.2)
    assert energy_rule_excess(+0.40, 1, 0.1, 0.25) == pytest.approx(0.15)
    assert energy_rule_excess(+0.30, -1, 0.1, 0.25) == pytest.approx(0.2)     # descend mirrors
    assert energy_rule_excess(-0.9, 0, 0.1, 0.25) == 0.0                     # as_given: no rule
    assert energy_rule_excess(-0.9, 1, None, None) == 0.0
    t = transition_score(P("a", 90, 0.9), P("b", 96, 0.3), 1, max_energy_drop=0.1)
    assert not t["energy_rule_ok"] and t["energy_rule_excess"] == pytest.approx(0.5)


def _mj_zina_set():
    # an energetic song at low BPM ("They Don't Care About Us") and a calm one a
    # few BPM above it ("Zina"): the BPM arc alone would put the calm one next.
    return [P("days", 83, 0.50), P("aicha", 86, 0.55), P("mj", 90, 0.90), P("zina", 96, 0.20),
            P("maria", 97, 0.58), P("rush", 99, 0.62), P("isla", 99.5, 0.80), P("jme", 95, 0.70)]


def test_build_rule_keeps_calm_song_away_from_peak():
    plan = plan_order(_mj_zina_set(), energy_shape="build", max_energy_drop=0.10)
    o = plan["order"]
    assert plan["feasible"] and len(o) == 8
    assert o.index("zina") != o.index("mj") + 1
    assert all(t["bpm_gap"] <= 10 for t in plan["transitions"])
    # joints the BPM window forces to break the rule are reported
    assert all(v["energy_step"] < -0.10 or v["energy_step"] > 0.25 for v in plan["energy_violations"])
    assert len(plan["energy_violations"]) == plan["metrics"]["adjacent_rule_violations"]
    # the old BPM-first weighting without the energy rules puts the calm song right after the peak
    free = plan_order(_mj_zina_set(), energy_shape="build", max_energy_drop=None, max_energy_jump=None,
                      max_running_drop=None, max_window_drop=None, decline_run_weight=0.0,
                      rank_weight=0.0, shape_weight=2.0, bpm_shape_weight=1.0)
    assert free["order"].index("zina") == free["order"].index("mj") + 1
    assert plan["metrics"]["max_adjacent_drop"] < free["metrics"]["max_adjacent_drop"]
    assert plan["metrics"]["spearman_energy_position"] > free["metrics"]["spearman_energy_position"]


def test_rule_threshold_is_a_parameter():
    songs = [P("a", 120, 0.2), P("b", 121, 0.5), P("c", 122, 0.8), P("d", 123, 0.45)]
    strict = plan_order(songs, energy_shape="build", start="c", max_energy_drop=0.05)
    loose = plan_order(songs, energy_shape="build", start="c", max_energy_drop=1.0)
    assert strict["energy_violations"]                     # starting at the peak forces a drop
    assert not loose["energy_violations"]
    assert strict["max_energy_drop"] == 0.05 and loose["max_energy_drop"] == 1.0
    assert strict["energy_rule_penalty"] > 0 and loose["energy_rule_penalty"] == 0


def test_build_without_conflict_has_no_violations():
    songs = [P(f"s{i}", 118 + i, 0.3 + 0.08 * i) for i in range(6)]
    plan = plan_order(songs, energy_shape="build")
    assert plan["order"] == [f"s{i}" for i in range(6)]
    assert not plan["energy_violations"]


def test_running_drops_window_and_peak():
    e = [0.3, 0.9, 0.82, 0.74, 0.66, 0.58, 0.95]
    run = running_drops(e, [1] * 7, None)
    win = running_drops(e, [1] * 7, 4)
    assert run[5] == pytest.approx(0.32) and win[5] == pytest.approx(0.24)
    assert run[6] == 0.0
    # falling stretch of low_end-style dirs is mirrored, free joint resets
    assert running_drops([0.5, 0.9, 0.7], [1, 1, -1], None)[2] == 0.0
    assert running_drops([0.9, 0.3, 0.5], [1, 0, 1], None) == [0.0, 0.0, 0.0]


def _slide_set():
    # in BPM order the energy peaks at s3 and then slides down in 0.08 steps
    # (each step allowed by the adjacent rule) before the final peak
    return [P(f"s{i}", 100 + 2 * i, e) for i, e in
            enumerate([0.30, 0.50, 0.70, 0.90, 0.82, 0.74, 0.66, 0.58, 0.95])]


@pytest.mark.slow
def test_running_drop_rule_prevents_long_decline():
    kw = dict(energy_shape="build", shape_weight=0.0, rank_weight=0.0, bpm_shape_weight=2.0,
              max_energy_jump=None)
    slide = plan_order(_slide_set(), max_running_drop=None, max_window_drop=None,
                       decline_run_weight=0.0, **kw)
    # Window 0.12, was 0.10: holding 0.10 now takes two joins over the study's 8 % line, and 0.02 past a window isn't worth them
    ruled = plan_order(_slide_set(), max_running_drop=0.15, max_window_drop=0.12, **kw)
    assert slide["metrics"]["max_drop_window4"] > 0.15             # BPM order slides 0.90 -> 0.58
    assert ruled["metrics"]["max_running_drop"] <= 0.15 and not ruled["running_violations"]
    assert ruled["metrics"]["longest_decline_run"] < slide["metrics"]["longest_decline_run"]
    assert ruled["metrics"]["spearman_energy_position"] > slide["metrics"]["spearman_energy_position"]
    assert all(t["bpm_gap"] <= 10 for t in ruled["transitions"])   # BPM may step down, not jump
    assert ruled["metrics"]["bpm_step_downs"] > 0
    default = plan_order(_slide_set())
    assert default["metrics"]["max_running_drop"] <= 0.15 and default["order"][-1] == "s8"


def test_client_shapes_and_fixed_songs():
    songs = [P(f"s{i}", 118 + i, 0.3 + 0.08 * i) for i in range(7)]
    hi = plan_order(songs, energy_shape="start_high")
    assert hi["order"][0] == "s5" and hi["order"][-1] == "s6"       # hook, then build to the top
    low = plan_order(songs, energy_shape="low_end")
    e = [next(s["energy"] for s in songs if s["id"] == i) for i in low["order"]]
    assert int(np.argmax(e)) == 4 and e[-1] < e[-2] < e[-3]          # peak, then two songs down
    assert not low["running_violations"]
    pe = plan_order(songs, energy_shape="peak_end")
    assert pe["order"][-2] == "s6"
    fixed = plan_order(songs, energy_shape="build", start="s3", end="s1")
    assert fixed["order"][0] == "s3" and fixed["order"][-1] == "s1"
    m = set_metrics([songs[i] for i in (0, 1, 2)])
    assert m["spearman_energy_position"] == 1.0 and m["max_running_drop"] == 0.0
