"""The section finder on synthetic songs: each part has its own chords, drums and words. It shows the rules work, not
that they are right on a real song."""
from __future__ import annotations

import csv
import io

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean.analysis import section_finder as sf  # noqa: E402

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


def test_with_words_the_returning_block_is_the_chorus_and_the_changing_one_the_verse(song):
    audio, downbeats, words, truth = song
    parts = sf.find(audio, RATE, downbeats, words)
    named = {kind: _label_at(parts, start + 3.0) for start, kind in truth}
    assert named["chorus"] == "chorus" and named["verse"] == "verse"
    assert named["intro"] == "intro" and named["outro"] == "outro"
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
    assert sf.name_sung(spans, groups, families, [True] * 8, loud) == [
        "verse", "pre_chorus", "chorus", "verse", "pre_chorus", "chorus", "bridge", "chorus"]
    # the same words over different music every time is not a chorus by these rules
    assert sf.name_sung([(0, 8), (8, 16)], [0, 1], [0, 0], [True, True], [-12, -12]) == [None, None]


def test_word_families_and_arabic_spellings():
    a, b, c = "أنا بحبك يا ليل الليل طويل", "انا بحبك يا ليل الليل طويل", "something else entirely said here now"
    pairs = [sf._bigrams(sf.tokens(t)) for t in (a, b, c)]
    assert sf._families(pairs, [True, True, True]) == [0, 0, None]


def test_a_file_too_short_says_not_sure():
    assert sf.find(np.zeros(RATE, np.float32), RATE, [0.0])[0]["label"] == "not_sure"


def test_the_command_writes_answers_the_scorer_reads(tmp_path, monkeypatch, capsys, song):
    audio, downbeats, words, truth = song
    monkeypatch.setattr(sf, "find_file", lambda path, words=None: sf.find(audio, RATE, downbeats, words))
    assert sf.main([str(tmp_path / "001.wav")]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert rows[0]["track_id"] == "001" and rows[-1]["label"] == "end"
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
    assert _label_at(parts, 24 * BAR + 1.0) == "drop"
