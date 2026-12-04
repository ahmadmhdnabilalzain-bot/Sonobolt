"""Training data for the 3-stem student (OWN-3STEM-MODEL.md sections 1, 6, 7).

Sources (all deterministic in (seed, global item index), so a resumed run continues the data order):
  * real: the licence-safe set's TUNE half only. A track is trainable only if ``stems_split.assign`` puts it in "tune"
    AND the index's own ``split`` is not "test" (the stricter of the two). The 15 held-out tracks are never read:
    ``Tracks`` refuses them by id and ``assert_no_heldout`` re-checks every id that reaches a batch (test_own3.py).
  * drums: StemGMD / E-GMD clips (CC BY 4.0) under ``<data>/drums`` -- the rhythm side of a remix.
  * teacher: ``<data>/teacher/<id>/{mix,rhythm,vocals}.wav`` made by the current cascade; melody = mix - rhythm - vocals.
Targets (3 Dec amendment, bass separate): drums (kick, snare, hats, percussion), bass (bass guitar, 808), vocals, and melody =
mix - drums - bass - vocals; rhythm = drums + bass is a derived training term. StemGMD/E-GMD items have a silent bass target.
Teacher items may carry drums.wav + bass.wav; with only rhythm.wav they supervise rhythm, vocals and melody (mask).
Augmentation is pitch-free: cross-song remix (drums X, bass W, vocals Y, melody Z), gain -6..+6 dB per stem, channel swap,
polarity flip of the whole item, soft limiter on the sum. Chunks are 8-10 s.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from torch.utils.data import Dataset

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "qa"))
sys.path.insert(0, str(ROOT / "tools" / "qa" / "stembench"))
import licence_safe as LS  # noqa: E402
import stems_split  # noqa: E402

RATE = 44100
ROLES = ("drums", "bass", "vocals", "melody")      # target order; rhythm = drums + bass
AUDIO_EXT = (".wav", ".flac")


# --------------------------------------------------------------------------- the split (the guard)
def split_sides() -> dict[str, str]:
    """{track id: 'tune' | 'held-out'} from the project's fixed rule (tools/qa/stems_split.py)."""
    return stems_split.assign(stems_split.licence_safe_clips())


def heldout_ids(index: list[dict] | None = None) -> set[str]:
    """Every track that must never train: stems_split's held-out half plus the index's own 'test' split."""
    index = index or LS.load_index()
    side = split_sides()
    return {t["id"] for t in index if side.get(t["id"]) == stems_split.HELD_OUT or t.get("split") == "test"}


def tune_entries(index: list[dict] | None = None) -> list[dict]:
    index = index or LS.load_index()
    bad = heldout_ids(index)
    return [t for t in index if t["id"] not in bad]


VAL_SALT, VAL_TRACKS = "own3-val-20261203:", 3


def val_split(index: list[dict] | None = None, n: int = VAL_TRACKS) -> tuple[list[dict], list[dict]]:
    """(train entries, validation entries): ``n`` tune tracks, fixed by a hash of the id (same in every stage and run),
    are set aside for checkpoint selection and the stop rule and are never trained on. Held-out tracks are in neither."""
    tune = sorted(tune_entries(index), key=lambda e: hashlib.sha256((VAL_SALT + e["id"]).encode()).hexdigest())
    return tune[n:], tune[:n]


def assert_no_heldout(ids, bad: set[str] | None = None) -> None:
    bad = heldout_ids() if bad is None else bad
    hit = sorted(set(ids) & bad)
    if hit:
        raise SystemExit(f"held-out tracks reached the training set: {hit}")


def refuse_heldout_paths(folder: Path, bad: set[str] | None = None) -> None:
    """A directory of teacher mixes or drum clips must not contain a held-out track's id in any entry name."""
    bad = heldout_ids() if bad is None else bad
    for p in Path(folder).iterdir():
        for b in bad:
            if b in p.name:
                raise SystemExit(f"{p}: names held-out track {b}; it may not be used for training")


# --------------------------------------------------------------------------- sources
def rhythm_of(stems: dict[str, np.ndarray]) -> np.ndarray:
    """rhythm = drums + bass (the index's drums role includes percussion; 808 sits in whichever file the author used)."""
    parts = [stems[k] for k in ("drums", "bass") if k in stems]
    n = max(len(p) for p in parts)
    return sum(np.pad(p, ((0, n - len(p)), (0, 0))) for p in parts)


class Tracks:
    """Tune-half licence-safe tracks (minus the fixed validation tracks of ``val_split``) as {drums, bass, vocals, melody} float32 arrays, read lazily and cached."""

    def __init__(self, root: Path, entries: list[dict] | None = None, preload: bool = False):
        self.root = Path(root)
        LS.refuse_restricted(self.root)
        self.entries = val_split()[0] if entries is None else entries
        assert_no_heldout([e["id"] for e in self.entries])
        self.cache: dict[str, dict[str, np.ndarray]] = {}
        if preload:
            for e in self.entries:
                self.get(e["id"])

    def ids(self) -> list[str]:
        return [e["id"] for e in self.entries]

    def get(self, tid: str) -> dict[str, np.ndarray]:
        assert_no_heldout([tid])
        if tid not in self.cache:
            e = next(x for x in self.entries if x["id"] == tid)
            s = LS.read_track(e, self.root)
            n = max(len(v) for v in s.values())
            z = np.zeros((n, 2), np.float32)
            pad = lambda v: np.pad(v, ((0, n - len(v)), (0, 0))).astype(np.float32)  # noqa: E731
            self.cache[tid] = {k: pad(s[k]) if k in s else z for k in ROLES}      # an absent role is silence
        return self.cache[tid]


def list_audio(folder: Path) -> list[Path]:
    folder = Path(folder)
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in AUDIO_EXT) if folder.exists() else []


def read_chunk(path: Path, start: int, frames: int) -> np.ndarray:
    x, rate = sf.read(str(path), start=start, frames=frames, dtype="float32", always_2d=True)
    if rate != RATE:
        raise SystemExit(f"{path}: sample rate {rate}, expected {RATE}; resample once before training")
    x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
    return np.pad(x, ((0, frames - len(x)), (0, 0))) if len(x) < frames else x


def teacher_dirs(folder: Path) -> list[Path]:
    folder = Path(folder)
    if not folder.exists():
        return []
    return sorted(d for d in folder.iterdir() if d.is_dir() and all((d / f"{k}.wav").exists() for k in ("mix", "rhythm", "vocals")))


# --------------------------------------------------------------------------- dataset
def window(rng: np.random.Generator, total: int, chunk: int) -> int:
    return int(rng.integers(0, max(1, total - chunk + 1)))


class Own3Data(Dataset):
    """Item i = deterministic function of (seed, start + i): ``(mix (2,t), stems (4,2,t) = drums, bass, vocals, melody, weight, mask (5,))``.
    ``mix_probs`` picks the source: real_remix (rhythm X, vocals Y, melody Z from tune tracks), real_plain (one song, only
    gain), drums_remix (StemGMD/E-GMD drums as rhythm, vocals and melody from tune tracks), teacher (cascade labels)."""

    def __init__(self, tracks: Tracks | None, drums_dir: Path | None, teacher_dir: Path | None, chunk: int, length: int,
                 seed: int, mix_probs: dict[str, float], teacher_weight: float = 1.0, start: int = 0,
                 gain_db: float = 6.0):
        self.tracks, self.chunk, self.length, self.seed, self.start = tracks, chunk, length, seed, start
        self.drums = list_audio(drums_dir) if drums_dir else []
        self.teachers = teacher_dirs(teacher_dir) if teacher_dir else []
        bad = heldout_ids()
        for folder in (drums_dir, teacher_dir):
            if folder and Path(folder).exists():
                LS.refuse_restricted(folder)
                refuse_heldout_paths(Path(folder), bad)
        self.ids = tracks.ids() if tracks else []
        assert_no_heldout(self.ids, bad)
        have = {"real_remix": bool(self.ids), "real_plain": bool(self.ids), "drums_remix": bool(self.drums and self.ids),
                "teacher": bool(self.teachers)}
        probs = {k: float(v) for k, v in mix_probs.items() if have.get(k) and v > 0}
        if not probs:
            raise SystemExit("no usable data: need tune tracks (--data/licence-safe), drums or teacher mixes")
        s = sum(probs.values())
        self.kinds, self.p = list(probs), np.array([v / s for v in probs.values()])
        self.teacher_weight, self.gain_db = teacher_weight, gain_db
        self.seen: set[str] = set()        # track ids actually drawn (the held-out test inspects this)

    def __len__(self) -> int:
        return self.length

    def _real(self, rng, tid: str, part: str, a: int | None = None) -> np.ndarray:
        """``chunk`` frames of one stem of one track, from window start ``a`` (random when None)."""
        self.seen.add(tid)
        s = self.tracks.get(tid)[part]
        if len(s) < self.chunk:
            return np.pad(s, ((0, self.chunk - len(s)), (0, 0)))
        a = window(rng, len(s), self.chunk) if a is None else min(a, len(s) - self.chunk)
        return s[a:a + self.chunk].copy()

    def _gain(self, rng) -> float:
        return float(10 ** (rng.uniform(-self.gain_db, self.gain_db) / 20))

    def __getitem__(self, i: int):
        rng = np.random.default_rng((self.seed, self.start + i))
        kind = self.kinds[int(rng.choice(len(self.kinds), p=self.p))]
        w, mask = 1.0, np.ones(5, np.float32)                 # mask: drums, bass, vocals, melody, rhythm labelled
        if kind == "teacher":
            d = self.teachers[int(rng.integers(len(self.teachers)))]
            n = sf.info(str(d / "mix.wav")).frames
            a = window(rng, n, self.chunk)
            mix, r, v = (read_chunk(d / f"{k}.wav", a, self.chunk) for k in ("mix", "rhythm", "vocals"))
            if (d / "drums.wav").exists() and (d / "bass.wav").exists():      # D1 with a bass label (later)
                dr, ba = (read_chunk(d / f"{k}.wav", a, self.chunk) for k in ("drums", "bass"))
            else:                                       # rhythm label only: supervise rhythm, vocals, melody
                dr, ba, mask[:2] = r, np.zeros_like(r), 0.0
            st = np.stack([dr, ba, v, mix - r - v])
            w = self.teacher_weight
        else:
            pick = lambda: self.ids[int(rng.integers(len(self.ids)))]  # noqa: E731
            if kind == "real_plain":                    # one song, one aligned window
                t = pick()
                n = len(self.tracks.get(t)["drums"])
                a = window(rng, n, self.chunk)
                st = np.stack([self._real(rng, t, p, a) for p in ROLES])
            elif kind == "real_remix":                  # drums X, bass W, vocals Y, melody Z
                st = np.stack([self._real(rng, pick(), p) for p in ROLES])
            else:   # drums_remix: a StemGMD/E-GMD clip is the drums; bass is silence (drums-only data)
                f = self.drums[int(rng.integers(len(self.drums)))]
                n = sf.info(str(f)).frames
                r = read_chunk(f, window(rng, n, self.chunk), self.chunk)
                st = np.stack([r, np.zeros_like(r), self._real(rng, pick(), "vocals"), self._real(rng, pick(), "melody")])
            st = st * np.array([self._gain(rng) for _ in range(4)], np.float32)[:, None, None]
        if rng.random() < 0.5:
            st = st[:, :, ::-1]                      # channel swap
        if rng.random() < 0.5:
            st = -st                                  # polarity of the whole item
        mix = st.sum(0)
        peak = float(np.abs(mix).max())
        if peak > 0.99:                              # limiter on the sum: scale all stems so they still add up
            st = st * (0.99 / peak)
            mix = st.sum(0)
        return (torch.from_numpy(mix.T.copy().astype(np.float32)), torch.from_numpy(np.ascontiguousarray(st.transpose(0, 2, 1)).astype(np.float32)),
                torch.tensor(w, dtype=torch.float32), torch.from_numpy(mask))
