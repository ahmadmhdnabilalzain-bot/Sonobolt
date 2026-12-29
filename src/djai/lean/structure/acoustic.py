"""Frame-wise character probabilities of a voice part, for ``ctc_decode`` (DJAI-569).

The model is Meta's Omnilingual ASR CTC 300M (Apache-2.0), the int8 ONNX export published for sherpa-onnx, pinned by
commit and SHA-256. One model holds the Latin, Arabic and Devanagari scripts, so English, French, Spanish, Turkish,
Hindi and Arabic (in either script) take the same path. One row every 20 ms.

Only the symbols a text needs are kept, plus one column for the likeliest of all the others, so a row's maximum stays
the maximum over the whole vocabulary.
"""
from __future__ import annotations

import json
import os
import unicodedata
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from ..stems_local import fetch

RATE = 16000
FRAME_S = 0.02
WINDOW_S, EDGE_S = 30.0, 2.5       # heard in overlapping windows; the rows near a window's edge come from its neighbour
_HOP = 320                         # samples a row
_NOTHING = -30.0                   # log probability of a symbol in a row the model did not give
_URL = ("https://huggingface.co/csukuangfj/sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12/"
        "resolve/6abf1ece20cd2308bdb7d13cd78ec1c44fa4c094/")
FILES = {"model.int8.onnx": "e7c4e54ee4c4c47829cc6667d5d00ed8ea7bef1dcfeef0fce766f77752a2726c",
         "tokens.txt": "a7a044c52cb29cbe8b0dc1953e92cefd4ca16b0ed968177b6beab21f9a7d0b31"}


def weights_dir() -> Path:
    d = os.environ.get("DJAI_ALIGN_WEIGHTS")
    return Path(d) if d else Path.home() / ".cache" / "djai" / "align_weights"


def fetch_all(root: Path | None = None) -> list[Path]:
    """The pinned files (about 350 MB on the first call)."""
    root = root or weights_dir()
    return [fetch(_URL + name, sha, root / name) for name, sha in FILES.items()]


# The second witness of each language (7 wav2vec2 models, 1.2 GB each; Apache-2.0, Turkish CC-BY-4.0): repository,
# commit and the SHA-256 of every file.
LANGUAGE_MODELS: dict = json.loads((Path(__file__).parent / "align_models.json").read_text(encoding="utf-8"))


def fetch_language(language: str, root: Path | None = None) -> Path | None:
    """The folder of the language's own model, downloaded when absent; None for a language without one."""
    spec = LANGUAGE_MODELS.get(language)
    if not spec:
        return None
    folder = (root or weights_dir()) / f"w2v-{language}"
    for name, sha in spec["files"].items():
        fetch(f"https://huggingface.co/{spec['repository']}/resolve/{spec['commit']}/{name}", sha, folder / name)
    return folder


def read_vocabulary(path: Path) -> dict[str, int]:
    """``symbol id`` lines; the space symbol is a line starting with a space."""
    pairs = (line.rsplit(" ", 1) for line in path.read_text(encoding="utf-8").split("\n") if line)
    return {symbol: int(number) for symbol, number in pairs}


def spell(text: str, vocabulary: dict[str, int]) -> list[str]:
    """The text's characters as the model writes them: lower case, no punctuation, marks the model does not know
    dropped. Words are separated by one space."""
    words = []
    for word in unicodedata.normalize("NFKC", text).lower().split():
        kept = []
        for ch in word:
            if not (ch.isalnum() or unicodedata.category(ch).startswith("M")):
                continue
            if ch in vocabulary:
                kept.append(ch)
            else:
                kept += [c for c in unicodedata.normalize("NFD", ch) if c in vocabulary]
        if kept:
            words.append("".join(kept))
    return list(" ".join(words))


@dataclass
class Emissions:
    """``logp``: ``(rows, columns)`` natural log probabilities. Column 0 is the blank, ``column`` gives a character's."""

    logp: np.ndarray
    column: dict[str, int]


QUIET_DB, QUIET_COST = -35.0, 10.0


def silence_gate(emissions: Emissions, wave: np.ndarray) -> Emissions:
    """Where the voice part is ``QUIET_DB`` under its loud level (95th percentile) nothing is being sung: every
    character is marked down there, so no word is placed in a rest."""
    rows = len(emissions.logp)
    padded = np.pad(np.asarray(wave, np.float64)[:rows * _HOP], (0, max(0, rows * _HOP - len(wave))))
    level = 10 * np.log10((padded.reshape(rows, _HOP) ** 2).mean(axis=1) + 1e-14)
    logp = emissions.logp.copy()
    logp[level < np.percentile(level, 95) + QUIET_DB, 1:] -= QUIET_COST
    return Emissions(logp, emissions.column)


def fuse(a: Emissions, b: Emissions) -> Emissions:
    """Two models' rows averaged, over the characters both know (a geometric mean of their probabilities). Both count
    20 ms rows from the same start."""
    shared = [c for c in a.column if c in b.column]
    rows = min(len(a.logp), len(b.logp))
    cols = [[0, *(e.column[c] for c in shared), e.logp.shape[1] - 1] for e in (a, b)]
    logp = (a.logp[:rows][:, cols[0]] + b.logp[:rows][:, cols[1]]) / 2
    return Emissions(logp, {c: i + 1 for i, c in enumerate(shared)})


class Wav2Vec2:
    """One language's wav2vec2 CTC model from a local folder (Hugging Face layout)."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    @cached_property
    def _loaded(self):
        import torch      # deferred with transformers: heavy
        from transformers import Wav2Vec2ForCTC

        model = Wav2Vec2ForCTC.from_pretrained(self.folder).eval()
        raw = json.loads((self.folder / "vocab.json").read_text(encoding="utf-8"))
        vocabulary = {(" " if s == "|" else s.lower()): i for s, i in raw.items() if len(s) == 1}
        return torch, model, vocabulary, model.config.pad_token_id      # the CTC blank; its name differs by model

    @property
    def vocabulary(self) -> dict[str, int]:
        return self._loaded[2]

    def emissions(self, wave: np.ndarray, characters: str | set[str]) -> Emissions:
        torch, model, vocabulary, blank = self._loaded
        wanted = sorted(set(characters) & set(vocabulary))
        ids = [blank, *(vocabulary[c] for c in wanted)]

        def rows_of(x: np.ndarray) -> np.ndarray:
            with torch.inference_mode():
                return model(torch.from_numpy(x[None].astype(np.float32))).logits[0].numpy()

        return Emissions(_windowed(wave, rows_of, ids), {c: i + 1 for i, c in enumerate(wanted)})


def _windowed(wave: np.ndarray, logits_of, ids: list[int]) -> np.ndarray:
    """Rows of the whole recording, heard window by window."""
    rows = max(1, len(wave) // _HOP)
    out = np.full((rows, len(ids) + 1), _NOTHING, np.float32)
    out[:, 0] = 0.0                    # a row no window fills (a model ends a row short) says "blank", not "anything"
    for lo, hi, a, b in windows(len(wave)):
        x = wave[a:b]
        part = columns(logits_of((x - x.mean()) / np.sqrt(x.var() + 1e-7)), ids)
        first, end = lo // _HOP, min(rows, hi // _HOP)
        piece = part[first - a // _HOP:end - a // _HOP]
        out[first:first + len(piece)] = piece
    return out


class Omnilingual:
    """The model, loaded on first use."""

    def __init__(self, root: Path | None = None, threads: int | None = None):
        self.root, self.threads = root, threads

    @cached_property
    def _loaded(self):
        import onnxruntime as ort      # deferred: heavy, only alignment needs it

        model, tokens = fetch_all(self.root)
        options = ort.SessionOptions()
        if self.threads:
            options.intra_op_num_threads = self.threads
        return ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"]), read_vocabulary(tokens)

    @property
    def vocabulary(self) -> dict[str, int]:
        return self._loaded[1]

    def emissions(self, wave: np.ndarray, characters: str | set[str]) -> Emissions:
        """``wave``: mono float32 at ``RATE``. ``characters``: every character the text to be placed uses."""
        session, vocabulary = self._loaded
        wanted = sorted(set(characters) & set(vocabulary))
        ids = [0, *(vocabulary[c] for c in wanted)]
        name = session.get_inputs()[0].name

        def rows_of(x: np.ndarray) -> np.ndarray:
            return session.run(None, {name: x[None].astype(np.float32)})[0][0]

        return Emissions(_windowed(wave, rows_of, ids), {c: i + 1 for i, c in enumerate(wanted)})


def windows(samples: int) -> list[tuple[int, int, int, int]]:
    """``(keep from, keep to, hear from, hear to)`` in samples; the kept spans tile the recording."""
    step, edge = int((WINDOW_S - 2 * EDGE_S) * RATE), int(EDGE_S * RATE)
    out = []
    for lo in range(0, max(samples, 1), step):
        hi = min(samples, lo + step)
        a, b = max(0, lo - edge), min(samples, hi + edge)
        if b - a < RATE:                       # a tail too short to hear alone
            a = max(0, b - int(WINDOW_S * RATE))
        out.append((lo, hi, a - a % _HOP, b))
    return out


def columns(logits: np.ndarray, ids: list[int]) -> np.ndarray:
    """Log softmax over the whole vocabulary, cut to ``ids`` plus the likeliest of the rest."""
    top = logits.max(axis=1, keepdims=True)
    logp = logits - top - np.log(np.exp(logits - top).sum(axis=1, keepdims=True))
    kept = logp[:, ids].copy()
    logp[:, ids] = -np.inf
    return np.concatenate((kept, logp.max(axis=1, keepdims=True)), axis=1).astype(np.float32)
