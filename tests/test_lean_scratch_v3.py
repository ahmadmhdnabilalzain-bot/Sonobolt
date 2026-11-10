"""Scratch v3 (the owner's 15 lessons): dive hits, the phrase composer, the L15 stutter intro, the echo-out at B's tempo, the
level rule. Synthetic songs only (the real-song demos live outside Git)."""
import numpy as np
import pytest

from djai.lean import scratch_demo as D
from djai.lean import scratch_phrase as P
from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S

SR = S.SR
BPM = 98.0
T16 = 60.0 / BPM / 4


def test_dive_starts_at_full_speed_and_slows():
    p = S.Pattern("d", 8, (S.Move(2, 1.0, 30.0, "dive", lead_ms=20), S.Move(3, 5, S.CUE)),
                  (S.Fader(2, "open"), S.Fader(2.6, "closed")), None, "closed")
    r = S.render(p, BPM, S.synth_ahh())
    v = np.gradient(r.position_deg) * SR
    g = int(round(2 * T16 * SR))
    assert abs(r.position_deg[g]) < 0.05                               # crosses the sticker on the grid line
    assert abs(np.argmax(v) - g) < int(0.002 * SR)                     # fastest on the onset (L12/L14: starts high)
    seg = v[g:g + int(0.8 * T16 * SR)]
    assert np.all(np.diff(seg[int(0.004 * SR):]) <= 1e-6)              # then only slower
    assert seg[int(0.05 * SR)] < 0.6 * seg[0]
    assert r.gate[g - int(0.01 * SR)] == 0.0                           # the lead is silent


def _drums(bars):
    d = np.zeros(bars * 16)
    d[::4] = 1.0
    return d


def test_phrase_blocks_switch_technique_every_one_or_two_bars():
    for seed in range(6):
        ph = P.compose(5, BPM, drums=_drums(5), seed=seed, build_bars=1)
        body = [b for b in ph.blocks if b[2] != "build"]
        assert all(n in (1, 2) for _, n, _ in body)
        assert all(a[2] != b[2] for a, b in zip(body, body[1:]))
        assert ph.blocks[-1] == (4, 1, "build")
        S.validate(ph.pattern, BPM)


def test_phrase_answers_the_drums_and_builds():
    on, total, build, body = 0, 0, 0, 0
    for seed in range(20):
        ph = P.compose(3, BPM, drums=_drums(3), seed=seed, build_bars=1, wiggle_p=0, jump_p=0)
        for u in ph.units:
            if u["step"] < 32:
                total += 1
                on += u["step"] % 4 == 0
                body += 1
            else:
                build += 1
    assert on / total < 0.12                         # a beat is a quarter of the 16ths; the drums' hits are avoided
    assert build / 20 > 2.5 * (body / 20 / 2)        # the build bar is far denser than a body bar


def test_phrase_leaves_the_vocal_alone():
    vocal = np.zeros(48)
    vocal[:32] = 1.0
    n = [sum(u["step"] < 32 for u in P.compose(3, BPM, vocal=vocal, seed=s, build_bars=1).units) for s in range(10)]
    assert np.mean(n) < 1.0


def test_phrase_strokes_are_irregular_and_on_the_grid():
    ph = P.compose(4, BPM, drums=_drums(4), seed=2, variation=0.25)
    spans = [m.to - m.at for m in ph.pattern.moves if m.to is not S.CUE and m.shape in ("min-jerk", "dive") and m.lead_ms]
    assert np.std(spans) / np.mean(spans) > 0.08
    r = S.render(ph.pattern, BPM, S.synth_ahh())
    ons = np.array(r.onsets)
    assert all(np.min(np.abs(ons - u["step"] * T16)) < 1e-6 for u in ph.units)    # every unit sounds on its grid line
    with pytest.raises(ValueError):
        P.compose(2, BPM, variation=0.9)


@pytest.fixture(scope="module")
def songs():
    return dict(a=D.song("A", 98, 3), a_outro=D.song("A", 98, 3, outro_last=True), b=D.song("B", 98, 3, intro_bars=1),
                b125=D.song("B", 125, 3))


def test_stutter_intro_follows_l15(songs):
    tr = X.stutter_intro(songs["a"], 2, songs["b"], context_bars=1, b_bars=1)
    r = tr.report
    fa = tr.tb - 240 / 98
    assert [h["step"] for h in r["hits"]] == [12, 13, 14, 15]
    assert all(abs(h["t"] - (fa + h["step"] * T16)) < 1e-3 for h in r["hits"])
    assert len({h["ms"] for h in r["hits"]}) >= 3                     # varied lengths
    assert r["golden_ok"] and r["b_on_grid"]
    last = r["hits"][-1]
    assert tr.tb - (last["t"] + last["ms"] / 1000) >= 0.060 - 1e-4
    a = np.abs(tr.parts["a"]).max(axis=1)
    assert a[int(round((fa + 12 * T16) * SR)):].max() == 0.0          # A has cut: the hits fill the gap
    h = r["hits"][1]                                                  # inside its gate, a hit IS B's first sound
    i = int(round((fa + h["step"] * T16) * SR))
    j = int(round(songs["b"].downbeat * SR))
    assert np.allclose(tr.parts["scratch"][i + 300:i + 800], songs["b"].audio[j + 300:j + 800], atol=1e-9)
    assert D.new_clicks(tr.audio, D._music_parts(tr)) == []


def test_echo_out_runs_at_bs_tempo():
    seg = np.zeros((int(0.3 * SR), 2))
    seg[:200] = np.sin(2 * np.pi * 1000 * np.arange(200) / SR)[:, None]
    dry, wet = X.echo_out(seg, 125.0, SR * 3, reverb_send=0.0)
    beat = 60 / 125
    peaks = [np.abs(wet[int((k * beat - 0.01) * SR):int((k * beat + 0.03) * SR), 0]).max() for k in (1, 2, 3)]
    gaps = [np.abs(wet[int((k * beat + 0.08) * SR):int(((k + 1) * beat - 0.02) * SR), 0]).max() for k in (1, 2)]
    assert peaks[0] > 0 and max(gaps) < 0.05 * peaks[0]
    assert peaks[1] / peaks[0] == pytest.approx(0.45, rel=0.15)
    assert np.abs(dry[-50:]).max() < 1e-3                            # the fader is down by the end


def test_throw_fade3_echoes_at_the_incoming_tempo(songs):
    tr = X.throw_fade3(songs["a_outro"], 2, songs["b125"], S.synth_ahh(), context_bars=1, b_bars=1)
    r = tr.report
    assert r["echo_bpm"] == 125 and r["golden_ok"] and r["b_on_grid"]
    assert tr.parts["music_reverb"][int(round(tr.tb * SR)):].any()      # the echo-out runs into B
    assert D.new_clicks(tr.audio, D._music_parts(tr)) == []


@pytest.mark.parametrize("source", ["vowel", "b_hit"])
def test_level_rule_keeps_the_scratch_under_the_music(songs, source):
    src = S.synth_ahh() if source == "vowel" else S.from_slice(songs["b"].audio, 0.0, 0.47, "b hit")
    tr = X.phrase_in(songs["a"], 2, songs["b"], src, context_bars=1, b_bars=1)
    lv = tr.report["levels"]
    assert lv["band_1_4k_db"] <= X.BAND_VS_MUSIC_DB + 0.3
    assert lv["k_weighted_db"] <= X.K_CAP_DB + 0.3
    assert max(lv["band_1_4k_db"] - X.BAND_VS_MUSIC_DB, lv["k_weighted_db"] - X.K_CAP_DB) > -0.5   # one bound holds it
    assert tr.report["golden_ok"] and tr.report["b_on_grid"]
    assert D.new_clicks(tr.audio, D._music_parts(tr)) == []


def test_phrase_in_needs_matched_tempos(songs):
    with pytest.raises(ValueError, match="same tempo"):
        X.phrase_in(songs["a"], 2, songs["b125"], S.synth_ahh(), context_bars=1, b_bars=1)


def test_grid_fit_finds_tempo_and_downbeat():
    from djai.lean import scratch_demo_v3 as V
    s = D.song("A", 98, 12)
    g = V.fit_grid(s.audio)
    assert g["bpm"] == pytest.approx(98.0, rel=0.005)
    assert min(abs(g["downbeat"] % (240 / 98)), abs(g["downbeat"] % (240 / 98) - 240 / 98)) < 0.02
