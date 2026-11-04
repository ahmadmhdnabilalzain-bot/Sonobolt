"""Synthetic tests for the ASR-only structure path (DJAI-078: no reference lyrics).

The songs are constructed; they pin the cleaning, line, repeat and labelling rules,
not accuracy on recordings (measured on the annotated 31-40 set and the 01-30 set
run without references - see the module docs).
"""
import numpy as np

from djai.lean import lyrics as L, structure as S

BAR = 2.0          # 120 BPM, 4/4

VERSE1 = ["walking down the empty road tonight", "counting every light along the way",
          "nobody knows the place i came from", "nobody sees the colour of my day"]
VERSE2 = ["morning breaks across the silver river", "paper boats are sailing out to sea",
          "every stone remembers what we told it", "every wave is bringing you to me"]
VERSE3 = ["thunder rolls behind the quiet mountain", "candles burn in windows far away",
          "strangers wave from trains that never stop here", "letters fall like leaves along the bay"]
CHORUS = ["we are fire in the rain", "dancing through the hurricane",
          "never gonna fade away", "we are fire in the rain again"]


def _words_for(plan, gap_words=0.3, p=0.95):
    """plan: [(bar, [line texts])], one line per 2 bars; Whisper-like words with a
    capitalised first word and a comma at the line end."""
    words = []
    for bar0, block in plan:
        for k, text in enumerate(block):
            t0 = (bar0 + 2 * k) * BAR
            toks = text.split()
            for j, w in enumerate(toks):
                t = t0 + gap_words * j
                ww = w.capitalize() if j == 0 and not w.startswith("~") else w
                if j == len(toks) - 1:
                    ww += ","
                words.append({"start": t, "end": t + 0.2, "word": ww, "p": p})
    return words


def _record(nbars=72):
    bars = (np.arange(nbars + 1) * BAR).tolist()
    return {"source": {"duration_s": nbars * BAR, "path": "x.mp3"},
            "grid": {"bars": bars, "beats_per_bar": 4, "beats": (np.arange(nbars * 4 + 1) * BAR / 4).tolist()},
            "bars": {"mix_db": [-14.0] * nbars}, "chorus": {"occurrences": []}, "first_vocal_bar": 4}


def _chorus_bars(st):
    return [(c["start_bar"], c["end_bar"]) for c in st["choruses"]]


# ------------------------------------------------------------------ cleaning
def test_clean_asr_drops_loops_isolated_signoffs_and_unsupported():
    words = [{"start": 24.9, "end": 26.3, "word": "¡Gracias!", "p": 0.53}]          # 35 s before singing
    words += [{"start": 60.0 + 0.4 * k, "end": 60.3 + 0.4 * k, "word": w, "p": 0.95}
              for k, w in enumerate("deja que te cuente deja que te diga".split())]
    words += [{"start": 120.0, "end": 120.5, "word": "Thank", "p": 0.99},
              {"start": 120.5, "end": 120.9, "word": "you.", "p": 0.99}]           # sign-off, isolated
    words += [{"start": 90.0, "end": 90.4, "word": "Yeah!", "p": 0.97}]            # confident lone ad-lib
    out, info = L.clean_asr_words(sorted(words, key=lambda w: w["start"]))
    kept = [w["word"] for w in out]
    assert "¡Gracias!" not in kept and "Thank" not in kept and "Yeah!" in kept
    assert info["isolated"] == 3
    loop = [{"start": 14.8, "end": 14.8, "word": "-do", "p": 0.93} for _ in range(6)]
    out, info = L.clean_asr_words([{"start": 14.0, "end": 14.3, "word": "do", "p": 0.9}] + loop
                                  + [{"start": 15.0 + k * 0.3, "end": 15.2 + k * 0.3, "word": "la", "p": 0.9}
                                     for k in range(4)])
    assert info["loop"] == 5
    env = np.full(3000, -10.0)
    env[1000:1100] = -60.0                                     # silent stem at 10.0-11.0 s
    ws = [{"start": 10.2, "end": 10.4, "word": "ghost", "p": 0.9}] + \
         [{"start": 5.0 + 0.3 * k, "end": 5.2 + 0.3 * k, "word": "real", "p": 0.9} for k in range(8)]
    out, info = L.clean_asr_words(sorted(ws, key=lambda w: w["start"]), env=(env, 0.01))
    assert info["unsupported"] == 1 and all(w["word"] == "real" for w in out)


def test_vocable_runs_collapse_to_one_token():
    words = [{"start": 0.2 * k, "end": 0.2 * k + 0.15, "word": "-do" if k else "Do", "p": 0.9} for k in range(50)]
    words += [{"start": 12.0 + 0.3 * k, "end": 12.2 + 0.3 * k, "word": w, "p": 0.9}
              for k, w in enumerate("Whoa oh oh oh oh paddle on through the waves".split())]
    toks, info = S.asr_tokens(words)
    assert toks[0]["tok"] == "~do" and toks[0]["n_collapsed"] == 50
    assert toks[1]["tok"] == "~oh+whoa" and [t["tok"] for t in toks[2:]] == "paddle on through the waves".split()
    assert info["vocable_runs"] == 2


# ------------------------------------------------------------------ repeats / lines
def test_repeat_alignments_split_bridged_verses_and_never_overlap():
    plan = [(4, VERSE1), (12, CHORUS), (20, VERSE2), (28, CHORUS), (36, VERSE3), (44, CHORUS)]
    toks, _ = S.asr_tokens(_words_for(plan))
    al = S.repeat_alignments(toks)
    assert al
    for a in al:
        assert a["a"][1] < a["b"][0]                      # earlier side ends before the later starts
        ta, tb = toks[a["a"][0]]["start"], toks[a["b"][0]]["start"]
        # every repeat is chorus-to-chorus (verses differ), never a verse bridged in
        assert all(any(b0 * BAR - 0.5 <= t < (b0 + 8) * BAR for b0 in (12, 28, 44)) for t in (ta, tb))
        assert a["score"] >= S.REPEAT_MIN_SCORE


def test_misheard_chorus_line_keeps_its_class_and_the_chorus_start():
    ch2 = ["we are higher in the main"] + CHORUS[1:]            # first chorus line misheard in chorus 2
    plan = [(4, VERSE1), (12, CHORUS), (20, VERSE2), (28, ch2), (36, VERSE3), (44, CHORUS)]
    lines = S.pseudo_lines(_words_for(plan))
    first = [ln for ln in lines if abs(ln["asr_onset"] - 28 * BAR) < 0.05][0]
    ref = [ln for ln in lines if abs(ln["asr_onset"] - 12 * BAR) < 0.05][0]
    assert first["cls"] == ref["cls"] and first["rep_chorus"] and ref["rep_chorus"]
    st = S.build_structure(_record(), _words_for(plan), None)
    assert st["source"] == "asr_only"
    assert _chorus_bars(st) == [(12, 20), (28, 36), (44, 52)]


def test_dodo_intro_is_not_the_chorus():
    intro = [{"start": 0.1 + 0.3 * k, "end": 0.3 + 0.3 * k, "word": "-do", "p": 0.95} for k in range(48)]
    loop = [{"start": 14.8, "end": 14.8, "word": "-do", "p": 0.93} for _ in range(6)]
    plan = [(8, VERSE1), (16, CHORUS), (24, VERSE2), (32, CHORUS), (40, VERSE3), (48, CHORUS)]
    st = S.build_structure(_record(), intro + loop + _words_for(plan), None)
    assert st["source"] == "asr_only"
    assert _chorus_bars(st) == [(16, 24), (32, 40), (48, 56)]
    assert st["sections"][0]["label"] in ("intro", "verse") and st["sections"][0]["start_bar"] == 0
    assert st["asr_lines"]["vocable_runs"] == 1


def test_short_two_line_refrain_seeds_a_chorus():
    refrain = ["a one way street that's how you live", "why do you always take and never give"]
    plan = [(4, VERSE1), (12, refrain), (20, VERSE2 + VERSE3[:2]), (32, refrain)]
    st = S.build_structure(_record(), _words_for(plan), None)
    assert st["source"] == "asr_only"
    assert [c["start_bar"] for c in st["choruses"]] == [12, 32]


def test_prechorus_sung_before_later_choruses_only_is_not_chorus():
    pre = ["hold on hold on a little longer", "the night is turning into gold"]
    plan = [(4, CHORUS), (12, VERSE1), (20, pre), (24, CHORUS), (32, VERSE2), (40, pre), (44, CHORUS)]
    lines = S.pseudo_lines(_words_for(plan))
    pre_lines = [ln for ln in lines if 20 * BAR - 0.5 <= ln["asr_onset"] < 24 * BAR - 0.5
                 or 40 * BAR - 0.5 <= ln["asr_onset"] < 44 * BAR - 0.5]
    assert pre_lines and not any(ln["rep_chorus"] for ln in pre_lines)
    assert all(ln.get("prechorus_hint") for ln in pre_lines)


def test_best_pattern_spread_counts_back_to_back_repeats_once():
    # 0 1 | 2 3 4 5 | 6 7 7 7 7 | 2 3 4 5 | 8 | 2 3 4 5 : the looped pair (7 7) is a hook
    c = [0, 1, 2, 3, 4, 5, 6, 7, 7, 7, 7, 7, 7, 2, 3, 4, 5, 8, 2, 3, 4, 5]
    assert S.best_pattern(c, spread=True) == (2, 3, 4, 5)
    assert S._spread([0, 2, 4, 9], 2) == 2


def test_line_starts_dp_cuts_at_capitals_and_pauses():
    words = _words_for([(0, ["we are fire in the rain", "dancing through the hurricane"])])
    toks, _ = S.asr_tokens(words)
    assert S.line_starts_dp(toks) == {0, 6}


# ------------------------------------------------------------------ onsets
def test_calibrated_onset_uses_word_end_for_stretched_first_words():
    t, rule = S.calibrated_onset(10.0, 11.0)            # Whisper stretched the word back into the pause
    assert rule == "calibrated" and abs(t - 10.75) < 1e-9
    t, _ = S.calibrated_onset(10.0, 10.2)
    assert abs(t - 10.1) < 1e-9
    t, rule = S.calibrated_onset(10.0, 11.0, refine=lambda x, after=0.0: 10.6)
    assert rule == "calibrated+vocal_onset" and t == 10.6
    t, rule = S.calibrated_onset(10.0, 11.0, refine=lambda x, after=0.0: 10.0)   # too far from the estimate
    assert rule == "calibrated" and abs(t - 10.75) < 1e-9


# ------------------------------------------------------------------ labels
def test_line_doubled_inside_a_bridge_is_not_a_post_chorus():
    bridge = ["how could you just throw it all away", "how could you just throw it all away",
              "i stayed with you through all the lies"]
    lines = []
    for bar0, block in [(4, VERSE1), (12, CHORUS), (20, VERSE2), (28, CHORUS), (36, bridge), (44, CHORUS)]:
        for k, text in enumerate(block):
            t = (bar0 + 2 * k) * BAR
            toks = S.tokenize(text)
            lines.append({"text": text, "tokens": toks, "class_tokens": toks, "onset": t, "end": t + 1.5,
                          "source": "asr", "match_ratio": 1.0})
    secs, _ = S.sections_from_lines(lines, np.arange(73) * BAR, 4)
    lab = {s["start_bar"]: s["label"] for s in secs}
    assert lab[36] != "chorus"
    assert [s["start_bar"] for s in secs if s["label"] == "chorus"] == [12, 28, 44]
