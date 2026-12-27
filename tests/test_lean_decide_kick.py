"""``clear_kick``: a made kick covered by the song's sub bass is made audible, and only where that is the case. Synthetic."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean import beat_layer, groove_build  # noqa: E402
from djai.lean.groove_types import Groove, Song  # noqa: E402

RATE, BEAT = 44100, 22050                     # 120 BPM
BAR, BARS = 4 * BEAT, 8


def _kicks():
    return np.arange(0, BARS * BAR, 2 * BEAT)          # beats 1 and 3


def _sub(level=0.4):
    x = (level * np.sin(2 * np.pi * 50 * np.arange(BARS * BAR) / RATE)).astype(np.float32)
    return np.repeat(x[:, None], 2, axis=1)


def _weak_kick():
    out, t = np.zeros(BARS * BAR, np.float32), np.arange(int(0.15 * RATE)) / RATE
    for at in _kicks():
        out[at:at + len(t)] = 0.06 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 20)
    return np.repeat(out[:, None], 2, axis=1)


def test_the_margin_is_reached_under_the_peak_and_nothing_changes_between_the_hits():
    beat = _weak_kick()
    audio = _sub() + beat
    out, report = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT, beat=beat)
    assert report["before_db"] < 1.5 and report["reached"] and report["after_db"] >= beat_layer.KICK_CLEAR_DB
    assert beat_layer.kick_standout_db(out, RATE, _kicks(), BEAT) == pytest.approx(report["after_db"])
    assert np.abs(out).max() <= max(np.abs(audio).max(), beat_layer.CEILING) + 1e-6
    touched = np.zeros(len(audio), bool)
    for at in _kicks():
        touched[max(at - int(0.006 * RATE), 0):at + int(0.17 * RATE)] = True
    assert np.array_equal(out[~touched], audio[~touched]) and not np.array_equal(out, audio)


def test_the_added_attack_starts_on_the_grid_and_shows_above_the_sub():
    audio = _sub()
    out, _ = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT)
    high = np.abs(beat_layer._band((out - audio).mean(axis=1), RATE, 1500.0, 5000.0))
    for at in _kicks()[1:]:
        near = high[at - BEAT // 2:at + BEAT // 2]
        first = np.argmax(near > 0.3 * near.max()) - BEAT // 2
        assert abs(first) <= int(0.002 * RATE)


def test_a_margin_that_cannot_be_met_is_reported_and_the_peak_still_holds():
    audio = _sub(0.89)
    out, report = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT, margin_db=30.0)
    assert not report["reached"] and report["after_db"] < 30.0 and np.abs(out).max() <= beat_layer.CEILING + 1e-3
    assert beat_layer.clear_kick(audio, RATE, _kicks()[:1], BEAT)[0] is audio          # one hit cannot be measured


def _song(drums_level):
    mix = _sub()
    stems = {n: np.zeros_like(mix) for n in ("vocals", "other")}
    stems.update(bass=mix.copy(), drums=mix * drums_level)
    return Song(mix=mix, stems=stems, bpm=120.0, beat0=0, bars=BARS, rate=RATE)


def _laid():
    beat = _weak_kick()
    return Groove(audio=_sub() + beat, n_bars=BARS, entry_bar=0, source="stems", window_bar=0, window_bars=4,
                  layers={"beat": beat}, report={})


@pytest.mark.parametrize("drums_level, offered", [(0.0, True), (0.001, True), (0.5, False)])
def test_offered_for_a_masked_made_kick_and_never_for_a_song_with_drums(drums_level, offered):
    song = _song(drums_level)
    rebuild = object.__new__(groove_build.Rebuilder)
    rebuild.song, rebuild.loop = song, None
    current = {"groove": _laid(), "laid": _laid(), "shape": "auto", "level_db": 0.0}
    planned = rebuild.plan("clear_kick", current)
    assert (planned is not None) == offered
    if offered:
        clearer = planned[0]()
        assert clearer.report["clear_kick"] and rebuild.plan("clear_kick", {**current, "groove": clearer}) is None
        made = groove_build._with_clear_kick(_laid(), song, [])
        assert made.report["kick_made_clear"]["reached"]
        assert np.allclose(made.audio - made.layers["beat"], _sub(), atol=1e-5)      # the layers still add up
        assert not groove_build._masked_kick(song, made)


def test_the_facts_say_what_code_knows_of_the_drums_and_nothing_that_names_the_song():
    song = _song(0.0)
    song.report.update(title="secret", artist="secret")
    edit = type("E", (), {"bpm": 120.0, "intro_bars": BARS})()
    facts = groove_build.song_facts(song, {"edit": edit, "groove": _laid(), "laid": _laid()}, [])
    assert facts["the song's own drums"].startswith("none") and "kick on beats 1, 3" in facts["made beat"]
    assert "low end on the kick over between kicks" in facts and "secret" not in str(facts)


@pytest.mark.parametrize("flags, sends", [([], False), (["--send-alternatives"], True)])
def test_the_exam_sends_another_version_of_a_song_only_when_told(monkeypatch, tmp_path, flags, sends, capsys):
    import importlib.util
    from pathlib import Path

    from djai.lean import decide

    path = Path(__file__).parents[1] / "tools/qa/decide_exam.py"
    spec = importlib.util.spec_from_file_location("decide_exam", path)
    exam = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exam)
    sent = []
    monkeypatch.setattr(groove_build, "compare_edits", lambda one, two: sent.append(1) or decide.Choice("same"))

    def build(song, stems, out, **kw):
        assert kw["listen"] is False and kw["decide"]
        try:
            groove_build.compare_edits({}, {})
        except decide.NotHeard:
            pass
        return {"status": "ok"}

    monkeypatch.setattr(groove_build, "build_song", build)
    exam.main(["a.mp3", str(tmp_path), str(tmp_path), *flags])
    assert bool(sent) == sends and '"status": "ok"' in capsys.readouterr().out
