"""``analysis.cues`` on made-up grids, sections, vocals and level envelopes (synthetic only)."""
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai.lean import waveform
from djai.lean.analysis import cues

RATE = 8000


def grid(n_bars: int = 64, bpb: int = 4, beat_s: float = 0.5, odd: dict | None = None) -> dict:
    per_bar = [(odd or {}).get(k, bpb) for k in range(n_bars + 1)]
    index = [int(i) for i in np.cumsum([0] + per_bar[:-1])]
    beats = [round(1.0 + beat_s * i, 4) for i in range(index[-1] + 1)]
    return {"beats": beats, "downbeat_beat_index": index, "downbeats": [beats[i] for i in index],
            "beats_per_bar": bpb}


def secs(*spans) -> list[dict]:
    return [{"label": label, "start_bar": a, "end_bar": b} for label, a, b in spans]


SONG = secs(("intro", 0, 16), ("verse", 16, 24), ("chorus", 24, 32), ("breakdown", 32, 40), ("build", 40, 48),
            ("chorus", 48, 56), ("outro", 56, 64))


def vocals(*sung, n=64) -> dict:
    share = [0.0] * n
    for a, b in sung:
        share[a:b] = [0.9] * (b - a)
    return {"status": "ok", "bar_share": share}


def ctx(audio=None, **caches):
    return SimpleNamespace(audio_path=audio, caches=caches)


def check_on_grid(block: dict, g: dict) -> None:
    downs = [g["beats"][i] for i in g["downbeat_beat_index"]]
    for c in block["hot"] + block["memory"]:
        assert c["time_s"] == downs[c["bar"]] and c["beat"] == 1 and c["reason"]
    for p in (block["mix_in"], block["mix_out"]):
        assert p is None or p["time_s"] == downs[p["bar"]]
    for lp in block["loops"]:
        assert lp["bars"] in (4, 8, 16)
        assert (lp["start_s"], lp["end_s"]) == (downs[lp["start_bar"]], downs[lp["start_bar"] + lp["bars"]])


def test_full_song():
    g = grid()
    block = cues.build(ctx(), beat_grid=g, sections=SONG, vocals=vocals((16, 32), (48, 56)))
    check_on_grid(block, g)
    assert block["status"] == "ok"
    assert [c["name"] for c in block["hot"]] == ["Start", "Verse", "Chorus 1", "Breakdown", "Build", "Chorus 2",
                                                 "Outro"]
    assert [c["slot"] for c in block["hot"]] == list("ABCDEFG")
    assert [c["bar"] for c in block["memory"]] == [0, 16, 24, 32, 40, 48, 56]
    loops = {lp["name"]: lp for lp in block["loops"]}
    assert loops["Intro loop"]["bars"] == 16 and "no vocals" in loops["Intro loop"]["reason"]
    assert "has vocals" in loops["Chorus loop"]["reason"]
    for lp in block["loops"]:                                          # never across a phrase boundary
        assert any(s["start_bar"] <= lp["start_bar"] and lp["start_bar"] + lp["bars"] <= s["end_bar"] for s in SONG)
    assert block["mix_in"]["bar"] == 0 and block["mix_out"]["bar"] == 56


def test_loop_moves_to_the_instrumental_window_and_mix_out_avoids_singing():
    g = grid()
    block = cues.build(ctx(), beat_grid=g, sections=SONG, vocals=vocals((0, 8), (50, 60)))
    intro = next(lp for lp in block["loops"] if lp["name"] == "Intro loop")
    assert (intro["start_bar"], intro["bars"]) == (8, 8) and "no vocals" in intro["reason"]
    assert block["mix_out"]["bar"] != 56 and "no sung line" in block["mix_out"]["reason"]


def test_more_than_eight_hot_cue_candidates():
    many = secs(("intro", 0, 4), *[("chorus", 4 * k, 4 * k + 4) for k in range(1, 12)], ("outro", 48, 64))
    block = cues.build(ctx(), beat_grid=grid(), sections=many, vocals=None)
    assert len(block["hot"]) == 8 and block["hot"][-1]["name"] == "Outro"
    assert "no vocal information" in block["reason"]


@pytest.mark.parametrize("g", [grid(bpb=3), grid(odd={5: 2, 20: 6})])
def test_three_four_and_irregular_bars(g):
    block = cues.build(ctx(), beat_grid=g, sections=SONG, vocals=None)
    check_on_grid(block, g)
    if g["beats_per_bar"] == 4:
        assert "unusual length" in next(lp for lp in block["loops"] if lp["name"] == "Intro loop")["reason"]


def test_grid_only_is_uncertain_but_useful():
    g = grid()
    block = cues.build(ctx(), beat_grid=g, sections=[], vocals={"status": "not_run", "reason": "x"})
    check_on_grid(block, g)
    assert block["status"] == "uncertain" and "no sections" in block["reason"]
    assert [c["bar"] for c in block["memory"]] == list(range(0, 64, 8))
    assert len(block["hot"]) == 4 and len(block["loops"]) == 2 and block["mix_out"]["bar"] == 48


def test_bad_inputs():
    bad = {"status": "failed", "reason": "x"}
    assert cues.build(ctx(), beat_grid=bad, sections=[], vocals=None)["status"] == "not_run"
    assert cues.build(ctx(), beat_grid={"beats": [1.0], "downbeat_beat_index": [0]}, sections=[],
                      vocals=None)["status"] == "not_run"
    assert cues.build(ctx(), beat_grid={"beats": [2.0, 1.0], "downbeat_beat_index": [0, 1]}, sections=[],
                      vocals=None)["status"] == "failed"
    junk = cues.build(ctx(), beat_grid=grid(), sections=[None, {"label": 3}], vocals=None)
    assert junk["status"] == "uncertain"


def noise(seconds: float, envelope) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    x = np.random.default_rng(1).uniform(-0.3, 0.3, len(t)) * envelope(t)
    return x.astype(np.float32)


def level(x: np.ndarray):
    block = RATE // 20
    return (x[:len(x) // block * block].reshape(-1, block).astype(np.float64) ** 2).mean(axis=1), block / RATE


def test_fades_found_on_real_ramps():
    fade_in, fade_out = cues.find_fades(*level(noise(60, lambda t: np.clip(np.minimum(t / 10, (60 - t) / 12), 0, 1))))
    assert fade_in["start_s"] < 2.5 and 5.5 < fade_in["end_s"] < 11.5
    assert 47.5 < fade_out["start_s"] < 53 and fade_out["end_s"] > 57


@pytest.mark.parametrize("envelope", [
    lambda t: np.ones_like(t),                                          # hard start and stop
    lambda t: np.where((t > 3) & (t < 55), 1.0, 0.0),                   # silence around a hard edit
    lambda t: np.where(t < 16, 0.15, 1.0),                              # quiet intro, then the drop
    lambda t: np.where(t < 16, 0.15, 1.0) * (1 + 0.5 * np.sin(2 * np.pi * 2 * t)) / 1.5,   # pulsing
])
def test_no_fade_without_a_ramp(envelope):
    assert cues.find_fades(*level(noise(60, envelope))) == (None, None)


def test_fade_from_audio_file_and_waveform_cache(tmp_path):
    x = noise(48, lambda t: np.clip((48 - t) / 12, 0, 1))
    x = np.stack([x, x], axis=1)
    path = tmp_path / "a.wav"
    sf.write(path, x, RATE, subtype="FLOAT")
    cache = waveform.to_json(waveform.compute_waveform(x, RATE))
    g = grid(n_bars=24)
    for c in (ctx(audio=path), ctx(waveform=cache)):
        block = cues.build(c, beat_grid=g, sections=[], vocals=None)
        assert block["fade_in"] is None and 36 < block["fade_out"]["start_s"] < 42
        assert block["mix_out"]["time_s"] <= block["fade_out"]["start_s"]
    none = cues.build(ctx(), beat_grid=g, sections=[], vocals=None)
    assert none["fade_out"] is None and "fades not checked" in none["reason"]
