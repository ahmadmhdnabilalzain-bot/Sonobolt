"""Scratch transitions behind ``DJAI_SCRATCH_JOINS``: the deterministic parts. The phrase lands on the beat grid, starts and
ends without a click and ends just before the switch's downbeat, the bed's duck is gone by then, nothing clips, and with the
flag off no scratch code runs (the flag-off sound itself is pinned by ``test_lean_golden``). Synthetic sources: these say the
plumbing does what it says, not that it sounds like a DJ."""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import scratch as S
from djai.lean import scratch_join as SJ
from djai.lean import stretch
from djai.lean.mix import plan, render
from djai.lean.mix.render import SCRATCH_FLAG
from djai.lean.mix.tempo import BarMap
from test_lean_golden import EXIT_BLEND, RATE, _song

SR = S.SR


def word(seconds=0.4, seed=1):
    """A strong attack and a decaying noisy body: a stand-in for a chosen word onset."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    y = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.1 * SR)) * 0.5
    return S.Choice(S.Sample(np.stack((y, y), axis=1), 0, "word", 10.0, "test word"), "test word", {})


@pytest.mark.parametrize("bpm,beats", [(90.0, 4), (95.0, 4), (128.0, 4), (140.0, 2)])
def test_phrase_fills_its_beats_and_is_shut_on_the_one(bpm, beats):
    for t in ("chirp", "baby", "stab"):
        parts = SJ.parts_for(t, beats, bpm)
        c = S.curves(parts, bpm)
        y = SJ.phrase_audio(parts, word().sample, bpm)
        assert abs(len(y) - beats * 60.0 / bpm * SR) <= 1           # exactly the beats: the last frame is before the one
        assert c.gain[-1] == 0.0                                     # the fader is shut on the one
        assert np.abs(y).max() <= 1.0 + 1e-9 and np.isfinite(y).all()  # saturation keeps the phrase under full scale


@pytest.mark.parametrize("bpm", [90.0, 128.0])
def test_phrase_starts_without_a_click(bpm):
    """The first frame is silence and the fader's 2 ms ramp keeps the first quarter millisecond far under the phrase's peak."""
    for t in SJ.SLOW_WORD + SJ.HIT:
        y = SJ.phrase_audio(SJ.parts_for(t, 4, bpm), word().sample, bpm)
        assert np.abs(y[0]).max() == 0.0
        assert np.abs(y[:int(0.00025 * SR)]).max() < 0.2 * np.abs(y).max()


def test_fast_tempo_runs_the_body_in_half_time():
    slow, fast = SJ.parts_for("chirp", 4, 95.0), SJ.parts_for("chirp", 4, 128.0)
    assert slow[0].scale == 1.0 and fast[0].scale == 2.0
    assert fast[0].repeats * S.TECHNIQUES["chirp"].steps * 2 == 12      # 3 beats of 16ths before the release
    assert SJ.parts_for("transformer", 4, 128.0)[0].scale == 1.0         # a cycle that can't halve stays as it is


def test_technique_follows_tempo_and_never_repeats():
    assert SJ.technique("word", 95.0, None, 4) == "chirp"
    assert SJ.technique("word", 95.0, "chirp", 4) == "transformer"
    assert SJ.technique("word", 128.0, "chirp", 4) == "baby"
    assert SJ.technique("hit", 128.0, None, 4) == "stab"


def test_technique_override_for_demos(monkeypatch):
    monkeypatch.setenv(SJ.STYLE_FLAG, "flare_1")
    assert SJ.technique("word", 95.0, None, 4) == "flare_1"


def _state(tmp_path, bed, one, bar, sung=False):
    """A finished render reduced to what ``place`` reads: the buffer, the grid, one handover and the outgoing vocal."""
    np.save(tmp_path / "v.npy", (0.3 * np.ones(len(bed)) if sung else np.r_[np.ones(100), np.zeros(len(bed) - 100)]).astype(np.float32))
    bounds = np.arange(0, len(bed) + bar, bar)
    grid = BarMap(np.full(len(bounds), bar), np.full(len(bounds), 4), np.ones(len(bounds)), [], [], bounds)
    return SimpleNamespace(out=bed.copy(), rate=SR, grid=grid, out_dir=tmp_path, events=[],
                           handovers=[{"from": "a", "to": "b", "handover_s": one / SR}],
                           spans=[{"offset_frames": 0, "vocal": "v.npy"}])


def _row(t="chirp", beats=4):
    return {"join": 0, "use": True, "from": "a", "to": "b", "technique": t, "beats": beats, "sample_from": "incoming",
            "because": "test", "choice": word()}


@pytest.mark.parametrize("sung", [False, True])
def test_scratch_ends_on_the_one_and_leaves_it_untouched(tmp_path, sung):
    bpm = 95.0
    bar = int(round(240.0 / bpm * SR))
    rng = np.random.default_rng(3)
    bed = (0.1 * rng.standard_normal((8 * bar, 2))).astype(np.float32)     # peaks near -6 dBFS, as a trimmed song
    one = 6 * bar
    st = _state(tmp_path, bed, one, bar, sung)
    levels = []
    rows = SJ.place(st, [_row()], levels)
    added = st.out.astype(np.float64) - bed
    assert np.array_equal(st.out[one:], bed[one:])                       # the downbeat and after: exactly the bed
    a = one - bar
    assert not added[:a].any()                                            # nothing before the phrase
    assert np.abs(added[one - 2000:one]).max() > 1e-3                     # ... and it plays right up to the one
    assert rows[0]["start_s"] == pytest.approx(a / SR, abs=1e-4) and rows[0]["end_s"] == pytest.approx(one / SR, abs=1e-4)
    assert rows[0]["outgoing_singing"] is sung and rows[0]["duck_db"] == (SJ.DUCK_SINGING_DB if sung else SJ.DUCK_DB)
    assert np.abs(st.out).max() < 1.0                                     # no clipping before the master limiter
    assert levels[0]["effect"]["type"] == "scratch" and st.events[0]["event"] == "echo_out_and_riser"


def test_scratch_over_needs_only_a_bed():
    """The seam a generated bridge uses: no deck, handover or vocal, just the buffer, its rate and the event list."""
    bpm, bar = 100.0, int(round(240.0 / 100.0 * SR))
    bed = (0.1 * np.random.default_rng(4).standard_normal((4 * bar, 2))).astype(np.float32)
    st, levels = SimpleNamespace(out=bed.copy(), rate=SR, events=[]), []
    row = SJ.scratch_over(st, 3 * bar, bar, bpm, "transformer", word(), levels, ("bridge", "next"))
    assert np.array_equal(st.out[3 * bar:], bed[3 * bar:]) and not (st.out[:2 * bar] - bed[:2 * bar]).any()
    assert row["end_s"] == pytest.approx(3 * bar / SR, abs=1e-4) and row["technique"] == "transformer"
    assert levels[0]["effect"]["from"] == "bridge" and st.events[0]["riser"] == "scratch:transformer"


def test_duck_eases_in_and_is_gone_by_the_one():
    out = np.ones((SR, 2), np.float32) * 0.0
    t = np.arange(SR) / SR
    out[:] = (0.5 * np.sin(2 * np.pi * 1000 * t))[:, None]
    before = out.copy()
    a, one = SR // 4, 3 * SR // 4
    SJ.duck(out, a, one, 6.0, SR)
    mid = slice(a + SR // 10, one - SR // 10)
    ratio = np.sqrt(np.mean(out[mid] ** 2) / np.mean(before[mid] ** 2))
    assert ratio == pytest.approx(10 ** (-6 / 20), abs=0.03)             # 1 kHz sits in the ducked band
    assert np.array_equal(out[one:], before[one:]) and np.array_equal(out[:a], before[:a])
    assert abs(out[one - 1, 0] - before[one - 1, 0]) < 0.01              # eased back: no step on the one


def _decks():
    return [_song("alpha", 95.0, 24, 1, 110.0, exit_bar=20, hold=12, camelot="8A"),
            _song("bravo", 96.0, 16, 2, 146.83, camelot="10A")]


def _render(out, flag, monkeypatch):
    monkeypatch.delenv("DJAI_SOUND_LIB", raising=False)
    monkeypatch.setattr(stretch, "rubberband", lambda pcm, tempo, rate, pitch=1.0: stretch.varispeed(pcm, tempo, rate))
    if flag:
        monkeypatch.setenv(SCRATCH_FLAG, "1")
        monkeypatch.setattr(SJ, "song_choice", lambda track_dir: word())
    else:
        monkeypatch.delenv(SCRATCH_FLAG, raising=False)
    decks = _decks()
    for d in decks:
        d.info["track_dir"] = d.name
    return render(decks, plan(decks, overlap=8, rate=RATE, techniques=[EXIT_BLEND]), out, rate=RATE)


def test_flag_off_never_runs_scratch_code(tmp_path, monkeypatch):
    def never(*_a, **_k):
        raise AssertionError("scratch code ran with the flag off")
    for name in ("plan", "without_risers", "place", "scratch_over"):
        monkeypatch.setattr(SJ, name, never)
    rep = _render(tmp_path, False, monkeypatch)
    assert not [f for f in rep["transition_fx"] if f["type"] == "scratch"]


def test_flag_on_puts_one_scratch_on_the_join(tmp_path, monkeypatch):
    rep = _render(tmp_path, True, monkeypatch)
    fx = [f for f in rep["transition_fx"] if f["type"] == "scratch"]
    assert len(fx) == 1 and fx[0]["from"] == "alpha"
    ev = [e for e in rep["events"] if e.get("event") == "echo_out_and_riser"]
    assert [e["riser"] for e in ev] == ["scratch:chirp"]                 # it took the riser's place: one effect per join
    ho = rep["handovers"][0]["handover_s"]
    assert ev[0]["output_s"] + ev[0]["bar_s"] == pytest.approx(ho, abs=1e-4)
    assert rep["master"]["wav_true_peak_dbtp"] <= rep["master"]["ceiling_dbtp"] + 0.05


def test_plan_keeps_off_a_falling_join_and_the_next_one(monkeypatch):
    monkeypatch.setattr(SJ, "song_choice", lambda track_dir: word())
    decks = [_song(n, 95.0, 16, i, 110.0) for i, n in enumerate("abcd")]
    for d, lufs in zip(decks, (-10.0, -10.0, -10.0, -16.0)):
        d.info.update(track_dir=d.name, lufs_after_trim=lufs)
    shapes = [EXIT_BLEND] * 3
    st = SimpleNamespace(decks=decks, rate=SR, bridges=[None] * 3, cuts=[False] * 3,
                         grid=SimpleNamespace(bounds=np.arange(0, 200) * 10 ** 7),
                         p={"shapes": shapes, "starts": [0, 30, 60, 90]})
    rows = SJ.plan(st)
    assert rows[0]["use"] and not rows[1]["use"] and not rows[2]["use"]
    assert "join before" in rows[1]["because"] and "energy falls" in rows[2]["because"]
    after = SJ.without_risers(st.p, rows)["shapes"]
    assert [s.effect for s in after] == [False, True, True] and shapes[0].effect is True     # the caller's plan is untouched
