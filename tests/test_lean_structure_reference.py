"""Chorus-boundary rules fixed against published section labels (DJAI-077).

Synthetic songs only; they pin the rules that the 30-song comparison with
published [Verse]/[Pre-Chorus]/[Chorus] labels motivated (accuracy itself is
measured in work/ against work/structure_reference.json, not here).
"""
import json

import numpy as np

from djai.lean import lyrics_ref, structure as S

BAR = 2.0
BEAT = BAR / 4

VERSE1 = ["walking down the empty road tonight", "counting every light along the way",
          "nobody knows the place i came from", "nobody sees the colour of my day"]
VERSE2 = ["morning breaks across the silver river", "paper boats are sailing out to sea",
          "every stone remembers what we told it", "every wave is bringing you to me"]
PRE = ["hold on hold on a little longer", "the night is turning into gold"]
CHORUS = ["we are fire in the rain", "dancing through the hurricane",
          "never gonna fade away", "shining brighter every day"]


def _record(nbars=64, loud=((16, 24), (36, 44))):
    mix = [-20.0] * nbars
    for a, b in loud:
        for k in range(a, b):
            mix[k] = -12.0
    return {"source": {"duration_s": nbars * BAR, "path": "x.mp3"},
            "grid": {"bars": (np.arange(nbars + 1) * BAR).tolist(), "beats_per_bar": 4,
                     "beats": (np.arange(nbars * 4 + 1) * BEAT).tolist()},
            "bars": {"mix_db": mix}, "chorus": {"occurrences": []}, "first_vocal_bar": 4}


def _lines(plan):
    out = []
    for bar0, block in plan:
        for k, text in enumerate(block):
            out.append({"t": (bar0 + 2 * k) * BAR, "text": text})
    return out


def _words(lines):
    words = []
    for ln in lines:
        for k, w in enumerate(ln["text"].split()):
            t = ln["t"] + 0.25 * k
            words.append({"start": t, "end": t + 0.2, "word": w, "p": 0.9})
    return words


def _ref(lines, rid=1):
    lrc = "\n".join(f"[{int(l['t'] // 60):02d}:{l['t'] % 60:05.2f}] {l['text']}" for l in lines)
    return {"found": True, "provider": "lrclib", "id": rid, "duration": 128.0, "synced": True, "syncedLyrics": lrc}


def _choruses(st):
    return [(s["start_bar"], s["end_bar"]) for s in st["sections"] if s["label"] == "chorus"]


# ------------------------------------------------------------------ chorus line set
def test_long_lead_lines_stay_prechorus():
    # verse, pre(2,3), chorus(4..7) / verse, pre, chorus / chorus: the pre lines always precede the
    # chorus and are as loud, but they are full lines -> pre-chorus (published labels 21, 24)
    c = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5, 6, 7, 4, 5, 6, 7]
    S_, info = S.chorus_lines(c, [-12.0] * len(c), [6] * len(c))
    assert S_ == {4, 5, 6, 7} and info["added_lead"] == []
    # a short call ("Monday") right before every chorus still opens it - one line at most
    ntok = [6] * len(c)
    for i, v in enumerate(c):
        if v == 3:
            ntok[i] = 1
    S2, info2 = S.chorus_lines(c, [-12.0] * len(c), ntok)
    assert S2 == {3, 4, 5, 6, 7} and info2["added_lead"] == [3]


def test_one_repeated_hook_line_does_not_trim_the_chorus():
    # chorus = 2,3,4 + "give me everything tonight" x4: the (9, 9) suffix repeats more often,
    # but a single repeated line is no evidence that 2,3,4 are a pre-chorus (published label 22)
    c = [0, 1, 2, 3, 4, 9, 9, 9, 9, 5, 6, 2, 3, 4, 9, 9, 9, 9, 7, 8, 2, 3, 4, 9, 9, 9, 9]
    S_, _ = S.chorus_lines(c, None, [5] * len(c))
    assert {2, 3, 4, 9} <= S_


def test_prechorus_not_lumped_into_chorus_in_built_structure():
    # the last chorus comes without its pre-chorus; pre and chorus equally loud
    plan = [(4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS), (44, CHORUS)]
    lines = _lines(plan)
    st = S.build_structure(_record(loud=((12, 52),)), _words(lines), _ref(lines))
    ch = _choruses(st)
    assert ch[0][0] == 16 and ch[1][0] == 36
    assert ("prechorus", 12, 16) in [(s["label"], s["start_bar"], s["end_bar"]) for s in st["sections"]]


def test_intro_and_outro_hook_mentions_are_not_choruses():
    hook = CHORUS[:1]
    plan = [(0, hook), (4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS),
            (48, hook), (50, hook)]
    lines = _lines(plan)
    st = S.build_structure(_record(), _words(lines), _ref(lines))
    assert _choruses(st) == [(16, 24), (36, 44)]
    labels = [s["label"] for s in st["sections"]]
    assert labels[0] == "intro" and "outro" in labels
    assert st["verse1"]["start_bar"] == 4


# ------------------------------------------------------------------ verse-refrain (27)
def test_refrain_line_is_not_the_chorus_start():
    """Stanzas end on the title line T; the repetition chorus opened on T. The chorus is
    the louder title-free block sung right after a stanza (published [Chorus] of 27)."""
    T = "and nothing else matters"
    A = ["so close no matter how far", "couldnt be much more from the heart", "forever trusting who we are"]
    B = ["never opened myself this way", "life is ours we live it our way", "all these words i dont just say"]
    N = ["never cared for what they do", "never cared for what they know", "but i know"]
    text = A + [T] + B + [T] + N + A + [T] + N + B + [T] + N + A + [T]
    lines = [{"text": t, "class_tokens": S.tokenize(t)} for t in text]
    cls = S.line_classes(lines)
    loud = [-13.0 if t in N else -16.0 for t in text]
    is_ch = [t == T or t in N for t in text]          # repetition chorus opens on the title line
    mask, info = S.title_hook(lines, cls, loud, is_ch, "Nothing Else Matters")
    assert info["rule"] == "after_refrain"
    assert [t for t, m in zip(text, mask) if m] == N * 3      # 'So close ... T' stanzas are verses


# ------------------------------------------------------------------ published labels
def test_section_kind_mapping():
    k = lyrics_ref.section_kind
    assert k("[Pre-Chorus]") == "prechorus" and k("Post-Coro") == "postchorus" and k("Coro") == "chorus"
    assert k("Refrain", has_chorus_label=False) == "chorus" and k("Refrain", has_chorus_label=True) == "refrain"
    assert k("Couplet 2") == "verse" and k("Pré-refrain 1") == "prechorus" and k("Puente") == "bridge"


def test_published_labels_decide_when_cached(tmp_path):
    plan = [(4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS)]
    lines = _lines(plan)
    ref = _ref(lines, rid=7)
    # the page calls the two PRE lines part of the chorus
    secs = [{"label": "Verse 1", "kind": "verse", "lines": [0, 3]}, {"label": "Chorus", "kind": "chorus", "lines": [4, 9]},
            {"label": "Verse 2", "kind": "verse", "lines": [10, 13]}, {"label": "Chorus", "kind": "chorus", "lines": [14, 19]}]
    rec = {"version": 1, "lrclib_id": 7, "n_lines": 20, "source": "https://example.org/x", "source_type": "lyrics_site",
           "sections": secs}
    (tmp_path / "section_ref.json").write_text(json.dumps(rec))
    sref = lyrics_ref.load_section_reference(tmp_path, ref)
    assert sref is not None
    st = S.build_structure(_record(), _words(lines), ref, section_ref=sref)
    assert [c[0] for c in _choruses(st)] == [12, 32]
    assert st["section_reference"]["applied"] is True
    # automatic detection (no labels) keeps the pre-chorus apart
    st0 = S.build_structure(_record(), _words(lines), ref)
    assert [c[0] for c in _choruses(st0)] == [16, 36] and st0["section_reference"]["applied"] is False
    # labels mapped on other LRCLIB lyrics, or not published, are ignored
    assert lyrics_ref.load_section_reference(tmp_path, _ref(lines, rid=8)) is None
    assert lyrics_ref.load_section_reference(tmp_path, _ref(lines[:-1], rid=7)) is None
    (tmp_path / "section_ref.json").write_text(json.dumps({**rec, "source_type": "manual"}))
    assert lyrics_ref.load_section_reference(tmp_path, ref) is None


def test_import_section_reference_writes_published_only(tmp_path):
    for sid in ("01", "02"):
        (tmp_path / sid).mkdir()
    data = {"songs": {"01": {"lrclib_id": 1, "n_lines": 4, "source": "u", "source_type": "chord_sheet",
                             "sections": [{"label": "Chorus", "kind": "chorus", "lines": [0, 3]}]},
                      "02": {"lrclib_id": 2, "n_lines": 4, "source": None, "source_type": "manual",
                             "sections": [{"label": "Chorus", "kind": "chorus", "lines": [0, 3]}]}}}
    p = tmp_path / "ref.json"
    p.write_text(json.dumps(data))
    assert lyrics_ref.import_section_reference(p, tmp_path) == ["01"]
    assert (tmp_path / "01" / "section_ref.json").exists() and not (tmp_path / "02" / "section_ref.json").exists()


# ------------------------------------------------------------------ chorus end for mixing (DJAI-077b)
def test_chorus_end_is_the_next_section_start():
    flat = np.zeros(80)
    lat = {16, 20, 24, 28, 32}
    # next lyric section right after the words: its start, also for 9 / 12-bar choruses
    assert S.chorus_end(16, 8, 25, flat, lat) == (25, "next_section")
    assert S.chorus_end(16, 11, 28, flat, lat) == (28, "next_section")
    assert S.chorus_end(16, 4, 20, flat, lat) == (20, "next_section")
    # instrumental after the words: the first phrase end with a band change
    band = np.zeros(80)
    band[24], band[28], band[32] = 0.2, 0.9, 0.3        # the band changes at 28, not at 24 (8 bars)
    assert S.chorus_end(16, 7, 40, band, lat) == (28, "band_change")
    band[24] = 0.6
    assert S.chorus_end(16, 7, 40, band, lat) == (24, "band_change")
    # no band evidence: 8 / 16 preference
    assert S.chorus_end(16, 7, 40, flat, lat) == (24, "8_bars")


def test_long_chorus_is_not_split_at_16_bars():
    plan = [(4, VERSE1), (12, PRE), (16, CHORUS + CHORUS + CHORUS[:2]), (36, VERSE2)]
    lines = _lines(plan)
    st = S.build_structure(_record(loud=((16, 36),)), _words(lines), _ref(lines))
    assert all(s.get("split_of") is None for s in st["sections"])
