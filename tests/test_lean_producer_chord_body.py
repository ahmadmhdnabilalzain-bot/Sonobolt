"""The chord part for a drop with a hole at 400 to 1000 Hz, on made sound: the figures are shaped noise, the instruments a
stub that answers with noise in their place. Nothing here says how a choice sounds."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from djai.lean.producer import chord_body as cb, passage, sound_registry, standards

RATE = cb.RATE
BARS = 8
SECONDS = BARS * 4 * 60 / 124
CENTRES = np.array(passage.CENTRES)
MID = (CENTRES > 380) & (CENTRES < 1060)
ALLOWS = cb._Singer.allows
CANDIDATES = cb._candidates
CHORDS = [[1, "Am7"], [3, "Fmaj7"], [5, "Dm7"], [7, "G"]]
DROP = {"name": "drop 1", "kind": "drop", "from": 1, "to": 1 + BARS, "energy": 0.95}


def shaped(levels_db: np.ndarray, seed: int = 0) -> np.ndarray:
    """Noise with these third-octave levels (dB, relative), ``(frames, 2)``, of mean square 0.01."""
    n = int(SECONDS * RATE)
    hz = np.fft.rfftfreq(n, 1 / RATE)
    amp = np.zeros(len(hz))
    for centre, db in zip(CENTRES, levels_db):
        inside = (hz >= centre * 2 ** (-1 / 6)) & (hz < centre * 2 ** (1 / 6))
        amp[inside] = np.sqrt(10 ** (db / 10) / max(inside.sum(), 1))
    rng = np.random.default_rng(seed)
    x = np.fft.irfft(amp * np.exp(2j * np.pi * rng.random(len(hz))), n)
    x *= 0.1 / np.sqrt(np.mean(x ** 2))
    return np.stack([x, x], 1)


def median() -> np.ndarray:
    return np.array(standards.releases()["thirds_db"])[:, 1]


def holed() -> np.ndarray:
    return shaped(np.where(MID, -45.0, median()))


def body(level: float = 1.0) -> np.ndarray:
    return shaped(np.where(MID, median(), -60.0), seed=3) * level


def score(**more) -> dict:
    return {"style": "house", "bpm": 124, "bars": BARS, "chords": CHORDS, "sections": [dict(DROP)],
            "tracks": [{"name": "kick", "sound": "kit.house_kick", "play": []}, {"name": "voice", "part": "voice", "play": []},
                       {"name": "bass", "sound": "bass.house", "play": []}]} | more


class Song:
    def __init__(self, number=1, quarter=False):
        self.number, self.quarter = number, quarter


@pytest.fixture
def stub(monkeypatch):
    monkeypatch.setattr(cb, "_candidates",                                   # recordings in the song's order, then ours
                        lambda s, m, n: [*sorted(("keys.house_piano", "piano.house"), key=lambda x: cb._turn(n, x)), "keys.organ"])
    monkeypatch.setattr(cb, "_card", lambda m: (m.number, m.quarter))
    # the stand-in singer is often all that plays; the rules that keep him heard are tried on their own below
    monkeypatch.setattr(cb._Singer, "allows", lambda self, part, added: True)
    heard = []

    def play(track, companions):
        heard.append((track, companions))
        return body(0.7)

    return play, heard


def test_the_hole_is_read_on_the_third_octaves_from_400_to_1000():
    x = holed()
    hole, tone = cb._figures(x, RATE, cb._windows(x, RATE))
    assert hole > 10 and tone >= hole
    full = shaped(median())
    assert cb._figures(full, RATE, cb._windows(full, RATE))[0] == 0


def test_in_house_a_sung_drop_has_the_part_even_without_a_hole(stub):
    play, _ = stub
    full = shaped(median())
    got = cb.choose(score(), Song(), DROP, {"voice": full}, play=play)
    added = body(0.7) * 10 ** (got["level"] / 20)
    assert got["add"] and 10 * np.log10(np.mean(added ** 2) / np.mean(full ** 2)) >= -cb.PRESENT_UNDER_DB - 0.01
    assert "no hole" in cb.choose(score(style="club"), Song(), DROP, {"voice": full}, play=play)["say"]


def test_a_drop_without_a_hole_is_left_alone(stub):
    play, heard = stub
    got = cb.choose(score(), Song(), DROP, {"kick": shaped(median())}, play=play)
    assert got["add"] is None and got["move"] is None and "no hole" in got["say"] and not heard


def test_a_hole_gets_the_songs_chords_on_the_styles_rhythm(stub):
    play, _ = stub
    got = cb.choose(score(), Song(), DROP, {"kick": holed() * 0.5, "voice": holed()}, play=play)
    track = got["add"]
    assert track["role"] == "chords" and track["sound"] in ("keys.house_piano", "piano.house")      # a recording first
    assert "a recording" in got["say"] and got["leader"] == "voice"
    clip = track["play"][0]
    assert (clip["from"], clip["to"], clip["bars"]) == (1, 9, BARS)
    assert {n[1] for n in clip["notes"]} == {3, 7, 11, 15}                                            # house: off-beat
    assert got["hole_after_db"] < got["hole_db"] and got["hole_after_db"] <= cb.HOLE_LEFT_DB + 0.5
    assert got["tone_after"] < got["tone"]
    step = next(d for d in track["strip"] if d["kind"] == "dynamic_eq")
    assert step["key"] == "voice" and step["range_db"] == 12.0
    assert next(d for d in track["strip"] if d["kind"] == "eq" and d.get("lowpass"))["lowpass"] == cb.LOW_PASS_HZ


def test_the_part_stays_under_what_leads(stub):
    play, _ = stub
    got = cb.choose(score(), Song(), DROP, {"kick": holed(), "voice": holed() * 0.1}, play=play)
    added = body(0.7) * 10 ** (got["level"] / 20)
    assert np.mean(added ** 2) <= np.mean((holed() * 0.1) ** 2) * 10 ** (-cb.UNDER_LEAD_DB / 10) * 1.001
    assert "Not closed" in got["say"]


def test_quarter_tones_leave_root_fifth_and_octave(stub):
    play, _ = stub
    got = cb.choose(score(), Song(quarter=True), DROP, {"voice": holed()}, play=play)
    from djai.lean.producer.score import midi

    first = {int(midi(n[3])) % 12 for n in got["add"]["play"][0]["notes"] if n[0] == 1 and n[1] == 3}
    assert first == {9, 4} and got["voicing"] == "root, fifth, octave"                               # A and E


def test_songs_do_not_all_get_the_same_sound(stub):
    play, _ = stub
    got = {cb.choose(score(), Song(number), DROP, {"voice": holed()}, play=play)["sound"] for number in range(12)}
    assert got == {"keys.house_piano", "piano.house"}


def test_chords_that_already_play_are_raised_and_no_second_part_added(stub):
    play, heard = stub
    made = score()
    made["tracks"].append({"name": "piano", "sound": "keys.house_piano", "play": []})
    got = cb.choose(made, Song(), DROP, {"voice": holed(), "piano": body(0.3)}, play=play)
    assert got["add"] is None and got["move"]["track"] == "piano" and 0 < got["move"]["level_db"] <= cb.RAISE_MOST_DB
    assert not heard
    after = cb.apply(made, got)
    assert after != made and len(after["tracks"]) == len(made["tracks"])


def test_apply_adds_the_track_once_and_settle_undoes_what_the_limiter_refuses(stub, monkeypatch):
    play, _ = stub
    made = score()
    got = cb.choose(made, Song(), DROP, {"voice": holed()}, play=play)
    twice = cb.apply(cb.apply(made, got), got)
    assert [t["name"] for t in twice["tracks"]].count(got["add"]["name"]) == 1

    class Render:
        rate = RATE

        def __init__(self, limiting):
            self.report = {"master": {"max_limiting_db": limiting}}

    monkeypatch.setattr(cb, "for_render", lambda *a, **k: [got])
    new, _, answers = cb.settle(made, Render(3.0), Song(), render_it=lambda s, m: Render(4.0))
    assert new != made and answers[0]["kept"]
    new, _, answers = cb.settle(made, Render(3.0), Song(), render_it=lambda s, m: Render(9.0))
    assert new == made and not answers[0]["kept"] and "Undone" in answers[0]["say"]


def test_every_named_body_is_a_sound_of_the_registry():
    known = sound_registry.sounds()
    for style, (recorded, made) in cb.BODIES.items():
        assert all(n in known and known[n].licence != "own synth" for n in recorded), style
        assert all(n in known and known[n].licence == "own synth" for n in made), style


def test_the_hole_is_read_on_the_finished_mix_when_given(stub):
    play, _ = stub
    full = shaped(median())
    assert "no hole" in cb.choose(score(style="club"), Song(), DROP, {"voice": holed()}, mix=full, play=play)["say"]
    got = cb.choose(score(style="club"), Song(), DROP, {"voice": full * 0.5}, mix=holed(), play=play)
    assert got["add"] and got["hole_db"] > cb.HOLE_LEAST_DB and got["hole_after_db"] < got["hole_db"]


def test_chords_that_cannot_close_the_hole_alone_get_a_body_beside_them(stub):
    play, _ = stub
    made = score()
    made["tracks"].append({"name": "piano", "sound": "keys.house_piano", "play": []})
    got = cb.choose(made, Song(), DROP, {"voice": holed(), "piano": holed() * 0.2}, play=play)
    assert got["add"] and got["move"] is None and "raising it is not enough" in got["say"]


def test_a_later_drop_keeps_the_remix_chord_sound(stub):
    play, heard = stub
    got = cb.choose(score(), Song(), DROP, {"voice": holed()}, play=play, like=("piano.house", cb.REGISTERS[1]))
    assert got["sound"] == "piano.house" and got["register"] == cb.REGISTERS[1]
    assert {t["sound"] for t, _ in heard} == {"piano.house"}                          # no other sound was rendered


def test_a_sparse_part_is_measured_while_it_plays():
    x = shaped(median())
    sparse = x.copy()
    for a in range(0, len(x), RATE):
        sparse[a + RATE // 4:a + RATE] = 0                      # a quarter second in every second
    assert cb._playing(sparse, RATE) == pytest.approx(cb._playing(x, RATE), rel=0.15)
    assert np.mean(sparse ** 2) < 0.3 * np.mean(x ** 2)


def sung(level: float = 1.0) -> np.ndarray:
    """A stand-in singer: noise with the releases' third octaves, on through every bar."""
    return shaped(median(), seed=5) * level


def test_the_singer_is_left_as_clear_as_he_was(stub, monkeypatch):
    play, _ = stub
    monkeypatch.setattr(cb._Singer, "allows", ALLOWS)
    got = cb.choose(score(), Song(), DROP, {"kick": holed(), "voice": sung()}, mix=holed() + sung(), play=play)
    without, with_it = got["clear"]
    assert with_it >= without - cb.CLEAR_LOSS - 0.005 and "clarity" in got["say"]
    part = body(0.7) * 10 ** (got["level"] / 20)
    singer = cb._Singer(sung(), holed(), 124.0, RATE)
    assert singer.allows(part, part)
    assert not singer.allows(part * 4, part * 4)                  # 12 dB louder would cover him


def test_with_nobody_singing_the_level_comes_from_the_hole_alone(stub):
    play, _ = stub
    got = cb.choose(score(), Song(), DROP, {"kick": holed(), "lead": holed()}, play=play)
    assert got["clear"] is None and got["hole_after_db"] <= cb.HOLE_LEFT_DB + 0.5


def test_a_faint_tail_is_no_sung_bar():
    voice = sung()
    bar = int(round(240 / 124 * RATE))
    voice[bar:] *= 10 ** (-23 / 20)                               # one sung bar, then only its tail
    singer = cb._Singer(voice, holed(), 124.0, RATE)
    assert len(singer.bars) == 1


def test_in_the_finished_mix_the_part_is_turned_down_until_the_singer_holds_or_taken_out(stub, monkeypatch):
    play, _ = stub
    monkeypatch.setattr(cb._Singer, "allows", ALLOWS)
    got = cb.choose(score(), Song(), DROP, {"voice": sung()}, mix=holed() + sung(), play=play)
    assert got["add"]
    loud = [2.0]                                                  # the finished mix has the part this much louder

    def stems(names):
        if names == {"voice"}:
            return sung()
        heard = body(0.7) * 10 ** (got["level"] / 20) * loud[0]
        return heard if names == {got["add"]["name"]} else holed()

    held = cb._held(score(), got, stems, RATE)
    assert held["add"]["level"] < got["level"] and held["level"] == held["add"]["level"]
    assert held["clear"][1] >= held["clear"][0] - cb.CLEAR_LOSS and "finished balance" in held["say"]
    loud[0] = 100.0
    gone = cb._held(score(), got, stems, RATE)
    assert gone["add"] is None and "taken out" in gone["say"]


def test_piano_house_tries_its_pianos_first_and_keeps_one_that_closes_the_hole(stub, monkeypatch):
    play, _ = stub
    here = {n: replace(x, ready=lambda: True) for n, x in sound_registry.sounds().items()}      # also without the packs, as CI
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    pianos = {"keys.house_piano", "piano.house"}
    for number in range(12):
        order = CANDIDATES(score(variant="piano"), Song(number), number)
        assert set(order[:2]) == pianos and len(order) == len(set(order)) > 2
    assert any(set(CANDIDATES(score(), Song(n), n)[:2]) != pianos for n in range(12))       # no variant: the song's order

    bright = shaped(np.where(MID, median(), np.where(CENTRES > 4000, median() + 8, -60.0)), seed=3)

    def by_sound(track, companions):                                            # the pianos fill the hole but are no "body"
        return bright if track["sound"] in pianos else body(0.7)

    parts = {"voice": holed()}
    assert cb.choose(score(), Song(), DROP, parts, play=by_sound)["sound"] == "keys.organ"
    got = cb.choose(score(variant="piano"), Song(), DROP, parts, play=by_sound)
    assert got["sound"] in pianos and got["hole_after_db"] <= cb.HOLE_LEFT_DB + 0.5


def test_where_no_sound_closes_the_hole_the_variants_own_still_comes_before_the_others(stub, monkeypatch):
    play, _ = stub
    monkeypatch.setattr(cb, "_candidates", lambda s, m, n: ["keys.house_piano", "piano.house", "epiano.wurli"])
    parts = {"kick": holed(), "voice": holed() * 0.1}                       # the singer leads quietly: no part gets loud enough
    got = [cb.choose(score(variant="piano"), Song(n), DROP, parts, play=play) for n in range(12)]
    assert all("Not closed" in g["say"] for g in got)
    assert {g["sound"] for g in got} == {"keys.house_piano", "piano.house"}
    assert "epiano.wurli" in {cb.choose(score(), Song(n), DROP, parts, play=play)["sound"] for n in range(12)}
