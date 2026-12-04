"""stems_bands: the sum identity, the bass 3 kHz ceiling, zero phase, and that "off" changes nothing. Synthetic audio only."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from djai.lean import stems_bands as B
from djai.lean import stems_local as L
from test_lean_stems_local import fake_loader, song      # tests/ is on sys.path (rootdir conftest)

RATE = 44100


def rand_stems(seconds=4.0, seed=1):
    rng = np.random.default_rng(seed)
    st = {k: (0.1 * rng.standard_normal((int(seconds * RATE), 2))).astype(np.float32) for k in B.STEMS}
    return st, sum(st.values())


def sine(f, seconds=3.0, amp=0.5):
    t = np.arange(int(seconds * RATE)) / RATE
    x = (amp * np.sin(2 * np.pi * f * t)).astype(np.float64)
    return np.stack([x, x], 1)


def db(x, ref, lo=RATE // 2):
    """RMS ratio of two signals in dB over the middle of the signal (edge effects excluded)."""
    m = slice(lo // 2, -lo // 2)
    return 20 * np.log10(np.sqrt(np.mean(x[m] ** 2)) / np.sqrt(np.mean(ref[m] ** 2)))


def test_sum_identity_static_and_adaptive():
    st, mix = rand_stems()
    for rules, ad in ((B.STATIC, ()), (B.STATIC, B.ADAPTIVE), (("D1",), ()), ((), ("D2",))):
        new, rep = B.apply_rules(st, RATE, rules, ad)
        assert B.check_sum(new, mix, 1e-6, rep["discarded"]) < 1e-6          # sum + discarded == mix
        assert rep["sum_error"] < 1e-12                       # float64 inside: the identity is exact
        assert bool(np.abs(rep["discarded"]).max() > 0) == ("V1" in rules)    # only V1 throws anything away
    with pytest.raises(ValueError):
        B.check_sum({**st, "drums": st["drums"] * 1.01}, mix, 1e-6)
    new, rep = B.apply_rules(st, RATE, ("V1",))                 # without the discarded part the sum is short, by exactly that
    assert np.abs(sum(new.values()) - mix).max() > 1e-4 and B.check_sum(new, mix, 1e-6, rep["discarded"]) < 1e-6
    assert 0 < rep["discarded_fraction_of_mix"] < 0.01


def test_off_is_a_no_op():
    st, _ = rand_stems(1.0)
    new, rep = B.apply_rules(st, RATE, (), ())
    assert all(new[k] is st[k] for k in B.STEMS) and rep["rules"] == {}


def test_bass_ceiling_spec_at_3khz():
    spec = B.bass_spec()
    assert spec["ok"] and spec["gain_db_at_ceiling"] <= -30 and spec["gain_db_at_4k"] <= -40      # proposal: 1200 Hz, 24 dB/oct
    assert not B.bass_spec(B.Rule("x", "bass", "lp", 3000.0, 2, "melody"))["ok"]                  # a 3 kHz corner is not the anchor
    # measured on audio, not only the formula
    for f, lim_lo, lim_hi in ((500, -0.6, 0.0), (1000, -4.5, -2.0), (3000, -45.0, -30.0), (4000, -60.0, -40.0)):
        x = sine(f)
        kept, _ = B.edge(x, RATE, "lp", B.B1.fc, B.B1.order)
        assert lim_lo < db(kept, x) < lim_hi, f
        assert db(kept, x) == pytest.approx(float(B.gain_db("lp", B.B1.fc, B.B1.order, f)), abs=0.3)


def test_removed_goes_to_the_named_stem():
    st, _ = rand_stems(2.0)
    hf = sine(8000, 2.0)
    st = {**st, "bass": (0.0 * st["bass"]) + hf.astype(np.float32)}
    new, rep = B.apply_rules(st, RATE, ("B1",))
    assert rep["rules"]["B1"]["to"] == "melody" and rep["rules"]["B1"]["removed_db_re_stem"] > -0.01   # nearly all of it moved
    assert np.abs(new["bass"][RATE // 2:-RATE // 2]).max() < 0.01 * 0.5       # the middle: a sine cut off at the file ends rings there
    assert np.allclose(new["melody"], st["melody"] + st["bass"] - new["bass"], atol=1e-6)
    sub = sine(10.0, 3.0)
    zero = {k: np.zeros_like(sub, np.float32) for k in B.STEMS}
    new2, rep2 = B.apply_rules(zero | {"vocals": sub.astype(np.float32)}, RATE, ("V1",))
    mid = slice(RATE, -RATE)       # 10 Hz rumble in the vocals is DISCARDED, not moved (owner): bass stays empty
    assert np.abs(new2["bass"]).max() == 0 and np.abs(new2["vocals"][mid]).max() < 0.05 and np.abs(rep2["discarded"][mid]).max() > 0.4
    assert rep2["rules"]["V1"]["to"] == B.DISCARD
    new3, _ = B.apply_rules(zero | {"melody": sine(50.0, 3.0).astype(np.float32)}, RATE, ("M1",))
    assert np.abs(new3["bass"][mid]).max() > 0.35 and np.abs(new3["melody"][mid]).max() < 0.1      # 50 Hz in melody -> bass (24.6 dB down)


def test_sub_edges_keep_the_voice_and_the_kick():
    for rule, f, lo, hi in ((B.D1, 45.0, -1.5, 0.0), (B.D1, 10.0, -120.0, -12.0), (B.V1, 80.0, -6.6, -5.4),
                            (B.V1, 150.0, -1.0, -0.4), (B.V1, 15.0, -120.0, -25.0), (B.M1, 100.0, -6.6, -5.4),
                            (B.M1, 200.0, -0.8, -0.2), (B.M1, 8.0, -120.0, -15.0)):
        x = sine(f, 6.0)
        kept, _ = B.edge(x, RATE, rule.kind, rule.fc, rule.order)
        assert lo < db(kept, x, RATE) < hi, (rule.id, f)


def test_zero_phase_no_delay():
    x = np.zeros((RATE * 2, 2))
    x[RATE, :] = 1.0
    kept, removed = B.edge(x, RATE, "lp", 1200.0, 2)
    assert int(np.argmax(kept[:, 0])) == RATE                  # the peak stays where the click was: no group delay
    assert np.allclose(kept + removed, x, atol=1e-12)


def test_short_signal_is_left_alone():
    x = np.ones((50, 2))
    kept, removed = B.edge(x, RATE, "hp", 20.0, 2)
    assert np.array_equal(kept, x) and not removed.any()


def test_bass_ceiling_never_above_b1():
    t = np.arange(RATE * 3) / RATE
    sub = np.stack([np.sin(2 * np.pi * 50 * t)] * 2, 1).astype(np.float32)
    guitar = np.stack([sum(np.sin(2 * np.pi * f * t) for f in (110, 220, 330)) / 3] * 2, 1).astype(np.float32)
    assert 800.0 <= B.bass_ceiling_hz(sub, RATE) < 900.0      # a pure sub: 16 harmonics of ~50 Hz (bin 10.8 Hz), floored at 800
    assert B.bass_ceiling_hz(guitar, RATE) <= B.B1.fc
    assert B.bass_ceiling_hz(np.zeros_like(sub), RATE) == B.B1.fc


def test_rule_validation():
    st, _ = rand_stems(1.0)
    with pytest.raises(ValueError):
        B.apply_rules(st, RATE, (B.Rule("x", "bass", "lp", 1000.0, 2, "bass"),))
    with pytest.raises(ValueError):
        B.apply_rules(st, RATE, (), ("nope",))
    with pytest.raises(ValueError):
        B.edge(np.zeros((RATE, 2)), RATE, "bp", 100.0)


# ----------------------------------------------------------------------------- wiring in stems_local (cascade)
def run_cascade(tmp_path, **cfg):
    sf.write(str(tmp_path / "mix.wav"), song(), RATE, subtype="FLOAT")
    return L.separate(tmp_path / "mix.wav", tmp_path / "out", cfg, model_loader=fake_loader)


def test_cascade_off_is_unchanged_and_on_keeps_the_sum(tmp_path):
    off = run_cascade(tmp_path / "a", tonal=None, deecho=None) if (tmp_path / "a").mkdir() is None else None
    assert "other" not in off
    (tmp_path / "b").mkdir()
    on = run_cascade(tmp_path / "b", tonal=None, deecho=None, band_rules="static")
    mix = sf.read(str(tmp_path / "b" / "mix.wav"))[0]
    rd = lambda k: sf.read(str(on[k]))[0]
    gap = mix - (rd("drums") + rd("bass") + rd("vocals") + rd("other"))      # 4-stem identity: short by the discarded vocal sub-80 Hz
    assert 0 < (gap ** 2).sum() < 0.02 * (mix ** 2).sum()      # click tails put some energy under 80 Hz in this synthetic song
    hi = B.edge(gap, RATE, "hp", 200.0, 2)[0]
    assert (hi ** 2).sum() < 0.05 * (gap ** 2).sum()                                           # and what is missing is low-frequency
    assert np.abs(rd("melody") - rd("other") - rd("bass")).max() < 1e-5                         # legacy melody = other + bass


def test_sonobolt_hook_off_static_and_list():
    from djai.lean import stems_sonobolt as S
    st, mix = rand_stems(2.0)
    st["rhythm"] = st["drums"] + st["bass"]
    assert S.apply_band_rules(st, {}) is st and S.apply_band_rules(st, {"band_rules": "off"}) is st
    assert B.check_sum(S.apply_band_rules(st, {"band_rules": ["D1", "B1", "M1"]}), mix, 1e-6) < 1e-6      # nothing discarded
    for mode in ("static", "adaptive", ["B1"]):
        new = S.apply_band_rules(st, {"band_rules": mode})
        if mode != ["B1"]:     # static/adaptive: short only by the vocals below 80 Hz (white noise: about 0.4 % of a stem)
            assert 0 < ((mix - sum(new[k] for k in B.STEMS)) ** 2).sum() < 0.01 * (mix ** 2).sum()
        assert np.allclose(new["rhythm"], new["drums"] + new["bass"])
    assert S.apply_band_rules(st, {"band_rules": ["B1"]})["drums"] is not None


# ----------------------------------------------------------------------------- the own model applies the rules by default
def fake_splitter(chunk=16384):
    """A model of three fixed fractions of its input (drums, bass, vocals): enough to drive split_array without torch."""
    gains = (0.3, 0.2, 0.25)

    def run(chunks):
        return np.stack([g * chunks for g in gains], 1).astype(np.float32)
    run.meta = {"heads": ["drums", "bass", "vocals"]}
    run.chunk, run.device, run.batch = chunk, "fake", 1
    return run


def test_split_array_defaults_to_the_band_rules_and_off_is_raw():
    from djai.lean import stems_sonobolt as S
    assert S.BAND_RULES_DEFAULT == "static" and L.SETTINGS["band_rules"] is None
    rng = np.random.default_rng(3)
    mix = (0.2 * rng.standard_normal((3 * RATE, 2))).astype(np.float32)
    raw = S.split_array(mix, fake_splitter(), {"band_rules": "off"})
    assert np.abs(raw["drums"] + raw["bass"] + raw["vocals"] + raw["melody"] - mix).max() < 1e-6
    default = S.split_array(mix, fake_splitter())
    expect, rep = B.apply_rules(raw, RATE, B.STATIC)
    for k in ("drums", "bass", "vocals", "melody", "rhythm"):
        assert np.allclose(default[k], expect[k], atol=1e-6), k
    assert not np.allclose(default["bass"], raw["bass"])                     # the rules did something
    assert B.check_sum(default, mix, 1e-6, rep["discarded"]) < 1e-6            # sum + the discarded vocal sub-80 Hz == mix
    assert np.allclose(default["rhythm"], default["drums"] + default["bass"], atol=1e-7)
    assert np.array_equal(S.split_array(mix, fake_splitter(), {"band_rules": ["B1"]})["vocals"], raw["vocals"])   # explicit list


def test_cascade_default_is_still_off(tmp_path):
    (tmp_path / "a").mkdir()
    off = run_cascade(tmp_path / "a", tonal=None, deecho=None)        # settings: band_rules left at None
    assert "other" not in off
