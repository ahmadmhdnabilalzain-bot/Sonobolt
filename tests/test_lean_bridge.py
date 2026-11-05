"""Generated bridges at tempo-gap joins (DJAI-091). Synthetic decks: these tests establish
timing, level and fallback behaviour, not that a bridge sounds good."""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean import bridge as B
from djai.lean.mix import SAMPLE_RATE as SR, Deck, plan, render
from djai.lean.setplan import client_notes


def _deck(name, bpm, nbars, exit_bar=None, other=True, beats=4):
    bar = int(round(SR * 60 * beats / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    n = frames[-1]
    pcm = np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(len(name) + int(bpm))
    for k in range(0, n - 400, bar // beats):
        pcm[k:k + 300] += (0.5 * rng.standard_normal((300, 2)) * np.exp(-np.arange(300) / 60)[:, None]).astype(np.float32)
    io = None
    if other:
        t = np.arange(8 * bar) / SR
        s = 0.2 * np.sin(2 * np.pi * (220 if bpm < 110 else 330) * t) * (1 + np.sign(np.sin(2 * np.pi * t * bpm / 60))) / 2
        io = np.stack((s, s), axis=1).astype(np.float32)
    return Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=frames, bpm=bpm,
                beats_per_bar=beats, exit_bar=exit_bar, intro_other=io, info={"choruses": []})


@pytest.fixture(autouse=True)
def _no_real_library(monkeypatch):
    monkeypatch.delenv("DJAI_SOUND_LIB", raising=False)     # synthesized kit: same result on CI
    monkeypatch.delenv(B.MC_ENV, raising=False)


@pytest.mark.parametrize("a,b", [(82, 128), (128, 70), (70, 128), (100, 128), (128, 100)])
def test_bridge_bars_are_exact_and_it_ends_silent_on_the_downbeat(a, b):
    x = B.build_bridge(_deck("a", a, 40, 30), _deck("b", b, 40), a, b, rate=SR)
    assert 4 <= len(x.bar_lens) <= 8
    assert len(x.pcm) == sum(x.bar_lens)
    assert len(x.tempo) == len(x.beats) == len(x.bar_lens)
    assert x.pcm[-1].tolist() == [0.0, 0.0]                 # DJAI-058: nothing rings over the one
    assert np.abs(x.pcm[0]).max() < 1e-3                    # no click at the start


@pytest.mark.parametrize("a,b", [(82, 128), (128, 70), (100, 128), (128, 100)])
def test_tempo_goes_from_the_outgoing_song_to_the_incoming_song(a, b):
    x = B.build_bridge(_deck("a", a, 40, 30), _deck("b", b, 40), a, b, rate=SR)
    assert x.tempo[0] == pytest.approx(a, rel=2e-3)
    assert x.tempo[-1] == pytest.approx(b, rel=2e-3)
    lo, hi = min(a, b), max(a, b)
    assert all(lo * 0.998 <= t <= hi * 1.002 for t in x.tempo)


def test_styles_follow_the_join_and_never_repeat_back_to_back():
    assert B.choose_style(128, 70) == "halftime"            # half-time pulse of 128 is close to 70
    assert B.choose_style(82, 128) == "drive"               # speeding up, no half/double relation
    assert B.choose_style(128, 96) == "perc"                # slowing down
    for a, b in [(128, 70), (82, 128), (128, 96)]:
        s = B.choose_style(a, b)
        assert B.choose_style(a, b, prev=s) != s


def test_the_three_styles_are_clearly_different():
    a, c = _deck("a", 100, 40, 30), _deck("c", 120, 40)
    built = {s: B.build_bridge(a, c, 100, 120, style=s, rate=SR) for s in B.STYLES}
    assert set(built) == {"drive", "halftime", "perc"}
    assert len({tuple(np.round(x.tempo, 1)) for x in built.values()}) == 3    # tempo shape differs
    first = {s: x.pcm[:x.bar_lens[0]].mean(axis=1) for s, x in built.items()}

    def low(y):
        spec = np.abs(np.fft.rfft(y)) ** 2
        f = np.fft.rfftfreq(len(y), 1 / SR)
        return spec[f < 120].sum() / spec.sum()
    assert low(first["perc"]) < 0.5 * low(first["drive"])      # hand drums, no four-on-the-floor kick
    assert B.STYLES["drive"]["head"]["kick"][0] != B.STYLES["halftime"]["fast"]["kick"][0]


def test_two_bridges_in_a_set_differ_and_a_set_is_deterministic():
    def setlist():
        return [_deck("a", 82, 40, 30), _deck("b", 128, 40, 30), _deck("c", 70, 40)]
    p1, p2 = plan(setlist(), overlap=8, allow_cuts=True, rate=SR, use_bridges=True), plan(setlist(), overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    x, y = p1["bridges"]
    assert x.style != y.style
    assert [b.style for b in p2["bridges"]] == [x.style, y.style]
    assert np.array_equal(p2["bridges"][0].pcm, x.pcm)


def test_level_stays_under_the_peak_limit_and_near_the_songs():
    x = B.build_bridge(_deck("a", 82, 40, 30), _deck("b", 128, 40), 82, 128, rate=SR)
    rng = np.random.default_rng(0)
    ref = (0.3 * rng.standard_normal((SR * 8, 2))).astype(np.float32)   # a loud bar's worth of music
    y, row = B.level_bridge(x.pcm, ref, ref, SR)
    assert np.abs(y).max() <= B.PEAK_LIN + 1e-6
    assert y[-1].tolist() == [0.0, 0.0]
    assert row["bridge_lufs"] is not None and row["target_lufs"] is not None
    assert len(y) == len(x.pcm)


def test_plan_gives_bridge_bars_their_own_global_bars():
    a, b = _deck("a", 82, 40, 30), _deck("b", 128, 40)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    x = p["bridges"][0]
    n = len(x.bar_lens)
    assert p["cuts"] == [True] and p["join_overlap"] == [0]
    assert p["joins"][0]["transition"] == "bridge" and p["joins"][0]["bridge"]["style"] == x.style
    assert p["starts"][1] == 30 + n and p["spans"][1][0] == 4   # still drops on native intro bar 4
    assert np.allclose(p["tempo"][:30], 82.0) and np.allclose(p["tempo"][30 + n:], 128.0)
    assert np.allclose(p["tempo"][30:30 + n], x.tempo)


def test_render_lands_the_incoming_song_exactly_on_its_bar_line(tmp_path):
    a, b = _deck("a", 100, 40, 30), _deck("b", 128, 40)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    rep = render([a, b], p, tmp_path, rate=SR)
    (row,) = rep["bridges"]
    assert rep["transitions"] == [{"from": "a", "to": "b", "transition": "bridge"}]
    assert rep["tempo_cuts"] == []
    g_in = p["starts"][1]
    n = row["bars"]
    bounds = rep["bar_bounds_s"]
    assert bounds[g_in] - bounds[g_in - n] == pytest.approx(sum(p["bridges"][0].bar_lens) / SR, abs=1e-4)
    assert row["handover_s"] == pytest.approx(bounds[g_in], abs=1e-4)
    tr = np.load(tmp_path / "deck_tracks.npy")
    drop = int(round(row["handover_s"] * SR))
    assert np.abs(tr[0, int(round(row["cut_s"] * SR)):]).max() == 0.0        # outgoing gone at the bridge
    assert np.abs(tr[1, :drop]).max() == 0.0                                 # incoming silent until the one
    assert np.abs(tr[1, drop:drop + 300]).max() > 0.05                       # its hit is on the bar line
    ev = next(e for e in rep["events"] if e["event"] == "enter" and e["deck"] == "b")
    assert ev["output_s"] == pytest.approx(row["handover_s"], abs=1e-4)
    mix, sr = sf.read(tmp_path / "mix.wav")
    bridge = mix[int(row["cut_s"] * sr) + 2000:drop - 2000]
    assert np.sqrt(np.mean(bridge ** 2)) > 1e-3                              # it really plays
    assert rep["master"]["mp3_true_peak_dbtp"] <= -3.0 + 0.05                # DJAI-068
    # every later bar is the song's own bar, untouched by the bridge
    assert np.allclose(np.diff(bounds[g_in:g_in + 10]), (b.bar_frames[1] - b.bar_frames[0]) / SR, atol=1e-4)
    json.dumps(rep["bridges"])                                               # report stays JSON


def test_deck_without_a_stem_falls_back_to_the_tempo_cut(tmp_path):
    a, b = _deck("a", 100, 40, 30), _deck("b", 128, 40, other=False)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    assert p["bridges"] == [None] and p["starts"][1] == 30
    assert p["joins"][0]["transition"] == "cut" and "harmonic" in p["joins"][0]["bridge_fallback"]
    rep = render([a, b], p, tmp_path, rate=SR)
    assert rep["transitions"] == [{"from": "a", "to": "b", "transition": "cut"}]
    assert rep["bridges"] == [] and len(rep["tempo_cuts"]) == 1
    assert "harmonic" in rep["tempo_cuts"][0]["bridge_fallback"]


def test_a_crash_while_building_falls_back_too(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no ffmpeg")
    monkeypatch.setattr(B, "build_bridge", boom)
    p = plan([_deck("a", 100, 40, 30), _deck("b", 128, 40)], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    assert p["bridges"] == [None] and "no ffmpeg" in p["joins"][0]["bridge_fallback"]


def test_blendable_join_gets_no_bridge():
    p = plan([_deck("a", 120, 60, 50), _deck("b", 124, 60)], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    assert p["cuts"] == [False] and p["bridges"] == [None] and p["joins"][0]["transition"] == "blend"


def test_client_notes_name_what_was_really_used():
    row = {"from": "a", "to": "b", "note": "too far apart in tempo: bridge", "note_cut": "too far apart in tempo: cut"}
    plan_ = {"tempo_cuts": [row]}
    assert client_notes(plan_) == ["too far apart in tempo: cut"]
    cut = {"transitions": [{"from": "a", "to": "b", "transition": "cut"}]}
    assert client_notes(plan_, cut) == ["too far apart in tempo: cut"]
    br = {"transitions": [{"from": "a", "to": "b", "transition": "bridge"}]}
    assert client_notes(plan_, br) == ["too far apart in tempo: bridge"]


def _shout_dir(tmp_path, licence):
    t = np.arange(SR // 2) / SR
    sf.write(tmp_path / "hey.wav", 0.5 * np.sin(2 * np.pi * 300 * t), SR)
    (tmp_path / "SOURCE.json").write_text(json.dumps({"id": "x", "license": licence}))
    return tmp_path


def test_mc_slot_is_off_without_a_licensed_source(tmp_path):
    x = B.build_bridge(_deck("a", 82, 40, 30), _deck("b", 128, 40), 82, 128, rate=SR)
    assert x.info["mc"]["status"] == "off" and B.MC_ENV in x.info["mc"]["reason"]
    assert B.load_shouts(tmp_path)[0] == []                    # no SOURCE.json: refused
    for bad in ("CC-BY-NC-4.0", "CC-BY-SA-4.0", "CC-BY-ND-4.0", "unknown"):
        shouts, why = B.load_shouts(_shout_dir(tmp_path, bad))
        assert shouts == [] and bad in why


def test_mc_slot_plays_a_cc0_shout_on_some_bridges_only(tmp_path, monkeypatch):
    monkeypatch.setenv(B.MC_ENV, str(_shout_dir(tmp_path, "CC0-1.0")))
    a, b = _deck("a", 82, 40, 30), _deck("b", 128, 40)
    on = B.build_bridge(a, b, 82, 128, index=0, rate=SR)
    off = B.build_bridge(a, b, 82, 128, index=1, rate=SR)
    assert on.info["mc"]["status"] == "on" and on.info["mc"]["shout"] == "hey"
    assert off.info["mc"]["status"] == "off"
    assert on.pcm[-1].tolist() == [0.0, 0.0]


def test_tail_rides_down_to_the_drop_and_the_report_has_each_section():
    x = B.build_bridge(_deck("a", 82, 40, 30), _deck("b", 128, 40), 82, 128, rate=SR)
    rng = np.random.default_rng(0)
    out_ref = (0.2 * rng.standard_normal((SR * 8, 2))).astype(np.float32)
    bed = (0.02 * rng.standard_normal((SR * 8, 2))).astype(np.float32)      # a drop far under the bridge
    y, row = B.level_bridge(x.pcm, out_ref, bed, SR, x)
    assert row["tail_ride_db"] < -0.05
    from djai.lean.ears.common import short_term_lufs
    n = sum(x.bar_lens[-2:])
    tail = short_term_lufs(y[-n:], SR, win_s=n / SR)[1][0]
    drop = short_term_lufs(bed[:n], SR, win_s=n / SR)[1][0]
    assert tail - drop == pytest.approx(B.TAIL_OVER_LU, abs=0.2)
    sec = row["sections"]
    assert {k: v["bars"] for k, v in sec.items()} == {k: v for k, v in x.info["sections"].items() if v}
    assert sec["tail"]["kit_rms_dbfs"] is not None and sec["tail"]["riff_rms_dbfs"] is not None
    assert sec["ramp"]["riff_rms_dbfs"] is None                             # no riff in the ramp
    # a drop over the bridge: nothing to ride
    _, row2 = B.level_bridge(x.pcm, out_ref, 2 * out_ref, SR, x)
    assert row2["tail_ride_db"] == 0.0
