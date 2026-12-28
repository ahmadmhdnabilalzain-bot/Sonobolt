"""The section finder on synthetic songs: each part has its own chords, drums and words. It shows the rules work, not
that they are right on a real song."""
from __future__ import annotations

import csv
import io

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean.analysis import section_features as features  # noqa: E402
from djai.lean.analysis import section_finder as sf  # noqa: E402
from djai.lean.analysis import section_model as model  # noqa: E402
from djai.lean.analysis import section_witnesses as witnesses  # noqa: E402

RATE, BAR = 22050, 2.0
CHORDS = {"intro": (0,), "verse": (9, 5), "pre": (2, 4), "chorus": (0, 7), "bridge": (8, 3), "outro": (0,)}
FORM = [("intro", 8), ("verse", 8), ("pre", 4), ("chorus", 8), ("verse", 8), ("pre", 4), ("chorus", 8), ("bridge", 8),
        ("chorus", 8), ("outro", 8)]
WORDS = {"pre": "hold on the night is coming closer now", "chorus": "we are dancing in the golden light tonight",
         "bridge": "somewhere far away a river remembers"}
VERSES = ["morning came and i was walking down the street", "letters that you wrote are lying on the floor"]


def _tone(midi: float, n: int, gain: float) -> np.ndarray:
    t = np.arange(n) / RATE
    return gain * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t)


def _song():
    """Audio, downbeats, words, and the true ``(start_s, label)`` parts."""
    rng = np.random.default_rng(0)
    audio, words, truth, at, verse = [], [], [], 0, 0
    for kind, bars in FORM:
        truth.append((at * BAR, kind))
        sung = kind in ("verse", "pre", "chorus", "bridge")
        text = (VERSES[verse] if kind == "verse" else WORDS.get(kind, "")).split()
        verse += kind == "verse"
        for k in range(bars):
            n = int(BAR * RATE)
            x = np.zeros(n)
            root = CHORDS[kind][k // 2 % len(CHORDS[kind])]
            loud = {"intro": 0.05, "outro": 0.05, "verse": 0.12, "pre": 0.12, "bridge": 0.1, "chorus": 0.22}[kind]
            for step in (0, 4, 7):
                x += _tone(60 + root + step, n, loud / 3)
            if kind not in ("intro", "outro"):
                x += _tone(36 + root, n, loud)
                for beat in range(4 * (2 if kind == "chorus" else 1)):
                    start = beat * n // (4 * (2 if kind == "chorus" else 1))
                    x[start:start + 900] += rng.standard_normal(900) * np.exp(-np.arange(900) / 200) * loud
            audio.append(x)
        if sung:
            step = bars * BAR / (len(text) * 2)
            for i, word in enumerate(text * 2):
                words.append({"start": at * BAR + i * step + 0.05, "end": at * BAR + (i + 1) * step, "word": word})
        at += bars
    return np.concatenate(audio).astype(np.float32), np.arange(at) * BAR, words, truth


def _label_at(parts, t):
    return next(p["label"] for p in parts if p["start_s"] <= t < p["end_s"])


@pytest.fixture(scope="module")
def song():
    return _song()


def test_only_intro_is_claimed_and_the_rest_is_a_guess_kept_apart(song):
    # the weights come from real songs: on this synthetic one verse, pre-chorus and the first chorus are not split
    audio, downbeats, words, truth = song
    parts = sf.find(audio, RATE, downbeats, words)
    at = lambda t: next(p for p in parts if p["start_s"] <= t < p["end_s"])          # noqa: E731
    assert at(3.0)["label"] == "intro" and at(truth[-1][0] + 3.0)["guess"] == "outro"
    later = [at(start + 3.0) for start, kind in truth if kind == "chorus"][1:]
    assert [p["guess"] for p in later] == ["chorus", "chorus"]
    assert {p["label"] for p in later} == {f"not_sure:{model.letter('chorus')}"}
    assert all(p["label"] == "intro" or p["label"] == f"not_sure:{model.letter(p['guess'])}" for p in parts)
    assert parts[0]["start_s"] == 0.0 and parts[-1]["end_s"] == pytest.approx(len(audio) / RATE)
    assert all(a["end_s"] == b["start_s"] for a, b in zip(parts, parts[1:]))


def test_without_words_no_verse_or_chorus_is_claimed(song):
    audio, downbeats, _, _ = song
    labels = {p["label"].split(":")[0] for p in sf.find(audio, RATE, downbeats)}
    assert not labels & {"verse", "chorus", "pre_chorus", "bridge", "instrumental"} and "not_sure" in labels


def test_the_rules_for_sung_parts():
    spans = [(0, 8), (8, 12), (12, 20), (20, 28), (28, 32), (32, 40), (40, 48), (48, 56)]
    groups = [0, 1, 2, 0, 1, 2, 3, 2]
    families = [None, 1, 2, None, 1, 2, None, 2]
    loud = [-20, -18, -12, -20, -18, -12, -16, -12]
    assert witnesses.name_sung(spans, groups, families, [True] * 8, loud) == [
        "verse", "pre_chorus", "chorus", "verse", "pre_chorus", "chorus", "bridge", "chorus"]
    # the same words over different music every time is not a chorus by these rules
    assert witnesses.name_sung([(0, 8), (8, 16)], [0, 1], [0, 0], [True, True], [-12, -12]) == [None, None]


def test_word_families_and_arabic_spellings():
    a, b, c = "أنا بحبك يا ليل الليل طويل", "انا بحبك يا ليل الليل طويل", "something else entirely said here now"
    pairs = [witnesses._bigrams(witnesses.tokens(t)) for t in (a, b, c)]
    assert witnesses._families(pairs, [True, True, True]) == [0, 0, None]


def _words(start: float, text: str, step: float = 0.4) -> list[dict]:
    return [{"start": start + i * step, "end": start + (i + 0.8) * step, "word": w} for i, w in enumerate(text.split())]


def test_a_pickup_belongs_to_the_bar_it_leads_into_and_a_pause_ends_a_line():
    bars = np.arange(9) * BAR
    lines = witnesses.sung_lines(_words(3.4, "and then we start to sing") + _words(10.1, "after a long pause"), bars)
    assert [line["bar"] for line in lines] == [2, 5]                  # 3.4 s is a pickup into the bar at 4 s
    assert lines[1]["gap"] > 1.5 and lines[0]["stop"] == 3


def test_a_line_too_long_is_cut_at_its_longest_pause():
    words = _words(0.0, "one two three four five six") + _words(2.6, "seven eight nine ten eleven twelve")
    assert [line["text"].split()[0] for line in witnesses.sung_lines(words, np.arange(9) * BAR)] == ["one", "seven"]


def test_a_block_of_lines_that_returns_marks_where_it_starts_and_stops():
    assert witnesses.alike("we dance tonight", "we danse tonight") > 0.9
    assert witnesses.alike("we dance tonight", "no") == 0.0
    texts = ["morning came down the street", "we are dancing tonight", "in the golden light", "letters on the floor",
             "we are dansing tonight", "in the golden light"]
    lines = [{"text": t, "bar": 2 * i, "stop": 2 * i + 2} for i, t in enumerate(texts)]
    start, stop = witnesses.returning_blocks(lines, witnesses.line_likeness(lines), 12)
    assert np.flatnonzero(start).tolist() == [2, 8] and np.flatnonzero(stop).tolist() == [6, 12]


def test_a_line_is_judged_beside_its_neighbours_and_the_lines_a_phrase_away():
    x = np.zeros((33, 1))
    x[16] = 1.0
    out = witnesses.with_context(x)
    assert out.shape == (33, 5) and out[16, 1] == 1.0 and out[12, 2] == 0.5 and out[8, 3] == 0.5 and not out[0].any()


def test_boundaries_prefer_whole_phrases_and_bars_that_belong_together():
    gain = np.full(17, -1.0)
    gain[[7, 8]] = 1.0, 0.9
    flat = np.zeros((17, 17))
    assert model.choose_bounds(gain, flat, 0.75, 0.0) == [0, 8, 16]     # 8 beats the slightly stronger bar 7
    assert model.choose_bounds(gain, flat, 0.0, 0.0) == [0, 7, 16]
    sim = np.zeros((16, 16))
    sim[:5, :5] = sim[5:, 5:] = 1.0
    together = model.togetherness(sim)
    assert together[0, 5] > together[0, 8] and model.choose_bounds(np.full(17, -0.5), together, 0.0, 1.0) == [0, 5, 16]


def test_a_kind_is_named_only_where_likely_enough():
    odds = np.zeros((3, len(model.KINDS)))
    odds[0, model.KINDS.index("intro")] = 0.9
    odds[1, model.KINDS.index("chorus")] = 0.9
    odds[2, model.KINDS.index("chorus")] = 0.5
    at = {"intro": 0.6, "chorus": 0.6}
    assert model.name_parts(odds, at, words=True) == ["intro", "chorus", "not_sure:d"]
    assert model.name_parts(odds, at, words=False) == ["intro", "not_sure:d", "not_sure:d"]
    assert model.join_ends([0, 4, 8, 12], ["intro", "intro", "chorus"]) == ([0, 8, 12], ["intro", "chorus"])


def test_the_fitted_regressions_learn_what_they_are_shown():
    x = np.array([[0.0], [1.0]] * 20)
    w, b = model.fit_logistic(x, x[:, 0], 0.1)
    assert w[0] > 2 and b < 0
    w, b = model.fit_softmax(x, x[:, 0].astype(int), np.ones(40), 2, 0.1)
    assert (x @ w.T + b).argmax(axis=1).tolist() == x[:, 0].tolist()


def test_a_prepared_song_gives_its_grid_and_stems_and_the_measurements_are_kept(tmp_path, song):
    import json

    import soundfile

    audio = song[0][:RATE * 32]
    wav = tmp_path / "001.wav"
    soundfile.write(wav, audio, RATE)
    booth = tmp_path / "001"
    booth.mkdir()
    (booth / "song.json").write_text(json.dumps({"bpm": 120.0, "beat0": 0, "bars": 16, "scale": 1 / 32767}))
    double = np.repeat((audio * 32767).astype(np.int16)[:, None], 2, axis=0).reshape(-1, 2)     # 44.1 kHz stereo
    np.save(booth / "vocals.npy", double)
    np.save(booth / "drums.npy", double)
    feat, bars, per_bar, seconds = features.measure_file(wav, booth=booth, cache=tmp_path / "cache")
    assert per_bar == 4 and np.allclose(bars, np.arange(17) * BAR) and seconds == pytest.approx(32)
    assert {"voice_db", "vocal", "drums_db", "mix_db"} <= set(feat)
    again = features.measure_file(wav, booth=booth, cache=tmp_path / "cache")[0]
    assert len(list((tmp_path / "cache").glob("*.npz"))) == 1 and np.array_equal(again["mix_db"], feat["mix_db"])
    parts = sf.find_file(wav, booth=booth)
    assert parts[0]["start_s"] == 0.0 and parts[-1]["end_s"] == pytest.approx(32)


def test_a_file_too_short_says_not_sure():
    assert sf.find(np.zeros(RATE, np.float32), RATE, [0.0])[0]["label"] == "not_sure"


def test_the_command_writes_answers_the_scorer_reads(tmp_path, monkeypatch, capsys, song):
    audio, downbeats, words, truth = song
    monkeypatch.setattr(sf, "find_file", lambda path, words=None, **_: sf.find(audio, RATE, downbeats, words))
    assert sf.main([str(tmp_path / "001.wav")]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert rows[0]["track_id"] == "001" and rows[-1]["label"] == "end"
    assert {r["label"].split(":")[0] for r in rows} <= {"intro", "not_sure", "end"} and "guess_not_claimed" in rows[0]
    from tools.analysis import sections_score as ss
    (tmp_path / "answers.csv").write_text("track_id,start_s,label\n" + "".join(
        f"{r['track_id']},{r['start_s']},{r['label']}\n" for r in rows), encoding="utf-8")
    assert len(ss.load_sections(tmp_path / "answers.csv", answers=True)) == 1


def test_a_bass_return_after_a_roll_is_a_drop():
    rng = np.random.default_rng(1)
    n = int(BAR * RATE)

    def bar(low: float, hits: int, noise: float) -> np.ndarray:
        x = _tone(72, n, 0.05) + rng.standard_normal(n) * noise + _tone(36, n, low)
        for k in range(hits):
            start = k * n // hits
            x[start:start + 500] += rng.standard_normal(500) * np.exp(-np.arange(500) / 100) * 0.2
        return x

    bars = [bar(0.3, 4, 0.0)] * 16 + [bar(0.0, 4 * (k // 2 + 1), 0.005 * k) for k in range(8)] + [bar(0.3, 4, 0.0)] * 16
    audio = np.concatenate(bars).astype(np.float32)
    parts = sf.find(audio, RATE, np.arange(40) * BAR)
    drop = next(p for p in parts if p["start_s"] <= 24 * BAR + 1.0 < p["end_s"])
    assert drop["guess"] == "drop" and drop["label"] == f"not_sure:{model.letter('drop')}"
