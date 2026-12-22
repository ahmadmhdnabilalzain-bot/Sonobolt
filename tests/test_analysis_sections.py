"""PR-6 sections: unified label list, drop/build/breakdown rules, lattice-snapped boundaries, lyric lines.

All audio is synthetic and generated here (a 128 BPM EDM-like arrangement and a pop-like one); nothing is
committed. Known section bars are the truth the rules are checked against."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from djai.lean import waveform
from djai.lean.analysis import record, schema, sections

SR = 16000
BPM = 128.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT


def _bars(n: int, t0: float = 0.0) -> list[float]:
    return [round(t0 + k * BAR, 6) for k in range(n + 1)]


def _t(n_s: float) -> np.ndarray:
    return np.arange(int(n_s * SR)) / SR


class Mix:
    """Adds instrument layers into a mono buffer, bar by bar."""

    def __init__(self, n_bars: int, seed: int = 0):
        self.n = n_bars
        self.x = np.zeros(int(n_bars * BAR * SR) + 1)
        self.rng = np.random.default_rng(seed)

    def at(self, t: float) -> int:
        return int(round(t * SR))

    def add(self, t: float, sig: np.ndarray) -> None:
        a = self.at(t)
        b = min(len(self.x), a + len(sig))
        if b > a:
            self.x[a:b] += sig[:b - a]

    def kick(self, t: float, amp: float) -> None:
        d = _t(0.25)
        self.add(t, amp * np.exp(-d * 18) * np.sin(2 * np.pi * (45 + 60 * np.exp(-d * 40)) * d))

    def noise_burst(self, t: float, amp: float, dur: float, decay: float) -> None:
        d = _t(dur)
        n = np.diff(self.rng.standard_normal(len(d) + 1))          # tilted to the high band
        self.add(t, amp * np.exp(-d * decay) * n / 2)

    def tone(self, t0: float, t1: float, freqs, amp: float) -> None:
        d = _t(t1 - t0)
        self.add(t0, amp * sum(np.sin(2 * np.pi * f * d) for f in freqs) / len(freqs))

    def riser(self, t0: float, t1: float, a0: float, a1: float) -> None:
        d = _t(t1 - t0)
        n = np.diff(self.rng.standard_normal(len(d) + 1)) / 2
        self.add(t0, np.linspace(a0, a1, len(d)) * n)


def edm(*, riser: bool = True, roll: bool = True, breakdown_bars: int = 4) -> tuple[np.ndarray, dict]:
    """intro 0-8 | build 8-12 | drop 12-28 | breakdown 28-32 | build 32-36 | drop 36-52 | outro 52-60."""
    m = Mix(60)
    truth = {"intro": (0, 8), "build1": (8, 12), "drop1": (12, 28), "breakdown": (28, 32), "build2": (32, 36),
             "drop2": (36, 52), "outro": (52, 60)}
    for k in range(60):
        t0 = k * BAR
        pad = k < 12 or 28 <= k < 36 or k >= 52
        if pad:
            m.tone(t0, t0 + BAR, (220, 277, 330), 0.12)
        if k < 8 or k >= 52:
            for j in range(8):
                m.noise_burst(t0 + j * BEAT / 2 + BEAT / 4, 0.10, 0.05, 90)
        in_drop = 12 <= k < 28 or 36 <= k < 52
        if in_drop:
            m.tone(t0, t0 + BAR, (55,), 0.45)
            m.tone(t0, t0 + BAR, (440, 880), 0.25)
            for j in range(4):
                m.kick(t0 + j * BEAT, 0.9)
            for j in range(8):
                m.noise_burst(t0 + j * BEAT / 2 + BEAT / 4, 0.12, 0.05, 90)
    for b0 in (8, 32):
        if roll:
            for i, per_beat in enumerate((1, 1, 2, 4)):
                for j in range(4 * per_beat):
                    m.noise_burst((b0 + i) * BAR + j * BEAT / per_beat, 0.55, 0.09, 45)
        if riser:
            m.riser(b0 * BAR, (b0 + 4) * BAR, 0.02, 0.45)
    return m.x, truth


def pop() -> np.ndarray:
    """verse 0-8 | chorus 8-16 | verse 16-24 | chorus 24-32, always kick + bass + a sung line, no build."""
    m = Mix(32)
    for k in range(32):
        chorus = 8 <= k < 16 or k >= 24
        t0 = k * BAR
        m.tone(t0, t0 + BAR, (55,), 0.35 if chorus else 0.2)
        m.tone(t0, t0 + BAR, (330, 495), 0.32 if chorus else 0.16)
        for j in range(4):
            m.kick(t0 + j * BEAT, 0.8 if chorus else 0.45)
        if chorus:
            for j in range(8):
                m.noise_burst(t0 + j * BEAT / 2 + BEAT / 4, 0.12, 0.05, 90)
    return m.x


def make_track(tmp_path: Path, x: np.ndarray, n_bars: int, structure: dict | None = None,
               words: list | None = None, with_waveform: bool = True, name: str = "01") -> Path:
    d = tmp_path / name
    d.mkdir()
    dur = len(x) / SR
    analysis = {"source": {"sha256": "cd" * 32, "sample_rate": SR, "duration_s": dur},
                "grid": {"bars": _bars(n_bars), "beats_per_bar": 4}}
    (d / "analysis.json").write_text(json.dumps(analysis))
    if with_waveform:
        wf = waveform.compute_waveform(x, SR)
        (d / "waveform_v2.json").write_text(json.dumps(waveform.to_json(wf)))
    if structure is not None:
        (d / "structure.json").write_text(json.dumps(structure))
    if words is not None:
        (d / "asr.json").write_text(json.dumps({"words": words}))
    return d


def by_label(rec_sections: list[dict], label: str) -> list[dict]:
    return [s for s in rec_sections if s["label"] == label]


@pytest.fixture(scope="module")
def edm_track(tmp_path_factory):
    x, truth = edm()
    d = make_track(tmp_path_factory.mktemp("edm"), x, 60)
    return d, truth


# ------------------------------------------------------------------ EDM: build -> drop fires, labels and bars
def test_edm_build_drop_breakdown_found_on_the_known_bars(edm_track):
    d, truth = edm_track
    rec = record.assemble(d)
    secs = rec["sections"]
    got = [(s["label"], s["start_bar"], s["end_bar"]) for s in secs]
    assert ("build", 8, 12) in got and ("build", 32, 36) in got, got
    assert ("breakdown", 28, 32) in got, got
    drops = by_label(secs, "drop")
    assert [(s["start_bar"]) for s in drops][:1] == [12] and 36 in {s["start_bar"] for s in drops}, got
    assert secs[0]["label"] == "intro" and secs[0]["start_bar"] == 0 and secs[-1]["label"] == "outro"
    assert secs[-1]["end_bar"] == 60
    assert not by_label(secs, "chorus"), "no vocals: no chorus label"
    assert rec["sections_status"]["mood"] == "high"
    assert {s["qa"].get("rekordbox_label") for s in secs} >= {"Intro", "Up", "Down", "Chorus", "Outro"}


def test_drop_carries_heuristic_fields_and_the_countdown(edm_track):
    d, _ = edm_track
    rec = record.assemble(d)
    drop = next(s for s in rec["sections"] if s["label"] == "drop" and s["start_bar"] == 12)
    assert drop["label_source"] == "energy" and drop["score_kind"] == "heuristic"
    assert 0 < drop["score"] <= 0.95 and "snare roll" in drop["reason"] and "heuristic" in drop["reason"]
    assert drop["qa"]["countdown_start_s"] == pytest.approx(10 * BAR, abs=1e-3)       # 8 beats = 2 bars before
    build = next(s for s in rec["sections"] if s["label"] == "build" and s["start_bar"] == 8)
    assert "before the drop at bar 12" in build["reason"]


def test_every_boundary_sits_on_a_bar_and_sections_tile_the_track(edm_track):
    d, _ = edm_track
    rec = record.assemble(d)
    secs = rec["sections"]
    bars = _bars(60)
    assert secs[0]["start_s"] == 0.0 and secs[0]["start_bar"] == 0
    for a, b in zip(secs, secs[1:]):
        assert a["end_bar"] == b["start_bar"] and a["end_s"] == b["start_s"]
    for s in secs[1:]:
        assert s["start_s"] == pytest.approx(bars[s["start_bar"]], abs=1e-4)
    for s in secs:
        assert s["bars"] == s["end_bar"] - s["start_bar"] > 0
        assert isinstance(s["start_bar"], int) and isinstance(s["end_bar"], int)
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    on_lattice = [s["qa"]["phrase_aligned"] for s in secs]
    assert sum(on_lattice) >= len(secs) - 1


def test_a_build_without_riser_or_roll_still_needs_a_long_stretch():
    from djai.lean import phrases
    low = np.array([10.0] * 8 + [-60.0] * 4 + [10.0] * 8)
    flat = np.full(20, 0.0)
    drops = phrases.find_drops(low, low, flat, np.zeros(20), {8, 12, 16}, beats_per_bar=4)
    assert [d["bar"] for d in drops] == [12] and "no riser" in drops[0]["reason"]
    short = np.array([10.0] * 8 + [-60.0] * 2 + [10.0] * 8)
    assert phrases.find_drops(short, short, np.zeros(18), np.zeros(18), {8, 10, 12}, beats_per_bar=4) == []


# ------------------------------------------------------------------ pop: a chorus without a build is not a drop
def test_pop_chorus_without_build_does_not_fire(tmp_path):
    d = make_track(tmp_path, pop(), 32)
    rec = record.assemble(d)
    assert by_label(rec["sections"], "drop") == [] and by_label(rec["sections"], "build") == []
    assert rec["sections_status"]["drops"] == []
    assert rec["sections_status"]["mood"] == "low"            # no words in the cache: instrumental path
    assert not by_label(rec["sections"], "chorus")
    assert schema.validate(rec) == []


def test_pop_with_lyric_structure_labels_the_chorus_from_repetition_not_energy(tmp_path):
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 8, "confidence": 0.7},
        {"label": "chorus", "start_bar": 8, "end_bar": 16, "confidence": 0.8},
        {"label": "verse", "start_bar": 16, "end_bar": 24, "confidence": 0.7},
        {"label": "chorus", "start_bar": 24, "end_bar": 32, "confidence": 0.8}]}
    d = make_track(tmp_path, pop(), 32, structure=st)
    rec = record.assemble(d)
    assert [(s["label"], s["start_bar"]) for s in rec["sections"]] == \
        [("verse", 0), ("chorus", 8), ("verse", 16), ("chorus", 24)]
    assert all(s["label_source"] == "asr_repetition" and s["score_kind"] == "heuristic" for s in rec["sections"])
    assert by_label(rec["sections"], "drop") == []
    assert rec["sections_status"]["status"] == "ok" and rec["sections_status"]["path"] == "lyrics+energy"


# ------------------------------------------------------------------ no vocals: no chorus label
def test_a_track_without_vocals_gets_no_chorus_even_when_the_chroma_fallback_has_one(tmp_path):
    x, _ = edm()
    st = {"source": "fallback_analysis", "sections": [
        {"label": "intro", "start_bar": 0, "end_bar": 12}, {"label": "chorus", "start_bar": 12, "end_bar": 28},
        {"label": "chorus", "start_bar": 36, "end_bar": 52}, {"label": "outro", "start_bar": 52, "end_bar": 60}]}
    d = make_track(tmp_path, x, 60, structure=st)
    rec = record.assemble(d)
    assert not by_label(rec["sections"], "chorus")
    assert "no_vocals_no_chorus_label" in rec["sections_status"]["flags"]
    assert {s["label"] for s in rec["sections"]} <= {"intro", "build", "drop", "breakdown", "outro", "instrumental"}


# ------------------------------------------------------------------ lyrics: precedence and lines
def _words(spec: list[tuple[int, str]]) -> list[dict]:
    """(bar, 'text of the line') -> Whisper-like words, 4 words per line, 0.3 s apart from a bar's downbeat."""
    out = []
    for bar, text in spec:
        for i, w in enumerate(text.split()):
            t = bar * BAR + 0.2 + 0.3 * i
            out.append({"word": w, "start": round(t, 3), "end": round(t + 0.25, 3), "p": 0.9})
    return out


def test_lyric_sections_win_energy_fills_the_rest_and_lines_attach(tmp_path):
    x, _ = edm()
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "intro", "start_bar": 0, "end_bar": 12}, {"label": "chorus", "start_bar": 12, "end_bar": 28, "confidence": 0.8},
        {"label": "inst", "start_bar": 28, "end_bar": 36}, {"label": "chorus", "start_bar": 36, "end_bar": 52, "confidence": 0.8},
        {"label": "outro", "start_bar": 52, "end_bar": 60}]}
    words = _words([(12, "dance with me tonight"), (14, "never stop the music"), (16, "dance with me tonight"),
                    (18, "never stop the music"), (36, "dance with me tonight"), (38, "never stop the music"),
                    (40, "dance with me tonight"), (42, "never stop the music")])
    d = make_track(tmp_path, x, 60, structure=st, words=words)
    rec = record.assemble(d)
    got = [(s["label"], s["start_bar"], s["end_bar"], s["label_source"]) for s in rec["sections"]]
    assert ("chorus", 12, 28, "asr_repetition") in got and ("chorus", 36, 52, "asr_repetition") in got, got
    assert ("build", 8, 12, "energy") in got and ("breakdown", 28, 32, "energy") in got, got
    assert ("intro", 0, 8, "asr_repetition") in got and ("outro", 52, 60, "asr_repetition") in got, got
    ch1 = next(s for s in rec["sections"] if s["start_bar"] == 12)
    assert len(ch1["lyric_lines"]) >= 2 and all(12 * BAR <= ln["start_s"] < 28 * BAR for ln in ch1["lyric_lines"])
    ids = [i for ln in ch1["lyric_lines"] for i in ln["word_ids"]]
    assert ids and all(words[i]["start"] < 28 * BAR for i in ids)
    assert not next(s for s in rec["sections"] if s["start_bar"] == 8)["lyric_lines"]
    assert schema.validate(rec) == [] and schema.leaks(rec) == []


def test_lyric_lines_come_from_asr_words_only(tmp_path):
    x, _ = edm()
    words = _words([(12, "dance with me tonight"), (14, "never stop the music")])
    d = make_track(tmp_path, x, 60, words=words)
    rec = record.assemble(d)
    text = " ".join(ln["text"] for s in rec["sections"] for ln in s["lyric_lines"]).lower()
    assert "dance" in text and "never" in text
    assert rec["processing"]["outside_calls"] == []


def test_short_track_with_one_chorus_is_low_confidence(tmp_path):
    n = 24
    m = Mix(n)
    for k in range(n):
        m.tone(k * BAR, (k + 1) * BAR, (55, 330), 0.3)
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 12, "confidence": 0.6},
        {"label": "chorus", "start_bar": 12, "end_bar": 24, "confidence": 0.6}]}
    d = make_track(tmp_path, m.x, n, structure=st, with_waveform=False)
    rec = record.assemble(d)
    assert rec["sections_status"]["status"] == "low_confidence"
    assert "single_chorus_in_view" in rec["sections_status"]["flags"]
    assert "no_energy_features" in rec["sections_status"]["flags"]
    assert [s["label"] for s in rec["sections"]] == ["verse", "chorus"]


def test_missing_grid_is_not_run_not_a_crash(tmp_path):
    d = tmp_path / "02"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"source": {"duration_s": 10.0}}))
    rec = record.assemble(d)
    assert rec["sections"] == [] and rec["sections_status"]["status"] == "not_run"


# ------------------------------------------------------------------ cue-building fields and the invariant check
def test_energy_lead_in_bar_line_and_track_end(edm_track):
    d, _ = edm_track
    rec = record.assemble(d)
    secs = rec["sections"]
    assert all(1 <= s["energy"] <= 8 for s in secs)
    drop = next(s for s in secs if s["label"] == "drop" and s["start_bar"] == 12)
    intro = secs[0]
    assert drop["energy"] > intro["energy"] and drop["energy_change_db"] > 6.0 and intro["energy_change_db"] is None
    assert drop["lead_in_bars"] == 4 and drop["lead_in_s"] == pytest.approx(8 * BAR, abs=1e-3)
    assert secs[0]["lead_in_s"] == 0.0 and secs[0]["lead_in_bars"] == 0
    assert drop["qa"]["bar_line"] in (4, 8) and drop["qa"]["bar_line_cost"] <= 0.25
    assert rec["sections_status"]["track_end_s"] == pytest.approx(60 * BAR, abs=0.05)


def test_invariant_check_catches_off_bar_starts_gaps_and_overruns():
    bars = _bars(8)
    dur = bars[-1]
    good = [{"start_bar": 0, "end_bar": 4, "start_s": 0.0, "end_s": bars[4]},
            {"start_bar": 4, "end_bar": 8, "start_s": bars[4], "end_s": dur}]
    assert sections.check_invariants(good, bars, dur) == []
    off = [dict(good[0]), {**good[1], "start_s": bars[4] + 0.3}]
    assert sections.check_invariants(off, bars, dur)
    gap = [dict(good[0]), {**good[1], "start_bar": 5}]
    assert sections.check_invariants(gap, bars, dur)
    outside = [dict(good[0]), {**good[1], "start_s": dur + 1, "end_s": dur + 2}]
    assert sections.check_invariants(outside, bars, dur)
    assert sections.check_invariants(good[:1], bars, dur)          # does not reach the last bar


def test_the_build_runs_the_invariant_check(monkeypatch, edm_track):
    d, _ = edm_track
    monkeypatch.setattr(sections, "check_invariants", lambda *a: ["forced"])
    with pytest.raises(ValueError, match="invariants"):
        sections.build_sections(_bars(8), 8 * BAR, feat=None, structure=None, lines=[])
    rec = record.assemble(d)                                       # the assembler turns it into a failed block
    assert rec["sections_status"]["status"] == "failed"


# ------------------------------------------------------------------ the track's audio, when its path is given
def test_sections_with_the_audio_file_still_sit_on_bars_and_claim_no_chorus(tmp_path):
    sf = pytest.importorskip("soundfile")
    x, _ = edm()
    d = make_track(tmp_path, x, 60)
    wav = tmp_path / "track.wav"
    sf.write(str(wav), np.clip(x / np.abs(x).max(), -1, 1), SR)
    rec = record.assemble(d, audio_path=wav)
    secs = rec["sections"]
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    assert "audio_features_failed" not in rec["qa"]["flags"]
    assert {12, 28, 36, 52} <= {s["start_bar"] for s in secs}
    assert all(s["start_beat"] == 4 * s["start_bar"] and s["end_beat"] == 4 * s["end_bar"] for s in secs)
    assert all(isinstance(s["uncertain"], bool) for s in secs)
    assert not by_label(secs, "chorus") and not by_label(secs, "verse")
    assert max(s["bars"] for s in secs) <= 16


def test_unreadable_audio_falls_back_to_the_waveform(tmp_path):
    x, _ = edm()
    d = make_track(tmp_path, x, 60)
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not audio")
    ctx = record.load_context(d, audio_path=bad)
    got = sections.build(ctx)
    assert got["sections"] and "audio_features_failed" in ctx.flags


def test_the_last_whole_bar_belongs_to_a_section():
    bars = np.arange(8) * 2.0
    np.testing.assert_allclose(sections._closed(bars, 16.0), np.arange(9) * 2.0)
    np.testing.assert_allclose(sections._closed(bars, 15.95)[-1], 15.95)
    assert len(sections._closed(bars, 15.0)) == 8                     # half a bar is not a bar
