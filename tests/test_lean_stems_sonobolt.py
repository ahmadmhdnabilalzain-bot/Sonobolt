"""Sonobolt audio splitter on the CPU with a tiny config (dim 32, depth 1) and random weights: no Mega53 file, no network."""
from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("einops")
pytest.importorskip("rotary_embedding_torch")

from djai.lean import ModelError                                    # noqa: E402
from djai.lean import stems_local as L                              # noqa: E402
from djai.lean import stems_sonobolt as S                           # noqa: E402
from djai.lean.bs_roformer.bs_roformer import BSRoformer            # noqa: E402

RATE = 44100
TINY = dict(dim=32, depth=1, stereo=True, time_transformer_depth=1, freq_transformer_depth=1, dim_head=16, heads=2,
            flash_attn=False, stft_n_fft=2048, stft_hop_length=512, stft_win_length=2048, mask_estimator_depth=2,
            mlp_expansion_factor=2)
CHUNK = 8192
FAST = {"overlap": 2.0, "tta": ((0, False, False),), "device": "cpu"}


def tiny_cfg():
    return {**TINY, "freqs_per_bands": S._default_bands()}


@pytest.fixture(scope="module")
def mega_like():
    """A random 53-head model with Mega53's key naming (BSRoformer's own), standing in for the real checkpoint."""
    torch.manual_seed(0)
    m = BSRoformer(num_stems=53, **tiny_cfg()).eval()
    return m


def song(seconds=1.0, seed=3):
    rng = np.random.default_rng(seed)
    return (0.1 * rng.standard_normal((int(seconds * RATE), 2))).astype(np.float32)


def test_constants_match_the_release_config():
    assert len(S.MEGA53_INSTRUMENTS) == 53 and len(set(S.MEGA53_INSTRUMENTS)) == 53
    assert S.MEGA53_INSTRUMENTS[15] == "drums" and S.MEGA53_INSTRUMENTS[4] == "bass" and S.MEGA53_INSTRUMENTS[49] == "vocal"
    assert sum(S._default_bands()) == 1025 and len(S._default_bands()) == 62
    c = S.mega53_model_config()
    assert (c["dim"], c["depth"], c["stft_n_fft"]) == (256, 12, 2048)


def test_map_keys_names(mega_like):
    keys = list(mega_like.state_dict())
    assert any(k.startswith("mask_estimators.52.") for k in keys)
    m = S.map_keys(keys, ("drums",))
    heads = {k.split(".")[1] for k in m if k.startswith("mask_estimators.")}
    assert heads == {"0", "1"}
    assert all(old.startswith("mask_estimators.15.") for new, old in m.items() if new.startswith("mask_estimators.0."))
    assert all(old.startswith("mask_estimators.49.") for new, old in m.items() if new.startswith("mask_estimators.1."))
    trunk = [k for k in keys if not k.startswith("mask_estimators.")]
    assert all(m[k] == k for k in trunk) and len(m) == len(trunk) + 2 * len([k for k in keys if k.startswith("mask_estimators.0.")])
    m2 = S.map_keys(keys, ("drums", "bass"))
    assert {k.split(".")[1] for k in m2 if k.startswith("mask_estimators.")} == {"0", "1", "2"}
    assert all(old.startswith("mask_estimators.4.") for new, old in m2.items() if new.startswith("mask_estimators.1."))
    assert all(old.startswith("mask_estimators.49.") for new, old in m2.items() if new.startswith("mask_estimators.2."))


def test_map_keys_errors(mega_like):
    keys = list(mega_like.state_dict())
    with pytest.raises(ModelError):
        S.map_keys(keys, ("nonesuch",))
    with pytest.raises(ModelError):
        S.map_keys(keys, ("drums", "drums"))
    with pytest.raises(ModelError):
        S.map_keys([k for k in keys if not k.startswith("mask_estimators.49.")])      # no vocal head in the file
    with pytest.raises(ModelError):
        S.map_keys(keys, ("vocal",))


def test_unwrap_prefixes(mega_like):
    sd = mega_like.state_dict()
    assert set(S._unwrap({"state_dict": {f"model.{k}": v for k, v in sd.items()}})) == set(sd)


def test_surgery_state_drops_heads_and_loads(mega_like):
    sd = S.surgery_state(mega_like.state_dict(), ("drums",), dtype="float32")
    assert not any(k.startswith("mask_estimators.2.") for k in sd)
    split = S.build(tiny_cfg(), 1)
    split.load_state_dict(sd, strict=True)
    n_split, n_full = sum(p.numel() for p in split.parameters()), sum(p.numel() for p in mega_like.parameters())
    assert n_split < n_full / 10          # almost all of Mega53 is heads


def test_heads_reproduce_the_source_heads(mega_like):
    """S1's check: the splitter's rhythm/vocals equal Mega53's drums/vocal outputs."""
    split = S.build(tiny_cfg(), 1)
    split.load_state_dict(S.surgery_state(mega_like.state_dict(), ("drums",), dtype="float32"), strict=True)
    split.eval()
    x = torch.from_numpy(song(0.3).T[None, :, :8192].copy())
    with torch.no_grad():
        y = split(x)
        ref = mega_like(x, active_stem_ids=[15, 49])
    assert y.shape == (1, 2, 2, 8192)
    assert float((y - ref).abs().max()) < 1e-5


def test_rhythm_parts_sum_masks(mega_like):
    split = S.build(tiny_cfg(), 2)
    split.load_state_dict(S.surgery_state(mega_like.state_dict(), ("drums", "bass"), dtype="float32"), strict=True)
    split.eval()
    x = torch.from_numpy(song(0.3).T[None, :, :8192].copy())
    with torch.no_grad():
        y = split(x)
        d, b, v = mega_like(x, active_stem_ids=[15, 4, 49])[0]
    assert y.shape == (1, 2, 2, 8192)
    assert float((y[0, 0] - (d + b)).abs().max()) < 1e-4          # the STFT-domain mask sum is linear in the output
    assert float((y[0, 1] - v).abs().max()) < 1e-5


def test_surgery_file_roundtrip_and_metadata(mega_like, tmp_path):
    src = tmp_path / "mega.ckpt"
    torch.save(mega_like.state_dict(), src)
    out = tmp_path / "out" / "split.pt"
    meta = S.surgery(src, out, model_cfg=tiny_cfg(), dtype="float16", rhythm_sources=("drums",))
    assert out.exists() and meta["bytes"] == out.stat().st_size
    assert out.stat().st_size < src.stat().st_size / 8
    got = S.read_meta(out)
    assert got["name"] == "Sonobolt audio splitter" and got["heads"] == ["rhythm", "vocals"]
    assert got["parent"].startswith("Mega53") and got["stage"] and got["version"]
    assert got["rhythm_parts"] == 1 and got["rhythm_sources"] == ["drums"] and got["vocals_source"] == "vocal"
    assert got["model"]["freqs_per_bands"] == list(S._default_bands()) and got["model"]["dim"] == 32
    assert {k: v for k, v in got.items() if k != "bytes"} == {k: v for k, v in meta.items() if k not in ("bytes", "key_counts")}
    model = S.load_splitter(out, {**FAST})
    assert model.device == "cpu" and model.chunk == S.CHUNK and model.meta["name"] == S.NAME
    assert not list(tmp_path.glob("out/*.part"))


def test_surgery_rejects_bad_files(tmp_path):
    bad = tmp_path / "bad.ckpt"
    bad.write_bytes(b"not a checkpoint")
    with pytest.raises(ModelError):
        S.surgery(bad, tmp_path / "o.pt", model_cfg=tiny_cfg())
    torch.save({"format": "other", "meta": {}}, tmp_path / "x.pt")
    with pytest.raises(ModelError):
        S.load_splitter(tmp_path / "x.pt", {**FAST})


@pytest.fixture(scope="module")
def ckpt(mega_like, tmp_path_factory):
    d = tmp_path_factory.mktemp("sb")
    torch.save(mega_like.state_dict(), d / "mega.ckpt")
    S.surgery(d / "mega.ckpt", d / "split.pt", model_cfg=tiny_cfg(), dtype="float32", rhythm_sources=("drums",))
    meta_chunk = CHUNK
    obj = torch.load(d / "split.pt", weights_only=True)
    obj["meta"]["chunk"] = meta_chunk          # a short chunk keeps the CPU test fast
    torch.save(obj, d / "split.pt")
    return d / "split.pt"


def test_separate_shapes_and_residual(ckpt, tmp_path):
    mix = song(1.0)
    r = S.separate(mix, tmp_path / "o", {**FAST, "sonobolt_ckpt": str(ckpt)})
    for k in ("rhythm", "vocals", "melody"):
        assert r[k].shape == mix.shape and r[k].dtype == np.float32
    assert np.abs(r["rhythm"] + r["vocals"] + r["melody"] - mix).max() < 1e-5
    assert r["seconds"] == pytest.approx(1.0)
    import soundfile as sf
    for k, p in r["paths"].items():
        info = sf.info(str(p))
        assert info.subtype == "FLOAT" and info.frames == len(mix) and info.samplerate == RATE
    assert not np.allclose(r["rhythm"], 0)


def test_separate_mono_and_path(ckpt, tmp_path):
    import soundfile as sf
    mono = song(0.5)[:, 0]
    r = S.separate(mono, None, {**FAST, "sonobolt_ckpt": str(ckpt)})
    assert r["rhythm"].shape == (len(mono), 2) and "paths" not in r
    sf.write(str(tmp_path / "in.wav"), np.stack([mono, mono], 1), RATE, subtype="FLOAT")
    r2 = S.separate(tmp_path / "in.wav", None, {**FAST, "sonobolt_ckpt": str(ckpt)})
    assert np.allclose(r["rhythm"], r2["rhythm"], atol=1e-5)


def test_separate_missing_checkpoint(tmp_path):
    with pytest.raises(ModelError):
        S.separate(song(0.2), None, {**FAST, "sonobolt_ckpt": str(tmp_path / "none.pt")})


def test_device_fallback(ckpt, monkeypatch):
    logs = []
    assert S.resolve_device({"device": "cuda"}, logs.append) == ("cuda" if torch.cuda.is_available() else "cpu")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    assert S.resolve_device({"device": "cuda:0"}, logs.append) == "cpu" and "not available" in logs[-1]
    assert S.resolve_device({"device": "mps"}, logs.append) in ("cpu", "mps")
    monkeypatch.setenv("DJAI_STEM_DEVICE", "cuda")
    m = S.load_splitter(ckpt, {**L.SETTINGS, "device": None}, logs.append)
    assert m.device == "cpu"


def test_legacy_layout_keeps_the_sum():
    rng = np.random.default_rng(1)
    st = {k: (0.1 * rng.standard_normal((RATE, 2))).astype(np.float32) for k in ("rhythm", "vocals", "melody")}
    mix = st["rhythm"] + st["vocals"] + st["melody"]
    e = S.legacy_layout(st, bass_mode="empty")
    assert not e["approximate"] and not e["bass"].any() and np.array_equal(e["drums"], st["rhythm"])
    assert np.abs(e["drums"] + e["vocals"] + e["melody"] - mix).max() < 1e-6
    lp = S.legacy_layout(st)       # the default is the approximate low-pass split
    assert lp["approximate"]
    assert lp["approximate"] and lp["bass"].any()
    assert np.abs(lp["drums"] + lp["vocals"] + lp["melody"] - mix).max() < 1e-5
    assert np.abs(lp["melody"] - lp["bass"] - st["melody"]).max() < 1e-6      # web's other = melody - bass is our melody
    f = np.abs(np.fft.rfft(lp["bass"][:, 0]))
    freqs = np.fft.rfftfreq(RATE, 1 / RATE)
    assert f[freqs > 600].mean() < 0.1 * f[freqs < 100].mean()
    with pytest.raises(ValueError):
        S.legacy_layout(st, bass_mode="x")


def test_stems_local_recipe_hook(ckpt, tmp_path):
    import soundfile as sf
    sf.write(str(tmp_path / "in.wav"), song(1.0), RATE, subtype="FLOAT")
    r = L.separate(tmp_path / "in.wav", tmp_path / "o", {**FAST, "recipe": "sonobolt", "sonobolt_ckpt": str(ckpt)})
    assert {"drums", "vocals", "melody", "bass", "rhythm"} <= set(r) and r["model"] == S.NAME
    d, v, m = (sf.read(str(r[k]), dtype="float32")[0] for k in ("drums", "vocals", "melody"))
    mix = sf.read(str(tmp_path / "in.wav"), dtype="float32")[0]
    assert np.abs(d + v + m - mix).max() < 1e-5
    assert L.SETTINGS["recipe"] == "cascade"       # the default is unchanged until the model passes its gates


def test_load_contract(ckpt):
    f = S.load(ckpt, "cpu")
    mix = song(0.5)
    r = f(mix)
    assert set(r) == {"rhythm", "vocals", "melody"} and np.abs(r["rhythm"] + r["vocals"] + r["melody"] - mix).max() < 1e-5


def test_defaults_and_cli_and_save_checkpoint(mega_like, tmp_path):
    import json
    assert S.RHYTHM_SOURCES == ("drums", "bass") and L.SETTINGS["sonobolt_bass"] == "lowpass"
    torch.save(mega_like.state_dict(), tmp_path / "m.ckpt")
    meta = S.surgery(tmp_path / "m.ckpt", tmp_path / "d.pt", model_cfg=tiny_cfg())
    assert meta["rhythm_parts"] == 2 and meta["rhythm_sources"] == ["drums", "bass"]
    kc = meta["key_counts"]
    assert kc["kept"] + kc["dropped"] == kc["source_keys"] and kc["dropped"] > 0 and kc["head_keys"] > 0
    # save_checkpoint: a "trained" model written back is read by load_splitter, with updated stage
    model = S.build(tiny_cfg(), 2)
    m2 = {**S.read_meta(tmp_path / "d.pt"), "stage": "F1 step 100"}
    S.save_checkpoint(model, m2, tmp_path / "best.pt")
    assert S.read_meta(tmp_path / "best.pt")["stage"] == "F1 step 100"
    assert S.load_splitter(tmp_path / "best.pt", {**FAST}).meta["rhythm_parts"] == 2
    with pytest.raises(ModelError):
        S.save_checkpoint(model, {**m2, "rhythm_parts": 1}, tmp_path / "bad.pt")
    # the CLI: argument parsing and the failure path (the tiny config has no yaml)
    with pytest.raises(ModelError):
        S._main(["surgery", "--ckpt", str(tmp_path / "none.ckpt"), "--out", str(tmp_path / "o.pt"),
                 "--rhythm-sources", "drums,bass", "--vocals-source", "vocal"])
    assert json.loads(json.dumps(meta))["name"] == S.NAME
