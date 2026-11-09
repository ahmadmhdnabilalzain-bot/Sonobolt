"""BPM-gap bridge behind ``DJAI_BPM_BRIDGE``: tempo map maths, grid and bar alignment, key rule, the scratch score, level
match, peak ceiling, flag off by default. Numbers only, synthetic grids and signals: these say the bridge does what it says,
not that it sounds good."""
import numpy as np
import pytest
from scipy.integrate import quad

from djai.lean import SAMPLE_RATE as RATE
from djai.lean import bpm_bridge as BB
from djai.lean import bridge_beat as BT
from djai.lean import bridge_scratch as SC
from djai.lean import scratch as S
from djai.lean import scratch_join as SJ
from djai.lean.loudness import _lufs

BPB = 4
PRE, POST = 2.0, 4.0


def grid(bpm: float, bars: int, first_s: float = 0.4) -> np.ndarray:
    return first_s + np.arange(bars + 1) * 60.0 * BPB / bpm


def timeline(a_bpm=90.0, b_bpm=108.0, chorus=(40, 48), cue=8) -> BB.Timeline:
    return BB.plan_timeline(grid(a_bpm, 80), chorus, grid(b_bpm, 60), cue, BPB)


def noise(seconds: float, seed: int, db: float = -14.0) -> np.ndarray:
    """A stand-in song: steady noise near the target loudness."""
    return np.random.default_rng(seed).standard_normal((int(seconds * RATE), 2)) * 10 ** (db / 20)


@pytest.fixture(scope="module")
def bridge() -> BB.Bridge:
    return BB.render(timeline(), "G major", False, RATE)


@pytest.fixture(scope="module")
def clip(bridge):
    return BB.assemble(noise(160, 1), noise(60, 2), bridge, RATE, PRE, POST)


def test_flag_is_off_by_default(monkeypatch):
    monkeypatch.delenv(BB.FLAG, raising=False)
    assert not BB.enabled()
    monkeypatch.setenv(BB.FLAG, "1")
    assert BB.enabled()


def test_bridge_is_for_gaps_over_ten_bpm():
    assert BB.needs_bridge(90.0, 100.5) and BB.needs_bridge(128.0, 100.0)
    assert not BB.needs_bridge(90.0, 100.0)


@pytest.mark.parametrize("a,b", [(90.0, 110.0), (128.0, 100.0)])
def test_ramp_glides_from_one_tempo_to_the_other_and_holds_bar_8(a, b):
    t = BB.ramp_bpm(a, b, np.linspace(0, 32, 129))
    assert t[0] == a and t[-1] == b and np.all(t[t.size * 28 // 32:] == b)
    assert np.all(np.diff(t) * np.sign(b - a) >= 0)                         # never turns back
    assert abs(BB.ramp_bpm(a, b, 0.25) - a) < 0.02 * abs(b - a)               # no lurch out of the outgoing tempo


def test_ramp_seconds_are_the_tempo_integral():
    beats, secs = BB.ramp_map(90.0, 110.0, BPB)
    exact = quad(lambda x: 60.0 / BB.ramp_bpm(90.0, 110.0, x), 0, BB.RAMP_BEATS)[0] + 4 * 60.0 / 110.0
    assert secs[-1] == pytest.approx(exact, rel=1e-6)
    assert secs[-1] == pytest.approx(19.1, abs=0.05)                         # the research's figure for 90 -> 110
    assert np.all(np.diff(secs) > 0)


def test_entry_and_landing_are_the_songs_own_bars():
    a, b = grid(90.0, 80), grid(108.0, 60)
    tl = BB.plan_timeline(a, (40, 48), b, 8, BPB)
    assert tl.bars == BB.ENTRY_BARS + BB.RAMP_BARS + BB.LANDING_BARS
    assert tl.ramp_s == pytest.approx(a[48] + tl.a_offset_s)            # bar 1 is the chorus's end downbeat
    assert tl.landing_s == pytest.approx(b[8] + tl.b_offset_s)          # bar 17 is the vocal cue bar's downbeat
    assert tl.landing_start_s == pytest.approx(b[0] + tl.b_offset_s)    # bar 9 is 8 of its bars earlier
    assert np.allclose(tl.tempo[:4], 90.0) and np.allclose(tl.tempo[-9:], 108.0)   # bar 8 already at the incoming tempo
    assert np.all(np.diff(tl.tempo) >= -1e-9)


def test_short_intro_lands_on_the_cue_bar_anyway():
    b = grid(108.0, 60)
    tl = BB.plan_timeline(grid(90.0, 80), (40, 48), b, 3, BPB)
    assert tl.landing_s == pytest.approx(b[3] + tl.b_offset_s)
    assert tl.landing_start_s - tl.b_offset_s == pytest.approx(b[0] - 5 * 60.0 * BPB / 108.0)   # 5 bars before its first


def test_short_chorus_shortens_the_entry():
    assert timeline(chorus=(40, 42)).entry_bars == 2


def test_kick_hits_land_on_the_downbeats_through_the_ramp():
    tl = timeline()
    n = int(round(tl.landing_s * RATE))
    kick = BT.render_beat(tl.time_of, tl.bars, BPB, "A minor", n, RATE)["kick"]
    for bar in range(1, tl.bars):
        at = int(round(tl.bar_s(bar) * RATE))
        assert np.abs(kick[at - 200:at]).max() < 1e-6 < np.abs(kick[at:at + 200]).max()


def test_steps_are_beats_through_the_map():
    def time_of(beats):
        return np.interp(beats, [0, 2, 4], [0.0, 1.0, 3.0])                 # beats 3 and 4 last twice beats 1 and 2
    assert np.allclose(BT.step_times(time_of, 0, 4, (0, 2, 4, 10, 16)), [0.0, 0.25, 0.5, 1.5])


def test_chords_loop_in_the_key_from_the_tonic():
    assert BT.parse_key("G major") == (7, "major") and BT.parse_key("C# minor") == (1, "minor")
    assert BT.chord_of_bar(0, 7, "major") == (43, (55, 59, 62))         # G2 under G3 B3 D4
    assert BT.chord_of_bar(4, 7, "major") == BT.chord_of_bar(0, 7, "major")
    assert BT.chord_of_bar(0, 9, "minor") == (45, (57, 60, 64))         # A minor: A2 under A3 C4 E4
    assert BT.chord_of_bar(1, 9, "minor")[0] % 12 == 5                  # then VI: F


def test_keys_sit_together_within_one_camelot_step():
    assert BT.keys_sit_together("G major", "E minor") and BT.keys_sit_together("G major", "D major")
    assert not BT.keys_sit_together("G major", "Ab major")


def test_layers_enter_and_leave_on_their_bars():
    tl = timeline()
    n = int(round(tl.landing_s * RATE)) + RATE
    g = {k: BB.curve(n, RATE, v) for k, v in BB.layer_keys(tl, chords_in_entry=False).items()}
    edge = int(BB.EDGE_S * RATE)
    at = {name: int(round(t * RATE)) for name, t in (("ramp", tl.ramp_s), ("land", tl.landing_start_s),
                                                    ("full", tl.full_s), ("end", tl.landing_s))}
    early = at["ramp"] - edge
    assert g["bass"][:early].max() == 0 and g["chords"][:early].max() == 0 and g["kick"][:int(tl.bar_s(2) * RATE)].max() == 0
    assert g["hats"][early - 1] == pytest.approx(10 ** (BB.ENTRY_DB / 20), abs=0.01)
    assert g["kick"][at["ramp"]] == 1 and g["bass"][at["ramp"]] == 1
    assert g["chords"][at["full"]:].max() == 0 and g["b_high"][at["full"]:].min() == 1 and g["b_high"][:at["land"]].max() == 0
    for low in ("kick", "bass"):                                         # one low end at a time: the swap is on bar 17
        assert g[low][at["end"] - edge - 1] == 1 and g[low][at["end"]:].max() == 0
    assert g["b_low"][:at["end"] - edge].max() == 0 and g["b_low"][at["end"]:].min() == 1
    assert g["hats"][at["end"]:].max() == 0
    assert g["a"][int(round((tl.ramp_s + BB.A_OUT_S) * RATE)):].max() == 0 and g["a"][at["ramp"] - 1] == 1


def test_chords_come_in_under_the_chorus_only_when_their_keys_sit_together():
    tl = timeline()
    n = int(round((tl.ramp_s - BB.EDGE_S) * RATE))
    assert BB.curve(n, RATE, BB.layer_keys(tl, True)["chords"])[-1] > 0
    assert BB.curve(n, RATE, BB.layer_keys(tl, False)["chords"]).max() == 0


def test_score_is_one_phrase_per_ramp_bar_with_no_bar_repeating_the_last():
    assert len(SC.SCORE) == BB.RAMP_BARS
    assert all(beats in (2, 4) for _, beats in SC.SCORE)
    techniques = [t for t, _ in SC.SCORE]
    assert all(x != y for x, y in zip(techniques, techniques[1:]))


@pytest.mark.parametrize("bpm", [80.0, 95.0, 110.0, 140.0])
def test_every_phrase_plays_across_the_tempo_range(bpm):
    for technique, beats in SC.SCORE:                                    # raises where the hands would need over 5x
        assert len(SJ.phrase_audio(SJ.parts_for(technique, beats, bpm), SC.ah("C minor", RATE).sample, bpm)) > 0


def test_phrases_drift_from_the_gliding_grid_by_milliseconds():
    tl = timeline(90.0, 110.0)
    worst = max(SC.grid_drift_ms(tl.time_of, tl.ramp_beat + (i + 1) * BPB, b) for i, (_, b) in enumerate(SC.SCORE))
    assert 0 < worst < 5.0


def test_sources_are_ours_and_tuned_to_the_key():
    a = SC.ah("A minor", RATE).sample.audio[:, 0]
    f = np.fft.rfftfreq(len(a), 1 / RATE)[np.argmax(np.abs(np.fft.rfft(a * np.hanning(len(a))))[:int(400 * len(a) / RATE)])]
    assert f == pytest.approx(110.0, rel=0.03) or f == pytest.approx(220.0, rel=0.03)      # A2 or its octave
    assert SC.stab("A minor", RATE).reason == "synthesised stab"


def test_beat_bars_1_to_8_sit_at_the_target(bridge):
    tl = bridge.timeline
    x = bridge.beat[int(round(tl.ramp_s * RATE)):int(round(tl.landing_start_s * RATE))]
    assert _lufs(np.stack((x, x), 1), RATE) == pytest.approx(BB.TARGET_LUFS, abs=0.1)


def test_scratches_end_on_each_ramp_downbeat_and_are_heard(bridge, clip):
    tl, rows = bridge.timeline, clip[1]["scratches"]
    assert len(rows) == BB.RAMP_BARS
    for i, r in enumerate(rows):
        assert r["end_s"] == pytest.approx(PRE + tl.bar_s(tl.entry_bars + i + 1), abs=1e-4)
        assert r["start_s"] == pytest.approx(PRE + float(tl.time_of(tl.ramp_beat + (i + 1) * BPB - r["beats"])), abs=1e-3)
        assert r["audible"]
    assert max(r["end_s"] for r in rows) <= PRE + tl.landing_start_s + 1e-4                 # bars 9-16 left to the intro


def test_same_inputs_same_audio(bridge, clip):
    assert np.array_equal(BB.render(timeline(), "G major", False, RATE).beat, bridge.beat)
    assert np.array_equal(BB.assemble(noise(160, 1), noise(60, 2), bridge, RATE, PRE, POST)[0], clip[0])


def test_clip_keeps_the_ceiling_with_one_static_gain(bridge):
    loud = np.clip(noise(160, 3, db=0.0), -1, 1)                          # a song peaking at full scale
    out, row = BB.assemble(loud, noise(60, 2), bridge, RATE, PRE, POST)
    assert 20 * np.log10(np.abs(out).max()) <= BB.CEILING_DBFS - BB.PEAK_MARGIN_DB + 1e-9
    assert row["clip_gain_db"] < 0 and row["peak_dbfs"] == pytest.approx(BB.CEILING_DBFS - BB.PEAK_MARGIN_DB, abs=0.01)


def test_the_incoming_vocal_starts_on_bar_17(bridge):
    tl = bridge.timeline
    silent = BB.Bridge(tl, "G major", False, np.zeros_like(bridge.beat), {})
    b = noise(60, 4, db=-60.0)
    b[int(round(grid(108.0, 60)[8] * RATE))] = 0.9                         # the vocal's first frame, on its cue bar
    out, _ = BB.assemble(noise(160, 5, db=-60.0), b, silent, RATE, PRE, POST)
    after_bar_9 = int(round((PRE + tl.landing_start_s) * RATE))
    assert abs(after_bar_9 + int(np.argmax(np.abs(out[after_bar_9:, 0]))) - (PRE + tl.landing_s) * RATE) <= 1
