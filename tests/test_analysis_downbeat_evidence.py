"""BUILD-LIST items 7 and 8: section-novelty downbeat evidence and the start-of-music prior, on synthetic songs."""
from __future__ import annotations

import numpy as np
import pytest
from timing_synth import SR, kick, place, sectioned

from djai import lean  # noqa: F401  (package import check)
from djai.lean import downbeat as DB
from djai.lean.analysis import downbeat_evidence as DE


@pytest.fixture(scope="module")
def sec():
    return sectioned(bars=40, change_bars=8)


# ------------------------------------------------------------------------------------ item 7: novelty
@pytest.mark.parametrize("shift", [0, 1, 2, 3])
def test_grid_shifted_by_whole_beats_recovers_the_bar_phase_every_time(sec, shift):
    x, P = sec
    beats = np.arange(shift, 160) * P                 # true bar 1 (index 0 of the original) is at index -shift mod 4
    ev = DE.novelty_from_audio(x, SR, beats)
    assert ev["evidence"] and not ev["offbeat"]
    assert ev["beat_phase"] == (-shift) % 4
    assert ev["share"] > 0.7 and ev["score_kind"] == "heuristic"


def test_grid_half_a_beat_off_gives_an_odd_winner(sec):
    x, P = sec
    ev = DE.novelty_from_audio(x, SR, np.arange(0, 158) * P + P / 2)
    assert ev["evidence"] and ev["offbeat"] and ev["best"] % 2 == 1 and ev["beat_phase"] is None
    assert DE.novelty_profile(ev)["k"] == 0.0         # an off-beat winner abstains from the beat vote


def test_stationary_track_has_no_evidence():
    x = np.zeros(int(81 * SR))
    for k in range(160):
        place(x, kick(SR), k * 0.5)
    ev = DE.novelty_from_audio(x, SR, np.arange(0, 160) * 0.5)
    assert not ev["evidence"] and ev["best"] is None and ev["reason"] != "ok"
    assert DE.novelty_profile(ev)["best"] is None


def test_profile_has_the_shape_downbeat_combine_takes(sec):
    x, P = sec
    ev = DE.novelty_from_audio(x, SR, np.arange(1, 160) * P)
    prof = ev["profile"]
    assert set(prof) >= {"P", "u", "k", "bars", "best"} and len(prof["P"]) == 4 and prof["k"] > 0.3
    out = DB.combine({"phrase": prof}, 4, {"phrase": 1.0})
    assert out["phase"] == prof["best"] == ev["beat_phase"]
    abstain = DB.combine({"phrase": DE.novelty_profile(DE.novelty_evidence(np.zeros((400, 12))))}, 4, {"phrase": 1.0})
    assert abstain["margin"] == 0.0


def test_other_meters_use_two_positions_per_beat():
    x, P = sectioned(bars=48, change_bars=8)          # 4 beats per bar in the audio; read it as 2 beats/bar
    ev = DE.novelty_evidence(DE.half_beat_profiles(x, SR, np.arange(0, 190) * P), beats_per_bar=2)
    assert len(ev["scores"]) == 4


# ------------------------------------------------------------------------------------ item 8: start prior
def _song(start_beat=0, pickup=False, dur_beats=48, kicks=True, P=0.5):
    """Kick (and a quiet pad) from ``start_beat``; a quiet pickup tone on the beat before it if ``pickup``."""
    x = np.zeros(int((dur_beats * P + 2) * SR))
    t = np.arange(len(x)) / SR
    pad = 0.05 * np.sin(2 * np.pi * 330 * t)
    for j in range(start_beat, dur_beats):
        if kicks:
            place(x, kick(SR), j * P)
    x[int(start_beat * P * SR):] += pad[int(start_beat * P * SR):]
    if pickup:
        a, b = int((start_beat - 1) * P * SR), int(start_beat * P * SR)
        x[a:b] += pad[a:b]
    return x, np.arange(0, dur_beats) * P


def test_song_that_starts_on_the_downbeat_agrees_with_the_prior():
    x, beats = _song(start_beat=0)
    r = DE.start_of_music_prior(x, SR, beats)
    assert r["vote"] == 0 and r["position"] == 0 and not r["pickup"] and not r["cancelled"]
    assert 0 < r["profile"]["k"] <= DE.PRIOR_K_MAX and r["profile"]["best"] == 0


def test_a_one_beat_pickup_is_not_locked_as_bar_one():
    x, beats = _song(start_beat=1, pickup=True)           # pad on beat 0, kick starts on beat 1
    r = DE.start_of_music_prior(x, SR, beats)
    assert r["pickup"] is True and r["cancelled"] and r["vote"] is None
    assert r["profile"]["k"] == 0.0 and r["profile"]["best"] is None


def test_silent_lead_votes_for_the_first_audible_beat_and_stays_a_prior():
    x, beats = _song(start_beat=2)                         # two beats of silence, then the kick
    r = DE.start_of_music_prior(x, SR, beats)
    assert r["vote"] == 2 and r["position"] == 2 and r["profile"]["k"] <= DE.PRIOR_K_MAX
    # a prior cannot beat a confident vote: combine with a strong rival
    rival = {"P": [0.7, 0.1, 0.1, 0.1], "u": [1, 0, 0, 0], "k": 0.9, "bars": 8, "best": 0}
    out = DB.combine({"kick": rival, "start": r["profile"]}, 4, {"kick": 0.2, "start": 0.1})
    assert out["phase"] == 0


def test_no_kick_keeps_the_vote_at_half_strength_and_silence_votes_nothing():
    x, beats = _song(kicks=False)
    r = DE.start_of_music_prior(x, SR, beats)
    assert r["pickup"] is None and r["k"] == pytest.approx(DE.PRIOR_K_MAX / 2) and "unknown" in r["reason"]
    s = DE.start_of_music_prior(np.zeros(SR * 30), SR, np.arange(0, 48) * 0.5)
    assert s["vote"] is None and s["profile"]["k"] == 0.0
    assert DE.start_of_music_prior(x, SR, beats[:3])["reason"] == "too few beats"


def test_silent_lead_index_tiebreak_rule():
    assert DE.silent_lead_index([0.05, 0.2, 1.0, 0.9, 1, 1, 1, 1]) == 2        # beat 0 silent; beat 1 (0.2) too weak
    assert DE.silent_lead_index([0.05, 0.8, 1.0, 0.9, 1, 1, 1, 1]) == 1
    assert DE.silent_lead_index([0.5, 0.8, 1.0, 0.9, 1, 1, 1, 1]) == 0         # beat 0 audible: unchanged
    assert DE.silent_lead_index([0.0, 0.0]) == 0
