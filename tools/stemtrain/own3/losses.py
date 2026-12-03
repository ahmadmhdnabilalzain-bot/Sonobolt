"""Losses for the 4-stem-target student (docs/stems/OWN-3STEM-MODEL.md section 7, amended 3 Dec: bass separate).

Model output (b, 3, c, t) = drums, bass, vocals; melody = mix - drums - bass - vocals (exact sum, no melody head).
Targets (b, 4, c, t) in the order ``STEMS``; ``mask`` (b, 5) says which of drums, bass, vocals, melody, rhythm(=drums+bass)
have a true label for that item (teacher mixes without a bass label supervise only rhythm, vocals and melody).
Per item: mean over the valid stems of [L1 wave + multi-resolution STFT L1 (windows 4096..256, hop 147)], plus
``rhythm_weight`` (1.0) x the same loss on drums+bass against the true rhythm sum (keeps the 3-stem customer view good),
plus ``sum_weight`` (0.1) x L1 of (sum of the 4 estimates - mix) (zero by construction with 3 heads; guards a 4-head variant).
Items are weighted by ``weight`` (1 for real stems, ``teacher_weight`` for teacher labels)."""
from __future__ import annotations

import torch

WINDOWS = (4096, 2048, 1024, 512, 256)
HOP = 147
STEMS = ("drums", "bass", "vocals", "melody")
MASK_COLS = STEMS + ("rhythm",)


def _per_item(x: torch.Tensor) -> torch.Tensor:
    return x.flatten(1).mean(1)


def l1_wave(est: torch.Tensor, ref: torch.Tensor) -> torch.Tensor:
    """(b, c, t) -> (b,)."""
    return _per_item((est - ref).abs())


def mr_stft(est: torch.Tensor, ref: torch.Tensor, windows=WINDOWS, hop: int = HOP) -> torch.Tensor:
    """Mean L1 between complex STFTs, summed over windows. (b, c, t) -> (b,)."""
    b = est.shape[0]
    e, r = est.reshape(-1, est.shape[-1]), ref.reshape(-1, ref.shape[-1])
    total = 0.0
    for w in windows:
        kw = dict(n_fft=w, hop_length=hop, win_length=w, window=torch.hann_window(w, device=est.device), return_complex=True)
        total = total + (torch.stft(e, **kw) - torch.stft(r, **kw)).abs().reshape(b, -1).mean(1)
    return total


def split_outputs(out: torch.Tensor, mix: torch.Tensor) -> torch.Tensor:
    """Model output (b, 3, c, t) -> (b, 4, c, t) = drums, bass, vocals, melody (residual)."""
    if out.shape[1] != 3:
        raise ValueError(f"expected 3 heads (drums, bass, vocals), got {out.shape[1]}")
    return torch.cat([out, mix[:, None] - out.sum(1, keepdim=True)], dim=1)


def full_mask(b: int, device=None) -> torch.Tensor:
    return torch.ones(b, len(MASK_COLS), device=device)


def total_loss(out: torch.Tensor, mix: torch.Tensor, ref: torch.Tensor, weight: torch.Tensor | None = None,
               mask: torch.Tensor | None = None, stft_weight: float = 1.0, sum_weight: float = 0.1,
               rhythm_weight: float = 1.0) -> tuple[torch.Tensor, dict]:
    """Scalar loss and its parts (per-stem losses are means over the items where that stem is labelled). float32."""
    out, mix, ref = out.float(), mix.float(), ref.float()
    n = min(out.shape[-1], ref.shape[-1])
    out, mix, ref = out[..., :n], mix[..., :n], ref[..., :n]
    est = split_outputs(out, mix)
    dev, b = est.device, est.shape[0]
    w = torch.ones(b, device=dev) if weight is None else weight.to(dev).float()
    m = full_mask(b, dev) if mask is None else mask.to(dev).float()
    per = []                                                             # (b,) loss per stem
    for s in range(4):
        per.append(l1_wave(est[:, s], ref[:, s]) + stft_weight * mr_stft(est[:, s], ref[:, s]))
    stem_l = torch.stack(per, dim=1)                                     # (b, 4)
    rh_est, rh_ref = est[:, 0] + est[:, 1], ref[:, 0] + ref[:, 1]
    rhythm_l = l1_wave(rh_est, rh_ref) + stft_weight * mr_stft(rh_est, rh_ref)
    cons = _per_item((est.sum(1) - mix).abs())
    stem_mean = (stem_l * m[:, :4]).sum(1) / m[:, :4].sum(1).clamp_min(1.0)
    item = stem_mean + rhythm_weight * rhythm_l * m[:, 4] + sum_weight * cons
    loss = (item * w).sum() / w.sum().clamp_min(1e-8)
    ww = lambda x, mk: float((x.detach() * w * mk).sum() / (w * mk).sum().clamp_min(1e-8))  # noqa: E731
    parts = {f"loss_{k}": ww(stem_l[:, i], m[:, i]) for i, k in enumerate(STEMS)}
    parts["loss_rhythm"] = ww(rhythm_l, m[:, 4])
    return loss, parts


def sdr(ref: torch.Tensor, est: torch.Tensor) -> float | None:
    """dB; None when the reference is silent (an absent stem has no SDR)."""
    e = float((ref ** 2).sum())
    if e < 1e-10:
        return None
    return float(10 * torch.log10((ref ** 2).sum() / ((ref - est) ** 2).sum().clamp_min(1e-12)))
