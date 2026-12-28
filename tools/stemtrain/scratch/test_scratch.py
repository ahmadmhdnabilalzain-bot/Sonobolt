import json

import numpy as np
import pytest
import soundfile as sf

torch = pytest.importorskip("torch")

from tools.stemtrain.own3 import data as D  # noqa: E402
from tools.stemtrain.own3 import train as T  # noqa: E402
from tools.stemtrain.scratch import effects as FX  # noqa: E402
from tools.stemtrain.scratch import manifest as M  # noqa: E402
from tools.stemtrain.scratch import mixer  # noqa: E402
from tools.stemtrain.scratch import model as MD  # noqa: E402
from tools.stemtrain.scratch import train as ST  # noqa: E402


def row(path, category, **kw):
    return dict(path=path, category=category, source="s", licence="CC0-1.0", url="https://example.org", author="a",
                group=path, split="train") | kw


def write(folder, rows, seconds=1.5):
    rng = np.random.default_rng(0)
    for i, r in enumerate(rows):
        rate = 22050 if i == 0 else 44100                      # one file must be resampled
        sf.write(folder / r["path"], 0.2 * rng.standard_normal((int(seconds * rate), 2)).astype(np.float32), rate)
    p = folder / "manifest.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return p


def rows_all(split="train", tag=""):
    return [row(f"{c}{tag}.wav", c, split=split) for c in M.CATEGORIES]


@pytest.mark.parametrize("bad", [dict(licence="CC-BY-NC-4.0"), dict(licence="CC-BY-SA-4.0"), dict(licence=""),
                                 dict(url=""), dict(category="guitar"), dict(source="musdb18")])
def test_gate_refuses(tmp_path, bad):
    with pytest.raises(SystemExit):
        M.load(write(tmp_path, [row("a.wav", "drums") | bad]))


def test_gate_refuses_every_heldout_track(tmp_path):
    for tid in sorted(D.heldout_ids()):
        with pytest.raises(SystemExit):
            M.check_row(row("x.wav", "drums", group=tid), D.heldout_ids(), "t")


def test_gate_refuses_group_in_two_splits(tmp_path):
    with pytest.raises(SystemExit):
        M.load(write(tmp_path, [row("a.wav", "drums", group="g"), row("b.wav", "bass", group="g", split="val")]))


@pytest.mark.parametrize("effects", [True, False])
def test_mixer_sums_is_deterministic_and_bounded(tmp_path, effects):
    data = mixer.MixData(M.load(write(tmp_path, rows_all())), 22050, 8, seed=3, effects=effects)
    for i in range(8):
        mix, stems, w, mask = data[i]
        assert mix.shape == (2, 22050) and stems.shape == (4, 2, 22050) and mask.shape == (5,)
        assert torch.allclose(mix, stems.sum(0), atol=1e-6) and torch.isfinite(mix).all()
        assert float(mix.abs().max()) <= 0.991
    assert torch.equal(data[2][0], data[2][0])
    assert torch.equal(mixer.MixData(M.load(tmp_path / "manifest.jsonl"), 22050, 1, seed=3, start=2, effects=effects)[0][0], data[2][0])


def test_hand_percussion_is_drums(tmp_path):
    data = mixer.MixData(M.load(write(tmp_path, [row("p.wav", "percussion")])), 22050, 4, seed=0, effects=False)
    for i in range(4):
        _, stems, _, _ = data[i]
        assert float(stems[0].abs().sum()) > 0 and float(stems[1:].abs().sum()) == 0


def test_every_effect_keeps_shape(tmp_path):
    x = (0.3 * np.random.default_rng(1).standard_normal((22050, 2))).astype(np.float32)
    for seed in range(60):
        y = FX.stem_chain(np.random.default_rng(seed), x.copy())
        assert y.shape == x.shape and y.dtype == np.float32 and np.isfinite(y).all()


def test_model_starts_random_and_train_runs_and_resumes(tmp_path):
    a, b = MD.build("tiny", 8192, seed=0), MD.build("tiny", 8192, seed=1)
    w = "band_split.to_features.0.1.weight"
    assert not torch.equal(a.state_dict()[w], b.state_dict()[w])
    path = write(tmp_path, rows_all() + rows_all("val", "-v"))
    args = ["--manifest", str(path), "--out", str(tmp_path / "run"), "--max-usd", "1", "--usd-per-hour", "0.5",
            "--size", "tiny", "--batch", "2", "--chunk-s", "0.2", "--workers", "0", "--max-steps", "2"]
    ST.main(args)
    ST.main(args)
    s = json.loads((tmp_path / "run" / "summary.json").read_text())
    assert s["step"] == 4 and s["dispatches"] == 2 and s["validations"]
    model = MD.build("tiny", 8192)
    assert s["trainable_params"] == sum(p.numel() for p in model.parameters())      # nothing is frozen
    ck = torch.load(tmp_path / "run" / "last.pt", weights_only=True)
    assert ck["meta"]["init"].startswith("random") and ck["format"] == T.FORMAT
    assert "a" in (tmp_path / "run" / "ATTRIBUTION.md").read_text()


def test_budget_stops_at_once(tmp_path):
    path = write(tmp_path, rows_all())
    ST.main(["--manifest", str(path), "--out", str(tmp_path / "r"), "--max-usd", "0", "--usd-per-hour", "0.5", "--size", "tiny",
             "--chunk-s", "0.2", "--workers", "0"])
    s = json.loads((tmp_path / "r" / "summary.json").read_text())
    assert s["step"] == 0 and "budget" in s["stopped"]


def test_val_uses_a_real_aligned_song_when_there_is_one(tmp_path):
    rows = [row(f"{c}.wav", c, group="song", split="val") for c in ("drums", "percussion", "vocals")]
    clips = ST.val_clips(M.load(write(tmp_path, rows), "val"), seconds=1)
    assert len(clips) == 1 and clips[0]["id"] == "s/song"
    c = clips[0]
    assert np.allclose(c["mix"], c["drums"] + c["vocals"], atol=1e-6) and np.abs(c["bass"]).sum() == 0
