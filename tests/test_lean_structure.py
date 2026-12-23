"""Synthetic tests for reference-lyric structure (djai.lean.structure / lyrics_ref).

No network: LRCLIB is replaced by fake sessions. The songs here are constructed;
they pin the alignment, labelling and bar-snapping rules, not accuracy on real
recordings (that is measured separately on the 30-song set).
"""
import json

import numpy as np
import pytest

from djai.lean import lyrics_ref, structure as S

BAR = 2.0          # 120 BPM, 4/4
BEAT = BAR / 4

VERSE1 = ["walking down the empty road tonight", "counting every light along the way",
          "nobody knows the place i came from", "nobody sees the colour of my day"]
VERSE2 = ["morning breaks across the silver river", "paper boats are sailing out to sea",
          "every stone remembers what we told it", "every wave is bringing you to me"]
PRE = ["hold on hold on a little longer", "the night is turning into gold"]
CHORUS = ["we are fire in the rain", "dancing through the hurricane",
          "never gonna fade away", "we are fire in the rain again"]


def _song(chorus_bars=(20, 40), pickup=0.0):
    """Lines one per 2 bars: intro 4 bars, V1 at 4, PRE at 12 (4 bars), C1 at 16..24,
    V2 at 24, PRE at 32, C2 at 36..44 (bars counted from 0)."""
    plan = [(4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS)]
    lines = []
    for bar0, block in plan:
        for k, text in enumerate(block):
            lines.append({"t": (bar0 + 2 * k) * BAR - pickup, "text": text})
    return lines


def _words(lines, offset=0.0, drop=(), typo=False):
    words = []
    for i, ln in enumerate(lines):
        if i in drop:
            continue
        toks = ln["text"].split()
        for k, w in enumerate(toks):
            t = ln["t"] + offset + 0.25 * k
            if typo and k == 1:
                w = w[:-1] + "x" if len(w) > 3 else w
            words.append({"start": t, "end": t + 0.2, "word": w, "p": 0.9})
    return words


def _record(nbars=60, chorus=None, first_vocal=4):
    bars = (np.arange(nbars + 1) * BAR).tolist()
    mix = [-20.0] * nbars
    for a, b in ((16, 24), (36, 44)):
        for k in range(a, b):
            mix[k] = -12.0
    return {"source": {"duration_s": nbars * BAR, "path": "x.mp3"},
            "grid": {"bars": bars, "beats_per_bar": 4, "beats": (np.arange(nbars * 4 + 1) * BEAT).tolist()},
            "bars": {"mix_db": mix},
            "chorus": {"occurrences": chorus or [{"start_bar": 18, "end_bar": 26}, {"start_bar": 38, "end_bar": 46}]},
            "first_vocal_bar": first_vocal}


def _ref(lines):
    lrc = "\n".join(f"[{int(l['t'] // 60):02d}:{l['t'] % 60:05.2f}] {l['text']}" for l in lines)
    return {"found": True, "provider": "lrclib", "id": 1, "duration": 120.0, "synced": True,
            "syncedLyrics": lrc}


# ------------------------------------------------------------------ LRCLIB helpers
def test_parse_lrc_and_titles():
    lines = lyrics_ref.parse_lrc("[00:01.50] hello\n[00:03.00]\n[01:02.25] world")
    assert [round(l["t"], 2) for l in lines] == [1.5, 3.0, 62.25]
    assert lines[1]["text"] == ""
    assert lyrics_ref.clean_title("Enter Sandman - Remastered 2021") == "Enter Sandman"
    assert lyrics_ref.clean_title("Maria Maria (feat. The Product G&B)") == "Maria Maria"
    assert lyrics_ref.clean_title("Escapism.") == "Escapism"
    assert lyrics_ref.primary_artist("HUGEL/Topic/Arash") == "HUGEL"


def test_best_candidate_prefers_duration_and_synced():
    c = [{"id": 1, "trackName": "Song", "artistName": "A", "duration": 200, "syncedLyrics": "[00:01.00] x"},
         {"id": 2, "trackName": "Song", "artistName": "A", "duration": 241, "syncedLyrics": "[00:01.00] x"},
         {"id": 3, "trackName": "Song", "artistName": "A", "duration": 240, "plainLyrics": "x"},
         {"id": 4, "trackName": "Other", "artistName": "A", "duration": 240, "syncedLyrics": "[00:01.00] x"}]
    assert lyrics_ref.best_candidate(c, 240.0, "Song", "A")["id"] == 2


class _Resp:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _Session:
    def __init__(self, data=None, fail=False):
        self.data, self.fail, self.calls = data, fail, 0

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls += 1
        if self.fail:
            raise ConnectionError("offline")
        if url.endswith("/get"):
            return _Resp(None, 404)
        return _Resp(self.data)


def _track_dir(tmp_path, title="Song", artist="A"):
    d = tmp_path / "tracks" / "01"
    d.mkdir(parents=True)
    rec = _record()
    rec["source"]["duration_s"] = 240.0
    (d / "analysis.json").write_text(json.dumps(rec))
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "playlist24-inputs.json").write_text(json.dumps(
        {"files": [{"order": 1, "filename": f"1. {title}.mp3"}]}))
    return d


def test_fetch_reference_offline_degrades(tmp_path):
    d = _track_dir(tmp_path)
    assert lyrics_ref.fetch_reference(d, offline=True) is None
    assert lyrics_ref.fetch_reference(d, session=_Session(fail=True), timeout=0.1) is None
    assert not (d / "lyrics_ref.json").exists()       # network errors are not cached


def test_fetch_reference_caches_choice(tmp_path):
    d = _track_dir(tmp_path)
    data = [{"id": 7, "trackName": "Song", "artistName": "", "duration": 239.0, "syncedLyrics": "[00:01.00] a b"},
            {"id": 8, "trackName": "Song", "artistName": "", "duration": 180.0, "syncedLyrics": "[00:01.00] a b"}]
    ref = lyrics_ref.fetch_reference(d, session=_Session(data))
    assert ref["id"] == 7
    assert json.loads((d / "lyrics_ref.json").read_text())["id"] == 7
    assert lyrics_ref.fetch_reference(d, offline=True)["id"] == 7      # served from cache


# ------------------------------------------------------------------ alignment
def test_align_lines_recovers_offset_with_asr_noise():
    ref = _song()
    words = _words(ref, offset=1.3, drop={3, 9}, typo=True)
    lines, info = S.align_lines(ref, words)
    assert info["offset_s"] == pytest.approx(1.3, abs=0.05)
    for i, ln in enumerate(lines):
        assert ln["onset"] == pytest.approx(ref[i]["t"] + 1.3, abs=0.05), i
        assert ln["source"] == ("ref_offset" if i in (3, 9) else "asr")
    assert info["coverage"] == pytest.approx((len(ref) - 2) / len(ref))


def test_alignment_does_not_swap_repeated_chorus():
    ref = _song()
    c1 = [i for i, l in enumerate(ref) if l["text"] in CHORUS][:4]
    words = _words(ref, drop=set(c1))           # first chorus not heard by ASR
    lines, _ = S.align_lines(ref, words)
    c2 = [i for i, l in enumerate(ref) if l["text"] in CHORUS][4:]
    for i in c2:
        assert lines[i]["source"] == "asr" and lines[i]["onset"] == pytest.approx(ref[i]["t"], abs=0.05)
    for i in c1:
        assert lines[i]["source"] == "ref_offset"


def test_fold_normalises_accents_and_arabic():
    assert S.fold("Aïcha,") == S.fold("aicha")
    assert S.fold("أحبك") == S.fold("احبك")
    assert S.tokenize("J'me tire (oh)", strip_parens=True) == ["j", "me", "tire"]


# ------------------------------------------------------------------ repetition labelling
def test_repetition_labels_verse_prechorus_chorus():
    rec = _record()
    ref = _song()
    st = S.build_structure(rec, _words(ref), _ref(ref))
    labels = [(s["label"], s["start_bar"], s["end_bar"]) for s in st["sections"]]
    assert ("verse", 4, 12) in labels
    assert ("prechorus", 12, 16) in labels
    assert ("chorus", 16, 24) in labels
    assert ("chorus", 36, 44) in labels
    assert st["verse1"]["start_bar"] == 4
    assert st["mix_chorus"]["start_bar"] == 16 and st["mix_chorus"]["end_bar"] == 24
    assert st["source"] == "lrclib+asr" and st["reference"]["coverage"] == 1.0
    assert st["cue_violations"] == []


def test_best_pattern_prefers_multi_line_chorus_over_one_repeated_line():
    c = [0, 1, 2, 3, 9, 9, 9, 9, 4, 5, 0, 1, 2, 3, 9, 9, 9, 9]
    assert set(S.best_pattern(c)) >= {0, 1, 2, 3}


# ------------------------------------------------------------------ bar snapping
def test_pickup_snapping():
    bars = np.arange(20) * BAR
    on = S.snap_start(10 * BAR - 0.3 * BEAT, bars, 4)        # last half beat before bar 10
    assert on["bar"] == 10 and on["pickup"] and on["confident"]
    on = S.snap_start(10 * BAR + 0.3 * BEAT, bars, 4)        # just after the downbeat
    assert on["bar"] == 10 and not on["pickup"] and on["confident"]
    on = S.snap_start(10 * BAR - 0.8 * BEAT, bars, 4)        # earlier than the pickup window
    assert on["bar"] == 10 and not on["confident"]


def test_phrase_phase_decides_ambiguous_start():
    bars = np.arange(40) * BAR
    t = 13 * BAR + 1.8 * BEAT                                 # beat ~2.8 of bar 13
    assert S.snap_start(t, bars, 4, phase=None)["bar"] == 13
    assert S.snap_start(t, bars, 4, phase=2)["bar"] == 14   # 14 % 4 == 2 -> long pickup
    assert S.snap_start(t, bars, 4, phase=1)["bar"] == 13


def test_section_pickup_in_built_structure():
    rec = _record()
    ref = _song(pickup=0.4 * BEAT)                            # every line starts 0.4 beat early
    st = S.build_structure(rec, _words(ref), _ref(ref))
    assert st["verse1"]["start_bar"] == 4 and st["verse1"]["pickup"]
    assert all(c["pickup"] for c in st["choruses"])
    assert [c["start_bar"] for c in st["choruses"]] == [16, 36]


def test_phrase_end_and_chorus_tail_trim():
    bars = np.arange(60) * BAR
    # last word ends in bar 22 -> chorus from 16 rounds to the 8-bar phrase
    assert S._phrase_end(16, 22.5 * BAR, bars, 40) == 24
    assert S._phrase_end(16, 22.5 * BAR, bars, 22) == 22    # never past the next section


# ------------------------------------------------------------------ fallbacks
def test_no_reference_falls_back_to_asr_or_analysis():
    rec = _record()
    ref = _song()
    st = S.build_structure(rec, _words(ref), None)
    assert st["source"] in ("asr_only", "fallback_analysis")
    assert st["reference"] is None and st["choruses"]
    st = S.build_structure(rec, [], None)
    assert st["source"] == "fallback_analysis"
    assert [(c["start_bar"], c["end_bar"]) for c in st["choruses"]] == [(18, 26), (38, 46)]
    assert st["verse1"]["start_bar"] == 4
    assert st["mix_chorus"]["start_bar"] == 18


def test_run_track_offline_writes_structure(tmp_path):
    d = _track_dir(tmp_path)
    ref = _song()
    (d / "asr.json").write_text(json.dumps({"words": _words(ref)}))
    st = S.run_track(d, offline=True)                        # no cache, no network -> no reference
    assert st["reference"] is None
    out = json.loads((d / "structure.json").read_text())
    assert out["version"] == 1 and out["source"] in ("asr_only", "fallback_analysis")
    for key in ("sections", "verse1", "choruses", "mix_chorus", "warnings"):
        assert key in out


def test_a_section_ending_on_a_line_without_a_reference_place_is_not_tagged():
    from djai.lean.structure.build import _tag_reference_lines

    lines = [{"onset": 1.0, "ref_index": 0}, {"onset": 2.0}]
    sections = [{"lines": [0, 1]}, {"lines": [0, 0]}]
    _tag_reference_lines(sections, lines)
    assert "ref_lines" not in sections[0] and sections[1]["ref_lines"] == [0, 0]
