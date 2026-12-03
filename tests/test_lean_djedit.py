"""DJ edit format (djedit.py) on synthetic grids/structures.

Establishes software behaviour (block order, bar maths, pickup/tail rules,
sample-exact joins, exit window), not musical quality.
"""
import numpy as np
import pytest

from djai.lean.djedit import (EditPlan, derive_structure, first_word, normalize_structure,
                              place_join_fill, plan_edit, render_edit, snap_to_words, word_checks)
from djai.lean.grid import Grid

RATE = 44100
BPM = 120.0
NB = 44                                    # bars in the synthetic song (2 s each)


def _grid(nb=NB, bpm=BPM, offset=0.25):
    beats = offset + np.arange(nb * 4 + 1) * 60.0 / bpm
    return Grid(beats=beats, bar_beat_index=0, beats_per_bar=4, bpm=bpm, regular=True,
                drift_s=0.0, duration=float(beats[-1] + 1.0))


def _sec(label, i, s, e, g, fw=None, pickup=False, conf=0.6):
    return {"label": label, "index": i, "start_bar": s, "end_bar": e,
            "start_s": float(g.bars[s]), "first_word_s": fw, "pickup": pickup, "confidence": conf}


def _structure(g, verse=(8, 16), choruses=((16, 24), (32, 40)), fw_verse=None):
    v = _sec("verse", 1, *verse, g, fw=fw_verse if fw_verse is not None else float(g.bars[verse[0]]) + 0.1) \
        if verse else None
    ch = [_sec("chorus", i + 1, s, e, g, fw=float(g.bars[s]) + 0.1) for i, (s, e) in enumerate(choruses)]
    secs = sorted([x for x in [v, *ch] if x], key=lambda x: x["start_bar"])
    return {"version": 1, "source": "test", "sections": secs, "verse1": v, "choruses": ch,
            "mix_chorus": None, "warnings": []}


def _audio(g, vocal_spans=(), seconds=None, seed=0):
    """Synthetic stems: beat clicks (drums), 55 Hz bass, a chord (other), vocal
    tones in ``vocal_spans`` (seconds). Returns (mix, stems)."""
    n = int((seconds or g.duration) * RATE)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(seed)
    drums = np.zeros(n)
    for b in g.beats:
        i = int(round(b * RATE))
        k = min(n - i, 2000)
        if k > 0:
            drums[i:i + k] += rng.standard_normal(k) * np.exp(-np.arange(k) / 300.0) * 0.5
    bass = 0.2 * np.sin(2 * np.pi * 55 * t)
    other = 0.05 * (np.sin(2 * np.pi * 220 * t) + np.sin(2 * np.pi * 277 * t) + np.sin(2 * np.pi * 330 * t))
    voc = np.zeros(n)
    for a, b in vocal_spans:
        i, j = int(a * RATE), int(b * RATE)
        voc[i:j] = 0.3 * np.sin(2 * np.pi * 440 * t[i:j])
    st = {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32)
          for k, v in (("drums", drums), ("bass", bass), ("other", other), ("vocals", voc))}
    mix = sum(st.values()).astype(np.float32)
    return mix, st


# --------------------------------------------------------------------------- plan

def test_paste_plan_orders_intro_chorus_copy_then_verse1_through_mix_chorus():
    g = _grid()
    ep = plan_edit(_structure(g), None, g)
    kinds = [(s.kind, s.src_start_bar, s.src_end_bar, s.out_start_bar, s.out_end_bar) for s in ep.segments]
    assert kinds == [("intro", None, None, 0, 8), ("chorus_copy", 16, 24, 8, 16), ("body", 8, 24, 16, 32)]
    assert ep.paste and ep.cue_bar == 16
    assert ep.mix_chorus["start_bar"] == 16 and ep.mix_chorus["end_bar"] == 24
    assert ep.exit_out_bar == 32 and ep.window_out_bars == (24, 32)
    assert ep.tempo_hold_out_bar == 24          # mix chorus starts at output bar 24


def test_no_paste_when_song_starts_with_its_chorus():
    g = _grid()
    st = _structure(g, verse=(12, 20), choruses=((4, 12), (20, 36)))
    ep = plan_edit(st, None, g)
    assert not ep.paste
    assert [(s.kind, s.src_start_bar, s.src_end_bar) for s in ep.segments[1:]] == [("body", 4, 36)]
    # mix chorus = the next chorus (20-36): mix out in its last 8 bars
    assert ep.exit_out_bar == 8 + 32 and ep.window_out_bars == (32, 40)
    assert ep.cue_bar == 4


def test_short_chorus_snippet_before_verse_does_not_cancel_the_paste():
    g = _grid()
    st = _structure(g, verse=(8, 16), choruses=((4, 6), (16, 24), (32, 40)))
    ep = plan_edit(st, None, g)
    assert ep.paste and ep.copy_of["start_bar"] == 16
    assert any("snippet" in w for w in ep.warnings)


def test_copy_prefers_a_chorus_of_the_mix_chorus_length():
    g = _grid()
    st = _structure(g, verse=(4, 12), choruses=((12, 20), (24, 40)))
    st["choruses"][1]["confidence"] = 1.0       # longer, more confident: still not pasted
    ep = plan_edit(st, None, g)
    assert ep.copy_of["start_bar"] == 12


def test_pickup_is_carried_and_a_long_lead_in_moves_the_cut_a_bar_back():
    g = _grid()
    st = _structure(g, fw_verse=float(g.bars[8]) - 0.5)
    seg = plan_edit(st, None, g).segments[2]
    assert seg.src_start_bar == 8 and seg.pickup_s == pytest.approx(0.65, abs=1e-6)   # 0.5 + 0.15 pre-roll
    st = _structure(g, fw_verse=float(g.bars[8]) - 2.5)      # 1.25 bars early
    ep = plan_edit(st, None, g)
    seg = ep.segments[2]
    assert seg.src_start_bar == 7 and 0 < seg.pickup_s <= g.bar_period
    assert any("cut moved" in w for w in ep.warnings)


def test_first_word_pickup_by_repetition_and_previous_line_tail_on_the_one():
    bar = 2.0
    # chorus downbeats at 20 s and 60 s; "when" sung 0.6 s before each one = pickup
    words = [{"start": 17.0, "end": 19.3, "word": "line"}, {"start": 19.4, "end": 20.5, "word": "when"},
             {"start": 20.5, "end": 21.0, "word": "love"},
             {"start": 57.0, "end": 59.3, "word": "other"}, {"start": 59.4, "end": 60.4, "word": "when"},
             {"start": 60.4, "end": 61.0, "word": "love"}]
    assert first_word(words, 20.0, bar, [60.0]) == (19.4, True)
    # previous line lands on the one ("...in my head"), chorus starts with "oh"
    words = [{"start": 17.6, "end": 19.4, "word": "in"}, {"start": 19.4, "end": 20.0, "word": "my"},
             {"start": 20.01, "end": 20.6, "word": "head"}, {"start": 20.6, "end": 21.4, "word": "oh"},
             {"start": 59.0, "end": 59.9, "word": "you"}, {"start": 60.6, "end": 61.4, "word": "oh"}]
    assert first_word(words, 20.0, bar, [60.0]) == (20.6, False)


def test_derive_structure_from_analysis_record():
    g = _grid()
    rec = {"grid": g.to_json(), "first_vocal_bar": 8,
           "vocal_entry": {"onset_s": float(g.bars[8]) + 0.2, "pickup": False, "cue_bar": 8},
           "chorus": {"occurrences": [{"start_bar": 16, "end_bar": 24}, {"start_bar": 32, "end_bar": 40}]}}
    st = derive_structure(rec, [])
    assert st["verse1"]["start_bar"] == 8 and st["verse1"]["end_bar"] == 16
    assert [c["start_bar"] for c in st["choruses"]] == [16, 32]
    assert st["mix_chorus"]["start_bar"] == 16
    rec["first_vocal_bar"] = 15                   # vocals start right before chorus 1
    st = derive_structure(rec, [])
    assert st["verse1"] is None and st["mix_chorus"]["start_bar"] == 32
    # structure.json shape round-trips through the validator
    st2 = normalize_structure({"sections": st["sections"], "choruses": st["choruses"], "verse1": None},
                              rec, [])
    assert st2["mix_chorus"]["start_bar"] == 32


# --------------------------------------------------------------------------- render

def _render(st, vocal_spans=(), words=None, fills=False):
    g = _grid()
    mix, stems = _audio(g, vocal_spans)
    ep = plan_edit(st, None, g, words=words or [])
    pcm, tl = render_edit(mix, stems, g, ep, RATE, words=words or [], fills=fills)
    return g, mix, stems, ep, pcm, tl


def test_joins_are_sample_exact_on_downbeats_and_bars_line_up():
    g, mix, stems, ep, pcm, tl = _render(_structure(_grid()))
    bars = g.bars
    f = lambda k: int(round(bars[k] * RATE))
    bf = tl["bar_frames"]
    copy, body = ep.segments[1], ep.segments[2]
    j1, j2 = tl["segment_out_frames"]
    assert bf[copy.out_start_bar] == j1 and bf[body.out_start_bar] == j2
    assert j2 - j1 == f(24) - f(16)
    # after the 3 ms fade-in the copy is the original chorus sample for sample
    k = int(0.003 * RATE)
    assert np.array_equal(pcm["mix"][j1 + k:j1 + 50000], mix[f(16) + k:f(16) + 50000])
    # the body starts exactly on verse 1's downbeat (no vocals at the join -> no tail)
    assert np.array_equal(pcm["mix"][j2:j2 + 50000], mix[f(8):f(8) + 50000])
    # every output bar after the intro maps to a source downbeat
    for j in range(copy.out_start_bar, body.out_end_bar + 1):
        src = (16 + j - copy.out_start_bar) if j < body.out_start_bar else (8 + j - body.out_start_bar)
        seg0 = j1 if j < body.out_start_bar else j2
        a = f(16) if j < body.out_start_bar else f(8)
        assert bf[j] - seg0 == f(src) - a
    # crossfade ends on the downbeat: 8 ms before it the copy's audio is gone gradually
    n = int(0.008 * RATE)
    assert not np.array_equal(pcm["mix"][j2 - n:j2], mix[f(24) - n:f(24)])
    assert np.array_equal(pcm["mix"][j2 - n - 2000:j2 - n], mix[f(24) - n - 2000:f(24) - n])
    assert len(pcm["mix"]) == len(pcm["vocals"]) == tl["prefix_frames"] + (f(24) - f(16)) + (len(mix) - f(8))
    assert tl["joins"][1]["src_grid_err_ms"] == pytest.approx(0.0, abs=0.012)


def test_pickup_vocal_is_carried_over_the_copy_end_and_outgoing_vocal_ducked():
    g = _grid()
    v8 = float(g.bars[8])
    # outgoing chorus sings up to its end; verse 1 pickup 0.5 s before its downbeat
    spans = [(float(g.bars[23]), float(g.bars[24]) + 0.3), (v8 - 0.5, v8 + 1.5)]
    st = _structure(g, fw_verse=v8 - 0.5)
    g, mix, stems, ep, pcm, tl = _render(st, spans)
    j2 = tl["segment_out_frames"][1]
    P = tl["joins"][1]["pickup_frames"]
    assert P == int(round(0.65 * RATE))
    voc = stems["vocals"]
    a = int(round(g.bars[8] * RATE))
    d = int(0.06 * RATE)
    # pickup region = the verse's own vocal stem (+ copy instruments); copy vocal ducked to 0
    seg = pcm["vocals"][j2 - P + 200:j2 - 400]
    assert np.allclose(seg, voc[a - P + 200:a - 400], atol=1e-6)
    # the copy's vocal is still there before the duck
    f24 = int(round(g.bars[24] * RATE))
    assert np.allclose(pcm["vocals"][j2 - P - d - 3000:j2 - P - d], voc[f24 - P - d - 3000:f24 - P - d])
    # with a pickup no outgoing vocal tail is carried
    assert tl["joins"][1]["vocal_tail_frames"] == 0
    checks = word_checks(ep, tl, [{"start": v8 - 0.5, "end": v8, "word": "and"}], g, RATE,
                         vocals=voc)
    assert checks[1]["pickup_carried"] and checks[1]["beat1"]
    assert checks[1]["onset_beats"] == pytest.approx(-1.0, abs=0.06)


def test_outgoing_word_tail_continues_across_the_join_and_fades():
    g = _grid()
    f24 = float(g.bars[24])
    spans = [(f24 - 1.0, f24 + 1.0)]          # the copy's last word is held over its end
    g, mix, stems, ep, pcm, tl = _render(_structure(g), spans)
    j2 = tl["segment_out_frames"][1]
    T = tl["joins"][1]["vocal_tail_frames"]
    assert T == int(0.5 * (int(round(g.bar_period * RATE)) // 4))
    tail = pcm["vocals"][j2:j2 + T]
    # continuous at the join, then fading to ~0
    assert abs(float(np.abs(pcm["vocals"][j2 - 200:j2]).max()) - 0.3) < 0.02
    assert float(np.abs(tail[:200]).max()) > 0.25 and float(np.abs(tail[-100:]).max()) < 0.03


def test_previous_line_tail_on_the_first_downbeat_is_muted():
    g = _grid()
    c = float(g.bars[16])
    spans = [(c - 1.0, c + 0.5), (c + 0.7, c + 1.5)]   # tail word on the one, then the chorus
    words = [{"start": c - 1.0, "end": c - 0.01, "word": "my"}, {"start": c + 0.01, "end": c + 0.5, "word": "head"},
             {"start": c + 0.7, "end": c + 1.5, "word": "oh"}]
    st = _structure(g)
    st["choruses"][0]["first_word_s"] = c + 0.7
    g, mix, stems, ep, pcm, tl = _render(st, spans, words=words)
    assert ep.segments[1].tail_mute_until_s == pytest.approx(c + 0.5)
    j1 = tl["segment_out_frames"][0]
    v = pcm["vocals"]
    assert float(np.abs(v[j1 + 1000:j1 + int(0.45 * RATE)]).max()) < 1e-6      # tail muted
    assert float(np.abs(v[j1 + int(0.75 * RATE):j1 + int(1.4 * RATE)]).max()) > 0.25   # chorus sings
    assert tl["joins"][0]["muted_tail_s"] > 0.4


def test_join_fill_ends_exactly_on_the_downbeat():
    out = (np.random.default_rng(1).standard_normal((RATE * 4, 2)) * 0.1).astype(np.float32)
    ref = out.copy()
    end = RATE * 3
    info = place_join_fill(out, end, RATE * 2, 4, RATE, 120.0, seed=3)
    assert np.array_equal(out[end:], ref[end:])
    assert not np.array_equal(out[end - RATE // 2:end], ref[end - RATE // 2:end])
    assert info["source"] in ("fills", "fx.sweep_for")


def test_any_early_first_word_is_a_pickup_with_preroll_bounded_by_the_previous_word():
    g = _grid()
    v8 = float(g.bars[8])
    # 'Say' 0.3 beat (0.15 s) early, and one only 10 ms early (old 20 ms tolerance: not a pickup)
    for early in (0.15, 0.01):
        seg = plan_edit(_structure(g, fw_verse=v8 - early), None, g).segments[2]
        assert seg.pickup_s == pytest.approx(early + 0.15, abs=1e-6) and seg.tail_mute_until_s is None
    # the previous line ends 0.08 s before the pickup word: the carry starts 0.02 s after it
    words = [{"word": "line", "start": v8 - 1.2, "end": v8 - 0.58}, {"word": "Si", "start": v8 - 0.5, "end": v8 + 0.2}]
    seg = plan_edit(_structure(g, fw_verse=v8 - 0.5), None, g, words=words).segments[2]
    assert seg.pickup_s == pytest.approx(0.5 + 0.06, abs=1e-6)
    # a word on/after the one is no pickup
    assert plan_edit(_structure(g, fw_verse=v8 + 0.05), None, g).segments[2].pickup_s == 0.0


def test_big_chorus_copy_to_verse_drop_gets_a_gentle_peak_safe_lift():
    from djai.lean.djedit import VERSE_LIFT_MAX_DB
    g = _grid()
    mix, stems = _audio(g)
    f = lambda k: int(round(g.bars[k] * RATE))
    loud = np.ones(len(mix), np.float32)
    loud[f(16):f(24)] = 4.0                      # the copied chorus ~12 dB over the verse
    loud[f(32):f(40)] = 4.0
    mix = mix * loud[:, None]
    stems = {k: v * loud[:, None] for k, v in stems.items()}
    ep = plan_edit(_structure(g), None, g)
    pcm, tl = render_edit(mix, stems, g, ep, RATE, fills=False)
    j = tl["joins"][1]
    assert j["level_drop_db"] > 6 and j["verse_lift"]["applied"]
    assert 0 < j["verse_lift"]["lift_db"] <= VERSE_LIFT_MAX_DB
    J, bl = tl["segment_out_frames"][1], f(9) - f(8)
    a = int(round(g.bars[8] * RATE))
    G = 10 ** (j["verse_lift"]["lift_db"] / 20)
    seg = pcm["mix"][J + bl + 1000:J + bl + 30000]   # bar 2 (after the drum carry), lifted
    assert np.allclose(seg, mix[a + bl + 1000:a + bl + 30000] * G, atol=1e-5)
    late = pcm["mix"][J + 8 * bl + 10:J + 8 * bl + 20000]
    assert np.allclose(late, mix[a + 8 * bl + 10:a + 8 * bl + 20000], atol=1e-6)   # back on 0 dB
    peak_rest = max(np.abs(pcm["mix"][:J]).max(), np.abs(pcm["mix"][J + 8 * bl:]).max())
    assert np.abs(pcm["mix"][J:J + 8 * bl]).max() <= peak_rest * 1.0001


def test_early_asr_start_in_vocal_silence_is_not_a_cut_pickup():
    g = _grid()
    v8 = float(g.bars[8])
    # ASR says the verse's first word starts 0.8 s early; the vocal stem sings from +0.3 s
    st = _structure(g, fw_verse=v8 - 0.8)
    words = [{"word": "Si", "start": v8 - 0.8, "end": v8 + 0.5}]
    g, mix, stems, ep, pcm, tl = _render(st, [(v8 + 0.3, v8 + 1.5)], words=words)
    assert tl["joins"][1].get("pickup_dropped_silent")
    r = word_checks(ep, tl, words, g, RATE, vocals=stems["vocals"])[1]
    assert r["asr_start_early"] and r["offset_beats_asr"] == pytest.approx(-1.6, abs=0.01)
    assert r["offset_beats"] == pytest.approx(0.6, abs=0.06) and r["beat1"]


# --------------------------------------------------------------------------- DJAI-075 duration budget

def _zina(bpm=96.0, nb=70):
    """Slow build-up like Zina (15): 28-bar verse 1, 8-bar instrumental lead-in, an 8-bar
    mix chorus; full edit = 60 bars x 2.5 s = 150 s."""
    g = _grid(nb=nb, bpm=bpm)
    st = _structure(g, verse=(5, 33), choruses=((41, 49), (49, 57)))
    st["sections"] = sorted(st["sections"] + [_sec("intro", 0, 0, 5, g), _sec("inst", 0, 33, 41, g)],
                            key=lambda s: s["start_bar"])
    return g, st


def _blocks(ep):
    return [(s.kind, s.src_start_bar, s.src_end_bar) for s in ep.segments[1:]]


def test_full_plan_kept_when_it_fits_the_budget():
    g = _grid()
    ep = plan_edit(_structure(g), None, g)
    assert ep.edit_variant == "full" and ep.budget_s == 120.0 and ep.skipped_bars == []
    assert ep.played_s == pytest.approx(32 * 2.0) == ep.full_played_s


def test_slow_build_up_trims_verse1_by_8_bar_blocks_into_its_lead_in():
    g, st = _zina()
    full = plan_edit(st, None, g, max_play_s=None)
    assert full.edit_variant == "full" and full.played_s == pytest.approx(150.0)
    ep = plan_edit(st, None, g)
    # verse 1 from its first line for 16 bars, cut on the one to the instrumental lead-in
    assert _blocks(ep) == [("chorus_copy", 41, 49), ("head", 5, 21), ("body", 33, 49)]
    assert ep.edit_variant == "verse_trim" and ep.played_s == pytest.approx(120.0) and ep.played_s <= 120.0 + 0.25
    assert ep.skipped_bars == list(range(21, 33))
    assert ep.mix_chorus == {"start_bar": 41, "end_bar": 49, "index": 1}
    assert ep.window_out_bars == (40, 48) and ep.exit_out_bar == 48
    assert ep.tempo_hold_out_bar == 40
    # entries: verse 1's first line and the instrumental's start (section starts)
    starts = {s["start_bar"] for s in st["sections"]}
    assert all(s.src_start_bar in starts for s in ep.segments[1:])
    assert any("DJAI-075" in w for w in ep.warnings)
    # a looser per-deck budget keeps more of the verse (8-bar phrases from its first line)
    ep2 = plan_edit(st, None, g, max_play_s=140.0)
    assert ep2.edit_variant == "verse_trim" and ep2.played_s <= 140.0
    assert _blocks(ep2) == [("chorus_copy", 41, 49), ("head", 5, 29), ("body", 33, 49)]


def test_skip_verse_puts_a_post_chorus_between_the_copy_and_the_mix_chorus():
    g = _grid()
    st = _structure(g, verse=(4, 20), choruses=((20, 28), (40, 48)))
    st["sections"] = sorted(st["sections"] + [_sec("postchorus", 0, 28, 32, g), _sec("verse", 2, 32, 40, g)],
                            key=lambda s: s["start_bar"])
    # verse_trim needs 32 bars (64 s); copy + post-chorus + mix chorus is 28 bars
    ep = plan_edit(st, None, g, max_play_s=56.0)
    assert ep.edit_variant == "skip_verse"
    assert _blocks(ep) == [("chorus_copy", 20, 28), ("block", 28, 32), ("body", 20, 28)]
    assert ep.played_s == pytest.approx(56.0)
    assert ep.window_out_bars == (20, 28)
    # one step looser: verse 1's first 8 bars come back
    ep = plan_edit(st, None, g, max_play_s=64.0)
    assert ep.edit_variant == "verse_trim"
    assert _blocks(ep) == [("chorus_copy", 20, 28), ("head", 4, 12), ("body", 20, 28)]


def test_16_bar_mix_chorus_under_a_tight_budget_plays_intro_then_the_mix_chorus():
    g = _grid(nb=70)
    st = _structure(g, verse=(4, 20), choruses=((20, 36), (44, 60)))
    # copy (16) + mix chorus (16) back to back would be 32 bars of one chorus: redundant
    for budget in (60.0, 80.0):
        ep = plan_edit(st, None, g, max_play_s=budget)
        assert ep.edit_variant == "mix_chorus_only"
        assert _blocks(ep) == [("body", 20, 36)]
        assert not ep.paste and ep.copy_of is None and ep.cue_bar == 20
        # the mix-out stays in the 16-bar chorus's last 8 bars
        assert ep.window_out_bars == (16, 24) and ep.played_s == pytest.approx(48.0)


def test_song_starting_with_its_chorus_trims_or_skips_the_verse_after_chorus_1():
    g = _grid(nb=70)
    st = _structure(g, verse=None, choruses=((4, 20), (40, 56)))
    st["sections"] = sorted(st["sections"] + [_sec("inst", 0, 20, 24, g), _sec("verse", 0, 24, 40, g)],
                            key=lambda s: s["start_bar"])
    assert plan_edit(st, None, g).edit_variant == "full"          # 60 bars = 120 s
    ep = plan_edit(st, None, g, max_play_s=105.0)
    assert ep.edit_variant == "verse_trim"
    assert _blocks(ep) == [("head", 4, 32), ("body", 40, 56)]     # verse's first 8 bars kept
    ep = plan_edit(st, None, g, max_play_s=100.0)
    assert ep.edit_variant == "skip_verse"
    assert _blocks(ep) == [("head", 4, 24), ("body", 40, 56)]


def test_energy_breaks_ties_between_equally_long_plans():
    g, st = _zina()
    # two 48-bar plans with a lead-in: verse 5-21 + inst 33-41, or verse 5-13 + a
    # later verse section 25-41; loud bars 25-33 make the second one win
    st["sections"] = sorted(st["sections"] + [_sec("verse", 1, 25, 33, g)], key=lambda s: s["start_bar"])
    db = np.full(70, -20.0)
    db[25:33] = -12.0
    ep = plan_edit(st, {"bars": {"mix_db": list(db)}}, g)
    assert ep.played_s == pytest.approx(120.0)
    assert _blocks(ep) == [("chorus_copy", 41, 49), ("head", 5, 13), ("body", 25, 49)]


def test_trimmed_edit_renders_sample_exact_joins_on_the_one():
    g, st = _zina()
    mix, stems = _audio(g)
    ep = plan_edit(st, None, g)
    pcm, tl = render_edit(mix, stems, g, ep, RATE, fills=False)
    f = lambda k: int(round(g.bars[k] * RATE))
    j1, j2, j3 = tl["segment_out_frames"]
    assert j2 - j1 == f(49) - f(41) and j3 - j2 == f(21) - f(5)
    bf = tl["bar_frames"]
    assert bf[16] == j2 and bf[32] == j3
    # after the 8 ms crossfade the body is the instrumental's downbeat, sample for sample
    assert np.array_equal(pcm["mix"][j3:j3 + 40000], mix[f(33):f(33) + 40000])
    n = int(0.008 * RATE)
    assert np.array_equal(pcm["mix"][j3 - n - 2000:j3 - n], mix[f(21) - n - 2000:f(21) - n])
    for j in range(32, 48):
        assert bf[j] - j3 == f(33 + j - 32) - f(33)
    assert len(pcm["mix"]) == tl["prefix_frames"] + (f(49) - f(41)) + (f(21) - f(5)) + (len(mix) - f(33))
    assert tl["edit"]["edit_variant"] == "verse_trim" and tl["edit"]["played_s"] == pytest.approx(120.0)
    assert bf[48] / RATE == pytest.approx(ep.played_s, abs=0.01)


@pytest.mark.slow
def test_build_edit_deck_records_variant_and_honours_a_per_deck_budget(tmp_path):
    import json
    from djai.lean.djedit import build_edit_deck
    g, st = _zina()
    (tmp_path / "structure.json").write_text(json.dumps(st))
    mix, stems = _audio(g)
    rec = {"grid": {"bars": [float(b) for b in g.bars]}}
    deck, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE)
    assert deck.info["edit_variant"] == "verse_trim" and deck.info["played_s"] == pytest.approx(120.0)
    assert deck.info["djedit"]["edit_variant"] == "verse_trim" and deck.info["max_play_s"] == 120.0
    assert deck.exit_bar == 48
    deck, _ = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE,
                              overrides={"max_play_s": None})
    assert deck.info["edit_variant"] == "full" and deck.info["played_s"] == pytest.approx(150.0)
    assert deck.exit_bar == 60


# --------------------------------------------------------------------------- word safety at joins

def test_words_after_the_one_with_no_line_crossing_it_are_the_blocks_own():
    g = _grid()
    c = float(g.bars[16])
    words = [{"start": c - 2.0, "end": c - 0.8, "word": "time"},       # line ended before the one
             {"start": c + 0.2, "end": c + 0.8, "word": "whoa"},       # sung: never muted
             {"start": c + 0.8, "end": c + 2.1, "word": "oh"},
             {"start": c + 2.1, "end": c + 2.5, "word": "that"}]       # structure's late first word
    st = _structure(g)
    st["choruses"][0]["first_word_s"] = c + 2.1
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s is None
    assert seg.first_word_s == pytest.approx(c + 0.2)


def test_previous_line_tail_stops_at_the_phrase_gap_and_the_next_word_is_first():
    g = _grid()
    c = float(g.bars[16])
    words = [{"start": c - 0.3, "end": c + 0.5, "word": "muerdeo"},    # crosses the one: previous line
             {"start": c + 1.2, "end": c + 1.8, "word": "llegaron"},   # after a gap: the block's own
             {"start": c + 1.8, "end": c + 2.0, "word": "los"}]        # where the structure snapped
    st = _structure(g)
    st["choruses"][0]["first_word_s"] = c + 1.8
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s == pytest.approx(c + 0.5)
    assert seg.first_word_s == pytest.approx(c + 1.2)


def test_previous_line_running_over_the_one_without_a_gap_stays_muted():
    g = _grid()
    c = float(g.bars[16])
    words = [{"start": c - 0.4, "end": c + 0.01, "word": "too"}, {"start": c + 0.01, "end": c + 0.4, "word": "dark"},
             {"start": c + 0.4, "end": c + 1.2, "word": "matter"}, {"start": c + 1.6, "end": c + 2.0, "word": "you"}]
    st = _structure(g)
    st["choruses"][0]["first_word_s"] = c + 1.6
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s == pytest.approx(c + 1.2)
    assert seg.first_word_s == pytest.approx(c + 1.6)


def test_a_muted_blocks_vocal_does_not_blip_in_the_join_crossfade():
    g = _grid()
    b8 = float(g.bars[8])
    # the word muted at verse 1's one is already sounding in the 8 ms before it
    spans = [(b8 - 0.5, b8 + 0.5), (b8 + 1.0, b8 + 1.5)]
    words = [{"start": b8 - 0.5, "end": b8 + 0.5, "word": "tail"}, {"start": b8 + 1.0, "end": b8 + 1.5, "word": "own"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g, fw_verse=b8 + 1.0), spans, words=words)
    j = tl["segment_out_frames"][1]
    assert ep.segments[2].tail_mute_until_s == pytest.approx(b8 + 0.5)
    assert float(np.abs(pcm["vocals"][j - int(0.02 * RATE):j]).max()) < 1e-6
    assert float(np.abs(pcm["vocals"][j:j + int(0.45 * RATE)]).max()) < 1e-6


def test_next_lines_pickup_left_at_the_copy_end_is_muted_not_chopped():
    g = _grid()
    f24 = float(g.bars[24])
    spans = [(f24 - 3.0, f24 - 2.0), (f24 - 0.5, f24 + 1.0)]
    words = [{"start": f24 - 3.0, "end": f24 - 2.0, "word": "last"},   # the chorus's own last word
             {"start": f24 - 0.5, "end": f24, "word": "pido"},         # next line's pickup: no room for a tail
             {"start": f24, "end": f24 + 1.0, "word": "que"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g), spans, words=words)
    jn = tl["joins"][1]
    j2 = tl["segment_out_frames"][1]
    v = pcm["vocals"]
    assert jn["vocal_tail_frames"] == 0 and jn["lead_out_muted_s"] > 0.4
    assert float(np.abs(v[j2 - int(0.4 * RATE):j2]).max()) < 1e-6      # gone well before the cut
    assert float(np.abs(v[j2 - int(2.8 * RATE):j2 - int(2.2 * RATE)]).max()) > 0.25   # own last word kept


def test_outgoing_tail_stops_before_the_incoming_blocks_first_word():
    g = _grid()
    f24, b8 = float(g.bars[24]), float(g.bars[8])
    spans = [(f24 - 1.0, f24 + 1.0), (b8 + 0.1, b8 + 1.0)]
    words = [{"start": b8 + 0.1, "end": b8 + 1.0, "word": "own"}, {"start": f24 - 1.0, "end": f24 + 0.1, "word": "held"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g, fw_verse=b8 + 0.1), spans, words=words)
    T = tl["joins"][1]["vocal_tail_frames"]
    assert 0 < T <= int(0.08 * RATE)                                   # one lead at a time (DJAI-004)


def test_vocal_sounding_across_an_unmuted_one_enters_with_a_ramp():
    g = _grid()
    c = float(g.bars[16])
    g, mix, stems, ep, pcm, tl = _render(_structure(g), [(c - 1.0, c + 2.0)])     # ASR heard no word there
    j = tl["segment_out_frames"][0]
    v = np.abs(pcm["vocals"])
    assert float(v[j:j + int(0.005 * RATE)].max()) < 0.05
    assert float(v[j + int(0.1 * RATE):j + int(0.2 * RATE)].max()) > 0.25


# --------------------------------------------------------------------------- DJAI-090 fill variety

def _fill_kinds(tl):
    return [(j.get("fill") or {}).get("kind") for j in tl["joins"]]


@pytest.mark.slow
def test_cue_fill_avoids_the_previous_song_and_no_join_repeats_the_one_before(tmp_path):
    import json
    from djai.lean.djedit import build_edit_deck
    g, st = _zina()
    (tmp_path / "structure.json").write_text(json.dumps(st))
    mix, stems = _audio(g)
    rec = {"grid": {"bars": [float(b) for b in g.bars]}}
    ov = {"max_play_s": None}
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE, overrides=ov)
    free = _fill_kinds(tl)
    assert len(free) >= 2 and all(free)
    assert all(a != b for a, b in zip(free, free[1:]))
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE,
                            overrides={**ov, "cue_fill_avoid": free[0]})
    avoided = _fill_kinds(tl)
    assert avoided[0] != free[0]
    assert all(a != b for a, b in zip(avoided, avoided[1:]))
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE,
                            overrides={**ov, "cue_fill_avoid": free[0]})
    assert _fill_kinds(tl) == avoided


def test_fill_seed_comes_from_the_songs_identity_not_its_names_length(tmp_path, monkeypatch):
    import json
    from djai.lean import djedit
    g, st = _zina()
    (tmp_path / "structure.json").write_text(json.dumps(st))
    rec = {"grid": {"bars": [float(b) for b in g.bars]}}

    class Seen(Exception):
        pass

    def seed_of(name):
        def spy(*a, seed, **kw):
            raise Seen(seed)
        monkeypatch.setattr(djedit, "render_edit", spy)
        with pytest.raises(Seen) as e:
            djedit.build_edit_deck(name, rec, None, {}, g, tmp_path, last=False, rate=RATE)
        return e.value.args[0]
    assert seed_of("34") != seed_of("37")
    assert seed_of("34") == seed_of("34")


def test_set_loop_passes_the_previous_cue_fill_and_keys_the_deck_cache_on_it(tmp_path, monkeypatch):
    import argparse
    from pathlib import Path
    from djai.lean import cli, levels
    from djai.lean.mix import Deck
    kinds = {"34": "sweep", "37": "snare_roll", "38": "tom_fill"}
    built = []

    def build(path, work, *, last, save_prepared=None, style="chorus", overrides=None):
        built.append((path.stem, (overrides or {}).get("cue_fill_avoid")))
        z = np.zeros((RATE, 2), np.float32)
        return Deck(name=path.stem, mix=z, vocals=z.copy(), bar_frames=[0, RATE], bpm=120.0, beats_per_bar=4,
                    info={"djedit": {"joins": [{"kind": "intro->chorus_copy",
                                                "fill": {"kind": kinds[path.stem]}}]}}), {}
    monkeypatch.setattr(cli, "build_deck", build)
    monkeypatch.setattr(cli, "plan", lambda *a, **k: None)
    monkeypatch.setattr(cli, "render", lambda *a, **k: {"duration_s": 0, "master": {}, "vocal_overlap": 0})
    monkeypatch.setattr(levels, "song_peak_trims",
                        lambda decks, rate: [{"name": d.name, "trim_db": 0.0, "lift_db": 0.0} for d in decks])
    args = argparse.Namespace(songs=[Path("34.mp3"), Path("37.mp3"), Path("38.mp3")], work=tmp_path,
                              out=tmp_path / "out", overlap=8, style="djedit", fixed_joins=True)
    cache = {}
    rep = cli.render_songs(args, cache=cache)
    assert built == [("34", None), ("37", "sweep"), ("38", "snare_roll")]
    assert [s["name"] for s in rep["manifest"]["songs"]] == ["34", "37", "38"]   # traceable to its analyses
    assert rep["manifest"]["settings"]["style"] == "djedit"
    built.clear()
    cli.render_songs(args, cache=cache)
    assert built == []                              # same set: nothing rebuilt
    kinds["34"] = "clap_roll"                       # song 34 rebuilt to another cue fill: 37's fill must follow
    cli.render_songs(args, {"34": {"fill_db": 1.0}}, cache)
    assert built == [("34", None), ("37", "clap_roll")]


def test_inner_join_repeats_the_kind_rather_than_place_a_fill_nobody_hears(monkeypatch):
    from djai.lean import djedit
    g = _grid()
    ep = plan_edit(_structure(g), None, g)
    mix, stems = _audio(g)

    def fake(out, end, *a, avoid=None, **kw):
        out[end - 100:end] += 1.0
        return {"kind": "tom_fill" if avoid else "snare_roll", "audible": not avoid, "source": "fills"}
    monkeypatch.setattr(djedit, "place_join_fill", fake)
    pcm, tl = render_edit(mix, stems, g, ep, RATE)
    assert [j["fill"]["kind"] for j in tl["joins"]][:2] == ["snare_roll", "snare_roll"]
    dry, _ = render_edit(mix, stems, g, ep, RATE, fills=False)
    J = tl["joins"][1]["out_frame"]
    assert (pcm["mix"] - dry["mix"])[J - 50:J].mean() == pytest.approx(1.0, abs=1e-3)   # first try removed


def _w(start, end, word="x"):
    return {"start": start, "end": end, "word": word}


def test_snap_keeps_an_onset_inside_a_word_instead_of_jumping_to_the_next_word():
    # song 31: calibrated onset of "Que" 10.38 is inside its ASR word (10.11-10.63), and the
    # next word's start is 20 ms nearer than its own: the first word must not be dropped
    words = [_w(10.11, 10.63, "Que"), _w(10.63, 10.95, "bueno")]
    assert snap_to_words(words, 10.38) == 10.38


def test_snap_still_moves_to_a_nearby_word_start():
    words = [_w(10.11, 10.63), _w(10.63, 10.95)]
    assert snap_to_words(words, 10.60) == 10.63      # aligner difference at a word boundary
    assert snap_to_words(words, 10.08) == 10.11      # just before a word
    assert snap_to_words(words, 12.0) == 12.0        # nothing near: unchanged
    assert snap_to_words([], 12.0) == 12.0 and snap_to_words(words, None) is None
