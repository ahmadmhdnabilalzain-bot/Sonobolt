"""tools/analysis/synth_hard.py: each hard case is what its name says, and the labels match the audio. Offline, short songs."""
import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_analysis_synth import SR, kick_onsets, match_frac  # noqa: E402

from tools.analysis import cases  # noqa: E402
from tools.analysis import synth_hard as H  # noqa: E402

HAVE_TTS = shutil.which("espeak-ng") is not None
needs_tts = pytest.mark.skipif(not HAVE_TTS, reason="espeak-ng not installed")
BY_ID = {s.id: s for s in H.SPECS}
INSTRUMENTAL = [s for s in H.SPECS if not s.needs_tts]
ENGINE_LABELS = {"intro", "verse", "pre_chorus", "chorus", "bridge", "build", "drop", "breakdown", "instrumental", "outro"}


def short(case_id: str, **changes) -> H.Spec:
    return replace(BY_ID[case_id], unit=1, **changes)


def bars_of(song):
    """Beat times of every bar, its closing bar line included."""
    return [song.beat_times[b.first_beat: b.first_beat + b.beats + 1] for b in song.bars]


def part_alone(song, play):
    """One instrument of the song on its own: ``play(band, bar)`` for every bar with drums."""
    band = H.Band(song)
    for bar in song.bars:
        if bar.groove:
            play(band, bar)
    return band


def kick_times(song):
    return np.array([song.time(b.first_beat + pos) for b in song.bars if b.groove and H.levels_of(b)["kick"]
                     for pos, _ in H.GROOVES[b.groove](b.beats)["kick"]])


# ----------------------------------------------------------------------------------------- the set and its labels
def test_every_case_has_two_songs_with_different_tempo_and_key_and_the_splits_file_matches():
    by_case = {}
    for s in H.SPECS:
        by_case.setdefault(s.case, []).append(s)
    for case, specs in by_case.items():
        assert len(specs) >= 2, case
        assert len({s.bpm for s in specs}) == len(specs) and len({(s.tonic, s.mode) for s in specs}) == len(specs), case
        assert sum(s.split == "tune" for s in specs) == sum(s.split == "heldout" for s in specs), case
    assert len(by_case["control"]) == 4
    assert json.loads((ROOT / "tools/analysis/splits/synth_hard.json").read_text()) == H.splits()


@pytest.mark.parametrize("spec", INSTRUMENTAL, ids=lambda s: s.id)
def test_labels_follow_the_contract(spec):
    truth = cases.validate(H.truth(H.plan_song(spec)))
    beats = truth["beats"]
    assert 60 <= truth["duration_s"] <= 120 and beats[-1] < truth["duration_s"]
    assert set(truth["downbeats"]) <= set(beats) and truth["downbeats"][0] == beats[0]
    starts = [s for s, _ in truth["sections"]]
    assert starts == sorted(starts) and set(starts) <= set(truth["downbeats"])
    assert {label for _, label in truth["sections"]} <= ENGINE_LABELS
    assert truth["vocal_spans"] == [] and truth["section_labels"] == "engine" and truth["tags"] == [spec.case]
    if spec.drift:
        assert truth["bpm"] is None
    else:
        np.testing.assert_allclose(np.diff(beats), 60 / truth["bpm"], atol=2e-5)


@pytest.mark.parametrize("case_id", ["beatless_intro_01", "beatless_intro_02"])
def test_beatless_intro_has_thirty_seconds_of_pads_changing_on_the_bar(case_id):
    song = H.plan_song(BY_ID[case_id])
    first_drum_bar = next(b for b in song.bars if b.groove)
    assert song.time(first_drum_bar.first_beat) - song.time(0) >= 30.0
    intro = [H.chord_of(song.spec, b) for b in song.bars[: first_drum_bar.first_beat // 4]]
    assert all(a != b for a, b in zip(intro, intro[1:]))


def test_structural_cases_are_what_they_say():
    for case_id in ("drum_dropout_01", "drum_dropout_02"):
        bars = H.arrange(BY_ID[case_id])
        silent = [i for i, b in enumerate(bars) if not b.groove]
        assert 8 <= len(silent) <= 16 and silent == list(range(silent[0], silent[-1] + 1))
        assert 0 < silent[0] and silent[-1] < len(bars) - 1
    half = H.arrange(BY_ID["halftime_section_01"])
    assert {b.label for b in half if b.groove == "halftime"} == {"bridge"} and half[-1].groove != "halftime"
    extra = H.arrange(BY_ID["extra_beat_01"])
    odd = [i for i, b in enumerate(extra) if b.beats != 4]
    assert len(odd) == 1 and extra[odd[0]].beats == 5 and 0.3 < odd[0] / len(extra) < 0.7
    assert {b.beats for b in H.arrange(BY_ID["three_four_01"])} == {3}
    assert {b.beats for b in H.arrange(BY_ID["six_eight_01"])} == {2}
    ibi = np.diff(H.plan_song(BY_ID["tempo_drift_01"]).beat_times)
    assert np.all(np.diff(ibi) < 0) and ibi[0] / ibi[-1] == pytest.approx(1.045, abs=0.001)


# ----------------------------------------------------------------------------------------- audio matches labels
@pytest.mark.parametrize("case_id", [s.id for s in INSTRUMENTAL if s.id.endswith("_01")])
def test_kicks_in_the_audio_sit_on_the_labelled_grid(case_id):
    song = H.plan_song(short(case_id, gap_bars=8 if BY_ID[case_id].gap_bars else 0))
    stem = part_alone(song, lambda band, bar: H.play_drums(band, bar, H.levels_of(bar))).buses["kick"].arr()
    found = kick_onsets(stem.mean(axis=0))
    planned = kick_times(song)
    assert match_frac(planned, found, 0.003) == 1.0 and match_frac(found, planned, 0.003) == 1.0
    downbeats = [t[0] for bar, t in zip(song.bars, bars_of(song)) if bar.groove and H.levels_of(bar)["kick"]]
    assert match_frac(downbeats, found, 0.003) == 1.0                          # every groove here kicks on the one


def test_offbeat_bass_sounds_between_the_beats():
    song = H.plan_song(short("offbeat_bass_01"))
    stem = np.abs(part_alone(song, lambda band, bar: H.play_bass(band, bar, H.levels_of(bar), 0) if H.levels_of(bar)["bass"]
                             else None).buses["bass"].arr()).max(axis=0)
    checked = 0
    for bar, t in zip(song.bars, bars_of(song)):
        if not (bar.groove and H.levels_of(bar)["bass"]):
            continue
        for a, b in zip(t, t[1:]):
            beat = b - a
            assert stem[int((a + 0.15 * beat) * SR): int((a + 0.45 * beat) * SR)].max() == 0
            assert stem[int((a + 0.55 * beat) * SR): int((a + 0.8 * beat) * SR)].max() > 0.1
            checked += 1
    assert checked > 10


def test_swing_dembow_and_six_eight_put_hits_off_the_beat():
    def fractions(groove, part):
        return sorted({round(pos % 1, 3) for pos, _ in H.GROOVES[groove](4)[part]})

    assert fractions("swing", "hat") == [0.0, 0.667]
    assert fractions("six_eight", "hat") == [0.0, 0.333, 0.667]
    assert [pos for pos, _ in H.GROOVES["dembow"](4)["snare"]] == [0.75, 1.5, 2.75, 3.5]


def test_render_is_deterministic_and_seeded():
    spec = short("control_02")
    a, _ = H.render(H.plan_song(spec, 3))
    b, _ = H.render(H.plan_song(spec, 3))
    c, _ = H.render(H.plan_song(spec, 4))
    assert np.array_equal(a, b) and not (a.shape == c.shape and np.array_equal(a, c))
    assert np.abs(a).max() <= 1.0


# ----------------------------------------------------------------------------------------- speech
@needs_tts
@pytest.mark.parametrize("case_id", ["talk_intro_01", "voice_01"])
def test_voice_is_heard_exactly_in_the_labelled_spans(case_id):
    song = H.plan_song(short(case_id, voice_lines=2 if BY_ID[case_id].voice_lines else 0,
                             talk_lines=2 if BY_ID[case_id].talk_lines else 0))
    truth = H.truth(song)
    voice = np.abs(H.render(song)[1]["vocal"]).max(axis=0)
    assert len(truth["vocal_spans"]) == 2 and "voice" in truth["tags"]
    outside = np.ones(len(voice), bool)
    for start, end in truth["vocal_spans"]:
        i, j = int(start * SR), int(end * SR)
        assert voice[i: i + int(0.05 * SR)].max() > 0 and voice[j - int(0.05 * SR): j].max() > 0
        outside[i - 2: j + 4] = False
    assert voice[outside].max() == 0


@needs_tts
def test_the_grid_starts_after_the_talk():
    truth = H.truth(H.plan_song(BY_ID["talk_intro_02"]))
    assert truth["beats"][0] > truth["vocal_spans"][-1][1]
    assert truth["sections"][0] == [0.0, "intro"] and truth["sections"][1][0] == truth["beats"][0]
    assert 60 <= truth["duration_s"] <= 120


# ----------------------------------------------------------------------------------------- files
def test_generate_writes_loadable_cases(tmp_path):
    H.generate(tmp_path, specs=[short("control_01"), short("control_02")], limit=1, log=lambda *_: None)
    loaded = cases.load_cases(tmp_path, ["synth_hard"])
    assert [c["id"] for c in loaded] == ["control_01"] and Path(loaded[0]["audio"]).is_file()


def test_without_espeak_the_speech_songs_are_skipped_with_a_message(tmp_path, monkeypatch):
    monkeypatch.setattr(H.shutil, "which", lambda _: None)
    messages = []
    assert H.generate(tmp_path, specs=[short("voice_01")], log=messages.append) == []
    assert "espeak-ng is not installed" in messages[0] and "voice_01" in messages[0]


def test_refuses_to_write_inside_git():
    with pytest.raises(SystemExit):
        H.generate(ROOT / "synth_out")
