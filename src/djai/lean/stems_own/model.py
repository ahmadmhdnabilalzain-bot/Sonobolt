"""The separation network, written from the papers (docs/STEM-SEPARATION-STUDY.md section 11). No model code was copied.

A complex spectrogram goes in. Three sparse layers shrink frequency, more where music holds less detail (SCNet paper,
arXiv 2401.13276). Dual-path BiLSTMs model frequency and time. A mirror decoder gives one complex mask per stem and channel.

Shapes: B batch, C audio channels (2), K stems (4), L samples, F frequency bins, T frames.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import torch
from torch import nn
from torch.nn import functional as NF

from . import STEMS


@dataclass(frozen=True)
class ModelConfig:
    n_fft: int = 4096                                   # 10.8 Hz bins for bass. Best for music in Magron 2016. SCNet's size
    hop: int = 1024                                     # 75%: more overlap gave nothing in Magron 2016
    channels: tuple[int, ...] = (64, 128, 256)          # SCNet-large doubles 32, 64, 128: 41 M params, +0.69 dB over 10 M
    band_shares: tuple[float, ...] = (0.175, 0.392, 0.433)  # 70% compression, best measured (9.00 dB). Low share matters below 15%
    band_strides: tuple[int, ...] = (1, 4, 16)          # SCNet. 8.52 vs uniform 6.20 at equal compression
    band_depths: tuple[int, ...] = (3, 2, 1)            # low band gets more convolution, because it holds more detail (SCNet)
    path_layers: int = 6                                # SCNet: 6 dual-path layers, spectrum along time on even ones
    compress: float = 0.5                               # features only: maps music's ~60 dB bass-to-air fall to 30 dB
    audio_channels: int = 2
    stems: int = len(STEMS)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ModelConfig":
        return cls(**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items()})


TINY = ModelConfig(channels=(8, 16, 32), path_layers=2)      # tests and the CPU proof, never for release


def _split(F: int, shares: tuple[float, ...]) -> list[int]:
    """Bins per band, summing to exactly F."""
    sizes = [round(F * s) for s in shares[:-1]]
    return sizes + [F - sum(sizes)]


def _after(size: int, stride: int) -> int:
    return -(-size // stride)


class ConvModule(nn.Module):
    """Residual convolution: narrow to a quarter, look with kernels 3, 3, 1, as the SCNet paper describes."""

    def __init__(self, c: int):
        super().__init__()
        h = max(c // 4, 4)
        self.net = nn.Sequential(
            nn.GroupNorm(1, c), nn.Conv2d(c, 2 * h, (3, 1), padding=(1, 0)), nn.GLU(dim=1),
            nn.Conv2d(h, h, 3, padding=1, groups=h), nn.GroupNorm(1, h), nn.SiLU(),
            nn.Conv2d(h, c, 1))

    def forward(self, x):
        return x + self.net(x)


class SparseDown(nn.Module):
    """Split frequency into bands, downsample each by its own stride with its own weights, and rejoin."""

    def __init__(self, c_in: int, c_out: int, F: int, cfg: ModelConfig):
        super().__init__()
        self.sizes = _split(F, cfg.band_shares)
        self.strides = cfg.band_strides
        self.bands = nn.ModuleList(
            nn.Sequential(nn.Conv2d(c_in, c_out, (s, 1), (s, 1)), *[ConvModule(c_out) for _ in range(d)])
            for s, d in zip(cfg.band_strides, cfg.band_depths))
        self.out_sizes = [_after(n, s) for n, s in zip(self.sizes, cfg.band_strides)]
        self.F_out = sum(self.out_sizes)

    def forward(self, x):                                # B, c_in, F, T -> B, c_out, F_out, T
        out, at = [], 0
        for net, n, s in zip(self.bands, self.sizes, self.strides):
            part = x[:, :, at:at + n]
            at += n
            out.append(net(NF.pad(part, (0, 0, 0, _after(n, s) * s - n))))
        return torch.cat(out, dim=2)


class SparseUp(nn.Module):
    """Mirror of SparseDown. Takes the matching encoder output through a gated fusion, as in SCNet's decoder."""

    def __init__(self, c_in: int, c_out: int, down: SparseDown, zero: bool = False):
        super().__init__()
        self.sizes, self.out_sizes = down.sizes, down.out_sizes
        self.fuse = nn.Sequential(nn.Conv2d(2 * c_in, 2 * c_in, 3, padding=1), nn.GLU(dim=1))
        self.bands = nn.ModuleList(nn.ConvTranspose2d(c_in, c_out, (s, 1), (s, 1)) for s in down.strides)
        if zero:                                         # output layer starts silent, so every stem starts at mix / K
            for b in self.bands:
                nn.init.zeros_(b.weight)
                nn.init.zeros_(b.bias)

    def forward(self, x, skip):                          # B, c_in, F_out, T -> B, c_out, F, T
        x = self.fuse(torch.cat((x, skip), dim=1))
        out, at = [], 0
        for net, n, m in zip(self.bands, self.sizes, self.out_sizes):
            out.append(net(x[:, :, at:at + m])[:, :, :n])
            at += m
        return torch.cat(out, dim=2)


class PathRNN(nn.Module):
    """One BiLSTM along frequency, then one along time, each residual. Always full precision: cuDNN LSTMs need it."""

    def __init__(self, c: int, hidden: int):
        super().__init__()
        self.norms = nn.ModuleList(nn.GroupNorm(1, c) for _ in range(2))
        self.rnns = nn.ModuleList(nn.LSTM(c, hidden, batch_first=True, bidirectional=True) for _ in range(2))
        self.projs = nn.ModuleList(nn.Linear(2 * hidden, c) for _ in range(2))

    def forward(self, x):                                # B, c, F, T
        B, c, F, T = x.shape
        x = x.float()
        with torch.autocast(x.device.type, enabled=False):
            y = self.norms[0](x).permute(0, 3, 2, 1).reshape(B * T, F, c)
            y = self.projs[0](self.rnns[0](y)[0]).reshape(B, T, F, c).permute(0, 3, 2, 1)
            x = x + y
            y = self.norms[1](x).permute(0, 2, 3, 1).reshape(B * F, T, c)
            y = self.projs[1](self.rnns[1](y)[0]).reshape(B, F, T, c).permute(0, 3, 1, 2)
            return x + y


class Separator(nn.Module):
    def __init__(self, cfg: ModelConfig = ModelConfig()):
        super().__init__()
        self.cfg = cfg
        self.register_buffer("window", torch.hann_window(cfg.n_fft), persistent=False)
        F = cfg.n_fft // 2 + 1
        prev = 2 * cfg.audio_channels                     # real and imaginary
        self.downs, self.ups = nn.ModuleList(), nn.ModuleList()
        for i, c in enumerate(cfg.channels):
            d = SparseDown(prev, c, F, cfg)
            self.downs.append(d)
            out = 2 * cfg.audio_channels * cfg.stems if i == 0 else prev
            self.ups.insert(0, SparseUp(c, out, d, zero=i == 0))
            F, prev = d.F_out, c
        self.F_inner = F
        c = cfg.channels[-1]
        self.paths = nn.ModuleList(
            PathRNN(c if i % 2 == 0 else 2 * c, c if i % 2 == 0 else 2 * c) for i in range(cfg.path_layers))

    def stft(self, x: torch.Tensor) -> torch.Tensor:      # ..., L -> ..., F, T (complex)
        head = x.shape[:-1]
        Z = torch.stft(x.reshape(-1, x.shape[-1]), self.cfg.n_fft, self.cfg.hop, self.cfg.n_fft,
                       self.window, center=True, pad_mode="constant", return_complex=True)
        return Z.reshape(*head, *Z.shape[-2:])

    def istft(self, Z: torch.Tensor, length: int) -> torch.Tensor:
        head = Z.shape[:-2]
        x = torch.istft(Z.reshape(-1, *Z.shape[-2:]), self.cfg.n_fft, self.cfg.hop, self.cfg.n_fft,
                        self.window, center=True, length=length)
        return x.reshape(*head, length)

    def masks(self, X: torch.Tensor) -> torch.Tensor:
        """Complex masks summing to one over stems. X: B, C, F, T complex -> B, K, C, F, T complex."""
        B, C, F, T = X.shape
        scale = (X.real ** 2 + X.imag ** 2 + 1e-12) ** ((self.cfg.compress - 1.0) / 2)   # |X|^p / |X|, safe at silence
        y = torch.cat((X.real * scale, X.imag * scale), dim=1)      # B, 2C, F, T
        skips = []
        for d in self.downs:
            y = d(y)
            skips.append(y)
        for i, p in enumerate(self.paths):
            if i % 2 == 1:                                # even layers see the spectrum along time
                Y = torch.fft.rfft(y.float(), dim=3, norm="ortho")
                y = torch.cat((Y.real, Y.imag), dim=1)
            y = p(y)
            if i % 2 == 1:
                c = y.shape[1] // 2
                y = torch.fft.irfft(torch.complex(y[:, :c], y[:, c:]), n=T, dim=3, norm="ortho")
        for u, s in zip(self.ups[:-1], reversed(skips[1:])):
            y = u(y, s)
        with torch.autocast(X.device.type, enabled=False):   # the mask itself is always full precision, as at inference
            y = self.ups[-1](y.float(), skips[0].float())
        K = self.cfg.stems
        m = y.float().reshape(B, K, C, 2, F, T)
        m = m - m.mean(dim=1, keepdim=True)               # sharing the residual equally is what makes stems sum to the mix
        return torch.complex(m[:, :, :, 0] + 1.0 / K, m[:, :, :, 1])

    def forward(self, mix: torch.Tensor) -> torch.Tensor:
        """B, C, L -> B, K, C, L. Stems sum to the mix. Output scales with input, so level can't identify a stem."""
        L = mix.shape[-1]
        rms = mix.pow(2).mean(dim=(1, 2), keepdim=True).sqrt().clamp_min(1e-5)
        X = self.stft((mix / rms).float())
        return self.istft(self.masks(X) * X[:, None], L) * rms[:, None]


def loss_fn(est: torch.Tensor, ref: torch.Tensor, ffts=(4096, 2048, 1024, 512, 256)) -> torch.Tensor:
    """L1 on the waveform plus L1 on complex bins at five resolutions (the BS-RoFormer and Moises-Light family).

    L1 keeps pushing small errors at full strength, so a quiet leak between hits doesn't stop being corrected. Short
    windows put attacks into the loss. The STFT is scaled so one bin weighs about the same as one sample, which is why
    the terms carry equal weight. est, ref: B, K, C, L, scaled by the mix's RMS.
    """
    e = est - ref
    wave = e.abs().mean()
    flat = e.reshape(-1, e.shape[-1])
    spec = 0.0
    for n in ffts:
        Z = torch.stft(flat, n, n // 4, n, torch.hann_window(n, device=e.device), normalized=True, return_complex=True)
        spec = spec + Z.real.abs().mean() + Z.imag.abs().mean()
    return wave + spec / len(ffts)


def parameter_count(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
