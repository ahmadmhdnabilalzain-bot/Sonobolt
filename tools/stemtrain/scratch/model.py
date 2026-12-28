"""The compact splitter, from RANDOM weights: a small band-split RoFormer (Lu et al., "Music Source Separation with
Band-Split RoPE Transformer", arXiv 2309.02612) built from the MIT code vendored in ``src/djai/lean/bs_roformer``
(notices: third_party/bs-roformer/). Heads drums, bass, vocals; melody = mix minus the three. No checkpoint is loaded."""
from __future__ import annotations

import torch

from djai.lean import stems_sonobolt as S

HEADS = ("drums", "bass", "vocals")
SIZES = {
    "compact": dict(dim=128, depth=6, dim_head=32, heads=8, mask_estimator_depth=1, mlp_expansion_factor=2),
    "medium": dict(dim=192, depth=8, dim_head=64, heads=8, mask_estimator_depth=2, mlp_expansion_factor=2),
    "tiny": dict(dim=32, depth=2, dim_head=16, heads=2, mask_estimator_depth=1, mlp_expansion_factor=2),
}
COMMON = dict(stereo=True, time_transformer_depth=1, freq_transformer_depth=1, flash_attn=True, stft_n_fft=2048,
              stft_hop_length=512, stft_win_length=2048)


def meta(size: str, chunk: int, seed: int) -> dict:
    return {"name": f"Sonobolt audio splitter ({size}, from random weights)", "heads": list(HEADS),
            "sources": ["drums", "bass", "vocals"], "chunk": chunk, "rate": 44100, "model": {**COMMON, **SIZES[size]},
            "init": f"random, seed {seed}; no pretrained weights and no teacher", "dtype": "float32"}


def build(size: str = "compact", chunk: int = 264600, seed: int = 0) -> torch.nn.Module:
    torch.manual_seed(seed)
    m = S.build({**COMMON, **SIZES[size]}, len(HEADS))
    m._own3_meta = meta(size, chunk, seed)
    return m
