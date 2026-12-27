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
        out[at:at + len(t)] = 0.06 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 20) * np.minimum(t / 0.02, 1) * np.clip((0.15 - t) / 0.05, 0, 1)    # no click
    return np.repeat(out[:, None], 2, axis=1)


def test_what_is_missing_is_raised_under_the_peak_and_nothing_changes_between_the_hits():
    beat = _weak_kick()
    audio = _sub() + beat
    before = beat_layer.kick_reading(audio, RATE, _kicks(), BEAT)
    assert beat_layer.kick_missing(before) == ["attack", "low end"]
    out, report = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT, beat=beat)
    assert report["reached"] and all(report["after"][p] >= beat_layer.CLEAR_KICK_TARGET_DB[p] - 0.1 for p in report["fixed"])
    assert np.abs(out).max() <= max(np.abs(audio).max(), beat_layer.CEILING) + 1e-6
    touched = np.zeros(len(audio), bool)
    for at in _kicks():
        touched[max(at - int(0.006 * RATE), 0):at + int(0.17 * RATE)] = True
    assert np.array_equal(out[~touched], audio[~touched]) and not np.array_equal(out, audio)


def test_only_the_missing_part_is_touched():
    audio = _sub(0.1) + _weak_kick() * 5                       # the low end stands out, the attack does not
    assert beat_layer.kick_missing(beat_layer.kick_reading(audio, RATE, _kicks(), BEAT)) == ["attack"]
    out, report = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT)
    assert report["fixed"] == ["attack"] and report["reached"]
    low = beat_layer._band_of((out - audio).mean(axis=1), RATE, (40.0, 110.0))
    assert np.abs(low).max() < 0.01                            # no dip and no body
    assert beat_layer.clear_kick(out, RATE, _kicks(), BEAT)[0] is out          # nothing missing: left as it is


def test_the_added_attack_starts_on_the_grid_and_shows_above_the_sub():
    audio = _sub()
    out, _ = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT, fix=["attack"])
    high = np.abs(beat_layer._band_of((out - audio).mean(axis=1), RATE, (1500.0, 5000.0)))
    for at in _kicks()[1:]:
        near = high[at - BEAT // 2:at + BEAT // 2]
        first = np.argmax(near > 0.3 * near.max()) - BEAT // 2
        assert abs(first) <= int(0.002 * RATE)


def test_a_target_that_cannot_be_met_is_reported_and_the_peak_still_holds():
    audio = _sub(0.89)
    out, report = beat_layer.clear_kick(audio, RATE, _kicks(), BEAT, fix=["low end"], target={"low end": 30.0})
    assert not report["reached"] and np.abs(out).max() <= beat_layer.CEILING + 1e-3
    assert beat_layer.clear_kick(audio, RATE, _kicks()[:1], BEAT)[0] is audio          # one hit cannot be measured


def _song(drums_level):
    mix = _sub()
    stems = {n: np.zeros_like(mix) for n in ("vocals", "other")}
    stems.update(bass=mix.copy(), drums=mix * drums_level)
    return Song(mix=mix, stems=stems, bpm=120.0, beat0=0, bars=BARS, rate=RATE)


def _groove(verse=()):
    beat = _weak_kick()
    return Groove(audio=_sub() + beat, n_bars=BARS, entry_bar=0, source="stems", window_bar=0, window_bars=4,
                  layers={"beat": beat}, report={"verse_needs_beat_bars": list(verse)})


def _attempt(song, groove):
    return {"groove": groove, "laid": groove, "shape": "auto", "level_db": 0.0,
            "kick": groove_build.kick_reading(song, groove, groove, song)}


@pytest.mark.parametrize("drums_level, offered", [(0.0, True), (0.001, True), (0.5, False)])
def test_offered_for_a_weak_made_kick_and_never_for_a_song_with_drums(drums_level, offered):
    song = _song(drums_level)
    rebuild = object.__new__(groove_build.Rebuilder)
    rebuild.song, rebuild.loop = song, None
    planned = rebuild.plan("clear_kick", _attempt(song, _groove()))
    assert (planned is not None) == offered
    if offered:
        clearer = planned[0]()
        assert clearer.report["clear_kick"] and rebuild.plan("clear_kick", _attempt(song, clearer)) is None


def test_intro_and_verse_are_judged_and_mended_apart():
    song, groove = _song(0.0), _groove(verse=range(BARS))
    reading = groove_build.kick_reading(song, groove, groove, song)        # the verse here is the bare sub
    assert set(groove_build._weak_parts(reading)) == {"intro", "verse"} and reading["beats"] == [1, 3]
    laid, sounding = groove_build._with_clear_kick(song, groove, groove, song, [])
    assert all(r["reached"] for r in laid.report["kick_made_clear"].values())
    assert np.allclose(laid.audio - laid.layers["beat"], _sub(), atol=1e-5)          # the layers still add up
    assert not np.array_equal(sounding.mix, song.mix) and np.allclose(sounding.stems["drums"], sounding.mix - song.mix, atol=1e-5)


def test_the_facts_say_which_is_missing_and_nothing_that_names_the_song():
    song = _song(0.0)
    song.report.update(title="secret", artist="secret")
    edit = type("E", (), {"bpm": 120.0, "intro_bars": BARS})()
    facts = groove_build.song_facts(song, {"edit": edit, **_attempt(song, _groove())}, [])
    assert facts["the song's own drums"].startswith("none") and "secret" not in str(facts)
    assert facts["made kick in the intro"].startswith("on beats 1, 3; attack ")
    assert "missing: the attack and the low end" in facts["made kick in the intro"]


@pytest.mark.parametrize("flags, heard", [([], False), (["--owner-heard"], True)])
def test_the_exam_says_the_owner_has_heard_only_when_told(monkeypatch, tmp_path, flags, heard, capsys):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).parents[1] / "tools/qa/decide_exam.py"
    spec = importlib.util.spec_from_file_location("decide_exam", path)
    exam = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exam)
    seen = {}
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: seen.update(kw) or {"status": "ok"})
    exam.main(["a.mp3", str(tmp_path), str(tmp_path), *flags])
    assert seen["owner_heard"] is heard and seen["listen"] is False and seen["decide"]
    assert '"status": "ok"' in capsys.readouterr().out


def test_the_facts_name_a_doubled_opening_an_unconfirmed_phrase_and_unjudged_checks():
    groove = _groove()
    groove.report = {"segments": [[0, 1, "open"], [0, 3, "open"], [0, 1, "open"], [0, 3, "lead"]], "phrase_ok": False}
    checks = [type("C", (), {"name": n, "judged": j, "passed": True, "advisory": False})()
              for n, j in (("switch_timing", False), ("intro_phrase", True))]
    facts = groove_build.bar_facts({"groove": groove, "checks": checks})
    assert facts["the intro bars are made of song bars"].startswith("1, 1, 2, 3, 1, 1, 2, 3 (3 different bars in 8")
    assert "bar 1 played twice in a row" in facts["the intro bars are made of song bars"]
    assert "in step" in facts["phrase"] and facts["the loop stage's rougher phrase reading"] == "does not agree"
    assert facts["could not be measured (neither a pass nor a fault)"] == "switch_timing"
    assert "another window" in facts["note"]
    groove.report = {"segments": [[4, 4, "stems"], [4, 4, "stems"]], "phrase_ok": True}
    assert "note" not in groove_build.bar_facts({"groove": groove, "checks": checks[1:]})


def test_the_melody_fact_and_its_two_actions_reach_the_model():
    from djai.lean import decide
    song = _song(0.5)                                           # with drums of its own: no made-kick lines
    edit = type("E", (), {"bpm": 120.0, "intro_bars": BARS})()
    best = {"edit": edit, **_attempt(song, _groove()), "room": {"middle_db": -6.4, "after_db": -9.5, "limit_db": -13.4}}
    facts = groove_build.song_facts(song, best, [])
    assert facts["melody between the hits"].startswith("-6.4 dB before thinning, -9.5 dB now")
    assert not any(k.startswith("made kick") for k in facts)
    assert {"thin_melody_more", "thin_melody_less"} <= set(decide.DOES)
