"""Auxiliary full-band drum-head adapter; no model loading or file publication.

The caller owns source/file identity, subprocess supervision, pinned upstream
installation/checkpoint admission and session lifetime. Arrays are expressed
on the HDEMUCS canonical 44100 Hz stereo timeline, not an encoded-file clock.
"""
from hashlib import sha256

import numpy as np


UPSTREAM_REVISION = "cb4779eedeca4f55ba498df8e234e2b5f4b90aaf"
CHECKPOINT_SHA256 = "d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0"
CONFIG_SHA256 = "17d1649a227f841165bdb4c11a42082898192a1ea3ceab7e7e0b9293d6589dd6"
DRUM_HEADS = ("kick", "snare", "toms", "hh", "ride", "crash")
BROAD_STEMS = ("vocals", "other", "bass", "drums")


def _array(value, *, name, shape=None):
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype("float32")
            or value.ndim != 2 or value.shape[1] != 2 or value.shape[0] <= 0):
        raise ValueError(f"{name} must be nonempty (frames, 2) float32 audio")
    if shape is not None and value.shape != shape:
        raise ValueError(f"{name} frame/channel geometry differs from original")
    if not np.isfinite(value).all():
        raise ValueError(f"{name} contains nonfinite audio")
    # No dtype conversion, resampling, clipping, gain adjustment or alignment.
    return value.copy(order="C")


def _inputs(canonical, broad_stems, sample_rate):
    if type(sample_rate) is not int or sample_rate != 44100:
        raise ValueError("This adapter requires exactly 44100 Hz; normalize upstream")
    original = _array(canonical, name="canonical")
    if not isinstance(broad_stems, dict) or set(broad_stems) != set(BROAD_STEMS):
        raise ValueError("HDEMUCS input must have exact vocals, other, bass, drums stems")
    broad = {name: _array(broad_stems[name], name=name, shape=original.shape)
             for name in BROAD_STEMS}
    return original, broad


def _pcm_hash(value):
    # Explicit canonical byte order; this is a decoded PCM hash, not WAV SHA.
    return sha256(value.astype("<f4", copy=False).tobytes(order="C")).hexdigest()


def _assemble(original, broad, drum_heads):
    if not isinstance(drum_heads, dict) or set(drum_heads) != set(DRUM_HEADS):
        raise ValueError("DrumSep output must have exact six drum heads")
    heads = {name: _array(drum_heads[name], name=name, shape=original.shape)
             for name in DRUM_HEADS}
    nonkick = np.zeros(original.shape, dtype=np.float64)
    for name in DRUM_HEADS[1:]:
        nonkick += heads[name].astype(np.float64)
    drum_sum = nonkick + heads["kick"].astype(np.float64)
    broad_sum = np.zeros(original.shape, dtype=np.float64)
    for value in broad.values():
        broad_sum += value.astype(np.float64)
    # Residuals remain separate. Assigning them to kick/percussion would
    # disguise leakage as an identified instrument.
    residuals = {
        "drum_separation": broad["drums"].astype(np.float64) - drum_sum,
        "broad_separation": original.astype(np.float64) - broad_sum,
    }
    groups = {
        "vocals": broad["vocals"].copy(),
        "melodic": broad["other"].copy(),
        "bass": broad["bass"].copy(),
        "kick": heads["kick"].copy(),
        "nonkick_percussion": nonkick,
    }
    return {
        "groups": groups,
        "drum_heads": heads,
        "residuals": residuals,
        "metadata": {
            "schema": "kit-stem-separation-candidate-v1",
            "sample_rate_hz": 44100,
            "frames": int(original.shape[0]),
            "channels": 2,
            "canonical_origin_frame": 0,
            "normalization_applied": False,
            "resampling_applied": False,
            "alignment_offset_frames": 0,
            "dedicated_clap_head": False,
            "nonkick_members": list(DRUM_HEADS[1:]),
            "canonical_pcm_sha256": _pcm_hash(original),
            "input_drum_pcm_sha256": _pcm_hash(broad["drums"]),
            "broad_pcm_sha256": {name: _pcm_hash(value) for name, value in broad.items()},
            "drum_head_pcm_sha256": {name: _pcm_hash(value) for name, value in heads.items()},
            "arithmetic_dtype": "float64 for additive groups and residuals",
            "quality_verified": False,
            "limitations": [
                "Geometry preservation does not establish clean instrument isolation.",
                "Other is broad melodic accompaniment, not a pure melody stem.",
                "Non-kick percussion may contain claps, but no clap head exists.",
                "Upstream replaces NaN output with zero; no claim of unsanitized model output.",
                "Residuals can contain any source; never treat them as isolated instruments.",
                "Float peaks can exceed full scale; save without per-stem normalization.",
            ],
        },
    }


def assemble_groups(canonical, broad_stems, drum_heads, *, sample_rate):
    """Validate saved/in-memory model output and form the five requested groups."""
    original, broad = _inputs(canonical, broad_stems, sample_rate)
    return _assemble(original, broad, drum_heads)


def separate_drum_kit(canonical, broad_stems, *, session, sample_rate):
    """Run one already admitted MDXNetSession on unchanged full-band drums.

    A ready session is NOT checkpoint proof: the supervised caller must hash
    actual source/checkpoint/config and retain their original identities.
    No network/load/release occurs here. Any inference error propagates.
    """
    original, broad = _inputs(canonical, broad_stems, sample_rate)
    if (getattr(session, "model_name", None) != "drumsep-6stem"
            or getattr(session, "status", None) != "ready"):
        raise ValueError("An admitted ready drumsep-6stem session is required")
    heads = session.infer(broad["drums"].copy(), sample_rate=44100,
                          batch_size=1, overlap=4, progress=False)
    return _assemble(original, broad, heads)
