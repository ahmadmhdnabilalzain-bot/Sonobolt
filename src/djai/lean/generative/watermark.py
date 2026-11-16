"""A keyed, inaudible-by-design mark for the delivered mix: which job made this file. No model, no weights.

Lesson taken from AudioSeal (read in audiocraft, DJAI-299): train an embedder against a detector so the mark survives edits.
We do not train anything. We use the older idea underneath it, a spread-spectrum mark, and make it small enough to test.

Method. The mix is cut into 2048-sample Hann frames (hop 1024). For every frame ``f`` and every FFT bin ``k`` between 1.5 and
11 kHz, the magnitude is multiplied by ``1 + strength * M[f mod 32, k]``. ``M`` is the sum over 32 payload bits of ``+-C_i[p, k]``
(``C_i`` = keyed plus/minus-one chips), divided by sqrt(32). It is a multiplicative mark: it can only be as loud as the music is
in that very bin, so it sits under the music's own spectrum and adds nothing to silence. Default ``strength`` 0.05 means about
-26 dB of bin-wise gain wobble (largest single change +-15 %, 1.4 dB, after clipping the sum at 3 sigma).

Payload: 24 bits (a job number) + an 8-bit CRC. The chips come from SHA-256 of a secret key, so only the key holder can mark or read.

Detection is blind (the unmarked original is not needed). Each bin's log-magnitude has its own neighbours two frames away
removed (non-overlapping frames, so the music's steady parts cancel and the mark stays), the result is folded modulo 32 frames,
and correlated with every bit's chips at every one of 32 frame shifts and 8 sub-hop offsets, so a cut file still reads. The
score is the mean absolute z-value over the 32 bits (noise alone gives about 0.8; the highest seen over 20 trials was 0.9).
``present`` needs score >= 1.5 and a valid CRC (a CRC alone is not proof: 256 shift and offset guesses are tried). A different key
or an unmarked file reads absent.

Limits (stated, not hidden):
* Measured only on synthetic music-like signals made in the tests, and on MP3 round trips of them. Not heard on real mixes by
  anyone. The 0.05 strength is a starting guess that must be listened to on real mixes before it ships (DJAI-089 applies).
* Survives (measured in tests): 320k and 128k MP3, a gain change, polarity flip, a cut start, mild white noise, a 16 kHz low-pass,
  a 48 kHz round trip.
* Does NOT survive: time-stretch, pitch shift, varispeed, a band-stop through 1.5-11 kHz, heavy noise, or re-recording through a
  speaker. It is provenance for a delivered file, not copy protection: a determined attacker holding the same mix under different job numbers can compare the copies and weaken it.
* It marks OUR output (a job number). It says nothing about the rights in the songs inside the mix.
* A short clip carries less proof: the score grows with the square root of the audio length. Measured score (noise alone 0.8):
  30 s 2.9 and 128k MP3 2.4; a 10 s cut 1.6 (just read); a 5 s cut, and a 10 s cut of a 128k MP3, did not read. Strength 0.03 on 30 s: 1.7
  (the CRC failed: not read); 0.08: 4.7 (signal-to-mark 46 dB against 50 dB at 0.05 on the test mix).
* The payload is the job's invoice number (DJAI-301), mapped by ``payload_for_invoice``: 4 bits of year (2026 to 2041) and 20 bits of
  sequence (1 to 1,048,575 a year; the invoices count to 999,999 with six digits). Outside that range marking is refused (and the
  delivery goes out unmarked). The invoice number names the order, so the owner holds the key to the customer link (DJAI-157 applies).
* The job number must be opaque. Storing which customer got which number is a privacy decision (DJAI-157 deletes customer data
  when the mix is ready); that decision is the owner's, not this module's.
* Apply it last, after the master limiter and before the MP3 encode, then measure the true peak again (``report['peak_change_db']``).
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from dataclasses import dataclass

import numpy as np
from scipy.signal import istft, stft

RATE = 44100
N_FFT = 2048
HOP = 1024
BAND_HZ = (1500.0, 11000.0)
PERIOD = 32             # frames after which the chip pattern repeats
PAYLOAD_BITS = 24
CRC_BITS = 8
N_BITS = PAYLOAD_BITS + CRC_BITS
STRENGTH = 0.05
CLIP_SIGMA = 3.0        # the summed pattern is clipped to this many sigma
PHASES = 8              # sub-hop offsets tried in detection
CORE_FRAMES = 4096      # frames marked per block (about 95 s of audio)
NEIGHBOUR = 2           # frames away whose log-magnitude is subtracted (2 = not overlapping)
PRESENT_SCORE = 1.5     # mean |z| over the bits that counts as "marked" (noise alone: about 0.8, never above 0.9 in 20 trials)
_BAND_BINS = (int(np.ceil(BAND_HZ[0] * N_FFT / RATE)), int(BAND_HZ[1] * N_FFT / RATE))
N_BINS = _BAND_BINS[1] - _BAND_BINS[0]


INVOICE_RE = re.compile(r"^DJAI-(\d{4})-(\d{6,7})$")
INVOICE_YEAR0 = 2026    # payload year field = year - 2026 (4 bits: 2026..2041)
INVOICE_SEQ_BITS = 20   # sequence field (1..1,048,575)


def payload_for_invoice(number: str) -> int:
    """``DJAI-YYYY-NNNNNN`` -> 24-bit payload: (year - 2026) << 20 | sequence. Lossless inside its limits, else ValueError."""
    m = INVOICE_RE.match(str(number))
    if not m:
        raise ValueError("not an invoice number of the form DJAI-YYYY-NNNNNN")
    year, seq = int(m.group(1)), int(m.group(2))
    if f"{seq:06d}" != m.group(2):
        raise ValueError("invoice sequence has leading zeros beyond the six-digit pad")
    if not 0 <= year - INVOICE_YEAR0 < 16:
        raise ValueError(f"invoice year {year} outside {INVOICE_YEAR0}..{INVOICE_YEAR0 + 15}")
    if not 1 <= seq < (1 << INVOICE_SEQ_BITS):
        raise ValueError(f"invoice sequence {seq} outside 1..{(1 << INVOICE_SEQ_BITS) - 1}")
    return ((year - INVOICE_YEAR0) << INVOICE_SEQ_BITS) | seq


def invoice_from_payload(p: int) -> str:
    """Inverse of ``payload_for_invoice``."""
    if not 0 <= p < (1 << PAYLOAD_BITS):
        raise ValueError("payload does not fit 24 bits")
    return f"DJAI-{INVOICE_YEAR0 + (p >> INVOICE_SEQ_BITS)}-{p & ((1 << INVOICE_SEQ_BITS) - 1):06d}"


def crc8(value: int, bits: int = PAYLOAD_BITS) -> int:
    """CRC-8 (polynomial 0x07) of the low ``bits`` bits of ``value``, most significant bit first."""
    crc = 0
    for i in range(bits - 1, -1, -1):
        crc ^= (((value >> i) & 1) << 7)
        crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def payload_bits(job: int) -> np.ndarray:
    """The 32 bits (24 payload then 8 CRC), as +-1."""
    if not 0 <= job < (1 << PAYLOAD_BITS):
        raise ValueError(f"job number must fit in {PAYLOAD_BITS} bits")
    word = (job << CRC_BITS) | crc8(job)
    return np.array([1.0 if (word >> (N_BITS - 1 - i)) & 1 else -1.0 for i in range(N_BITS)])


def _bits_to_job(bits: np.ndarray) -> tuple[int, bool]:
    word = 0
    for b in bits:
        word = (word << 1) | (1 if b > 0 else 0)
    job, crc = word >> CRC_BITS, word & 0xFF
    return job, crc == crc8(job)


def chips(key: bytes) -> np.ndarray:
    """Keyed +-1 chips, shape (bits, period, bins). Same key, same chips; nothing else is stored."""
    if not key:
        raise ValueError("a mark needs a secret key")
    seed = int.from_bytes(hashlib.sha256(b"djai-mark-v1|" + key).digest()[:8], "little")
    return (np.random.default_rng(seed).integers(0, 2, (N_BITS, PERIOD, N_BINS)) * 2 - 1).astype(np.float32)


def _pattern(key: bytes, job: int) -> np.ndarray:
    m = np.tensordot(payload_bits(job).astype(np.float32), chips(key), axes=(0, 0)) / np.sqrt(N_BITS)
    return np.clip(m, -CLIP_SIGMA, CLIP_SIGMA).astype(np.float32)        # (period, bins)


@dataclass
class Detection:
    present: bool
    score: float            # mean |z| over the 32 bits; noise alone is about 0.8
    job: int | None         # the 24-bit number when the CRC holds, else None
    crc_ok: bool
    frame_shift: int
    offset: int             # sub-hop offset in samples
    z_bits: float           # lowest |z| of any one bit: how thin the weakest bit is


def _as_frames_by_channels(pcm: np.ndarray) -> np.ndarray:
    x = np.asarray(pcm, np.float32)
    return x[:, None] if x.ndim == 1 else x


def _embed_channel(x: np.ndarray, out: np.ndarray, pattern: np.ndarray, strength: float) -> None:
    """Mark one channel in blocks of ``CORE_FRAMES`` frames with two frames of context either side, so an 8-hour mix needs the memory
    of one block. Each block counts frames from the start of the file, so the result equals a single pass over the whole file."""
    lo, hi = _BAND_BINS
    core = CORE_FRAMES * HOP
    for c in range(0, len(x), core):
        a, b = max(0, c - 2 * HOP), min(len(x), c + core + 2 * HOP)
        _, _, z = stft(x[a:b].astype(np.float64), RATE, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP, boundary="zeros", padded=True)
        rows = pattern[(a // HOP + np.arange(z.shape[1])) % PERIOD]          # (frames, bins)
        z[lo:hi, :] *= (1.0 + strength * rows).T
        _, y = istft(z, RATE, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=True)
        end = min(len(x), c + core)
        out[c:end] = y[c - a:end - a]


def embed(pcm: np.ndarray, rate: int, key: bytes, job: int, strength: float = STRENGTH) -> tuple[np.ndarray, dict]:
    """Mark float PCM (frames,) or (frames, channels) at 44.1 kHz. Returns the marked audio (same shape and dtype float32)
    and a report: the signal-to-mark ratio, the peak change, the length. The same bin pattern goes on every channel."""
    if rate != RATE:
        raise ValueError(f"marking is defined at {RATE} Hz; resample first")
    x = _as_frames_by_channels(pcm)
    pattern = _pattern(key, job)
    out = np.empty_like(x)
    for c in range(x.shape[1]):
        _embed_channel(x[:, c], out[:, c], pattern, strength)
    sig = mark = 0.0
    for a in range(0, len(x), 1 << 22):                              # in blocks: a long mix must not need a second copy in float64
        xa = x[a:a + (1 << 22)].astype(np.float64)
        sig += float(np.sum(xa ** 2))
        mark += float(np.sum((out[a:a + (1 << 22)].astype(np.float64) - xa) ** 2))
    pk_in, pk_out = float(np.max(np.abs(x))) if x.size else 0.0, float(np.max(np.abs(out))) if out.size else 0.0
    report = {"strength": strength, "job": job, "frames": len(x),
              "signal_to_mark_db": round(10 * np.log10(sig / mark), 1) if mark > 0 and sig > 0 else None,
              "peak_change_db": round(20 * np.log10(pk_out / pk_in), 2) if pk_in > 0 and pk_out > 0 else None}
    return (out[:, 0] if np.ndim(pcm) == 1 else out), report


def _residual(mono: np.ndarray, offset: int) -> np.ndarray | None:
    """Per-bin log-magnitude minus the mean of its neighbours two frames either side; shape (bins, frames)."""
    x = mono[offset:]
    if len(x) < N_FFT * (2 * NEIGHBOUR + 2):
        return None
    _, _, z = stft(x.astype(np.float64), RATE, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP,
                   boundary="zeros", padded=True)
    lo, hi = _BAND_BINS
    la = np.log(np.abs(z[lo:hi, :]) + 1e-9)
    r = la.copy()
    r[:, NEIGHBOUR:-NEIGHBOUR] -= 0.5 * (la[:, :-2 * NEIGHBOUR] + la[:, 2 * NEIGHBOUR:])
    r[:, :NEIGHBOUR] = 0
    r[:, -NEIGHBOUR:] = 0
    # the music's own wild bins (a missing band, a pure tone) are not the mark: bound them
    scale = 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-9
    return np.clip(r, -4 * scale, 4 * scale)


def detect(pcm: np.ndarray, rate: int, key: bytes, phases: int = PHASES, seconds: float = 240.0, start_s: float = 0.0) -> Detection:
    """Look for the mark of ``key`` in audio of any rate and length (>= about 2 s). Never raises on content. Only ``seconds`` of audio
    from ``start_s`` are read, so an 8-hour mix costs the same as four minutes; the mark is everywhere, so more adds little."""
    x = _as_frames_by_channels(pcm)
    a = int(max(0.0, start_s) * rate)
    x = x[a:a + int(seconds * rate)]
    mono = x.mean(axis=1).astype(np.float64)
    if rate != RATE:
        import soxr          # deferred: only a differently sampled file needs it
        mono = soxr.resample(mono, rate, RATE, quality="HQ")
    c = chips(key)                                                    # (bits, period, bins)
    best: Detection | None = None
    for ph in range(phases):
        offset = ph * HOP // phases
        r = _residual(mono, offset)
        if r is None:
            continue
        nb, nf = r.shape
        sigma = float(r.std()) + 1e-9
        fold = np.zeros((PERIOD, nb))
        for p in range(PERIOD):
            fold[p] = r[:, p::PERIOD].sum(axis=1)
        norm = sigma * np.sqrt(nb * nf)
        for s in range(PERIOD):
            t = np.einsum("ipk,pk->i", c[:, (np.arange(PERIOD) + s) % PERIOD, :], fold) / norm
            score = float(np.mean(np.abs(t)))
            if best is None or score > best.score:
                job, ok = _bits_to_job(t)
                best = Detection(False, score, job if ok else None, ok, s, offset, float(np.min(np.abs(t))))
    if best is None:
        return Detection(False, 0.0, None, False, 0, 0, 0.0)
    best.present = best.score >= PRESENT_SCORE and best.crc_ok
    return best


KEY_ENV, KEY_FILE_ENV = "DJAI_WATERMARK_KEY", "DJAI_WATERMARK_KEY_FILE"


def load_key(env=None) -> bytes:
    """The secret key from ``DJAI_WATERMARK_KEY_FILE`` (a file outside Git, mode 600; preferred) or ``DJAI_WATERMARK_KEY``.
    Returns b"" when neither is set. Never logged."""
    env = os.environ if env is None else env
    path = (env.get(KEY_FILE_ENV) or "").strip()
    if path:
        with open(path, "rb") as fh:
            return fh.read().strip()
    return (env.get(KEY_ENV) or "").strip().encode()


def read_file(path: str, key: bytes) -> str:
    """The reader's one line: the invoice number found and its score, or ``no mark``."""
    from .. import SAMPLE_RATE
    from ..audio_io import load
    d = detect(load(path), SAMPLE_RATE, key)
    if d.present and d.job is not None:
        try:
            return f"{invoice_from_payload(d.job)} (score {d.score:.2f}, noise alone about 0.8)"
        except ValueError:
            return f"no mark (payload {d.job} is not an invoice number; score {d.score:.2f})"
    return f"no mark (score {d.score:.2f}, noise alone about 0.8)"


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 2 or a[0] != "read":
        print("usage: python -m djai.lean.generative.watermark read FILE\n"
              f"key: file named by {KEY_FILE_ENV}, or {KEY_ENV}", file=sys.stderr)
        return 2
    try:
        key = load_key()
    except OSError as exc:
        print(f"cannot read the key file ({type(exc).__name__})", file=sys.stderr)
        return 2
    if not key:
        print(f"no key: set {KEY_FILE_ENV} (a file path) or {KEY_ENV}", file=sys.stderr)
        return 2
    try:
        print(read_file(a[1], key))
    except Exception as exc:
        print(f"cannot read {a[1]} ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
