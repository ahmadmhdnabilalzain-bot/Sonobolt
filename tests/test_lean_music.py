"""Music understanding: synthetic audio with known chords, keys and melodies.

These tests establish the decoder logic on clean synthetic tones; they say nothing about quality on
real songs (measured separately by djai.lean.music.validate)."""
import json
import sys

import numpy as np
import pytest
import soundfile as sf

from djai.lean.music import analyze_track, chords as ch, clash, from_audio, hook as hk, melody as mel, passage
from djai.lean.music.__main__ import main as cli_main
from djai.lean.music.track import SR, Track, beat_positions

BPM = 120.0
BEAT = 60.0 / BPM
BPB = 4
PCS = dict(zip(ch.ROOTS, range(12)))


def tone(midi: float, dur: float, partials: int = 5) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = 440.0 * 2 ** ((midi - 69) / 12)
    y = sum(0.6 ** (h - 1) * np.sin(2 * np.pi * f * h * t) for h in range(1, partials + 1))
    env = np.minimum(1.0, np.minimum(t, dur - t) / 0.01)
    return y * env


def chord_audio(name: str, dur: float) -> tuple[np.ndarray, np.ndarray]:
    """(treble, bass) of a chord named as in chords.chord_name, in root position."""
    root = next(r for r in sorted(ch.ROOTS, key=len, reverse=True) if name.startswith(r))
    q = ch.QUALITIES[name[len(root):]]
    pc = PCS[root]
    treble = sum(tone(60 + pc + i, dur) for i in q) / len(q)
    return treble, tone(36 + pc, dur, partials=3)


def progression(names: list[str], beats_each: int = BPB) -> tuple[np.ndarray, np.ndarray]:
    parts = [chord_audio(n, beats_each * BEAT) for n in names]
    return np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])


def decode(names: list[str], beats_each: int = BPB) -> tuple[list[str], dict, dict, np.ndarray]:
    treble, bass = progression(names, beats_each)
    n_beats = len(names) * beats_each
    beats = np.arange(n_beats) * BEAT
    chroma = ch.beat_chroma(treble + bass, bass, beats, n_beats * BEAT)
    dec = ch.decode_chords(chroma, np.arange(n_beats) % BPB, BPB)
    return [ch.chord_name(int(s)) for s in dec["states"]], dec, chroma, np.arange(n_beats) // BPB


class TestChords:
    def test_known_progression_is_recovered_per_beat(self):
        names = ["C", "G", "Am", "F"] * 3
        got, *_ = decode(names)
        want = [n for n in names for _ in range(BPB)]
        assert np.mean([a == b for a, b in zip(got, want)]) >= 0.9

    def test_minor_is_told_from_major_and_a_seventh_keeps_its_root_and_mode(self):
        # Only root and mode are promised: the seventh label is weak by design (see chords.py limits).
        got, *_ = decode(["Dm"] * 4 + ["G7"] * 4)
        assert got[8] == "Dm" and got[-8] in ("G", "G7")

    def test_silence_decodes_to_no_chord(self):
        treble, bass = progression(["C"] * 4)
        y = np.concatenate([treble + bass, np.zeros(len(treble))])
        beats = np.arange(32) * BEAT
        states = ch.decode_chords(ch.beat_chroma(y, None, beats, 32 * BEAT), np.arange(32) % BPB, BPB)["states"]
        assert ch.chord_name(int(states[-2])) == "N"

    def test_segments_report_confidence_in_range(self):
        _, dec, _, bars = decode(["C", "F"] * 2)
        segs = ch.chord_segments(dec["states"], dec["margin"], np.arange(16) * BEAT, 16 * BEAT, bars)
        assert [s["chord"] for s in segs][:2] == ["C", "F"]
        assert all(0.0 <= s["confidence"] <= 1.0 for s in segs)
        assert ch.bar_chords(dec["states"], bars)[:2] == ["C", "F"]

    def test_viterbi_holds_through_a_blip_but_takes_a_real_change(self):
        scores = np.array([[1, 1, 0.9, 1, 0, 0], [0, 0, 1.0, 0, 1, 1.0]], float)
        assert ch.viterbi(scores, np.full(6, 0.5)).tolist() == [0, 0, 0, 0, 1, 1]


class TestKey:
    @pytest.mark.parametrize("names,expected", [
        (["C", "F", "G", "C"] * 4, "C major"),
        (["Am", "Dm", "E7", "Am"] * 4, "A minor"),
        (["Em", "C", "D", "Em"] * 4, "E minor"),
        (["D", "G", "A7", "D"] * 4, "D major"),
    ], ids=["major", "harmonic-minor", "natural-minor", "other-major"])
    def test_tonic_and_mode(self, names, expected):
        _, dec, chroma, bars = decode(names)
        assert ch.decode_key(chroma, dec["states"], bars)["key"] == expected

    def test_relative_minor_is_not_read_as_its_major(self):
        _, dec, chroma, bars = decode(["Am", "F", "G", "Am"] * 4)
        key = ch.decode_key(chroma, dec["states"], bars)
        assert key["key"] == "A minor" and key["relative"] == "C major" and key["relative_margin"] > 0

    def test_key_change_gives_two_segments(self):
        _, dec, chroma, bars = decode(["C", "F", "G", "C"] * 8 + ["E", "A", "B", "E"] * 8)
        key = ch.decode_key(chroma, dec["states"], bars)
        assert [s["key"] for s in key["segments"]] == ["C major", "E major"]
        assert key["key_changes"] == 1 and abs(key["segments"][1]["start_bar"] - 32) <= 4


class TestMelody:
    def test_vocal_steps_follow_a_known_tune_and_rests(self):
        notes = [60, 64, 67, None, 65, 62, 60, None] * 2
        y = np.concatenate([tone(n, BEAT) if n else np.zeros(int(BEAT * SR)) for n in notes])
        beats = np.arange(len(notes)) * BEAT
        steps = mel.vocal_steps(y, SR, beats, len(y) / SR)
        for i, n in enumerate(notes):
            mid = steps[i * mel.STEPS_PER_BEAT + 1:i * mel.STEPS_PER_BEAT + 3]
            if n is None:
                assert np.isnan(mid).all()
            else:
                assert np.nanmedian(mid) == pytest.approx(n, abs=0.5)

    def test_riff_line_is_found_over_a_held_pad(self):
        line = [72, 75, 79, 77] * 16
        y = np.concatenate([tone(n, BEAT / 2) for n in line])
        pad = sum(tone(60 + i, len(y) / SR) for i in (0, 7)) * 0.5
        n = min(len(y), len(pad))
        beats = np.arange(len(line) // 2) * BEAT
        steps = mel.riff_steps(y[:n] + pad[:n], SR, beats, n / SR)
        want = np.repeat(line, mel.STEPS_PER_BEAT // 2)[:steps.size]
        assert pitch_share(steps[8:-8], want[8:-8]) >= 0.8
        riff = mel.find_riff(steps, np.arange(0, steps.size + 1, 16))
        assert riff is not None and riff["coverage_bars"] >= 8

    def test_a_drone_is_not_a_riff(self):
        assert mel.find_riff(np.full(160, 60.0), np.arange(0, 161, 16)) is None


def pitch_share(a: np.ndarray, b: np.ndarray) -> float:
    return float(mel.pitch_class_match(a, b).mean())


def song_inputs(words: bool = True) -> hk.HookInputs:
    """Verse 8 bars, chorus 8 bars, three times each: chorus repeats tune and words and is louder."""
    rng = np.random.default_rng(1)
    steps_per_bar = BPB * mel.STEPS_PER_BEAT
    chorus = np.repeat(rng.integers(60, 72, 8 * BPB), mel.STEPS_PER_BEAT).astype(float)
    melody, mix, vocal, text = [], [], [], []
    bar = 0
    for part in range(3):
        melody.append(np.repeat(rng.integers(50, 62, 8 * BPB), mel.STEPS_PER_BEAT).astype(float))
        mix += [-14.0] * 8
        vocal += [-20.0] * 8
        text += [(bar + i * 0.5, f"verse{part}word{i}") for i in range(16)]
        bar += 8
        melody.append(chorus.copy())
        mix += [-8.0] * 8
        vocal += [-12.0] * 8
        text += [(bar + i * 0.5, f"hookword{i % 6}") for i in range(16)]
        bar += 8
    times = np.arange(bar + 1) * BPB * BEAT
    return hk.HookInputs(bar_starts=np.arange(bar + 1) * steps_per_bar, bar_times=times, melody=np.concatenate(melody),
                         riff=np.full(bar * steps_per_bar, np.nan),
                         words=[{"start": b * BPB * BEAT, "word": w} for b, w in text] if words else [],
                         mix_db=np.array(mix), vocal_db=np.array(vocal), vocal_active=np.ones(bar))


class TestHook:
    PASSAGES = [(s, s + 8) for s in range(0, 48, 8)]

    def test_repeating_loud_section_scores_highest(self):
        scored = hk.score_passages(self.PASSAGES, song_inputs())
        best = max(scored, key=lambda r: r["hook_score"])
        assert best["start_bar"] in (8, 24, 40)
        assert np.mean([r["hook_score"] for r in scored if r["start_bar"] % 16]) > \
            np.mean([r["hook_score"] for r in scored if r["start_bar"] % 16 == 0]) + 15

    def test_no_words_still_scores_without_the_lyric_part(self):
        scored = hk.score_passages(self.PASSAGES, song_inputs(words=False))
        assert all(r["lyric_repeat"] == 0 for r in scored)
        assert max(scored, key=lambda r: r["hook_score"])["start_bar"] in (8, 24, 40)

    def test_scores_are_plain_numbers_in_range(self):
        for r in hk.score_passages(self.PASSAGES, song_inputs()):
            assert 0 <= r["hook_score"] <= 100
            assert all(0 <= r[k] <= 1 for k in hk.WEIGHTS)

    def test_too_short_passage_is_skipped(self):
        assert hk.score_passages([(0, 1)], song_inputs()) == []

    def test_best_lists_the_passages_that_sound_like_it(self):
        inp = song_inputs()
        best = hk.best_with_occurrences(hk.score_passages(self.PASSAGES, inp), inp)
        assert len(best["similar_passages"]) == 2

    def test_windows_come_from_the_grid_alone(self):
        assert hk.windows(16) == [(0, 8), (4, 12), (8, 16)]


def make_passage(names: list[str], silence_after: int | None = None):
    treble, bass = progression(names)
    y = treble + bass
    if silence_after is not None:
        y[int(silence_after * BPB * BEAT * SR):] = 0
    return from_audio(y, y, bass, np.arange(len(names) * BPB) * BEAT, BPB)


@pytest.fixture(scope="module")
def c_major():
    return make_passage(["C"] * 4)


class TestClash:
    def test_semitone_apart_clashes_more_than_same_chord(self, c_major):
        same = clash(c_major, make_passage(["C"] * 4))
        rub = clash(c_major, make_passage(["Db"] * 4))
        assert same["clash"] < 10 < rub["clash"] and rub["clash"] > same["clash"] + 20

    def test_fifth_and_relative_minor_rub_less_than_a_tritone(self, c_major):
        tritone = clash(c_major, make_passage(["F#"] * 4))["clash"]
        assert clash(c_major, make_passage(["G"] * 4))["clash"] < tritone
        assert clash(c_major, make_passage(["Am"] * 4))["clash"] < tritone

    def test_pitch_shift_of_b_is_measured(self, c_major):
        db = make_passage(["Db"] * 4)
        assert clash(c_major, db, b_semitones=-1)["clash"] < clash(c_major, db)["clash"] - 15

    def test_worst_bar_points_at_the_clashing_bars(self):
        a = make_passage(["C"] * 8)
        b = make_passage(["C"] * 4 + ["Db"] * 4)
        r = clash(a, b)
        assert r["worst_bar"] >= 4 and np.mean(r["per_bar"][5:]) > np.mean(r["per_bar"][:3]) + 15
        assert any("C/Db" == p for p in r["common_chord_pairs"])

    def test_silent_side_does_not_count(self):
        r = clash(make_passage(["C"] * 4), make_passage(["Db"] * 4, silence_after=2))
        assert r["beats_compared"] <= 2 * BPB + 1

    def test_common_length_only(self):
        assert len(clash(make_passage(["C"] * 4), make_passage(["G"] * 2))["per_bar"]) == 2


@pytest.fixture(scope="module")
def track_dir(tmp_path_factory):
    work = tmp_path_factory.mktemp("work")
    d = work / "tracks" / "07"
    (d / "stems" / "x").mkdir(parents=True)
    names = ["Am", "F", "C", "G"] * 4
    treble, bass = progression(names)
    n_beats = len(names) * BPB
    vocal = np.concatenate([tone(69 + (i % 4), 2 * BEAT) for i in range(n_beats // 2)])
    paths = {}
    for stem, y in {"other": treble, "bass": bass, "vocals": vocal}.items():
        sf.write(str(d / "stems" / "x" / f"{stem}.wav"), np.stack([y, y], axis=1) * 0.3, SR)
        paths[stem] = f"tracks\\07\\stems\\x\\{stem}.wav"     # as written on Windows
    bars = (np.arange(n_beats // BPB) * BPB * BEAT).tolist()
    record = {"source": {"duration_s": n_beats * BEAT}, "stems": {"paths": paths},
              "grid": {"beats": (np.arange(n_beats) * BEAT).tolist(), "bars": bars, "beats_per_bar": BPB},
              "bars": {"mix_db": [-10.0] * len(bars), "vocal_db": [-14.0] * len(bars), "vocal_active": [1] * len(bars)},
              "key": {"camelot": "8A"}}
    (d / "analysis.json").write_text(json.dumps(record))
    (d / "structure.json").write_text(json.dumps({"sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 8}, {"label": "chorus", "start_bar": 8, "end_bar": 16}]}))
    (d / "asr.json").write_text(json.dumps({"words": [{"start": 0.5 * i, "word": "zebrafish"} for i in range(40)]}))
    return d


class TestTrack:
    def test_analyze_track_end_to_end(self, track_dir):
        res = analyze_track(track_dir)
        assert res["key"]["key"] in ("A minor", "C major")
        assert res["chords"]["per_bar"][:4] == ["Am", "F", "C", "G"]
        assert res["melody"]["vocal_voiced_share"] > 0.5
        assert {r["structure_label_not_used"] for r in res["hook"]["sections"]} == {"verse", "chorus"}
        assert res["hook"]["best"] is not None and res["hook"]["best_window_no_structure"] is not None

    def test_output_holds_no_lyrics(self, track_dir):
        assert "zebrafish" not in json.dumps(analyze_track(track_dir))

    @pytest.mark.slow
    def test_labels_do_not_change_hook_scores(self, track_dir):
        before = analyze_track(track_dir)["hook"]["sections"]
        p = track_dir / "structure.json"
        original = p.read_text()
        s = json.loads(original)
        s["sections"][0]["label"], s["sections"][1]["label"] = "chorus", "verse"
        p.write_text(json.dumps(s))
        try:
            after = analyze_track(track_dir)["hook"]["sections"]
        finally:
            p.write_text(original)
        key = lambda r: (r["start_bar"], r["hook_score"])
        assert sorted(map(key, before)) == sorted(map(key, after))

    def test_passage_from_track_and_bad_bars(self, track_dir):
        p = passage(track_dir, 0, 4)
        assert ch.chord_name(int(p.states[0])) == "Am"
        assert clash(p, passage(track_dir, 0, 4))["clash"] < 15
        with pytest.raises(ValueError):
            passage(track_dir, 4, 400)

    def test_cli_writes_json_under_work_out(self, track_dir, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["music", str(track_dir)])
        cli_main()
        out = track_dir.parent.parent / "out" / "music_07.json"
        assert json.loads(out.read_text())["track"] == "07"
        assert json.loads(capsys.readouterr().out)["key"]

    def test_cli_rejects_a_directory_without_analysis(self, tmp_path, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["music", str(tmp_path)])
        with pytest.raises(SystemExit):
            cli_main()

    def test_missing_harmonic_stems_are_an_error(self, tmp_path):
        d = tmp_path / "tracks" / "01"
        d.mkdir(parents=True)
        (d / "analysis.json").write_text(json.dumps({"source": {"duration_s": 1}, "grid": {"beats": [0], "bars": [0], "beats_per_bar": 4}}))
        with pytest.raises(FileNotFoundError):
            analyze_track(d)

    def test_beat_positions_handle_a_pickup(self):
        beats = np.arange(10) * 0.5
        assert beat_positions(beats, np.array([1.0, 3.0]), 4).tolist() == [2, 3, 0, 1, 2, 3, 0, 1, 2, 3]
        assert Track.__name__ == "Track"
