"""Two customers must not get the same drums (DJAI-683): kit, groove, fills and percussion chosen by what the song gives and,
where that does not decide, by a number made from the song itself. Stand-in cards; nothing here says a set sounds good."""
from types import SimpleNamespace

import pytest

from djai.lean.producer import drum_sets as D
from djai.lean.producer import sound_registry as R
from djai.lean.producer import styles, yardstick

STYLES = tuple(styles.names())


def card(bpm=124.0, bars=120, key="G minor", chords=("Gm", "Cm", "Eb", "F"), swing_ms=0.0, top=None, density=None, cents=0):
    return D.Card(bpm, bars, key, cents, tuple(chords), swing_ms, top, density)


SIX = (card(), card(96, 101, "A minor", ("Am", "Dm", "E")), card(125, 150, "D minor", ("Dm", "Bb", "C")),
       card(87, 77, "E minor", ("Em", "C", "D")), card(110, 131, "C minor", ("Cm", "Ab", "Bb", "G")),
       card(128, 96, "F# minor", ("F#m", "D", "E")))


def the_set(got):
    return got["kit"], got["groove_seed"], got["busy"], got["different"], got["fill_seed"], got["sounds"]["perc"]


@pytest.mark.parametrize("style", STYLES)
def test_the_same_song_gets_the_same_drums_every_time(style):
    assert D.choose(style, card()) == D.choose(style, card())
    assert D.choose(style, card()) != D.choose(style, card(), seed=1)            # asked for another, it gives another


@pytest.mark.parametrize("style", STYLES)
def test_six_songs_get_at_least_four_different_sets(style):
    sets = [D.choose(style, c) for c in SIX]
    assert len({the_set(s) for s in sets}) >= 4, [the_set(s) for s in sets]
    assert len({s["kit"] for s in sets}) >= 2


@pytest.mark.parametrize("style", STYLES)
def test_every_style_offers_three_kits_of_sounds_that_are_there_and_strike_on_time(style):
    kits = D.kits(style)
    assert len(kits) >= 3 and len({tuple(sorted(k["sounds"].items())) for k in kits}) == len(kits)
    table = yardstick.table()["sounds"]
    for kit in kits:
        own = {"amapiano": {"shaker"}, "future_rave": {"layer"}}.get(style, set())
        assert set(kit["sounds"]) == {"clap", "hat", "openhat", "perc"} | own, kit["name"]
        for piece, name in kit["sounds"].items():
            assert name in R.sounds(), (kit["name"], name)
            assert abs(table[name]["onset_ms"]) <= 5, f"{name} strikes {table[name]['onset_ms']} ms off: it would flam"


@pytest.mark.parametrize("style", STYLES)
def test_only_hats_and_percussion_take_the_songs_swing_and_no_more_than_the_style_allows(style):
    most = styles.swing_most(style) if hasattr(styles, "swing_most") else D.swing_most(style)
    got = D.choose(style, card(swing_ms=60.0))
    assert 0 <= got["swing"] <= most
    assert D.choose(style, card(swing_ms=-10.0))["swing"] == 0                   # a drummer who pushes is not a swung one
    straight = D.choose(style, card(swing_ms=0.0))["swing"]
    assert straight == 0


def test_the_song_decides_where_it_can():
    for style in STYLES:
        dark, bright = D.choose(style, card(top=0.5)), D.choose(style, card(top=4.0))
        assert dark["kit"] == D.kits(style)[1]["name"], style                    # a dull song takes the crisp kit
        assert bright["kit"] == D.kits(style)[2]["name"], style                  # a bright one the warm one
        assert D.choose(style, card(density=4.0))["busy"] < D.choose(style, card(density=0.8))["busy"]
    assert D.choose("house", card(swing_ms=20.0))["swing"] > 0


def test_the_card_is_read_from_the_material():
    material = SimpleNamespace(bpm=124.0, bars=12, key="G minor", cents=1, chords=[[1, "Gm"], [3, "Cm"]],
                               beat_line={"swing": {"e": 10.0, "and": -30.0, "a": 30.0}})
    got = D.card(material)
    assert (got.bpm, got.bars, got.key, got.cents, got.chords) == (124.0, 12, "G minor", 1, ("Gm", "Cm"))
    assert got.swing_ms == pytest.approx(20.0) and got.top is None and got.density is None   # no audio to read here


def test_another_seed_can_change_every_part_of_a_set():
    seen = [D.choose("house", card(), seed) for seed in range(12)]
    for part in ("kit", "groove_seed", "fill_seed", "different"):
        assert len({s[part] for s in seen}) >= 3, part
    assert len({s["sounds"]["perc"] for s in seen}) >= 3


def test_the_top_of_a_mix_is_the_share_of_its_energy_over_4_khz():
    import numpy as np

    t = np.arange(44100 * 8) / 44100
    low, high = np.sin(2 * np.pi * 200 * t), 0.2 * np.sin(2 * np.pi * 8000 * t)
    stereo = lambda x: np.stack((x, x), axis=1)
    material = SimpleNamespace(bpm=120.0, bars=4, key="G minor", cents=0, chords=[], rate=44100, parts=["music", "drums"],
                               take=lambda part, a, b, bpm: stereo(low if part == "music" else high))
    assert D.card(material).top == pytest.approx(100 * 0.04 / 1.04, abs=0.3)


def test_a_styles_own_draft_can_pick_among_its_rows_by_the_same_songs_number():
    rows = ["one", "two", "three", "four"]
    assert D.pick(rows, card(), "hats") == D.pick(rows, card(), "hats")
    assert len({D.pick(rows, card(), "hats", seed) for seed in range(20)}) >= 3
    assert len({D.pick(rows, c, "hats") for c in SIX}) >= 2
    assert len({D.pick(rows, card(), what) for what in ("hats", "clap", "shaker", "perc", "fill", "kick", "open")}) >= 2


def test_future_rave_has_rows_of_its_own_straight_and_sparse_and_borrows_no_drummer():
    """From the measured figures and published descriptions: kick and backbeat, little on top, nothing swung."""
    from djai.lean.producer import groove_maker as G

    bars, fills = G.bars_of("future_rave"), G.bars_of("future_rave", fills=True)
    assert len(bars) >= 8 and len(fills) >= 5
    assert not any(bar in G.bars_of("club") for bar in bars)
    for bar in [*bars, *fills]:
        assert all(place == int(place) and 0 <= place < 16 for _, place, _ in bar["h"]), bar
        assert sum(code in "HD" for code, _, _ in bar["h"]) <= 10
    played = [t for seed in range(6) for t in G.groove("future_rave", 9, 17, seed=seed, busy=0.65)]
    assert played and {t["sound"] for t in played} <= {"kit.club_hat", "kit.club_openhat", "kit.club_perc"}
    assert len({str(G.groove("future_rave", 9, 17, seed=seed)) for seed in range(8)}) >= 3
    assert G.drum_fill("future_rave", 16, beats=2, seed=1)


@pytest.mark.parametrize("style", STYLES)
def test_a_clap_the_mix_cannot_hold_is_swapped_for_another_of_the_style(style):
    got = D.choose(style, card())
    again = D.choose(style, card(), without=[got["sounds"]["clap"]])
    assert again["sounds"]["clap"] != got["sounds"]["clap"]
    assert again["sounds"]["clap"] in {k["sounds"]["clap"] for k in D.kits(style)}
    assert {**again, "sounds": {**again["sounds"], "clap": got["sounds"]["clap"]}} == got          # nothing else changes
    with pytest.raises(ValueError):
        D.choose(style, card(), without=[k["sounds"]["clap"] for k in D.kits(style)])


def test_amapiano_has_its_shaker_in_every_set_and_a_soft_rim_to_fall_back_on():
    kits = D.kits("amapiano")
    assert len({k["sounds"]["shaker"] for k in kits}) >= 3
    assert {"snare.rim", "snare.soft"} <= {k["sounds"]["clap"] for k in kits}          # kit.amapiano_clap makes too many peaks
