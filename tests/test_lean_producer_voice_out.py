"""The singer as a finished remix puts it out (``producer.voice_out``), on made signals."""
from __future__ import annotations

import shutil

import numpy as np
import pytest
from test_lean_producer_voice import R, song, tone

from djai.lean.producer import voice_out

needs_rubberband = pytest.mark.skipif(not shutil.which("rubberband"), reason="the rubberband tool is not here")


def _stereo(mono: np.ndarray) -> np.ndarray:
    return np.stack((mono, mono), 1).astype(np.float32)


def _noise(seconds: float, level: float, seed: int = 0) -> np.ndarray:
    return _stereo(level * np.random.default_rng(seed).standard_normal(int(seconds * R)))


def test_the_index_falls_as_the_rest_grows_over_the_voice():
    voice = _noise(3, 0.1, 1)
    quiet, even, loud = (voice_out.clarity(voice, voice * g) for g in (10 ** (-20 / 20), 1.0, 10 ** (20 / 20)))
    assert quiet > 0.98 and abs(even - 0.5) < 0.02 and loud < 0.02
    assert voice_out.clarity(np.zeros_like(voice), voice) is None


def test_louder_s_sounds_are_read_against_the_vowels():
    vowel = tone(1.0, 220)[:, 0] + 0.5 * tone(1.0, 660)[:, 0]
    hiss = np.random.default_rng(2).standard_normal(R // 4) * 0.05
    from scipy.signal import butter, sosfiltfilt

    hiss = sosfiltfilt(butter(4, [5500, 8500], "bandpass", fs=R, output="sos"), hiss)
    line = lambda g: _stereo(np.concatenate((vowel, g * hiss, vowel)))
    assert abs(voice_out.sibilance(line(2.0)) - voice_out.sibilance(line(1.0)) - 6.0) < 0.7


def test_a_voice_that_starts_or_stops_dead_is_found():
    x = _stereo(np.concatenate((np.zeros(R // 2), tone(1.0, 300)[:, 0], np.zeros(R // 2))))
    assert len(voice_out.hard_edges(x)) <= 1                                  # ``tone`` fades its ends
    y = _stereo(np.concatenate((np.zeros(R // 2), 0.3 * np.sin(2 * np.pi * 300 * np.arange(R) / R + 1.2), np.zeros(R // 2))))
    found = voice_out.hard_edges(y)
    assert len(found) == 2 and abs(found[0] - R // 2) < 300 and abs(found[1] - 3 * R // 2) < 300


def test_the_worst_places_come_first_and_name_whose_hand_mends_them():
    def row(bar, **more):
        return {"remix": [bar, bar + 2], "song": [bar, bar + 2], "clear": 0.7, "was": 0.72, "s_rise": 0.0, "s_over": -3.0, "echo": -30.0,
                "breath": 0, "edge": 0, "phrase": None, "section": "verse 1", "chopped": False, "seconds": 3.0, **more}

    rows = [row(1), row(3, clear=0.2, section="chorus 1"), row(4, clear=0.3, section="chorus 1"), row(5, s_rise=6.0), row(7, echo=-6.0),
            row(9, phrase=False), row(11, breath=1), row(13, clear=0.1, chopped=True, section="drop 1"),
            row(15, clear=0.1, seconds=0.3, section="drop 1"), row(17, clear=0.47, section="verse 2")]
    found = voice_out.worst(rows)
    assert [w["what"] for w in found] == ["clear", "echo", "phrase"] and found[0]["hand"].startswith("mix") and found[0]["fault"]
    assert voice_out.faults_of(row(1)) == [] and voice_out.faults_of(row(1, s_rise=4.5)) == []
    assert voice_out.faults_of(row(1, s_rise=8.0))[0][0] >= 1 > voice_out.faults_of(row(1, s_rise=6.0))[0][0]
    assert voice_out.faults_of(row(1, s_over=2.0, s_rise=2.0))[0][1] == "s_over"
    assert voice_out.faults_of(row(1, s_over=6.0, s_rise=0.4)) == []          # as sharp as the song itself: none of ours
    assert voice_out.faults_of(row(1, s_over=2.0, s_rise=None))[0][1] == "s_over"      # nothing to hold it against
    assert [(w[1], w[0] >= 1) for w in voice_out.unclear(rows)] == [("clear", True), ("clear", False)]     # a chop and a short place say nothing
    said = voice_out.table(rows)
    assert said.startswith("10 lines.") and "1. FAULT, remix bar 3" in said and "clear 1+1" in said


def test_a_long_line_of_a_finished_voice_is_cut_at_pauses_and_after_eight_bars():
    t = np.arange(40 * R) / R
    x = 0.2 * np.sin(2 * np.pi * 220 * t)
    x[int(10 * R):int(10.4 * R)] = 0
    got = voice_out.lines_of(_stereo(x), bpm=120)                                       # 8 bars are 16 s
    assert got[0] == (0, pytest.approx(10 * R, abs=2000)) and all(b - a <= 16.05 * R for a, b in got) and len(got) == 4


@needs_rubberband
def test_a_score_is_measured_line_by_line_and_a_loud_beat_is_named():
    s = song(bpm=120, bars=12, notes=[(2, 1, 2.0, 262), (2, 3, 1.5, 294), (6, 1, 2.0, 330), (6, 3, 1.5, 262)])
    s.audio["instrumental"] = _noise(len(s.audio["mix"]) / R, 0.002, 3)[:len(s.audio["mix"])]

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []
        rate, bpm, bars, parts, cents, groove = R, 120.0, 12, ["voice"], 0, None

        def facts(self):
            return {"bars": 12, "parts": ["voice"], "tunes": []}

        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            from djai.lean.producer import voice

            return voice.take(self.song, part, a, b, bpm, stretch, pitch)

    takes = [{"take": [1.75, 4], "at": 5.75}, {"take": [5.75, 8], "at": 9.75}]
    score = {"bpm": 120, "bars": 16, "sections": [{"name": "v", "kind": "verse", "from": 1, "to": 9, "energy": 0.5},
                                                 {"name": "d", "kind": "drop", "from": 9, "to": 17, "energy": 1}],
             "tracks": [{"name": "voice", "part": "voice", "play": takes},
                        {"name": "kick", "sound": "kick.house", "play": [{"pattern": "X...x...x...x...", "from": 5, "to": 9}]},
                        {"name": "noise", "sound": "hat.closed", "level": 12, "play": [{"pattern": "x" * 16, "from": 9, "to": 13}]}]}
    rows = voice_out.measure(score, Material())
    from djai.lean.producer.render import render

    got = voice_out.over_words(score, Material(), 9.5, 12)
    assert got["tracks"][0][0] == "noise" and got["tracks"][0][2] > got["index"] and got["band"][0] >= 2000
    assert voice_out.measure(score, Material(), render(score, Material())) == rows
    assert len(rows) >= 2 and all(0 <= r["clear"] <= 1 for r in rows)
    first, second = rows[0], rows[-1]
    assert second["clear"] < first["clear"] and second["phrase"] is True and first["phrase"] is None
    assert voice_out.table(rows).startswith(f"{len(rows)} lines.")
    assert all(r["section"] in ("v", "d") and r["chopped"] is False and r["seconds"] > 0 for r in rows)


def test_one_command_reads_a_finished_file_with_its_parts(tmp_path, capsys):
    import json

    import soundfile as sf

    gap = np.zeros(R // 2)
    say = lambda hz: tone(1.0, hz)[:, 0]
    sung = _stereo(np.concatenate((gap, say(262), gap, say(330), gap)))
    beat = _noise(len(sung) / R, 0.02, 4)[:len(sung)]
    mix = sung + beat
    mix[int(2 * R):] += 5 * beat[int(2 * R):]                                        # the second line is buried
    for name, x in (("mix", mix), ("voice", sung), ("ov", sung), ("or", beat)):
        sf.write(tmp_path / f"{name}.wav", x, R, subtype="FLOAT")
    (tmp_path / "places.json").write_text(json.dumps([[0.5, 1.5, 0.5, 1.5], [2.0, 3.0, 2.0, 3.0]]))
    assert voice_out.main(["--finished", str(tmp_path / "mix.wav"), "--voice", str(tmp_path / "voice.wav"), "--original-voice",
                           str(tmp_path / "ov.wav"), "--original-rest", str(tmp_path / "or.wav"), "--places", str(tmp_path / "places.json"),
                           "--json", str(tmp_path / "rows.json")]) == 0
    rows = json.loads((tmp_path / "rows.json").read_text())
    assert len(rows) == 2 and rows[1]["clear"] < rows[0]["clear"] - 0.1 and rows[1]["was"] > rows[1]["clear"] + 0.1
    said = capsys.readouterr().out
    assert said.startswith("2 lines.") and "Faults+remarks: clear" in said and "not read without a score" in said
    assert voice_out.main([]) == 2


def test_a_cut_on_a_words_first_sound_is_not_one_through_singing():
    quiet = np.ones(200, bool)
    quiet[50:150] = False                                                      # singing from frame 50 * 441 to 150 * 441
    assert not voice_out.through_singing(quiet, 50 * 441) and not voice_out.through_singing(quiet, 150 * 441)
    assert voice_out.through_singing(quiet, 100 * 441) and not voice_out.through_singing(quiet, 20 * 441)



def test_a_takes_bad_end_is_counted_against_the_line_it_cuts_and_no_other():
    s = song(bpm=120, bars=12, notes=[(6, 1, 1.0, 262), (7, 1, 3.0, 294)])

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []
        rate, bpm, bars, parts, cents, groove = R, 120.0, 12, ["voice"], 0, None

        def facts(self):
            return {"bars": 12, "parts": ["voice"], "tunes": []}

        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            from djai.lean.producer import voice

            return voice.take(self.song, part, a, b, bpm, stretch, pitch)

    score = {"bpm": 120, "bars": 16, "sections": [{"name": "d", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
             "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [5.75, 7.25], "at": 1}]}]}      # ends inside the second note
    rows = voice_out.measure(score, Material())
    assert [row["phrase"] for row in rows] == [True, False]


def test_a_loop_that_repeats_its_breath_is_no_breath_heard_twice():
    s = song(bpm=120, bars=12, notes=[(6, 1, 1.0, 262), (6, 3.5, 1.5, 294)])
    rng = np.random.default_rng(1)
    at = int(s.at(6) + 1.5 * 0.5 * R)                                                   # a breath between its two notes
    breath = (0.012 * rng.standard_normal(int(0.25 * R)) * np.hanning(int(0.25 * R))).astype(np.float32)
    s.audio["vocals"][at:at + len(breath)] += breath[:, None]

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []
        rate, bpm, bars, parts, cents, groove = R, 120.0, 12, ["voice"], 0, None

        def facts(self):
            return {"bars": 12, "parts": ["voice"], "tunes": []}

        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            from djai.lean.producer import voice

            return voice.take(self.song, part, a, b, bpm, stretch, pitch)

    from djai.lean.producer import voice

    assert voice.breaths(voice._kept(s, "voice")[0])                                    # the made breath is read as one
    score = {"bpm": 120, "bars": 16, "sections": [{"name": "v", "kind": "verse", "from": 1, "to": 17, "energy": 1}],
             "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [6, 7], "at": 1}, {"take": [6, 7], "at": 2}]}]}
    assert [row["breath"] for row in voice_out.measure(score, Material())] == [0] * len(voice_out.measure(score, Material()))


def test_two_takes_of_him_at_once_are_named_and_not_laid_at_the_chain():
    def row(track, at, remix, song, **more):
        return {"track": track, "at": at, "take": song, "remix": remix, "song": song, "s_rise": 9.0, "s_over": -9.0, "echo": None,
                "breath": 0, "edge": 0, "phrase": None, **more}

    rows = [row("drops", 85, [89, 91], [58, 60]), row("again", 88, [89, 90], [114, 115]),     # other words at once
            row("drops", 93, [97, 99], [60, 62]), row("under", 93, [97, 99], [60, 62]),      # the same words together: a double
            row("drops", 101, [105, 106], [70, 71])]
    voice_out.mark_doubled(rows)
    assert [r["doubled"] for r in rows] == [True, True, False, False, False]
    said = voice_out.worst(rows[:1])[0]
    assert "two takes" in said["said"] and said["hand"].startswith("who wrote the takes") and said["what"] == "s_rise"
    assert voice_out.worst(rows[4:])[0]["hand"].startswith("voice chain")


def test_a_start_just_before_its_own_syllable_is_not_a_cut_through_singing():
    s = song(bpm=120, bars=12, notes=[(5, 4, 1.14, 330), (6, 1.1, 1.5, 262)])       # the word before runs 50 ms past the cut

    class Material:
        song = s
        tunes: dict = {}
        sections: list = []
        rate, bpm, bars, parts, cents, groove = R, 120.0, 12, ["voice"], 0, None

        def facts(self):
            return {"bars": 12, "parts": ["voice"], "tunes": []}

        def take(self, part, a, b, bpm, stretch=1, pitch=0):
            from djai.lean.producer import voice

            return voice.take(self.song, part, a, b, bpm, stretch, pitch)

    score = {"bpm": 120, "bars": 16, "sections": [{"name": "d", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
             "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [6, 7], "at": 1}]}]}
    assert [row["phrase"] for row in voice_out.measure(score, Material())] == [True]
