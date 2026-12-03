"""CPU tests: tiny model, synthetic stems, no network. Run: python -m pytest tools/stemtrain/own3/test_own3.py -q"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import torch
import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.stemtrain.own3 import data as D  # noqa: E402
from tools.stemtrain.own3 import losses as LO  # noqa: E402
from tools.stemtrain.own3 import train as T  # noqa: E402

CHUNK = 8192            # samples; the tiny model is fine with any length >= n_fft


def cfg(**kw):
    c = yaml.safe_load((T.CONFIGS / "f1.yaml").read_text())
    c.update(chunk_s=CHUNK / T.RATE, batch=2, steps=40, save_every=2, val_every=0, lr_head=3e-3, lr_trunk=1e-3, ema=0.9)
    c.update(kw)
    return c


@pytest.fixture(scope="module")
def synth_root(tmp_path_factory):
    """A licence-safe root with synthetic stems for EVERY index track (tune and held-out), written where the index says."""
    root = tmp_path_factory.mktemp("ls")
    rng = np.random.default_rng(0)
    for e in D.LS.load_index():
        for f in e["files"]:
            p = root / f["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                t = np.arange(CHUNK * 3) / 44100
                tone = 0.2 * np.sin(2 * np.pi * rng.uniform(100, 2000) * t)
                x = (tone + 0.02 * rng.standard_normal(len(t)))[:, None].repeat(2, 1).astype(np.float32)
                sf.write(str(p), x, 44100, subtype="FLOAT", format="WAV")
    return root


def make_dataset(root, drums=None, teacher=None, probs=None, length=64, seed=0, start=0, chunk=CHUNK):
    tracks = D.Tracks(root)
    return D.Own3Data(tracks, drums, teacher, chunk, length, seed,
                      probs or {"real_remix": 1, "real_plain": 1, "drums_remix": 1, "teacher": 1}, start=start)


def teacher_dir(tmp, n=2):
    for i in range(n):
        d = tmp / "teacher" / f"mix{i}"
        d.mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(i)
        r, v = (0.1 * rng.standard_normal((CHUNK * 2, 2)).astype(np.float32) for _ in range(2))
        m = 0.1 * rng.standard_normal((CHUNK * 2, 2)).astype(np.float32)
        for k, x in (("mix", r + v + m), ("rhythm", r), ("vocals", v)):
            sf.write(str(d / f"{k}.wav"), x, 44100, subtype="FLOAT")
    return tmp / "teacher"


def drums_dir(tmp):
    d = tmp / "drums"
    d.mkdir(exist_ok=True)
    sf.write(str(d / "kit_a.wav"), 0.3 * np.random.default_rng(5).standard_normal((CHUNK * 2, 2)).astype(np.float32), 44100, subtype="FLOAT")
    return d


# --------------------------------------------------------------------------- held-out never trains
def test_split_is_fifteen_fifteen_or_stricter():
    held, tune = D.heldout_ids(), {e["id"] for e in D.tune_entries()}
    assert len(held) >= 15 and held.isdisjoint(tune) and len(tune) > 0
    # all 15 of the project's held-out tracks (stems_split) are in the guard
    sides = D.split_sides()
    assert {t for t, s in sides.items() if s == "held-out"} <= held


def test_heldout_tracks_never_enter_training_set(synth_root, tmp_path):
    ds = make_dataset(synth_root, drums_dir(tmp_path), teacher_dir(tmp_path), length=300)
    for i in range(len(ds)):
        ds[i]
    assert ds.seen and ds.seen.isdisjoint(D.heldout_ids())
    assert set(ds.ids).isdisjoint(D.heldout_ids())


def test_tracks_refuses_a_heldout_entry(synth_root):
    bad = next(e for e in D.LS.load_index() if e["id"] in D.heldout_ids())
    with pytest.raises(SystemExit, match="held-out"):
        D.Tracks(synth_root, [bad])
    t = D.Tracks(synth_root)
    with pytest.raises(SystemExit, match="held-out"):
        t.get(bad["id"])


def test_teacher_or_drums_dir_naming_a_heldout_track_is_refused(synth_root, tmp_path):
    bad = sorted(D.heldout_ids())[0]
    (tmp_path / "teacher" / bad).mkdir(parents=True)
    with pytest.raises(SystemExit, match="held-out"):
        make_dataset(synth_root, None, tmp_path / "teacher")


def test_restricted_sets_are_refused(tmp_path):
    with pytest.raises(SystemExit):
        D.Tracks(tmp_path / "musdb18hq")


def test_targets_sum_to_mix_and_are_deterministic(synth_root, tmp_path):
    ds = make_dataset(synth_root, drums_dir(tmp_path), teacher_dir(tmp_path))
    for i in range(12):
        mix, st, w, mask = ds[i]
        assert st.shape == (4, 2, CHUNK) and mix.shape == (2, CHUNK) and mask.shape == (5,)
        assert torch.allclose(st.sum(0), mix, atol=1e-5)
        assert float(mix.abs().max()) <= 0.99 + 1e-6
    assert torch.equal(ds[3][0], ds[3][0])
    shifted = make_dataset(synth_root, drums_dir(tmp_path), teacher_dir(tmp_path), start=3)
    assert torch.equal(shifted[0][0], ds[3][0])          # a resumed run continues the data order


# --------------------------------------------------------------------------- losses
def test_loss_zero_for_perfect_and_weights_apply():
    ref = torch.randn(2, 4, 2, 4096) * 0.1                  # drums, bass, vocals, melody
    mix = ref.sum(1)
    l, parts = LO.total_loss(ref[:, :3], mix, ref)
    assert float(l) < 1e-5 and set(parts) == {"loss_drums", "loss_bass", "loss_vocals", "loss_melody", "loss_rhythm"}
    bad = ref[:, :3] + 0.1
    lw, _ = LO.total_loss(bad, mix, ref, torch.tensor([1.0, 0.0]))
    l1, _ = LO.total_loss(bad[:1], mix[:1], ref[:1])
    assert float(lw) == pytest.approx(float(l1), rel=1e-4)


def test_rhythm_sum_term_and_mask():
    ref = torch.randn(1, 4, 2, 4096) * 0.1
    mix = ref.sum(1)
    swap = ref[:, :3].clone()
    swap[:, 0], swap[:, 1] = ref[:, 1], ref[:, 0]          # drums and bass swapped: per-stem wrong, rhythm sum right
    _, p = LO.total_loss(swap, mix, ref)
    assert p["loss_rhythm"] < 1e-5 < p["loss_drums"]
    # a teacher item with only a rhythm label: drums/bass masked, rhythm supervised
    mask = torch.tensor([[0, 0, 1, 1, 1.0]])
    _, p2 = LO.total_loss(swap, mix, ref, mask=mask)
    assert p2["loss_drums"] == 0.0 and p2["loss_bass"] == 0.0


def test_sdr_of_a_silent_reference_is_none():
    assert LO.sdr(torch.zeros(2, 100), torch.ones(2, 100)) is None


# --------------------------------------------------------------------------- training
def test_one_step_reduces_loss_on_a_fixed_batch(synth_root, tmp_path):
    torch.manual_seed(0)
    model = T.tiny_model(0)
    T.set_trainable(model, 0)
    opt = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=3e-3)
    mix, st, w, mk = (torch.stack(x) for x in zip(*[make_dataset(synth_root)[i] for i in range(2)]))
    losses = []
    for _ in range(6):
        loss, _ = LO.total_loss(model(mix), mix, st, w, mk)
        loss.backward(); opt.step(); opt.zero_grad()
        losses.append(float(loss.detach()))
    assert losses[-1] < losses[0]


def test_f1_freezes_trunk_and_f2_unfreezes_last_layers():
    m = T.tiny_model(0)
    heads, trunk = T.set_trainable(m, 0)
    assert heads and not trunk
    assert all("mask_estimators" in n for n, p in m.named_parameters() if p.requires_grad)
    m2 = T.tiny_model(0)
    h2, t2 = T.set_trainable(m2, 1)
    names = [n for n, p in m2.named_parameters() if p.requires_grad and "mask_estimators" not in n]
    assert t2 and all(n.startswith("layers.2.") or n.startswith("final_norm") for n in names)


def run_train(synth_root, out, tmp_path, **kw):
    c = kw.pop("cfg", cfg())
    dd = drums_dir(tmp_path)
    fn = lambda start, n, seed: make_dataset(synth_root, dd, None, {"real_remix": 1, "real_plain": 1, "drums_remix": 1},  # noqa: E731
                                             length=n, seed=seed, start=start)
    model = kw.pop("model", T.tiny_model(0))
    return T.run(c, model, tmp_path, out, dataset_fn=fn, workers=0, device="cpu", **kw), model


def test_f1_run_trains_only_heads_and_logs(synth_root, tmp_path):
    out = tmp_path / "f1"
    m = T.tiny_model(0)
    trunk_before = {n: p.clone() for n, p in m.named_parameters() if "mask_estimators" not in n}
    heads_before = {n: p.clone() for n, p in m.named_parameters() if "mask_estimators" in n}
    s, m = run_train(synth_root, out, tmp_path, max_usd=10, max_steps=20, seed=0, model=m)
    assert s["step"] == 20 and s["mean_last5"] < s["mean_first5"]
    assert all(torch.equal(p, trunk_before[n]) for n, p in m.named_parameters() if n in trunk_before)
    assert any(not torch.equal(p, heads_before[n]) for n, p in m.named_parameters() if n in heads_before)
    rows = [json.loads(l) for l in (out / "metrics.jsonl").read_text().splitlines()]
    assert rows and {"step", "loss", "usd"} <= set(rows[-1])
    assert (out / "last.pt").exists() and (out / "summary.json").exists()
    payload = torch.load(out / "last.pt", weights_only=True)
    assert payload["meta"]["stage"] == "F1" and payload["state_dict"]


def test_resume_continues_from_the_last_checkpoint(synth_root, tmp_path):
    c = cfg(save_every=5)
    a, _ = run_train(synth_root, tmp_path / "a", tmp_path, max_usd=10, max_steps=10, seed=1, cfg=c)       # straight 10 steps
    b1, _ = run_train(synth_root, tmp_path / "b", tmp_path, max_usd=10, max_steps=5, seed=1, cfg=c)
    assert b1["step"] == 5 and b1["dispatches"] == 1
    b2, m2 = run_train(synth_root, tmp_path / "b", tmp_path, max_usd=10, max_steps=5, seed=1, cfg=c, model=T.tiny_model(0))
    assert b2["step"] == 10 and b2["dispatches"] == 2 and b2["steps_this_run"] == 5
    sa = torch.load(tmp_path / "a" / "last.pt", weights_only=True)["state_dict"]
    sb = torch.load(tmp_path / "b" / "last.pt", weights_only=True)["state_dict"]
    assert all(torch.allclose(sa[k], sb[k], atol=1e-6) for k in sa)          # same data order, same weights


def test_budget_stops_the_run_and_saves(synth_root, tmp_path):
    t = {"now": 0.0}

    def clock():
        t["now"] += 36.0           # each call = 36 s; US$1/h => 0.01 per call
        return t["now"]
    s, _ = run_train(synth_root, tmp_path / "bud", tmp_path, max_usd=0.05, usd_per_hour=1.0, seed=0, clock=clock,
                     cfg=cfg(steps=1000))
    assert "budget" in s["stopped"] and 0 < s["step"] < 20 and s["spent_usd_estimate"] >= 0.05
    assert (tmp_path / "bud" / T.STATE).exists()
    assert (tmp_path / "bud" / "last.pt").exists()


def test_budget_carries_over_a_resume(synth_root, tmp_path):
    t = {"now": 0.0}

    def clock():
        t["now"] += 36.0
        return t["now"]
    out = tmp_path / "carry"
    s1, _ = run_train(synth_root, out, tmp_path, max_usd=0.05, usd_per_hour=1.0, clock=clock, cfg=cfg(steps=1000))
    s2, _ = run_train(synth_root, out, tmp_path, max_usd=0.05, usd_per_hour=1.0, clock=clock, cfg=cfg(steps=1000),
                      model=T.tiny_model(0))
    assert s2["steps_this_run"] == 0 and "budget" in s2["stopped"]            # already spent: stops at once


def test_wall_clock_stop(synth_root, tmp_path):
    t = {"now": 0.0}

    def clock():
        t["now"] += 10.0
        return t["now"]
    s, _ = run_train(synth_root, tmp_path / "wc", tmp_path, max_usd=100, max_seconds=60, clock=clock, cfg=cfg(steps=1000))
    assert "wall-clock" in s["stopped"] and s["step"] < 10


def test_stop_rule():
    v = lambda r, o: {"sdr_score": r, "sdr_vocals": o}  # noqa: E731
    assert T.stop_rule([v(5, 9), v(6, 9), v(5.5, 9), v(5.4, 9)], 2, 0.2)
    assert T.stop_rule([v(5, 9), v(6, 8.5)], 2, 0.2)
    assert T.stop_rule([v(5, 9), v(6, 9)], 2, 0.2) is None


needs_s = pytest.mark.skipif(__import__("importlib").util.find_spec("djai.lean.stems_sonobolt") is None,
                             reason="reloading a checkpoint needs djai.lean.stems_sonobolt (PR #329, 3-head version)")


@needs_s
def test_cli_end_to_end_tiny(synth_root, tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    (data / "licence-safe").symlink_to(synth_root)
    c = tmp_path / "f1.yaml"
    c.write_text(yaml.safe_dump(cfg(steps=6)))
    out = tmp_path / "out"
    T.main(["--stage", "F1", "--init", "tiny", "--data", str(data), "--out", str(out), "--max-usd", "5", "--max-steps", "4",
            "--seed", "3", "--config", str(c), "--val", "tune-holdout", "--workers", "0", "--chunk-s", str(CHUNK / 44100)])
    s = json.loads((out / "summary.json").read_text())
    assert (out / "best.pt").exists()
    assert s["step"] == 4 and s["validations"]                    # validation ran on the tune hold-out tracks
    # the next stage starts from this stage's last.pt
    c2 = tmp_path / "f2.yaml"
    c2.write_text(yaml.safe_dump(cfg(stage="F2", steps=6, unfreeze_layers=1, torch_checkpoint=True)))
    out2 = tmp_path / "out2"
    T.main(["--stage", "F2", "--init", str(out / "last.pt"), "--data", str(data), "--out", str(out2),
            "--max-usd", "5", "--max-steps", "2", "--config", str(c2), "--val", "none", "--workers", "0",
            "--chunk-s", str(CHUNK / 44100)])
    assert json.loads((out2 / "summary.json").read_text())["step"] == 2


def test_d1_requires_teacher_data(synth_root, tmp_path):
    data = tmp_path / "d"
    data.mkdir()
    with pytest.raises(SystemExit, match="teacher"):
        T.main(["--stage", "D1", "--init", "tiny", "--data", str(data), "--out", str(tmp_path / "o"), "--max-usd", "1"])


def test_val_split_is_tune_only_fixed_and_disjoint_from_training():
    train, val = D.val_split()
    ids = lambda es: {e["id"] for e in es}  # noqa: E731
    assert len(val) == 3 and ids(train).isdisjoint(ids(val))
    assert (ids(train) | ids(val)) == {e["id"] for e in D.tune_entries()}
    assert ids(val).isdisjoint(D.heldout_ids()) and ids(train).isdisjoint(D.heldout_ids())
    assert [e["id"] for e in D.val_split()[1]] == [e["id"] for e in val]


def test_no_heldout_id_is_read_in_training_or_validation(synth_root, tmp_path, monkeypatch):
    read = []
    real_read, real_clips = D.LS.read_track, D.LS.clips
    monkeypatch.setattr(D.LS, "read_track", lambda e, r: (read.append(e["id"]), real_read(e, r))[1])
    monkeypatch.setattr(D.LS, "clips", lambda e, r, count=3, seconds=30: (read.append(e["id"]), real_clips(e, r, count, seconds))[1])
    data = tmp_path / "data"
    data.mkdir()
    (data / "licence-safe").symlink_to(synth_root)
    c = tmp_path / "f1.yaml"
    c.write_text(yaml.safe_dump(cfg(steps=8, val_every=2, mix_probs={"real_remix": 1, "real_plain": 1})))
    out = tmp_path / "o"
    T.main(["--stage", "F1", "--init", "tiny", "--data", str(data), "--out", str(out), "--max-usd", "5", "--max-steps", "6",
            "--config", str(c), "--workers", "0", "--chunk-s", str(CHUNK / 44100)])
    assert read and set(read).isdisjoint(D.heldout_ids())
    s = json.loads((out / "summary.json").read_text())
    assert s["val_set"] == [e["id"] for e in D.val_split()[1]] and s["validations"]
    train_ids = {e["id"] for e in D.val_split()[0]}
    assert not set(s["val_set"]) & train_ids


def test_val_heldout_is_refused_without_the_flag(synth_root, tmp_path):
    data = tmp_path / "d"
    data.mkdir()
    with pytest.raises(SystemExit, match="bias G2"):
        T.main(["--stage", "F1", "--init", "tiny", "--data", str(data), "--out", str(tmp_path / "o"), "--max-usd", "1",
                "--val", "held-out"])


@needs_s
def test_checkpoints_are_sonobolt_splitter_1_and_reload_without_base(synth_root, tmp_path):
    run_train(synth_root, tmp_path / "ck", tmp_path, max_usd=10, max_steps=4, seed=0)
    for name in ("last.pt", "best.pt"):
        obj = torch.load(tmp_path / "ck" / name, weights_only=True)
        assert obj["format"] == "sonobolt-splitter-1" and obj["meta"]["stage"] == "F1" and obj["meta"]["rhythm_parts"] == 2
    m = T.build_model(str(tmp_path / "ck" / "last.pt"))                  # architecture comes from the checkpoint's meta
    assert m(torch.randn(1, 2, CHUNK)).shape == (1, 2, 2, CHUNK)


def test_real_splitter_module_freeze_selectors_and_reader():
    S = pytest.importorskip("djai.lean.stems_sonobolt")
    m = S.build(T.TINY_CFG, 2)
    heads, trunk = T.set_trainable(m, 0)
    train_names = [n for n, p in m.named_parameters() if p.requires_grad]
    assert not trunk and train_names and all(n.startswith("mask_estimators.") for n in train_names)
    assert len({n.split(".")[1] for n in train_names}) >= 2             # every head trains (rhythm part(s) and vocals, or drums/bass/vocals)
    m2 = S.build(T.TINY_CFG, 2)
    _, t2 = T.set_trainable(m2, 1)
    extra = [n for n, p in m2.named_parameters() if p.requires_grad and not n.startswith("mask_estimators.")]
    assert t2 and all(n.startswith(("layers.2.", "final_norm")) for n in extra)
    # a checkpoint we write is read by T1a's own reader
    import tempfile
    ema = torch.optim.swa_utils.AveragedModel(m)
    with tempfile.TemporaryDirectory() as d:
        T.save_weights(Path(d), ema, "x.pt", {**T.tiny_meta(), "stage": "F1"})
        assert S.read_meta(Path(d) / "x.pt")["stage"] == "F1"
        run = S.load_splitter(Path(d) / "x.pt")
        assert run(np.zeros((1, 2, CHUNK), np.float32)).shape == (1, 2, 2, CHUNK)


def test_three_heads_all_train_in_f1_and_bass_is_silent_on_drum_clips(synth_root, tmp_path):
    m = T.tiny_model(0)
    heads, trunk = T.set_trainable(m, 0)
    assert {n.split(".")[1] for n, p in m.named_parameters() if p.requires_grad} == {"0", "1", "2"} and not trunk
    ds = make_dataset(synth_root, drums_dir(tmp_path), None, {"drums_remix": 1}, length=6)
    for i in range(6):
        _, st, _, mask = ds[i]
        assert float(st[1].abs().max()) == 0.0 and float(mask[1]) == 1.0      # silent bass target, supervised


def test_teacher_without_bass_label_masks_drums_and_bass(synth_root, tmp_path):
    ds = make_dataset(synth_root, None, teacher_dir(tmp_path), {"teacher": 1}, length=4)
    mix, st, w, mask = ds[0]
    assert mask.tolist() == [0, 0, 1, 1, 1]
    assert torch.allclose(st.sum(0), mix, atol=1e-5)
    d = tmp_path / "teacher" / "mix0"                       # a later bass label: drums.wav + bass.wav are used
    for k in ("drums", "bass"):
        sf.write(str(d / f"{k}.wav"), 0.05 * np.ones((CHUNK * 2, 2), np.float32), 44100, subtype="FLOAT")
    ds2 = make_dataset(synth_root, None, tmp_path / "teacher", {"teacher": 1}, length=40)
    assert any(ds2[i][3].tolist() == [1, 1, 1, 1, 1] for i in range(40))


def test_validation_reports_all_stems_and_the_score(synth_root):
    clips = T.val_clips_for(D.val_split()[1], synth_root, seconds=1)
    v = T.validate(T.tiny_model(0), clips, "cpu", CHUNK)
    for k in ("sdr_drums", "sdr_bass", "sdr_vocals", "sdr_melody", "sdr_rhythm", "sdr_score"):
        assert k in v
    assert v["sdr_score"] == pytest.approx((v["sdr_rhythm"] + v["sdr_melody"]) / 2)
