"""Mashup scorer on synthetic stems built here (no audio files). Heuristic scores: these tests check ordering
and direction, not calibrated values."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import mashup

RATE = 16000
BPM = 120.0
BAR_S = 2.0
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(semi: int, octave: int) -> float:
    return 440.0 * 2 ** ((semi - 9 + 12 * (octave - 4)) / 12)


def tone(freq: float, n: int, amp: float, harmonics: int = 3) -> np.ndarray:
    t = np.arange(n) / RATE
    return sum(amp / (k + 1) * np.sin(2 * np.pi * freq * (k + 1) * t) for k in range(harmonics))


def vocal_stem(notes_per_bar: list[list[int]], amp: float = 0.2) -> np.ndarray:
    out = []
    for notes in notes_per_bar:
        n = int(BAR_S * RATE) // len(notes)
        out += [tone(hz(s, 4), n, amp) for s in notes]
    return np.concatenate(out)


def inst_stems(chords: list[list[int]], *, amp: float = 0.15, drums: float = 0.02, other_gain: float = 1.0):
    """chords: per bar a list of pitch classes; bass plays the root at C3, the melody stem the chord at C4."""
    bass, other, drm = [], [], []
    rng = np.random.default_rng(0)
    n = int(BAR_S * RATE)
    for ch in chords:
        bass.append(tone(hz(ch[0], 3), n, amp))
        other.append(sum(tone(hz(s, 4), n, amp * other_gain / len(ch) * 2) for s in ch))
        drm.append(rng.normal(0, drums, n) if drums else np.zeros(n))
    return {"bass": np.concatenate(bass), "other": np.concatenate(other), "drums": np.concatenate(drm)}


MELODY = [[0, 4], [9, 5], [11, 7], [7, 4]] * 2                # 8 bars of chord tones over C / F / G / C (twice)
CMAJ = [[0, 4, 7], [5, 9, 0], [7, 11, 2], [0, 4, 7]] * 4      # 16 bars C F G C


def shifted(chords, k):
    return [[(p + k) % 12 for p in ch] for ch in chords]


def vocal_track(name="vox", melody=None):
    return mashup.analyse(name, {"vocals": vocal_stem(melody or MELODY), "bass": np.zeros(16 * RATE), "other": np.zeros(16 * RATE)},
                          RATE, BPM)


def inst_track(name, chords, **kw):
    stems = inst_stems(chords, **kw)
    stems["vocals"] = np.zeros_like(stems["bass"])
    return mashup.analyse(name, stems, RATE, BPM)


def test_melody_in_c_prefers_c_major_over_f_sharp_major():
    vox = vocal_track()
    c_inst, fs_inst = inst_track("c", CMAJ), inst_track("fs", shifted(CMAJ, 6))
    ranked = mashup.rank_pairs(vox, [fs_inst, c_inst])
    assert ranked[0].inst_track == "c"
    best = {n: max(x.heuristic for x in ranked if x.inst_track == n) for n in ("c", "fs")}
    assert best["c"] > best["fs"] + 0.1
    # unshifted only, so key shifting cannot rescue the wrong key
    fixed = mashup.rank_pairs(vox, [fs_inst, c_inst], key_shifts=(0,))
    top = {n: max(x.harmony for x in fixed if x.inst_track == n) for n in ("c", "fs")}
    assert top["c"] > top["fs"] + 0.25
    assert ranked[0].key_shift == 0 and ranked[0].tempo_ratio == pytest.approx(1.0)
    assert set(ranked[0].components()) >= {"harmony", "harmony_min", "masking", "residual_vocals", "placement", "phrase", "cost"}


def test_loud_melody_in_the_vocal_band_raises_masking():
    vox = vocal_track()
    quiet = inst_track("quiet", CMAJ, other_gain=0.3)
    loud = inst_track("loud", CMAJ, other_gain=6.0)
    mq = max(mashup.rank_pairs(vox, [quiet], key_shifts=(0,)), key=lambda c: c.heuristic).masking
    ml = max(mashup.rank_pairs(vox, [loud], key_shifts=(0,)), key=lambda c: c.heuristic).masking
    assert ml > mq + 0.3
    # the same energy far above the band does not count as masking
    air = {"bass": tone(hz(0, 3), 16 * 2 * RATE, 0.15), "other": tone(6000.0, 16 * 2 * RATE, 0.3, 1), "drums": np.zeros(16 * 2 * RATE),
           "vocals": np.zeros(16 * 2 * RATE)}
    hi = mashup.analyse("hi", air, RATE, BPM)
    assert max(mashup.rank_pairs(vox, [hi], key_shifts=(0,)), key=lambda c: c.heuristic).masking < 0.1


def test_a_sparse_intro_never_ranks_first():
    vox = vocal_track(melody=[[0, 4], [7, 4], [0, 7], [4, 0]] * 2)   # tonic chord tones only: bare C suits it best
    # 8 bars of a faint bare tonic (best harmony for this melody), then 16 full bars of C F G C
    intro = inst_stems([[0]] * 8, amp=0.004, drums=0.0, other_gain=1.0)
    body = inst_stems(CMAJ)
    stems = {k: np.concatenate([intro[k], body[k]]) for k in intro}
    stems["vocals"] = np.zeros_like(stems["bass"])
    inst = mashup.analyse("sparse", stems, RATE, BPM)
    ranked = mashup.rank_pairs(vox, [inst], top=None)
    assert ranked[0].inst_bar >= 8
    in_intro = [c for c in ranked if c.inst_bar + c.bars <= 8]
    assert in_intro, "an intro slot must be a candidate for this test to mean anything"
    assert max(c.harmony for c in in_intro) > ranked[0].harmony       # the intro WAS the better chord match
    assert max(c.placement for c in in_intro) < 0.2 < ranked[0].placement
    assert max(c.heuristic for c in in_intro) < ranked[0].heuristic


def test_tempo_beyond_six_percent_is_not_a_candidate_and_halving_is():
    vox = vocal_track()
    fast = inst_track("fast", CMAJ)
    odd = mashup.MashupTrack(**{**fast.__dict__, "name": "odd", "bpm": 135.0})
    half = mashup.MashupTrack(**{**fast.__dict__, "name": "half", "bpm": 61.0})
    assert mashup.rank_pairs(vox, [odd]) == []
    got = mashup.rank_pairs(vox, [half], key_shifts=(0,))
    assert got and got[0].tempo_ratio == pytest.approx(61.0 / 60.0, rel=1e-6)   # 61 BPM is half time of 120: 61 / (120 x 0.5)
    assert got[0].cost > 0.0


def test_reranker_hook_default_is_noop_and_custom_one_blends():
    vox = vocal_track()
    insts = [inst_track("c", CMAJ), inst_track("fs", shifted(CMAJ, 6))]
    base = mashup.rank_pairs(vox, insts)
    assert isinstance(mashup.NoopReranker(), mashup.Reranker)
    same = mashup.rank_pairs(vox, insts, reranker=mashup.NoopReranker())
    assert [(c.inst_track, c.inst_bar, c.score) for c in base] == [(c.inst_track, c.inst_bar, c.score) for c in same]

    class Prefers:
        def rescore(self, vocal, instrumental, candidate):
            return 1.0 if instrumental.name == "fs" else 0.0

    out = mashup.rank_pairs(vox, insts, reranker=Prefers(), blend=1.0, rerank_top=50)
    assert out[0].inst_track == "fs" and out[0].learned == 1.0 and out[0].heuristic < out[0].score


def _with_vocals(inst: mashup.MashupTrack, vocal_amp: float, semis: int = 0) -> mashup.MashupTrack:
    melody = [[(p + semis) % 12 for p in notes] for notes in MELODY * 2]
    stems = {"vocals": vocal_stem(melody, amp=vocal_amp), **inst_stems(shifted(CMAJ, semis), other_gain=0.15)}
    return mashup.analyse(inst.name, stems, RATE, BPM)


def test_transition_clash_flags_two_overlapping_vocals_and_passes_vocal_plus_instrumental():
    sung = _with_vocals(inst_track("a", CMAJ), 0.2)
    sung2 = _with_vocals(inst_track("b", CMAJ), 0.2)
    bare = inst_track("inst", CMAJ, other_gain=0.15)
    both = mashup.transition_clash(sung, sung2, 4)
    assert both.flagged and both.vocal_on_vocal > 0.8 and both.clash == both.vocal_on_vocal
    assert any("both songs sing" in r for r in both.reasons)
    ok = mashup.transition_clash(sung, bare, 4)
    assert not ok.flagged and ok.vocal_on_vocal == 0.0 and ok.vocal_masking < 0.1
    assert not mashup.transition_clash(bare, sung, 4, out_start_bar=4).flagged
    # a fade that keeps the singers apart in time lowers the same pair's clash
    assert mashup.transition_clash(sung, sung2, 4, fade="linear").vocal_on_vocal < both.vocal_on_vocal


def test_transition_clash_flags_a_melody_that_masks_the_vocal():
    sung = _with_vocals(inst_track("a", CMAJ), 0.05)
    loud = inst_track("loud", CMAJ, other_gain=8.0)
    rep = mashup.transition_clash(sung, loud, 4)
    assert rep.flagged and rep.vocal_masking >= 0.35 and rep.vocal_on_vocal == 0.0
    with pytest.raises(ValueError):
        mashup.transition_clash(sung, loud, 0)


def test_two_vocals_a_semitone_apart_flag_both_vocal_overlap_and_harmonic_clash():
    c = _with_vocals(inst_track("c", CMAJ), 0.2, 0)
    c_sharp = _with_vocals(inst_track("cs", CMAJ), 0.2, 1)
    same = _with_vocals(inst_track("c2", CMAJ), 0.2, 0)
    rep = mashup.transition_clash(c, c_sharp, 4)
    assert rep.flagged and rep.vocal_overlap_s > 6.0 and rep.windows
    assert rep.harmonic_out_over_in >= 0.5 and rep.harmonic_in_over_out >= 0.5
    assert len(rep.reasons) >= 2 and any("harmonic" in r for r in rep.reasons)
    assert len(rep.per_bar) == 4 and all(b.both_vocal_s > 1.5 and b.clash > 0.5 for b in rep.per_bar)
    # same key: the vocals still overlap, but the harmonic clash is much smaller
    ok = mashup.transition_clash(c, same, 4)
    assert ok.vocal_overlap_s > 6.0 and ok.harmonic_clash < rep.harmonic_clash - 0.2 and ok.harmonic_clash < 0.5


def test_clash_windows_are_timed_from_the_stem_activity():
    # outgoing sings only in its bars 4-7, incoming sings from its start: overlap bars 0-3 of incoming over out bars 4-7
    out_v = np.concatenate([np.zeros(4 * 2 * RATE), vocal_stem(MELODY[:4], amp=0.2)])
    stems = {"vocals": out_v, **inst_stems(shifted(CMAJ, 0)[:8], other_gain=0.15)}
    out = mashup.analyse("o", stems, RATE, BPM)
    inc = _with_vocals(inst_track("i", CMAJ), 0.2, 0)
    rep = mashup.transition_clash(out, inc, 4, out_start_bar=2)          # overlap bars: out 2..5, in 0..3
    assert rep.vocal_overlap_s == pytest.approx(4.0, abs=0.2)             # out sings from its bar 4 = overlap bar 2
    assert rep.windows[0].start_s == pytest.approx(4.0, abs=0.1) and rep.windows[0].end_s == pytest.approx(8.0, abs=0.1)
    assert rep.windows[0].out_time_s == pytest.approx(8.0, abs=0.1) and rep.windows[0].in_time_s == pytest.approx(4.0, abs=0.1)
    assert [b.both_vocal_s > 1.0 for b in rep.per_bar] == [False, False, True, True]
