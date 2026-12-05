"""DJAI-405..432: the last bar before the song is heard and builds (no hole, no slam), in one of two shapes.

The 3 Dec renders (52 songs, owner's review) had a near-empty bar before the entry: on song 39 the 30 -> 1200 Hz sweep
left the loop 12 dB under its groove, the muted beat was empty and the peak-normalised swell averaged 16 dB under it;
the song then came in that much louder. These tests run the real ``last_bar_transition`` on the synthetic house fixture
and on plain synthetic signals. Levels are read K-weighted (``loudness.k_weight``, what a LUFS meter shows), as the
floor is. Engineering tests: they say the floor, the shapes and the splice do what they claim, not that a real edit
sounds right (listening accepted: none)."""

import numpy as np
import pytest

from djai.lean import intro_fx, intro_qa, intro_render
from djai.lean.ears.common import band, to_mono
from djai.lean.intro_fixtures import intro_case
from djai.lean.intro_qa import Edit
from djai.lean.loudness import k_weight

RATE = 44100


def _db(x):
    return 10 * np.log10(np.mean(np.square(to_mono(x), dtype=np.float64)) + 1e-12)


def _kdb(x, rate=RATE):
    return _db(k_weight(to_mono(x), rate))


def _fixture():
    c = intro_case("house", 0)
    r, bar = c.rate, c.bar_s
    beat = int(round(bar / 4 * r))
    b0 = c.truth["b_groove_s"]
    loop = (c.layers["drums"] + c.layers["bass"])[int(b0 * r) : int((b0 + 4 * bar) * r)]
    intro = np.concatenate([loop, loop])  # 8 bars
    song = c.audio[int(b0 * r) :]
    return c, intro, song, beat


def _run(effects, shape="riser"):
    c, intro, song, beat = _fixture()
    entry = len(intro)
    y, info = intro_fx.last_bar_transition(
        intro,
        c.rate,
        entry,
        beat,
        effects,
        swell_src=song[:beat],
        peak=float(np.abs(c.audio).max()),
        shape=shape,
    )
    k, kl = k_weight(to_mono(y), c.rate), k_weight(to_mono(intro), c.rate)
    g = _db(kl[entry - 16 * beat : entry - 8 * beat])  # the groove, K-weighted
    beats = [
        _db(k[entry - i * beat : entry - (i - 1) * beat]) - g for i in range(4, 0, -1)
    ]
    return c, intro, song, beat, entry, y, info, g, beats


def _zero_runs_ms(x, rate):
    m = (np.abs(x).max(axis=1) < 1e-5).astype(int)
    e = np.flatnonzero(np.diff(np.concatenate(([0], m, [0]))))
    return max([(b - a) * 1000.0 / rate for a, b in zip(e[::2], e[1::2])], default=0.0)


@pytest.mark.parametrize(
    "effects", [["hp_sweep", "suck_back"], ["hp_sweep"], ["riser", "hp_sweep"], []]
)
def test_riser_last_bar_is_heard_rises_into_beat_4_and_has_no_digital_silence(effects):
    c, intro, song, beat, entry, y, info, g, beats = _run(effects)
    assert (
        min(beats) >= intro_fx.BUILD_DB[0] - 1.0
    ), beats  # no beat of the last bar is a hole
    assert (
        beats[3] >= intro_fx.BUILD_DB[1] - 1.0
    ), beats  # beat 4 sits near the top of the floor
    assert (
        beats[3] >= beats[0] - 0.5 or beats[0] > -1.0
    ), beats  # it builds into beat 4 (or never left the groove)
    assert (
        _zero_runs_ms(y[entry - 8 * beat : entry], c.rate) < 20.0
    )  # no digital silence in the last 2 bars
    assert info["shape"] == "riser" and len(info["bleed"]) == 0  # the song after the entry stays the source


def test_riser_brightens_peaks_on_beat_4_keeps_headroom_and_does_not_slam():
    c, intro, song, beat, entry, y, info, g, beats = _run(["hp_sweep"])
    hi = band(to_mono(y[entry - 4 * beat : entry]), c.rate, *intro_fx.BUILD_BAND_HZ)
    per = [
        10 * np.log10(np.mean(hi[i * beat : (i + 1) * beat] ** 2) + 1e-12)
        for i in range(4)
    ]
    assert per[3] > per[0] + 3.0, per  # brighter on beat 4 than on beat 1
    assert int(np.argmax(beats)) == 3, beats  # the wedge peaks on beat 4
    assert (
        20 * np.log10(np.abs(y[entry - 4 * beat : entry]).max())
        <= intro_fx.LASTBAR_PEAK_DBFS + 0.01
    )
    assert (
        _kdb(song[:beat], c.rate) - g - beats[3] <= 6.0
    )  # the song comes in under 6 dB over beat 4: no slam


def test_the_riser_tail_bleeds_over_the_bar_line_and_decays(monkeypatch):
    monkeypatch.setattr(intro_fx, "BLEED_INTO_SONG", True)  # off by default: the song part is pinned as untouched
    c, intro, song, beat, entry, y, info, g, beats = _run(["hp_sweep"])
    bl = info["bleed"]
    head, tail = _db(bl[: beat // 8]), _db(bl[-beat // 8 :])
    assert head - tail >= 20.0  # it fades over the first beat of the song
    plan = {"pickup_s": None, "b_groove_bar": 0}
    mix = np.concatenate([np.zeros((entry, 2), np.float32), song])
    a0, _ = intro_render._assemble(y, mix, mix, c.rate, entry, entry, plan, False, None)
    a1, _ = intro_render._assemble(y, mix, mix, c.rate, entry, entry, plan, False, bl)
    d = a1 - a0
    assert (
        np.abs(d[:entry]).max() == 0.0
        and np.abs(d[entry : entry + beat // 4]).max() > 0.0
    )  # only after the bar line
    fill = intro_fx.build_layer(
        np.zeros((entry, 2), np.float32), c.rate, entry, beat, -20.0
    )
    edge = np.concatenate([fill[0].audio[entry - 64 :], fill[1][:64]])
    assert (
        np.abs(np.diff(edge, axis=0)).max()
        < 4 * np.abs(np.diff(fill[0].audio[entry - 2000 : entry], axis=0)).max()
    )  # no break at the line


def test_drop_shape_stops_the_kicks_after_beat_1_and_leaves_a_fading_tail():
    c, intro, song, beat, entry, y, info, g, beats = _run([], shape="drop")
    assert info["shape"] == "drop" and len(info["bleed"]) == 0
    kick = [
        _db(
            band(
                to_mono(y[entry - i * beat : entry - (i - 1) * beat]),
                c.rate,
                40.0,
                120.0,
            )
        )
        for i in range(4, 0, -1)
    ]
    assert max(kick[1:]) < kick[0] - 20.0, kick  # no kick pattern through beat 4
    assert min(beats[1:]) >= intro_fx.DROP_FLOOR_DB - 1.5, beats  # thin, never dead air
    assert beats[1] >= beats[3] - 1.0, beats  # a tail that tapers, not one that builds
    assert _zero_runs_ms(y[entry - 8 * beat : entry], c.rate) < 20.0
    with pytest.raises(ValueError):
        intro_fx.last_bar_transition(
            intro, c.rate, entry, beat, [], swell_src=song[:beat], shape="slam"
        )


def test_riser_edit_still_passes_the_existing_last_bar_gates():
    c, intro, song, beat, entry, y, info, g, beats = _run(["hp_sweep", "suck_back"])
    audio = np.concatenate([y, song]).astype(np.float32)
    audio[entry : entry + len(info["bleed"])] += info["bleed"]
    e = Edit(
        audio,
        c.rate,
        c.bpm,
        np.arange(32) * 60.0 / c.bpm,
        entry / c.rate,
        [entry / c.rate],
        song,
        effects=["hp_sweep", "suck_back"],
    )
    for gate in (
        intro_qa.check_fx_audible,
        intro_qa.check_transition,
        intro_qa.check_no_gap,
    ):
        res = gate(e)
        assert res.passed, (res.id, res.measured)


def test_suck_back_with_a_reference_ends_3_db_under_the_groove_whatever_the_tail(monkeypatch):
    monkeypatch.setattr(intro_fx, "SUCK_END_REL_DB", -3.0)  # the default, pinned here
    beat, entry = RATE // 2, 8 * 4 * (RATE // 2)
    rng = np.random.default_rng(0)
    for amp in (0.01, 0.3):
        first = (amp * rng.standard_normal((beat, 2))).astype(np.float32)
        lay = intro_fx.suck_back_layer(first, RATE, entry, beat, ref_db=-12.0)
        assert _db(lay.audio[entry - beat // 4 : entry]) == pytest.approx(
            -12.0 + intro_fx.SUCK_END_REL_DB, abs=0.5
        )
        assert (
            _db(lay.audio[entry - beat : entry])
            > _db(lay.audio[entry - 2 * beat : entry - beat]) + 6.0
        )  # still a swell


def test_build_layer_fills_only_the_missing_level():
    beat, entry = RATE // 2, 8 * 4 * (RATE // 2)
    t = np.arange(entry) / RATE
    loud = (
        (0.25 * np.sign(np.sin(2 * np.pi * 220 * t)))[:, None]
        .repeat(2, 1)
        .astype(np.float32)
    )
    ref = _kdb(loud)
    lay, bleed = intro_fx.build_layer(loud, RATE, entry, beat, ref_db=ref)
    assert (
        np.abs(lay.audio).max() < 1e-3 and lay.hard_cut
    )  # already over the floor: nothing added
    hole = loud.copy()
    hole[entry - beat :] = 0.0
    lay, bleed = intro_fx.build_layer(hole, RATE, entry, beat, ref_db=ref)
    fill = _kdb(lay.audio[entry - beat // 2 : entry]) - ref
    assert (
        intro_fx.BUILD_DB[1] - 2.0 <= fill <= intro_fx.BUILD_DB[1] + 1.0
    )  # the hole is filled up to the floor
    x = to_mono(lay.audio[entry - beat : entry])
    assert np.mean(band(x, RATE, 20.0, 300.0) ** 2) < 1e-3 * np.mean(
        x**2
    )  # R2 and no mud: the fill is a bright riser
    assert len(bleed) == beat


def test_tidy_low_end_makes_the_bass_mono_and_removes_rumble_and_dc():
    n = RATE * 2
    t = np.arange(n) / RATE
    bass = 0.3 * np.sin(2 * np.pi * 60 * t)
    hats = 0.05 * np.sin(2 * np.pi * 6000 * t)
    x = np.stack(
        [bass + hats + 0.05, -bass + hats + 0.05 + 0.2 * np.sin(2 * np.pi * 10 * t)],
        axis=1,
    ).astype(np.float32)
    y = intro_fx.tidy_low_end(x, RATE)
    mid = slice(RATE // 4, -RATE // 4)
    lo = np.stack(
        [band(y[:, 0], RATE, 20.0, 150.0), band(y[:, 1], RATE, 20.0, 150.0)], axis=1
    )[mid]
    assert np.mean(((lo[:, 0] - lo[:, 1]) / 2) ** 2) < 1e-3 * np.mean(
        bass**2
    )  # the low Side is gone
    assert (
        abs(float(y[mid, 0].mean())) < 1e-3 and abs(float(y[mid, 1].mean())) < 1e-3
    )  # no DC
    assert np.corrcoef(y[mid, 0], y[mid, 1])[0, 1] >= 0.0  # never out of phase
    hi = band(y[:, 0], RATE, 4000.0, 8000.0)[mid]
    assert np.sqrt(np.mean(hi**2)) == pytest.approx(
        0.05 / np.sqrt(2), rel=0.05
    )  # the top is untouched


def test_pickup_duck_lowers_the_intro_under_the_pickup_with_ramps():
    g = intro_render.pickup_duck(10000, RATE, 4000, 6000)
    assert g[0] == 1.0 and g[-1] == 1.0
    assert 20 * np.log10(g[5000]) == pytest.approx(
        -intro_render.PICKUP_DUCK_DB, abs=1e-3
    )
    assert np.all(np.abs(np.diff(g)) < 0.01)  # ramps, no step (no click)


def test_pickup_edit_ducks_the_loop_but_not_the_pickup():
    c, intro, song, beat = _fixture()
    entry = len(intro)
    g = entry + beat
    mix = np.concatenate([np.zeros((g, 2), np.float32), song])
    loop = np.full((entry, 2), 0.1, np.float32)
    plan = {"pickup_s": (0.0, 2 * beat / c.rate), "b_groove_bar": 1}
    out, p = intro_render._assemble(
        loop, mix, np.zeros_like(mix), c.rate, entry, g, plan, False
    )
    assert p == pytest.approx(2 * beat / c.rate)
    assert out[entry - beat, 0] == pytest.approx(
        0.1 * 10 ** (-intro_render.PICKUP_DUCK_DB / 20), rel=1e-3
    )
    assert out[entry - 4 * beat, 0] == pytest.approx(0.1, rel=1e-6)


def test_mud_and_loudness_are_advisory_and_never_fail_the_report():
    """DJAI-435: mud and loudness are measured and reported, never a failure (on main a mud miss refused the tease and the
    louder swell this PR needs, PR #463)."""
    ok = intro_qa.CheckResult("grid", True, {}, "")
    rep = intro_qa.QAReport({"grid": ok, "mud": intro_qa.CheckResult("mud", False, {"r_mud_intro_db": -14.6}, "6 dB"),
                             "loudness": intro_qa.CheckResult("loudness", False, {}, "")})
    assert rep.passed and rep.failed == [] and rep.advisory == ["mud", "loudness"]
    j = rep.to_json()
    assert j["passed"] and j["advisory"] == ["mud", "loudness"] and not j["checks"]["mud"]["passed"]
    rep.checks["splice"] = intro_qa.CheckResult("splice", False, {}, "")
    assert not rep.passed and rep.failed == ["splice"]
