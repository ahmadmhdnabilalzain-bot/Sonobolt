"""stems_local with synthetic audio and fake models, no weights, no network. The tiny-model tests need torch."""
from __future__ import annotations

import hashlib
import json
import re
import tracemalloc
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import ModelError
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
    gains = {"bsr4": (0.5, 0.2), "mega": (0.3, 0.1), "syh": (0.4,)}[name]

    def run(chunks):
        return np.stack([g * chunks for g in gains], 1).astype(np.float32)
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
    y = L.augmented(lambda c: np.stack([0.5 * c, 0.2 * c], 1), x, 44100, 2.0, 2, runs)
    assert y.shape == (2, 2, x.shape[1])
    assert np.abs(y[0] - 0.5 * x).max() < 1e-4       # includes the chunk joins and both ends
    assert np.abs(y[1] - 0.2 * x).max() < 1e-4


def test_short_audio_shorter_than_a_chunk():
    x = song(1.0).T
    y = L.overlap_add(lambda c: c[:, None], x, 44100 * 3, 2.0, 1)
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
    with pytest.raises(ModelError, match="SHA-256"):
        L.fetch(src.as_uri(), "0" * 64, tmp_path / "d" / "w.bin")
    assert not (tmp_path / "d" / "w.bin").exists()


def test_weights_are_pinned_and_loaded_without_pickle_code():
    assert "weights_only=True" in Path(L.__file__).read_text(encoding="utf-8")
    for spec in L.MODELS.values():
        for url, sha in (spec["ckpt"], spec["yaml"]):
            pinned = url.startswith(L.RELEASE) or re.match(r"https://huggingface\.co/[^/]+/[^/]+/resolve/[0-9a-f]{40}/", url)
            assert pinned and len(sha) == 64
    names = [L.file_name(n, s[k][0]) for n, s in L.MODELS.items() for k in ("ckpt", "yaml")]
    assert len(set(names)) == len(names)                     # two repos' config.yaml never collide


@pytest.mark.parametrize("recipe, drums, vocals", [
    ("cascade", 0.5 * (1 - 0.4), 0.4),           # ep_17 runs on the mix minus SYH's vocals
    ("launch", 0.5, 0.75 * 0.3 + 0.25 * 0.2),    # the 4 Nov recipe, kept for comparison
])
def test_each_recipe_takes_each_stem_from_its_model(mix_path, tmp_path, recipe, drums, vocals):
    r = L.separate(mix_path, tmp_path / "o", {"recipe": recipe, "tonal": None, "deecho": None}, model_loader=fake_loader)
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
    got = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "bass")}
    assert np.abs(got["drums"] - drums * mix).max() < 1e-4
    assert np.abs(got["vocals"] - vocals * mix).max() < 1e-4
    assert np.abs(got["bass"] - 0.1 * mix).max() < 1e-4


def test_the_default_is_the_cascade_and_without_bass_mega53_never_loads(mix_path, tmp_path):
    assert L.SETTINGS["recipe"] == "cascade"
    loaded = []
    L.separate(mix_path, tmp_path / "o", {"bass": False},
               model_loader=lambda name, s: loaded.append(name) or fake_loader(name, s))
    assert loaded == ["syh", "bsr4"]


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
    assert {"score", "findings"} <= set(out["stems"]["check"])         # what reason/song.py reads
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


def test_batches_give_the_same_audio_as_one_chunk_at_a_time():
    x = song().T
    seen = []

    def model(chunks):
        seen.append(len(chunks))
        return np.stack([0.5 * chunks, 0.2 * chunks], 1)
    one = L.overlap_add(model, x, 44100, 2.0, 2)
    assert set(seen) == {1}
    seen.clear()
    assert np.array_equal(L.overlap_add(model, x, 44100, 2.0, 2, batch=3), one)
    assert max(seen) == 3


def test_a_batch_too_big_for_the_gpu_is_halved_and_one_chunk_too_big_is_a_plain_error():
    class Oom(Exception):
        pass
    sizes, cleared = [], []

    def fits_two(chunks):
        sizes.append(len(chunks))
        if len(chunks) > 2:
            raise Oom
        return chunks * 2
    x = np.arange(8.0)[:, None]
    assert np.array_equal(L.split_on_oom(fits_two, x, Oom, lambda: cleared.append(1)), x * 2)
    assert sizes == [8, 4, 2, 2, 4, 2, 2] and len(cleared) == 3

    def never(chunks):
        raise Oom("full")
    with pytest.raises(ModelError, match="does not fit"):
        L.split_on_oom(never, x, Oom)


@pytest.mark.slow
def test_tonal_cut_in_windows_equals_the_whole_song():
    d = song(25.0)
    m = song(25.0, seed=2)
    whole = L.tonal_cut(d, m, RATE, window_s=100.0)
    assert np.abs(L.tonal_cut(d, m, RATE, window_s=3.0) - whole).max() < 1e-6
    assert np.abs(L.tonal_cut(d, m, RATE, window_s=1.0) - whole).max() < 1e-6      # windows shorter than the margin


@pytest.mark.slow
def test_tonal_cut_working_memory_does_not_grow_with_the_song():
    def working(seconds):
        d = song(seconds)
        tracemalloc.start()
        L.tonal_cut(d, d, RATE, window_s=4.0)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return peak - d.nbytes                       # the output is one more stem of its length
    assert working(48.0) < 1.2 * working(16.0)


def test_a_stalled_download_is_a_plain_error_and_leaves_nothing(tmp_path, monkeypatch):
    seen = {}

    def stalled(url, timeout):
        seen["timeout"] = timeout
        raise TimeoutError("timed out")
    monkeypatch.setattr(L.urllib.request, "urlopen", stalled)
    with pytest.raises(ModelError, match="w.bin: download failed or stalled"):
        L.fetch("https://example.invalid/w.bin", "0" * 64, tmp_path / "w.bin")
    assert seen["timeout"] == L.DOWNLOAD_TIMEOUT_S and list(tmp_path.iterdir()) == []


def test_a_torn_other_wav_is_never_trusted_by_the_retry(mix_path, tmp_path, monkeypatch):
    real_sep, real_write = L.separate, sf.write
    monkeypatch.setattr(L, "separate", lambda mix, out, *a, **k: real_sep(mix, out, *a, model_loader=fake_loader, **k))

    def dies_half_way(path, data, *a, **k):
        if Path(path).name == ".other.tmp.wav":
            real_write(path, data[:100], *a, **k)
            raise OSError("killed")
        real_write(path, data, *a, **k)
    monkeypatch.setattr(sf, "write", dies_half_way)
    track = tmp_path / "t"
    quiet = dict(log=lambda m: None, progress=lambda f: None)
    with pytest.raises(ModelError, match="other.wav"):
        web_stems.local(mix_path, track, 8.0, **quiet)
    folder = track / "stems" / "htdemucs" / "local"
    assert not (folder / "other.wav").exists()
    monkeypatch.setattr(sf, "write", real_write)
    web_stems.local(mix_path, track, 8.0, **quiet)
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
    assert sf.info(str(folder / "other.wav")).frames == len(mix) and not (folder / ".other.tmp.wav").exists()


def test_the_device_is_the_gpu_when_there_is_one_and_only_the_cpu_has_an_estimate(monkeypatch):
    torch = pytest.importorskip("torch")
    monkeypatch.delenv("DJAI_STEM_DEVICE", raising=False)
    monkeypatch.delenv("DJAI_STEM_CPU_RATE", raising=False)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    assert L.pick_device() == "cuda" and L.pick_device({"device": "cpu"}) == "cpu"
    assert L.seconds_needed(60.0) is None
    monkeypatch.setenv("DJAI_STEM_DEVICE", "cpu")
    assert L.pick_device() == "cpu"
    monkeypatch.delenv("DJAI_STEM_DEVICE")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    assert L.pick_device() == "cpu"
    assert L.seconds_needed(8 * 3600.0) == 240 * 3600.0          # an 8 hour job, about 240 hours
    monkeypatch.setenv("DJAI_STEM_CPU_RATE", "2")
    assert L.seconds_needed(60.0) == 120.0
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "htdemucs")
    assert web_stems.seconds_needed(60.0) is None                # not our figure to give


# --------------------------------------------------------------------------- a real, tiny model
BANDS = (2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129)    # as the pinned 4-stem config
TINY = dict(dim=16, depth=1, stereo=True, num_stems=4, time_transformer_depth=1, freq_transformer_depth=1,
            linear_transformer_depth=0, freqs_per_bands=BANDS, dim_head=8, heads=2, attn_dropout=0.0, ff_dropout=0.0,
            flash_attn=True, dim_freqs_in=1025, stft_n_fft=2048, stft_hop_length=441, stft_win_length=2048,
            mask_estimator_depth=2)
INSTRUMENTS = ["bass", "drums", "vocal", "vocals"]
MEL = dict(dim=16, depth=1, stereo=True, num_stems=1, time_transformer_depth=1, freq_transformer_depth=1, num_bands=8,
           dim_head=8, heads=2, attn_dropout=0.0, ff_dropout=0.0, flash_attn=True, dim_freqs_in=1025, sample_rate=44100,
           stft_n_fft=2048, stft_hop_length=441, stft_win_length=2048, mask_estimator_depth=2)


def _publish(path):
    """A file as a release asset: (file URL, its SHA-256)."""
    return path.as_uri(), hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def tiny(tmp_path, monkeypatch):
    """Tiny random weights with the real configs' file format, audio layout and band split, served as pinned files."""
    torch = pytest.importorskip("torch")
    yaml = pytest.importorskip("yaml")
    pytest.importorskip("einops")
    pytest.importorskip("rotary_embedding_torch")
    from djai.lean.bs_roformer.bs_roformer import BSRoformer
    from djai.lean.bs_roformer.mel_band_roformer import MelBandRoformer
    torch.manual_seed(0)
    full = BSRoformer(**TINY).eval()
    ckpt, cfg = tmp_path / "tiny.ckpt", tmp_path / "tiny.yaml"
    torch.save(full.state_dict(), ckpt)
    cfg.write_text(yaml.dump({"model": TINY, "training": {"instruments": INSTRUMENTS}}), encoding="utf-8")
    mel = MelBandRoformer(**MEL).eval()
    mel_ckpt, mel_cfg = tmp_path / "mel.ckpt", tmp_path / "mel.yaml"
    torch.save(mel.state_dict(), mel_ckpt)
    mel_cfg.write_text(yaml.dump({"model": MEL, "training": {"instruments": ["vocals", "other"], "target_instrument": "vocals"}}),
                       encoding="utf-8")
    monkeypatch.setattr(L, "MODELS", {
        "bsr4": {"heads": ("drums", "vocals"), "chunk": 44100, "ckpt": _publish(ckpt), "yaml": _publish(cfg)},
        "mega": {"heads": ("vocal", "bass"), "chunk": 44100, "ckpt": _publish(ckpt), "yaml": _publish(cfg)},
        "syh": {"arch": "mel", "heads": ("vocals",), "chunk": 44100, "ckpt": _publish(mel_ckpt), "yaml": _publish(mel_cfg)}})
    monkeypatch.delenv("DJAI_STEM_DEVICE", raising=False)
    return full, tmp_path / "weights", mel


@pytest.mark.slow
def test_real_model_code_loads_a_checkpoint_and_keeps_the_right_heads(tiny):
    torch = pytest.importorskip("torch")
    full, weights, _ = tiny
    run = L.load_model("bsr4", {**L.SETTINGS, "weights_dir": weights, "device": "cpu"})
    x = song(1.0).T[:, :44100]
    chunks = np.stack([x, 0.5 * x])
    y = run(chunks)
    assert y.shape == (2, 2, 2, 44100) and run.batch == 1 and run.device == "cpu"
    with torch.inference_mode():
        want = full(torch.from_numpy(chunks)).numpy()
    assert np.allclose(y, want[:, [INSTRUMENTS.index("drums"), INSTRUMENTS.index("vocals")]], atol=1e-5)


def test_real_mel_band_code_loads_a_one_target_checkpoint(tiny):
    torch = pytest.importorskip("torch")
    run = L.load_model("syh", {**L.SETTINGS, "weights_dir": tiny[1], "device": "cpu"})
    x = song(1.0).T[:, :44100]
    y = run(np.stack([x]))
    assert y.shape == (1, 1, 2, 44100)                       # the head axis is put back
    with torch.inference_mode():
        assert np.allclose(y[:, 0], tiny[2](torch.from_numpy(np.stack([x]))).numpy(), atol=1e-5)


@pytest.mark.slow
def test_real_model_code_runs_the_whole_separation(tiny, mix_path, tmp_path):
    _, weights, _ = tiny
    r = L.separate(mix_path, tmp_path / "o", {"weights_dir": weights, "device": "cpu"})
    mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
    parts = [sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "melody")]
    assert all(p.shape == mix.shape for p in parts) and np.abs(sum(parts) - mix).max() < 1e-5
    assert sf.read(str(r["bass"]), dtype="float32", always_2d=True)[0].shape == mix.shape


def test_weights_that_do_not_fit_the_model_are_a_model_error(tiny, tmp_path, monkeypatch):
    yaml = pytest.importorskip("yaml")
    _, weights, _ = tiny
    cfg = tmp_path / "wrong.yaml"
    cfg.write_text(yaml.dump({"model": {**TINY, "dim": 8}, "training": {"instruments": INSTRUMENTS}}), encoding="utf-8")
    monkeypatch.setitem(L.MODELS["bsr4"], "yaml", _publish(cfg))
    with pytest.raises(ModelError, match="bsr4: would not load"):
        L.load_model("bsr4", {**L.SETTINGS, "weights_dir": weights, "device": "cpu"})


def test_a_failure_after_the_song_is_read_is_ours_and_a_bad_file_stays_the_files(mix_path, tmp_path):
    def broken(name, settings):
        def run(chunks):
            raise RuntimeError("CUDA error: device lost")
        return run
    with pytest.raises(ModelError, match="device lost"):
        L.separate(mix_path, tmp_path / "o", model_loader=broken)
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not audio")
    with pytest.raises(Exception) as caught:
        L.separate(bad, tmp_path / "o2", model_loader=fake_loader)
    assert not isinstance(caught.value, ModelError)


def test_inference_limit_follows_the_stated_rule(monkeypatch):
    monkeypatch.delenv("DJAI_STEM_CPU_RATE", raising=False)
    assert L.inference_limit_s(60.0) == 5400.0                   # 90 minutes per audio minute
    assert L.inference_limit_s(900.0) == 22.5 * 3600.0
    assert L.inference_limit_s(60.0, 2) == 10800.0               # per run
    assert L.inference_limit_s(5.0) == 600.0                     # never under ten minutes
    monkeypatch.setenv("DJAI_STEM_CPU_RATE", "40")
    assert L.inference_limit_s(60.0) == 7200.0


def test_inference_past_its_limit_stops_with_a_plain_error(mix_path, tmp_path, monkeypatch):
    runs = []

    def counting(name, settings):
        def run(chunks):
            runs.append(len(chunks))
            return fake_loader(name, settings)(chunks)
        return run
    monkeypatch.setattr(L, "inference_limit_s", lambda *a: -1.0)
    with pytest.raises(ModelError, match="passed its limit"):
        L.separate(mix_path, tmp_path / "o", model_loader=counting)
    assert len(runs) == 1                                        # stopped at the first check
