"""Which rhythm goes on a song, where, and how it leaves room for the clap and the hats (DJAI-696, DJAI-711)."""
from __future__ import annotations

import copy
import dataclasses

import numpy as np
import pytest

from djai.lean.producer import rhythm_choice as rc
from djai.lean.producer import score, sound_registry

RATE, BPM, BARS = 44100, 120.0, 8


def drums(low: list[float], high: list[float] = ()) -> np.ndarray:
    """A made drum part: low thumps and noise ticks at these places (beats from the start of every bar)."""
    bar = int(4 * 60 / BPM * RATE)
    x = np.zeros((BARS * bar, 2), np.float32)
    t = np.arange(int(0.08 * RATE)) / RATE
    thump = (np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.02)).astype(np.float32)
    tick = (np.random.default_rng(1).uniform(-1, 1, len(t)) * np.exp(-t / 0.008)).astype(np.float32)
    tick -= np.convolve(tick, np.ones(40) / 40, "same").astype(np.float32)          # nothing low in the tick
    for b in range(BARS):
        for places, one in ((low, thump), (high, tick)):
            for beat in places:
                at = b * bar + int(beat * 60 / BPM * RATE)
                x[at:at + len(one)] += one[:len(x) - at, None]
    return x


MAQSUM = drums([0, 2], [0.5, 1.5, 3])             # dum on 1 and 3, tek on the places of maqsum
SAIDI = drums([0, 1.5, 2], [0.5, 3])
WESTERN = drums([0, 1, 2, 3], [1, 3])              # four on the floor, clap on two and four
THREES = drums([0, 2], [i / 3 for i in range(12)])


def test_the_beat_is_read_from_the_drums():
    western, threes = rc.read_beat(WESTERN, RATE, BPM), rc.read_beat(THREES, RATE, BPM)
    assert western.bars == western.of == BARS and western.triplet < 0.2 < 0.6 < threes.triplet
    assert set(np.argsort(western.low)[-4:]) == {0, 12, 24, 36}         # 48 places a bar
    assert rc.read_beat(np.zeros((RATE * 4, 2), np.float32), RATE, BPM).bars == 0


def test_the_origin_is_read_from_the_script_and_the_maqam():
    assert rc.origin_of(["حبيبي", "يا"]) == "arabic"
    assert rc.origin_of(["दिल"]) == "desi"
    assert rc.origin_of(["ہے", "دل", "میں"]) == "desi"                    # Urdu letters
    assert rc.origin_of(["love", "you"]) == ""
    assert rc.origin_of([], maqam="rast") == "arabic"


@pytest.mark.parametrize("beat, name", [(MAQSUM, "maqsum"), (SAIDI, "saidi")])
def test_it_tells_rhythms_apart_and_says_the_fit(beat, name):
    found = rc.propose(rc.read_beat(beat, RATE, BPM), BPM)
    assert found[0]["name"] == name and found[0]["fit"] >= rc.MIN_FIT and "fit" in found[0]["reason"]
    assert len(found) <= 3 and all(p["fit"] >= rc.MIN_FIT and p["family"] != "desi" for p in found)


@pytest.mark.parametrize("origin", ["", "arabic", "desi"])
def test_a_plain_western_beat_gets_none_whatever_the_origin(origin):
    assert rc.propose(rc.read_beat(WESTERN, RATE, BPM), BPM, origin=origin) == []


def test_drums_in_few_of_the_songs_bars_get_none():
    thin = MAQSUM.copy()
    thin[int(2 * 4 * 60 / BPM * RATE):] = 0                           # two bars of eight
    assert rc.propose(rc.read_beat(thin, RATE, BPM), BPM) == []


def test_the_origin_orders_what_fits_and_never_lets_a_desi_rhythm_into_another_song():
    beat = rc.read_beat(MAQSUM, RATE, BPM)
    assert [p["name"] for p in rc.propose(beat, BPM, origin="desi")] == [p["name"] for p in rc.propose(beat, BPM, origin="egyptian")]
    assert "egyptian" in rc.propose(beat, BPM, origin="egyptian")[0]["reason"]


def test_the_main_rhythm_enters_at_the_choruses_and_drops_and_the_second_where_it_is_thin():
    sections = [{"name": n, "kind": k, "from": a, "to": a + 8} for a, (n, k) in enumerate(
        [("intro", "intro"), ("v1", "verse"), ("c1", "chorus"), ("drop", "drop"), ("break", "break")])]
    first, second = rc.placed([{"name": "maqsum"}, {"name": "malfuf"}], sections)
    assert [s["section"] for s in first["sections"]] == ["c1", "drop"]
    assert [s["section"] for s in second["sections"]] == ["v1", "break"]


def _score(*, clap=True, hats=True) -> dict:
    tracks = [{"name": "gulf", "rhythm": "khaliji", "play": [{"from": 9, "to": 17}]},
              {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 17}]}]
    if clap:
        tracks.append({"name": "clap", "sound": "clap.tight", "play": [{"pattern": "....X.......X...", "from": 1, "to": 17}]})
    if hats:
        tracks.append({"name": "hats", "sound": "hat.closed", "play": [{"pattern": "..x...x...x...x.", "from": 1, "to": 17}]})
    return {"bpm": BPM, "bars": 16, "key": "A minor", "sections": [{"name": "d", "kind": "drop", "from": 1, "to": 17, "energy": 0.8}],
            "tracks": tracks}


def _hits_of(s: dict, voice: str) -> list:
    return [h for t in s["tracks"] if t["name"].endswith(" " + voice) for p in t["play"] for h in p["hits"]]


def test_beside_a_clap_and_hats_it_gives_up_its_claps_and_jingles_and_softens_on_two_and_four():
    said = _score()
    before = copy.deepcopy(said)
    out, alone = rc.written_out(said), rc.written_out(_score(clap=False, hats=False))
    assert said == before
    assert not _hits_of(out, "clap_a") and not _hits_of(out, "clap_b") and _hits_of(alone, "clap_a")
    assert _hits_of(alone, "tek") and len(_hits_of(out, "tek")) == len(_hits_of(alone, "tek"))
    on_clap = lambda s: [h[2] for h in _hits_of(s, "tek") if min(abs(h[1] - 5), abs(h[1] - 13)) < 0.4]
    if on_clap(alone):
        assert max(on_clap(out)) < 0.6 * max(on_clap(alone))
    maq = lambda **k: rc.written_out({**_score(**k), "tracks": [{"name": "m", "rhythm": "maqsum", "play": [{"from": 1, "to": 9}]},
                                                               *_score(**k)["tracks"][1:]]})
    assert _hits_of(maq(hats=False), "riq") and not _hits_of(maq(), "riq")


def _as_with_its_packs(monkeypatch):
    """As on a machine that has its packs: what is asked is whether the score's form is right, not what is fetched."""
    here = {n: dataclasses.replace(s, ready=lambda: True) for n, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)


def test_the_rhythm_tracks_share_a_bus_that_cuts_where_clap_and_hats_speak(monkeypatch):
    _as_with_its_packs(monkeypatch)
    out = rc.written_out(_score())
    bus = out["buses"]["gulf room"]
    assert sorted(bus["tracks"]) == sorted(t["name"] for t in out["tracks"] if t["name"].startswith("gulf"))
    hz, db, _ = bus["strip"][0]["bands"][0]
    assert 1600 <= hz <= 4000 and db < 0
    assert score.check(out) == []


def test_a_score_without_a_rhythm_comes_back_as_it_was_and_an_unknown_name_is_said():
    plain = {**_score(), "tracks": _score()["tracks"][1:]}
    assert rc.written_out(plain) is plain
    with pytest.raises(ValueError, match="maqsum"):
        rc.written_out({**_score(), "tracks": [{"name": "x", "rhythm": "samba", "play": [{"from": 1, "to": 5}]}]})


class Song:
    """What the tool reads of a ``material.Material``."""
    bpm, bars, rate, parts, maqam = BPM, BARS, RATE, ("voice", "drums"), None
    words = [{"word": "يا"}, {"word": "ليل"}]
    sections = [{"name": "chorus", "kind": "chorus", "from": 1, "to": 9}]

    def __init__(self, drum_part=MAQSUM):
        self.drum_part = drum_part

    def take(self, part, a, b, bpm, **_):
        return self.drum_part


def test_the_tool_says_what_to_write_why_and_what_is_missing():
    said = rc.tool(Song(), style="club")
    assert '"rhythm": "maqsum"' in said and "arabic" in said and "chorus" in said
    assert "stand" in said and "nobody has heard" in said.lower()
    assert len(said) < 2500


def test_the_tool_says_when_it_proposes_none_and_why():
    said = rc.tool(Song(WESTERN), style="club")
    assert "No rhythm proposed" in said and "western" in said and '"rhythm"' not in said


def test_a_long_stretch_of_drums_is_enough_even_in_under_half_the_song():
    long = np.concatenate([np.tile(MAQSUM, (5, 1)), np.zeros((len(MAQSUM) * 20, 2), np.float32)])      # 40 bars of 200
    assert rc.propose(rc.read_beat(long, RATE, BPM), BPM)[0]["name"] == "maqsum"


def test_a_song_whose_two_halves_read_differently_gets_none():
    long = lambda part: np.tile(part, (5, 1))                                                 # 40 bars
    same = rc.read_beat(np.concatenate([long(MAQSUM), long(MAQSUM)]), RATE, BPM)
    torn = rc.read_beat(np.concatenate([long(MAQSUM), long(SAIDI)]), RATE, BPM)
    half = rc.read_beat(np.concatenate([long(MAQSUM), long(WESTERN)]), RATE, BPM)
    assert [h.bars for h in same.halves] == [40, 40] and rc.propose(same, BPM)[0]["name"] == "maqsum"
    assert rc.propose(torn, BPM) == [] and "halves" in rc.why_none(torn) and "saidi" in rc.why_none(torn)
    assert rc.propose(half, BPM) == [] and "halves" in rc.why_none(half) or "western" in rc.why_none(half)


def test_a_reading_from_one_half_only_is_called_a_suggestion_and_never_forces_the_drums():
    one = np.concatenate([np.tile(MAQSUM, (5, 1)), np.zeros((len(MAQSUM) * 5, 2), np.float32)])     # second half silent
    found = rc.propose(rc.read_beat(one, RATE, BPM), BPM)
    assert found and "seen in one half only" in found[0]["reason"]
    said = rc.tool(Song(one))
    assert "seen in one half only" in said and "you decide" in said
    both = rc.tool(Song(np.tile(MAQSUM, (10, 1))))
    assert "one half only" not in both and "you decide" in both
