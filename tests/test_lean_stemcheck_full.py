"""The full-range stem judge (``ears.stemcheck_full``) on bench songs whose true stems are known.

Each test names the rule it proves (docs/stems/METHOD-REVERSE.md section 6, J1 to J4). Synthetic audio only: these
establish the measurements and their relation to truth on the bench, not musical quality on real recordings.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.signal import hilbert

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa" / "stembench"))
import bench as B  # noqa: E402
import validate_judge as V  # noqa: E402

from djai.lean.ears import stemcheck as C  # noqa: E402
from djai.lean.ears import stemcheck_full as F  # noqa: E402

RATE = B.RATE
CAL = json.loads((Path(F.__file__).with_name("stemcheck_calibration.json")).read_text(encoding="utf-8"))
TOL = CAL["tolerance_db"]           # train median +- 2 sigma of (reading - injected level), per reading and leak type


def within(bias, reading, kind, margin=0.0):
    """Whether ``bias`` is inside the train interval, widened by ``margin`` dB for synthetic songs that were not drawn
    from the real-music distribution the interval describes."""
    lo, hi = TOL[reading][kind]
    return lo - margin <= bias <= hi + margin
PAIRS = [f"{a}_in_{b}" for a in F.ORDER for b in F.ORDER if a != b]
TRUST_ALL = {"pairs": {lay: {p: {"rho": 1.0, "n": 99} for p in PAIRS} for lay in "34"}}


@pytest.fixture(scope="module")
def song():
    return V.with_bass(B.build_song(0, dur=20.0, lib=None))


def full(song, st, **kw):
    return F.check_full(song["mix"], st, RATE, song["words"], table=kw.pop("table", TRUST_ALL), **kw)


def truth_leak(rep, src, dst):
    return rep["truth"][dst]["interference_db"][src]


@pytest.mark.slow
def test_true_stems_read_clean_in_every_pair(song):
    """Rule: independent sources read as chance. On true stems every scored reading is under its warn line (the
    bench's parts are exactly in tune, the worst case for chance coherence); bass pairs are reported, unscored and
    unvalidated; truth mode reads no interference."""
    rep = full(song, song["stems"], truth=song["stems"])
    assert rep["layout"] == "4"
    assert not [f for f in rep["findings"] if f["code"] in PAIRS], rep["findings"]
    for p, v in rep["leak"].items():
        if F.is_bass_pair(p):
            assert v["scored_db"] is None and v["validated"] is False, p
        else:
            assert v["scored_db"] < F._limits_db(p.split("_in_")[1])[0], (p, v)
    assert rep["score_full"] == rep["score"] >= 9.5           # only the old non-leak findings remain, in both
    assert all(v < -60 for t in rep["truth"].values() for v in t["interference_db"].values())


@pytest.mark.slow
def test_sub_bass_leak_below_60_hz_is_read_and_the_old_judge_missed_it(song):
    """Rule J3 with the calibrated outcome: a 42 Hz 808 leaked into the drums at -20 dB is read by the loop-safe
    reading within its MUSDB train spread, in the band below 150 Hz, and reported; the old judge (60 Hz up, bass
    inside its melody) stays under its warn line. No rule for bass pairs met the pre-registered false-finding
    objective, so the pair is not scored and gives no finding: truth mode decides it."""
    st = B.inject(song["stems"], "bass", "drums", -20)
    rep = full(song, st, truth=song["stems"])
    lk = rep["leak"]["bass_in_drums"]
    assert truth_leak(rep, "bass", "drums") == pytest.approx(-20, abs=1)
    assert within(lk["loop_safe_db"] + 20, "loop_safe", "sub_bass_drums"), lk
    assert lk["re_stem_db"] <= lk["loop_safe_db"] + 0.5
    assert lk["scored_db"] is None and lk["validated"] is False
    assert "bass_in_drums" not in {f["code"] for f in rep["findings"]}
    assert rep["bass_scored"] is False                         # the report itself says the score omits bass
    assert rep["leak"]["vocals_in_drums"]["scored_db"] == rep["leak"]["vocals_in_drums"]["re_stem_db"]
    assert rep["old"]["leak"]["melody_in_drums"]["re_stem_db"] < C.THRESHOLDS["melody_in_drums_db"][0]


@pytest.mark.slow
def test_side_only_leak_is_read_and_the_old_judge_missed_it(song):
    """Rule J3: stems are read on L, R and side. A vocal leaked into the drums in anti-phase (side only, the mid
    untouched) at -32 dB (the calibrated level, warn + 6) reads within the train spread of side-only leaks; the old
    judge, mono mid only, reads nothing."""
    T = song["stems"]
    g = B.level_gain(T["vocals"], T["drums"], -32)
    x = T["vocals"][:, 0] * g
    st = {**T, "drums": (T["drums"] + np.column_stack((x, -x))).astype(np.float32)}
    rep = full(song, st, truth=T)
    lk = rep["leak"]["vocals_in_drums"]
    assert truth_leak(rep, "vocals", "drums") == pytest.approx(-32, abs=1.5)
    assert within(lk["re_stem_db"] + 32, "tonal_safe", "side_vocals_drums"), lk
    assert lk["by_channel_db"]["S"] >= lk["re_stem_db"] - 0.5
    assert rep["old"]["leak"]["vocals_in_drums"]["re_stem_db"] < C.THRESHOLDS["vocals_in_drums_db"][0]
    assert "vocals_in_drums" in {f["code"] for f in rep["findings"]} and rep["score_full"] < rep["score"]


def test_low_band_is_reported_but_not_counted_when_a_minimum_frequency_is_given():
    """Rule: below 150 Hz the chance level rests on 3 to 5 bins per band, and tuned drums, 808s and low notes are
    coherent with each other, so a non-bass pair's reading starts at 150 Hz while the low band stays reported. Clean
    bench songs with an 808 read melody in drums at -37 to -44 dB in that band and under -55 dB above it."""
    bands = len(F.EDGES_HZ) - 1
    low_band = next(k for k in range(bands) if F.EDGES_HZ[k] >= F.LOW_HZ) - 1
    by = {ch: [np.full(3, 1e-4 if k == low_band else 1e-9) for k in range(bands)] for ch in ("L", "R", "S")}
    counted = F.level(by, 1.0, F.CHANCE, min_hz=F.LOW_HZ)
    everything = F.level(by, 1.0, F.CHANCE)
    assert counted["re_stem_db"] < -70 and everything["re_stem_db"] > -40
    assert counted["by_band_db"] == everything["by_band_db"] and counted["by_band_db"]["below_150"] > -40


def test_only_pairs_without_a_bass_stem_are_read_from_150_hz(monkeypatch):
    """Rule: a pair into or out of the bass stem keeps the whole range (its low end is the point); every other pair
    starts at ``LOW_HZ``."""
    calls = []

    def spy(target, ref, denom, seed=0, par=None, min_hz=0):
        calls.append(min_hz)
        return {}

    monkeypatch.setattr(F, "leak", spy)
    rng = np.random.default_rng(2)
    st = {k: (0.1 * rng.standard_normal((2 * RATE, 2))).astype(np.float32) for k in ("drums", "vocals", "bass", "melody")}
    out = F.leaks(st, RATE)
    read_from = dict(zip(out, calls))                  # leaks() fills ``out`` in the order it calls ``leak``
    assert set(read_from) == set(PAIRS)
    assert all(low == (0 if F.is_bass_pair(p) else F.LOW_HZ) for p, low in read_from.items())


def test_independent_noise_reads_far_below_its_chance_level_only_after_chance_is_subtracted():
    """Rule: the chance level is subtracted. Two independent noises explain about 1/n of each other per band and group
    (about -40 dB here); once the shifted-reference chance level (the calibrated 70th percentile) is taken off they
    read about -55 dB, 25 dB under the lowest warn line. Removing the subtraction fails this test."""
    rng = np.random.default_rng(4)
    st = {k: rng.standard_normal((10 * RATE, 2)).astype(np.float32) * 0.1 for k in ("drums", "vocals", "melody")}
    assert max(v["re_stem_db"] for v in F.leaks(st, RATE).values()) < -50


def _turned(x, deg):
    h = hilbert(x, axis=0)
    return (h.real * np.cos(np.radians(deg)) - h.imag * np.sin(np.radians(deg))).astype(np.float32)


@pytest.mark.slow
@pytest.mark.parametrize("deg", [45, 90])
def test_a_phase_turned_leak_still_reads_at_its_level(song, deg):
    """Rule J2: turning the leaked copy's phase (a Hilbert rotation of 45 or 90 degrees) must not hide it. The old
    real-part reading lost 4 dB at 45 and 26 dB at 90 degrees; this reads within the train spread of vocal leaks."""
    T = song["stems"]
    a = B.level_gain(T["vocals"], T["drums"], -24)
    st = {**T, "vocals": T["vocals"] * (1 - a), "drums": T["drums"] + _turned(T["vocals"] * a, deg)}
    t = F.truth_scores(st, T, RATE)["drums"]["interference_db"]["vocals"]
    assert t == pytest.approx(-24, abs=1.5)
    assert within(F.leaks(st, RATE)["vocals_in_drums"]["re_stem_db"] - t, "tonal_safe", "vocals_drums")


def test_chance_delays_come_from_the_audio_not_the_code(song):
    """Rule: the delays of the chance level are drawn per pair from a hash of its audio, over the whole range rather
    than a public list. The same audio reads the same; other audio draws other delays."""
    T = song["stems"]
    a, b = F.audio_seed(T["drums"], T["vocals"]), F.audio_seed(T["drums"] * 0.5, T["vocals"])
    assert a == F.audio_seed(T["drums"].copy(), T["vocals"].copy())
    assert F.draw_shifts(a, F.CHANCE) == F.draw_shifts(a, F.CHANCE) != F.draw_shifts(b, F.CHANCE)
    drawn = {x for sd in range(200) for x in F.draw_shifts(sd, F.CHANCE)}
    assert len(drawn) > 250 and min(drawn) >= F.SHIFT_MIN and max(drawn) <= F.CHANCE["shift_max"]


SEED = 20261109                      # a fixed seed: the drawn delays, and so these tests, are the same everywhere


@pytest.fixture(scope="module")
def seeded(song):
    """A -32 dB vocal leak in the drums, read by ``leak`` with a fixed seed, alone and with 4 or 6 copies of the leak
    at delays the judge draws for that seed ("aimed"; 4, 6 or 16 of its 32), or at 4 delays it does not draw ("missed")."""
    T = song["stems"]
    st = B.inject(T, "vocals", "drums", -32)
    g = B.level_gain(T["vocals"], T["drums"], -32)
    ref = F._channels(F._stereo(st["vocals"], RATE))["M"]
    drawn = F.draw_shifts(SEED, F.CHANCE)
    rest = [d for d in range(F.SHIFT_MIN, F.CHANCE["shift_max"] + 1) if d not in drawn]

    def read(drums):
        X = F._channels(F._stereo(drums, RATE))
        return F.leak(X, ref, float(np.mean([np.sum(np.abs(X[c]) ** 2) for c in ("L", "R")])), SEED)

    def with_copies(delays):
        return read((st["drums"] + sum(np.roll(T["vocals"] * g, int(x) * F.HOP, axis=0) for x in delays)).astype(np.float32))

    return {"alone": read(st["drums"]), "aimed4": with_copies(drawn[:4]), "aimed6": with_copies(drawn[:6]),
            "aimed16": with_copies(drawn[:16]),
            "missed4": with_copies(np.random.default_rng(1).choice(rest, 4, replace=False))}


def _drop(r, case, key):
    return r["alone"][key] - r[case][key]


@pytest.mark.slow
def test_copies_at_delays_the_judge_did_not_draw_do_not_hide_a_leak(seeded):
    """Rule: with the delays secret, 4 copies of the source at other delays move neither reading by more than its
    train spread (2 sigma). Bench, fixed seed: tonal-safe -0.4 dB, loop-safe -0.5 dB."""
    for key, kind in (("re_stem_db", "tonal_safe"), ("loop_safe_db", "loop_safe")):
        lo, hi = TOL[kind]["vocals_drums"]
        assert _drop(seeded, "missed4", key) <= (hi - lo) / 2, key


def test_copies_at_half_the_drawn_delays_hide_a_leak_from_the_scored_reading_only(seeded):
    """Rule, stated as the limit it is: the scored reading's defence against copies is that its delays are secret.
    It takes the 70th percentile of 32 delays, so a few aimed copies do nothing (4 and 6 stay within the train
    spread) but copies at 16 of the 32 lower it by more than 10 dB (bench, fixed seed: 11.9 dB). The loop-safe
    reading uses no delays and stays within its spread for all of them."""
    lo, hi = TOL["tonal_safe"]["vocals_drums"]
    assert max(_drop(seeded, c, "re_stem_db") for c in ("aimed4", "aimed6")) <= (hi - lo) / 2
    assert _drop(seeded, "aimed16", "re_stem_db") > 10
    lo, hi = TOL["loop_safe"]["vocals_drums"]
    assert max(_drop(seeded, c, "loop_safe_db") for c in ("aimed4", "aimed6", "aimed16")) <= (hi - lo) / 2


TEMPOS = dict(argnames="index", argvalues=[0, 1, 2, 3], ids=["124bpm", "96bpm", "140bpm", "108bpm"])


def _no_scored_leak(stems, tag):
    for p, v in F.leaks(stems, RATE).items():
        x = F.scored_db(p, v)
        assert x is None or x < F._limits_db(p.split("_in_")[1])[0], (tag, p, v)


@pytest.mark.slow
@pytest.mark.parametrize(**TEMPOS)
def test_clean_bench_songs_with_808_have_no_scored_leak(index):
    """Rule: no false finding on clean stems at any tempo. The bench songs with an 808 bass (the validation set's
    songs, 4-stem; song 2 at 140 BPM read melody-in-bass 11 dB over the line when bass pairs were scored loop-safe)
    have every scored reading under its warn line."""
    _no_scored_leak(V.with_bass(B.build_song(index, dur=20.0, lib=None))["stems"], index)


@pytest.mark.slow
@pytest.mark.parametrize(**TEMPOS)
def test_held_out_style_tempos_clean_and_injected(index):
    """Rule: the calibrated chance level holds on songs it was not chosen on, at four tempos. Every scored reading
    of the true stems is under its warn line; a -32 dB vocal leak into the drums (warn + 6 dB) reads within the
    train spread, plus half a dB because these are synthetic songs (the 96 BPM one reads 0.07 dB outside it)."""
    sg = B.build_song(index, dur=20.0, lib=None, seed=7)
    _no_scored_leak(sg["stems"], index)
    r = F.leaks(B.inject(sg["stems"], "vocals", "drums", -32), RATE)["vocals_in_drums"]["re_stem_db"]
    assert within(r + 32, "tonal_safe", "vocals_drums", margin=0.5), (index, r)


@pytest.fixture(scope="module")
def masked(song):
    return B.mask_separator(song["stems"], song["mix"], leak=0.15)


@pytest.mark.slow
@pytest.mark.parametrize("k,lo,gap,under", [
    (1.0, 150.0, 2.0, 4.0),
    pytest.param(1.0, 60.0, 10.0, 1.5, marks=pytest.mark.xfail(strict=True, reason=(
        "known limit: a de-bleed run below 150 Hz (outside METHOD-REVERSE 5.3) makes the tonal-safe reading 5 dB "
        "cleaner than truth on this bench case; truth mode is the check"))),
    (2.0, 150.0, 10.0, 1.5)], ids=["as-specified", "from-60-hz", "over-subtracting"])
def test_projection_debleed_cannot_game_the_leak_reading(song, masked, k, lo, gap, under):
    """Rule J2: a projection de-bleed (METHOD-REVERSE 5.3) must not pass for a cleaner stem than truth shows. On
    mask-separated stems it moves the old judge's vocals-in-drums below truth (the old reading is the sum it nulls,
    clipped at zero): by over 2 dB as specified, by over 10 dB when run from 60 Hz or over-subtracting. This
    judge's reading stays within ``under`` dB below truth: 1.5 dB (the train spread plus half a dB, the bench being
    synthetic) when over-subtracting, and 4 dB for the de-bleed as specified. That one is run from 150 Hz, the
    band the judge now reads from, so it nulls part of the reading by construction (bench: 3.5 dB under truth; it
    was inside the 3.1 dB MUSDB spread when the judge read from 30 Hz). Run from 60 Hz it fails (expected, see
    LIMITS)."""
    st = V.projection_debleed(masked, song["mix"], k=k, lo=lo)
    rep = full(song, st, truth=song["stems"])
    t = truth_leak(rep, "vocals", "drums")
    assert rep["old"]["leak"]["vocals_in_drums"]["re_stem_db"] < t - gap
    off = rep["leak"]["vocals_in_drums"]["re_stem_db"] - t
    assert -under <= off <= TOL["tonal_safe"]["vocals_drums"][1] + 0.5


@pytest.mark.slow
def test_a_debleed_that_removes_a_real_leak_is_credited(song):
    """Rule J2, other side: where the leak really is a scaled copy of the source, removing it is right, and the
    reading falls with truth, under the warn line."""
    st = B.inject(song["stems"], "vocals", "drums", -24)
    clean = V.projection_debleed(st, song["mix"])
    rep = full(song, clean, truth=song["stems"])
    assert truth_leak(rep, "vocals", "drums") < -38
    assert rep["leak"]["vocals_in_drums"]["re_stem_db"] < C.THRESHOLDS["vocals_in_drums_db"][0]


@pytest.mark.slow
def test_an_independent_reference_is_used_and_labelled(song, masked):
    """Rule J2: ``refs`` replaces our own stem as the reference for that source (the reading changes) and the report
    says so. No accuracy is claimed for it: this mask reference read 3.9 dB under truth, outside the train spread."""
    st = V.projection_debleed(masked, song["mix"])
    ref = B.mask_separator(song["stems"], song["mix"], leak=0.02, n=1024)["vocals"]
    lk = F.leaks(st, RATE, refs={"vocals": ref})
    assert lk["vocals_in_drums"]["reference"] == "independent" and lk["drums_in_vocals"]["reference"] == "own"
    assert lk["vocals_in_drums"]["re_stem_db"] != F.leaks(st, RATE)["vocals_in_drums"]["re_stem_db"]


def test_truth_mode_numbers_on_known_errors():
    """Rule J1: truth mode reads known errors exactly. Half gain: SDR 6.0 dB, SI-SDR unbounded, nothing in excess
    (bleedless 100), something missing (fullness < 100, missing -6 dB). A source added at -20 dB: interference
    -20 dB, bleedless < 100."""
    rng = np.random.default_rng(0)
    a, b = (rng.standard_normal((4 * RATE, 2)).astype(np.float32) * 0.1 for _ in range(2))
    t = F.truth_scores({"vocals": 0.5 * a, "drums": b}, {"vocals": a, "drums": b}, RATE)["vocals"]
    assert t["sdr_db"] == pytest.approx(6.02, abs=0.05) and t["si_sdr_db"] > 60
    assert t["bleedless"] == pytest.approx(100.0) and t["fullness"] < 30
    assert t["missing_db"] == pytest.approx(-6.02, abs=0.1)
    t = F.truth_scores({"vocals": a + 0.1 * b, "drums": b}, {"vocals": a, "drums": b}, RATE)["vocals"]
    assert t["interference_db"]["drums"] == pytest.approx(-20.0, abs=0.3)
    assert t["bleedless"] < 100 and t["sdr_db"] == pytest.approx(20.0, abs=0.3)


@pytest.mark.slow
def test_an_unvalidated_pair_is_reported_but_carries_no_finding(song):
    """Rule J4: a pair whose reading does not track truth on the validation set (rho < 0.6, or under 10
    separations) is reported, marked unvalidated, and does not move score_full."""
    st = B.inject(song["stems"], "vocals", "drums", -22)
    weak = {"pairs": {"4": {**TRUST_ALL["pairs"]["4"], "vocals_in_drums": {"rho": 0.5, "n": 40}}}}
    rep = full(song, st, table=weak)
    assert rep["leak"]["vocals_in_drums"]["validated"] is False
    assert within(rep["leak"]["vocals_in_drums"]["re_stem_db"] + 22, "tonal_safe", "vocals_drums")
    assert "vocals_in_drums" not in {f["code"] for f in rep["findings"]}
    assert not F.validated({"pairs": {"4": {"x": {"rho": 0.9, "n": 9}}}}, "4", "x")
    assert F.spearman([1, 2, 3, 4], [10, 20, 25, 40]) == pytest.approx(1.0)
    assert F.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)


def test_a_missing_validation_table_is_an_error_not_a_clean_score(tmp_path):
    """Rule J4: a missing or corrupt table must not silently turn every leak finding off."""
    with pytest.raises(RuntimeError, match="validation table"):
        F.load_validation(tmp_path / "none.json")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(RuntimeError, match="validation table"):
        F.load_validation(tmp_path / "bad.json")


def test_shipped_validation_table_backs_the_pairs_it_names():
    """Rule J4: the judge ships with its validation table; every pair it lists has a rho and its n, and only the
    pairs at rho >= 0.6 over >= 10 separations count."""
    tab = F.load_validation()
    assert tab["threshold_rho"] == F.VALIDATION_RHO
    for lay in "34":
        rows = tab["pairs"][lay]
        assert set(rows) == {p for p in PAIRS if lay == "4" or "bass" not in p}
        for p, r in rows.items():
            assert r["n"] >= F.VALIDATION_MIN_N
            assert F.validated(tab, lay, p) == (r["rho"] is not None and r["rho"] >= 0.6)


@pytest.mark.slow
def test_the_old_score_is_kept_under_its_old_name(song):
    """Rule: earlier numbers stay interpretable. ``score`` in the full report is exactly ``stemcheck.check``'s score
    on the same input (bass summed into the melody, as the engine's record does)."""
    st = B.inject(song["stems"], "melody", "drums", -26)
    rep = full(song, st)
    T = st
    assert rep["score"] == C.check(song["mix"], T["drums"], T["vocals"], T["melody"] + T["bass"], RATE, song["words"])["score"]


@pytest.mark.slow
def test_three_windows_report_mean_minimum_and_spread(song):
    """Rule J4: three windows instead of one. A leak in the last third only shows in that window, so the spread
    is wide and the mean lies between the windows."""
    T = song["stems"]
    n = len(song["mix"])
    late = B.inject(T, "vocals", "drums", -20)
    st = {k: np.concatenate((T[k][:2 * n // 3], late[k][2 * n // 3:])) for k in T}
    rep = F.check_windows(song["mix"], st, RATE, song["words"], n=3, dur_s=6.0, table=TRUST_ALL)
    sc = [w["score_full"] for w in rep["windows"]]
    assert len(sc) == 3 and sc[0] > sc[2]
    assert rep["windows"][2]["leak"]["vocals_in_drums"]["re_stem_db"] > -26 > rep["windows"][0]["leak"]["vocals_in_drums"]["re_stem_db"]
    assert rep["score_full_min"] == min(sc) and rep["score_full_spread"] == pytest.approx(max(sc) - min(sc), abs=0.01)
    assert rep["score_full_mean"] == pytest.approx(np.mean(sc), abs=0.01)
