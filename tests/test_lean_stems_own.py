"""Our own separator: every invariant the plan relies on, on synthetic signals.

These establish that the code does what it says. They say nothing about separation quality on music.
"""
import ast
import json
import signal
import subprocess
import sys
import textwrap
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

torch = pytest.importorskip("torch")

from djai.lean.stems_own import SAMPLE_RATE as SR  # noqa: E402
from djai.lean.stems_own import STEMS, OwnStemsError  # noqa: E402
from djai.lean.stems_own import data as D  # noqa: E402
from djai.lean.stems_own import infer as I  # noqa: E402
from djai.lean.stems_own import train as T  # noqa: E402
from djai.lean.stems_own.model import TINY, ModelConfig, Separator, loss_fn, parameter_count  # noqa: E402


@pytest.fixture(autouse=True)
def _single_thread():
    n = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(n)


def tiny():
    torch.manual_seed(0)
    return Separator(TINY)


def noise(seconds=1.0, seed=0, batch=1):
    g = torch.Generator().manual_seed(seed)
    return torch.randn(batch, 2, int(seconds * SR), generator=g) * 0.1


def db(a, ref):
    return 10 * torch.log10((a ** 2).mean() / (ref ** 2).mean()).item()


# ------------------------------------------------------------------ STFT and masks
def test_stft_reconstructs_the_signal():
    m = tiny()
    x = noise(2.0)
    y = m.istft(m.stft(x), x.shape[-1])
    assert db(y - x, x) < -100


@pytest.mark.parametrize("seconds", [0.1, 1.0, 1.37, 3.0])
def test_output_shape_and_length_for_any_input(seconds):
    x = noise(seconds)
    y = tiny()(x)
    assert y.shape == (1, 4, 2, x.shape[-1])


def test_stems_sum_to_the_mix_even_when_untrained():
    torch.manual_seed(3)
    m = Separator(TINY)
    for up in m.ups:                                    # break the silent start, so masks are really different
        for b in up.bands:
            torch.nn.init.normal_(b.weight, std=0.2)
    x = noise(2.0)
    y = m(x)
    assert (y[:, 0] - y[:, 1]).abs().max() > 1e-3
    assert db(y.sum(dim=1) - x, x) < -80


def test_masks_sum_to_one_exactly():
    m = tiny()
    M = m.masks(m.stft(noise(1.0)))
    assert (M.sum(dim=1) - 1).abs().max() < 1e-5


def test_starts_as_an_equal_share():
    x = noise(1.0)
    y = tiny()(x)
    for k in range(4):
        assert db(y[:, k] - x / 4, x) < -80


def test_scaling_the_input_scales_the_output():
    torch.manual_seed(1)
    m = Separator(TINY)
    x = noise(1.0)
    assert db(m(x * 3) - 3 * m(x), 3 * x) < -60


def test_silence_stays_finite_and_silent():
    m = tiny()
    x = torch.zeros(1, 2, SR, requires_grad=True)
    y = m(x)
    assert torch.isfinite(y).all() and y.abs().max() < 1e-4
    y.sum().backward()
    assert all(torch.isfinite(p.grad).all() for p in m.parameters() if p.grad is not None)


def test_bands_keep_low_frequency_resolution():
    m = Separator(ModelConfig())
    assert m.F_inner == sum(m.downs[-1].out_sizes)
    assert 50 <= m.F_inner <= 60                         # the paper's 70% compression over three layers
    # the lowest band stays at one bin per bin through all layers: 2049 * 0.175^3 bins, under about 120 Hz... times bin width
    low = 2049
    for d in m.downs:
        low = d.sizes[0]
    assert low >= 10 and low * SR / 4096 < 400


def test_release_size_is_the_design():
    assert 35e6 < parameter_count(Separator(ModelConfig())) < 45e6


# ------------------------------------------------------------------ gradients and the loss
def test_gradient_reaches_every_parameter():
    m = tiny()
    x = noise(1.0)
    ref = torch.stack([x * 0.5, x * 0.2, x * 0.2, x * 0.1], dim=1)
    opt = torch.optim.Adam(m.parameters(), 1e-3)
    for _ in range(2):                                   # the output layer starts at zero: gradient needs one step to pass
        opt.zero_grad()
        loss_fn(m(x), ref).backward()
        opt.step()
    dead = [n for n, p in m.named_parameters() if p.grad is None or p.grad.abs().max() == 0]
    assert not dead


def test_loss_is_zero_only_at_the_truth_and_grows_with_error():
    ref = noise(1.0).unsqueeze(1).repeat(1, 4, 1, 1)
    assert loss_fn(ref, ref).item() == 0
    a = loss_fn(ref + 0.01 * noise(1.0, 1)[:, None], ref).item()
    b = loss_fn(ref + 0.1 * noise(1.0, 1)[:, None], ref).item()
    assert 0 < a < b


def test_a_quiet_leak_keeps_its_push():
    """The reason for L1. Between hits the target is silent, and the push on a leak there doesn't fade as it shrinks."""
    def push(level):
        e = (noise(0.5, 2) * level).unsqueeze(1).repeat(1, 4, 1, 1).requires_grad_(True)
        loss_fn(e, torch.zeros_like(e)).backward()
        return e.grad.abs().mean().item()
    assert push(0.001) / push(0.1) > 0.8


def test_runs_under_mixed_precision():
    m = tiny()
    with torch.autocast("cpu", dtype=torch.bfloat16):
        y = m(noise(1.0))
    assert torch.isfinite(y).all() and y.dtype == torch.float32


# ------------------------------------------------------------------ data rules and the mix recipe
def write_item(root: Path, name, stem, group, split="train", seconds=14.0, seed=0, licence="own-code", **extra):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    f = {"drums": 2000.0, "bass": 80.0, "other": 660.0, "vocals": 300.0}[stem] * (1 + seed / 7)
    x = 0.3 * np.sin(2 * np.pi * f * t) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * (2 + seed) * t)))
    x = np.stack((x, x * 0.8), axis=1).astype(np.float32) + 0.001 * rng.standard_normal((n, 2)).astype(np.float32)
    sf.write(root / name, x, SR, subtype="FLOAT")
    return {"path": name, "stem": stem, "group": group, "split": split, "licence": licence, "frames": n,
            "source_url": "https://example.test/" + name, "sha256": D._sha256(str(root / name)), **extra}


def manifest(root: Path, extra=(), seconds=14.0):
    items = []
    for split, base in (("train", 0), ("val", 10)):
        for s in STEMS:
            for i in range(2):
                items.append(write_item(root, f"{split}_{s}_{i}.wav", s, f"{split}-{s}-{i}", split, seconds, base + i))
    items += list(extra)
    p = root / "manifest.json"
    p.write_text(json.dumps(items))
    return p


def recipe(chunk=1.0, **kw):
    return D.MixRecipe(chunk_s=chunk, **kw)


def rewrite(p, fn):
    items = json.loads(p.read_text())
    fn(items)
    p.write_text(json.dumps(items))


@pytest.mark.parametrize("bad", ["CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-SA-4.0", "educational", "unknown", ""])
def test_licence_gate_refuses(tmp_path, bad):
    p = manifest(tmp_path)
    rewrite(p, lambda it: it[0].update(licence=bad))
    with pytest.raises(D.DataError, match="licence"):
        D.load_manifest(p)


def test_licence_needs_a_source_page(tmp_path):
    p = manifest(tmp_path)
    rewrite(p, lambda it: (it[0].update(licence="CC0-1.0"), it[0].pop("source_url")))
    with pytest.raises(D.DataError, match="source_url"):
        D.load_manifest(p)


def test_a_group_cannot_cross_splits(tmp_path):
    p = manifest(tmp_path)
    rewrite(p, lambda it: it[-1].update(group=it[0]["group"]))
    with pytest.raises(D.DataError, match="two splits"):
        D.load_manifest(p)


@pytest.mark.parametrize("change, word", [({"sha256": ""}, "sha256"), ({"path": "../x.wav"}, "under the manifest"),
                                          ({"path": "x.mp3"}, "under the manifest"), ({"licence": "CC-BY-4.0"}, "attribution")])
def test_manifest_rules(tmp_path, change, word):
    p = manifest(tmp_path)
    rewrite(p, lambda it: it[0].update(change))
    with pytest.raises(D.DataError, match=word):
        D.load_manifest(p)


def test_file_audit_clean_and_catches_problems(tmp_path):
    p = manifest(tmp_path)
    items = D.load_manifest(p)
    for it in items:
        it.pop("sha256")
    assert D.audit_files(items) == []
    good = sf.read(items[0]["path"], dtype="float32")[0]
    sf.write(items[0]["path"], np.clip(good * 100, -1, 1), SR, subtype="FLOAT")
    sf.write(items[1]["path"], good + 0.1, SR, subtype="FLOAT")
    sf.write(items[2]["path"], good * 0, SR, subtype="FLOAT")
    sf.write(items[3]["path"], good, 22050, subtype="FLOAT")
    bad = good.copy()
    bad[5] = np.nan
    sf.write(items[4]["path"], bad, SR, subtype="FLOAT")
    sf.write(items[5]["path"], sf.read(items[8]["path"], dtype="float32")[0], SR, subtype="FLOAT")
    text = "\n".join(D.audit_files(items))
    for word in ("clipped", "DC offset", "silent", "22050 Hz", "NaN", "same audio"):
        assert word in text


def test_file_audit_catches_a_changed_file(tmp_path):
    p = manifest(tmp_path)
    items = D.load_manifest(p)
    items[0]["sha256"] = "0" * 64
    assert "hash differs" in "\n".join(D.audit_files(items))


def test_example_is_a_pure_function_of_seed_and_index(tmp_path):
    items = D.load_manifest(manifest(tmp_path))
    a = D.MixDataset(items, "train", recipe(), seed=5)
    b = D.MixDataset(items, "train", recipe(), seed=5)
    assert np.array_equal(a[7][1], b[7][1])
    assert not np.array_equal(a[7][1], a[8][1])
    assert not np.array_equal(a[7][1], D.MixDataset(items, "train", recipe(), seed=6)[7][1])


def test_mix_invariants_hold_through_all_augmentation(tmp_path):
    p = manifest(tmp_path)
    rewrite(p, lambda it: [x.update(dry=True) for x in it])
    items = D.load_manifest(p)
    ds = D.MixDataset(items, "train", recipe())
    rep = D.audit_mixes(ds, count=48)
    assert rep["problems"] == []
    assert rep["sum_db_worst"] < -80 and rep["peak_max"] <= 0.981
    mix, y = ds[0]
    assert mix.shape == (2, SR) and y.shape == (4, 2, SR) and mix.dtype == np.float32 and y.dtype == np.float32


def test_stem_absence_tracks_the_recipe(tmp_path):
    items = D.load_manifest(manifest(tmp_path))
    ds = D.MixDataset(items, "train", recipe(drop=(0.5, 0.0, 0.0, 0.0)))
    share = D.audit_mixes(ds, count=120)["stem_present_share"]
    assert 0.35 < share["drums"] < 0.65 and share["bass"] == 1.0


def test_examples_come_only_from_their_split(tmp_path):
    items = D.load_manifest(manifest(tmp_path))
    ds = D.MixDataset(items, "val", recipe())
    assert all(it["split"] == "val" for p in ds.pools.values() for it in p)
    with pytest.raises(D.DataError):
        D.MixDataset(items, "test", recipe())


def test_beat_locked_mixes_only_in_the_last_tenth_and_land_on_bars(tmp_path):
    bar = int(SR * 2.0)
    p = manifest(tmp_path)
    rewrite(p, lambda it: [x.update(bpm=120.0, bar_frames=bar) for x in it if x["stem"] != "vocals"])   # real vocals carry no tempo
    items = D.load_manifest(p)
    ds = D.MixDataset(items, "train", recipe(locked_p=1.0, drop=(0, 0, 0, 0)), total_examples=100)
    starts = []
    real = D._read
    D._read = lambda it, start, n: (starts.append(start), real(it, start, n))[1]
    try:
        ds[50]
        assert any(s % bar for s in starts)              # random offsets before the last tenth
        starts.clear()
        ds[95]
        on_bar = [s for s in starts if s % bar == 0]
        assert len(starts) == 4 and len(on_bar) >= 3 and len(set(on_bar)) == 1   # three instruments locked, the vocal free
    finally:
        D._read = real


def test_data_gate_command(tmp_path, capsys):
    assert D.main([str(manifest(tmp_path))]) == 0
    assert '"problems": []' in capsys.readouterr().out
    assert D.audited(tmp_path / "manifest.json")
    rewrite(tmp_path / "manifest.json", lambda it: it[0].update(extra="changed"))
    assert not D.audited(tmp_path / "manifest.json")


def test_training_command_needs_the_data_gate(tmp_path):
    m = manifest(tmp_path)
    g = tmp_path / "gates.json"
    g.write_text("{}")
    with pytest.raises(SystemExit, match="data gate"):
        T.main([str(m), str(tmp_path / "run"), "--budget-hours", "1", "--gates", str(g)])


# ------------------------------------------------------------------ training: resume, gates, budget
def tiny_cfg(**kw):
    base = dict(examples=12, batch=2, workers=0, val_every=4, val_examples=1, ckpt_minutes=1e9,
                model=TINY.to_dict(), recipe=T.asdict(recipe()))
    return T.TrainConfig(**{**base, **kw})


def same_state(a, b):
    return all(torch.equal(a[k], b[k]) for k in a)


def test_resume_is_exactly_the_same_run(tmp_path):
    m = manifest(tmp_path)
    cfg = tiny_cfg()
    T.train(cfg, m, tmp_path / "straight", device="cpu")
    T.train(cfg, m, tmp_path / "killed", device="cpu", stop_after=3)
    assert not (tmp_path / "killed" / "weights.pt").exists()
    T.train(cfg, m, tmp_path / "killed", device="cpu")
    a = torch.load(tmp_path / "straight" / "latest.pt", weights_only=True)
    b = torch.load(tmp_path / "killed" / "latest.pt", weights_only=True)
    assert a["step"] == b["step"] == 6
    assert same_state(a["model"], b["model"]) and same_state(a["ema"], b["ema"])
    assert a["optimizer"]["state"][0]["step"] == b["optimizer"]["state"][0]["step"]
    lines = [json.loads(x)["step"] for x in (tmp_path / "killed" / "history.jsonl").read_text().splitlines()]
    assert lines == list(range(1, 7))


def test_damaged_checkpoint_falls_back_to_the_older_one(tmp_path):
    m = manifest(tmp_path)
    cfg = tiny_cfg()
    out = tmp_path / "run"
    T.train(cfg, m, out, device="cpu", stop_after=1)
    T.train(cfg, m, out, device="cpu", stop_after=2)
    (out / "latest.pt").write_bytes(b"cut short")
    assert T.load_latest(out)["step"] == 1


def test_resume_refuses_other_data_or_settings(tmp_path):
    m = manifest(tmp_path)
    cfg = tiny_cfg()
    out = tmp_path / "run"
    T.train(cfg, m, out, device="cpu", stop_after=1)
    with pytest.raises(ValueError, match="settings"):
        T.train(tiny_cfg(lr=1e-4), m, out, device="cpu")
    rewrite(m, lambda it: it[0].update(extra="x"))
    with pytest.raises(ValueError, match="manifest"):
        T.train(cfg, m, out, device="cpu")


def test_no_way_to_load_outside_weights():
    src = Path(T.__file__).read_text()
    assert "--init" not in src and "pretrained" not in src and "strict=False" not in src


def test_spot_notice_saves_and_leaves(tmp_path, monkeypatch):
    m = manifest(tmp_path)
    real = T.loss_fn
    calls = []

    def loss(*a):
        calls.append(1)
        if len(calls) == 2:
            signal.raise_signal(signal.SIGTERM)
        return real(*a)
    monkeypatch.setattr(T, "loss_fn", loss)
    old = signal.getsignal(signal.SIGTERM)
    try:
        rec = T.train(tiny_cfg(), m, tmp_path / "run", device="cpu")
    finally:
        signal.signal(signal.SIGTERM, old)
    assert rec["stopped"] == "spot notice" and rec["step"] == 2
    assert T.load_latest(tmp_path / "run")["step"] == 2


def test_failed_gate_stops_and_never_restarts(tmp_path):
    m = manifest(tmp_path)
    rec = T.train(tiny_cfg(), m, tmp_path / "run", device="cpu", gates={"4": {"drums": 99.0}})
    assert rec["stopped"].startswith("gate failed") and rec["step"] == 4
    assert not (tmp_path / "run" / "weights.pt").exists() and (tmp_path / "run" / "weights_partial.pt").exists()
    assert (tmp_path / "run" / "GATE_FAILED.json").exists()
    with pytest.raises(RuntimeError, match="failed a gate"):      # rerunning the command can't walk past it
        T.train(tiny_cfg(), m, tmp_path / "run", device="cpu", gates={"4": {"drums": 99.0}})


def test_gate_reads_nan_and_missing_as_failures():
    assert T.gate_failures({"1": {"drums": 1.0}}, 1, {"drums": float("nan")}, set())
    assert T.gate_failures({"1": {"drums": 1.0}}, 1, {}, set())
    assert not T.gate_failures({"1": {"drums": 1.0}}, 1, {"drums": 2.0}, set())


def test_gates_are_required_on_the_command_line():
    with pytest.raises(SystemExit):
        T.main(["m.json", "out", "--budget-hours", "1"])


def test_bad_data_stops_a_fresh_run_before_any_training(tmp_path):
    m = manifest(tmp_path)
    items = json.loads(m.read_text())
    x, _ = sf.read(tmp_path / items[0]["path"], dtype="float32")
    sf.write(tmp_path / items[0]["path"], x, 22050, subtype="FLOAT")
    with pytest.raises(D.DataError):
        T.train(tiny_cfg(), m, tmp_path / "run", device="cpu")
    assert not (tmp_path / "run" / "latest.pt").exists()


def test_budget_counts_wall_time_across_processes(tmp_path):
    m = manifest(tmp_path)
    out = tmp_path / "run"
    T.train(tiny_cfg(), m, out, device="cpu", stop_after=1)
    spent = T.spent_seconds(out)
    assert spent > 0
    rec = T.train(tiny_cfg(), m, out, device="cpu", budget_hours=spent / 3600)      # used up already: one more step, then stop
    assert rec["stopped"] == "budget reached" and rec["step"] == 2 and T.spent_seconds(out) > spent


def test_a_different_worker_count_can_still_resume():
    a, b = T.asdict(tiny_cfg()), T.asdict(tiny_cfg(workers=8))
    assert T.same_settings(a, b) and not T.same_settings(a, T.asdict(tiny_cfg(lr=1e-4)))


def test_infinite_gradient_stops_before_the_optimizer_step(tmp_path, monkeypatch):
    m = manifest(tmp_path)
    out = tmp_path / "run"
    T.train(tiny_cfg(), m, out, device="cpu", stop_after=1)
    monkeypatch.setattr(T.torch.nn.utils, "clip_grad_norm_", lambda *a: torch.tensor(float("inf")))
    with pytest.raises(FloatingPointError, match="gradient"):
        T.train(tiny_cfg(), m, out, device="cpu")
    state = T.load_latest(out)
    assert state["step"] == 1 and all(torch.isfinite(v).all() for v in state["model"].values())


def test_budget_limit_stops_the_run(tmp_path):
    rec = T.train(tiny_cfg(), manifest(tmp_path), tmp_path / "run", device="cpu", budget_hours=1e-9)
    assert rec["stopped"] == "budget reached" and rec["step"] == 1


def test_non_finite_loss_stops_and_keeps_the_checkpoint(tmp_path, monkeypatch):
    m = manifest(tmp_path)
    out = tmp_path / "run"
    T.train(tiny_cfg(), m, out, device="cpu", stop_after=1)
    monkeypatch.setattr(T, "loss_fn", lambda *a: torch.tensor(float("nan")))
    before = T.spent_seconds(out)
    with pytest.raises(FloatingPointError):
        T.train(tiny_cfg(), m, out, device="cpu")
    assert T.load_latest(out)["step"] == 1 and T.spent_seconds(out) > before   # a crash is still paid time


def test_averaged_weights_leave_the_random_start_quickly(tmp_path):
    """Regression: with a fixed 0.999, 67% of the average was still the starting weights after 400 steps, so readings showed nothing."""
    m = manifest(tmp_path)
    out = tmp_path / "run"
    T.train(tiny_cfg(), m, out, device="cpu", stop_after=6)
    ck = T.load_latest(out)
    torch.manual_seed(1)
    start = Separator(TINY).state_dict()
    name = "paths.0.projs.0.weight"
    moved = (ck["model"][name] - start[name]).norm()
    assert (ck["ema"][name] - start[name]).norm() > 0.3 * moved


def test_learning_rate_is_a_pure_function_of_step():
    cfg = T.TrainConfig(examples=1000, batch=1)
    assert T.lr_at(0, cfg) == pytest.approx(cfg.lr)
    assert T.lr_at(1000, cfg) == pytest.approx(cfg.lr_end)
    assert T.lr_at(0, cfg) > T.lr_at(500, cfg) > T.lr_at(1000, cfg)


# ------------------------------------------------------------------ inference and the engine's files
def weights_file(tmp_path):
    p = tmp_path / "weights.pt"
    torch.manual_seed(2)
    m = Separator(TINY)
    torch.save({"state": m.state_dict(), "model": TINY.to_dict(),
                "provenance": {"trained_from_scratch": True, "manifest_sha256": "abc", "code_commit": "x", "steps": 1, "seed": 1}}, p)
    return p


def song(tmp_path, seconds=13.0):
    x = (0.2 * np.random.default_rng(0).standard_normal((int(seconds * SR), 2))).astype(np.float32)
    p = tmp_path / "song.wav"
    sf.write(p, x, SR, subtype="FLOAT")
    return p, x


@pytest.mark.parametrize("seconds", [0.2, 5.5, 13.0])
def test_inference_writes_the_four_files_and_they_sum_to_the_song(tmp_path, seconds):
    p, x = song(tmp_path, seconds)
    out = I.separate(p, tmp_path / "out", weights=weights_file(tmp_path), device="cpu", log=lambda s: None)
    assert set(out) == set(STEMS)
    total = 0
    for s in STEMS:
        y, sr = sf.read(out[s], dtype="float32")
        assert sr == SR and y.shape == x.shape
        total = total + y
    resid = 10 * np.log10(np.mean((total - x) ** 2) / np.mean(x ** 2))
    assert resid < -70


def test_inference_is_chunk_seamless_for_equal_shares(tmp_path):
    """With an untrained, equal-share model each stem must be exactly a quarter of the song: any seam would show."""
    p, x = song(tmp_path, 30.0)
    torch.manual_seed(0)
    m = Separator(TINY).eval()
    got = []
    I.separate_array(m, x, lambda y: got.append(y.copy()))
    y = np.concatenate(got, axis=1)
    assert y.shape == (4, len(x), 2)
    assert 10 * np.log10(np.mean((y[0] - x / 4) ** 2) / np.mean((x / 4) ** 2)) < -60


def test_inference_is_safe_to_repeat_and_leaves_no_partial_files(tmp_path, monkeypatch):
    p, _ = song(tmp_path, 1.0)
    w = weights_file(tmp_path)
    out = I.separate(p, tmp_path / "o", weights=w, device="cpu", log=lambda s: None)
    stamp = out["drums"].stat().st_mtime_ns
    I.separate(p, tmp_path / "o", weights=w, device="cpu", log=lambda s: None)
    assert out["drums"].stat().st_mtime_ns == stamp
    other = tmp_path / "other"                            # new weights must make new stems, or a gate would judge the old ones
    other.mkdir()
    w2 = weights_file(other)
    state = torch.load(w2, weights_only=True)
    state["provenance"]["steps"] = 2
    torch.save(state, w2)
    I.separate(p, tmp_path / "o", weights=w2, device="cpu", log=lambda s: None)
    assert out["drums"].stat().st_mtime_ns != stamp

    def boom(*a, **k):
        raise RuntimeError("killed")
    monkeypatch.setattr(I, "separate_array", boom)
    with pytest.raises(RuntimeError):
        I.separate(p, tmp_path / "o2", weights=w, device="cpu", log=lambda s: None)
    assert not list((tmp_path / "o2").glob("*.wav")) and not list((tmp_path / "o2").glob("*.part"))


def test_weights_missing_or_without_our_record_are_refused(tmp_path):
    with pytest.raises(OwnStemsError, match="not found"):
        I.load_weights(tmp_path / "none.pt")
    p = tmp_path / "other.pt"
    torch.save({"state": Separator(TINY).state_dict(), "model": TINY.to_dict()}, p)
    with pytest.raises(OwnStemsError, match="refused"):
        I.load_weights(p)


def test_engine_finds_the_files_through_the_backend_setting(tmp_path, monkeypatch):
    from djai.lean.analyze import STEMS as ENGINE_STEMS
    from djai.lean.analyze import separate as engine_separate
    from djai.lean.web import stems as W
    assert set(ENGINE_STEMS) == set(STEMS)
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "own")
    assert W.backend() is W.own
    p, _ = song(tmp_path, 1.0)
    monkeypatch.setenv("DJAI_OWN_STEM_WEIGHTS", str(weights_file(tmp_path)))
    monkeypatch.setattr(I.torch.cuda, "is_available", lambda: False)
    r = W.own(p, tmp_path / "track", 1.0, log=lambda s: None, progress=lambda f: None)
    assert r == {"stems": "own", "mvsep_dir": None}
    found = engine_separate(p, tmp_path / "track")        # must not start Demucs: it finds ours
    assert all(v.parent.name == "own" for v in found.values())


def test_engine_cannot_mix_two_separators_sets(tmp_path):
    from djai.lean.web import stems as W
    (tmp_path / "t" / "stems" / "htdemucs" / "song").mkdir(parents=True)
    with pytest.raises(OwnStemsError, match="another separator"):
        W.own(tmp_path / "x.wav", tmp_path / "t", 1.0, log=lambda s: None, progress=lambda f: None)


def test_own_is_never_the_default(monkeypatch):
    from djai.lean.web import stems as W
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    assert W.backend() is not W.own


# ------------------------------------------------------------------ dependencies and memory
def test_only_listed_tools_are_imported():
    """Owner's rule: no third-party model code. Anything new here must be listed in docs/OWN-STEMS-PLAN.md and flagged to him."""
    allowed = {"numpy", "scipy", "soundfile", "soxr", "torch"} | set(sys.stdlib_module_names)
    root = Path(I.__file__).parent
    for f in root.glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for name in names:
                assert name.split(".")[0] in allowed, f"{f.name} imports {name}"


PEAK = """
import ctypes, sys, numpy as np, soundfile as sf, torch
torch.set_num_threads(1)
from djai.lean.stems_own import infer as I
def peak_mb():
    if sys.platform != "win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    from ctypes import wintypes
    class C(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(k, ctypes.c_size_t) for k in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    c = C(); c.cb = ctypes.sizeof(C)
    k, api = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    api.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(C), wintypes.DWORD]
    assert api.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.PeakWorkingSetSize / 1e6
I.separate(sys.argv[1], sys.argv[2], weights=sys.argv[3], device="cpu", log=lambda s: None)
print(peak_mb())
"""


def test_inference_memory_does_not_grow_with_the_output(tmp_path):
    """Stems go to disk as they finish. A 90 s longer song adds its own decoded audio (32 MB), and four stems held in memory
    would add 127 MB more."""
    w = weights_file(tmp_path)
    peaks = []
    for seconds in (30.0, 120.0):
        d = tmp_path / f"s{int(seconds)}"
        d.mkdir()
        p, _ = song(d, seconds)
        r = subprocess.run([sys.executable, "-c", textwrap.dedent(PEAK), str(p), str(d / "o"), str(w)],
                           capture_output=True, text=True, check=True)
        peaks.append(float(r.stdout.strip().splitlines()[-1]))
    assert peaks[0] > 50 and peaks[1] - peaks[0] < 90, peaks      # a failed reading would otherwise pass as 0 and 0


# ------------------------------------------------------------------ our renderer and the pass gate
def midi_bytes():
    def vlq(n):
        out = [n & 0x7F]
        while n > 0x7F:
            n >>= 7
            out.insert(0, (n & 0x7F) | 0x80)
        return bytes(out)
    track = (vlq(0) + b"\xff\x51\x03\x07\xa1\x20"             # 500000 us per beat
             + vlq(0) + b"\x90\x24\x64"                        # kick at 0
             + vlq(96) + b"\x80\x24\x00"                       # off at half a beat
             + vlq(96) + b"\x90\x26\x50"                       # snare at one beat, running status next
             + vlq(96) + b"\x26\x00"
             + vlq(0) + b"\xff\x2f\x00")
    return b"MThd" + (6).to_bytes(4, "big") + b"\x00\x00\x00\x01\x00\xc0" + b"MTrk" + len(track).to_bytes(4, "big") + track


def test_midi_reader_follows_tempo_and_running_status(tmp_path):
    from djai.lean.stems_own import render as R
    p = tmp_path / "x.mid"
    p.write_bytes(midi_bytes())
    notes = R.read_midi(p)
    assert [(round(a, 3), round(b, 3), c, d) for a, b, c, d in notes] == [(0.0, 0.25, 36, 100), (0.5, 0.25, 38, 80)]
    p.write_bytes(b"not midi")
    with pytest.raises(ValueError):
        R.read_midi(p)


def test_midi_tempo_change_moves_later_notes(tmp_path):
    from djai.lean.stems_own import render as R
    b = midi_bytes()
    two = (b"\x00\xff\x51\x03\x07\xa1\x20" + b"\x00\x90\x24\x64" + b"\x81\x40\xff\x51\x03\x03\xd0\x90"
           + b"\x81\x40\x90\x26\x50" + b"\x60\x26\x00" + b"\x00\xff\x2f\x00")
    p = tmp_path / "t.mid"
    p.write_bytes(b[:18] + len(two).to_bytes(4, "big") + two)
    assert [round(n[0], 3) for n in R.read_midi(p)] == [0.0, 0.75]   # one beat at 0.5 s per beat, one at 0.25 s


def test_midi_drums_keep_their_attribution(tmp_path):
    from djai.lean.stems_own import render as R
    (tmp_path / "perf").mkdir()
    (tmp_path / "perf" / "a.mid").write_bytes(midi_bytes())
    items = R.build_midi_drums(tmp_path / "o", [tmp_path / "perf" / "a.mid"], 1, "train", "Groove MIDI, Google", "https://example.test")
    assert items[0]["licence"] == "CC-BY-4.0" and items[0]["attribution"] and items[0]["stem"] == "drums"
    assert sf.info(tmp_path / "o" / items[0]["path"]).samplerate == SR


def test_drums_land_where_the_midi_says():
    from djai.lean.stems_own import render as R
    rng = np.random.default_rng(0)
    click = np.ones(100, np.float32)
    x = R.render_drums([(0.5, 0.1, 36, 127), (1.0, 0.1, 38, 127), (9.0, 0.1, 36, 127), (0.2, 0.1, 99, 127)],
                       {"kick": [click], "snare": [click]}, rng, 2.0)
    hits = np.flatnonzero(np.abs(x).sum(axis=1) > 0)
    assert hits[0] == int(0.5 * SR) and hits[100] == int(1.0 * SR) and len(hits) == 200


def test_rendered_song_is_clean_stems_on_one_grid(tmp_path):
    from djai.lean.stems_own import render as R
    a, b = (R.random_song(np.random.default_rng(3), bars=4) for _ in range(2))
    for s in ("drums", "bass", "other"):
        assert np.array_equal(a[s], b[s]) and a[s].shape[1] == 2 and np.abs(a[s]).max() > 1e-3 and np.isfinite(a[s]).all()
        assert len(a[s]) == len(a["drums"])
    assert abs(a["bar_frames"] - 4 * 60 / a["bpm"] * SR) < 1
    R.build_pool(tmp_path / "t", 1, 5, "train")
    R.build_pool(tmp_path / "v", 1, 5, "val")
    assert not np.array_equal(sf.read(tmp_path / "t" / "train_5_0000_bass.flac")[0][:9999],     # a split never repeats another
                              sf.read(tmp_path / "v" / "val_5_0000_bass.flac")[0][:9999])
    written = R._write(tmp_path / "dc.flac", np.ones((1000, 2), np.float32) + np.random.default_rng(0).standard_normal((1000, 2)) * 0.1)
    assert abs(written.mean()) < 1e-6                                 # the data gate refuses DC offset, so the renderer must not make it
    items = R.build_pool(tmp_path, 1, 5, "val")
    assert {i["stem"] for i in items} == {"drums", "bass", "other"} and {i["licence"] for i in items} == {"own-code"}
    assert all(i["bpm"] and i["dry"] for i in items)
    (tmp_path / "m.json").write_text(json.dumps(items))
    assert D.audit_files(D.load_manifest(tmp_path / "m.json")) == []


def test_kit_uses_only_cc0_entries(tmp_path):
    from djai.lean.stems_own import render as R
    (tmp_path / "kick").mkdir()
    sf.write(tmp_path / "kick" / "ok.wav", np.ones((100, 2), np.float32) * 0.1, SR)
    sf.write(tmp_path / "kick" / "no.wav", np.ones((100, 2), np.float32) * 0.1, SR)
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": [
        {"path": "kick/ok.wav", "category": "kick", "license": "CC0-1.0"},
        {"path": "kick/no.wav", "category": "kick", "license": "CC-BY-NC-4.0"}]}))
    kit, used = R.load_kit(tmp_path, np.random.default_rng(0))
    assert used == ["kick/ok.wav"] and "snare" in kit                # classes the library lacks still sound
    assert len(kit["kick"]) == 1 and kit["kick"][0].max() == pytest.approx(0.1, abs=1e-3)


def test_pass_gate_needs_both_judge_and_known_stems():
    from djai.lean.stems_own.evaluate import decide
    good = {"a": {"drums": 16.0, "vocals": 16.0, "melody": 16.0}}
    assert decide({"x": {"score": 8.0}}, good)["passed"]
    assert not decide({"x": {"score": 7.99}}, good)["passed"]
    assert not decide({"x": {"score": 9.0}}, {"a": {**good["a"], "melody": 14.9}})["passed"]
    assert decide({"x": {"score": 9.0}, "y": {"score": 7.0}}, good)["songs_at_8"] == 1


def test_held_out_set_is_fixed_and_real_songs_exist_in_it():
    spec = json.loads((Path(__file__).parents[1] / "tools" / "qa" / "ownstems" / "heldout.json").read_text())
    assert len(spec["songs"]) == 13 and len(spec["known"]) == 4
    assert not {"03", "07", "08", "10", "15", "19", "20"} & set(spec["songs"])      # Arabic stays out of this build's gates
