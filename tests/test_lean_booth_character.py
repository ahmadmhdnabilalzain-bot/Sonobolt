"""What the DJ plans a set by (DJAI-577): the figures on synthetic audio and the lines for the list."""
import json

import numpy as np
import pytest

from djai.lean import genre
from djai.lean.booth import character, sheet

RATE = 44100
BPM = 120.0
BEAT = 60.0 / BPM


def clicks(times, seconds, hz=60.0, level=0.8):
    """A short decaying tone at every time."""
    x = np.zeros(int(seconds * RATE), np.float32)
    t = np.arange(int(0.05 * RATE)) / RATE
    hit = (level * np.sin(2 * np.pi * hz * t) * np.exp(-t / 0.012)).astype(np.float32)
    for at in times:
        a = int(at * RATE)
        x[a:a + len(hit)] += hit[:len(x) - a]
    return x


def test_brightness_is_a_fixed_log_scale():
    assert [character.brightness(hz) for hz in (100, 400, 1600, 6400, 12000)] == [0, 0, 50, 100, 100]


def test_a_genre_is_named_only_when_heard_and_sure_only_when_clear():
    assert character.genre_call({"Pop music": 0.4, "Jazz": 0.1}) == {"names": ["Pop music"], "score": 0.4, "sure": True}
    assert character.genre_call({"Pop music": 0.4, "Jazz": 0.35})["names"] == ["Pop music", "Jazz"]
    assert not character.genre_call({"Pop music": 0.4, "Jazz": 0.35})["sure"]
    assert character.genre_call({"Pop music": 0.02, "Music": 0.9}) == {"names": [], "score": 0.02, "sure": False}


def test_instruments_take_the_strongest_of_their_labels():
    tags = {"Electric guitar": 0.5, "Guitar": 0.2, "Piano": 0.15, "Flute": 0.05}
    assert character.instruments_of(tags) == ["guitar", "piano"]


def test_singing_counts_bars_and_names_long_stretches_without_voice():
    rows = ["...."] * 8 + ["xx.."] * 4 + ["x..."] * 4 + ["xxxx"] * 4 + ["...."] * 8
    assert character.singing(rows) == {"share": 29, "free": [[1, 8], [21, 28]]}
    assert character.singing([]) == {"share": None, "free": []}


def test_the_sheet_marks_the_beats_with_voice():
    db = np.full((4, 4), -80.0)
    db[1:3] = -12.0
    db[3] = -50.0                       # far under the loud beats: leftovers
    assert sheet.sung_rows(db) == ["....", "xxxx", "xxxx", "...."]


@pytest.mark.parametrize("offbeat, feel", [(0.5, "straight"), (0.667, "swung")])
def test_swing_is_read_from_where_the_offbeat_falls(offbeat, feel):
    times = [k * BEAT for k in range(64)] + [(k + offbeat) * BEAT for k in range(64)]
    got = character.swing_of(clicks(times, 64 * BEAT, hz=3000.0), RATE, BPM, 0.0)
    assert got["feel"] == feel and got["offbeat"] == pytest.approx(offbeat, abs=0.04)


def test_swing_is_not_sure_without_offbeats():
    times = [k * BEAT for k in range(64)]
    assert character.swing_of(clicks(times, 64 * BEAT, hz=3000.0), RATE, BPM, 0.0)["feel"] is None


def test_a_kick_on_every_beat_reads_four_on_the_floor():
    kick = clicks([k * BEAT for k in range(64)], 64 * BEAT)
    hats = clicks([(k + 0.5) * BEAT for k in range(64)], 64 * BEAT, hz=8000.0, level=0.3)
    assert character.groove_of(kick + hats, RATE, BPM, 0.0)["pattern"] == "four_on_floor"


def test_arabic_share_follows_the_script_of_the_words():
    assert character.arabic_share([{"word": "حبيبي"}, {"word": "yeah"}]) == 50
    assert character.arabic_share(None) is None


def test_the_most_and_least_alike_never_overlap():
    records = [{"no": f"{k:02d}", "embedding": [np.cos(k / 3), np.sin(k / 3)]} for k in range(4)]
    near, far = character.alike(records)["00"]
    assert near == ["01", "02"] and far == ["03"]
    twelve = [{"no": f"{k:02d}", "embedding": [np.cos(k / 9), np.sin(k / 9)]} for k in range(12)]
    near, far = character.alike(twelve)["00"]
    assert len(near) == len(far) == 5 and not set(near) & set(far) and near[0] == "01" and far[0] == "11"


def _record(no, **over):
    return {"no": no, "energy": 61, "brightness": 40, "sections": [{"label": "chorus", "start_bar": 9, "end_bar": 16, "energy": 78}],
            "sung": {"share": 70, "free": [[1, 8]]}, "arabic": 90, "instruments": ["piano"],
            "genre": {"names": ["Pop music"], "score": 0.41, "sure": True}, "embedding": [1.0, 0.0],
            "groove": {"pattern": "four_on_floor", "swing_feel": "straight"}, **over}


def test_only_the_figures_that_passed_are_listed_by_default():
    text = character.lines([_record("02")])
    assert "energy (rough, not tested on listeners) 61" in text and "4 on the floor" in text and "brightness" not in text.split("\n", 1)[1]
    assert "sung" not in text and "piano" not in text and "Pop" not in text


def test_the_lines_carry_only_the_figures_that_are_shown():
    text = character.lines([_record("02"), _record("05", embedding=[0.0, 1.0])], shown=frozenset(character.METHODS))
    assert "02 | energy (rough, not tested on listeners) 61 | brightness 40 | Pop music 0.41 | Arabic words" in text
    assert "sung 70 % of bars, no voice in 1-8 | 4 on the floor | straight | piano | like 05" in text
    only = character.lines([_record("02")], shown=frozenset({"energy"}))
    assert "energy (rough, not tested on listeners) 61" in only and "brightness" not in only and "piano" not in only and "sung" not in only


def test_what_is_not_sure_is_said():
    text = character.lines([_record("02", genre={"names": [], "score": 0.01, "sure": False},
                                    groove={"pattern": None, "swing_feel": None})], shown=frozenset({"genre", "kick", "swing"}))
    assert "genre not sure" in text and "drum pattern not sure" in text
    untested = _record("02", groove={"pattern": "dembow", "swing_feel": None})
    assert "drum pattern not sure" in character.lines([untested], shown=frozenset({"kick"}))


def test_a_folder_is_measured_once(tmp_path, monkeypatch):
    monkeypatch.setattr(genre, "tagger_available", lambda: False)
    bars = 16
    seconds = bars * 4 * BEAT
    kick = clicks([k * BEAT for k in range(bars * 4)], seconds)
    drums = kick + clicks([(k + 0.5) * BEAT for k in range(bars * 4)], seconds, hz=8000.0, level=0.3)
    voice = np.zeros_like(kick)
    voice[len(voice) // 2:] = 0.2 * np.sin(2 * np.pi * 330 * np.arange(len(voice) - len(voice) // 2) / RATE)
    folder = tmp_path / "02"
    folder.mkdir()
    parts = {"drums": drums, "bass": 0 * kick, "vocals": voice, "other": 0 * kick}
    parts["mix"] = sum(parts.values())
    for name, x in parts.items():
        np.save(folder / f"{name}.npy", np.stack([x, x], axis=1).astype(np.float32))
    (folder / "song.json").write_text(json.dumps({"no": "02", "bpm": BPM, "beat0": 0, "bars": bars}))

    got = character.measure(folder)
    assert 0 <= got["energy"] <= 100 and 0 <= got["brightness"] <= 100 and not got["tagged"]
    assert got["sung"] == {"share": 50, "free": [[1, 8]]} and got["groove"]["pattern"] == "four_on_floor"
    assert got["methods"] == character.METHODS and (folder / character.NAME).is_file()

    monkeypatch.setattr(character, "energy_of", lambda *a, **k: pytest.fail("measured a second time"))
    assert character.measure(folder) == json.loads(json.dumps(got))
    assert "02 |" in character.text(tmp_path)
    full = character.report([got])
    for name in character.METHODS:
        assert f"  {name}: " in full and character.TESTED[name] in full
    assert f"energy {got['energy']}" in full and "drum onsets/s" in full and "genre not sure: no tagger here" in full
    assert "beats with voice, bar by bar: .... ...." in full
