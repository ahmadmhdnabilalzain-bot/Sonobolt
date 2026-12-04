"""Synthetic tests for the Rekordbox-like phrase heuristic (djai.lean.phrases).
They establish the labelling rules on a constructed song, not label accuracy on
real recordings (there are no human phrase annotations for the 30-song set)."""
import numpy as np

from djai.lean import phrases as P
from djai.lean.phrases import LABELS, label_phrases, phrase_cues, phrases_from_record

# intro 8 | verse 16 | build 4 | chorus 16 | verse 16 | breakdown 8 | chorus 16 | bridge 8 | chorus 8 | outro 12
PLAN = [("Intro", 8, -24, 0), ("Verse", 16, -18, 1), ("Up", 4, None, 1), ("Chorus", 16, -12, 1),
        ("Verse", 16, -18, 1), ("Down", 8, -27, 0), ("Chorus", 16, -12, 1), ("Bridge", 8, -17, 1),
        ("Chorus", 8, -12, 1), ("Outro", 12, -22, 0)]


def _song():
    mix, voc, choruses, truth = [], [], [], []
    for label, n, db, v in PLAN:
        start = len(mix)
        if label == "Up":
            mix += list(np.linspace(-19, -14, n))
        else:
            mix += [db] * n
        voc += [v] * n
        truth += [label] * n
        if label == "Chorus":
            choruses.append({"start_bar": start, "end_bar": start + n})
    n = len(mix)
    bars = np.arange(n + 1) * 2.0
    return bars, np.array(mix, float), np.array(voc), choruses, truth


def _labels_per_bar(phrases, n):
    out = [None] * n
    for p in phrases:
        for k in range(p["start_bar"], p["end_bar"]):
            out[k] = p["label"]
    return out


def test_constructed_song_gets_rekordbox_labels():
    bars, mix, voc, ch, truth = _song()
    ph = label_phrases(bars, mix, voc, ch, first_vocal_bar=8)
    got = _labels_per_bar(ph, len(mix))
    assert got == truth
    assert [p["label"] for p in ph if p["label"] == "Chorus"] == ["Chorus"] * 3


def test_phrases_tile_the_track_and_carry_the_schema():
    bars, mix, voc, ch, _ = _song()
    mix, voc = np.append(mix, [-22, -22]), np.append(voc, [0, 0])   # 2-bar remainder at the end
    bars = np.arange(len(mix) + 1) * 2.0
    ph = label_phrases(bars, mix, voc, ch, first_vocal_bar=8)
    assert ph[0]["start_bar"] == 0 and ph[-1]["end_bar"] == len(mix)
    for a, b in zip(ph, ph[1:]):
        assert a["end_bar"] == b["start_bar"] and a["end_s"] == b["start_s"]
    for p in ph:
        assert p["label"] in LABELS and 0 < p["confidence"] < 1
        assert p["start_s"] == bars[p["start_bar"]] and p["end_bar"] > p["start_bar"]


def test_drums_dropping_out_marks_a_breakdown_even_at_similar_level():
    bars, mix, voc, ch, _ = _song()
    mix = mix.copy()
    mix[60:68] = -18.0                     # breakdown no quieter than a verse ...
    drums = np.full(len(mix), -20.0)
    drums[60:68] = -35.0                   # ... but the drums are gone
    ph = label_phrases(bars, mix, voc, ch, first_vocal_bar=8, drum_db=drums)
    assert _labels_per_bar(ph, len(mix))[60:68] == ["Down"] * 8
    plain = label_phrases(bars, mix, voc, ch, first_vocal_bar=8)
    assert "Down" not in _labels_per_bar(plain, len(mix))[60:68]


def test_long_verses_split_into_16_bar_blocks_and_grid_confidence_scales():
    bars, mix, voc, ch, _ = _song()
    ph = label_phrases(bars, mix, voc, ch, first_vocal_bar=8)
    assert max(p["end_bar"] - p["start_bar"] for p in ph if p["label"] == "Verse") <= 16
    low = label_phrases(bars, mix, voc, ch, first_vocal_bar=8, bar_confidence=[0.2] * len(mix))
    assert all(a["confidence"] > b["confidence"] for a, b in zip(ph, low))


def test_cues_follow_the_phrases():
    bars, mix, voc, ch, _ = _song()
    cues = phrase_cues(label_phrases(bars, mix, voc, ch, first_vocal_bar=8))
    names = [c["name"] for c in cues["hot"]]
    assert names[0] == "Start" and "Chorus 1" in names and names[-1] == "Outro"
    assert [c["slot"] for c in cues["hot"]] == list("ABCDEFGH"[:len(names)])
    times = [c["time_s"] for c in cues["hot"]]
    assert times == sorted(times) and len(names) <= 8
    assert cues["mix_out_s"] == bars[100]                 # outro start
    assert len(cues["memory"]) >= 8


def test_phrases_from_an_analysis_record():
    bars, mix, voc, ch, _ = _song()
    beats = np.arange(4 * len(bars)) * 0.5
    rec = {"grid": {"beats": beats.tolist(), "bar_beat_index": 0, "beats_per_bar": 4, "bpm": 120.0,
                    "regular": True, "drift_s": 0.0, "duration": float(beats[-1] + 0.5)},
           "bars": {"mix_db": mix.tolist(), "vocal_active": voc.tolist()},
           "chorus": {"occurrences": ch, "evidence": "chroma_lyrics_energy", "lyric_dice": 0.5},
           "first_vocal_bar": 8, "source": {"duration_s": float(beats[-1] + 0.5)}}
    ph = phrases_from_record(rec)
    assert [p["label"] for p in ph][:3] == ["Intro", "Verse", "Up"]
    assert next(p for p in ph if p["label"] == "Chorus")["confidence"] > 0.9


# ---------------------------------------------------------------- PR-6: novelty boundaries and drops (study 8.6)
def _bar_levels(low, mix_extra=0.0):
    low = np.asarray(low, float)
    return low + mix_extra, low


def test_build_then_jump_gives_a_drop_on_the_jump_bar():
    low = np.array([10.0] * 8 + [-60.0] * 4 + [10.0] * 12)
    high = np.concatenate([np.full(8, -40.0), [-40.0, -30.0, -20.0, -10.0], np.full(12, -30.0)])
    hits = np.concatenate([np.zeros(10), [1.0, 4.0], np.full(12, 2.0)])
    mix, low = _bar_levels(low)
    drops = P.find_drops(mix, low, high, hits, {8, 12, 16, 20}, beats_per_bar=4)
    assert [d["bar"] for d in drops] == [12]
    d = drops[0]
    assert d["pre_bars"] == 4 and d["build_bars"] in (2, 4) and (d["riser"] or d["snare_roll"])
    assert d["countdown_start_bar"] == 10                       # eight beats = two 4/4 bars before the drop
    assert 0 < d["score"] <= 0.95 and "heuristic" in d["reason"]


def test_an_off_lattice_jump_is_pulled_to_the_lattice_and_two_bars_off_is_refused():
    low = np.array([10.0] * 8 + [-60.0] * 5 + [10.0] * 11)       # returns on bar 13
    flat = np.zeros(24)
    mix, low = _bar_levels(low)
    near = P.find_drops(mix, low, np.concatenate([np.full(12, -40.0), [-20.0], np.full(11, -40.0)]), flat,
                        {8, 12, 16}, beats_per_bar=4)
    assert [(d["bar"], d["snapped_from"]) for d in near] == [(12, 13)]
    assert P.find_drops(mix, low, flat, flat, {8, 16}, beats_per_bar=4) == []
    nov = P.novelty_boundaries(*_bar_levels(np.array([0.0] * 9 + [12.0] * 15)))
    assert len(nov["bars"]) == 1 and nov["bars"][0] in (8, 9)


def test_novelty_prefers_the_lattice_and_keeps_four_bars_apart():
    mix = np.array([0.0] * 8 + [6.0] * 8 + [0.0] * 8)
    nov = P.novelty_boundaries(mix, mix)
    assert nov["bars"] == [8, 16]
    shifted = np.array([0.0] * 8 + [3.0] * 1 + [6.0] * 7 + [0.0] * 8)
    assert all(b2 - b1 >= 4 for b1, b2 in zip(P.novelty_boundaries(shifted, shifted)["bars"],
                                             P.novelty_boundaries(shifted, shifted)["bars"][1:]))


def test_no_bass_jump_gives_no_drop():
    mix = np.array([10.0] * 8 + [4.0] * 4 + [10.0] * 12)       # quieter, but kick and bass never leave
    high = np.concatenate([np.full(8, -40.0), [-40.0, -30.0, -20.0, -10.0], np.full(12, -30.0)])
    low = np.array([10.0] * 8 + [4.0] * 4 + [10.0] * 12)
    assert P.find_drops(mix, low, high, np.zeros(24), {8, 12, 16}, beats_per_bar=4) == []
