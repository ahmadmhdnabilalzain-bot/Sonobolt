"""The transition chooser: refusals, ranking from join facts, the family cap, failures, revise rounds, and what each shape
does to the bars.

Synthetic: these establish the logic and the timing of the moves, nothing about how a join sounds.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean import chooser as C
from djai.lean.mix import Deck, plan, render
from djai.lean.mix.deck import EXIT_STEM_BARS, TEMPO_CUT, exit_stems_of

RATE = 44100


def facts(**kw) -> C.JoinFacts:
    base = dict(a="a", b="b", gap_pct=2.0, gap_bpm=2.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True,
                pickup_s=0.0, entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=True, a_has_kick=True, hold="vocal", stems_drop_db=20.0,
                a_bars=40, b_bars=40)
    return C.JoinFacts(**{**base, **kw})


def _names(f):
    shapes, refused = C.candidates(f)
    return {s.technique for s in shapes}, {r["technique"]: r["reason"] for r in refused}


def test_small_gap_offers_everything_but_a_big_gap():
    ok, no = _names(facts())
    assert ok == {"drop_swap", "quick_cut", "filter_fade", "short_blend", "long_blend"}
    assert "tempo can simply hold" in no["big_gap"]


@pytest.mark.parametrize("kw, technique, why", [
    (dict(gap_pct=9.0, gap_bpm=9.0), "long_blend", "let the beat go"),
    (dict(gap_pct=9.0, gap_bpm=9.0), "short_blend", "let the beat go"),
    (dict(same_meter=False), "long_blend", "different meters"),
    (dict(a_bars=6), "long_blend", "too short"),
    (dict(gap_pct=9.0, stems_drop_db=None), "big_gap", "no drum and bass stems"),
    (dict(gap_pct=9.0, stems_drop_db=4.0), "big_gap", "bleed"),
    (dict(gap_pct=9.0, b_has_line=False), "big_gap", "no line"),
    (dict(exit_line_clean=False), "quick_cut", "chop the word"),
    (dict(b_has_line=False), "quick_cut", "no line"),
    (dict(entry_db=-9.0), "quick_cut", "drop the floor"),
    (dict(hook_at_entry=False), "drop_swap", "no reliable hook"),
    (dict(entry_peak_db=-5.0), "drop_swap", "under its next peak"),
    (dict(a_has_kick=False), "drop_swap", "no kick"),
    (dict(exit_line_clean=False), "drop_swap", "still singing"),
])
def test_refusals_say_why(kw, technique, why):
    ok, no = _names(facts(**kw))
    assert technique not in ok and why in no[technique]


def test_big_gap_is_the_join_over_8_percent():
    f = facts(gap_pct=17.0, gap_bpm=20.0)
    ok, _ = _names(f)
    assert "big_gap" in ok and not ok & {"long_blend", "short_blend"}
    shape = C.big_gap(f)
    assert shape.overlap == 0 and shape.intro_bars == 0 and shape.effect is False and shape.echo is True
    want = C.targets()
    with_bonus = C.score(shape, f, want, {}, 0, None)
    plain = C.score(C.quick_cut(f), f, want, {}, 0, None)
    assert with_bonus["parts"]["big_gap_over_8pct"] == C.BIG_GAP_BONUS and plain["parts"]["big_gap_over_8pct"] == 0.0


def test_big_gap_with_nothing_to_hold_stays_a_short_breath():
    assert C.big_gap(facts(gap_pct=9.0, hold="vocal")).stems_out_bars == (4, 2)
    s = C.big_gap(facts(gap_pct=9.0, hold=None))
    assert s.stems_out_bars == (3, 1) and s.low_out_bars == 1


def test_key_never_blocks_alone():
    ok, _ = _names(facts(clash=95.0))
    assert {"long_blend", "short_blend"} <= ok
    assert C.long_blend(facts(clash=95.0)).bed_harmony_out and not C.long_blend(facts(clash=20.0)).bed_harmony_out


def test_cuts_of_every_kind_count_together_while_a_blend_can_play():
    rows = [{"technique": "quick_cut", "family": "quick_cut", "no_overlap": True, "score": 9.0},
            {"technique": "long_blend", "family": "long_blend", "no_overlap": False, "score": 5.0}]
    assert C.pick(rows, {}, no_overlap_left=1)[0]["technique"] == "quick_cut"
    best, capped = C.pick(rows, {}, no_overlap_left=0)
    assert best["technique"] == "long_blend" and capped[0]["technique"] == "quick_cut"
    assert C.pick(rows[:1], {}, no_overlap_left=0)[0]["technique"] == "quick_cut"    # nothing else can play it


def test_targets_come_from_long_play():
    t = C.targets()
    assert t["long_blend"] > t["short_blend"] > t["quick_cut"] > 0


def test_score_prefers_the_family_under_its_target_and_a_change_of_shape():
    f = facts()
    want = {"long_blend": 0.55, "quick_cut": 0.14}
    used = {"long_blend": 3}
    a = C.score(C.long_blend(f), f, want, used, 3, "long_blend")
    b = C.score(C.quick_cut(f), f, want, used, 3, "long_blend")
    assert b["score"] > a["score"] and a["parts"]["same_as_last_join"] == -C.REPEAT_PENALTY


def test_family_cap_holds_over_a_set():
    """The best-rated family wins until the cap, then the next one takes over: never over 60 % of joins."""
    n = 10
    cap = int(np.floor(C.FAMILY_CAP * n))
    used: dict[str, int] = {}
    for _ in range(n):
        rows = [{"technique": "long_blend", "family": "long_blend", "score": 9.0},
                {"technique": "quick_cut", "family": "quick_cut", "score": 5.0},
                {"technique": "filter_fade", "family": "filter_fade", "score": 4.0}]
        best, _capped = C.pick(rows, {fam: cap - used.get(fam, 0) for fam in ("long_blend", "quick_cut", "filter_fade")})
        used[best["family"]] = used.get(best["family"], 0) + 1
    assert used["long_blend"] == cap and used["quick_cut"] == n - cap and max(used.values()) / n <= C.FAMILY_CAP


def _song(name, bpm, nbars, *, exit_bar=None, seed=1, pickup=0) -> Deck:
    """A kick and bass, a chord, and a line sung on every bar from bar 8."""
    bar = int(round(RATE * 240 / bpm))
    beat, n = bar // 4, bar * nbars
    t = np.arange(n) / RATE
    rng = np.random.default_rng(seed)
    other = np.sin(2 * np.pi * 440 * t) * 0.08
    bass = np.sin(2 * np.pi * 55 * t) * 0.2
    kick = np.zeros(n)
    k = 0.5 * np.sin(2 * np.pi * 60 * np.arange(beat // 2) / RATE) * np.exp(-np.arange(beat // 2) / (0.04 * RATE))
    for i in range(0, n - beat, beat):
        kick[i:i + len(k)] += k
    voc = np.zeros(n)
    for b in range(8, nbars):
        a0 = b * bar
        voc[a0 + beat // 4:a0 + 3 * beat] = 0.1 * rng.standard_normal(3 * beat - beat // 4) * 0.5
    st = lambda x: np.stack((x, x), axis=1).astype(np.float32)   # noqa: E731
    mix = st(other + bass + kick + voc)
    d = Deck(name=name, mix=mix, vocals=st(voc), bar_frames=[i * bar for i in range(nbars + 1)], bpm=bpm, beats_per_bar=4,
             exit_bar=exit_bar, info={"choruses": [], "pickup_frames": pickup})
    if exit_bar is not None:
        a0, a1 = (exit_bar - EXIT_STEM_BARS) * bar, min(exit_bar + 1, nbars) * bar
        d.exit_stems = {"start": a0, "drums": st(kick)[a0:a1], "bass": st(bass)[a0:a1]}
    return d


def _low_db(x: np.ndarray) -> float:
    lo = sosfiltfilt(butter(4, 150, "low", fs=RATE, output="sos"), x.astype(np.float64))
    return 10 * np.log10(np.mean(lo ** 2) + 1e-12)


def _render(tmp_path, a, b, shape):
    decks = [a, b]
    p = plan(decks, overlap=8, allow_cuts=True, rate=RATE, techniques=[shape])
    rep = render(decks, p, tmp_path, rate=RATE)
    tracks = np.load(tmp_path / "deck_tracks.npy", mmap_mode="r")
    return p, rep, tracks


def test_flat_join_leaves_the_outgoing_song_alone(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 32)
    shape = C.long_blend(facts())
    p = plan([a, b], overlap=8, allow_cuts=True, rate=RATE, techniques=[shape])
    assert np.all(p["ratio"][0] == 1.0)                     # no ride on A, its bars are copied
    assert p["keep_pitch"] is True and p["join_overlap"] == [8]
    assert p["ramps"][1]["in"] == 0                         # B native from its line
    assert np.all(p["ratio"][1][8:] == 1.0)


def test_over_3_percent_only_the_incoming_song_eases_back(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 125.0, 40)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=RATE, techniques=[C.long_blend(facts(gap_pct=4.0))])
    assert np.all(p["ratio"][0] == 1.0)
    r = p["ratio"][1]
    assert np.all(np.isnan(r[:8])) and 0 < p["ramps"][1]["in"] <= 8 and np.all(r[8 + p["ramps"][1]["in"]:] == 1.0)
    assert abs(p["tempo"][28] - 120.0) < 0.01               # the overlap sits at A's tempo


def test_each_join_has_its_own_overlap():
    a, b, c = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 40, exit_bar=32), _song("c", 120.0, 32)
    sh = [C.short_blend(facts()), C.quick_cut(facts())]
    p = plan([a, b, c], overlap=8, allow_cuts=True, rate=RATE, techniques=sh)
    assert p["join_overlap"] == [4, 0] and p["cuts"] == [False, True]
    assert p["spans"][1][0] == 4                            # the last 4 intro bars
    assert p["spans"][2][0] == 8                            # no intro: on its line
    assert p["starts"][1] == 32 - 4 and p["starts"][2] == p["starts"][1] + (32 - 4)


def test_blend_exit_shape_bass_timing(tmp_path):
    """A's low end is gone 2 bars before it leaves, its voice is up to its last beat, B's bass arrives on the one."""
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 32, seed=2)
    p, rep, tracks = _render(tmp_path, a, b, C.long_blend(facts()))
    bar = a.bar_frames[1]
    h = 32 * bar
    ta, tb = np.array(tracks[0]), np.array(tracks[1])
    full = _low_db(ta[20 * bar:24 * bar])
    assert _low_db(ta[h - 2 * bar:h]) < full - 25.0         # exit bass
    assert _low_db(tb[h - 2 * bar:h]) < _low_db(tb[h:h + 2 * bar]) - 15.0   # B's bass waits
    assert _low_db(tb[h + bar // 8:h + bar]) > _low_db(ta[h - bar:h]) + 20.0
    # no doubled bass: never both within 12 dB of their own level
    both = [_low_db(ta[h - k * bar:h - (k - 1) * bar]) > full - 12.0 and _low_db(tb[h - k * bar:h - (k - 1) * bar]) > full - 12.0
            for k in range(1, 9)]
    assert sum(both) == 0
    va = np.load(tmp_path / rep["deck_signals"]["index"].replace("deck_spans.json", "vocal_tracks.npy"))[0]
    v_bar = 10 * np.log10(np.mean(va[h - 2 * bar:h - bar] ** 2) + 1e-12)
    assert v_bar > 10 * np.log10(np.mean(va[20 * bar:24 * bar] ** 2) + 1e-12) - 1.0     # voice still up


def test_quick_cut_lands_on_the_line_with_nothing_overlapping(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 128.0, 32, seed=2)
    shape = C.quick_cut(facts(gap_pct=6.0))
    p, rep, tracks = _render(tmp_path, a, b, shape)
    bar = a.bar_frames[1]
    h = 32 * bar
    ta = np.array(tracks[0])
    assert p["spans"][1][0] == 8 and p["join_overlap"] == [0]
    assert _low_db(ta[h - bar + bar // 8:h]) < _low_db(ta[h - 5 * bar:h - bar]) - 25.0    # kick out for the last bar
    assert np.abs(ta[h:]).max() == 0.0
    assert rep["tempo_cuts"][0]["technique"] == "quick_cut" and rep["tempo_cuts"][0]["riser"] is None
    assert "too far apart" not in rep["tempo_cuts"][0]["note"]


def test_landing_on_the_line_drops_the_unplayed_cue_fill_from_the_report(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 32, seed=2)
    b.info["djedit"] = {"joins": [{"kind": "intro->chorus_copy", "fill": {"kind": "snare_roll"}}, {"kind": "chorus_copy->body", "fill": {"kind": "x"}}]}
    _render(tmp_path, a, b, C.quick_cut(facts()))
    assert b.info["djedit"]["joins"][0]["fill"] is None and b.info["djedit"]["joins"][1]["fill"] == {"kind": "x"}


def test_pickup_is_carried_into_a_landing_on_the_line(tmp_path):
    a, b = _song("a", 120.0, 40, exit_bar=32), _song("b", 120.0, 32, seed=2, pickup=4000)
    bar = b.bar_frames[1]
    b.vocals[8 * bar - 4000:8 * bar] = 0.05
    b.mix[8 * bar - 4000:8 * bar] += 0.05
    p, rep, _ = _render(tmp_path, a, b, C.quick_cut(facts()))
    assert rep["tempo_cuts"][0]["handover_s"] == pytest.approx(32 * a.bar_frames[1] / RATE, abs=0.05)
    mix = np.load(tmp_path / "deck_tracks.npy", mmap_mode="r")
    assert np.abs(np.array(mix[0])[32 * a.bar_frames[1] - 300:32 * a.bar_frames[1]]).max() < 0.2       # A out of its way


def test_big_gap_pulls_drums_and_bass(tmp_path):
    a, b = _song("a", 108.0, 40, exit_bar=32), _song("b", 128.0, 32, seed=2)
    shape = C.big_gap(facts(gap_pct=17.0, gap_bpm=20.0))
    p, rep, tracks = _render(tmp_path, a, b, shape)
    bar = a.bar_frames[1]
    h = 32 * bar
    ta = np.array(tracks[0])
    assert p["ratio"][0][-1] == 1.0                         # no tempo ride
    assert not rep["bridges"]                               # no generated kit
    full = _low_db(ta[20 * bar:24 * bar])
    assert _low_db(ta[h - 2 * bar:h]) < full - 30.0


def _voice_only(d: Deck, until: int | None = None) -> Deck:
    """Nothing but one held note sung to ``until``, so what is left in the mix is the voice and its echo."""
    x = 0.2 * np.sin(2 * np.pi * 440 * np.arange(len(d.mix)) / RATE)
    x[until or len(x):] = 0.0
    d.vocals = np.stack((x, x), axis=1).astype(np.float32)
    d.mix = d.vocals.copy()
    d.exit_stems = {**d.exit_stems, "drums": np.zeros_like(d.exit_stems["drums"]), "bass": np.zeros_like(d.exit_stems["bass"])}
    return d


def _silent_with_pickup(name, bpm, pickup) -> Deck:
    b = _song(name, bpm, 32, seed=2, pickup=pickup)
    b.mix, b.vocals = np.zeros_like(b.mix), np.zeros_like(b.vocals)
    return b


def _big_gap_output(tmp_path, a, b):
    import soundfile as sf
    _, rep, _ = _render(tmp_path, a, b, C.big_gap(facts(gap_pct=17.0, gap_bpm=20.0)))
    mix, _ = sf.read(tmp_path / "mix.wav", dtype="float32", always_2d=True)
    return mix, int(round(rep["tempo_cuts"][0]["handover_s"] * RATE))


def test_big_gap_voice_and_echo_are_gone_on_the_one(tmp_path):
    """DJAI-058: no effect past the one. The incoming deck is silent here, so anything after it would be A's."""
    a, b = _voice_only(_song("a", 108.0, 40, exit_bar=32)), _silent_with_pickup("b", 128.0, 0)
    mix, h = _big_gap_output(tmp_path, a, b)
    beat = a.bar_frames[1] // 4
    assert np.sqrt(np.mean(mix[h - beat:h] ** 2)) > 1e-3                 # the voice and its echo do play up to the one
    assert np.abs(mix[h:h + 2 * beat]).max(initial=0.0) < 1e-4           # (the file ends where the sound does)


@pytest.mark.parametrize("bpm_a, bpm_b", [(108.0, 128.0), (128.0, 108.0)], ids=["up", "down"])
def test_big_gap_held_voice_clears_before_the_next_songs_pickup(tmp_path, bpm_a, bpm_b):
    """DJAI-004, never two lead vocals: the pickup comes in at its own speed, whichever song is the faster."""
    pickup = 6000
    a, b = _voice_only(_song("a", bpm_a, 40, exit_bar=32)), _silent_with_pickup("b", bpm_b, pickup)
    mix, h = _big_gap_output(tmp_path, a, b)
    assert np.sqrt(np.mean(mix[h - pickup - 3000:h - pickup] ** 2)) > 1e-3
    assert np.abs(mix[h - pickup:h]).max(initial=0.0) < 1e-4


def test_big_gap_echo_stops_for_a_pickup_even_when_a_stopped_singing_first(tmp_path):
    pickup = 6000
    a = _song("a", 120.0, 40, exit_bar=32)
    a = _voice_only(a, until=32 * a.bar_frames[1] - pickup - 2000)       # the words end before the pickup, their echo would not
    mix, h = _big_gap_output(tmp_path, a, _silent_with_pickup("b", 120.0, pickup))
    assert np.abs(mix[h - pickup:h]).max(initial=0.0) < 1e-4


def test_a_blend_the_plan_cannot_play_falls_back_to_the_tempo_cut():
    a, b = _song("a", 100.0, 40, exit_bar=32), _song("b", 128.0, 32)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=RATE, techniques=[C.long_blend(facts())])
    assert p["shapes"][0] is TEMPO_CUT and p["join_overlap"] == [0]


def test_pitch_quality_passes_a_clean_copy_and_fails_a_smeared_one():
    rng = np.random.default_rng(3)
    x = np.zeros((RATE * 4, 2), np.float32)
    for k in range(0, len(x) - 4000, RATE // 2):
        x[k:k + 400] = rng.standard_normal((400, 2)) * 0.5
    assert C.pitch_quality(x, x, RATE)["ok"]
    smeared = sosfiltfilt(butter(2, 300, "low", fs=RATE, output="sos"), x, axis=0).astype(np.float32) * 0.2
    assert not C.pitch_quality(x, smeared, RATE)["ok"]


def test_pitched_keeps_every_bar_line(monkeypatch):
    from djai.lean import stretch
    calls = []
    monkeypatch.setattr(stretch, "rubberband", lambda pcm, tempo, rate, pitch=1.0: (calls.append((tempo, pitch)), pcm)[1])
    a = _song("a", 120.0, 20, exit_bar=16)
    p = C.pitched(a, 1)
    assert len(p.mix) == len(a.mix) and p.bar_frames == a.bar_frames and p.info["pitch_semitones"] == 1
    assert calls and all(t == 1.0 and abs(q - 2 ** (1 / 12)) < 1e-9 for t, q in calls)
    assert replace(C.long_blend(facts()), semitones=1).semitones == 1


def test_exit_stems_read_the_last_block_of_the_edit():
    stems = {"drums": np.arange(2000, dtype=np.float32)[:, None].repeat(2, 1), "bass": np.zeros((2000, 2), np.float32)}
    bars = list(range(0, 2000, 100))
    got = exit_stems_of(1500, stems, out_start=300, src_start=100, bars=bars, exit_bar=12)
    assert got["start"] == 400 and got["drums"][0, 0] == 200.0
    assert exit_stems_of(1500, {"vocals": stems["bass"]}, 300, 100, bars, 12) is None


# --------------------------------------------------------------------------- the set: plan_transitions, measures stood in for
class FakeJoins:
    """``plan_transitions`` with its measuring stood in for: the logic of the set, nothing about sound."""

    def __init__(self, monkeypatch, n_songs=11, **fact_kw):
        self.decks = [Deck(name=f"s{i:02d}", mix=np.zeros((200, 2), np.float32), vocals=np.zeros((200, 2), np.float32), bar_frames=list(range(0, 201, 10)),
                           bpm=120.0, beats_per_bar=4, exit_bar=16, info={}) for i in range(n_songs)]
        self.fact_kw = fact_kw
        monkeypatch.setattr(C, "entry_exit_bpm", lambda d, bars, rate: (120.0, 120.0))
        monkeypatch.setattr(C, "join_facts", lambda a, b, bpms, rate: facts(a=a.name, b=b.name, **self.fact_kw))
        monkeypatch.setattr(C, "measure_clash", lambda a, b: None)


def test_choosing_renders_nothing():
    assert "render" not in vars(C) and "plan" not in vars(C)


def test_the_manifest_gives_each_join_its_reason_and_refusals(monkeypatch):
    fake = FakeJoins(monkeypatch, n_songs=3, a_has_kick=False, exit_line_clean=False)
    _, shapes, acct = C.plan_transitions(fake.decks)
    row = acct["joins"][0]
    refused = {r["technique"]: r["reason"] for r in row["refused"]}
    assert "still singing" in refused["quick_cut"] and "no kick" in refused["drop_swap"] and "tempo can simply hold" in refused["big_gap"]
    assert row["chosen"] == shapes[0].technique == "long_blend"
    assert row["reason"].startswith("long_blend scored") and "target_mix" in row["reason"] and "over short_blend" in row["reason"]
    assert {r["technique"] for r in row["ranked"]}.isdisjoint(refused)


def test_a_gap_over_8_percent_plays_the_big_gap(monkeypatch):
    fake = FakeJoins(monkeypatch, n_songs=3, gap_pct=17.0, gap_bpm=20.0)
    _, shapes, _ = C.plan_transitions(fake.decks)
    assert shapes[0].technique == "big_gap"


def test_a_ride_shortens_the_blend(monkeypatch):
    fake = FakeJoins(monkeypatch, n_songs=2, gap_pct=4.0, gap_bpm=5.0)
    _, shapes, acct = C.plan_transitions(fake.decks)
    assert shapes[0].technique == "short_blend" and "long_blend" in acct["joins"][0]["reason"]


def test_a_shift_the_clash_numbers_earn_is_played_and_needs_no_bed_cut(monkeypatch):
    fake = FakeJoins(monkeypatch, n_songs=2, clash=70.0, clash_shift=(1, 20.0))
    monkeypatch.setattr(C, "pitched", lambda d, s, rate=RATE: replace(d, info={**d.info, "pitch_semitones": s}))
    monkeypatch.setattr(C, "pitch_quality", lambda *a: {"ok": True})
    decks, shapes, acct = C.plan_transitions(fake.decks)
    assert shapes[0].technique == "long_blend" and shapes[0].semitones == 1 and not shapes[0].bed_harmony_out
    assert decks[1].info["pitch_semitones"] == 1 and acct["joins"][0]["pitch"]["clash_after"] == 20.0


def test_a_clash_never_moves_the_ranking(monkeypatch):
    plain = C.plan_transitions(FakeJoins(monkeypatch, n_songs=2).decks)[1]
    monkeypatch.setattr(C, "pitched", lambda d, s, rate=RATE: d)
    monkeypatch.setattr(C, "pitch_quality", lambda *a: {"ok": False})
    assert C.plan_transitions(FakeJoins(monkeypatch, n_songs=2, clash=95.0, clash_shift=(1, 90.0)).decks)[1][0].technique == plain[0].technique


def test_a_pitch_shift_needs_the_clash_numbers_and_the_stretch_checks(monkeypatch):
    calls = []
    monkeypatch.setattr(C, "pitched", lambda d, s, rate=RATE: calls.append(s) or d)
    monkeypatch.setattr(C, "pitch_quality", lambda *a: {"ok": False})
    fake = FakeJoins(monkeypatch, n_songs=2, clash=30.0, clash_shift=(1, 5.0))     # under the rub limit: no reason to stretch
    assert C.plan_transitions(fake.decks)[1][0].semitones == 0 and not calls
    fake = FakeJoins(monkeypatch, n_songs=2, clash=70.0, clash_shift=(1, 20.0))    # earned, but the shifted deck is damaged
    decks, shapes, acct = C.plan_transitions(fake.decks)
    assert calls == [1] and shapes[0].semitones == 0 and decks[1] is fake.decks[1] and "stretch checks" in acct["joins"][0]["pitch"]["refused"]


def test_the_cap_holds_over_a_set_even_for_the_favourite(monkeypatch):
    fake = FakeJoins(monkeypatch)
    monkeypatch.setattr(C, "targets", lambda group="club_long_play": {"long_blend": 9.0, "short_blend": 0.3, "quick_cut": 0.1, "drop_swap": 0.0, "filter_fade": 0.0, "big_gap": 0.0})
    _, shapes, acct = C.plan_transitions(fake.decks)
    fams = [s.family for s in shapes]
    assert len(fams) == 10 and fams.count("long_blend") == 6 == acct["family_counts"]["long_blend"]
    assert any("family cap ruled out long_blend" in r["reason"] for r in acct["joins"])


def test_a_set_comes_near_the_reference_mix(monkeypatch):
    fake = FakeJoins(monkeypatch)
    fams = [s.family for s in C.plan_transitions(fake.decks)[1]]
    assert len(set(fams)) >= 3 and max(fams.count(f) for f in set(fams)) <= 6 and all(a != b or a == "long_blend" for a, b in zip(fams, fams[1:]))


def test_every_refused_join_plays_the_old_cut(monkeypatch):
    fake = FakeJoins(monkeypatch, n_songs=3)
    monkeypatch.setattr(C, "candidates", lambda f: ([], [{"technique": "all", "reason": "nothing fits"}]))
    _, shapes, acct = C.plan_transitions(fake.decks)
    assert shapes == [TEMPO_CUT, TEMPO_CUT] and "refused" in acct["joins"][1]["reason"]


def test_pitch_failure_on_one_join_keeps_every_pick(monkeypatch, caplog):
    fake = FakeJoins(monkeypatch, n_songs=4, clash=60.0, clash_shift=(1, 20.0))

    def shift(d, s, rate=RATE):
        if d.name == "s01":
            raise RuntimeError("rubberband fell over")
        return replace(d, info={**d.info, "pitch_semitones": s})
    monkeypatch.setattr(C, "pitched", shift)
    monkeypatch.setattr(C, "pitch_quality", lambda *a: {"ok": True})
    decks, shapes, acct = C.plan_transitions(fake.decks)
    bad = acct["joins"][0]
    assert "rubberband fell over" in bad["pitch"]["failed"] and bad["chosen"] == shapes[0].technique == "long_blend"
    assert shapes[0].semitones == 0 and decks[1] is fake.decks[1] and "pitch shift failed on join 0" in caplog.text
    assert len(shapes) == 3 and all(r["chosen"] != TEMPO_CUT.technique for r in acct["joins"])
    assert shapes[1].semitones == 1 and decks[2].info["pitch_semitones"] == 1     # the next join's pick and shift stand


def test_a_join_that_blows_up_costs_only_itself(monkeypatch, caplog):
    fake = FakeJoins(monkeypatch, n_songs=4)
    real = C.join_facts

    def facts_or_crash(a, b, bpms, rate):
        if a.name == "s01":
            raise ValueError("bad grid")
        return real(a, b, bpms, rate)
    monkeypatch.setattr(C, "join_facts", facts_or_crash)
    _, shapes, acct = C.plan_transitions(fake.decks)
    assert shapes[1] is TEMPO_CUT and "bad grid" in acct["joins"][1]["failed"] and "join 1 failed" in caplog.text
    assert shapes[0] is not TEMPO_CUT and shapes[2] is not TEMPO_CUT


def test_same_songs_same_picks(monkeypatch):
    def run():
        fake = FakeJoins(monkeypatch)
        _, shapes, acct = C.plan_transitions(fake.decks)
        return shapes, [r["reason"] for r in acct["joins"]], acct["family_counts"]
    assert run() == run()


# --------------------------------------------------------------------------- revise rounds through ``cli._choose_joins``
class FakeSet:
    """``cli.render_songs`` up to ``plan``: real trims and picks, building and rendering stood in for."""

    def __init__(self, monkeypatch, tmp_path, shapes):
        from djai.lean import cli
        self.cli, self.calls, self.seen = cli, 0, []
        self.args = __import__("argparse").Namespace(songs=[Path("a.wav"), Path("b.wav")], work=tmp_path / "w", out=tmp_path / "o",
                                                     overlap=8, style="djedit", ceiling=-3.0)
        self.shapes = shapes
        monkeypatch.setattr(cli, "build_deck", lambda s, *a, **k: (_song(Path(s).stem, 120.0, 40, exit_bar=32), {}))
        monkeypatch.setattr(cli, "song_versions", lambda r: {})
        monkeypatch.setattr(cli, "plan", self.plan)
        monkeypatch.setattr(cli, "render", lambda decks, p, out: {"duration_s": 1.0, "master": {}, "vocal_overlap": {}})
        monkeypatch.setattr(C, "plan_transitions", self.choose)

    def choose(self, decks, **kw):
        self.calls += 1
        return decks, self.shapes, {"joins": []}

    def plan(self, decks, **kw):
        self.seen.append((decks, kw["techniques"]))
        return {}

    def round(self, overrides, cache):
        self.args.out = self.args.work.parent / f"round_{len(self.seen)}"     # as ``revise_render`` does
        return self.cli.render_songs(self.args, overrides, cache)


def test_a_revise_round_plays_its_own_decks_under_the_first_rounds_picks(monkeypatch, tmp_path):
    fake = FakeSet(monkeypatch, tmp_path, [C.quick_cut(facts())])
    cache: dict = {}
    fake.round({}, cache)
    fake.round({"a": {"trim_db": -2.0}}, cache)
    assert fake.calls == 1                                            # the picks are made once per order
    first, second = fake.seen[0][0][0], fake.seen[1][0][0]
    assert second is not first and second.info["trim_override_db"] == -2.0
    assert second.trim_db == pytest.approx(first.trim_db - 2.0)       # the override reaches the deck that plays
    assert fake.seen[1][1] == fake.seen[0][1]


def test_a_revise_round_plays_the_pitch_shift_again_on_its_own_deck(monkeypatch, tmp_path):
    fake = FakeSet(monkeypatch, tmp_path, [replace(C.long_blend(facts()), semitones=1)])
    monkeypatch.setattr(C, "pitched", lambda d, s, rate=RATE: replace(d, info={**d.info, "pitch_semitones": s}))
    cache: dict = {}
    fake.round({}, cache)
    fake.round({"b": {"trim_db": -1.0}}, cache)
    b = fake.seen[1][0][1]
    assert b.info["pitch_semitones"] == 1 and b.info["trim_override_db"] == -1.0


def test_a_revise_rounds_shorter_overlap_reaches_the_chosen_blends(monkeypatch, tmp_path):
    fake = FakeSet(monkeypatch, tmp_path, [C.long_blend(facts())])
    cache: dict = {}
    fake.round({}, cache)
    fake.round({"_mix": {"overlap": 6}}, cache)
    assert fake.seen[0][1][0].overlap == 8 and fake.seen[1][1][0].overlap == 6
