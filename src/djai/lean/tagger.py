"""PANNs Cnn14 AudioSet tagger, local inference only (used by ``genre``).

Architecture follows Kong et al., audioset_tagging_cnn commit d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4
(MIT, ``third_party/panns-cnn14/LICENSE.MIT``). The checkpoint is published under CC-BY-4.0 on Zenodo 3987831
(``third_party/panns-cnn14/NOTICE.md``). The weights are not in the repository and nothing here downloads them: put
``checkpoint.pth``, ``labels.csv``, ``ontology.json``, ``LICENSE.MIT`` and a ``manifest.json`` (sizes and SHA-256 of
those four files, MD5 of the checkpoint, 527 classes) in ``models/panns-cnn14`` or in ``DJAI_PANNS_DIR``. The
loader refuses a directory whose files do not match its manifest.

The older installer that fetched these files (``src/djai/tag_model_cnn14.py``) had no caller and was removed with the
other pre-lean modules; it is in git history at 4040f0b2.

Coverage: uncalibrated clip tags. The published mAP (0.431) does not establish local vocal recognition.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .filehash import sha256_file

MODEL_ROOT = Path(__file__).resolve().parents[3] / "models" / "panns-cnn14"
CHECKPOINT_BYTES = 327428481
CHECKPOINT_MD5 = "541141fa2ee191a88f24a3219fff024e"
CLASSES = 527
ASSETS = ("checkpoint.pth", "labels.csv", "ontology.json", "LICENSE.MIT")


def installed_manifest(root: Path = MODEL_ROOT) -> dict | None:
    """The directory's manifest after checking every asset against it, or None when nothing is installed."""
    path = root / "manifest.json"
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("checkpoint_publisher_md5") != CHECKPOINT_MD5 or manifest.get("classes") != CLASSES:
        raise ValueError("Invalid Cnn14 manifest.")
    for name in ASSETS:
        asset = root / name
        if (not asset.is_file() or asset.stat().st_size != manifest["assets"][name]["bytes"]
                or sha256_file(asset) != manifest["assets"][name]["sha256"]):
            raise ValueError("Cnn14 asset integrity failed.")
    if (root / "checkpoint.pth").stat().st_size != CHECKPOINT_BYTES:
        raise ValueError("Cnn14 checkpoint size mismatch.")
    return manifest


def validate_state(state) -> dict:
    """Refuse a checkpoint whose layers do not have the Cnn14 shapes."""
    expected = {"spectrogram_extractor.stft.conv_real.weight": (513, 1, 1024),
                "spectrogram_extractor.stft.conv_imag.weight": (513, 1, 1024),
                "logmel_extractor.melW": (513, 64), "fc1.weight": (2048, 2048), "fc1.bias": (2048,),
                "fc_audioset.weight": (527, 2048), "fc_audioset.bias": (527,)}

    def batch(prefix, width):
        for key in ("weight", "bias", "running_mean", "running_var"):
            expected[prefix + "." + key] = (width,)

    batch("bn0", 64)
    prior = 1
    for i, width in enumerate((64, 128, 256, 512, 1024, 2048), 1):
        prefix = f"conv_block{i}"
        expected[prefix + ".conv1.weight"] = (width, prior, 3, 3)
        expected[prefix + ".conv2.weight"] = (width, width, 3, 3)
        batch(prefix + ".bn1", width)
        batch(prefix + ".bn2", width)
        prior = width
    for key, shape in expected.items():
        if key not in state or tuple(state[key].shape) != shape:
            raise ValueError("Cnn14 checkpoint layout mismatch: " + key)
    return expected


def conv_block(x, state, prefix, pool):
    import torch.nn.functional as f     # deferred: torch is optional and heavy, only the tagger needs it
    for index in (1, 2):
        x = f.conv2d(x, state[f"{prefix}.conv{index}.weight"], padding=1)
        key = f"{prefix}.bn{index}"
        x = f.relu(f.batch_norm(x, state[key + ".running_mean"], state[key + ".running_var"],
                                state[key + ".weight"], state[key + ".bias"], training=False, eps=1e-5))
    return f.avg_pool2d(x, pool)


class Cnn14Inference:
    """The Cnn14 tagger: ``labels`` are the 527 AudioSet rows, a call maps 1 to 10 s of 32 kHz mono to their scores."""

    def __init__(self, root: Path = MODEL_ROOT):
        self.manifest = installed_manifest(root)
        if self.manifest is None:
            raise ValueError("Cnn14 missing; install it explicitly.")
        import torch     # deferred: torch is optional and heavy, only the tagger needs it
        torch.set_num_threads(2)
        self.state = torch.load(root / "checkpoint.pth", map_location="cpu", weights_only=True)["model"]
        validate_state(self.state)
        with (root / "labels.csv").open(encoding="utf-8") as stream:
            self.labels = list(csv.DictReader(stream))
        if len(self.labels) != CLASSES or [int(r["index"]) for r in self.labels] != list(range(CLASSES)):
            raise ValueError("Cnn14 vocabulary order mismatch.")

    def __call__(self, waveform):
        return self.embed(waveform)[0]

    def embed(self, waveform):
        """(527 scores, 2048-d fc1 embedding) of the same forward pass; ``__call__`` returns the scores only."""
        import torch     # deferred: torch is optional and heavy, only the tagger needs it
        import torch.nn.functional as f     # deferred: same reason (torch)
        s = self.state
        x = torch.as_tensor(waveform, dtype=torch.float32)
        if x.ndim != 1 or not 32000 <= x.numel() <= 32000 * 10 or not torch.isfinite(x).all():
            raise ValueError("Cnn14 expects finite mono audio between one and ten seconds.")
        with torch.inference_mode():
            x = f.pad(x.reshape(1, 1, -1), (512, 512), mode="reflect")
            real = f.conv1d(x, s["spectrogram_extractor.stft.conv_real.weight"], stride=320)
            imag = f.conv1d(x, s["spectrogram_extractor.stft.conv_imag.weight"], stride=320)
            power = (real.square() + imag.square()).transpose(1, 2).unsqueeze(1)
            x = 10 * torch.log10(torch.clamp(power @ s["logmel_extractor.melW"], min=1e-10))
            x = x.transpose(1, 3)
            x = f.batch_norm(x, s["bn0.running_mean"], s["bn0.running_var"], s["bn0.weight"], s["bn0.bias"],
                             training=False, eps=1e-5).transpose(1, 3)
            for i in range(1, 7):
                x = conv_block(x, s, f"conv_block{i}", 2 if i < 6 else 1)
            x = x.mean(dim=3)
            x = x.amax(dim=2) + x.mean(dim=2)
            x = f.relu(f.linear(x, s["fc1.weight"], s["fc1.bias"]))
            result = torch.sigmoid(f.linear(x, s["fc_audioset.weight"], s["fc_audioset.bias"]))[0]
            if not torch.isfinite(result).all() or not torch.isfinite(x).all():
                raise ValueError("Nonfinite Cnn14 scores.")
            return result.numpy(), x[0].numpy()
