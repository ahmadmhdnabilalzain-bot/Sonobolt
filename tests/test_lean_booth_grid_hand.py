"""The grid put right by hand (SONOBOLT-VS-PRO: type a BPM, several anchors, a lock), on made click tracks."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean.booth import deck, dj, workshop

RATE = 44100
BEAT = 0.5                                          # 120 BPM


def _clicks(times, seconds):
    x = np.zeros((int(seconds * RATE), 2), np.int16)
    for t in times:
        i = int(round(t * RATE))
        x[i:i + 200] = 20000
    return x


def _onsets(x):
    loud = np.abs(x[:, 0].astype(int)) > 8000
    return np.flatnonzero(loud & ~np.r_[False, loud[:-1]]) / RATE


# bars 1-4 sit on 120 BPM; from bar 5 the music runs 1 % slow, so the grid drifts off it
TRUE = [k * BEAT for k in range(16)] + [16 * BEAT + k * BEAT * 1.01 for k in range(32)]


def _folder(root, times=TRUE, seconds=30.0):
    root.mkdir()
    audio = _clicks(times, seconds)
    for name in ("mix", "instrumental", "beat_bass", "drums", "bass", "vocals", "other"):
        np.save(root / f"{name}.npy", audio)
    (root / "song.json").write_text(json.dumps({"no": "01", "bpm": 120.0, "beat0": 0, "bars": 14, "scale": 1 / 32767,
                                                "sections": [{"label": "verse", "start_bar": 4, "end_bar": 8}],
                                                "bar_check": {"bars": 14, "off": [{"bar": 9, "off_ms": 80}]}}))
    (root / "words.json").write_text(json.dumps([{"start": TRUE[32], "end": TRUE[32] + 0.3, "word": "x", "p": 1.0}]))
    (root / "sounds.json").write_text("{}")
    return root


def _off_grid(folder, beats):
    record = json.loads((folder / "song.json").read_text())
    got = _onsets(np.load(folder / "mix.npy"))[:beats]
    grid = record["beat0"] / RATE + np.arange(beats) * 60 / record["bpm"]
    return 1000 * np.abs(got - grid[: len(got)]).max()


def test_a_typed_bpm_sets_the_grid_and_leaves_the_audio(tmp_path):
    folder = _folder(tmp_path / "01")
    audio = (folder / "mix.npy").read_bytes()
    out = deck.fix(folder, bpm=118.5)
    assert out["bpm"] == 118.5 and (folder / "mix.npy").read_bytes() == audio and "bar_check" not in out
    for wrong in ({"bpm": 20}, {"bpm": 120, "tempo": "half"}):
        with pytest.raises(ValueError):
            deck.fix(folder, **wrong)


def test_pins_stretch_the_music_onto_one_tempo_and_can_be_taken_back(tmp_path):
    folder = _folder(tmp_path / "01")
    before = (folder / "mix.npy").read_bytes()
    assert _off_grid(folder, 48) > 100                        # it drifts
    # bar 5 starts where the made grid says; bar 13's music really comes at what that grid calls bar 13.08
    out = deck.fix(folder, anchors=[[5, 5.0], [13, 13.08]])
    assert _off_grid(folder, 48) < 6 and out["anchors"] == [[5.0, 5.0], [13.0, 13.08]] and "bar_check" not in out
    words = json.loads((folder / "words.json").read_text())
    assert words[0]["start"] == pytest.approx(16.0, abs=0.01)          # the word stayed on its click, now on the grid
    assert not (folder / "sounds.json").exists() and (folder / "mix.asmade.npy").is_file()
    back = deck.fix(folder, anchors=[])
    assert (folder / "mix.npy").read_bytes() == before and "anchors" not in back and not list(folder.glob("*.asmade.npy"))
    assert json.loads((folder / "words.json").read_text())[0]["start"] == pytest.approx(TRUE[32], abs=0.002)


@pytest.mark.parametrize("pins", [[[5, 5], [5, 9]], [[5, 5], [9, 4]], [[0, 1]], [[1, 1], [9, 3]], [[1, 1]] * 40])
def test_a_pin_that_cannot_be_right_is_refused_and_nothing_is_touched(tmp_path, pins):
    folder = _folder(tmp_path / "01")
    before = (folder / "mix.npy").read_bytes()
    with pytest.raises(ValueError):
        deck.fix(folder, anchors=pins)
    assert (folder / "mix.npy").read_bytes() == before


def test_a_locked_grid_is_not_changed_or_made_again(tmp_path):
    folder = _folder(tmp_path / "01")
    assert deck.fix(folder, lock=True)["locked"]
    for change in ({"shift_beats": 1}, {"bpm": 119}, {"anchors": [[5, 5]]}):
        with pytest.raises(ValueError, match="locked"):
            deck.fix(folder, **change)
    with pytest.raises(ValueError, match="locked"):
        deck.make(tmp_path / "nothing.wav", tmp_path / "stems", tmp_path, "01")
    deck.main(["fix", str(folder), "--unlock"])
    assert "locked" not in json.loads((folder / "song.json").read_text())
    assert deck.fix(folder, shift_beats=1)["beat0"] == RATE // 2


def test_the_dj_asks_for_a_grid_put_right_and_for_the_waveform(tmp_path):
    folder = _folder(tmp_path / "01")
    deck.fix(folder, lock=True)
    said = workshop.make([{"grid": "01", "as": "pinned", "anchors": [[5, 5.0], [13, 13.08]]},
                          {"grid": "01", "as": "typed", "bpm": 119.5}, {"look": "01", "from": 1, "to": 4}], tmp_path)
    assert "made pinned" in said and "made typed: song 01 with its grid moved, 119.5 BPM" in said
    assert _off_grid(tmp_path / "pinned", 48) < 6 and _off_grid(folder, 48) > 100        # his copy; the locked one stays
    assert "SONG 01, sixteenths" in said and "\n4 | " in said
    refused = workshop.make([{"look": "01", "from": 1, "to": 60}, {"look": "nobody", "from": 1}], tmp_path)
    assert refused.count("NOT MADE") == 2
    assert dj.read('{"make": [{"look": "01", "from": 1}]}') == {"make": [{"look": "01", "from": 1}]}
    assert "waveform of a few bars" in workshop.manual() and '"anchors"' in workshop.manual()


def test_no_rubber_band_key_frame_is_written_on_the_first_sample(monkeypatch):
    """A pin on frame 0 makes Rubber Band move the whole piece; a song whose first bar starts the file pins it there."""
    from djai.lean import one_tempo

    pins = []
    monkeypatch.setattr(one_tempo, "keyframe_stretch", lambda x, frames, rate, n_out: pins.extend(frames) or np.zeros((n_out, 2), np.float32))
    x = np.ones((400000, 2), np.float32)
    deck._warp(x, [0.0, 100000.0, 200000.0], [0.0, 104000.0, 200000.0], 400000)          # beat 1 on the first sample
    deck._warp(x, [2000.0, 100000.0], [-50.0, 104000.0], 400000)                          # a bar put before the file's start
    assert pins and all(a > 0 and b > 0 for a, b in pins)
