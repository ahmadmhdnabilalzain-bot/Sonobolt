"""Section rules added for the remaining structure failures (DJAI-077, DJAI-088), on constructed
lines and features: the verse rule, chorus tails and fragments, breakdowns, words the reference
lyrics do not hold, and start candidates. These establish the rules' logic, not musical quality."""
from collections import Counter

import numpy as np

from djai.lean import structure as S

BAR = 2.0


def _bars(n):
    return np.arange(n + 1) * BAR


def _line(text, t, dur=1.5, **kw):
    return {"text": text, "onset": t, "end": t + dur, "source": "asr", "match_ratio": 1.0,
            "tokens": text.split(), "class_tokens": text.split(), **kw}


def _block(first, last, chorus=False, gap=False, **kw):
    return {"chorus": chorus, "first": first, "last": last, "gap_before": gap, **kw}


# ---------------------------------------------------------------- "a verse will never be repeated"
def _labels(texts, chorus_ranges, plain_ranges):
    """Lines one bar apart from bar 8; chorus and plain blocks over their index ranges, gaps before each."""
    lines = [_line(t, (i + 8) * BAR) for i, t in enumerate(texts)]
    cls = S.line_classes(lines)
    is_ch = [any(a <= i <= b for a, b in chorus_ranges) for i in range(len(lines))]
    blocks = sorted([_block(a, b, True, True) for a, b in chorus_ranges]
                    + [_block(a, b, False, True) for a, b in plain_ranges], key=lambda b: b["first"])
    return S._label_blocks(blocks, lines, cls, is_ch, _bars(len(lines) + 8), len(lines) + 8, BAR)


VERSE1 = ["sun on the water", "boats on the bay", "gulls over harbour", "morning is grey"]
CHORUS = ["hold on to me", "never let go", "all of the night", "turn up the glow"]


def test_block_sung_twice_is_not_a_verse():
    hook = ["paddle through waves", "find the fire", "paddle through waves", "find the fire"]
    verse2 = ["train in the tunnel", "rain on the glass", "lights over station", "evening will pass"]
    blocks = _labels(VERSE1 + CHORUS + verse2 + CHORUS + hook, [(4, 7), (12, 15)], [(0, 3), (8, 11), (16, 19)])
    assert [b["label"] for b in blocks] == ["verse", "chorus", "verse", "chorus", "chorus"]


def test_unique_block_after_a_chorus_stays_a_verse():
    verse2 = ["train in the tunnel", "rain on the glass", "lights over station", "evening will pass"]
    blocks = _labels(VERSE1 + CHORUS + verse2 + CHORUS, [(4, 7), (12, 15)], [(0, 3), (8, 11)])
    assert [b["label"] for b in blocks] == ["verse", "chorus", "verse", "chorus"]


def test_first_block_sung_is_verse_1_even_when_it_repeats():
    verse = VERSE1 + VERSE1[:2]
    blocks = _labels(verse + CHORUS + VERSE1 + CHORUS, [(6, 9), (14, 17)], [(0, 5), (10, 13)])
    assert blocks[0]["label"] == "verse"


def test_repeat_label_leaves_blocks_right_before_a_chorus_alone():
    lines = [_line(t, i * BAR) for i, t in enumerate(["a b c", "d e f", "a b c", "d e f"])]
    cls = S.line_classes(lines)
    count = Counter(cls)
    b = _block(0, 1)
    assert S._repeat_label(b, lines, cls, count, set(), False, True) is None
    assert S._repeat_label(b, lines, cls, count, set(), False, False) == "chorus"
    assert S._repeat_label(b, lines, cls, count, set(cls), False, False) == "prechorus"


def test_pattern_repeated_only_inside_a_block_is_a_bridge_with_a_chorus_still_to_come():
    lines = [_line(t, i * BAR) for i, t in enumerate(["a b c", "d e f", "a b c", "d e f"])]
    cls = S.line_classes(lines)
    count = Counter(cls)
    assert S._repeat_label(_block(0, 3), lines, cls, count, set(), False, False, later_ch=True) == "bridge"
    assert S._repeat_label(_block(0, 3), lines, cls, count, set(), False, False, later_ch=False) == "chorus"


def test_block_opening_on_a_line_sung_once_may_be_a_verse():
    lines = [_line(t, i * BAR) for i, t in enumerate(["new words only", "a b c", "d e f", "g h i", "a b c", "d e f", "g h i"])]
    cls = S.line_classes(lines)
    assert S._repeat_label(_block(0, 3), lines, cls, Counter(cls), set(), False, False) is None


def test_one_line_doubled_is_not_sung_again_but_a_pattern_is():
    lines = [_line(t, i * BAR) for i, t in enumerate(["x y z", "x y z", "p q r", "s t u"])]
    cls = S.line_classes(lines)
    assert S._sung_again(_block(0, 3), lines, cls, Counter(cls)) == 0.0
    lines = [_line(t, i * BAR) for i, t in enumerate(["x y z", "p q r", "x y z", "p q r"])]
    cls = S.line_classes(lines)
    assert S._sung_again(_block(0, 3), lines, cls, Counter(cls)) == 1.0


# ---------------------------------------------------------------- chorus tails and fragments
def test_varied_last_line_joins_the_chorus_only_when_sung_once():
    lines = [_line("you played it to the beat", 0), _line("rolling in the deep", 2),
             _line("you played it you played it", 4), _line("train in a tunnel of rain", 6)]
    cls = S.line_classes(lines)
    assert S._chorus_tails(lines, [True, True, False, False], cls, BAR) == [True, True, True, False]
    lines[2]["onset"], lines[2]["end"] = 12.0, 13.0        # a gap: not sung straight on
    assert S._chorus_tails(lines, [True, True, False, False], cls, BAR)[2] is False
    cls2 = [0, 1, 2, 2]                                     # sung again: a post-chorus, not a tail
    assert S._chorus_tails(lines[:2] + [_line("you played it", 4), lines[3]], [True, True, False, False], cls2, BAR)[2] is False


def _fragments(gap_bars):
    a, b, c, d = "one two three", "four five six", "seven eight nine", "ten eleven twelve"
    texts = [a, b, c, d, a, b, c, d]
    lines = [_line(t, (i + 8) * BAR) for i, t in enumerate(texts)]
    t = 16 * BAR
    for frag in ([a, b], [c, d], [a, b]):
        for x in frag:
            lines.append(_line(x, t))
            t += BAR
        t += gap_bars * BAR
    cls = S.line_classes(lines)
    return lines, cls, [True] * len(lines)


def test_last_chorus_sung_in_pieces_is_one_chorus():
    lines, cls, is_ch = _fragments(2.5)
    blocks = [_block(0, 3, True), _block(4, 7, True), _block(8, 9, True), _block(10, 11, True), _block(12, 13, True)]
    out = S._join_chorus_fragments(blocks, lines, cls, is_ch, BAR)
    assert [(b["first"], b["last"]) for b in out] == [(0, 3), (4, 7), (8, 13)] and out[-1]["fragments"]


def test_short_outro_mention_stays_a_hook():
    lines, cls, is_ch = _fragments(2.5)
    blocks = [_block(0, 3, True), _block(4, 7, True), _block(8, 9, True), _block(10, 11, True)]
    lines[11]["end"] = lines[8]["onset"] + 7 * BAR           # under FRAGMENT_MIN_BARS of singing
    assert S._join_chorus_fragments(blocks, lines, cls, is_ch, BAR) == blocks


def test_pieces_too_far_apart_are_not_joined():
    lines, cls, is_ch = _fragments(S.FRAGMENT_GAP_BARS + 2)
    blocks = [_block(0, 3, True), _block(4, 7, True), _block(8, 9, True), _block(10, 11, True), _block(12, 13, True)]
    assert S._join_chorus_fragments(blocks, lines, cls, is_ch, BAR) == blocks


# ---------------------------------------------------------------- breakdown
def _sections(*spans):
    return [{"label": lab, "start_bar": a, "end_bar": b, "first_word_s": a * BAR, "index": 0} for lab, a, b in spans]


def test_later_chorus_over_stripped_drums_opens_with_a_breakdown():
    drums = np.full(60, -26.0)
    drums[40:46] = -44.0
    secs = _sections(("chorus", 8, 24), ("verse", 24, 40), ("chorus", 40, 56))
    out, warn = S.split_breakdowns(secs, {"db": {"drums": drums.tolist()}}, _bars(60))
    assert [(s["label"], s["start_bar"], s["end_bar"]) for s in out] == [
        ("chorus", 8, 24), ("verse", 24, 40), ("bridge", 40, 46), ("chorus", 46, 56)]
    assert warn


def test_first_chorus_building_up_and_short_dropouts_stay_whole():
    drums = np.full(60, -26.0)
    drums[8:14] = -44.0                 # chorus 1 builds up
    drums[40:42] = -44.0                # two bars: a drop, not a breakdown
    secs = _sections(("chorus", 8, 24), ("verse", 24, 40), ("chorus", 40, 56))
    out, _ = S.split_breakdowns(secs, {"db": {"drums": drums.tolist()}}, _bars(60))
    assert [(s["start_bar"], s["end_bar"]) for s in out] == [(8, 24), (24, 40), (40, 56)]


def test_breakdown_leaving_under_8_bars_stays_a_chorus():
    drums = np.full(60, -26.0)
    drums[40:46] = -44.0
    secs = _sections(("chorus", 8, 24), ("verse", 24, 40), ("chorus", 40, 50))
    out, _ = S.split_breakdowns(secs, {"db": {"drums": drums.tolist()}}, _bars(60))
    assert [s["label"] for s in out] == ["chorus", "verse", "chorus"]


# ---------------------------------------------------------------- words outside the reference lyrics
def _word(w, t, dur=0.4):
    return {"word": w, "start": t, "end": t + dur, "p": 0.95}


def _ref_line(text, t, dur=2.0, **kw):
    return {**_line(text, t, dur), "t_ref": t, "ref_index": 0, **kw}


def test_words_straight_after_a_line_extend_it_and_vocables_do_not():
    lines = [_ref_line("the fate you decide", 10.0)]
    words = [_word("that", 12.2), _word("you", 12.7), _word("decide", 13.2), _word("whoa", 13.7), _word("away", 30.0)]
    out = S.splice_unreferenced(lines, words, None, BAR)
    assert out[0]["end"] == 13.6 and len(out) == 1


def test_long_unreferenced_stretch_becomes_lines_in_time_order():
    lines = [_ref_line("first line here", 10.0), _ref_line("last line here", 200.0)]
    words = [_word(w, 60.0 + i * 0.6) for i, w in enumerate(
        "Paddling along I'm paddling strong Find that fire".split())]
    out = S.splice_unreferenced(lines, words, None, BAR)
    on = [ln["onset"] for ln in out]
    assert len(out) > 2 and on == sorted(on) and not any("cls" in ln for ln in out)


def test_weak_match_of_untimed_lyrics_loses_its_timing():
    lines = [_ref_line("well matched line", 10.0),
             _ref_line("a stray fire word in an unsung line", 50.0, match_ratio=0.2, t_ref=None)]
    out = S.splice_unreferenced(lines, [], None, BAR)
    assert out[1]["onset"] is None and out[0]["onset"] == 10.0


def test_few_stray_words_are_not_lines():
    lines = [_ref_line("first line here", 10.0), _ref_line("last line here", 200.0)]
    out = S.splice_unreferenced(lines, [_word("hey", 60.0), _word("there", 90.0)], None, BAR)
    assert len(out) == 2


# ---------------------------------------------------------------- ASR chorus masks
def test_misheard_first_chorus_line_joins_the_mask_but_a_prechorus_does_not():
    lines = [_line("baila baila hasta que me enamores", 0), _line("robare tus sabores baby", 2, rep_chorus=True),
             _line("baila baila estos me enamores tu", 40), _line("robare tus sabores baby", 42, rep_chorus=True)]
    S._extend_chorus_heads(lines)
    assert lines[0]["rep_chorus"] and lines[2]["rep_chorus"]
    lines = [_line("before the chorus we sing", 0, prechorus_hint=True), _line("chorus line one", 2, rep_chorus=True),
             _line("before the chorus we sing", 40, prechorus_hint=True), _line("chorus line one", 42, rep_chorus=True)]
    S._extend_chorus_heads(lines)
    assert not lines[0].get("rep_chorus")


def test_line_sung_once_leaves_the_chorus_with_two_occurrences():
    lines = [_line("cant stand it", 0, cls=9, rep_chorus=True), _line("like the sun", 2, cls=1, rep_chorus=True),
             _line("so far away", 4, cls=2, rep_chorus=True), _line("like the sun", 40, cls=1, rep_chorus=True),
             _line("so far away", 42, cls=2, rep_chorus=True)]
    S._trim_prechorus(lines, [0, 0, 0, 1, 1], {})
    assert [ln["rep_chorus"] for ln in lines] == [False, True, True, True, True]


# ---------------------------------------------------------------- start candidates (phrase_snap)
def _feat(nbars):
    rng = np.random.default_rng(1)
    level = np.full(nbars, -20.0)
    return {"version": 2, "nbars": nbars, "bar_beat_index": 0, "beats_per_bar": 4,
            "chroma": rng.random((nbars, 48)).tolist(), "mfcc": rng.normal(size=(nbars, 13)).tolist(),
            "db": {"mix": level.tolist(), "drums": level.tolist(), "bass": level.tolist()},
            "beat_db": {"mix": np.repeat(level, 4).tolist(), "drums": np.repeat(level, 4).tolist(),
                        "bass": np.repeat(level, 4).tolist()}}


def _sec(label, start_bar, first, last, lines):
    return {"label": label, "start_bar": start_bar, "first_word_s": lines[first]["onset"], "lines": [first, last],
            "last_word_end_s": lines[last]["end"], "lyric_conf": 1.0, "confidence": 0.6, "snap_rule": "nearest",
            "gap_before": False}


def _snap(secs, lines, nbars=40):
    return S.phrase_snap(secs, lines, _bars(nbars), 4, _feat(nbars))[0]


def test_first_word_on_beat_4_is_not_a_late_entry_of_the_original_bar():
    lines = [_line("verse words here", 2 * BAR, dur=10.0), _line("chorus words here", 8 * BAR + 3.2 * BAR / 4, dur=20.0)]
    out = _snap([_sec("verse", 2, 0, 0, lines), _sec("chorus", 8, 1, 1, lines)], lines)
    ch = next(s for s in out if s["label"] == "chorus")
    assert 8 not in ch["candidates"] and ch["start_bar"] == 9


def test_bar_still_holding_the_line_before_is_no_late_entry():
    lines = [_line("verse words here", 2 * BAR, dur=8 * BAR + 0.5 * BAR), _line("chorus words here", 10 * BAR + 2.6 * BAR / 4, dur=20.0)]
    out = _snap([_sec("verse", 2, 0, 0, lines), _sec("chorus", 11, 1, 1, lines)], lines)
    ch = next(s for s in out if s["label"] == "chorus")
    assert 10 not in ch["candidates"] and ch["start_bar"] == 11


def test_long_asr_line_before_the_chorus_is_no_lead_in():
    long_line = "who will fix your selfish heart tonight"
    lines = [_line("verse words here", 2 * BAR, dur=8.0), _line(long_line, 10 * BAR, dur=3.0, calibrated=True),
             _line("chorus words here", 12 * BAR, dur=16.0)]
    secs = [_sec("verse", 2, 0, 1, lines), _sec("chorus", 12, 2, 2, lines)]
    ch = next(s for s in _snap(secs, lines) if s["label"] == "chorus")
    assert not any(str(tag).startswith("lead_in") for _, tag in ch["candidates"].values())


def test_pickup_completing_a_chorus_also_starts_verse_1():
    """A first-verse word 2 beats before the bar that completes the chorus to 8 bars: chorus tail pickup."""
    lines = [_line("chorus words here", 4 * BAR, dur=15.0), _line("verse words here", 11 * BAR + 2.0 * BAR / 4, dur=8.0)]
    out = _snap([_sec("chorus", 4, 0, 0, lines), _sec("verse", 11, 1, 1, lines)], lines)
    verse = next(s for s in out if s["label"] == "verse")
    assert 12 in verse["candidates"] and verse["candidates"][12][1] == "chorus_tail_pickup"


def test_doubled_tail_line_stays_in_the_chorus():
    """Every chorus closes on one line sung twice: both are chorus lines."""
    c = [0, 1, 2, 3, 4, 4, 5, 6, 1, 2, 3, 4, 4, 7, 1, 2, 3, 4, 4]
    assert 4 in S.chorus_lines(c)[0]
