"""Model files and pluggable backends: nothing loads without a verified manifest, and nothing is downloaded.

A model directory is trusted only when it holds ``manifest.json`` with a commercial-use licence and, for every
required file, the byte size and SHA-256 of the file on disk (the same rule ``lean.tagger`` applies to Cnn14).
Weights are never committed (DJAI-037); a directory is installed by the owner and its address is recorded in
docs/SETUP.md.

``TextAudioBackend`` is the interface for text-to-audio matching. No backend that passes our weights-and-provenance
bar is installed yet, so ``find`` uses the AudioSet vocabulary backend (``find.py``) until one is registered here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Protocol

import numpy as np

from ..filehash import sha256_file
from .audio import Clip

COMMERCIAL_LICENCES = {"cc-by-4.0", "cc0-1.0", "apache-2.0", "mit", "bsd-3-clause", "bsd-2-clause"}


class ModelMissing(RuntimeError):
    """The model directory or its manifest does not exist: nothing installed."""


class ModelRefused(RuntimeError):
    """The directory exists but fails the manifest, size, hash or licence check, so it is not used."""


class BackendUnavailable(RuntimeError):
    """No usable backend of that name: not registered, not installed or refused."""


def verify_dir(root: str | Path, required: tuple[str, ...]) -> dict:
    """The manifest of ``root`` after checking licence, listed files, sizes and SHA-256. Raises on any mismatch."""
    root = Path(root)
    path = root / "manifest.json"
    if not path.is_file():
        raise ModelMissing(f"No manifest.json in {root.name}.")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ModelRefused("manifest.json is not readable JSON.") from exc
    licence = str(manifest.get("licence", "")).lower()
    if licence not in COMMERCIAL_LICENCES or manifest.get("commercial_use") is not True:
        raise ModelRefused(f"Licence {manifest.get('licence')!r} is not on the commercial-use list.")
    assets = manifest.get("assets")
    if not isinstance(assets, dict):
        raise ModelRefused("manifest.json lists no assets.")
    for name in required:
        info = assets.get(name)
        file = root / name
        if (not isinstance(info, dict) or not file.is_file() or file.stat().st_size != info.get("bytes")
                or sha256_file(file) != info.get("sha256")):
            raise ModelRefused(f"Asset {name} is missing or does not match its manifest.")
    return manifest


class TextAudioBackend(Protocol):
    """A text and audio encoder that share one embedding space (CLAP-style). Embeddings are L2-normalised rows."""

    name: str
    licence: str

    def embed_text(self, texts: list[str]) -> np.ndarray: ...

    def embed_audio(self, clips: list[Clip]) -> np.ndarray: ...


_REGISTRY: dict[str, Callable[[], TextAudioBackend]] = {}


def register_backend(name: str, factory: Callable[[], TextAudioBackend]) -> None:
    """Make a backend selectable by name; the factory runs its own ``verify_dir`` when first used."""
    _REGISTRY[name] = factory


def backend(name: str) -> TextAudioBackend:
    if name not in _REGISTRY:
        raise BackendUnavailable(f"No text-to-audio backend named {name!r} is registered.")
    try:
        return _REGISTRY[name]()
    except (ModelMissing, ModelRefused) as exc:
        raise BackendUnavailable(str(exc)) from exc


def registered() -> list[str]:
    return sorted(_REGISTRY)
