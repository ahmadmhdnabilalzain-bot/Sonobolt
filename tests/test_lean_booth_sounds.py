"""The list of scratch sounds and cue points (DJAI-565/566) against a song made so that the answers are known.

Synthetic songs: these show the places and measures are right for plain sounds, not that real voices are found well.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import sounds  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = RATE // 2                    # 120 BPM
BAR = 4 * BEAT
WORD_AT, KICK_AT, SNARE_AT, STAB_AT, HELD_AT = 2 * BAR + BEAT, 4 * BAR, 4 * BAR + BEAT, 5 * BAR, 6 * BAR


def _tone(hz, n, level=0.3):
    t = np.arange(n) / RATE
    return level * np.sin(2 * np.pi * hz * t) * np.minimum(np.minimum(t / 0.003, 1), (n / RATE - t) / 0.003)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    root = tmp_path_factory.mktemp("sounds") / "07"
    (root / "work").mkdir(parents=True)
    n = 8 * BAR + RATE
    parts = {p: np.zeros(n) for p in ("drums", "bass", "vocals", "other")}
    parts["vocals"][WORD_AT:WORD_AT + RATE // 3] = _tone(220, RATE // 3)
    parts["vocals"][HELD_AT:HELD_AT + 3 * BEAT] = _tone(330, 3 * BEAT)
    hit = np.arange(int(0.12 * RATE)) / RATE
    parts["drums"][KICK_AT:KICK_AT + len(hit)] = 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.04)
    parts["drums"][SNARE_AT:SNARE_AT + len(hit)] = (0.3 * np.random.default_rng(1).standard_normal(len(hit))
                                                    * np.exp(-hit / 0.03))
    parts["other"][STAB_AT:STAB_AT + BEAT // 2] = _tone(440, BEAT // 2)
    parts["mix"] = sum(parts.values())
    parts |= three(parts)
    for name, x in parts.items():
        np.save(root / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (root / "song.json").write_text(json.dumps({"no": "07", "bpm": 120.0, "beat0": 0, "bars": 8,
                                                "sections": [{"label": "hook", "start_bar": 4, "end_bar": 8}]}))
    early = WORD_AT / RATE - 0.09               # the speech model puts a word a little early or late
    (root / "work" / "words_ab.json").write_text(json.dumps([{"word": " hey,", "start": early, "end": early + 0.45, "p": 0.9}]))
    quiet, full = [0] * 4, [9] * 4
    (root / "sheet.json").write_text(json.dumps({"steps": {"drums": quiet + full, "bass": quiet + full},
                                                 "sung": ["....", "....", "xxxx", "....", "....", "....", "xxx.", "...."]}))
    return root


def _bar(frame):
    return 1 + frame / BAR


def test_each_sound_is_found_on_its_attack_to_a_hundredth_of_a_beat_or_so(folder):
    found = {s["kind"]: s for s in sounds.find(folder)["sounds"]}
    for kind, at in (("word", WORD_AT), ("kick", KICK_AT), ("snare", SNARE_AT), ("stab", STAB_AT), ("held", HELD_AT)):
        assert abs(found[kind]["bar"] - _bar(at)) * BAR / RATE < 0.006, (kind, found[kind])
        assert found[kind]["before_db"] <= -30
    assert found["word"]["word"] == "hey" and found["word"]["note"] == "A3" and found["word"]["part"] == "voice"
    assert found["stab"]["note"] == "A4" and found["held"]["note"] == "E4" and found["snare"]["note"] is None
    assert found["word"]["beats"] == pytest.approx(2 / 3, abs=0.08) and found["held"]["beats"] == pytest.approx(3, abs=0.2)


def test_cue_points_say_where_sections_drops_and_the_voice_are(folder):
    assert [(c["bar"], c["what"].split()[0].rstrip(":")) for c in sounds.find(folder)["cues"]] == [
        (2, "last"), (5, "hook"), (5, "drop"), (6, "last")]


def test_the_text_is_measured_again_after_the_grid_is_put_right(folder):
    before = sounds.text(folder)
    assert 'word "hey": part voice, bar 3.2' in before and "CUE POINTS: bar 2" in before
    record = json.loads((folder / "song.json").read_text())
    (folder / "song.json").write_text(json.dumps({**record, "beat0": BEAT}))
    assert 'word "hey": part voice, bar 3.0' in sounds.text(folder) or "bar 2.9" in sounds.text(folder)
    (folder / "song.json").write_text(json.dumps(record))


def test_exposed_notes_bare_voice_and_drum_breaks_are_listed_with_how_cleanly_they_separate(tmp_path):
    root = tmp_path / "09"
    root.mkdir()
    n = 8 * BAR
    parts = {p: np.zeros(n) for p in ("drums", "bass", "vocals", "other")}
    hit = np.arange(int(0.15 * RATE)) / RATE
    for k in range(8):                                           # bars 3 and 4: drums alone
        i = 2 * BAR + k * BEAT
        parts["drums"][i:i + len(hit)] = 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.04)
    parts["vocals"][5 * BAR:5 * BAR + 2 * RATE] = _tone(440, 2 * RATE)          # bar 6: the voice alone
    parts["bass"][BAR:BAR + BEAT] = _tone(110, BEAT)                            # bar 2: one bass note
    parts["mix"] = sum(parts.values())
    parts |= three(parts)
    for name, x in parts.items():
        np.save(root / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (root / "song.json").write_text(json.dumps({"no": "09", "bpm": 120.0, "beat0": 0, "bars": 8}))
    found = {s["kind"]: s for s in sounds.find(root)["sounds"]}
    assert found["note"]["note"] == "A2" and found["note"]["part"] == "beat" and abs(found["note"]["bar"] - 2) < 0.01
    assert found["bare voice"]["bar"] == pytest.approx(6, abs=0.06) and found["bare voice"]["others_db"] <= -12
    assert found["drum break"]["bar"] == 3 and found["drum break"]["beats"] == 8 and found["drum break"]["others_db"] <= -15
    said = sounds.text(root)
    assert "looked for and not found clean enough:" in said and "word" in said.split("not found clean enough:")[1]
