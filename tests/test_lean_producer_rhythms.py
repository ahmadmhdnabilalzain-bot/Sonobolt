"""The played khaleeji, Arabic and desi rhythms (DJAI-696): what is written, where the hits lie, what the score takes."""
from __future__ import annotations

import dataclasses
import pytest

from djai.lean.producer import rhythms, score, sound_registry

NAMED = {"maqsum", "saidi", "malfuf", "khaliji", "adani", "bandari", "bhangra", "keherwa", "dadra"}


def _hits(track: dict) -> list[tuple[int, float, float]]:
    return [(int(h[0]), float(h[1]), float(h[2])) for h in track["play"][0]["hits"]]


def _track(tracks: list[dict], voice: str) -> dict:
    return next(t for t in tracks if t["name"].endswith(" " + voice))


def _places(name: str, voice: str, bar: str = "A") -> set[int]:
    return {i for i, c in enumerate(rhythms.RHYTHMS[name].bars[bar][voice]) if c != "."}


def test_the_named_rhythms_are_there():
    assert NAMED <= set(rhythms.RHYTHMS)


@pytest.mark.parametrize("name", sorted(NAMED))
def test_every_bar_is_written_whole_with_voices_that_exist(name):
    r = rhythms.RHYTHMS[name]
    assert {"A", "B", "F"} <= set(r.bars)
    for bar in r.bars.values():
        for voice, pattern in bar.items():
            assert voice in rhythms.VOICES
            assert len(pattern) == r.places and set(pattern) <= set("XxogF.")
    assert r.source


def test_the_skeletons_are_the_sourced_ones():
    assert _places("maqsum", "dum") == {0, 8} and _places("maqsum", "tek") == {2, 6, 12}
    assert _places("saidi", "dum") == {0, 6, 8} and _places("saidi", "tek") == {2, 12}
    assert _places("malfuf", "dum") == {0, 8} and _places("malfuf", "tek") == {3, 6, 11, 14}
    assert _places("khaliji", "dum") == {0, 3, 8, 11} and _places("khaliji", "tek") == {6, 14}
    assert _places("adani", "dum") == {0, 8, 10} and _places("adani", "tek") == {6}


def test_keherwa_is_eight_bols_and_dadra_six():
    bass = _places("keherwa", "ghe")
    assert bass == {0, 2, 12}                              # Dha Ge Na Ti | Na Ke Dhi Na: Dha, Ge and Dhi have the bass drum
    assert rhythms.RHYTHMS["dadra"].places == 12
    assert _places("dadra", "ghe") == {0, 2, 6}            # Dha Dhi Na | Dha Tu Na: two places a beat


@pytest.mark.parametrize("name", sorted(NAMED))
def test_the_downbeat_is_exact_and_the_rest_within_the_humanising(name):
    r, bpm, ms = rhythms.RHYTHMS[name], 117.0, 7.0
    tracks = rhythms.tracks(name, 5, 8, bpm, seed=3, human_ms=ms)
    room = ms * bpm / 15000 + 1e-9
    for t in tracks:
        voice = t["name"].split(" ", 1)[1]
        for n, (bar, step, velocity) in enumerate(_hits(t)):
            written = r.bars["ABAF"[(bar - 1) % 4]].get(voice, "." * r.places)
            grid = [1 + i * 16 / r.places for i, c in enumerate(written) if c != "."]
            grace = rhythms.FLAM_MS * bpm / 15000
            near = min(abs(step - g) for g in grid)
            assert near <= room or any(abs(step - (g - grace)) <= room for g in grid), (voice, bar, step)
            assert 0 < velocity <= 1
            if abs(step - 1) < 0.5:
                assert step == 1.0


def test_the_same_seed_plays_the_same_and_another_differs():
    a, b, c = (rhythms.tracks("maqsum", 1, 4, 117, seed=s) for s in (1, 1, 2))
    assert a == b and a != c


def test_a_flam_is_a_softer_stroke_just_before():
    tracks = rhythms.tracks("maqsum", 1, 1, 120, phrase="F", human_ms=0)
    flammed = [(v, i) for v, p in rhythms.RHYTHMS["maqsum"].bars["F"].items() for i, c in enumerate(p) if c == "F"]
    assert flammed
    voice, place = flammed[0]
    hits = _hits(_track(tracks, voice))
    main = next(h for h in hits if abs(h[1] - (1 + place)) < 1e-6)
    before = [h for h in hits if 0 < main[1] - h[1] < 0.5]
    assert len(before) == 1 and before[0][2] < main[2]
    assert abs((main[1] - before[0][1]) * 15000 / 120 - rhythms.FLAM_MS) < 0.5


def test_a_fill_comes_at_the_end_of_the_phrase():
    tracks = rhythms.tracks("maqsum", 1, 8, 117, human_ms=0, fill_every=8)
    plan = rhythms.plan(8, "ABAF", 8)
    assert plan == "ABABABAF" or plan[-1] == "F" and plan.count("F") == 1
    assert tracks


@pytest.mark.parametrize("name", sorted(NAMED))
def test_the_score_takes_every_rhythm(name, monkeypatch):
    # as on a machine that has its packs: what is asked here is whether the names and ranges are right, not what is fetched
    here = {n: dataclasses.replace(s, ready=lambda: True) for n, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    missing = {rhythms.VOICES[v].sound for bar in rhythms.RHYTHMS[name].bars.values() for v in bar} - set(sound_registry.sounds())
    if missing:
        pytest.skip(f"sounds not in this tree: {sorted(missing)}")
    s = {"bpm": 117, "bars": 16, "key": "A minor", "sections": [{"name": "all", "kind": "drop", "from": 1, "to": 17, "energy": 0.8}],
         "tracks": rhythms.tracks(name, 1, 16, 117)}
    assert score.check(s) == []


def test_stand_ins_are_said():
    assert rhythms.stand_ins("keherwa") == {}          # tabla is recorded tabla
    assert "dhol" in " ".join(rhythms.stand_ins("bhangra").values())
    assert "mirwas" in " ".join(rhythms.stand_ins("khaliji").values())


def test_a_crowded_rhythm_is_turned_down_as_a_whole():
    # khaliji has six voices; at the others' level it stood 2.6 dB above maqsum in the chorus test and clicked
    assert _track(rhythms.tracks("khaliji", 1, 4, 128), "dum")["level"] == rhythms.VOICES["dum"].level - 3
    assert _track(rhythms.tracks("maqsum", 1, 4, 128), "dum")["level"] == rhythms.VOICES["dum"].level
