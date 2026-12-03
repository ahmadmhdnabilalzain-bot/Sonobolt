"""Losses for the 3-stem student (docs/stems/OWN-3STEM-MODEL.md section 7): L1 on the waveform, multi-resolution STFT
(windows 4096..256, hop 147) and a sum-consistency term, per stem and per sample, weighted per sample so teacher-labelled
items can count less than real stems (distillation weight)."""
from __future__ import annotations

import torch
import torch.nn.functional as F

WINDOWS = (4096, 2048, 1024, 512, 256)
HOP = 147
STEMS = ("rhythm", "vocals", "melody")


def _per_item(x: torch.Tensor) -> torch.Tensor:
    return x.flatten(1).mean(1)


def l1_wave(est: torch.Tensor, ref: torch.Tensor) -> torch.Tensor:
    """(b, n, c, t) -> (b,)."""
    return _per_item((est - ref).abs())


def mr_stft(est: torch.Tensor, ref: torch.Tensor, windows=WINDOWS, hop: int = HOP) -> torch.Tensor:
    """Mean L1 between complex STFTs over several windows. (b, n, c, t) -> (b,)."""
    b = est.shape[0]
    e, r = est.reshape(-1, est.shape[-1]), ref.reshape(-1, ref.shape[-1])
    total = 0.0
    for w in windows:
        kw = dict(n_fft=w, hop_length=hop, win_length=w, window=torch.hann_window(w, device=est.device), return_complex=True)
        d = (torch.stft(e, **kw) - torch.stft(r, **kw)).abs()
        total = total + d.reshape(b, -1).mean(1)
    return total


def stem_targets(mix: torch.Tensor, rhythm: torch.Tensor, vocals: torch.Tensor) -> torch.Tensor:
    """(b, 3, c, t) rhythm, vocals, melody = mix - rhythm - vocals (the three always sum to the mix)."""
    return torch.stack([rhythm, vocals, mix - rhythm - vocals], dim=1)


def split_outputs(out: torch.Tensor, mix: torch.Tensor) -> torch.Tensor:
    """Model output (b, n, c, t) -> (b, 3, c, t). n = 2: melody is the residual (exact sum). n = 3: third head is melody."""
    if out.shape[1] == 2:
        return torch.cat([out, (mix[:, None] - out.sum(1, keepdim=True))], dim=1)
    return out[:, :3]


def total_loss(out: torch.Tensor, mix: torch.Tensor, ref: torch.Tensor, weight: torch.Tensor | None = None,
               stft_weight: float = 1.0, sum_weight: float = 0.1) -> tuple[torch.Tensor, dict]:
    """``out`` model output, ``mix`` (b, c, t), ``ref`` (b, 3, c, t) true stems, ``weight`` (b,) per-sample weight (1 real,
    lambda for teacher items). Returns (scalar loss, parts). Computed in float32."""
    out, mix, ref = out.float(), mix.float(), ref.float()
    parts_of = lambda x, w: float((x.detach() * w).sum() / w.sum())  # noqa: E731
    est = split_outputs(out, mix)
    n = min(est.shape[-1], ref.shape[-1])
    est, ref, mix = est[..., :n], ref[..., :n], mix[..., :n]
    w = torch.ones(est.shape[0], device=est.device) if weight is None else weight.to(est.device).float()
    wave, spec = l1_wave(est, ref), mr_stft(est, ref)
    # with 2 heads melody is a residual and the sum is exact; with 3 heads the term pulls the sum to the mix
    cons = _per_item((est.sum(1) - mix).abs())
    per = wave + stft_weight * spec + sum_weight * cons
    loss = (per * w).sum() / w.sum().clamp_min(1e-8)
    return loss, {"wave": parts_of(wave, w), "stft": parts_of(spec, w), "sum": parts_of(cons, w)}


def sdr(ref: torch.Tensor, est: torch.Tensor) -> float:
    return float(10 * torch.log10((ref ** 2).sum() / ((ref - est) ** 2).sum().clamp_min(1e-12) + 1e-12))
