"""Training data: the licence gate, listening-free audits, and the mix recipe. Audio stays on disk and is never committed.

The manifest is a JSON list. One entry per stem file: ``path, stem, group, split, licence, source_url, sha256, frames``.
Optional: ``dry`` (rendered with no room), ``bpm`` with ``bar_frames`` (starts on a downbeat, so stems can be beat-locked).
``group`` is who or what made it (singer, kit, song). A group lives in one split only, so nothing leaks into the test.

Every example is a pure function of (seed, index). Resume needs no loader state, and worker count can't change the data.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr
from scipy.signal import fftconvolve

from ..limiter import gain_curve
from . import SAMPLE_RATE, STEMS

# Licences usable commercially for training, read at the source. NC and ND variants are refused. Share-alike and
# sample-library renders (Slakh, AAM, StemGMD) stay out until counsel answers: see docs/OWN-STEMS-PLAN.md.
ALLOWED_LICENCES = {"CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "own-code", "owner-grant"}


class DataError(ValueError):
    """The data would break a rule. Training must not start."""


def load_manifest(path: str | Path) -> list[dict]:
    root = Path(path).parent
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    groups: dict[str, str] = {}
    for it in items:
        for key in ("path", "stem", "group", "split", "licence", "frames"):
            if key not in it:
                raise DataError(f"{it.get('path', it)}: no {key}")
        if it["licence"] not in ALLOWED_LICENCES:
            raise DataError(f"{it['path']}: licence {it['licence']!r} is not allowed")
        if it["licence"] != "own-code" and not it.get("source_url"):
            raise DataError(f"{it['path']}: licence needs a source_url where it was read")
        if it["licence"].startswith("CC-BY") and not it.get("attribution"):
            raise DataError(f"{it['path']}: CC BY needs its attribution recorded")
        if not it.get("sha256"):
            raise DataError(f"{it['path']}: no sha256, so nothing would show the file changed")
        name = Path(it["path"])
        if name.is_absolute() or ".." in name.parts or name.suffix.lower() not in (".wav", ".flac"):
            raise DataError(f"{it['path']}: must be a .wav or .flac under the manifest's folder (MP3 seeks and lengths aren't exact)")
        if it["stem"] not in STEMS:
            raise DataError(f"{it['path']}: stem {it['stem']!r}")
        if it["split"] not in ("train", "val", "test"):
            raise DataError(f"{it['path']}: split {it['split']!r}")
        if groups.setdefault(it["group"], it["split"]) != it["split"]:
            raise DataError(f"group {it['group']!r} is in two splits: test results would be false")
        it["path"] = str(root / it["path"])
    return items


def manifest_hash(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def audit_files(items: Iterable[dict], deep: bool = True) -> list[str]:
    """Problems that need no listening. An empty list means clean. Reads in blocks, so memory doesn't grow with file size.
    ``deep=False`` reads headers only: seconds, for the start of a paid run. The data gate runs the deep one first."""
    problems, seen = [], {}
    for it in items:
        p = it["path"]
        try:
            info = sf.info(p)
        except (RuntimeError, OSError) as exc:
            problems.append(f"{p}: unreadable ({exc})")
            continue
        if info.samplerate != SAMPLE_RATE:
            problems.append(f"{p}: {info.samplerate} Hz")
        if info.channels > 2:
            problems.append(f"{p}: {info.channels} channels")
        if info.frames != it["frames"]:
            problems.append(f"{p}: {info.frames} frames, manifest says {it['frames']}")
        if not deep:
            continue
        total, clipped, energy, n = 0.0, 0, 0.0, 0
        samples = hashlib.sha256()               # of the audio, not the file: float WAV headers carry a time stamp
        for block in sf.blocks(p, blocksize=1 << 18, dtype="float32", always_2d=True):
            if not np.isfinite(block).all():
                problems.append(f"{p}: NaN or infinity")
                break
            samples.update(block.tobytes())
            clipped += int((np.abs(block) >= 0.999).sum())
            total += float(block.sum())
            energy += float((block.astype(np.float64) ** 2).sum())
            n += block.size
        if n:
            if clipped / n > 1e-3:
                problems.append(f"{p}: {100 * clipped / n:.2f}% clipped")
            if abs(total / n) > 0.01:
                problems.append(f"{p}: DC offset {total / n:.3f}")
            if energy / n < 1e-7:
                problems.append(f"{p}: silent")
        if it.get("sha256") and it["sha256"] != _sha256(p):
            problems.append(f"{p}: hash differs from the manifest")
        digest = samples.hexdigest()
        if digest in seen and seen[digest] != it["group"]:
            problems.append(f"{p}: same audio in groups {seen[digest]} and {it['group']}")
        seen.setdefault(digest, it["group"])
    return problems


@dataclass(frozen=True)
class MixRecipe:
    """One value each, traced to docs/STEM-SEPARATION-STUDY.md section 11. Changing one is a design change, not a trial."""
    chunk_s: float = 11.0                # SCNet's anchor result. Longer context helped HT Demucs +0.53 dB
    level_db: float = -20.0              # every stem starts here, so the gain range below means the same for all
    gain_db: float = 10.0                # +- range, BSRNN's
    drop: tuple[float, ...] = (0.10, 0.17, 0.10, 0.10)  # chance a stem is absent (drums bass other vocals). Measured rate, floor 10%
    speed_p: float = 0.2                 # share of stems resampled. Mattered with small data: Demucs v2 +0.48 dB
    speed_semitones: float = 2.0
    limiter_db: float = 9.0              # drive up to this: research sets -16 LUFS, commercial -8 (LimitAug)
    ceiling: float = 0.98
    locked_from: float = 0.9             # last 10% of the run: half the examples beat-locked, the hard real case
    locked_p: float = 0.5
    duck_p: float = 0.3                  # share of locked mixes with sidechain pump on bass and other. Practice, not measured
    room_p: float = 0.7                  # dry renders need a room: they don't arrive with one
    saturate_p: float = 0.2              # bass and other only: distorted guitars and synths. LarsNet uses tanh likewise


def _room(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Our own synthetic room: decaying noise, different per channel. RT 0.2-2 s, wet 5-40%."""
    m = int(rng.uniform(0.2, 2.0) * SAMPLE_RATE)
    ir = rng.standard_normal((m, x.shape[1])) * np.exp(-6.9 * np.arange(m) / m)[:, None]
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True))
    wet = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in range(x.shape[1])], axis=1)
    return x + rng.uniform(0.05, 0.4) * wet.astype(np.float32)


def _read(it: dict, start: int, n: int) -> np.ndarray:
    x, sr = sf.read(it["path"], start=max(0, start), frames=n, dtype="float32", always_2d=True)
    if sr != SAMPLE_RATE:
        raise DataError(f"{it['path']}: {sr} Hz")
    return np.pad(x, ((0, n - len(x)), (0, 0))) if len(x) < n else x


def _stereo(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    if x.shape[1] == 1:                  # mono source: place it with constant power
        a = rng.uniform(0.2, 0.8) * np.pi / 2
        return np.concatenate((x * np.cos(a), x * np.sin(a)), axis=1)
    return x[:, ::-1].copy() if rng.random() < 0.5 else x


class MixDataset:
    """Index -> (mix C,L; stems K,C,L) as float32. Stems always sum to the mix, including after the limiter.

    The limiter is one gain curve applied to every stem alike, so the sum holds (the LimitAug construction). Held-out
    splits get the mix recipe without speed, room or saturation, and never beat-locking, so numbers stay comparable.
    """

    def __init__(self, items: list[dict], split: str, recipe: MixRecipe = MixRecipe(), seed: int = 0,
                 total_examples: int = 0):
        self.recipe, self.seed, self.total, self.split = recipe, seed, total_examples, split
        self.training = split == "train"
        self.n = int(recipe.chunk_s * SAMPLE_RATE)
        self.pools = {s: [it for it in items if it["stem"] == s and it["split"] == split] for s in STEMS}
        missing = [s for s, p in self.pools.items() if not p]
        if missing:
            raise DataError(f"split {split!r} has no {missing}")
        # tempos all instrument stems share. Real vocals carry no tempo, so a locked mix takes them as they come
        self.bpms = sorted(set.intersection(*[{it["bpm"] for it in self.pools[s] if it.get("bpm")} for s in STEMS if s != "vocals"]))

    def _stem(self, s: str, rng: np.random.Generator, bpm: float | None, bar: int) -> np.ndarray:
        r, n = self.recipe, self.n
        pool = [it for it in self.pools[s] if it.get("bpm") == bpm] if bpm else []
        bpm = bpm if pool else None
        pool = pool or self.pools[s]
        it = pool[rng.integers(len(pool))]
        ratio = 1.0
        if self.training and not bpm and rng.random() < r.speed_p:
            ratio = 2.0 ** (rng.uniform(-r.speed_semitones, r.speed_semitones) / 12)
        need = int(np.ceil(n * ratio)) + 16
        if bpm:                          # same bar position in every stem: hits and notes land together
            bars = max(1, (it["frames"] - need) // it["bar_frames"])
            start = (bar % bars) * it["bar_frames"]
        else:
            start = int(rng.integers(0, max(1, it["frames"] - need)))
        x = _read(it, start, need)
        if ratio != 1.0:
            x = soxr.resample(x, SAMPLE_RATE, int(SAMPLE_RATE / ratio), quality="HQ").astype(np.float32)
        x = x[:n] if len(x) >= n else np.pad(x, ((0, n - len(x)), (0, 0)))
        x = _stereo(x, rng)
        if it.get("dry") and self.training and rng.random() < r.room_p:
            x = _room(x, rng)
        if self.training and s in ("bass", "other") and rng.random() < r.saturate_p:
            k = rng.uniform(1.0, 8.0)
            x = np.tanh(k * x / (np.abs(x).max() + 1e-9)) / k
        rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
        if rms < 1e-4:                   # nearly silent part of the file: leave it silent, don't raise its noise
            return np.zeros_like(x)
        x = x / rms * 10.0 ** ((r.level_db + rng.uniform(-r.gain_db, r.gain_db)) / 20)
        return -x if rng.random() < 0.5 else x

    def __len__(self) -> int:
        return 1 << 62

    def __getitem__(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        r = self.recipe
        rng = np.random.default_rng((self.seed, 1 if self.training else 2, int(index)))
        locked = bool(self.training and self.bpms and index >= r.locked_from * self.total and rng.random() < r.locked_p)
        bpm = float(self.bpms[rng.integers(len(self.bpms))]) if locked else None
        bar = int(rng.integers(1 << 16))
        stems = [np.zeros((self.n, 2), np.float32) if rng.random() < d else self._stem(s, rng, bpm, bar)
                 for s, d in zip(STEMS, r.drop)]
        if not any(x.any() for x in stems):        # never train on silence
            k = int(rng.integers(len(STEMS)))
            stems[k] = self._stem(STEMS[k], rng, None, bar)
        if locked and rng.random() < r.duck_p:
            beat = int(60.0 / bpm * SAMPLE_RATE)
            t = (np.arange(self.n) % beat) / SAMPLE_RATE
            depth = 1.0 - 10.0 ** (-rng.uniform(3.0, 9.0) / 20)
            env = (1.0 - depth * np.exp(-t / rng.uniform(0.1, 0.25))).astype(np.float32)[:, None]
            stems[1], stems[2] = stems[1] * env, stems[2] * env
        y = np.stack(stems)                         # K, L, C
        mix = y.sum(axis=0)
        k = r.ceiling * 10.0 ** (rng.uniform(0.0, r.limiter_db) / 20) / (float(np.abs(mix).max()) + 1e-9)
        g = gain_curve(mix * k, r.ceiling, SAMPLE_RATE)[None, :, None]
        y = (y * k * g).transpose(0, 2, 1).astype(np.float32)   # K, C, L
        return y.sum(axis=0), y


def audited(manifest: str | Path) -> bool:
    """The deep audit passed on exactly this manifest."""
    record = Path(str(manifest) + ".audited")
    return record.exists() and record.read_text() == manifest_hash(manifest)


def main(argv=None) -> int:
    """The data gate: python -m djai.lean.stems_own.data MANIFEST. Reads every file. Exit 0 only when all is clean,
    and only then writes the record ``train`` asks for."""
    manifest = (argv if argv is not None else sys.argv[1:])[0]
    items = load_manifest(manifest)
    problems = audit_files(items)
    report = {split: audit_mixes(MixDataset(items, split), count=256) for split in ("train", "val")}
    problems += [q for r in report.values() for q in r["problems"]]
    print(json.dumps({"files": len(items), "report": report, "problems": problems[:200]}, indent=1))
    if not problems:
        Path(str(manifest) + ".audited").write_text(manifest_hash(manifest))
    return 1 if problems else 0


def collate(batch: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    return np.stack([b[0] for b in batch]), np.stack([b[1] for b in batch])


def audit_mixes(ds: MixDataset, start: int = 0, count: int = 64) -> dict:
    """Listening-free checks of what training will actually see. ``problems`` empty means clean."""
    resid, peaks, present, corr, rms, problems = [], [], [], [], [], []
    for i in range(start, start + count):
        mix, y = ds[i]
        if not (np.isfinite(mix).all() and np.isfinite(y).all()):
            problems.append(f"example {i}: NaN or infinity")
            continue
        resid.append(10 * np.log10(np.mean((y.sum(axis=0) - mix) ** 2) + 1e-30) - 10 * np.log10(np.mean(mix ** 2) + 1e-30))
        peaks.append(float(np.abs(mix).max()))
        rms.append(10 * np.log10(np.mean(mix ** 2) + 1e-30))
        present.append([float((s ** 2).mean()) > 1e-9 for s in y])
        for a in range(len(y)):
            for b in range(a + 1, len(y)):
                na, nb = np.linalg.norm(y[a]), np.linalg.norm(y[b])
                if na > 1e-4 and nb > 1e-4:
                    corr.append(abs(float((y[a] * y[b]).sum() / (na * nb))))
    if not resid:
        return {"problems": problems or ["no examples"]}
    if max(resid) > -80:
        problems.append(f"stems don't sum to the mix: {max(resid):.1f} dB")
    if max(peaks) > ds.recipe.ceiling * 1.001:
        problems.append(f"peak {max(peaks):.3f} over the ceiling")
    if corr and float(np.median(corr)) > 0.5:
        problems.append(f"stems look like the same audio: median correlation {np.median(corr):.2f}")
    if not all(any(p[k] for p in present) for k in range(len(STEMS))):
        problems.append("a stem never appears")
    return {"problems": problems, "sum_db_worst": round(float(max(resid)), 1), "peak_max": round(float(max(peaks)), 3),
            "mix_rms_db_p5_p95": [round(float(v), 1) for v in np.percentile(rms, [5, 95])],
            "stem_present_share": {s: round(float(np.mean([p[k] for p in present])), 2) for k, s in enumerate(STEMS)},
            "stem_correlation_median": round(float(np.median(corr)), 3) if corr else None}


if __name__ == "__main__":
    sys.exit(main())
