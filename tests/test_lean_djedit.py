"""DJ edit format (djedit.py) on synthetic grids/structures.

Establishes software behaviour (the song's own order, bar maths, pickup/tail rules,
the sample-exact intro join, exit window), not musical quality.
"""
import numpy as np
import pytest

from djai.lean.djedit import (derive_structure, first_word, normalize_structure,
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

def _blocks(ep):
    return [(s.kind, s.src_start_bar, s.src_end_bar) for s in ep.segments[1:]]


def test_plan_is_the_intro_then_the_song_in_its_own_order_to_chorus_two():
    g = _grid()                                   # verse 1 8-16, chorus 1 16-24, verse 2 24-32, chorus 2 32-40
    ep = plan_edit(_structure(g), None, g)
    kinds = [(s.kind, s.src_start_bar, s.src_end_bar, s.out_start_bar, s.out_end_bar) for s in ep.segments]
    assert kinds == [("intro", None, None, 0, 8), ("body", 8, 40, 8, 40)]
    assert ep.cue_bar == 8                        # verse 1 follows the intro
    assert ep.mix_chorus == {"start_bar": 32, "end_bar": 40, "index": 2}
    assert ep.exit_out_bar == 40 and ep.window_out_bars == (32, 40) and ep.tempo_hold_out_bar == 32


def test_sixteen_bar_chorus_two_mixes_out_in_its_second_half():
    g = _grid(nb=60)
    ep = plan_edit(_structure(g, choruses=((16, 24), (32, 48))), None, g)
    assert _blocks(ep) == [("body", 8, 48)]
    assert ep.window_out_bars == (40, 48)         # source bars 40-48, the chorus's second half
    assert ep.mix_chorus["start_bar"] == 32


def test_song_opening_with_its_chorus_keeps_that_and_mixes_out_in_the_next_one():
    g = _grid()
    st = _structure(g, verse=(12, 20), choruses=((4, 12), (20, 36)))
    ep = plan_edit(st, None, g)
    assert _blocks(ep) == [("body", 4, 36)] and ep.cue_bar == 4
    assert ep.segments[1].label.startswith("chorus 1")
    assert ep.window_out_bars == (32, 40) and not any("second chorus" in w for w in ep.warnings)


def test_back_to_back_chorus_blocks_are_one_chorus():
    g = _grid(nb=70)                              # chorus 1 is 16-32 (two blocks); chorus 2 follows verse 2
    ep = plan_edit(_structure(g, choruses=((16, 24), (24, 32), (48, 56))), None, g)
    assert _blocks(ep) == [("body", 8, 56)] and ep.mix_chorus["start_bar"] == 48


@pytest.mark.parametrize("choruses,end", [(((16, 24),), 24), (((16, 24), (24, 32)), 32)],
                         ids=["only_one_chorus", "only_a_double_chorus"])
def test_without_a_second_chorus_the_order_is_kept_and_the_reason_is_given(choruses, end):
    g = _grid()
    ep = plan_edit(_structure(g, choruses=choruses), None, g)
    assert _blocks(ep) == [("body", 8, end)] and ep.window_out_bars[1] == end
    assert any("no second chorus found" in w for w in ep.warnings)


def test_a_song_over_the_time_limit_skips_no_section_and_says_so():
    g, st = _long()
    ep = plan_edit(st, None, g)
    assert _blocks(ep) == [("body", 8, 56)]
    assert ep.played_s == pytest.approx(140.0) and ep.budget_s == 120.0
    assert any("over the 120 s limit" in w for w in ep.warnings)
    assert not any("limit" in w for w in plan_edit(st, None, g, max_play_s=None).warnings)


def test_structure_records_own_mix_chorus_does_not_move_the_switch():
    g = _grid()
    st = _structure(g)
    st["mix_chorus"] = st["choruses"][0]          # the older rule: the chorus after verse 1
    rec = {"grid": g.to_json()}
    assert normalize_structure(st, rec, [])["mix_chorus"]["start_bar"] == 32
    assert plan_edit(st, rec, g).mix_chorus["start_bar"] == 32


def test_short_chorus_snippet_before_verse_is_not_chorus_one():
    g = _grid()
    ep = plan_edit(_structure(g, choruses=((4, 6), (16, 24), (32, 40))), None, g)
    assert _blocks(ep) == [("body", 8, 40)]
    assert any("snippet" in w for w in ep.warnings)


def test_pickup_is_carried_and_a_long_lead_in_moves_the_cut_a_bar_back():
    g = _grid()
    seg = plan_edit(_structure(g, fw_verse=float(g.bars[8]) - 0.5), None, g).segments[1]
    assert seg.src_start_bar == 8 and seg.pickup_s == pytest.approx(0.65, abs=1e-6)   # 0.5 + 0.15 pre-roll
    ep = plan_edit(_structure(g, fw_verse=float(g.bars[8]) - 2.5), None, g)           # 1.25 bars early
    seg = ep.segments[1]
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
    assert st["mix_chorus"]["start_bar"] == 32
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
    pcm, tl = render_edit(mix, stems, g, ep, RATE, fills=fills)
    return g, mix, stems, ep, pcm, tl


def test_rendered_sections_come_in_the_songs_order_with_verse_1_first():
    g = _grid()
    mix, stems = _audio(g)
    f = lambda k: int(round(g.bars[k] * RATE))
    for k, gain in ((8, 0.5), (16, 0.75), (24, 1.0), (32, 1.25)):     # every section sounds different
        mix[f(k):f(k + 8)] *= gain
    ep = plan_edit(_structure(g), None, g)
    pcm, tl = render_edit(mix, stems, g, ep, RATE, fills=False)
    j, = tl["segment_out_frames"]
    k = int(0.003 * RATE)
    # after the 3 ms fade-in: verse 1, chorus 1, verse 2, chorus 2, sample for sample, nothing moved or left out
    n = f(40) - f(8)
    assert np.array_equal(pcm["mix"][j + k:j + n], mix[f(8) + k:f(40)])
    for bar in range(8, 41):
        assert tl["bar_frames"][bar] - j == f(bar) - f(8)
    assert len(pcm["mix"]) == len(pcm["vocals"]) == tl["prefix_frames"] + len(mix) - f(8)
    assert tl["joins"][0]["kind"] == "intro->body" and len(tl["joins"]) == 1
    assert tl["joins"][0]["src_grid_err_ms"] == pytest.approx(0.0, abs=0.012)


def test_previous_line_tail_on_the_first_downbeat_is_muted():
    g = _grid()
    c = float(g.bars[8])
    spans = [(c - 1.0, c + 0.5), (c + 0.7, c + 1.5)]   # tail word on the one, then verse 1
    words = [{"start": c - 1.0, "end": c - 0.01, "word": "my"}, {"start": c + 0.01, "end": c + 0.5, "word": "head"},
             {"start": c + 0.7, "end": c + 1.5, "word": "oh"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g, fw_verse=c + 0.7), spans, words=words)
    assert ep.segments[1].tail_mute_until_s == pytest.approx(c + 0.5)
    j = tl["segment_out_frames"][0]
    v = pcm["vocals"]
    assert float(np.abs(v[j + 1000:j + int(0.45 * RATE)]).max()) < 1e-6      # tail muted
    assert float(np.abs(v[j + int(0.75 * RATE):j + int(1.4 * RATE)]).max()) > 0.25   # verse sings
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
        seg = plan_edit(_structure(g, fw_verse=v8 - early), None, g).segments[1]
        assert seg.pickup_s == pytest.approx(early + 0.15, abs=1e-6) and seg.tail_mute_until_s is None
    # the previous line ends 0.08 s before the pickup word: the carry starts 0.02 s after it
    words = [{"word": "line", "start": v8 - 1.2, "end": v8 - 0.58}, {"word": "Si", "start": v8 - 0.5, "end": v8 + 0.2}]
    seg = plan_edit(_structure(g, fw_verse=v8 - 0.5), None, g, words=words).segments[1]
    assert seg.pickup_s == pytest.approx(0.5 + 0.06, abs=1e-6)
    # a word on/after the one is no pickup
    assert plan_edit(_structure(g, fw_verse=v8 + 0.05), None, g).segments[1].pickup_s == 0.0


def test_pickup_vocal_is_carried_over_the_intro_end():
    g = _grid()
    v8 = float(g.bars[8])
    words = [{"start": v8 - 0.5, "end": v8, "word": "and"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g, fw_verse=v8 - 0.5), [(v8 - 0.5, v8 + 1.5)], words=words)
    j = tl["segment_out_frames"][0]
    assert tl["joins"][0]["pickup_frames"] == int(round(0.65 * RATE))
    checks = word_checks(ep, tl, words, g, RATE, vocals=stems["vocals"])
    assert checks[0]["pickup_carried"] and checks[0]["beat1"]
    assert checks[0]["onset_beats"] == pytest.approx(-1.0, abs=0.06)
    assert float(np.abs(pcm["vocals"][j - int(0.4 * RATE):j]).max()) > 0.25


def test_early_asr_start_in_vocal_silence_is_not_a_cut_pickup():
    g = _grid()
    v8 = float(g.bars[8])
    # ASR says the verse's first word starts 0.8 s early; the vocal stem sings from +0.3 s
    st = _structure(g, fw_verse=v8 - 0.8)
    words = [{"word": "Si", "start": v8 - 0.8, "end": v8 + 0.5}]
    g, mix, stems, ep, pcm, tl = _render(st, [(v8 + 0.3, v8 + 1.5)], words=words)
    assert tl["joins"][0].get("pickup_dropped_silent")
    r = word_checks(ep, tl, words, g, RATE, vocals=stems["vocals"])[0]
    assert r["asr_start_early"] and r["offset_beats_asr"] == pytest.approx(-1.6, abs=0.01)
    assert r["offset_beats"] == pytest.approx(0.6, abs=0.06) and r["beat1"]


# --------------------------------------------------------------------------- DJAI-075 time limit

def _long(bpm=96.0, nb=70):
    """A slow song: verse 1, chorus 1, verse 2, chorus 2 = 48 bars; with the intro 56 x 2.5 s = 140 s."""
    g = _grid(nb=nb, bpm=bpm)
    return g, _structure(g, verse=(8, 24), choruses=((24, 32), (48, 56)))


@pytest.mark.slow
def test_build_edit_deck_keeps_a_long_song_whole_and_records_its_time(tmp_path):
    import json
    from djai.lean.djedit import build_edit_deck
    g, st = _long()
    (tmp_path / "structure.json").write_text(json.dumps(st))
    mix, stems = _audio(g)
    rec = {"grid": {"bars": [float(b) for b in g.bars]}}
    deck, _ = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE)
    assert deck.info["played_s"] == pytest.approx(140.0) and deck.info["max_play_s"] == 120.0
    assert deck.exit_bar == 56 and any("limit" in w for w in deck.info["djedit"]["warnings"])


# --------------------------------------------------------------------------- word safety at joins

def test_words_after_the_one_with_no_line_crossing_it_are_the_blocks_own():
    g = _grid()
    c = float(g.bars[8])
    words = [{"start": c - 2.0, "end": c - 0.8, "word": "time"},       # line ended before the one
             {"start": c + 0.2, "end": c + 0.8, "word": "whoa"},       # sung: never muted
             {"start": c + 0.8, "end": c + 2.1, "word": "oh"},
             {"start": c + 2.1, "end": c + 2.5, "word": "that"}]       # structure's late first word
    st = _structure(g, fw_verse=c + 2.1)
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s is None
    assert seg.first_word_s == pytest.approx(c + 0.2)


def test_previous_line_tail_stops_at_the_phrase_gap_and_the_next_word_is_first():
    g = _grid()
    c = float(g.bars[8])
    words = [{"start": c - 0.3, "end": c + 0.5, "word": "muerdeo"},    # crosses the one: previous line
             {"start": c + 1.2, "end": c + 1.8, "word": "llegaron"},   # after a gap: the block's own
             {"start": c + 1.8, "end": c + 2.0, "word": "los"}]        # where the structure snapped
    st = _structure(g, fw_verse=c + 1.8)
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s == pytest.approx(c + 0.5)
    assert seg.first_word_s == pytest.approx(c + 1.2)


def test_previous_line_running_over_the_one_without_a_gap_stays_muted():
    g = _grid()
    c = float(g.bars[8])
    words = [{"start": c - 0.4, "end": c + 0.01, "word": "too"}, {"start": c + 0.01, "end": c + 0.4, "word": "dark"},
             {"start": c + 0.4, "end": c + 1.2, "word": "matter"}, {"start": c + 1.6, "end": c + 2.0, "word": "you"}]
    st = _structure(g, fw_verse=c + 1.6)
    seg = plan_edit(st, None, g, words=words).segments[1]
    assert seg.tail_mute_until_s == pytest.approx(c + 1.2)
    assert seg.first_word_s == pytest.approx(c + 1.6)


def test_a_muted_starts_vocal_does_not_blip_at_the_intro_join():
    g = _grid()
    b8 = float(g.bars[8])
    # the word muted at verse 1's one is already sounding in the 8 ms before it
    spans = [(b8 - 0.5, b8 + 0.5), (b8 + 1.0, b8 + 1.5)]
    words = [{"start": b8 - 0.5, "end": b8 + 0.5, "word": "tail"}, {"start": b8 + 1.0, "end": b8 + 1.5, "word": "own"}]
    g, mix, stems, ep, pcm, tl = _render(_structure(g, fw_verse=b8 + 1.0), spans, words=words)
    j = tl["segment_out_frames"][0]
    assert ep.segments[1].tail_mute_until_s == pytest.approx(b8 + 0.5)
    assert float(np.abs(pcm["vocals"][j - int(0.02 * RATE):j]).max()) < 1e-6
    assert float(np.abs(pcm["vocals"][j:j + int(0.45 * RATE)]).max()) < 1e-6


def test_vocal_sounding_across_an_unmuted_one_enters_with_a_ramp():
    g = _grid()
    c = float(g.bars[8])
    g, mix, stems, ep, pcm, tl = _render(_structure(g), [(c - 1.0, c + 2.0)])     # ASR heard no word there
    j = tl["segment_out_frames"][0]
    v = np.abs(pcm["vocals"])
    assert float(v[j:j + int(0.005 * RATE)].max()) < 0.05
    assert float(v[j + int(0.1 * RATE):j + int(0.2 * RATE)].max()) > 0.25


# --------------------------------------------------------------------------- DJAI-090 fill variety

def _fill_kinds(tl):
    return [(j.get("fill") or {}).get("kind") for j in tl["joins"]]


@pytest.mark.slow
def test_cue_fill_avoids_the_previous_songs_kind(tmp_path):
    import json
    from djai.lean.djedit import build_edit_deck
    g = _grid()
    (tmp_path / "structure.json").write_text(json.dumps(_structure(g)))
    mix, stems = _audio(g)
    rec = {"grid": {"bars": [float(b) for b in g.bars]}}
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE)
    free = _fill_kinds(tl)
    assert len(free) == 1 and free[0]
    ov = {"cue_fill_avoid": free[0]}
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE, overrides=ov)
    avoided = _fill_kinds(tl)
    assert avoided[0] != free[0]
    _, tl = build_edit_deck("15", rec, mix, stems, g, tmp_path, last=False, rate=RATE, overrides=ov)
    assert _fill_kinds(tl) == avoided


def test_fill_seed_comes_from_the_songs_identity_not_its_names_length(tmp_path, monkeypatch):
    import json
    from djai.lean import djedit
    g, st = _long()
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
                    info={"djedit": {"joins": [{"kind": "intro->body",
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
