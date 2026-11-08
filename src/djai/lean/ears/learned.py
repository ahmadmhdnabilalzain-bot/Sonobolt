"""Critic 7 (optional) -- a learned "ear": Meta Audiobox Aesthetics.

Model: ``facebook/audiobox-aesthetics`` (Tjandra et al. 2025, arXiv:2502.05139),
a WavLM-based predictor of four axes on a 1-10 scale: CE (content enjoyment),
CU (content usefulness), PC (production complexity), PQ (production quality).
Licence: CC-BY-4.0 (code and checkpoint; parts of the code MIT) -> commercial
use allowed **with attribution** (credit "Audiobox Aesthetics, Meta" + link to
the licence in the app's notices). Checkpoint 415 MB (~0.1 B parameters).

Off by default (``--learned``). Needs ``pip install --no-deps audiobox_aesthetics
rich markdown-it-py mdurl pygments`` (torch, torchaudio, safetensors,
huggingface_hub are already used here; ``submitit`` only for its SLURM CLI),
optionally into a separate dir named by ``DJAI_EARS_PYLIB``, and the weights
(``facebook/audiobox-aesthetics`` via the HF cache / ``HF_HOME``, or a local
``checkpoint.pt`` in ``AUDIOBOX_CKPT``).
Measured here (2 shared CPUs, torch CPU): load 7 s, ~8 s per 10 s window
(~0.8x real time), 1.06 GB RSS. A set is scored on seams + one window per
song, so a 1-hour set (~15 songs) costs ~5 minutes.

How it is used: 10 s windows centred on each overlap and handover are scored
against 10 s windows from the solo part of the same two songs. A seam whose
CE or PQ falls > 0.5 below the weaker of its two songs is reported, capped at
severity 0.6 -- the model was trained on general audio/music ratings, not DJ
transitions, so it is a second opinion, never the deciding vote.

Verdict on real mixes (5 Nov 2026, ``tools/qa/learned_ear_eval.py``; numbers in docs/PROGRESS.md):
leave it off. It catches gross damage: masters CE 7.27 / PQ 8.03, the same windows clipped by
20 dB PQ 4.51 (AUC 1.00), low-passed at 2.5 kHz PQ 6.67 (AUC 0.92), two songs summed with no beat
match PQ 7.57 (AUC 0.85). It does not rank DJ work: on new10 its seam scores do not follow the
critic (|Spearman| <= 0.35, n = 9 per mix), the worst render's transitions score higher on CE than
the later renders' (7.42 against 6.95), and it raises more findings on the best render than on
the worst (5 against 3). Measured with 4 threads on a shared CPU: 2.5 to 4 s per window, 53 to 79 s
for a 15-minute set of 10 songs.

Rejected for the product (licence): SongEval toolkit (README: CC BY-NC-SA 4.0;
MuQ backbone CC-BY-NC); MusicEval/MOS-style speech models (NISQA, UTMOS: speech
only). Possible later: PAM (MIT code, MS-CLAP MIT weights; text-prompted
quality via CLAP similarity), LAION-CLAP (``laion/clap-htsat-unfused``,
Apache-2.0 card, already pinned in ``djai.clap_model``) for prompt-based
"smooth DJ transition" vs "clashing" scores -- untested as a quality signal.
"""
from __future__ import annotations

import os
import sys

import numpy as np

from .common import Finding, ramp, resample, to_mono

WINDOW_S = 10.0
DROP = 0.5
_PRED = None


def _extend_path() -> None:
    """``DJAI_EARS_PYLIB``: extra import dir (e.g. a ``pip --target --no-deps`` install
    kept outside the main environment)."""
    extra = os.environ.get("DJAI_EARS_PYLIB")
    if extra and extra not in sys.path:
        sys.path.insert(0, extra)


def available() -> bool:
    _extend_path()
    try:
        import audiobox_aesthetics  # noqa: F401 - deferred: optional model package, probed only when asked for
        return True
    except Exception:   # noqa: BLE001
        return False


def _predictor():
    global _PRED
    if _PRED is None:
        from audiobox_aesthetics.infer import initialize_predictor  # deferred: optional model package (pulls torch)
        ckpt = os.environ.get("AUDIOBOX_CKPT")
        _PRED = initialize_predictor(ckpt) if ckpt else initialize_predictor()
    return _PRED


def score(x: np.ndarray, rate: int) -> dict:
    import torch  # deferred: torch is heavy and only the learned critic needs it
    y = resample(to_mono(x), rate, 16000)
    wav = torch.from_numpy(np.ascontiguousarray(y, np.float32))[None, :]
    res = _predictor().forward([{"path": wav, "sample_rate": 16000}])[0]
    return {k: round(float(v), 3) for k, v in res.items()}


def critique(ctx) -> list[Finding]:
    if not available():
        ctx.notes.append("learned ear skipped: audiobox_aesthetics not installed "
                         "(pip install --no-deps audiobox_aesthetics; CC-BY-4.0)")
        return []
    tl = ctx.timeline
    out = []
    ctx.learned_scores = {"model": "facebook/audiobox-aesthetics (CC-BY-4.0)", "windows": []}
    solo = {}
    for d in tl.decks:
        a, b = d["solo_s"]
        if b - a < 2 * WINDOW_S:
            continue
        c = 0.5 * (a + b)
        solo[d["name"]] = score(ctx.seg(c - WINDOW_S / 2, c + WINDOW_S / 2, mono=False), ctx.rate)
        ctx.learned_scores["windows"].append({"what": f"solo {d['name']}", "t": c, **solo[d["name"]]})
    for s in tl.seams:
        c = 0.5 * (s["overlap_start_s"] + s["handover_s"])
        r = score(ctx.seg(c - WINDOW_S / 2, c + WINDOW_S / 2, mono=False), ctx.rate)
        ctx.learned_scores["windows"].append({"what": f"transition {s['index'] + 1}", "t": c, **r})
        refs = [solo[n] for n in (s["out"], s["in"]) if n in solo]
        if not refs:
            continue
        for ax in ("CE", "PQ"):
            base = min(x[ax] for x in refs)
            drop = base - r[ax]
            if drop > DROP:
                out.append(Finding(
                    "learned", f"learned_{ax.lower()}_drop", c, min(0.6, ramp(drop, DROP, 2.0, 0.2, 0.6)),
                    f"Learned ear: {ax} dips in transition {s['index'] + 1}",
                    f"Audiobox Aesthetics rates the transition {drop:.2f} lower on "
                    f"{'enjoyment' if ax == 'CE' else 'production quality'} than either song alone "
                    "(advisory; model not trained on DJ mixes).",
                    {"axis": ax, "transition": r, "songs": refs},
                    {"action": "inspect", "param": "see other findings for this seam"},
                    {"seam": s["index"], "out": s["out"], "in": s["in"]}))
    return out
