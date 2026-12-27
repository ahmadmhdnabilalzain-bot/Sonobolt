"""Synthetic tests for the Rekordbox-like phrase heuristic (djai.lean.phrases).
They establish the labelling rules on a constructed song, not label accuracy on
real recordings (there are no human phrase annotations for the 30-song set)."""
import numpy as np
import pytest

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


# ---------------------------------------------------------------- the phrase engine on synthetic audio (DJAI-491)
SR, BPM = 16000, 120.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
PLAN16 = [("Intro", 8), ("Verse", 8), ("Chorus", 8), ("Verse", 8), ("Chorus", 8), ("Outro", 8)]


def _audio(plan=PLAN16, *, singing=True, fill_bar=None, talk_bars=0, seed=0):
    """(mix, stems, bar times): verse and chorus have their own chord loop and layers; drums rest in the intro."""
    rng = np.random.default_rng(seed)
    n = talk_bars + sum(length for _, length in plan)
    stems = {k: np.zeros(int(n * BAR * SR) + SR, np.float32) for k in ("drums", "bass", "other", "vocals")}

    def add(stem, t, sig):
        a = int(round(t * SR))
        b = min(len(stems[stem]), a + len(sig))
        if b > a >= 0:
            stems[stem][a:b] += sig[:b - a].astype(np.float32)

    def hit(t, amp, dur=0.08, decay=40.0):
        d = np.arange(int(dur * SR)) / SR
        add("drums", t, amp * np.exp(-d * decay) * rng.standard_normal(len(d)))

    def tone(stem, t, dur, midi, amp, harmonics=2):
        d = np.arange(int(dur * SR)) / SR
        env = np.minimum(1.0, np.minimum(d / 0.02, (dur - d) / 0.03))
        f = 440.0 * 2 ** ((midi - 69) / 12)
        add(stem, t, amp * env * sum(np.sin(2 * np.pi * f * h * d) / h for h in range(1, harmonics + 1)))

    for j in range(int(talk_bars * BAR / 0.31)):                      # speech-like bursts, no beat
        d = np.arange(int(rng.uniform(0.08, 0.2) * SR)) / SR
        f = rng.uniform(100, 220)
        add("vocals", j * 0.31 + rng.uniform(0, 0.08),
            0.12 * np.hanning(len(d)) * sum(np.sin(2 * np.pi * f * h * d) / h for h in range(1, 7)))
    chords = {"Verse": (57, 53, 60, 55), "Chorus": (62, 67, 64, 69), "Intro": (57, 53, 60, 55),
              "Outro": (57, 53, 60, 55)}
    k = talk_bars
    for name, length in plan:
        for i in range(length):
            t0, root = k * BAR, chords[name][i % 4]
            full = name == "Chorus"
            for off in (0, 4, 7):
                tone("other", t0, BAR, root + off, 0.06)
            if full:
                for j in range(8):
                    tone("other", t0 + j * BEAT / 2, BEAT / 2, root + 12 + (0, 4, 7)[j % 3], 0.09, 5)
            if name != "Intro":
                for j in range(8 if full else 4):
                    step = BEAT / 2 if full else BEAT
                    tone("bass", t0 + j * step, step * 0.9, root - 24, 0.25 if full else 0.18)
                for j in range(4):
                    if k == fill_bar and j >= 2:
                        break
                    if full or j % 2 == 0:
                        d = np.arange(int(0.2 * SR)) / SR
                        add("drums", t0 + j * BEAT, 0.6 * np.exp(-d * 20) * np.sin(2 * np.pi * 60 * d))
                    if j % 2 == 1:
                        hit(t0 + j * BEAT, 0.2 if full else 0.14)
                    hit(t0 + j * BEAT + BEAT / 2, 0.07 if full else 0.04, 0.04, 90)
                if k == fill_bar:
                    for j in range(8):
                        hit(t0 + 2 * BEAT + j * BEAT / 4, 0.3)
            if singing and name in ("Verse", "Chorus"):
                for j in range(6):
                    tone("vocals", t0 + j * BEAT * 2 / 3, BEAT * 0.6, root + 12 + (0, 4, 7)[j % 3], 0.1)
            k += 1
    mix = sum(stems.values()) + 1e-4 * rng.standard_normal(len(stems["drums"])).astype(np.float32)
    return mix, stems, np.arange(n + 1) * BAR


def _run(stems_on=True, **kw):
    lyrics = kw.pop("lyrics", None)
    verse1 = kw.pop("verse1_bar", None)
    mix, stems, bars = _audio(**kw)
    feat = P.audio_features(mix, SR, bars, stems=stems if stems_on else None)
    return P.analyze_phrases(feat, lyrics_sections=lyrics, verse1_bar=verse1)


def test_engine_finds_verse_and_chorus_on_their_bars_with_beats():
    r = _run()
    got = [(p["label"], p["start_bar"], p["end_bar"]) for p in r["phrases"]]
    assert got == [("Intro", 0, 8), ("Verse", 8, 16), ("Chorus", 16, 24), ("Verse", 24, 32), ("Chorus", 32, 40),
                   ("Outro", 40, 48)]
    ph = r["phrases"]
    assert ph[1]["repeat_id"] == ph[3]["repeat_id"] != ph[2]["repeat_id"] == ph[4]["repeat_id"]
    for p in ph:
        assert p["start_beat"] == 4 * p["start_bar"] and p["end_beat"] == 4 * p["end_bar"]
        assert 0 < p["score"] < 1 and p["reason"] and isinstance(p["uncertain"], bool)
    assert r["mood"] in ("high", "mid", "low") and r["mood_reason"]


def test_engine_claims_no_sung_chorus_without_singing():
    for stems_on in (True, False):
        r = _run(stems_on, singing=False)
        assert not [p for p in r["phrases"] if p["sung"]]
        if r["mood"] != "high":                      # in the dance names "Chorus" is the drop, not a sung part
            assert not [p for p in r["phrases"] if p["label"] == "Chorus"]
    assert _run(True, singing=False)["mood"] != "mid"


def test_engine_reports_the_drum_fill_with_its_start_beat():
    r = _run(fill_bar=15)
    verse = next(p for p in r["phrases"] if p["start_bar"] == 8)
    assert verse["end_bar"] == 16 and verse["fill"]["bar"] == 15
    assert abs(verse["fill"]["start_beat"] - 2) <= 1 and verse["fill"]["kind"] in ("fill", "break")
    assert not [p for p in _run()["phrases"] if p.get("fill") and p["end_bar"] == 24]


@pytest.mark.parametrize("stems_on", [True, False])
def test_a_talk_scene_before_the_music_is_intro_not_verse(stems_on):
    r = _run(stems_on, talk_bars=6)
    assert 6 in r["boundaries"]
    assert {p["label"] for p in r["phrases"] if p["start_bar"] < 6} == {"Intro"}
    assert not [p for p in r["phrases"] if p["label"] == "Verse" and p["start_bar"] < 6]


def test_lyric_evidence_wins_over_the_music_and_the_clash_is_marked():
    lyrics = [{"label": "chorus", "start_bar": 8, "end_bar": 16, "confidence": 0.8},
              {"label": "bridge", "start_bar": 24, "end_bar": 32, "confidence": 0.8},
              {"label": "chorus", "start_bar": 32, "end_bar": 40, "confidence": 0.2}]    # too unsure to be used
    r = _run(lyrics=lyrics)
    by_start = {p["start_bar"]: p for p in r["phrases"]}
    assert by_start[8]["label"] == "Chorus" and by_start[8]["uncertain"] and "lyrics say" in by_start[8]["reason"]
    assert by_start[24]["label"] == "Bridge" and by_start[32]["label"] == "Chorus"


def test_verse1_from_the_lyrics_keeps_everything_before_it_out_of_the_verses():
    r = _run(verse1_bar=24)
    assert {p["label"] for p in r["phrases"] if p["end_bar"] <= 24} <= {"Intro", "Chorus", "Up", "Down"}
    assert not [p for p in r["phrases"] if p["label"] == "Verse" and p["start_bar"] < 24]


def test_segmentation_keeps_the_four_bar_lattice_unless_the_change_is_clear():
    ev = np.full(33, -3.0)
    ev[16] = 2.0
    assert P.segment_bars(ev) == [0, 8, 16, 24, 32] or set(P.segment_bars(ev)) >= {0, 16, 32}
    ev[13] = 0.1                                   # weak and off the lattice: ignored
    assert 13 not in P.segment_bars(ev)
    ev[13] = 6.0                                   # clear: taken
    assert 13 in P.segment_bars(ev)
    assert 5 in P.segment_bars(np.full(17, -3.0), forced=[5])
    assert max(np.diff(P.segment_bars(np.full(65, -3.0)))) <= P.MAX_PHRASE
