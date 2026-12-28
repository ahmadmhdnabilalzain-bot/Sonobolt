"""A song is played from three files (DJAI-626): full, instrumental, beat and bass. The controls voice, music and beat are made
of them. Synthetic songs: what is played is measured against what is written; nothing here was judged by ear."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import bank, engine, score as sc  # noqa: E402
from djai.lean.booth.song import CONTROLS, DeckSong, load  # noqa: E402
from booth_three import three  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

RATE = 44100
BAR = 2 * RATE
HZ = {"drums": 3000.0, "bass": 100.0, "vocals": 1000.0, "other": 5000.0}


def _song() -> DeckSong:
    t = np.arange(8 * BAR + RATE) / RATE
    parts = {name: np.repeat((0.1 * np.sin(2 * np.pi * hz * t))[:, None], 2, 1).astype(np.float32) for name, hz in HZ.items()}
    return DeckSong("01", 120.0, 0, 8, {**parts, **three(parts), "mix": sum(parts.values())}, fixed_trim=0.0)


def _render(moves: dict, **play) -> np.ndarray:
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4,
                                                        "moves": moves, **play}]}
    return engine.render(score, {"01": _song()}, limit=False).audio[BAR:3 * BAR, 0]


def _level(x: np.ndarray, hz: float) -> float:
    t = np.arange(len(x)) / RATE
    return float(2 * abs(np.mean(x * np.exp(-2j * np.pi * hz * t))))


def _heard(x: np.ndarray) -> dict:
    return {name: round(_level(x, hz) / 0.1, 2) for name, hz in HZ.items()}


def test_all_three_controls_at_0_are_the_song_as_it_is():
    whole = _render({})
    parted = _render({c: [[1, 0]] for c in CONTROLS})
    assert np.abs(parted - whole).max() < 1e-5 * np.abs(whole).max() + 1e-6          # no doubled sound, no level step


@pytest.mark.parametrize("moves, heard", [
    ({"voice": [[1, -60]]}, {"drums": 1, "bass": 1, "vocals": 0, "other": 1}),                      # the instrumental
    ({"music": [[1, -60]]}, {"drums": 1, "bass": 1, "vocals": 1, "other": 0}),                      # voice with beat and bass
    ({"beat": [[1, -60]]}, {"drums": 0, "bass": 0, "vocals": 1, "other": 0}),                       # the voice alone
    ({"voice": [[1, -60]], "music": [[1, -60]]}, {"drums": 1, "bass": 1, "vocals": 0, "other": 0}),  # beat and bass
    ({"music": [[1, -6.02]]}, {"drums": 1, "bass": 1, "vocals": 1, "other": 0.5}),                  # between the two files
    ({"beat": [[1, -6.02]]}, {"drums": 0.5, "bass": 0.5, "vocals": 1, "other": 0.5}),               # the music over it goes too
])
def test_the_controls_are_made_of_the_three_files(moves, heard):
    got = _heard(_render(moves))
    assert got == pytest.approx(heard, abs=0.02), got


@pytest.mark.parametrize("moves, key", [({"drums": [[1, -60]]}, "no drums control"), ({"bass": [[1, -60]]}, "low EQ"),
                                        ({"melody": [[1, -60]]}, '"music"'), ({"drums.reverb": [[1, -6]]}, "no drums control")])
def test_a_control_that_is_gone_is_refused_with_what_to_do_instead(moves, key):
    refused, _ = sc.check({"bars": 4, "tempo": [[1, 120]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4, "moves": moves}]}, {"01": _song()})
    assert len(refused) == 1 and key in refused[0], refused
    for part in ("drums", "melody"):
        refused, _ = sc.check({"bars": 4, "tempo": [[1, 120]], "plays": [], "shots": [
            {"song": "01", "part": part, "from": 1, "beats": 1, "at": [1]}]}, {"01": _song()})
        assert "control" in refused[0]


def test_beat_and_bass_keeps_its_pitch_at_another_tempo_and_follows_key():
    def pitch(tempo, **play):
        score = {"bars": 4, "tempo": [[1, tempo]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4,
                                                              "moves": {"voice": [[1, -60]], "music": [[1, -60]]}, **play}]}
        x = engine.render(score, {"01": _song()}, limit=False).audio[BAR:3 * BAR, 0]
        low = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        k = int(np.argmax(low[:int(300 * len(x) / RATE)]))
        return k * RATE / len(x)

    assert pitch(132) == pytest.approx(100, abs=1) and pitch(108) == pytest.approx(100, abs=1)
    assert pitch(120, key=2) == pytest.approx(100 * 2 ** (2 / 12), abs=1)


def test_where_the_hits_fall_is_read_before_a_low_cut():
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4,
                                                        "moves": {"low": [[1, -60]]}}]}
    songs = {"01": _song()}
    drums, bass = (engine.render(score, songs, only={"a"}, limit=False, measure=m).audio[BAR:3 * BAR, 0]
                   for m in ("drums", "bass"))
    assert _level(drums, HZ["drums"]) == pytest.approx(0.1, abs=0.005) and _level(bass, HZ["bass"]) < 0.01


def test_a_song_folder_holds_the_three_files_on_one_grid(decks, tmp_path):  # noqa: F811
    song = load(decks / "01")
    n = len(song.audio["mix"])
    assert {len(song.audio[k]) for k in ("instrumental", "beat_bass", "drums", "vocals")} == {n}
    voice, vocals = song.read("voice", 0, n), song.read("vocals", 0, n)
    assert np.abs(voice - vocals).max() < 0.02 * np.abs(vocals).max() + 1e-3         # full - instrumental is the voice
    assert np.abs(song.read("music", 0, n) - song.read("other", 0, n)).max() < 0.02
    old = tmp_path / "01"
    shutil.copytree(decks / "01", old)
    (old / "instrumental.npy").unlink()
    with pytest.raises(ValueError, match="make its folder again"):
        load(old).read("voice", 0, 100)


def test_a_sound_bank_is_one_of_the_files(tmp_path):
    for part, stem, files in (("voice", "vocals", ()), ("beat", "drums", ("instrumental", "beat_bass")),
                              ("instrumental", "other", ("instrumental",))):
        folder = bank.bank(tmp_path, part, [("a", np.full((1000, 2), 0.2))], part=part)
        held = {p.stem for p in folder.glob("*.npy") if np.abs(np.load(p)).max() > 0}
        assert held == {"mix", stem, *files}
        song = load(folder)
        assert np.abs(song.read(part, 0, 1000)).max() > 0.05
    assert json.loads((tmp_path / "beat" / "song.json").read_text())["no"] == "beat"
    with pytest.raises(ValueError, match="voice, instrumental, beat"):
        bank.bank(tmp_path, "x", [("a", np.zeros((10, 2)))], part="drums")


def test_the_manuals_echo_out_rings_on_after_the_play_ends():
    from djai.lean.booth import score as booth_score

    play = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 2, "echo_beats": 1, "echo_feedback": 0.6,
            "moves": {"echo": [[2.75, -60], [2.75, -4], [3, -4]]}}
    out = engine.render({"bars": 4, "tempo": [[1, 120]], "plays": [play]}, {"01": _song()}, limit=False).audio
    after = [float(np.abs(out[int(k * BAR):int(k * BAR) + BAR // 4]).max()) for k in (2.25, 2.75)]
    assert after[0] > 0.02 and 0 < after[1] < after[0]                            # it rings, and dies away
    manual = booth_score.manual()
    assert "echo out" in manual and "downlifter" in manual and "starts there" in manual and "C#3" in manual


def test_a_scratch_cued_just_ahead_of_its_sound_is_moved_onto_it_and_says_so():
    song = _song()
    voice = np.zeros_like(song.audio["mix"])
    n = int(0.6 * RATE)
    voice[BAR:BAR + n] = (0.3 * np.sin(2 * np.pi * 400 * np.arange(n) / RATE))[:, None]      # starts exactly on song bar 2
    song.audio["mix"] = song.audio["instrumental"] + voice

    def scratched(cue_bar):
        spec = {"beats": 2, "moves": [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 300, "shape": "hand"}], "fader": [[1, 2]]}
        done = engine.render({"bars": 4, "tempo": [[1, 120]], "plays": [], "scratches": [
            {"at": 2, "song": "01", "part": "voice", "cue_bar": cue_bar, "spec": spec}]}, {"01": song}, limit=False)
        return done.receipts[0]

    early = scratched(2 - 0.015 / 2)
    start = next(c for c in early["measured"] if c["name"] == "note_start_1")
    assert start["passed"] and any("moved 15 ms later" in d for d in early["differs"]), early
    assert not any("moved" in d for d in scratched(2)["differs"])
    assert not any("moved" in d for d in scratched(2 - 0.3 / 2)["differs"])             # a rest before the word is his


def test_a_scratch_of_twenty_seconds_is_one_piece_and_reaches_the_record_it_asks_for():
    song = _song()
    moves = [{"at": 1, "beats": 30, "from_ms": 0, "to_ms": 9000, "shape": "hand"},          # far past 4 s of record
             {"at": 31, "beats": 10, "from_ms": 9000, "to_ms": 8000, "shape": "hand"}]
    score = {"bars": 12, "tempo": [[1, 120]], "plays": [], "scratches": [
        {"at": 1, "song": "01", "part": "voice", "cue_bar": 1, "spec": {"beats": 40, "moves": moves, "fader": [[1, 41]]}}]}
    refused, said = sc.check(score, {"01": song}, RATE)
    assert not refused and not any("long" in x for x in said), (refused, said)
    done = engine.render(score, {"01": song}, limit=False)
    receipt = done.receipts[0]
    assert receipt["refused"] is None and not any("long" in str(d) for d in receipt["differs"]), receipt
    late = done.audio[int(17 * RATE):int(19 * RATE)]                                       # 20 s scratch: still sounding
    assert np.abs(late).max() > 0.01 and _level(done.audio[2 * RATE:14 * RATE, 0], 300.0) > 0
