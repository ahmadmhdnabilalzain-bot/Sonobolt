"""Synthetic tests for phrase-consistent sections (DJAI-063) and the v2 switch-over.

Covers ``phrases.phrase_lattice``, ``sections.boundary_strength``,
``structure.phrase_snap`` (phrase-downbeat snapping, chorus lead-in merge,
chorus lengths, repeat consistency, QA) and ``upgrade.promote_v2`` /
``remap_structure``. Features are constructed, not computed from audio.
"""
import json

import numpy as np

from djai.lean import structure as S
from djai.lean.grid import Grid
from djai.lean.phrases import phrase_lattice
from djai.lean.sections import boundary_strength
from djai.lean.upgrade import promote_v2, remap_structure

BAR = 2.0
BEAT = BAR / 4


def _feat(nbars, blocks, seed=0, drums_from=None):
    """Per-bar features: ``blocks`` = [(start_bar, block_id)]; bars of the same
    block id get the same chroma/MFCC sequence (bar k of the block -> pattern k),
    so repeated blocks are similar bar by bar; levels step at block starts."""
    rng = np.random.default_rng(seed)
    pats = {}
    chroma = np.zeros((nbars, 48))
    mfcc = np.zeros((nbars, 13))
    level = np.zeros(nbars)
    starts = [b for b, _ in blocks] + [nbars]
    for (b0, bid), b1 in zip(blocks, starts[1:]):
        if bid not in pats:
            pats[bid] = (rng.random((32, 48)), rng.normal(size=(32, 13)) * 3, -30 + 4 * len(pats))
        ch, mf, lv = pats[bid]
        for k in range(b0, b1):
            chroma[k] = ch[(k - b0) % 32]
            mfcc[k] = mf[(k - b0) % 32]
            level[k] = lv
    drums = level.copy()
    if drums_from is not None:
        drums[:drums_from] = -90.0
    beat = lambda x: np.repeat(x, 4).tolist()
    return {"version": 2, "nbars": nbars, "bar_beat_index": 0, "beats_per_bar": 4,
            "chroma": chroma.tolist(), "mfcc": mfcc.tolist(),
            "db": {"mix": level.tolist(), "drums": drums.tolist(), "bass": level.tolist()},
            "beat_db": {"mix": beat(level), "drums": beat(drums), "bass": beat(level)}}


def _line(text, t, dur=1.5, source="asr"):
    return {"text": text, "onset": t, "end": t + dur, "source": source, "match_ratio": 1.0,
            "tokens": text.split(), "class_tokens": text.split()}


def _sec(label, start_bar, first, last, lines, snap_rule="nearest"):
    return {"label": label, "start_bar": start_bar, "first_word_s": lines[first]["onset"],
            "lines": [first, last], "last_word_end_s": lines[last]["end"], "lyric_conf": 1.0,
            "confidence": 0.6, "snap_rule": snap_rule, "gap_before": False}


# ------------------------------------------------------------------ lattice
def test_phrase_lattice_keeps_phase_and_ignores_a_lone_off_phase_peak():
    s = np.zeros(65)
    s[[2, 10, 18, 26, 34, 42, 50, 58]] = 1.0          # 8-bar boundaries, phase 2
    s[29] = 0.5                                       # one weaker off-phase bump
    lat = phrase_lattice(s)
    assert {2, 10, 18, 26, 34, 42, 50, 58} <= set(lat["bars"])
    assert 29 not in lat["bars"] and lat["shifts"] == []
    assert all((b - 2) % 4 == 0 for b in lat["bars"])


def test_phrase_lattice_shifts_for_a_real_two_bar_extension():
    s = np.zeros(65)
    s[[0, 8, 16, 24]] = 1.0
    s[[34, 42, 50, 58]] = 1.0                         # a 10-bar phrase, then the grid continues
    lat = phrase_lattice(s)
    assert {24, 34, 42, 50, 58} <= set(lat["bars"])
    assert lat["shifts"] and lat["shifts"][0]["length"] % 4 == 2


def test_boundary_strength_peaks_at_band_entries_not_vocals():
    f = _feat(48, [(0, "i"), (8, "v"), (24, "c"), (40, "v")], drums_from=8)
    f["beat_db"]["vocals"] = np.repeat(np.where(np.arange(48) >= 7, -20.0, -90.0), 4).tolist()  # pickup bar 7
    bs = boundary_strength(f)
    tot = np.asarray(bs["total"])
    assert int(np.argmax(tot[4:12])) + 4 == 8                  # the drum entry, not the vocal pickup bar 7
    assert tot[24] > np.median(tot) and tot[40] > np.median(tot)


# ------------------------------------------------------------------ phrase snap
def _bars(n=80):
    return np.arange(n + 1) * BAR


def test_late_word_section_moves_to_the_phrase_downbeat():
    """First word 1.5 beats before bar 24 (a long pickup): the lyric rule took the
    late-entry reading (bar 23); the band's phrase one is 24."""
    bars = _bars()
    f = _feat(80, [(0, "i"), (8, "v"), (24, "c"), (40, "v"), (56, "c"), (72, "o")], drums_from=8)
    lines = [_line("verse line one", 8 * BAR + 0.05), _line("verse line two", 12 * BAR),
             _line("we are fire", 23 * BAR + 2.5 * BEAT), _line("in the rain", 26 * BAR),
             _line("verse two", 40 * BAR + 0.05), _line("we are fire", 56 * BAR - 0.2 * BEAT),
             _line("in the rain", 58 * BAR)]
    secs = [_sec("verse", 8, 0, 1, lines, "beat1"), _sec("chorus", 23, 2, 3, lines),
            _sec("verse", 40, 4, 4, lines, "beat1"), _sec("chorus", 56, 5, 6, lines, "pickup")]
    out, qa, _ = S.phrase_snap(secs, lines, bars, 4, f)
    ch = [s for s in out if s["label"] == "chorus"]
    assert [c["start_bar"] for c in ch] == [24, 56]
    assert ch[0]["moved_from"] == 23 and ch[0]["qa"]["phrase_aligned"]
    assert ch[0]["qa"]["first_word"] == "long_pickup" and ch[0]["pickup"]
    assert all(c["qa"]["repeat_consistent"] for c in ch)
    assert qa["applied"] and any("23->24" in m for m in qa["moved"])


def test_one_line_lead_in_merges_into_the_chorus():
    """'3 Daqat' case: a one-line lead-in at bar 32 (labelled pre-chorus), chorus
    lyric from bar 34; the phrase one is 32 -> the chorus starts there, 16 bars."""
    bars = _bars(96)
    f = _feat(96, [(0, "i"), (16, "v"), (32, "c"), (48, "x"), (56, "v"), (64, "c"), (80, "o")], drums_from=16)
    lines = [_line("verse a", 16 * BAR + 0.1), _line("verse b", 24 * BAR + 0.1),
             _line("when did love last", 32 * BAR + 0.1), _line("my heart or a dream", 34 * BAR + 0.1),
             _line("chorus two", 40 * BAR), _line("chorus end", 46 * BAR, dur=2.5),
             _line("verse c", 56 * BAR + 0.1),
             _line("when did love last", 64 * BAR + 0.1), _line("my heart or a dream", 66 * BAR + 0.1),
             _line("chorus two", 72 * BAR), _line("chorus end", 78 * BAR, dur=2.5)]
    secs = [_sec("verse", 16, 0, 1, lines, "beat1"), _sec("prechorus", 32, 2, 2, lines, "beat1"),
            _sec("chorus", 34, 3, 5, lines, "beat1"), _sec("verse", 56, 6, 6, lines, "beat1"),
            _sec("prechorus", 64, 7, 7, lines, "beat1"), _sec("chorus", 66, 8, 10, lines, "beat1")]
    out, qa, warn = S.phrase_snap(secs, lines, bars, 4, f)
    ch = [s for s in out if s["label"] == "chorus"]
    assert [(c["start_bar"], c["end_bar"]) for c in ch] == [(32, 48), (64, 80)]
    assert all(c["start_rule"].startswith("lead_in") and c["qa"]["lead_in"] == "when did love last" for c in ch)
    assert not [s for s in out if s["label"] == "prechorus"]          # the one-line pre-chorus is gone
    assert ch[0]["first_word_s"] == lines[2]["onset"]
    assert any("merged into chorus" in w for w in warn)
    v = [s for s in out if s["label"] == "verse"]
    assert v[0]["end_bar"] == 32


def test_correct_structure_is_left_alone():
    bars = _bars()
    f = _feat(80, [(0, "i"), (8, "v"), (24, "c"), (40, "v"), (56, "c"), (72, "o")], drums_from=8)
    lines = [_line("verse a", 8 * BAR + 0.1), _line("chorus a", 24 * BAR - 0.2 * BEAT),
             _line("chorus b", 30 * BAR, dur=3.0), _line("verse b", 40 * BAR + 0.1),
             _line("chorus a", 56 * BAR + 0.1), _line("chorus b", 62 * BAR, dur=3.0)]
    secs = [_sec("verse", 8, 0, 0, lines, "beat1"), _sec("chorus", 24, 1, 2, lines, "pickup"),
            _sec("verse", 40, 3, 3, lines, "beat1"), _sec("chorus", 56, 4, 5, lines, "beat1")]
    out, qa, _ = S.phrase_snap(secs, lines, bars, 4, f)
    assert qa["moved"] == []
    assert [(s["label"], s["start_bar"]) for s in out if s.get("first_word_s") is not None] == \
        [("verse", 8), ("chorus", 24), ("verse", 40), ("chorus", 56)]
    ch = [s for s in out if s["label"] == "chorus"]
    # words end after 8 bars but the band's chorus block runs to the next section (bar 40 / 72):
    # the chorus ends where the next section starts (DJAI-077b), 16 bars
    assert [c["end_bar"] - c["start_bar"] for c in ch] == [16, 16]
    assert all(c["qa"]["length_ok"] and c["qa"]["phrase_aligned"] for c in ch)


def test_chorus_end_prefers_8_or_16_bars():
    lat = set(range(0, 100, 4))
    assert S._chorus_end(16, 14, 60, lat) == (32, "16_bars")
    assert S._chorus_end(16, 7, 60, lat) == (24, "8_bars")
    assert S._chorus_end(16, 10, 60, lat)[0] == 32           # 2 bars of words over 8 -> 16, not 10
    assert S._chorus_end(16, 11, 28, lat) == (28, "12_bars")  # next section at +12: rare length, allowed
    assert S._chorus_end(16, 2, 19, lat) == (19, "next_section")


def test_repeat_consistency_detects_a_misplaced_occurrence():
    f = _feat(80, [(0, "i"), (8, "v"), (24, "c"), (40, "v"), (56, "c"), (72, "o")], drums_from=8)
    from djai.lean.sections import bar_similarity
    Ssim = bar_similarity(f)
    ok = S.repeat_consistency([24, 56], Ssim, 16)
    assert [r["best_shift"] for r in ok] == [0, 0] and ok[0]["margin"] > 0
    bad = S.repeat_consistency([24, 58], Ssim, 16)
    assert bad[1]["best_shift"] == -2


def test_build_structure_with_features_writes_qa():
    from test_lean_structure import _record, _ref, _song, _words

    rec = _record()
    ref = _song()
    f = _feat(60, [(0, "i"), (4, "v"), (12, "p"), (16, "c"), (24, "v2"), (32, "p"), (36, "c"), (44, "o")],
              drums_from=4)
    st = S.build_structure(rec, _words(ref), _ref(ref), features=f)
    assert st["qa"]["phrase"]["applied"] and st["method"] == S.METHOD
    assert [c["start_bar"] for c in st["choruses"]] == [16, 36]
    assert st["verse1"]["start_bar"] == 4
    assert all("qa" in s for s in st["sections"])
    assert st["qa"]["status"] in ("ok", "check") and 0 <= st["qa"]["confidence"] <= 1
    st0 = S.build_structure(rec, _words(ref), _ref(ref))           # no features: lyric-only, flagged
    assert st0["qa"]["phrase"]["applied"] is False and st0["method"] == "lyrics"


# ------------------------------------------------------------------ v2 switch-over
def _grid(beats, idx):
    return Grid(beats=np.asarray(beats, float), bar_beat_index=idx, beats_per_bar=4, bpm=120.0,
                regular=True, drift_s=0.0, duration=float(beats[-1]) + 0.5)


def test_promote_v2_backs_up_and_remaps_structure(tmp_path):
    beats = np.arange(200) * BEAT
    g1, g2 = _grid(beats, 2), _grid(beats, 0)          # v2 beat 1 two beats earlier than v1
    d = tmp_path / "01"
    d.mkdir()
    v1 = {"grid": g1.to_json(), "chorus": {"occurrences": []}}
    v2 = {"version": 2, "grid": g2.to_json(), "bar_offset_vs_v1": {"beats": 2, "bars": -1},
          "bar_map_v1_to_v2": [], "chorus": {"occurrences": []}}
    (d / "analysis.json").write_text(json.dumps(v1))
    (d / "analysis_v2.json").write_text(json.dumps(v2))
    b1 = g1.bars
    fw = float(b1[10] - 0.1)                              # verse 1 first word just before v1 bar 10
    st = {"version": 1, "sections": [
        {"label": "intro", "index": 0, "start_bar": 0, "end_bar": 10, "first_word_s": None},
        {"label": "verse", "index": 0, "start_bar": 10, "end_bar": 20, "first_word_s": fw},
        {"label": "chorus", "index": 0, "start_bar": 20, "end_bar": 28, "first_word_s": float(b1[20])}]}
    st["verse1"], st["choruses"], st["mix_chorus"] = st["sections"][1], [st["sections"][2]], st["sections"][2]
    (d / "structure.json").write_text(json.dumps(st))
    rep = promote_v2(d)
    assert json.loads((d / "analysis_v1.json").read_text()) == v1
    a = json.loads((d / "analysis.json").read_text())
    assert a["version"] == 2 and a["canonical"]["v1_backup"] == "analysis_v1.json"
    assert len(a["bar_map_v1_to_v2"]) == len(b1)
    assert json.loads((d / "structure_v1.json").read_text()) == st
    new = json.loads((d / "structure.json").read_text())
    b2 = g2.bars
    assert new["bars_version"] == 2 and rep["structure"]["resnapped"]
    v = new["verse1"]
    assert abs(b2[v["start_bar"]] - fw) < BAR / 2        # re-snapped from the first word on the v2 grid
    assert new["sections"][0]["start_bar"] == 0
    starts = [s["start_bar"] for s in new["sections"]]
    assert starts == sorted(starts)
    for s, nxt in zip(new["sections"], new["sections"][1:]):
        assert s["end_bar"] == nxt["start_bar"]
    promote_v2(d)                                         # idempotent: backups untouched
    assert json.loads((d / "analysis_v1.json").read_text()) == v1
    assert json.loads((d / "structure_v1.json").read_text()) == st


def test_remap_structure_same_phase_is_the_bar_map():
    beats = np.arange(100) * BEAT
    g = _grid(beats, 0)
    st = {"sections": [{"label": "verse", "index": 0, "start_bar": 3, "end_bar": 9, "first_word_s": 6.0}],
          "verse1": {"label": "verse", "index": 0}, "choruses": [], "mix_chorus": None}
    out = remap_structure(st, g, g, list(range(len(g.bars))), 0)
    assert out["sections"][0]["start_bar"] == 3 and out["sections"][0]["end_bar"] == 9
    assert out["verse1"]["start_bar"] == 3 and not out["remap_v1_to_v2"]["resnapped"]


def test_long_lead_is_not_a_pickup_and_band_cannot_push_later():
    """Say It Right regression: the first word 2.8 beats before the band's phrase
    one (bass entry at 33) -> the line starts in bar 32, so the chorus is 32."""
    bars = _bars()
    f = _feat(80, [(0, "i"), (9, "v"), (33, "c"), (49, "v"), (65, "o")], drums_from=9)
    lines = [_line("verse", 9 * BAR + 0.05), _line("oh you dont mean", 32 * BAR + 1.2 * BEAT, dur=3.0),
             _line("nothing at all", 36 * BAR, dur=3.0), _line("verse two", 49 * BAR + 0.05)]
    secs = [_sec("verse", 9, 0, 0, lines, "beat1"), _sec("chorus", 32, 1, 2, lines),
            _sec("verse", 49, 3, 3, lines, "beat1")]
    out, _, _ = S.phrase_snap(secs, lines, bars, 4, f)
    ch = [s for s in out if s["label"] == "chorus"][0]
    assert ch["start_bar"] == 32 and ch["qa"]["first_word"] == "late_entry"
    c = S.start_candidates(10 * BAR - 1.2 * BEAT, bars, 4, max_pickup=S.MAX_PICKUP_BEATS)
    assert set(c) == {9, 10}                                   # 1.2-beat pickup: both readings
    c = S.start_candidates(10 * BAR - 2.5 * BEAT, bars, 4, max_pickup=S.MAX_PICKUP_BEATS)
    assert set(c) == {9}                                       # 2.5 beats early: not a pickup
    c = S.start_candidates(10 * BAR - 0.5 * BEAT, bars, 4, max_pickup=S.MAX_PICKUP_BEATS)
    assert set(c) == {10}                                      # beat 4: a pickup, not a late entry


# ------------------------------------------------------------------ DJAI-064: re-barring, title hook
def test_confirmed_shift_needs_vote_and_tracker_and_rebar_makes_a_5_beat_bar():
    from djai.lean.grid import confirmed_phase_shifts, rebar

    beats = np.arange(400) * BEAT
    vote = {"phase": 2, "sections": [{"start_beat": 0, "end_beat": 256, "phase": 2, "margin": 0.6},
                                     {"start_beat": 256, "end_beat": 400, "phase": 3, "margin": 0.5}]}
    segs = [{"start_beat": 0, "end_beat": 264, "phase": 2}, {"start_beat": 264, "end_beat": 400, "phase": 3}]
    downs = [np.r_[np.arange(2, 250, 4), np.arange(251, 400, 4)]]           # trackers switch at beat 251
    sh = confirmed_phase_shifts(vote, segs, 400, 4, down_sets=downs)
    assert len(sh) == 1 and sh[0]["start_beat"] == 251 and sh[0]["phase"] == 3
    assert confirmed_phase_shifts(vote, segs[:1], 400, 4) == []              # tracker does not agree
    weak = {**vote, "sections": [vote["sections"][0], {**vote["sections"][1], "margin": 0.1}]}
    assert confirmed_phase_shifts(weak, segs, 400, 4) == []                  # vote too weak
    g, odd = rebar(_grid(beats, 2), sh)
    d = g.downbeat_beats()
    assert list(d[:3]) == [2, 6, 10] and 251 in d and 255 in d
    assert odd == [{"bar": int(np.where(d == 251)[0][0]) - 1, "beats": 5, "at_s": round(float(beats[246]), 2)}]
    assert len(g.bar_beats(len(d) - 2)) == 4
    g2 = Grid.from_json(json.loads(json.dumps(g.to_json())))                 # round trip keeps the bars
    assert np.allclose(g2.bars, g.bars)


def test_title_hook_rules():
    def L(text):
        t = text.split()
        return {"text": text, "tokens": t, "class_tokens": t}
    # verse-refrain: every stanza ends on the title line; the stanza that recurs is the chorus
    st = [["so close no matter how far", "forever trusting who we are", "and nothing else matters"],
          ["never opened myself this way", "life is ours we live it", "and nothing else matters"],
          ["trust i seek and i find", "every day for us something new", "and nothing else matters"]]
    seq = st[0] + st[1] + st[2] + st[1] + st[2]
    lines = [L(x) for x in seq]
    cls = S.line_classes(lines)
    mask, info = S.title_hook(lines, cls, None, [True] * len(lines), "Nothing Else Matters - Remastered 2021")
    assert info["rule"] == "verse_refrain" and info["occurrences"] == 2
    assert not any(mask[:3])                                             # first stanza = verse 1
    # title block: the repetition chorus has no title words -> the repeated title block wins
    seq = ["plenty more", "hope for the night", "you can see my eyes", "i adore you baby", "cant ignore you",
           "plenty more", "hope for the night", "verse two line", "i adore you baby", "cant ignore you"]
    lines = [L(x) for x in seq]
    cls = S.line_classes(lines)
    is_ch = [x in ("plenty more", "hope for the night") for x in seq]
    mask, info = S.title_hook(lines, cls, None, is_ch, "I Adore You (feat. Daecolm)")
    assert info["rule"] == "title_block" and [i for i, m in enumerate(mask) if m] == [3, 4, 8, 9]
    # a chorus that holds the title stands
    assert S.title_hook(lines, cls, None, mask, "I Adore You")[0] is None


def test_near_silent_opening_is_intro_and_opening_prechorus_is_verse():
    """DJAI-065 (song 25): a lyric 'chorus' sung over a near-silent stomp opening is the
    intro; the first sung block after it, labelled pre-chorus, is verse 1."""
    db = [-45.0] * 5 + [-26.0] * 4 + [-25.0] * 31
    rec = {"bars": {"mix_db": db}, "grid": {"bars": list(np.arange(41) * BAR)}}
    sec = lambda lab, a, b: {"label": lab, "start_bar": a, "end_bar": b, "first_word_s": a * BAR + 0.1}
    secs = [{"label": "intro", "start_bar": 0, "end_bar": 1, "first_word_s": None}, sec("chorus", 1, 9),
            sec("prechorus", 9, 13), sec("chorus", 13, 21), sec("verse", 21, 29), sec("chorus", 29, 37)]
    out, warn = S.level_check_sections(secs, rec)
    assert [(s["label"], s["start_bar"], s["end_bar"]) for s in out][:3] == \
        [("intro", 0, 9), ("verse", 9, 13), ("chorus", 13, 21)]
    v1, ch, mix = S.pick_cues(out)
    assert v1["start_bar"] == 9 and ch[0]["start_bar"] == 13
    db2 = [-25.0] * 40                                         # nothing quiet: unchanged
    out2, w2 = S.level_check_sections(secs, {"bars": {"mix_db": db2}, "grid": rec["grid"]})
    assert w2 == [] and [s["label"] for s in out2] == [s["label"] for s in secs]


def test_chorus_opening_calls_and_single_quiet_first_line_stay_in_the_chorus():
    """DJAI-066: 'Exit light / Enter night' (two <= 2-word calls) open the chorus even
    when the last chorus repeats only 'Take my hand ...'; one quieter opening line
    (sung before the drop) is not a pre-chorus."""
    c = [0, 1, 2, 3, 4, 5, 6, 2, 3, 4, 5, 7, 4, 5]
    ntok = [5, 5, 2, 2, 3, 6, 5, 2, 2, 3, 6, 5, 3, 6]
    S1, _ = S.chorus_lines(c, None, ntok)
    assert {2, 3, 4, 5} <= S1
    S0, _ = S.chorus_lines(c, None)                            # without token counts: the old trim
    assert 2 not in S0 and {4, 5} <= S0
    c2 = [0, 1, 2, 3, 4, 5, 9, 2, 3, 4, 5, 8]
    loud = [-20, -20, -19, -14, -14, -14, -20, -19, -14, -14, -14, -20]
    S2, _ = S.chorus_lines(c2, loud)
    assert 2 in S2                                            # 1 quieter line: still chorus
