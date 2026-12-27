"""tools/qa/bar_proof.py on synthetic songs: extra beats, grids on the wrong beat, the votes on the half, no harmony or drums."""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("bar_proof", Path(__file__).parents[1] / "tools/qa/bar_proof.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

SR, BPM = bp.SR, 120.0
BEAT = int(SR * 60 / BPM)
ROOTS = (220.0, 174.61, 261.63, 196.0, 146.83, 164.81, 233.08, 207.65)     # one chord a bar, 8-bar progression


def tone(freq, length, gain):
    t = np.arange(length) / SR
    return gain * sum(np.sin(2 * np.pi * freq * r * t) for r in (1, 1.26, 1.5)) * np.minimum(1, (length - np.arange(length)) / 200)


def hit(kind, gain, rng):
    t = np.arange(int(.09 * SR)) / SR
    body = np.sin(2 * np.pi * 60 * t) if kind == "kick" else rng.standard_normal(len(t))
    return gain * body * np.exp(-t * 40)


def song(bars=32, extra_at=None, static=False, seed=0):
    """``(harmony, drums)``; ``extra_at``: 2 more beats of the previous bar before this bar."""
    rng = np.random.default_rng(seed)
    beats = [(0 if static else b % 8, k) for b in range(bars) for k in range(4)]
    if extra_at is not None:
        beats[4 * extra_at:4 * extra_at] = [beats[4 * extra_at - 2], beats[4 * extra_at - 1]]
    harm, drums = np.zeros(len(beats) * BEAT), np.zeros(len(beats) * BEAT)
    for i, (chord, k) in enumerate(beats):
        part = slice(i * BEAT, (i + 1) * BEAT)
        harm[part] = tone(ROOTS[chord], BEAT, .15)
        for offset, kind, gain in ([(0, "kick", 1.0)], [(0, "snare", .4)], [(0, "kick", .6), (.5, "kick", .5)],
                                   [(0, "snare", .4), (.5, "snare", .2)])[k]:
            one = hit(kind, gain, np.random.default_rng(k))[:BEAT // 2]
            drums[part.start + int(offset * BEAT):][:len(one)] += one
    return (harm + 1e-4 * rng.standard_normal(len(harm))).astype(np.float32), drums.astype(np.float32)


def voice(n_beats, shift=0):
    """A phrase of 4 beats at every second bar line, ``shift`` beats late."""
    y = np.zeros(n_beats * BEAT, np.float32)
    for b in range(shift, n_beats - 4, 8):
        y[b * BEAT:(b + 4) * BEAT] = tone(440.0, 4 * BEAT, .2)
    return y


def judged(harm, drums, beat1_s=0.0, sung=None, downbeats=None):
    n = int((len(harm) / SR - beat1_s) * BPM / 60)
    f = bp.features(harm, drums, harm, BPM, beat1_s, n)
    if sung is not None:
        f["voice"] = bp.envelope(sung, BPM, beat1_s, n)
    db = 20 * np.log10(bp._rms(drums) / bp._rms(harm + drums))
    return bp.judge(f, BPM, beat1_s, db, downbeats)


def test_a_clean_song_is_ok_on_both():
    harm, drums = song()
    m = judged(harm, drums, sung=voice(128))
    assert (m["inserted"], m["half"]) == ("no", "ok"), m
    assert m["votes"]["chords"] == m["votes"]["phrases"] == "1"


def test_one_kind_of_evidence_is_not_enough():
    assert judged(*song())["half"] == "not settled"


def test_kinds_that_disagree_are_not_settled():
    harm, drums = song()
    m = judged(harm, drums, sung=voice(128), downbeats=np.arange(1.0, 60.0, 2.0))
    assert m["votes"]["tracker"] == "3" and m["half"] == "not settled", m


def test_two_inserted_beats_are_found_and_placed():
    m = judged(*song(extra_at=16))
    assert m["inserted"] == "yes", m
    assert abs(m["inserted_s"] - 32.0) <= 4.0, m          # bar 17 starts at 32 s; within 2 bars


def test_a_grid_that_starts_on_beat_3_is_off_by_two():
    harm, drums = song()
    m = judged(harm, drums, beat1_s=1.0, sung=voice(128))
    assert (m["inserted"], m["half"], m["off_by"]) == ("no", "off", 2), m


def test_a_grid_one_beat_late_is_off_by_one():
    m = judged(*song(), beat1_s=0.5)
    assert m["half"] == "off" and abs(m["off_by"]) == 1, m


def test_pushed_chords_count_for_the_next_beat_1():
    assert bp.chord_vote([43, 13, 3, 29], [])[0] == "1"
    assert bp.chord_vote([0, 0, 0, 31], []) == (None, -1)
    assert bp.chord_vote([32, 0, 73, 0], [])[0] == "3"


def test_drum_entries_on_the_bar_line_vote():
    harm, drums = song()
    for bar in (4, 12, 20, 28):
        drums[bar * 4 * BEAT:(bar + 2) * 4 * BEAT] = 0
    n = 128
    env = bp.envelope(drums, BPM, 0.0, n)
    beats = bp.arrangement(env, env, np.zeros((n, 3)))
    assert beats.count(0) >= 4 and beats.count(2) == 0, beats


def test_a_ringing_crash_votes_and_a_drum_hit_does_not():
    n = 64
    quiet = np.full(n * bp.STEPS, 1e-3)
    ring = quiet.copy()
    for beat in (8, 24, 40, 56):
        ring[beat * bp.STEPS:(beat + 2) * bp.STEPS] = .2
    flat = np.ones(n * bp.STEPS) * .1
    assert bp.arrangement(flat, ring, np.zeros((n, 3))) == [0, 0, 0, 0]
    hits = quiet.copy()
    hits[::bp.STEPS] = .2
    assert bp.arrangement(flat, hits, np.zeros((n, 3))) == []


def test_no_harmony_or_no_drums_is_not_settled():
    assert judged(*song(static=True))["inserted"] == "not settled"
    harm, drums = song()
    m = judged(harm, drums * 1e-3)
    assert (m["inserted"], m["half"]) == ("not settled", "not settled")


def test_a_silent_stem_is_said_not_raised():
    assert bp.silent_line("51", "drum stem is silent") == "51 INSERTED not settled | HALF not settled (drum stem is silent)"


def test_a_file_is_lined_up_with_the_original():
    rng = np.random.default_rng(3)
    original = rng.standard_normal(60 * SR).astype(np.float32)
    at, start = bp.line_up(original[2 * SR:50 * SR], original, 1.0)
    assert abs(at(10.0) - 12.0) < 0.01 and start == 0.0


def test_a_looped_intro_is_left_out_of_the_stem_reading():
    original = np.random.default_rng(4).standard_normal(90 * SR).astype(np.float32)
    loop = original[40 * SR:48 * SR]
    at, start = bp.line_up(np.concatenate([loop, loop, original[:60 * SR]]), original, 1.0)
    assert 13.0 <= start <= 21.0 and abs(at(30.0) - 14.0) < 0.01


def test_the_line_names_both_answers():
    text = bp.line("07", BPM, judged(*song(extra_at=16)), "stems")
    assert text.startswith("07 INSERTED yes at ") and "| HALF " in text and "votes: " in text


def beat_events(shift=0.0, clap_shift=0.0, bars=32):
    """A kick between the lines, claps on 2 and 4, chords and sections on the bar; ``shift`` moves all but the kick."""
    bar = 4 * 60 / BPM
    at = lambda beats, b: b * bar + (beats * 60 / BPM)
    hits = lambda places: np.array([(at(p, b), 1.0, 0.05) for b in range(bars) for p in places])
    moved = lambda places: hits([p + shift for p in places])
    return {"kick": hits([0.5, 2.5]), "snare": moved([1 + clap_shift, 3 + clap_shift]), "hat": hits([0, .5, 1, 1.5]),
            "chords": np.array([at(shift, b) for b in range(0, bars, 2)]),
            "sections": np.array([at(shift, b) for b in range(0, bars, 8)])}


def test_offbeat_kicks_with_the_backbeat_on_the_lines_are_ok():
    m = bp.judge_beat(beat_events(), BPM, 0.0)
    assert m["beat"] == "ok" and m["slots"]["kick"]["count"][1::2].sum() == 64, m["votes"]


def test_a_grid_half_a_beat_off_is_named():
    m = bp.judge_beat(beat_events(shift=0.5), BPM, 0.0)
    assert m["beat"] == "half off", m["votes"]
    assert bp.beat_line("21", BPM, m, "stems", detail=True).startswith("21 BEAT half off")


def test_claps_between_the_lines_against_chords_on_them_are_not_settled():
    assert bp.judge_beat(beat_events(clap_shift=0.5), BPM, 0.0)["beat"] == "not settled"


def test_attacks_are_found_at_their_start_and_long_ones_are_longer():
    rng = np.random.default_rng(5)
    y = np.zeros(SR * 6, np.float32)
    for t, decay in ((1.0, .01), (2.0, .01), (3.0, .2), (4.0, .2)):
        n = np.arange(int(SR * .5)) / SR
        y[int(t * SR):][:len(n)] += (rng.standard_normal(len(n)) * np.exp(-n / decay)).astype(np.float32)
    got = bp.band_attacks(y, *bp.DRUM_BANDS["hat"])
    assert np.allclose(got[:, 0], [1, 2, 3, 4], atol=.01)
    assert got[2, 2] > bp.OPEN_S > got[0, 2]


def test_a_stem_entering_on_the_line_is_placed_there_and_a_rest_is_not_a_section():
    y = np.zeros(SR * 32, np.float32)
    for i in range(64, 128):                       # eighths of 0.25 s: enters at 16 s, every 7th eighth silent
        if i % 7:
            y[int(i * .25 * SR):int((i + 1) * .25 * SR)] = .2
    assert bp.level_steps(y, BPM, 0.0, 128).tolist() == [16.0]


def drum_events(bars=64, shift_at=None, shift=1, kicks=(0, 3, 4), new_pattern_from=None, gap=8):
    """Kick and snare attacks: snare on 2 and 4; ``shift`` extra beats before bar ``shift_at``, after ``gap`` silent bars."""
    beat, kick, snare, extra = 60 / BPM, [], [], 0.0
    for bar in range(bars):
        if bar == shift_at:
            extra = shift * beat
        if shift_at is not None and shift_at - gap <= bar < shift_at:
            continue
        changed = new_pattern_from is not None and bar >= new_pattern_from
        t = bar * 4 * beat + extra
        kick += [(t + e * beat / 2, 1.0, .05) for e in ((1, 2, 7) if changed else kicks)]
        snare += [(t + e * beat / 2, 1.0, .05) for e in ((5,) if changed else (2, 6))]
    return np.array(kick), np.array(snare), bars * 4 * beat + extra


def shifted(**kw):
    kick, snare, length = drum_events(**kw)
    return bp.judge_shift(kick, snare, BPM, length)


def test_a_steady_song_has_no_shift():
    assert shifted()["shift"] == 0


def test_an_extra_beat_after_a_break_is_found_and_placed():
    for extra in (1, 2, 3):
        m = shifted(shift_at=40, shift=extra)
        assert m["shift"] == extra, m
        assert m["from_s"] <= 72 and m["to_s"] >= 80, m       # the break runs from 64 s to 80 s
    assert bp.shift_line("24", shifted(shift_at=40)).startswith("24 SHIFT +1 beat between ")


def test_a_changed_pattern_is_not_a_shift():
    assert shifted(new_pattern_from=32)["shift"] is None


def test_a_pattern_that_repeats_every_beat_is_not_settled():
    beat = 60 / BPM
    hits = np.array([(i * beat, 1.0, .05) for i in range(256)])
    assert bp.judge_shift(hits, hits, BPM, 256 * beat)["shift"] is None


def test_a_tempo_that_moves_is_not_settled():
    kick, snare, length = drum_events()
    for ev in (kick, snare):
        ev[:, 0] *= 1 + 0.02 * ev[:, 0] / length
    assert bp.judge_shift(kick, snare, BPM, length * 1.02)["shift"] is None


def test_none_is_not_said_about_an_ending_no_block_speaks_for():
    kick, snare, length = drum_events(new_pattern_from=48)        # the last quarter is another pattern
    m = bp.judge_shift(kick, snare, BPM, length)
    assert m["shift"] is None, m

