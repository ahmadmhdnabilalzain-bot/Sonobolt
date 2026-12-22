"""The intro beat layer on synthetic drums: pattern reading, exact length, hit placement, need and reinforcement."""

import numpy as np
import pytest

from djai.lean import beat_layer as bl
from djai.lean import sounds
from djai.lean.groove_types import Groove, Song

RATE = 44100
BPM = 100.0
BAR = 4 * 60 * RATE / BPM


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    out = tmp_path_factory.mktemp("synth")
    sounds.synthesize(
        out, categories=("kick", "clap", "snare", "hat_closed", "hat_open")
    )
    return sounds.SoundLibrary(out)


def _hit(kind, rng):
    n = int(0.15 * RATE)
    t = np.arange(n) / RATE
    if kind == "kick":
        return np.sin(
            2 * np.pi * np.cumsum(55 + 60 * np.exp(-t / 0.02)) / RATE
        ) * np.exp(-t / 0.05)
    y = (
        bl._band(rng.standard_normal(n), RATE, 1500, 4500 if kind == "snare" else None)
        if kind == "snare"
        else bl._band(rng.standard_normal(n), RATE, 8000, None)
    )
    return y * np.exp(-t / (0.03 if kind == "snare" else 0.01))


def _song(kick=(0, 8), snare=(4, 12), bars=8, drum_gain=1.0, music=0.05):
    rng = np.random.default_rng(1)
    frames = int(round(bars * BAR))
    drums = np.zeros(frames)
    for i in range(bars):
        for kind, steps, amp in (("kick", kick, 0.6), ("snare", snare, 0.4)):
            hit = _hit(kind, rng)
            for step in steps:
                a = int(round((i * 16 + step) * BAR / 16))
                n = min(len(hit), frames - a)
                drums[a : a + n] += amp * hit[:n]
    t = np.arange(frames) / RATE
    bass = music * np.sin(2 * np.pi * 55 * t)
    other = music * np.sin(2 * np.pi * 440 * t)
    st = lambda x: np.repeat(x[:, None], 2, axis=1).astype(np.float32)
    stems = {
        "drums": st(drums * drum_gain),
        "bass": st(bass),
        "other": st(other),
        "vocals": st(np.zeros(frames)),
    }
    return Song(sum(stems.values()), stems, BPM, 0, bars)


def _groove(song, n_bars=4):
    frames = int(round(n_bars * song.bar))
    layers = {k: song.stems[k][:frames].copy() for k in ("drums", "bass", "other")}
    return Groove(sum(layers.values()), n_bars, 0, "stems", 0, n_bars, layers, {})


def test_pattern_is_read_from_the_drum_stem():
    p = bl.song_pattern(_song())
    assert p["usable"], p["reason"]
    assert sorted(p["steps"]["kick"]) == [0, 8]
    assert sorted(p["steps"]["snare"]) == [4, 12]
    assert p["swing"] == 0


def test_silent_drums_fall_back_to_a_genre(library):
    out = bl.make_beat(_song(drum_gain=0.0), 4, family="arabic", library=library)
    assert out["report"]["pattern"] == "genre:maqsum"
    assert out["report"]["steps"]["kick"] == [0, 8]


def test_beat_has_exact_length_beat_one_at_zero_and_no_drift(library):
    song = _song()
    out = bl.make_beat(song, 8, library=library, seed=3)
    audio = out["audio"]
    assert audio.shape == (int(round(8 * song.bar)), 2)
    assert np.allclose(sum(out["layers"].values()), audio, atol=1e-5)
    assert np.abs(audio).max() <= bl.CEILING + 1e-4
    kick = out["layers"]["kick"][:, 0]
    assert np.array_equal(kick, out["layers"]["kick"][:, 1])
    env = bl._envelope(np.pad(kick, (2000, 0)), RATE, 0.001)
    for bar in range(8):
        found = bl.attack(env, 2000 + int(round(bar * song.bar)), RATE) - 2000
        assert abs(found - bar * song.bar) / RATE < 0.003


def test_needs_tells_strong_weak_and_missing_drums_apart():
    assert bl.needs(_groove(_song()), _song())["action"] == "none"
    weak = _song(drum_gain=0.4, music=0.15)
    assert bl.needs(_groove(weak), weak)["action"] == "reinforce"
    none = _song(drum_gain=0.0)
    assert bl.needs(_groove(none), none)["action"] == "beat"


def test_reinforce_follows_the_real_attacks_without_flam(library):
    song = _song(drum_gain=0.4, music=0.15)
    late = int(
        0.012 * RATE
    )  # the drums play late against the arithmetic grid: the layer must follow them
    song.stems["drums"] = np.roll(song.stems["drums"], late, axis=0)
    groove = _groove(song)
    out = bl.reinforce(groove, song, library=library)
    report = out.report["beat_layer"]
    assert report["added"], report["reason"]
    assert out.source == "stems+beat" and out.audio.shape == groove.audio.shape
    assert np.allclose(sum(out.layers.values()), out.audio, atol=1e-5)
    assert report["rise_db"] <= bl.MAX_RISE_DB + 0.1
    hits = np.array(report["parts"]["kick"]["hits_s"])
    want = np.arange(len(hits)) * song.bar / 2 / RATE + late / RATE
    assert len(hits) == 8
    assert np.abs(hits - want).max() < bl.MAX_FLAM_S


def test_strong_groove_is_returned_unchanged(library):
    song = _song()
    groove = _groove(song)
    out = bl.reinforce(groove, song, library=library)
    assert out.audio is groove.audio
    assert out.report["beat_layer"]["added"] is False
    assert out.report["beat_layer"]["reason"]


def test_no_family_and_no_pattern_gives_a_neutral_pulse_and_says_so(library):
    out = bl.make_beat(_song(drum_gain=0.0), 4, library=library)
    report = out["report"]
    assert report["pattern"] == "genre:neutral" and report["family_evidence"] == "none"
    assert set(out["layers"]) == {"kick", "hat"}, "no backbeat"
    assert report["warnings"]


@pytest.mark.parametrize("told", [{"language": "ar"}, {"lyrics": {"language": "ar"}}, {"title": "\u064a\u0627"},
                                  {"genre": "Khaleeji"}, {"family": "arabic"}])
def test_arabic_evidence_in_the_song_report_is_used(told):
    song = _song(drum_gain=0.0)
    song.report.update(told)
    assert bl.genre_for(bl.family_evidence(song)[0]) == "maqsum"


def test_genre_choice_never_guesses_from_nothing():
    assert bl.genre_for(None) == "neutral"
    assert bl.genre_for("unheard of") == "neutral"
    assert bl.genre_for("reggaeton") == "dembow"
    assert bl.family_evidence(_song(), "arabic") == ("arabic", "caller")


def test_hits_that_disagree_with_the_drum_stem_add_nothing(library):
    song = _song(drum_gain=0.4, music=0.15)
    groove = _groove(song)
    groove.layers["drums"] = np.roll(groove.layers["drums"], int(0.02 * RATE), axis=0)
    out = bl.reinforce(groove, song, library=library, force=True)
    report = out.report["beat_layer"]
    assert out.audio is groove.audio and report["added"] is False
    assert "kicks can be placed" in report["reason"]
    assert report["parts"]["kick"]["dropped"]


def _late_drums(silent=8, bars=24):
    """A song whose drums enter at bar ``silent``."""
    song = _song(bars=bars, music=0.1)
    quiet = song.at(silent)
    drums = song.stems["drums"].copy()
    drums[:quiet] = 0
    song.stems["drums"] = drums
    song.mix = sum(song.stems.values())
    return song


def test_underlay_borrows_the_songs_drums_and_stops_on_the_entry_line():
    song = _late_drums()
    assert bl.drum_states(song)[:9] == ["none"] * 8 + ["full"]
    out = bl.underlay(song, list(range(10)))
    report = out["report"]
    assert out["audio"].shape == song.mix.shape
    assert report["covered"] == list(range(8)) and report["skipped"]["has full drums"] == [8, 9]
    run = report["runs"][0]
    assert run["source"] == "own" and run["drum_entry_bar"] == 8
    assert np.abs(out["audio"][song.at(8) :]).max() == 0
    assert run["under_full_drums_db"] == pytest.approx(bl.UNDER_DONOR_DB, abs=0.5) and run["lift_at_entry_db"] > 0
    mono = bl._mono(out["audio"])
    env = bl._envelope(np.pad(mono, (2000, 0)), RATE, 0.001)
    for bar in (1, 4, 7):
        found = bl.attack(env, 2000 + song.at(bar), RATE) - 2000
        assert abs(found - song.at(bar)) / RATE < 0.008


def test_underlay_replaces_the_songs_sparse_drums_so_no_hit_is_doubled():
    song = _late_drums()
    drums = song.stems["drums"].copy()
    drums[: song.at(8)] = 0.3 * _song(kick=(6,), snare=(), bars=8).stems["drums"][: song.at(8)]
    song.stems["drums"] = drums
    song.mix = sum(song.stems.values())
    out = bl.underlay(song, list(range(8)))
    heard = song.stems["drums"] + out["audio"]                      # the drums after the layer is added
    for bar in range(1, 7):
        a = song.at(bar + 6 / 16)
        assert np.abs(heard[a + 200 : a + 2000]).max() < 0.2 * np.abs(drums[a + 200 : a + 2000]).max()
    np.testing.assert_allclose(out["audio"][song.at(8) :], 0, atol=1e-6)


def test_bars_without_a_kick_are_thin_and_alternating_bars_are_no_break():
    song = _song(bars=16)
    low = bl._band(bl._mono(song.stems["drums"]), RATE, 35.0, 130.0)
    drums = song.stems["drums"].copy()
    drums[song.at(4) : song.at(5)] -= low[song.at(4) : song.at(5)][:, None].astype(np.float32)
    song.stems["drums"] = drums
    assert bl.drum_states(song)[3:6] == ["full", "thin", "full"]
    states = ["thin", "full", "none", "none", "full", "thin", "full", "full", "thin", "full", "full"]
    assert bl._breaks(states) == {8}


def test_underlay_leaves_short_breaks_and_makes_a_beat_without_drums(library):
    song = _song(bars=16)
    drums = song.stems["drums"].copy()
    drums[song.at(6) : song.at(8)] = 0
    song.stems["drums"] = drums
    broke = bl.underlay(song, [6, 7], library=library)
    assert broke["report"]["skipped"]["the song's own break"] == [6, 7] and not np.any(broke["audio"])
    none = _song(drum_gain=0.0, bars=8)
    made = bl.underlay(none, [0, 1, 2, 3], library=library)
    run = made["report"]["runs"][0]
    assert run["source"] == "made" and np.any(made["audio"][: none.at(4)])
    assert np.abs(made["audio"][none.at(4) :]).max() == 0
