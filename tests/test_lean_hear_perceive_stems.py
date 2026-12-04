"""Synthetic, offline checks of the stems view (``hear.stems``, DJAI-307). Stand-in models only, no weights.

A 'vocal' is a harmonic tone with vibrato, 'drums' are noise bursts on a grid, 'melody' is a two-note chord. Faults
are injected the way a separator fails (drums inside the vocal, a lost top end, the whole mix as the vocal). These
check that each fault moves the reading it should; they do not show the thresholds match a listener.
"""
import json

import numpy as np
import pytest

from djai.lean.hear import api, perceive, stems

SR = 44100
SEC = 12.0


def vocal(sec=SEC):
    t = np.arange(int(SR * sec)) / SR
    f0 = 220 * (1 + 0.01 * np.sin(2 * np.pi * 5 * t))
    ph = 2 * np.pi * np.cumsum(f0) / SR
    x = sum((0.3 / k) * np.sin(k * ph) for k in range(1, 30))
    gate = (np.sin(2 * np.pi * 0.25 * t) > -0.6).astype(float)        # phrases with gaps
    return (x * gate).astype(np.float32)


def drums(sec=SEC, seed=0):
    rng = np.random.default_rng(seed)
    x = np.zeros(int(SR * sec), np.float32)
    step = int(SR * 0.25)
    for i in range(0, len(x) - 4000, step):
        x[i:i + 4000] += (0.5 * rng.standard_normal(4000) * np.exp(-np.arange(4000) / 600)).astype(np.float32)
    return x


def melody(sec=SEC):
    t = np.arange(int(SR * sec)) / SR
    return (0.15 * (np.sin(2 * np.pi * 330 * t) + np.sin(2 * np.pi * 415 * t))).astype(np.float32)


class FlatTagger:
    """Cnn14 stand-in: noise-like windows read as drums, tonal windows as singing."""

    names = ["Music", "Singing", "Drum kit", "Piano", "Bass guitar", "Synthesizer"]

    def __init__(self):
        self.labels = [{"index": str(i), "display_name": n} for i, n in enumerate(self.names)]

    def __call__(self, w):
        w = np.asarray(w, np.float64)
        spec = np.abs(np.fft.rfft(w)) ** 2 + 1e-12
        hf = float(spec[len(spec) // 4:].sum() / spec.sum())
        rms = float(np.sqrt(np.mean(w ** 2)))
        drum = min(0.95, 3.0 * hf) if rms > 1e-3 else 0.0
        sing = min(0.95, 4 * rms) * (1 - min(1.0, 3.0 * hf))
        return np.array([0.8, sing, drum, 0.02, 0.02, 0.02])


class FakeAes:
    def __call__(self, y16):
        y = np.asarray(y16, np.float64)
        spec = np.abs(np.fft.rfft(y)) + 1e-9
        flat = float(np.exp(np.mean(np.log(spec))) / np.mean(spec))
        return {"PQ": 8.0 - 8.0 * flat, "PC": 4.0, "CE": 6.0, "CU": 6.0}


@pytest.fixture(autouse=True)
def no_installed_models(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_AUDIOBOX_DIR", str(tmp_path / "none-aes"))
    monkeypatch.setenv("DJAI_PANNS_DIR", str(tmp_path / "none-panns"))
    perceive.reset()


def parts():
    v, d, m = vocal(), drums(), melody()
    return {"vocals": v, "drums": d, "melody": m}, v + d + m


def run(st, mix, truth=None, **kw):
    return stems.judge_stems((mix, SR), {k: (v, SR) for k, v in st.items()},
                             truth=None if truth is None else {k: (v, SR) for k, v in truth.items()}, **kw)


@pytest.mark.slow
def test_without_models_the_learned_layers_are_named_unavailable():
    st, mix = parts()
    res = run(st, mix)
    assert {u["field"] for u in res["unavailable"]} == {"learned:aesthetics", "learned:cnn14"}
    assert set(res["stems"]) == {"vocals", "drums", "melody"}
    assert all("bleed_share" not in e["scores"] for e in res["stems"].values())
    assert "HEURISTIC" in res["label"] and json.dumps(res, default=float)


@pytest.mark.slow
def test_drums_injected_into_the_vocal_are_heard_as_bleed(monkeypatch):
    monkeypatch.setattr(stems, "LEARNED_BLEED_VOTES", True)      # off in the product: Cnn14 did not hear real bleed
    st, mix = parts()
    clean = run(st, mix, tagger_model=FlatTagger())["stems"]["vocals"]
    dirty = run({**st, "vocals": st["vocals"] + 0.8 * st["drums"]}, mix, tagger_model=FlatTagger())["stems"]["vocals"]
    assert clean["scores"]["bleed_share"] < dirty["scores"]["bleed_share"]
    assert dirty["scores"]["bleed_share"] >= stems.LIMITS["bleed_share"][0]
    assert dirty["verdict"] != "clean" and any("drums" in s for s in dirty["reasons"])
    assert dirty["worst_seconds"] and dirty["worst_seconds"][0]["start_s"] is not None


@pytest.mark.slow
def test_the_true_stem_turns_a_dull_vocal_into_a_named_top_end_loss():
    from scipy.signal import butter, sosfiltfilt
    st, mix = parts()
    sos = butter(8, 2500, "lowpass", fs=SR, output="sos")
    dull = sosfiltfilt(sos, st["vocals"]).astype(np.float32)
    res = run({**st, "vocals": dull}, mix, truth=st)["stems"]["vocals"]
    assert res["scores"]["hf_loss_db"] > stems.LIMITS["hf_loss_db"][1]
    assert res["verdict"] == "not_usable" and any("dull" in s for s in res["reasons"])
    assert res["truth"]["sdr_db"] is not None


@pytest.mark.slow
def test_usable_alone_reads_the_learned_quality_against_the_truth():
    st, mix = parts()
    noisy = st["vocals"] + 0.3 * np.random.default_rng(2).standard_normal(len(mix)).astype(np.float32)
    res = run({**st, "vocals": noisy}, mix, truth=st, aes_model=FakeAes())["stems"]["vocals"]
    assert res["scores"]["production_quality"] < res["scores"]["production_quality_truth"]
    assert any("production quality" in s for s in res["reasons"])


def test_api_stems_needs_a_stem_map_and_returns_json():
    st, mix = parts()
    arr = lambda x: {"array": x[: SR * 8].tolist(), "rate": SR}     # noqa: E731
    bad = api.handle("stems", {"audio": arr(mix), "stems": "vocals.wav"})
    assert bad["error"]["code"] == "bad_audio"
    ok = api.handle("stems", {"audio": arr(mix), "stems": {k: arr(v) for k, v in st.items()}})
    assert ok["kind"] == "stems" and "vocals" in ok["stems"] and json.dumps(ok)


@pytest.mark.slow
def test_the_learned_bleed_reading_does_not_vote_by_default():
    st, mix = parts()
    dirty = run({**st, "vocals": st["vocals"] + 0.8 * st["drums"]}, mix, tagger_model=FlatTagger())["stems"]["vocals"]
    assert "bleed_share" in dirty["scores"]
    assert not any("tagger hears" in s for s in dirty["reasons"])
    assert stems.METHODS["learned_bleed"]["method"].startswith("DESCRIPTIVE ONLY")
