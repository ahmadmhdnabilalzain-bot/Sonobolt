"""Synthetic checks of ``djai.lean.genre``: drum patterns built from the table's own steps.

These establish that the template matcher reads the pattern it is built for and that the rule
table is well formed. They say nothing about accuracy on real songs (docs/PROGRESS.md). No torch,
no checkpoint: the tag path is exercised with a tag dict.
"""
import json

import numpy as np
import pytest

from djai.lean import genre

RATE = 22050
BARS = 16


def _hit(kind: str, rng) -> np.ndarray:
    """Short synthetic drum sounds: a 60 Hz kick, a mid-band snare and a high-passed-by-diff hat."""
    n = int((0.18 if kind == "low" else 0.09) * RATE)
    t = np.arange(n) / RATE
    if kind == "low":
        return np.sin(2 * np.pi * 60 * t) * np.exp(-t * 18)
    if kind == "mid":
        return np.sin(2 * np.pi * 700 * t) * np.exp(-t * 40) + 0.3 * rng.standard_normal(n) * np.exp(-t * 40)
    return 0.4 * np.diff(rng.standard_normal(n + 1)) * np.exp(-t * 90)


def drum_track(steps: dict[str, str], bpm: float = 100.0, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Render one bar of ``{"low": "x...", ...}`` BARS times; returns audio and downbeats."""
    rng = np.random.default_rng(seed)
    bar = 240.0 / bpm
    y = np.zeros(int((BARS + 1) * bar * RATE))
    level = {"x": 1.0, "o": 0.5, ".": 0.0}
    for b in range(BARS):
        for band, pattern in steps.items():
            for i, c in enumerate(pattern):
                if level[c]:
                    hit = _hit(band, rng) * level[c]
                    start = int((b + i / 16) * bar * RATE)
                    y[start:start + len(hit)] += hit
    return y / np.abs(y).max(), np.arange(BARS + 1) * bar


def _pattern_of(name: str, bpm: float) -> dict:
    row = genre.rules()["rhythms"][name]
    audio, downbeats = drum_track({b: row[b] for b in genre.BANDS_HZ}, bpm)
    return genre.match_rhythm(genre.rhythm_features(audio, RATE, downbeats))


@pytest.mark.parametrize("name,bpm", [("four_on_floor", 126.0), ("backbeat", 95.0), ("dembow", 95.0),
                                      ("maqsoum", 100.0), ("half_time_trap", 140.0), ("afro_tresillo", 105.0),
                                      ("amapiano_log", 112.0)])
def test_each_template_is_read_back_from_its_own_pattern(name, bpm):
    assert _pattern_of(name, bpm)["pattern"] == name


def test_pattern_survives_downbeats_off_by_one_beat():
    row = genre.rules()["rhythms"]["maqsoum"]
    audio, downbeats = drum_track({b: row[b] for b in genre.BANDS_HZ}, 100.0)
    shifted = downbeats[:-1] + 240.0 / 100.0 / 4
    got = genre.match_rhythm(genre.rhythm_features(audio, RATE, shifted))
    assert got["pattern"] == "maqsoum" and got["rotation"] != 0


def test_no_drums_reads_as_sparse():
    silence = np.zeros(RATE * 40)
    got = genre.match_rhythm(genre.rhythm_features(silence, RATE, np.arange(0, 38, 2.4)))
    assert got["pattern"] == "sparse"


def test_too_few_downbeats_is_sparse_not_a_crash():
    got = genre.classify(genre.rhythm_features(np.zeros(RATE), RATE, [0.0]))
    assert got["rhythm"]["pattern"] == "sparse" and got["tags_used"] is False


def test_one_wild_bar_does_not_move_the_tempo():
    row = genre.rules()["rhythms"]["four_on_floor"]
    audio, downbeats = drum_track({b: row[b] for b in genre.BANDS_HZ}, 120.0)
    bad = np.delete(downbeats, 5)         # a missed downbeat makes one double-length bar
    assert genre.rhythm_features(audio, RATE, bad)["bpm"] == pytest.approx(120.0, abs=0.1)


def _features(name: str, bpm: float) -> dict:
    row = genre.rules()["rhythms"][name]
    audio, downbeats = drum_track({b: row[b] for b in genre.BANDS_HZ}, bpm)
    return genre.rhythm_features(audio, RATE, downbeats)


@pytest.mark.parametrize("name,bpm,family", [("dembow", 95.0, "reggaeton"), ("maqsoum", 100.0, "arabic"),
                                             ("afro_tresillo", 105.0, "afrobeats"), ("amapiano_log", 112.0, "amapiano")])
def test_distinctive_rhythm_names_the_family_without_tags(name, bpm, family):
    assert genre.classify(_features(name, bpm))["family"] == family


def test_tags_separate_families_that_share_a_rhythm():
    four = _features("four_on_floor", 126.0)
    assert genre.classify(four, {"House music": 0.5})["family"] == "house"
    assert genre.classify(four, {"Techno": 0.5})["family"] == "techno"


def test_result_carries_dj_rules_and_no_claim_of_probability():
    got = genre.classify(_features("dembow", 95.0))
    assert got["rules"]["phrase_bars"] and got["rules"]["transition_bars"]
    assert "not a probability" in got["limits"] and got["tags_used"] is False


def test_rule_table_is_complete_and_cites_or_flags_every_family():
    table = genre.rules()
    want = {"house", "techno", "edm", "hip_hop", "trap", "rnb", "pop", "rock", "metal", "reggaeton",
            "afrobeats", "amapiano", "arabic", "latin", "ballad", "dnb", "dubstep"}
    assert set(table["families"]) == want
    fields = {"phrase_bars", "transition_bars", "style", "fx", "bass", "energy", "tempo_blend_pct", "sources", "judgement"}
    for fam in table["families"].values():
        assert fields <= set(fam["dj"])
        assert set(fam["dj"]["sources"]) <= set(table["sources"])
        cited = bool(fam["dj"]["sources"])
        assert cited or {"style", "bass", "energy"} <= set(fam["dj"]["judgement"])   # no source: all judgement
        assert set(fam["rhythm"]) <= set(table["rhythms"])
    for name, row in table["rhythms"].items():
        for band in genre.BANDS_HZ:
            assert name == "sparse" or len(row[band]) == genre.STEPS


def test_noise_claims_no_pattern():
    noise = np.random.default_rng(3).standard_normal(RATE * 40)
    got = genre.match_rhythm(genre.rhythm_features(noise, RATE, np.arange(0, 38, 2.4)))
    assert got["pattern"] == "unclear"


def test_bars_follow_the_grid_when_raw_beats_run_double_time():
    beats = np.arange(0, 60, 60 / 166.0)
    bars = genre.bar_starts(beats, [beats[2]], 83.0, 4)
    assert bars[0] == beats[2]
    assert np.median(np.diff(bars)) == pytest.approx(240.0 / 83.0, abs=0.01)


def test_three_four_has_no_bars_to_fold():
    assert len(genre.bar_starts(np.arange(0, 60, 0.5), [0.0], 120.0, 3)) == 0


def test_sung_language_breaks_a_tie_between_families_with_the_same_rhythm():
    features = _features("backbeat", 100.0)
    assert genre.classify({**features, "language": "ar"})["family"] == "arabic"


def test_a_weak_best_tag_counts_for_less_than_a_strong_one():
    table = genre.rules()
    weak = genre._relative_tags({"House music": 0.02}, table)["House music"]
    strong = genre._relative_tags({"House music": 0.4}, table)["House music"]
    assert weak == pytest.approx(0.2) and strong == pytest.approx(1.0)


def test_table_is_plain_data():
    json.dumps(genre.rules())
