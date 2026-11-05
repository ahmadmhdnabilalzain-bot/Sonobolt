"""stems_local with synthetic audio and fake models: no torch, no weights, no network."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import stems_local as L
from djai.lean.ears.stemcheck import lag_of
from djai.lean.web import stems as web_stems

RATE = 44100


def song(seconds=8.0, seed=1):
    """Clicks over a steady chord and noise, slightly wider on one side, so a channel swap is visible."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    tone = 0.1 * sum(np.sin(2 * np.pi * f * t) for f in (440.0, 660.0))
    clicks = np.zeros(n)
    clicks[::RATE // 2] = 0.8
    clicks = np.convolve(clicks, np.exp(-np.arange(800) / 120.0))[:n]
    x = np.column_stack((tone + clicks + 0.01 * rng.standard_normal(n), 0.7 * tone + clicks))
    return x.astype(np.float32)


def fake_loader(name, settings):
    """Each head a fixed fraction of the input: any wrong shift, flip or swap breaks these fractions."""
    gains = {"bsr4": (0.5, 0.2), "mega": (0.3, 0.1)}[name]

    def run(chunk):
        return np.stack([g * chunk for g in gains]).astype(np.float32)
    return run


@pytest.fixture
def mix_path(tmp_path):
    p = tmp_path / "mix.wav"
    sf.write(str(p), song(), RATE, subtype="FLOAT")
    return p


def test_stems_sum_to_the_mix_with_clean_up_on(mix_path, tmp_path):
    r = L.separate(mix_path, tmp_path / "o", model_loader=fake_loader)
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
    d, v, m = (sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "melody"))
    assert len(d) == len(v) == len(m) == len(mix)
    assert np.abs(d + v + m - mix).max() < 1e-6


@pytest.mark.parametrize("runs", [((0, False, False),), ((0, False, False), (12345, True, True)), ((777, False, True),)])
def test_tta_undoes_every_augmentation(runs):
    x = song().T
    y = L.augmented(lambda c: np.stack([0.5 * c, 0.2 * c]), x, 44100, 2.0, 2, runs)
    assert y.shape == (2, 2, x.shape[1])
    assert np.abs(y[0] - 0.5 * x).max() < 1e-4       # includes the chunk joins and both ends
    assert np.abs(y[1] - 0.2 * x).max() < 1e-4


def test_short_audio_shorter_than_a_chunk():
    x = song(1.0).T
    y = L.overlap_add(lambda c: np.stack([c]), x, 44100 * 3, 2.0, 1)
    assert y.shape == (1, 2, x.shape[1]) and np.abs(y[0] - x).max() < 1e-4


def test_every_stem_has_zero_lag_against_the_mix(mix_path, tmp_path):
    r = L.separate(mix_path, tmp_path / "o", {"tta": ((0, False, False), (9001, True, True))}, model_loader=fake_loader)
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0].mean(1)
    for k in ("drums", "vocals", "melody", "bass"):
        y = sf.read(str(r[k]), dtype="float32", always_2d=True)[0].mean(1)
        assert lag_of(mix, y, RATE)[0] == 0


def test_tonal_cut_removes_a_partial_the_melody_shares_and_keeps_clicks():
    t = np.arange(4 * RATE) / RATE
    partial = 0.2 * np.sin(2 * np.pi * 880.0 * t)
    clicks = np.zeros(len(t))
    clicks[::RATE // 2] = 1.0
    clicks = np.convolve(clicks, np.exp(-np.arange(400) / 60.0))[:len(t)]
    drums = np.column_stack((partial + clicks, partial + clicks)).astype(np.float32)
    melody = np.column_stack((partial, partial)).astype(np.float32)
    out = L.tonal_cut(drums, melody, RATE)
    gone = np.mean((out[:, 0] * np.sin(2 * np.pi * 880.0 * t)) ** 2) / np.mean((drums[:, 0] * np.sin(2 * np.pi * 880.0 * t)) ** 2)
    assert gone < 0.2
    assert np.abs(out[:, 0]).max() > 0.7             # the hits survive


def test_tonal_cut_leaves_a_partial_the_melody_does_not_hold():
    t = np.arange(3 * RATE) / RATE
    tom = 0.3 * np.sin(2 * np.pi * 300.0 * t)
    drums = np.column_stack((tom, tom)).astype(np.float32)
    out = L.tonal_cut(drums, np.zeros_like(drums), RATE)
    assert np.abs(out - drums)[RATE:2 * RATE].max() < 1e-3


def test_deecho_lowers_the_run_up_and_leaves_the_hit_and_its_decay():
    rng = np.random.default_rng(2)
    n, hit = 2 * RATE, RATE
    noise = 0.002 * rng.standard_normal(n)
    run_up = np.zeros(n)
    run_up[hit - 800:hit] = 0.05 * rng.standard_normal(800)
    tail = np.zeros(n)
    tail[hit:hit + 4000] = rng.standard_normal(4000) * np.exp(-np.arange(4000) / 800.0)
    x = (noise + run_up + tail).astype(np.float32)
    d = np.column_stack((x, x))
    out = L.deecho(d, RATE)
    assert np.mean(out[hit - 500:hit - 150, 0] ** 2) < 0.25 * np.mean(d[hit - 500:hit - 150, 0] ** 2)
    assert np.allclose(out[hit + 100:hit + 3000], d[hit + 100:hit + 3000], atol=1e-3)


def test_clean_up_does_not_pump_a_steady_melody():
    """Clicks plus a little of a steady chord in the drums: after clean-up the melody's 100 ms level swings under 1 dB."""
    n = 6 * RATE
    t = np.arange(n) / RATE
    tone = 0.1 * sum(np.sin(2 * np.pi * f * t) for f in (440.0, 660.0, 5000.0))
    clicks = np.zeros(n)
    clicks[::RATE // 2] = 0.8
    clicks = np.convolve(clicks, np.exp(-np.arange(800) / 120.0))[:n]
    mix = np.column_stack((tone + clicks, tone + clicks)).astype(np.float32)
    drums = np.column_stack((clicks + 0.05 * tone, clicks + 0.05 * tone)).astype(np.float32)
    d = L.deecho(L.tonal_cut(drums, mix - drums, RATE), RATE)
    m = (mix - d)[:, 0]
    w = RATE // 10
    lv = 10 * np.log10([np.mean(m[i:i + w] ** 2) for i in range(RATE, n - RATE, w)])
    assert lv.max() - lv.min() < 1.0


def test_fetch_checks_the_pinned_hash(tmp_path):
    src = tmp_path / "w.bin"
    src.write_bytes(b"weights")
    good = hashlib.sha256(b"weights").hexdigest()
    got = L.fetch(src.as_uri(), good, tmp_path / "c" / "w.bin")
    assert got.read_bytes() == b"weights"
    with pytest.raises(ValueError, match="SHA-256"):
        L.fetch(src.as_uri(), "0" * 64, tmp_path / "d" / "w.bin")
    assert not (tmp_path / "d" / "w.bin").exists()


def test_weights_are_pinned_and_loaded_without_pickle_code():
    assert "weights_only=True" in Path(L.__file__).read_text(encoding="utf-8")
    for spec in L.MODELS.values():
        for url, sha in (spec["ckpt"], spec["yaml"]):
            assert url.startswith("https://github.com/ZFTurbo/") and len(sha) == 64


def test_web_backend_is_the_default_and_leaves_the_stem_layout(mix_path, tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    monkeypatch.delenv("MVSEP_API_KEY", raising=False)
    assert web_stems.backend() is web_stems.local
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "htdemucs")
    assert web_stems.backend() is web_stems.htdemucs         # the setting goes back
    calls = []
    real = L.separate

    def counted(mix, out, *a, **k):
        calls.append(mix)
        return real(mix, out, *a, model_loader=fake_loader, **k)
    monkeypatch.setattr(L, "separate", counted)
    track = tmp_path / "t"
    r = web_stems.local(mix_path, track, 8.0, log=lambda m: None, progress=lambda f: None)
    assert r == {"stems": "local", "mvsep_dir": None}
    folder = track / "stems" / "htdemucs" / "local"
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
    parts = [sf.read(str(folder / f"{k}.wav"), dtype="float32", always_2d=True)[0] for k in ("drums", "bass", "other", "vocals")]
    assert np.abs(sum(parts) - mix).max() < 1e-5
    web_stems.local(mix_path, track, 8.0, log=lambda m: None, progress=lambda f: None)
    assert len(calls) == 1                                   # safe to call twice


def test_progress_ticks_on_every_chunk_so_a_long_song_never_looks_stalled(mix_path, tmp_path):
    seen = []
    L.separate(mix_path, tmp_path / "o", model_loader=fake_loader, progress=seen.append)
    assert len(seen) > 6 and seen == sorted(seen) and seen[-1] == 1.0


def test_old_analysis_record_gets_its_stem_check_once(mix_path, tmp_path, monkeypatch):
    from djai.lean import analyze as A
    work = tmp_path / "t"
    r = L.separate(mix_path, work / "s", {"bass": False}, model_loader=fake_loader)
    paths = {k: str(r[k]) for k in ("drums", "vocals", "melody")}
    (work / "asr.json").write_text('{"words": []}', encoding="utf-8")
    record = {"stems": {"model": "x", "paths": paths}}
    (work / "analysis.json").write_text(json.dumps(record), encoding="utf-8")
    out = A.ensure_stem_check(record, mix_path, work)
    assert out["stems"]["check"]["verdict"] in ("pass", "revise", "reject")
    assert json.loads((work / "analysis.json").read_text(encoding="utf-8"))["stems"]["check"] == out["stems"]["check"]
    monkeypatch.setattr(A, "stem_check_record", lambda *a, **k: pytest.fail("checked twice"))
    assert A.ensure_stem_check(out, mix_path, work) is out


def test_stem_paths_relative_to_another_folder_still_resolve(mix_path, tmp_path):
    from djai.lean import analyze as A
    work = tmp_path / "t"
    r = L.separate(mix_path, work / "stems" / "x", {"bass": False}, model_loader=fake_loader)
    (work / "analysis.json").write_text("{}", encoding="utf-8")
    record = {"stems": {"paths": {k: f"tracks/01/stems/x/{k}.wav" for k in ("drums", "vocals", "melody")}}}
    assert r["drums"].exists() and "check" in A.ensure_stem_check(record, mix_path, work)["stems"]


def test_record_with_missing_stem_files_is_left_alone(mix_path, tmp_path):
    from djai.lean import analyze as A
    record = {"stems": {"paths": {"drums": str(tmp_path / "gone.wav")}}}
    assert "check" not in A.ensure_stem_check(record, mix_path, tmp_path)["stems"]


def test_analysis_names_the_local_separator():
    from djai.lean import analyze as A
    assert "BS-Roformer" in A.stem_model_name({"drums": Path("t/stems/htdemucs/local/drums.wav")})
    assert A.stem_model_name({"drums": Path("t/stems/htdemucs/mix/drums.wav")}) == "htdemucs"
