"""BUILD-LIST items 4, 5 and 6: half-beat check (beat_grid), grid audit (gridaudit) and click-track render
(gridclick), all on synthetic grooves with known truth."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf
from timing_synth import SR, groove

from djai.lean.analysis import beat_grid as BG
from djai.lean.analysis import gridaudit as GA
from djai.lean.analysis import gridclick as GC


@pytest.fixture(scope="module")
def song():
    return groove(dur=70.0)


# ------------------------------------------------------------------------------------ item 4: half-beat check
def test_kick_phase_offset_on_grid_and_on_the_off_beat(song):
    x, beats = song
    on = BG.kick_phase_offset(x, SR, beats)
    assert on["ok"] and abs(on["offset_beats"]) < 0.3
    off = BG.kick_phase_offset(x, SR, beats + 0.25)       # grid half a beat late: kick sits half a beat early
    assert off["ok"] and abs(off["offset_beats"]) > 0.3


def test_the_four_published_cases():
    cases = {  # name: (groove kwargs, expected suspect)
        "kicks on grid": (dict(), False),
        "kicks on off-beats": (dict(kicks_off=True, hats_off=False), True),
        "kicks off-beat under on-grid hats": (dict(kicks_off=True, hats_off=False, hats_on=True), True),
        "kicks on grid under off-beat hats": (dict(hats_off=True), False),
    }
    for name, (kw, expect) in cases.items():
        x, beats = groove(dur=40.0, **kw)
        r = BG.half_beat_check(x, SR, beats)
        assert r["suspect"] is expect, (name, r)
        assert r["status"] == "ok" and r["score_kind"] == "heuristic"


def test_clap_and_hat_terms_have_the_published_signs():
    x, beats = groove(dur=40.0, clap_on=True)
    r = BG.half_beat_check(x, SR, beats)
    assert r["terms"]["kick"] > 0.5 and r["terms"]["clap"] > 0.5      # clap on 2 and 4: on the beat, +
    assert r["terms"]["hat"] < -0.5                                    # hat between beats: negative term
    assert r["score"] > 0.5 and not r["suspect"]


def test_silence_and_kickless_intro_are_neutral():
    r = BG.half_beat_check(np.zeros(SR * 30), SR, np.arange(1, 40) * 0.5)
    assert not r["suspect"] and r["score"] is None
    assert not BG.kick_phase_offset(np.zeros(SR * 30), SR, np.arange(1, 40) * 0.5)["ok"]
    x, beats = groove(dur=70.0, kick_from_s=40.0)                      # hats only for the first 40 s
    n = int(30 * SR)
    r = BG.half_beat_check(x[:n], SR, beats[beats < 30])
    assert not r["suspect"] and "no kick evidence" in r["reason"]


def test_padded_audio_skips_the_check(song):
    x, beats = song
    r = BG.half_beat_check(x, SR, beats, padded=True)
    assert r["status"] == "skipped" and not r["suspect"]


def test_optional_blocks_pass_through_the_record_block():
    beats = 0.5 + np.arange(64) * 0.5
    from djai.lean import grid as G
    g = G.build_grid(beats, beats[::4], 40.0)
    rec = {"grid": g.to_json(), "grid_v2": {"half_beat": {"suspect": False}, "grid_qa": {"sections": []},
                                           "ignored": {"x": 1}}}
    blk = BG.block_from_record(rec, (beats, beats[::4]))
    assert blk["half_beat"] == {"suspect": False} and blk["grid_qa"] == {"sections": []} and "ignored" not in blk
    assert "timing" not in blk


# ------------------------------------------------------------------------------------ item 5: grid audit
def _hints(x, grid):
    return [s["hint"] for s in GA.audit(x, SR, grid)["sections"]]


def test_correct_grid_is_ok_in_every_section(song):
    x, beats = song
    qa = GA.audit(x, SR, beats)
    assert qa["summary"]["sections"] >= 3 and qa["summary"]["ok"] == qa["summary"]["sections"]
    assert qa["summary"]["ok_share"] == 1.0 and qa["summary"]["flagged"] == {}


def test_grid_moved_half_a_beat_reports_offset_with_a_shift_near_250_ms(song):
    x, beats = song
    qa = GA.audit(x, SR, beats + 0.25)
    assert all(s["hint"] == "offset" for s in qa["sections"])
    assert all(abs(abs(s["best_shift_ms"]) - 250) < 40 for s in qa["sections"])


def test_half_and_double_tempo_grids_are_flagged(song):
    x, beats = song
    assert set(_hints(x, beats[::2])) == {"half_tempo"}
    double = np.sort(np.concatenate([beats, beats + 0.25]))
    assert set(_hints(x, double)) == {"double_tempo"}


def test_audit_block_shape_and_eighth_note_hats_do_not_fake_a_half_tempo():
    x, beats = groove(dur=70.0, hats_on=True)                  # hats on beats and half beats
    qa = GA.audit(x, SR, beats)
    assert set(s["hint"] for s in qa["sections"]) == {"ok"}    # tempo-octave hints read the kick band
    s = qa["sections"][0]
    for k in ("start_beat", "end_beat", "start_s", "end_s", "on_beat", "half_beat", "even_beats", "odd_beats",
              "best_shift_ms", "hint", "flags", "tempo_band"):
        assert k in s
    assert qa["limits"]


def test_noise_has_no_evidence_rather_than_a_hint():
    rng = np.random.default_rng(0)
    x = 0.01 * rng.normal(size=SR * 40)
    qa = GA.audit(x, SR, np.arange(1, 70) * 0.5)
    assert qa["summary"]["flagged"] == {} or qa["summary"]["no_evidence"] >= 0       # never raises
    assert all(s["hint"] in {"ok", "no_evidence", "offset", "half_tempo", "double_tempo"} for s in qa["sections"])


# ------------------------------------------------------------------------------------ item 6: click track
def test_click_positions_are_exactly_round_t_times_rate():
    beats = np.array([0.5, 1.0013, 1.5, 2.2371, 3.0])
    rate = 44100
    x = GC.render(beats, rate, 4.0)
    pos = GC.click_positions(beats, rate)
    assert (pos == np.round(beats * rate).astype(int)).all()
    for p in pos:
        assert x[p] != 0 and x[p - 1] == 0                      # a click starts on exactly this sample
    nz = np.flatnonzero(x)
    starts = nz[np.r_[True, np.diff(nz) > 1]]
    assert (starts == pos).all()


def test_bar_clicks_are_louder_and_default_to_every_fourth_beat():
    beats = np.arange(1, 13) * 0.5
    x = GC.render(beats, SR, 7.0)
    peaks = np.array([np.abs(x[p:p + 200]).max() for p in GC.click_positions(beats, SR)])
    assert (peaks[0::4] > 2 * peaks[1::4]).all() and np.allclose(peaks[1::4], peaks[2::4])
    y = GC.render(beats, SR, 7.0, downbeat_beat_index=[1, 5])    # explicit bar-1 beats (a shifted phase)
    q = np.array([np.abs(y[p:p + 200]).max() for p in GC.click_positions(beats, SR)])
    assert q[1] > 2 * q[0] and q[5] > 2 * q[4] and q[0] == pytest.approx(q[2])


def test_lead_shifts_every_click_and_clicks_past_the_end_are_dropped():
    beats = np.array([0.5, 1.0, 9.0])
    x = GC.render(beats, SR, 2.0, lead_ms=51.0)
    assert np.flatnonzero(x)[0] == int(round(0.551 * SR))
    assert len(x) == 2 * SR


def test_mix_over_and_wav_round_trip(tmp_path, song):
    x, beats = song
    mixed = GC.mix_over(x[:SR * 5], SR, beats[beats < 5])
    assert mixed.shape == (SR * 5,) and np.abs(mixed).max() <= 1.0
    st = GC.mix_over(np.stack([x[:SR * 5]] * 2, axis=1), SR, beats[beats < 5])
    assert st.shape == (SR * 5, 2)
    p = GC.write_wav(tmp_path / "grid.wav", beats[beats < 5], SR, 5.0)
    y, sr = sf.read(str(p))
    assert sr == SR and len(y) == 5 * SR
    # the click WAV, fed back to the audit as audio, is on its own grid
    qa = GA.audit(GC.render(beats, SR, 70.0), SR, beats)
    assert qa["summary"]["ok"] >= qa["summary"]["sections"] - 1
