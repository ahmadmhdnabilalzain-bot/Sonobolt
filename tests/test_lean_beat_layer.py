"""The intro beat layer on synthetic drums: pattern reading, exact length, hit placement, need and reinforcement."""

import dataclasses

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


def _song(kick=(0, 8), snare=(4, 12), bars=8, drum_gain=1.0, music=0.05, hat=(), bpm=BPM):
    bar = 4 * 60 * RATE / bpm
    rng = np.random.default_rng(1)
    frames = int(round(bars * bar))
    drums = np.zeros(frames)
    for i in range(bars):
        for kind, steps, amp in (("kick", kick, 0.6), ("snare", snare, 0.4), ("hat", hat, 0.2)):
            hit = _hit(kind, rng)
            for step in steps:
                a = int(round((i * 16 + step) * bar / 16))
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
    return Song(sum(stems.values()), stems, bpm, 0, bars)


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


def test_underlay_covers_bars_that_come_in_two_runs():
    """A verse bar apart from the intro's bars is a second run. The first run left the drum pattern the donor is
    picked from under another name, so the second one broke the whole layer and the intro became a made beat."""
    song = _late_drums()
    out = bl.underlay(song, [0, 1, 5, 6])
    runs = out["report"]["runs"]
    assert [(r["bars"], r["source"]) for r in runs] == [([0, 1], "own"), ([5, 6], "own")]
    for bar in (0, 5):
        assert np.abs(out["audio"][song.at(bar) : song.at(bar + 2)]).max() > 0.05
    assert np.abs(out["audio"][song.at(2) : song.at(4)]).max() == 0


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


@pytest.mark.parametrize("left, kick, kept", [(0.12, (), True), (0.01, (), False), (0.12, (0, 8), False)])
def test_own_hats_that_leave_a_copy_in_the_music_stay_whole(left, kick, kept):
    """Song 21: a busy hat pattern half in the drum stem, half in the music; taking the stem out left a ghost of it."""
    song = _late_drums()
    line = song.at(8)
    hats = _song(kick=kick, snare=(), hat=(1, 3, 6, 7, 9, 11, 14, 15), bars=8).stems["drums"][:line]
    drums = song.stems["drums"].copy()
    drums[:line] = 0.3 * hats
    song.stems["drums"] = drums
    other = next(k for k in song.stems if k not in ("drums", "bass", "vocals"))
    music = song.stems[other].copy()
    music[:line] += left * 0.3 * hats
    song.stems[other] = music
    song.mix = sum(song.stems.values())
    out = bl.underlay(song, list(range(8)))
    run = out["report"]["runs"][0]
    assert ("own_hats_kept" in run) is kept
    a, b = song.at(2), song.at(6)
    high = [bl._band(bl._mono(x[a:b]), RATE, 7000.0, None) for x in (song.mix, song.mix + out["audio"])]
    if kept:                                                # as loud as in the song, and our beat is under them
        assert np.std(high[1]) >= 0.95 * np.std(high[0])
        assert np.abs(out["audio"][a:b]).max() > 0.05


def test_an_effect_that_ignores_the_beat_is_taken_out_with_what_is_left_of_it_in_the_music():
    """Song 21: a camera shutter in the opening, most of it in the drum stem and a thin copy in the music."""
    song = _late_drums()
    line, rng = song.at(8), np.random.default_rng(5)
    clicks = np.zeros((line, 2), np.float32)
    sound = (rng.normal(0, 0.3, 3000) * np.exp(-np.arange(3000) / 900))[:, None].astype(np.float32)
    at = np.sort(rng.uniform(0, line - 4000, 48)).astype(int)
    for a in at:
        clicks[a : a + 3000] += sound
    drums = song.stems["drums"].copy()
    drums[:line] = clicks
    song.stems["drums"] = drums
    other = next(k for k in song.stems if k not in ("drums", "bass", "vocals"))
    pure = song.mix[:line] - _late_drums().stems["drums"][:line]
    music = song.stems[other].copy()
    music[:line] += 0.12 * clicks
    song.stems[other] = music
    song.mix = sum(song.stems.values())
    out = bl.underlay(song, list(range(8)))
    run = out["report"]["runs"][0]
    assert run["own_effect_removed"]["on_grid"] < bl.EFFECT_ON_GRID and "own_hats_kept" not in run
    left = bl._left_of_effect(song.mix[:line] - drums[:line], drums[:line], RATE)
    after = bl._band(bl._mono(song.mix[:line] - drums[:line] - left - pure), RATE, 7000.0, None)
    before = bl._band(bl._mono(0.12 * clicks), RATE, 7000.0, None)
    assert np.std(after) < 0.35 * np.std(before)
    np.testing.assert_allclose(out["audio"][line:], 0, atol=1e-6)


def test_bars_without_a_kick_are_thin_and_alternating_bars_are_no_break():
    song = _song(bars=16)
    low = bl._band(bl._mono(song.stems["drums"]), RATE, 35.0, 130.0)
    drums = song.stems["drums"].copy()
    drums[song.at(4) : song.at(5)] -= low[song.at(4) : song.at(5)][:, None].astype(np.float32)
    song.stems["drums"] = drums
    assert bl.drum_states(song)[3:6] == ["full", "thin", "full"]
    states = ["thin", "full", "none", "none", "full", "thin", "full", "full", "thin", "full", "full"]
    assert bl._breaks(states) == {8}


def test_drums_that_play_every_other_bar_get_one_beat_throughout():
    song = _late_drums()
    drums = song.stems["drums"].copy()
    for b in (2, 4):                                        # two lone bars of the song's drums inside the opening
        drums[song.at(b):song.at(b + 1)] = drums[song.at(12):song.at(13)]
    song.stems["drums"] = drums
    song.mix = sum(song.stems.values())
    assert bl.drum_states(song)[:6] == ["none", "none", "full", "none", "full", "none"]
    report = bl.underlay(song, list(range(8)), phase_bar=0)["report"]
    assert report["covered"] == list(range(8)) and len(report["runs"]) == 1
    assert report["replaced_lone_full_bars"] == [2, 4]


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


@pytest.mark.parametrize("bpm, kick, snare, hat", [
    (75.0, (0, 6, 10), (8,), range(16)),
    (75.0, (0, 8), (4, 12), range(0, 16, 2)),
])
def test_hats_are_not_snares_when_the_snare_plays_seldom(bpm, kick, snare, hat):
    song = _song(kick=kick, snare=snare, hat=hat, bpm=bpm)
    steps = bl.song_pattern(song)["steps"]
    assert sorted(steps["kick"]) == list(kick)
    assert sorted(steps["snare"]) == list(snare)
    assert bl.needs(_groove(song, 8), song)["hits_per_bar"] <= len(kick) + len(snare) + 0.5


def test_a_clap_on_top_of_a_four_on_the_floor_kick_is_kept():
    steps = bl.song_pattern(_song(kick=(0, 4, 8, 12), snare=(4, 12)))["steps"]
    assert sorted(steps["kick"]) == [0, 4, 8, 12]
    assert sorted(steps["snare"]) == [4, 12]


def test_kick_clicks_are_not_snares():
    m = np.zeros((8, 3, 16))
    m[:, 0, [0, 4, 8, 12]] = 1.0
    m[:, 1, [0, 4, 8, 12]] = 0.7  # every kick clicks into the snare band
    assert not bl._no_click(m)[:, 1].any()
    m[:, 1, [4, 12]] = 1.0  # and a clap stands out of two of them
    assert np.flatnonzero(bl._no_click(m)[0, 1]).tolist() == [4, 12]


def _tail_step(x, onset, rate):
    """The jump from the last frame of a placed sample to the silence after it."""
    out = np.zeros((len(x) + rate, 2), np.float32)
    bl._place(out, x, onset, onset, 1.0, rate)
    return np.abs(out[len(x) - 1]).max() / np.abs(x).max()


def test_a_sample_that_is_cut_off_ends_in_a_fade(library):
    for entry in library.entries_for("kick"):
        x, onset = bl._sample(library, entry, RATE)
        assert _tail_step(x, onset, RATE) < 1e-3, entry.name


def test_darbuka_part_never_plays_a_tuned_drum(tmp_path):
    sounds.synthesize(tmp_path, categories=("clap", "perc_other"))
    lib = sounds.SoundLibrary(tmp_path)
    names = {bl._pick(lib, "snare", "tek", 0.6, 55.0, seed)[0].category for seed in range(40)}
    assert names == {"clap"}


def test_the_clap_stand_in_obeys_the_licence_rule(tmp_path):
    sounds.synthesize(tmp_path, categories=("clap",))
    lib = sounds.SoundLibrary(tmp_path)
    claps = lib.entries_for("clap")
    for entry in claps[1:]:
        entry.license = "CC-BY-4.0"
    assert {bl._pick(lib, "snare", "snare", 0.6, 55.0, seed)[0].path for seed in range(40)} == {claps[0].path}


def test_a_missing_sound_library_is_reported(library, tmp_path, monkeypatch):
    monkeypatch.setattr(bl, "_library", lambda root: library)
    song = _song(drum_gain=0.0)
    monkeypatch.delenv("DJAI_SOUND_LIB", raising=False)
    assert not any("sound library" in w for w in bl.make_beat(song, 2, family="house")["report"]["warnings"])
    monkeypatch.setenv("DJAI_SOUND_LIB", str(tmp_path / "gone"))
    warnings = bl.make_beat(song, 2, family="house")["report"]["warnings"]
    assert any("sound library" in w for w in warnings)
    assert not any(str(tmp_path) in w for w in warnings), "a private path"


def test_every_hit_is_on_the_exact_grid_at_another_rate_and_tempo(library):
    """97 BPM at 48 kHz: neither the bar nor the 16th is a whole number of frames, so rounding the period would drift."""
    rate, bpm, bars = 48000, 97.0, 16
    silent = np.zeros((int(round(bars * 240 * rate / bpm)), 2), np.float32)
    tone = 0.1 * np.sin(2 * np.pi * 440 * np.arange(len(silent)) / rate)[:, None].astype(np.float32)
    song = Song(silent + tone, {k: silent for k in ("drums", "bass", "vocals", "other")}, bpm, 0, bars, rate)
    out = bl.make_beat(song, bars, family="trap", library=library, seed=2)
    assert len(out["audio"]) == int(round(bars * 240 * rate / bpm))
    under = 10 * np.log10(np.mean(out["audio"] ** 2) / np.mean(song.mix ** 2))
    assert -1.5 < under < 0.6, "the drum-only reference intros measure -1.0 to +0.6 dB"
    pad = rate // 10
    for role, steps in (("kick", (0, 6, 10)), ("snare", (8,))):
        x = np.abs(np.pad(out["layers"][role].max(axis=1), (pad, 0)))
        for bar in range(bars):
            for step in steps:
                want = pad + (bar * 16 + step) * 15 * rate / bpm
                near = x[int(want) - rate // 200 : int(want) + rate // 50]
                rise = int(np.argmax(near >= 0.3 * near.max())) - rate // 200
                assert abs(rise) / rate < 0.002, (role, bar, step)


def test_a_loud_song_does_not_push_the_beat_over_the_ceiling(library):
    song = _song(drum_gain=0.0, music=0.6)
    audio = bl.make_beat(song, 2, family="house", library=library)["audio"]
    assert 0.8 < np.abs(audio).max() <= 10 ** (-1.0 / 20) + 1e-4


def test_swing_and_the_pickup_kick_are_heard_at_their_places(library):
    song = _song(drum_gain=0.0)
    out = bl.make_beat(song, 4, family="hip_hop", library=library)  # boombap: kick on 0, 7, 10, swing 0.18
    env = bl._envelope(np.pad(out["layers"]["kick"][:, 0], (2000, 0)), RATE, 0.001)
    for bar, step in ((1, 7.18), (3, 14.0)):
        want = int(round((bar + step / 16) * song.bar))
        assert abs(bl.attack(env, 2000 + want, RATE) - 2000 - want) / RATE < 0.003, step


@pytest.mark.parametrize("early", [0, 300])
def test_the_added_layer_itself_sounds_on_every_drum_attack(library, early):
    """Drums and layer timed by one rule, beat 1 of the file included (what leads into it is the end of the loop)."""
    song = _song(snare=(), drum_gain=0.4, music=0.15, bars=9)
    song.stems["drums"] = np.roll(song.stems["drums"], -early, axis=0)  # an early drummer: 6.8 ms before the grid
    layers = {k: song.stems[k][song.at(1) :].copy() for k in ("drums", "bass", "other")}
    groove = Groove(sum(layers.values()), 8, 1, "stems", 1, 8, layers, {})
    out = bl.reinforce(groove, song, library=library, force=True)
    layer, drums = (bl._attack_env(np.pad(x[:, 0], (4000, 0)), RATE, "kick")
                    for x in (out.layers["beat"], groove.layers["drums"]))
    for k in range(1, 16):
        want = 4000 + int(round(k * song.bar / 2)) - early
        off = bl.attack(layer, want, RATE, 0.075) - bl.attack(drums, want, RATE, 0.075)
        assert abs(off) / RATE < 0.001, k
    times = np.array(out.report["beat_layer"]["parts"]["kick"]["hits_s"])[:16]
    steady = np.arange(16) * song.bar / 2 / RATE
    assert np.ptp(times - steady) < 0.002, "beat 1 is placed like the others"
    low = [bl._band(x[:, 0], RATE, *bl.BANDS["kick"]) for x in (groove.layers["drums"], out.audio - groove.audio)]
    hits = [int(round((k * song.bar / 2))) for k in range(1, 16)]
    level = [bl._db(np.concatenate([x[a : a + 3528] for a in hits])) for x in (low[0], low[0] + low[1])]
    assert 0.5 < level[1] - level[0] < 2.3, "the kick rises to 3 dB under the music, from 4.7 dB under"


def _quiet_song(bars=8, stroke_s=None, stroke_gain=0.02, stop=()):
    """No drums at all: a held chord, a low pluck ``stroke_s`` after beats 1 and 3, and the beats in ``stop`` silent."""
    song = _song(kick=(), snare=(), bars=bars, music=0.05)
    mix = song.mix.copy()
    beat = int(round(song.bar / 4))
    u = np.arange(int(0.12 * song.rate)) / song.rate
    pluck = (stroke_gain * np.sin(2 * np.pi * 60 * u) * np.exp(-u / 0.04))[:, None].astype(np.float32)
    if stroke_s is not None:
        for k in range(0, bars * 4, 2):
            a = song.beat0 + k * beat + int(stroke_s * song.rate)
            mix[a : a + len(pluck)] += pluck[: max(len(mix) - a, 0)]
    for k in stop:
        mix[song.beat0 + k * beat : song.beat0 + (k + 1) * beat] *= 0.001
    return dataclasses.replace(song, mix=mix, stems={**song.stems, "drums": np.zeros_like(mix)})


def _made(song, library):
    return bl.underlay(song, list(range(song.bars)), library=library)


@pytest.mark.parametrize("stroke_s,gain", [(0.025, 0.4), (0.0, 0.4)])
def test_a_made_kick_does_not_land_beside_the_songs_own_low_stroke(library, stroke_s, gain):
    song = _quiet_song(stroke_s=stroke_s, stroke_gain=gain)
    laid = _made(song, library)
    info = laid["report"]["runs"][0]
    assert info["source"] == "made" and info["kicks_left_out"] >= song.bars
    heard = bl._band(bl._mono(song.mix + laid["audio"]), song.rate, *bl.SONG_STROKE_HZ)
    beat = song.bar / 4
    for k in range(4, 24, 2):                                # one low stroke on beats 1 and 3: the song's own
        at = int(song.beat0 + k * beat)
        got = bl._low_stroke(heard, at, song.rate)
        own = bl._low_stroke(bl._band(bl._mono(song.mix), song.rate, *bl.SONG_STROKE_HZ), at, song.rate)
        assert got and own and abs(got[0] - own[0]) <= 0.010 * song.rate


def test_a_faint_low_note_keeps_the_made_kick_and_a_song_with_none_is_bit_for_bit(library):
    faint, none = _quiet_song(stroke_s=0.025, stroke_gain=0.002), _quiet_song()
    for song in (faint, none):
        laid = _made(song, library)
        assert laid["report"]["runs"][0]["kicks_left_out"] == 0 == laid["report"]["runs"][0]["kicks_moved"]
        assert np.array_equal(laid["audio"], laid["plain"])


def test_the_report_says_where_the_made_kicks_lie(library):
    """The sheet's check must tell a kick of ours from a second hit of the song's: every kick laid, none that was left out, the pickup among them."""
    whole, thinned = _quiet_song(), _quiet_song(stroke_s=0.025, stroke_gain=0.4)
    laid = _made(whole, library)
    at = laid["report"]["runs"][0]["kicks_at_s"]
    assert at == sorted(at) and len(at) >= 2 * whole.bars
    for second in at:
        a = int(round(second * whole.rate))
        assert np.abs(laid["audio"][a : a + int(0.03 * whole.rate)]).max() > 1e-3, second
    beat = whole.bar / 4 / whole.rate
    assert any(abs(second - whole.beat0 / whole.rate - (3 * 4 + 3.5) * beat) < 0.002 for second in at), "the pickup on the and of 4 of the fourth bar"
    fewer = _made(thinned, library)["report"]["runs"][0]
    assert len(fewer["kicks_at_s"]) + fewer["kicks_left_out"] == len(at) and fewer["kicks_left_out"] >= thinned.bars


def test_nothing_is_laid_where_the_song_stops_and_the_beat_comes_back(library):
    song = _quiet_song(stop=(17, 18, 19))
    laid = _made(song, library)
    beat = int(round(song.bar / 4))
    a = lambda k: song.beat0 + k * beat
    inside = slice(a(17) + 200, a(20) - 200)
    assert np.abs(laid["audio"][inside]).max() == 0 and np.abs(laid["plain"][inside]).max() > 0.01
    assert np.array_equal(laid["audio"][a(4) : a(17) - 200], laid["plain"][a(4) : a(17) - 200])
    assert np.array_equal(laid["audio"][a(22) :], laid["plain"][a(22) :])      # from the next kick after the return on
    assert np.abs(laid["audio"][a(22) : a(24)]).max() > 0.01
    soft = song.mix.copy()                                    # quiet but sounding: an instrument alone keeps its beat
    soft[a(8) : a(12)] *= 0.4
    under = _made(dataclasses.replace(song, mix=np.where(np.arange(len(soft))[:, None] < a(16), soft, song.mix).astype(np.float32)), library)
    assert np.abs(under["audio"][a(9) : a(11)]).max() > 0.01


def test_where_a_made_kick_is_left_out_the_songs_own_drum_stroke_stays(library):
    song = _quiet_song(stroke_s=0.025, stroke_gain=0.4)
    beat = int(round(song.bar / 4))
    drums = np.zeros_like(song.mix)
    for k in range(32):                                       # the song's own soft tick on every beat
        a = song.beat0 + k * beat
        drums[a : a + 200] = 0.01
    song = dataclasses.replace(song, mix=song.mix + drums, stems={**song.stems, "drums": drums})
    laid = _made(song, library)
    assert laid["report"]["runs"][0]["source"] == "made" and laid["report"]["runs"][0]["kicks_left_out"] >= 8
    back = laid["audio"] - laid["plain"]                      # what differs: our kicks gone, the song's ticks given back
    tick = back[song.beat0 + 9 * beat + 20 : song.beat0 + 9 * beat + 180]      # a beat after a left-out kick has died
    assert np.allclose(tick, 0.01, atol=0.002)


def _rolled(strokes: int, gain: float = 0.5):
    """A song with no drums but a loud stretch in beat 2 of bar 5 with ``strokes`` hits in it."""
    song = _quiet_song()
    beat = int(round(song.bar / 4))
    drums = np.zeros_like(song.mix)
    u = np.arange(int(0.05 * song.rate)) / song.rate
    hit = (gain * np.sin(2 * np.pi * 80 * u) * np.exp(-u / 0.01))[:, None].astype(np.float32)
    at = song.beat0 + 17 * beat
    for k in range(strokes):
        a = at + k * beat // strokes
        drums[a : a + len(hit)] += hit
    return dataclasses.replace(song, mix=song.mix + drums, stems={**song.stems, "drums": drums}), (at, at + beat)


def test_a_roll_of_the_songs_own_drums_stays_and_a_lone_stroke_does_not(library, monkeypatch):
    song, (a, b) = _rolled(4)
    assert "own_fills_s" not in _made(song, library)["report"]["runs"][0]                  # off by default
    monkeypatch.setenv("DJAI_OWN_FILLS", "1")
    laid = _made(song, library)
    assert laid["report"]["runs"][0]["own_fills_s"] and np.abs(laid["audio"][a + 100 : b - 100]).max() == 0
    assert np.abs(laid["plain"][a + 100 : b - 100]).max() == 0                    # in the intro too
    song, _ = _rolled(1)
    assert "own_fills_s" not in _made(song, library)["report"]["runs"][0]


def test_an_intro_keeps_its_beat_through_the_songs_own_stop():
    song = _quiet_song(stop=(5,))
    beat = int(round(song.bar / 4))
    base = np.zeros((8 * beat, 2), np.float32)
    base[:] = 0.05
    base[5 * beat : 6 * beat] = 0.0005                        # the hole: the song's own stop, its voice taken out
    song = dataclasses.replace(song, mix=np.roll(song.mix, 0, axis=0))
    layer = np.zeros_like(base)
    for k in range(8):
        if k != 5:
            layer[k * beat : k * beat + 2000] = 0.1
    assert bl.carry_through_stops(layer, base, song, [0, 1]) == 1
    assert np.abs(layer[5 * beat : 6 * beat]).max() > 0.05
    again = np.zeros_like(base)
    assert bl.carry_through_stops(again, base, song, [0, 1]) == 0 and not again.any()      # no beat to carry: nothing


def test_a_carried_beat_joins_a_ringing_beat_without_a_cut_and_keeps_its_stroke():
    """Store song 145: the beat carried through a stop ended in silence right before a ringing next beat: a click."""
    song = _quiet_song(stop=(5,))
    beat = int(round(song.bar / 4))
    tone = (0.1 * np.sin(2 * np.pi * 113.0 * np.arange(8 * beat) / song.rate))[:, None].astype(np.float32).repeat(2, axis=1)
    layer = tone.copy()
    dip = np.interp(np.arange(beat), [0, 1500, beat - 1500, beat - 1], [1.0, 0.02, 0.02, 1.0]).astype(np.float32)
    layer[5 * beat : 6 * beat] *= dip[:, None]                             # a hole, ringing through both its edges
    u = np.arange(900) / song.rate
    stroke = (0.3 * np.sin(2 * np.pi * 80 * u) * np.exp(-u / 0.01))[:, None].astype(np.float32)
    for k in (0, 1, 2, 3, 4, 6, 7):                                        # every beat's own stroke, from rest
        layer[k * beat : k * beat + 900] += stroke
    was = layer.copy()
    assert bl.carry_through_stops(layer, np.zeros_like(layer), song, [0, 1]) == 1
    for edge in (5 * beat, 6 * beat):
        near = layer[edge - 600 : edge + 100, 0]
        assert np.abs(np.diff(near)).max() < 0.01                          # a tone's own steps are 0.0016
    carried = layer[5 * beat : 5 * beat + 900]
    assert carried.max() > 0.15 and np.allclose(layer[6 * beat :], was[6 * beat :])    # the carried stroke is there; the next beat is untouched


@pytest.mark.parametrize("source", ["made", "own"])
def test_after_the_entry_nothing_of_ours_plays_where_the_song_has_its_own_drums(source, library):
    """Bars 2 and 3 after the entry at bar 2 have the song's own kick; bars 4 and 5 have none."""
    song = _late_drums() if source == "own" else _quiet_song()
    beat = song.bar / 4
    u = np.arange(int(0.12 * song.rate)) / song.rate
    kick = (0.2 * np.sin(2 * np.pi * 60 * u) * np.exp(-u / 0.04))[:, None].astype(np.float32)
    drums = song.stems["drums"].copy()
    for k in range(8, 16):                                      # beats of bars 2 and 3
        x = int(song.beat0 + k * beat)
        drums[x : x + len(kick)] += kick
    here = dataclasses.replace(song, mix=song.mix - song.stems["drums"] + drums, stems={**song.stems, "drums": drums})
    assert bl.drums_there(here, 2) and bl.drums_there(here, 3) and not bl.drums_there(here, 4)
    laid = bl.underlay(here, list(range(8)) if source == "own" else list(range(6)), phase_bar=2, library=library)
    run = laid["report"]["runs"][0]
    assert run["source"] == source and run["own_drums_bars"][:2] == [2, 3]
    edge = int(0.01 * song.rate)
    assert not laid["audio"][here.at(2) + edge : here.at(4) - edge].any()          # the song as it is
    assert np.abs(laid["audio"][here.at(4) + edge : here.at(5)]).max() > 0.01      # no drums there: the beat goes on
    assert np.abs(laid["plain"][here.at(2) : here.at(4)]).max() > 0.01             # the intro is rendered as before


def test_ours_does_not_flicker_where_the_songs_drums_come_and_go(monkeypatch):
    there = {2, 3, 6, 12}
    monkeypatch.setattr(bl, "drums_there", lambda song, bar: bar in there)
    assert bl.stays_out(None, list(range(2, 16)), borrowed=False) == [2, 3, 4, 5, 6, 12]
    assert bl.stays_out(None, list(range(8, 12)), borrowed=False) == []


def test_the_dj_can_have_our_beat_softer_after_the_entry_and_nothing_else_changes(library):
    song = _late_drums()
    laid = [bl.underlay(dataclasses.replace(song, report={**song.report, **more}), list(range(8)), phase_bar=2, library=library) for more in ({}, {"after_beat_db": -6.0})]
    loud, soft = (x["audio"] for x in laid)
    line, ramp = song.at(2), int(0.006 * song.rate)
    assert np.array_equal(loud[:line], soft[:line]) and np.allclose(soft[line + ramp : song.at(7)], loud[line + ramp : song.at(7)] * 10 ** (-6 / 20), atol=1e-5)
    assert np.abs(loud[line:]).max() > 0.01 and laid[1]["report"]["runs"][0]["after_entry_db"] == -6.0 and "after_entry_db" not in laid[0]["report"]["runs"][0]
