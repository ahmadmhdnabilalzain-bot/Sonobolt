"""Copyright-free one-shot sound library: fetch, synthesize, normalize, index (DJAI-063).

The engine's transition cues (``fx``) are synthesized; this module adds a
*sample* library of real recordings (kicks, snares, claps, hats, hand
percussion, cymbals, rolls, FX, vinyl, vocal FX) so the engine can work like a
DAW back end with a drum rack. Only sources that may be shipped inside a
commercial product without royalties are used: CC0 / public domain (or CC-BY
with the attribution recorded per file). Every source is listed in ``SOURCES``
with its licence evidence; see ``docs/SOUND-LIBRARY.md``.

Audio never goes into Git. The library lives outside the repository::

    RAW/<source id>/...                 fetched packs, as published (untrusted data)
    RAW/djai-synth/<category>/*.wav     procedurally generated sounds (``synthesize``)
    LIB/<category>/<source>__<name>.wav 44.1 kHz 24-bit, silence trimmed, peak -1 dBFS
    LIB/manifest.json                   one entry per file: SHA-256, licence, features
    LIB/uncertain.jsonl                 files whose class came from features or failed a check

Rebuild::

    python -m djai.lean.sounds fetch RAW          # git sparse checkouts, pinned commits
    python -m djai.lean.sounds synth RAW          # writes RAW/djai-synth
    python -m djai.lean.sounds build RAW LIB      # classify + normalize + manifest
    python -m djai.lean.sounds stats LIB

Use::

    lib = SoundLibrary(LIB)
    e = lib.find("clap", genre="afro_house", brightness=2400.0, seed=7)
    pcm = lib.load(e)                             # (frames, 2) float32 at 44.1 kHz

Classification is rule-based on the published file/folder names (which in all
packs used here name the instrument and articulation), with a feature fallback
(duration, spectral centroid, low-band share, decay, temporal centroid) for
names no rule matches. Every feature fallback and every failed per-category
sanity check is written to ``uncertain.jsonl``. These are heuristics: nothing
here has been listening-checked file by file.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

SAMPLE_RATE = 44100
PEAK_DBFS = -1.0
SUBTYPE = "PCM_24"
MANIFEST = "manifest.json"
UNCERTAIN = "uncertain.jsonl"
SCHEMA = "djai-sound-library/1"
MAX_SECONDS = 20.0
AUDIO_EXT = (".wav", ".flac", ".aif", ".aiff", ".ogg")

CATEGORIES = (
    "kick", "snare", "clap", "hat_closed", "hat_open", "shaker", "perc_conga", "perc_bongo",
    "perc_other", "tom", "cymbal_crash", "cymbal_ride", "roll_fill", "riser", "sweep", "impact",
    "downlifter", "reverse", "vinyl_scratch", "vocal_fx",
)
GENRES = ("house", "afro_house", "amapiano", "reggaeton", "hip_hop", "trap", "world")
ANY = "any"

# --------------------------------------------------------------------------- #
# sources (licence evidence quoted <= 15 words; see docs/SOUND-LIBRARY.md)
# --------------------------------------------------------------------------- #

_VCSL_DIRS = [
    "Idiophones/Struck Idiophones/" + d for d in (
        "Agogo Bells", "Cabasa", "Cajon", "Claps", "Clash Cymbals 1", "Claves", "Cowbells", "Guiro",
        "Shaker, Large", "Shaker, Small", "Shaker - Legacy", "Suspended Cymbal 1", "Suspended Cymbal 2",
        "Tambourine 1", "Tambourine 2", "Triangles", "Woodblock", "Vibraslap", "Slit Drum")
] + [
    "Membranophones/Struck Membranophones/" + d for d in (
        "Bass Drum 1", "Bongos", "Conga", "Darbuka", "Frame Drum", "Snare Drum, Modern 1",
        "Snare Drum, Modern 2", "Tom 1", "Tom 2")
]
_SONIC_PI = ["bd_*", "drum_*", "elec_*", "hat_*", "sn_*", "perc_*", "misc_cineboom.flac", "vinyl_*",
             "ambi_swoosh.flac", "ambi_dark_woosh.flac", "ambi_choir.flac", "tabla_*", "ride_*",
             "tbd_perc_*", "tbd_voctone.flac", "glitch_perc*"]

SOURCES: dict[str, dict] = {
    "vcsl": dict(
        name="Versilian Community Sample Library (VCSL), Versilian Studios",
        url="https://github.com/sgossner/VCSL",
        repo="https://github.com/sgossner/VCSL.git",
        commit="c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e",
        license="CC0-1.0",
        license_url="https://github.com/sgossner/VCSL/blob/master/LICENSE",
        evidence="This collection is under a Creative Commons 0 license.",
        evidence_url="https://github.com/sgossner/VCSL/blob/master/README.md",
        attribution="",
        sparse=["/README.md", "/LICENSE"] + [f"/{d}/" for d in _VCSL_DIRS],
    ),
    "sonic-pi": dict(
        name="Sonic Pi bundled samples (etc/samples, from freesound.org CC0)",
        url="https://github.com/sonic-pi-net/sonic-pi/tree/dev/etc/samples",
        repo="https://github.com/sonic-pi-net/sonic-pi.git",
        commit="df6f17e4625b0451fa2af8accf2e1e641c7ad458",
        license="CC0-1.0",
        license_url="https://github.com/sonic-pi-net/sonic-pi/blob/dev/LICENSE.md",
        evidence="All the bundled samples are individually licensed under a CC0 1.0 Universal",
        evidence_url="https://github.com/sonic-pi-net/sonic-pi/blob/dev/LICENSE.md",
        attribution="",
        # loops (amen break etc.) deliberately excluded: provenance of famous breaks is doubtful
        sparse=["/LICENSE.md", "/etc/samples/README.md"] + [f"/etc/samples/{p}" for p in _SONIC_PI],
    ),
    "karoryfer-swirly-drums": dict(
        name="Swirly Drums, Karoryfer Samples (SFZ Instruments)",
        url="https://github.com/sfzinstruments/karoryfer.swirly-drums",
        repo="https://github.com/sfzinstruments/karoryfer.swirly-drums.git",
        commit="c40dafe0011cb2e54c0c220ff0fa308a11fc60f5",
        license="CC0-1.0",
        license_url="https://github.com/sfzinstruments/karoryfer.swirly-drums/blob/main/license",
        evidence="CC0 1.0 Universal (license file); sfzinstruments.github.io/drums lists CC0-1.0",
        evidence_url="https://sfzinstruments.github.io/drums",
        attribution="",
        extra=["/license"],
        subset=(r"^Samples/[^/]+/[^/]+$", r"_btm|_rear|_reso|_release"),
    ),
    "karoryfer-gogodze-phu-vol-ii": dict(
        name="Gogodze Phu Vol II, Karoryfer Samples (SFZ Instruments)",
        url="https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii",
        repo="https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii.git",
        commit="69a0274cdc39c99c3098cde1bc3789690de86d62",
        license="CC0-1.0",
        license_url="https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii/blob/master/LICENSE",
        evidence="This instrument is open source, and you can do whatever you want with it",
        evidence_url="https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii/blob/master/readme.txt",
        attribution="",
        extra=["/LICENSE", "/readme.txt"],
        subset=(r"^Samples/oh_mic/", ""),
    ),
    "karoryfer-big-rusty-drums": dict(
        name="Big Rusty Drums, Karoryfer Samples (SFZ Instruments)",
        url="https://github.com/sfzinstruments/karoryfer.big-rusty-drums",
        repo="https://github.com/sfzinstruments/karoryfer.big-rusty-drums.git",
        commit="f07ce00df34a46b6b08375be56fe116cf15782bc",
        license="CC0-1.0",
        license_url="https://github.com/sfzinstruments/karoryfer.big-rusty-drums/blob/master/LICENSE",
        evidence="CC0 1.0 Universal (LICENSE file); sfzinstruments.github.io/drums lists CC0-1.0",
        evidence_url="https://sfzinstruments.github.io/drums",
        attribution="",
        extra=["/LICENSE"],
        subset=(r"^Samples/(china|crash|ride|hihat|stack)[^/]*/.*/oh/", r"/brush/|_brush/"),
    ),
    "djai-synth": dict(
        name="DJAI procedural synthesis (djai.lean.sounds.synthesize + djai.lean.fx)",
        url="src/djai/lean/sounds.py",
        license="CC0-1.0",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        evidence="Generated from seeded noise and oscillators; no recorded material is used.",
        evidence_url="src/djai/lean/fx.py",
        attribution="",
    ),
}

# --------------------------------------------------------------------------- #
# entries
# --------------------------------------------------------------------------- #


@dataclass
class SoundEntry:
    path: str                      # relative to the library root (posix)
    category: str
    name: str
    source: str
    license: str
    attribution: str = ""
    sha256: str = ""
    duration_s: float = 0.0
    centroid_hz: float = 0.0       # energy-weighted spectral centroid
    loudness_db: float = 0.0       # RMS dBFS of the loudest 400 ms window (after normalization)
    peak_db: float = 0.0
    low_ratio: float = 0.0         # share of energy below 150 Hz
    attack_s: float = 0.0          # start -> envelope peak (5 ms RMS)
    decay_s: float = 0.0           # envelope peak -> 30 dB below it
    t_centroid: float = 0.5        # energy-weighted time / duration (risers > 0.5)
    channels: int = 2
    genres: list = field(default_factory=lambda: [ANY])
    tags: list = field(default_factory=list)
    origin: str = ""               # source-relative path of the raw file
    derived_from: str = ""         # library path of the parent for derived sounds
    bpm: float | None = None       # tempo-synced FX only
    beats: float | None = None
    method: str = "name"           # "name" | "features" | "synth" | "derived" | "scan"
    uncertain: bool = False
    note: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "SoundEntry":
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        return cls(**known)


def write_manifest(path: str | Path, entries: list[SoundEntry], sources: dict | None = None,
                   **extra) -> Path:
    path = Path(path)
    doc = {
        "schema": SCHEMA,
        "created": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "sample_rate": SAMPLE_RATE,
        "peak_dbfs": PEAK_DBFS,
        "categories": list(CATEGORIES),
        "counts": {c: sum(e.category == c for e in entries) for c in CATEGORIES},
        "sources": {k: {kk: vv for kk, vv in v.items() if kk not in ("sparse", "subset", "extra")}
                    for k, v in (sources or {}).items()},
        **extra,
        "entries": [asdict(e) for e in sorted(entries, key=lambda e: e.path)],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    tmp.replace(path)
    return path


def read_manifest(path: str | Path) -> tuple[list[SoundEntry], dict]:
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != SCHEMA:
        raise ValueError(f"{path}: unknown manifest schema {doc.get('schema')!r}")
    return [SoundEntry.from_dict(d) for d in doc["entries"]], doc


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class SoundLibrary:
    """Index over a normalized library directory (``LIB/<category>/*.wav``).

    Reads ``manifest.json`` when present; otherwise scans the category folders
    and measures every file (source/licence then read ``"unknown"``)."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        mf = self.root / MANIFEST
        if mf.exists():
            self.entries, self.meta = read_manifest(mf)
        else:
            self.entries, self.meta = scan_entries(self.root), {"sources": {}}
        self._by_cat: dict[str, list[SoundEntry]] = {c: [] for c in CATEGORIES}
        for e in sorted(self.entries, key=lambda e: e.path):
            self._by_cat.setdefault(e.category, []).append(e)

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self):
        return iter(self.entries)

    def counts(self) -> dict[str, int]:
        return {c: len(v) for c, v in self._by_cat.items()}

    def entries_for(self, category: str) -> list[SoundEntry]:
        if category not in self._by_cat:
            raise KeyError(f"unknown category {category!r}; expected one of {CATEGORIES}")
        return list(self._by_cat[category])

    def candidates(self, category: str, *, genre: str | None = None, brightness: float | None = None,
                   tags: tuple | list | None = None, strict: bool = False) -> list[SoundEntry]:
        """Filtered, ordered pool ``find`` chooses from (see ``find``)."""
        pool = self.entries_for(category)
        if tags:
            want = set(tags)
            tagged = [e for e in pool if want & set(e.tags)]
            pool = tagged if (tagged or strict) else pool
        if genre is not None:
            exact = [e for e in pool if genre in e.genres]
            neutral = [e for e in pool if ANY in e.genres]
            pool = exact or ([] if strict else (neutral or pool))
        if brightness is not None and len(pool) > 1 and np.isfinite(brightness):
            cents = np.array([max(e.centroid_hz, 1.0) for e in pool])
            if brightness <= 1.0:      # relative: 0 = darkest ... 1 = brightest in this pool
                target = float(np.exp(np.quantile(np.log(cents), float(np.clip(brightness, 0, 1)))))
            else:                      # absolute target centroid in Hz
                target = float(brightness)
            dist = np.abs(np.log(cents / target))
            k = max(min(3, len(pool)), int(np.ceil(len(pool) / 3)))
            pool = [pool[i] for i in np.argsort(dist, kind="stable")[:k]]
        return pool

    def find(self, category: str, *, genre: str | None = None, brightness: float | None = None,
             seed: int = 0, tags: tuple | list | None = None, strict: bool = False) -> SoundEntry:
        """Deterministically pick one sound.

        ``genre``: prefer entries tagged with it, then genre-neutral (``"any"``)
        ones, then the whole category (``strict=True``: only exact matches).
        ``brightness``: a value in [0, 1] picks relative to the pool's centroid
        range (0 darkest); a value > 1 is a target spectral centroid in Hz (e.g.
        the song's own, as in ``fx.choose_fx``). The nearest third (at least 3)
        is kept. Same arguments -> same entry; ``seed`` varies it."""
        pool = self.candidates(category, genre=genre, brightness=brightness, tags=tags, strict=strict)
        if not pool:
            raise LookupError(f"no {category!r} sounds match genre={genre!r} tags={tags!r}")
        key = f"{category}|{genre}|{brightness}|{','.join(tags or ())}".encode()
        rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(key)])
        return pool[int(rng.integers(len(pool)))]

    def path(self, entry: SoundEntry) -> Path:
        return self.root / entry.path

    def load(self, entry: SoundEntry, rate: int = SAMPLE_RATE) -> np.ndarray:
        """Stereo float32 (frames, 2) at ``rate``."""
        x, sr = sf.read(str(self.path(entry)), dtype="float32", always_2d=True)
        x = _to_stereo(x)
        if sr != rate:
            x = _resample(x, sr, rate).astype(np.float32)
        return x

    def verify(self) -> list[str]:
        """Missing files and SHA-256 mismatches (empty list = all good)."""
        problems = []
        for e in self.entries:
            p = self.path(e)
            if not p.exists():
                problems.append(f"missing: {e.path}")
            elif e.sha256 and sha256_file(p) != e.sha256:
                problems.append(f"sha256 mismatch: {e.path}")
        return problems

    def write_manifest(self, path: str | Path | None = None) -> Path:
        return write_manifest(path or self.root / MANIFEST, self.entries, self.meta.get("sources", {}))


def scan_entries(root: str | Path) -> list[SoundEntry]:
    """Entries for ``root/<category>/*.wav`` without a manifest (source unknown)."""
    root = Path(root)
    out = []
    for cat in CATEGORIES:
        for p in sorted((root / cat).glob("*.wav")):
            x, sr = sf.read(str(p), dtype="float32", always_2d=True)
            feats = analyze(x, sr)
            out.append(SoundEntry(path=p.relative_to(root).as_posix(), category=cat, name=p.stem,
                                  source="unknown", license="unknown", sha256=sha256_file(p),
                                  channels=x.shape[1], method="scan", **feats))
    return out


# --------------------------------------------------------------------------- #
# audio helpers
# --------------------------------------------------------------------------- #

def _to_stereo(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return np.ascontiguousarray(x[:, :2])


def _resample(x: np.ndarray, sr: int, rate: int) -> np.ndarray:
    if sr == rate:
        return x
    import soxr
    return soxr.resample(np.asarray(x, dtype=np.float64), sr, rate, quality="VHQ")


def _env(mono: np.ndarray, rate: int, win_s: float = 0.005) -> np.ndarray:
    w = max(1, int(round(win_s * rate)))
    n = len(mono) // w
    if n == 0:
        return np.sqrt(np.mean(mono ** 2, keepdims=True)) if mono.size else np.zeros(1)
    return np.sqrt(np.mean(mono[: n * w].reshape(n, w) ** 2, axis=1))


def trim_silence(x: np.ndarray, rate: int, *, start_db: float = -50.0, end_db: float = -60.0,
                 pre_s: float = 0.002, fade_s: float = 0.010) -> np.ndarray:
    """Cut leading audio below ``start_db`` (re sample peak, keeping ``pre_s``
    before the first louder sample) and trailing audio whose 10 ms RMS stays
    below ``end_db``; a raised-cosine fade of ``fade_s`` ends on zero."""
    x = np.asarray(x, dtype=np.float64)
    a = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    peak = float(a.max()) if a.size else 0.0
    if peak <= 0:
        return x[:0]
    first = int(np.argmax(a > peak * 10 ** (start_db / 20)))
    start = max(0, first - int(pre_s * rate))
    w = max(1, int(0.010 * rate))
    env = _env(a, rate, 0.010)
    loud = np.nonzero(env > peak * 10 ** (end_db / 20))[0]
    end = min(len(x), (int(loud[-1]) + 2) * w) if loud.size else len(x)
    end = max(end, first + 1)
    y = x[start:end].copy()
    nf = min(len(y) // 4, int(fade_s * rate))
    if nf > 1:
        ramp = 0.5 * (1 + np.cos(np.linspace(0, np.pi, nf)))
        y[-nf:] *= ramp[:, None] if y.ndim == 2 else ramp
    return y


def cut_at_peak(x: np.ndarray, rate: int, after_s: float = 0.03) -> np.ndarray:
    """Keep audio up to the 50 ms-RMS envelope peak (+``after_s``, faded): a
    recorded crescendo then ends on its climax like a riser."""
    x = np.asarray(x, dtype=np.float64)
    a = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    w = max(1, int(0.05 * rate))
    end = min(len(x), (int(np.argmax(_env(a, rate, 0.05))) + 1) * w + int(after_s * rate))
    y = x[:end].copy()
    nf = min(len(y) // 4, int(after_s * rate))
    if nf > 1:
        ramp = 0.5 * (1 + np.cos(np.linspace(0, np.pi, nf)))
        y[-nf:] *= ramp[:, None] if y.ndim == 2 else ramp
    return y


def normalize_peak(x: np.ndarray, peak_dbfs: float = PEAK_DBFS) -> np.ndarray:
    p = float(np.abs(x).max()) if x.size else 0.0
    return x if p <= 0 else x * (10 ** (peak_dbfs / 20) / p)


def analyze(x: np.ndarray, rate: int) -> dict:
    """Duration, centroid, loudness, peak, low-band share, attack/decay, temporal centroid."""
    x = np.asarray(x, dtype=np.float64)
    mono = x.mean(axis=1) if x.ndim == 2 else x
    n = len(mono)
    out = dict(duration_s=round(n / rate, 4))
    if n == 0 or not np.any(mono):
        return {**out, "centroid_hz": 0.0, "loudness_db": -120.0, "peak_db": -120.0, "low_ratio": 0.0,
                "attack_s": 0.0, "decay_s": 0.0, "t_centroid": 0.5}
    nfft, hop = 2048, 512
    pad = np.pad(mono, (0, max(0, nfft - n)))
    frames = 1 + (len(pad) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(frames)[:, None]
    spec = np.abs(np.fft.rfft(pad[idx] * np.hanning(nfft), axis=1)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1 / rate)
    tot = spec.sum()
    centroid = float((spec * freqs).sum() / tot) if tot > 0 else 0.0
    low = float(spec[:, freqs < 150].sum() / tot) if tot > 0 else 0.0
    ms = np.square(x).mean(axis=1) if x.ndim == 2 else np.square(x)
    w = int(min(n, max(1, round(0.4 * rate))))
    cs = np.concatenate(([0.0], np.cumsum(ms)))
    loud = float(np.sqrt(max(1e-24, ((cs[w:] - cs[:-w]) / w).max())))
    env = _env(mono, rate, 0.005)
    ip = int(np.argmax(env))
    below = np.nonzero(env[ip:] < env[ip] * 10 ** (-30 / 20))[0]
    decay = (below[0] if below.size else len(env) - ip) * 0.005
    e2 = env ** 2
    tc = float((np.arange(len(env)) * e2).sum() / e2.sum() / max(1, len(env) - 1)) if e2.sum() > 0 else 0.5
    return {**out, "centroid_hz": round(centroid, 1), "loudness_db": round(20 * np.log10(loud), 2),
            "peak_db": round(20 * np.log10(float(np.abs(x).max())), 2), "low_ratio": round(low, 4),
            "attack_s": round(ip * 0.005, 4), "decay_s": round(float(decay), 4), "t_centroid": round(tc, 4)}


# --------------------------------------------------------------------------- #
# classification
# --------------------------------------------------------------------------- #
# (regex on the lower-case source-relative path, category | None to skip | "hat?" to
#  decide closed/open from the decay, extra tags). First match wins; source rules
#  run before the generic keyword rules.

def _r(rx, cat, *tags):
    return re.compile(rx), cat, tags


RULES: dict[str, list] = {
    "vcsl": [
        _r(r"/bass drum 1/", "impact", "orchestral_bass_drum"),
        _r(r"suscymb\d_cresc", "riser", "cymbal_swell"),
        _r(r"suscymb\d_(bow|roll)", None),          # bowed drones / sustained roll loops
        _r(r"suscymb\d_hit_bell", "cymbal_ride", "bell"),
        _r(r"suscymb|clash cymbals", "cymbal_crash"),
        _r(r"snare.*_roll", "roll_fill", "snare_roll"),
        _r(r"snare.*_hitns", "tom", "snare_off"),   # NS = snares disengaged: a tom-like hit
        _r(r"snare.*_x?stick", "perc_other", "rim"),
        _r(r"snare.*_taps", "snare", "ghost"),
        _r(r"/snare drum", "snare"),
        _r(r"/tom \d/", "tom"),
        _r(r"bongo._roll", "roll_fill", "bongo"),
        _r(r"/bongos/", "perc_bongo", "bongo"),
        _r(r"/conga/", "perc_conga", "conga"),
        _r(r"/claps/", "clap", "hand_clap"),
        _r(r"cabasa", "shaker", "cabasa"),
        _r(r"shaker", "shaker"),
        _r(r"tamb\d_(roll|shake)", "shaker", "tambourine"),
        _r(r"tambourine", "perc_other", "tambourine"),
        _r(r"slit drum", "perc_other", "log_drum_acoustic", "slit_drum"),
        _r(r"guiro_(fast|med|slow)", "perc_other", "guiro", "scrape"),
        _r(r"/(agogo|cajon|claves|cowbell|darbuka|frame drum|guiro|triangle|woodblock|vibraslap)",
           "perc_other"),
    ],
    "sonic-pi": [
        _r(r"/(bd_|drum_heavy_kick|drum_bass_|elec_hollow_kick|elec_soft_kick)", "kick"),
        _r(r"/(sn_|drum_snare_|elec_[a-z_]*snare)", "snare"),
        _r(r"/drum_cymbal_(closed|pedal)", "hat_closed"),
        _r(r"/drum_cymbal_open", "hat_open"),
        _r(r"/(drum_cymbal_|drum_splash_|elec_cymbal)", "cymbal_crash"),
        _r(r"/(drum_tom_|elec_fuzz_tom)", "tom"),
        _r(r"/drum_roll", "roll_fill", "snare_roll"),
        _r(r"/(hat_|tbd_perc_hat)", "hat?"),
        _r(r"/ride_", "cymbal_ride"),
        _r(r"/perc_snap", "clap", "snap"),
        _r(r"/(perc_impact|misc_cineboom)", "impact"),
        _r(r"/(perc_swoosh|perc_swash|ambi_swoosh|ambi_dark_woosh)", "sweep"),
        _r(r"/vinyl_hiss", "vinyl_scratch", "hiss", "texture"),
        _r(r"/vinyl_", "vinyl_scratch"),
        _r(r"/(ambi_choir|tbd_voctone)", "vocal_fx"),
        _r(r"/tabla_", "perc_other", "tabla"),
        _r(r"/drum_cowbell", "perc_other", "cowbell"),
        _r(r"/(elec_|glitch_perc|tbd_perc_|perc_)", "perc_other", "electronic"),
    ],
    "karoryfer-swirly-drums": [
        _r(r"mech_noises|snare_stir", None),
        _r(r"/cajon_kick/", "perc_other", "cajon"),
        _r(r"/(kick_buzz|marching_kick)/", "kick", "acoustic"),
        _r(r"/snare_flutter/", "roll_fill", "snare_roll"),
        _r(r"/snare_", "snare", "acoustic"),
        _r(r"/hat_(closed|tight|foot)/", "hat_closed", "acoustic"),
        _r(r"/hat_(quarter|half|open|sizzling|footsplash)/", "hat_open", "acoustic"),
        _r(r"/(h|l)bongo/", "perc_bongo", "bongo"),
        _r(r"/djembe/", "perc_other", "djembe"),
        _r(r"/darbouka/", "perc_other", "darbuka"),
        _r(r"/cowbell/", "perc_other", "cowbell"),
        _r(r"/ride/", "cymbal_ride"),
        _r(r"/(china|crash|crash_broken|splash|splash_broken)/", "cymbal_crash"),
        _r(r"/tom_", "tom", "acoustic"),
    ],
    "karoryfer-gogodze-phu-vol-ii": [
        _r(r"/ks_", "kick", "acoustic", "vintage"),
        _r(r"/s[ce]_", "snare", "acoustic", "vintage"),
        _r(r"/ss_", "perc_other", "rim", "sidestick"),
        _r(r"/t[hml]_", "tom", "acoustic"),
        _r(r"/h[ctf]_", "hat_closed", "acoustic"),
        _r(r"/h[hlo]_", "hat_open", "acoustic"),
    ],
    "karoryfer-big-rusty-drums": [
        _r(r"/hihat_14/(perc|phit|preturn|return)/", None),
        _r(r"/hihat_14/(cl|cl_s|lc|lc_s|tc|tc_s|chik)/", "hat_closed", "acoustic"),
        _r(r"/hihat_14/(qo|qo_s|ho|open|footspl)/", "hat_open", "acoustic"),
        _r(r"/stack_", "perc_other", "stack"),
        _r(r"/(ride|crash_sizzle)[^/]*/bl/", "cymbal_ride", "bell"),
        _r(r"/(ride|crash_sizzle)[^/]*/rd/", "cymbal_ride"),
        _r(r"/[^/]*/mallet/", "cymbal_crash", "mallet"),
        _r(r"/[^/]*/choke/", "cymbal_crash", "choke"),
        _r(r"/(china|crash)", "cymbal_crash"),
        _r(r"/ride[^/]*/ed/", "cymbal_crash", "ride_edge"),
    ],
}
GENERIC_RULES = [
    _r(r"downlift|down_lift|fall", "downlifter"),
    _r(r"revers|rev_", "reverse"),
    _r(r"riser|uplift|build", "riser"),
    _r(r"sweep|whoosh|swoosh", "sweep"),
    _r(r"impact|boom|hit_fx", "impact"),
    _r(r"scratch|vinyl|turntable", "vinyl_scratch"),
    _r(r"vocal|vox|chant|shout", "vocal_fx"),
    _r(r"roll|fill", "roll_fill"),
    _r(r"open.?hat|hat.?open|\boh\b|ohh", "hat_open"),
    _r(r"closed.?hat|hat.?closed|\bch\b|chh", "hat_closed"),
    _r(r"hi.?hat|hat", "hat?"),
    _r(r"kick|\bbd\b|bassdrum", "kick"),
    _r(r"snare|\bsn\b|\bsd\b", "snare"),
    _r(r"clap|snap", "clap"),
    _r(r"shaker|shekere|cabasa|maraca", "shaker"),
    _r(r"conga|tumba|quinto", "perc_conga"),
    _r(r"bongo", "perc_bongo"),
    _r(r"\btom", "tom"),
    _r(r"crash|china|splash", "cymbal_crash"),
    _r(r"ride", "cymbal_ride"),
    _r(r"djembe|talking|cowbell|agogo|clave|woodblock|rim|perc|tabla|cajon|log", "perc_other"),
]

GENRE_HINTS = {
    "djembe": ("afro_house", "amapiano"), "talking_drum": ("afro_house",),
    "conga": ("afro_house", "amapiano", "reggaeton", "house"),
    "bongo": ("afro_house", "amapiano", "reggaeton"), "shaker": ("afro_house", "amapiano", "house"),
    "cabasa": ("afro_house", "amapiano"), "tambourine": ("house", "afro_house"),
    "log_drum": ("amapiano",), "log_drum_acoustic": ("afro_house", "amapiano"),
    "agogo": ("afro_house",), "cowbell": ("afro_house", "house", "reggaeton"),
    "claves": ("afro_house", "reggaeton"), "woodblock": ("afro_house", "amapiano"),
    "darbuka": ("afro_house", "world"), "frame": ("afro_house", "world"), "tabla": ("world",),
    "cajon": ("afro_house", "world"), "808": ("hip_hop", "trap", "reggaeton", "amapiano"),
    "909": ("house", "afro_house"), "house": ("house", "afro_house", "amapiano"),
    "afro": ("afro_house", "amapiano"), "dembow": ("reggaeton",), "trap": ("trap", "hip_hop"),
    "boombap": ("hip_hop",), "vinyl": ("hip_hop",), "haus": ("house",), "klub": ("house",),
    "tek": ("house",), "rim": ("house", "afro_house", "reggaeton", "amapiano"),
    "hand_clap": ("afro_house", "house", "amapiano", "reggaeton"), "vintage": ("hip_hop",),
    "piano_kick": ("amapiano",), "sidestick": ("hip_hop", "afro_house"),
}


def classify_path(source: str, rel: str) -> tuple[str | None, tuple, str]:
    """(category | None = skip | "?" = unknown, tags, method) for a raw file."""
    low = "/" + rel.lower().replace("\\", "/")
    if source == "djai-synth":
        parts = low.strip("/").split("/")
        if len(parts) >= 2 and parts[-2] in CATEGORIES:
            toks = re.split(r"[^a-z0-9]+", Path(parts[-1]).stem)
            return parts[-2], tuple(t for t in toks if t and not t.isdigit()), "synth"
    for rx, cat, tags in RULES.get(source, []) + GENERIC_RULES:
        if rx.search(low):
            return cat, tags, "name"
    return "?", (), "features"


def genres_for(name: str, tags) -> list[str]:
    toks = set(re.split(r"[^a-z0-9]+", name.lower())) | set(tags)
    toks |= {t.replace("-", "_") for t in tags}
    found = []
    for key, gs in GENRE_HINTS.items():
        if key in toks or ("_" in key and key in name.lower()):
            found.extend(g for g in gs if g not in found)
    return found or [ANY]


def guess_category(f: dict) -> str:
    """Feature fallback for files no name rule matched (logged as uncertain)."""
    d, c, low, tc = f["duration_s"], f["centroid_hz"], f["low_ratio"], f["t_centroid"]
    if d > 1.5 and tc > 0.6:
        return "riser"
    if d > 1.5 and c > 3000:
        return "cymbal_crash"
    if d > 1.0 and low > 0.25:
        return "impact"
    if low > 0.35 and c < 1200:
        return "kick"
    if c > 6000:
        return "hat_open" if f["decay_s"] > 0.2 else "hat_closed"
    if c > 2500:
        return "clap" if f["decay_s"] < 0.25 else "snare"
    return "perc_other"


def sanity(category: str, f: dict) -> str:
    """'' when the measured features fit the category, else the reason."""
    c, low, d, dec, tc = f["centroid_hz"], f["low_ratio"], f["duration_s"], f["decay_s"], f["t_centroid"]
    checks = {
        "kick": (low >= 0.12 or c < 1500, f"kick with little low end (low {low:.2f}, centroid {c:.0f})"),
        "snare": (300 <= c <= 10000, f"snare centroid {c:.0f} Hz"),
        "clap": (700 <= c <= 10000, f"clap centroid {c:.0f} Hz"),
        "hat_closed": (c >= 2500 and dec <= 0.6, f"closed hat centroid {c:.0f} decay {dec:.2f}"),
        "hat_open": (c >= 2500 and dec >= 0.08, f"open hat centroid {c:.0f} decay {dec:.2f}"),
        "shaker": (c >= 1500, f"shaker centroid {c:.0f}"),
        "cymbal_crash": (c >= 400 and d >= 0.4, f"crash centroid {c:.0f} dur {d:.2f}"),
        "cymbal_ride": (c >= 400 and d >= 0.3, f"ride centroid {c:.0f} dur {d:.2f}"),
        "tom": (c <= 4000, f"tom centroid {c:.0f}"),
        "perc_conga": (c <= 5000, f"conga centroid {c:.0f}"),
        "perc_bongo": (c <= 6000, f"bongo centroid {c:.0f}"),
        "riser": (tc >= 0.5 and d >= 0.8, f"riser energy centre {tc:.2f} dur {d:.2f}"),
        "downlifter": (tc <= 0.5, f"downlifter energy centre {tc:.2f}"),
        "reverse": (tc >= 0.55, f"reverse energy centre {tc:.2f}"),
        "roll_fill": (d >= 0.3, f"roll only {d:.2f} s"),
        "sweep": (d >= 0.3, f"sweep only {d:.2f} s"),
    }
    ok, why = checks.get(category, (True, ""))
    return "" if ok else why


# --------------------------------------------------------------------------- #
# fetch
# --------------------------------------------------------------------------- #

def select_subset(paths, include: str, exclude: str = "") -> list[str]:
    """Compact subset of a multi-velocity kit: per (folder, articulation) the
    loudest velocity layer (round robins 1-2) plus two softer layers (rr 1)."""
    inc, exc = re.compile(include), re.compile(exclude) if exclude else None
    pat = re.compile(r"^(?P<stem>.*?)_?vl(?P<vl>\d+)(?:_rr(?P<rr>\d+))?(?P<rest>[^/]*)\.\w+$", re.I)
    groups: dict[tuple, list] = {}
    for p in paths:
        p = p.strip()
        if not p.lower().endswith(AUDIO_EXT) or not inc.search(p) or (exc and exc.search(p)):
            continue
        d, _, f = p.rpartition("/")
        m = pat.match(f)
        key, item = ((d, m["stem"] + m["rest"]), (int(m["vl"]), int(m["rr"] or 1), p)) if m else ((d, f), (1, 1, p))
        groups.setdefault(key, []).append(item)
    out = []
    for _, items in sorted(groups.items()):
        vls = sorted({v for v, _, _ in items})
        top = vls[-1]
        want = {top, vls[int(round((len(vls) - 1) * 0.65))], vls[int(round((len(vls) - 1) * 0.35))]}
        out += [p for v, rr, p in sorted(items) if (v == top and rr <= 2) or (v in want and rr == 1)]
    return out


def _git(*args, cwd=None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def fetch(raw: str | Path, only: list[str] | None = None, keep_git: bool = False, log=print) -> None:
    """Blobless sparse git checkouts of every ``SOURCES`` entry with a ``repo``
    (pinned commit) into ``RAW/<id>``. Nothing fetched is executed: git only
    writes files, and the build reads them as audio data."""
    raw = Path(raw)
    raw.mkdir(parents=True, exist_ok=True)
    for sid, s in SOURCES.items():
        if "repo" not in s or (only and sid not in only):
            continue
        dest = raw / sid
        if (dest / "SOURCE.json").exists():
            log(f"{sid}: present")
            continue
        if not (dest / ".git").exists():
            _git("clone", "-q", "--filter=blob:none", "--no-checkout", "--depth", "1", s["repo"], str(dest))
        rev = s.get("commit") or _git("rev-parse", "HEAD", cwd=dest).strip()
        try:
            _git("cat-file", "-e", rev + "^{commit}", cwd=dest)
        except subprocess.CalledProcessError:
            _git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", rev, cwd=dest)
        if "subset" in s:
            files = _git("ls-tree", "-r", "--name-only", rev, cwd=dest).splitlines()
            patterns = s.get("extra", []) + ["/" + p for p in select_subset(files, *s["subset"])]
        else:
            patterns = s["sparse"]
        _git("sparse-checkout", "init", "--no-cone", cwd=dest)
        (dest / ".git" / "info" / "sparse-checkout").write_text("\n".join(patterns) + "\n")
        _git("read-tree", "-mu", rev, cwd=dest)
        meta = {k: v for k, v in s.items() if k not in ("sparse", "subset", "extra")}
        meta.update(id=sid, commit=rev, fetched=_dt.date.today().isoformat(), patterns=len(patterns))
        (dest / "SOURCE.json").write_text(json.dumps(meta, indent=1))
        if not keep_git:
            shutil.rmtree(dest / ".git")
        n = sum(1 for p in dest.rglob("*") if p.suffix.lower() in AUDIO_EXT)
        log(f"{sid}: {n} audio files at {rev[:10]}")


# --------------------------------------------------------------------------- #
# synthesis (copyright-free by construction)
# --------------------------------------------------------------------------- #

def _sos_filter(x, kind, hz, rate, order=2):
    from scipy.signal import butter, sosfilt
    hz = np.clip(np.asarray(hz, dtype=float), 20.0, rate * 0.45)
    return sosfilt(butter(order, hz, btype=kind, fs=rate, output="sos"), x)


def _expenv(n, rate, tau, attack=0.0005):
    t = np.arange(n) / rate
    a = np.clip(t / max(attack, 1e-6), 0, 1)
    return a * np.exp(-t / tau)


def _kick(rate, f0, f1, ptau, dur, click=0.3, drive=1.5, rng=None, tail_tau=None):
    n = int(dur * rate)
    t = np.arange(n) / rate
    f = f1 + (f0 - f1) * np.exp(-t / ptau)
    body = np.sin(2 * np.pi * np.cumsum(f) / rate) * _expenv(n, rate, tail_tau or dur / 4, 0.001)
    nz = _sos_filter(rng.standard_normal(n), "highpass", 2500, rate) * _expenv(n, rate, 0.004)
    y = np.tanh(drive * (body + click * nz)) / np.tanh(drive)
    return y


def _noise_hit(rate, n, rng, lo, hi, tau, attack=0.0005):
    return _sos_filter(rng.standard_normal(n), "bandpass", [lo, hi], rate) * _expenv(n, rate, tau, attack)


def _clap(rate, rng, bursts=4, gap=0.01, tail=0.18, lo=900, hi=4500):
    n = int((bursts * gap + tail * 5) * rate)
    y = np.zeros(n)
    for i in range(bursts):
        s = int(i * gap * rate * rng.uniform(0.8, 1.2))
        seg = _noise_hit(rate, n - s, rng, lo, hi, 0.006 if i < bursts - 1 else tail)
        y[s:] += seg * (0.8 if i < bursts - 1 else 1.0)
    return y


def _hat(rate, rng, dur, tau, scale=1.0):
    n = int(dur * rate)
    t = np.arange(n) / rate
    sq = sum(np.sign(np.sin(2 * np.pi * f * scale * t + rng.uniform(0, 6.28)))
             for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))
    y = _sos_filter(sq + 0.3 * rng.standard_normal(n), "bandpass", [6500, 14000], rate, 2)
    return _sos_filter(y, "highpass", 7000, rate) * _expenv(n, rate, tau, 0.0003)


def _log_drum(rate, f, dur=0.9, tau=0.28, drive=2.5, bend=1.8):
    """Amapiano-style log drum: sine with a fast downward pitch blip, saturated."""
    n = int(dur * rate)
    t = np.arange(n) / rate
    fr = f * (1 + (bend - 1) * np.exp(-t / 0.012))
    ph = 2 * np.pi * np.cumsum(fr) / rate
    x = (np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)) * _expenv(n, rate, tau, 0.002)
    return np.tanh(drive * x)


def _talking_drum(rate, rng, f, up=True, dur=0.6):
    n = int(dur * rate)
    t = np.arange(n) / rate
    glide = 2 ** ((5 if up else -5) / 12 * np.clip(t / 0.18, 0, 1))
    ph = 2 * np.pi * np.cumsum(f * glide) / rate
    body = (np.sin(ph) + 0.4 * np.sin(1.59 * ph) + 0.2 * np.sin(2.14 * ph)) * _expenv(n, rate, 0.16, 0.002)
    slap = _noise_hit(rate, n, rng, 800, 4000, 0.008) * 0.5
    return body + slap


def _impact(rate, rng, dur=3.0, f0=70, f1=28):
    n = int(dur * rate)
    t = np.arange(n) / rate
    sub = np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t / 0.25)) / rate) * _expenv(n, rate, 0.7, 0.002)
    crack = _noise_hit(rate, n, rng, 200, 9000, 0.05) * 0.7
    tail = _sos_filter(rng.standard_normal(n), "lowpass", 3000, rate) * _expenv(n, rate, 0.8, 0.03) * 0.25
    return np.tanh(1.6 * (sub + crack + tail))


_VOWELS = {"ah": (800, 1150, 2900), "oh": (450, 800, 2830), "eh": (530, 1840, 2480),
           "ee": (270, 2290, 3010), "oo": (325, 700, 2530)}


def _vox(rate, rng, vowel, f0, dur, glide=0.0, vib=5.5):
    """Formant-filtered pulse train: a synthetic 'ah/oh/ee' vocal chop."""
    from scipy.signal import lfilter
    n = int(dur * rate)
    t = np.arange(n) / rate
    f = f0 * 2 ** ((glide * t / dur) / 12) * (1 + 0.012 * np.sin(2 * np.pi * vib * t))
    ph = np.cumsum(f) / rate
    src = np.zeros(n)
    for k in range(1, int(rate / 2 / f0 / 1.2)):
        src += np.sin(2 * np.pi * k * ph) / k
    src += 0.02 * rng.standard_normal(n)
    y = np.zeros(n)
    for fc, g in zip(_VOWELS[vowel], (1.0, 0.6, 0.3)):
        r = np.exp(-np.pi * 90 / rate)
        a = [1, -2 * r * np.cos(2 * np.pi * fc / rate), r * r]
        y += g * lfilter([1 - r], a, src)
    env = np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.06).clip(0)
    return y * env


def _stereo_out(y, width=0.0, rng=None):
    y = np.asarray(y, dtype=np.float64)
    if y.ndim == 2:
        return y
    if width and rng is not None:
        d = int(rng.uniform(0.0003, 0.0009) * SAMPLE_RATE)
        return np.stack([y, np.concatenate([np.zeros(d), y[:-d]]) * (1 - width) + y * width], axis=1)
    return np.stack([y, y], axis=1)


def synthesize(out_dir: str | Path, seed: int = 0, categories: tuple | list | None = None,
               rate: int = SAMPLE_RATE) -> list[Path]:
    """Write procedurally generated one-shots and tempo-synced FX to
    ``out_dir/<category>/<name>.wav`` (float, peak -1 dBFS). Deterministic per
    ``seed``. FX files are named ``..._<bpm>bpm_<beats>b`` and are not trimmed
    by ``build`` so they stay exactly bar-long."""
    out_dir = Path(out_dir)
    rng = np.random.default_rng(seed)
    want = set(categories or CATEGORIES)
    items: list[tuple[str, str, np.ndarray]] = []

    def add(cat, name, y, width=0.0):
        if cat in want:
            items.append((cat, name, _stereo_out(y, width, rng)))

    notes = {"g1": 49.0, "a1": 55.0, "c2": 65.41, "d2": 73.42}
    for nm, f1 in notes.items():
        add("kick", f"kick_909_house_{nm}", _kick(rate, 230, f1, 0.03, 0.45, 0.35, 1.8, rng, 0.14))
        add("kick", f"kick_deep_house_{nm}", _kick(rate, 150, f1, 0.04, 0.6, 0.15, 1.3, rng, 0.2))
        add("kick", f"kick_afro_house_soft_{nm}", _kick(rate, 170, f1, 0.035, 0.5, 0.2, 1.4, rng, 0.16))
        add("kick", f"kick_808_long_{nm}", _kick(rate, 130, f1, 0.05, 1.8, 0.1, 1.6, rng, 0.6))
        add("kick", f"kick_tek_punch_{nm}", _kick(rate, 280, f1, 0.022, 0.35, 0.5, 2.5, rng, 0.1))
        add("kick", f"kick_dembow_{nm}", _kick(rate, 200, f1, 0.03, 0.5, 0.3, 2.0, rng, 0.15))
    for i in range(8):
        add("clap", f"clap_house_{i}", _clap(rate, rng, 3 + i % 3, 0.008 + 0.002 * i, 0.12 + 0.03 * i,
                                              800 + 100 * i, 4000 + 300 * i), 0.6)
    for i in range(4):
        add("clap", f"snap_finger_{i}", _noise_hit(rate, int(0.25 * rate), rng, 1800 + 300 * i, 6000, 0.03))
    for i in range(8):
        n = int(0.5 * rate)
        tone = np.sin(2 * np.pi * (175 + 12 * i) * np.arange(n) / rate) * _expenv(n, rate, 0.06 + 0.01 * i)
        add("snare", f"snare_synth_{'808' if i % 2 else 'house'}_{i}",
            0.7 * tone + _noise_hit(rate, n, rng, 1200, 9000, 0.09 + 0.02 * i))
    for i in range(8):
        add("hat_closed", f"hat_closed_808_house_{i}", _hat(rate, rng, 0.25, 0.02 + 0.008 * i, 1 + 0.04 * i))
    for i in range(6):
        add("hat_open", f"hat_open_808_house_{i}", _hat(rate, rng, 1.0, 0.12 + 0.05 * i, 1 + 0.05 * i))
    for i in range(8):
        n = int(0.3 * rate)
        y = _noise_hit(rate, n, rng, 4000 + 400 * i, 12000, 0.04 + 0.01 * (i % 4), 0.008 + 0.004 * (i % 3))
        add("shaker", f"shaker_synth_afro_{i}", y, 0.5)
    for i, f in enumerate((800, 1000, 1200, 1500)):
        n = int(0.2 * rate)
        t = np.arange(n) / rate
        y = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.3 * t)) * _expenv(n, rate, 0.012)
        add("perc_other", f"rim_synth_house_{i}", y + _noise_hit(rate, n, rng, 2000, 8000, 0.003))
    for nm, f in {"f1": 43.65, "a1": 55.0, "c2": 65.41, "d2": 73.42, "f2": 87.31, "a2": 110.0}.items():
        add("perc_other", f"log_drum_amapiano_{nm}", _log_drum(rate, f))
        add("perc_other", f"log_drum_amapiano_short_{nm}", _log_drum(rate, f, 0.45, 0.12, 3.0, 2.2))
    for i, f in enumerate((140, 170, 210)):
        add("perc_other", f"talking_drum_synth_up_{i}", _talking_drum(rate, rng, f, True))
        add("perc_other", f"talking_drum_synth_down_{i}", _talking_drum(rate, rng, f * 1.3, False))
    for i in range(10):
        add("impact", f"impact_sub_boom_{i}", _impact(rate, rng, 2.0 + 0.25 * i, 55 + 6 * i, 24 + 2 * (i % 4)), 0.4)
    k = 0
    for vowel in _VOWELS:
        for f0, gl in ((220.0, 0.0), (330.0, 0.0), (262.0, 12.0)):
            add("vocal_fx", f"vox_formant_{vowel}_{k}", _vox(rate, rng, vowel, f0, 0.3 if gl == 0 else 0.9, gl))
            k += 1

    if want & {"riser", "sweep", "downlifter", "reverse", "roll_fill"}:
        from . import fx
        fam_cat = {"uplifter": "riser", "tonal_riser": "riser", "combo": "riser", "whoosh": "sweep",
                   "sucker": "sweep", "downlifter": "downlifter", "reverse_swell": "reverse", "roll": "roll_fill"}
        lengths = {"riser": (8, 16), "sweep": (2, 4, 8), "downlifter": (4, 8), "reverse": (4, 8),
                   "roll_fill": (4,)}
        for bpm in (124.0, 100.0):
            for p in fx.PRESETS:
                cat = fam_cat[p.family]
                if cat not in want or (bpm == 100.0 and cat == "reverse"):
                    continue
                for beats in lengths[cat]:
                    frames = int(round(beats * 60.0 / bpm * rate))
                    y = fx.render_fx(p, frames, rate, seed, beats=beats)
                    add(cat, f"{p.name}_{int(bpm)}bpm_{beats}b", y)

    written = []
    for cat, name, y in items:
        d = out_dir / cat
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{name}.wav"
        sf.write(str(p), normalize_peak(y).astype(np.float32), rate, subtype="FLOAT")
        written.append(p)
    meta = dict(SOURCES["djai-synth"], id="djai-synth", seed=seed, files=len(written))
    (out_dir / "SOURCE.json").write_text(json.dumps(meta, indent=1))
    return written


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #

_TEMPO = re.compile(r"_(\d+)bpm_(\d+(?:\.\d+)?)b$")
_TRIM = {"riser": (-70.0, -70.0), "sweep": (-70.0, -66.0), "downlifter": (-60.0, -70.0),
         "reverse": (-70.0, -60.0), "vocal_fx": (-60.0, -60.0), "impact": (-50.0, -66.0)}


def _slug(rel: str) -> str:
    parts = [p for p in Path(rel).with_suffix("").parts
             if p.lower() not in ("samples", "etc", "oh", "oh_mic", "idiophones", "membranophones",
                                  "struck idiophones", "struck membranophones") and p not in CATEGORIES]
    return re.sub(r"[^a-z0-9]+", "_", "_".join(parts[-2:]).lower()).strip("_")


def _source_meta(raw: Path, sid: str) -> dict:
    meta = dict(SOURCES.get(sid, {}))
    sj = raw / sid / "SOURCE.json"
    if sj.exists():
        meta.update(json.loads(sj.read_text()))
    meta.setdefault("license", "unknown")
    meta.setdefault("attribution", "")
    return {k: v for k, v in meta.items() if k not in ("sparse", "subset", "extra")}


def build(raw: str | Path, lib: str | Path, *, derive: bool = True, log=print) -> list[SoundEntry]:
    """Classify, normalize and index every audio file under ``RAW/<source>/``.

    Only directories with a ``SOURCE.json`` (written by ``fetch``/``synthesize``)
    or a ``SOURCES`` entry are read; files whose licence is not CC0/PD/CC-BY
    are refused. ``LIB`` category folders are rebuilt from scratch."""
    raw, lib = Path(raw), Path(lib)
    for c in CATEGORIES:
        shutil.rmtree(lib / c, ignore_errors=True)
    lib.mkdir(parents=True, exist_ok=True)
    entries: list[SoundEntry] = []
    uncertain: list[dict] = []
    sources: dict[str, dict] = {}
    used: set[str] = set()
    skipped = 0
    for sdir in sorted(p for p in raw.iterdir() if p.is_dir()):
        sid = sdir.name
        if sid not in SOURCES and not (sdir / "SOURCE.json").exists():
            log(f"skip {sid}: no SOURCE.json / licence record")
            continue
        meta = _source_meta(raw, sid)
        lic = str(meta["license"]).upper()
        if not (lic.startswith("CC0") or lic in ("PUBLIC DOMAIN", "PD", "UNLICENSE") or lic.startswith("CC-BY-4")
                or lic.startswith("CC-BY-3")) or "NC" in lic or "ND" in lic or "SA" in lic:
            log(f"skip {sid}: licence {meta['license']!r} not accepted")
            continue
        sources[sid] = meta
        files = sorted(p for p in sdir.rglob("*") if p.suffix.lower() in AUDIO_EXT and ".git" not in p.parts)
        for path in files:
            rel = path.relative_to(sdir).as_posix()
            cat, tags, method = classify_path(sid, rel)
            if cat is None:
                skipped += 1
                continue
            try:
                x, sr = sf.read(str(path), dtype="float64", always_2d=True)
            except Exception as exc:  # unreadable file: log, keep going
                uncertain.append(dict(origin=f"{sid}/{rel}", reason=f"unreadable: {exc}"))
                continue
            x = _resample(x[:, :2], sr, SAMPLE_RATE)[: int(MAX_SECONDS * SAMPLE_RATE)]
            tempo = _TEMPO.search(path.stem) if method == "synth" else None
            if not tempo:
                s_db, e_db = _TRIM.get(cat, (-50.0, -60.0))
                x = trim_silence(x, SAMPLE_RATE, start_db=s_db, end_db=e_db)
                if cat == "riser":           # recorded swells (cymbal crescendo): end on the climax
                    x = cut_at_peak(x, SAMPLE_RATE)
            if x.shape[0] < int(0.005 * SAMPLE_RATE) or not np.any(x):
                uncertain.append(dict(origin=f"{sid}/{rel}", reason="silent or too short"))
                continue
            if x.shape[1] == 2 and np.allclose(x[:, 0], x[:, 1], atol=1e-6):
                x = x[:, :1]
            x = normalize_peak(x)
            feats = analyze(x, SAMPLE_RATE)
            note = ""
            if cat == "?":
                cat = guess_category(feats)
                note = "class from features (no name rule)"
            elif cat == "hat?":
                cat, method = ("hat_open" if feats["decay_s"] > 0.25 else "hat_closed"), "name+decay"
            bad = sanity(cat, feats)
            note = "; ".join(s for s in (note, bad) if s)
            slug = _slug(rel)
            name = f"{sid}__{slug}"
            k = 2
            while f"{cat}/{name}" in used:
                name = f"{sid}__{slug}_{k}"
                k += 1
            used.add(f"{cat}/{name}")
            out = lib / cat / f"{name}.wav"
            out.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out), x.astype(np.float32), SAMPLE_RATE, subtype=SUBTYPE)
            e = SoundEntry(path=f"{cat}/{name}.wav", category=cat, name=name, source=sid,
                           license=meta["license"], attribution=meta.get("attribution", ""),
                           sha256=sha256_file(out), channels=x.shape[1],
                           genres=genres_for(slug, tags), tags=list(tags), origin=rel, method=method,
                           uncertain=bool(note), note=note,
                           bpm=float(tempo[1]) if tempo else None, beats=float(tempo[2]) if tempo else None,
                           **feats)
            entries.append(e)
            if note:
                uncertain.append(dict(path=e.path, origin=f"{sid}/{rel}", reason=note))
        log(f"{sid}: {sum(e.source == sid for e in entries)} files")
    if derive:
        entries += derive_sounds(lib, entries, uncertain)
    write_manifest(lib / MANIFEST, entries, sources, skipped_by_rule=skipped)
    with open(lib / UNCERTAIN, "w") as f:
        for u in uncertain:
            f.write(json.dumps(u) + "\n")
    log(f"library: {len(entries)} files, {len(uncertain)} uncertain, {skipped} skipped by rule")
    return entries


def derive_sounds(lib: Path, entries: list[SoundEntry], uncertain: list | None = None,
                  max_reverse: int = 16, bpm: float = 124.0) -> list[SoundEntry]:
    """Reversed cymbals and one-bar accelerating rolls made from library hits.
    A derived file keeps its parent's source and licence (``derived_from``)."""
    out: list[SoundEntry] = []

    def put(cat, name, y, parent: SoundEntry, tags, beats=None):
        y = normalize_peak(np.asarray(y, dtype=np.float64))
        p = lib / cat / f"{name}.wav"
        p.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(p), y.astype(np.float32), SAMPLE_RATE, subtype=SUBTYPE)
        feats = analyze(y, SAMPLE_RATE)
        bad = sanity(cat, feats)
        e = SoundEntry(path=f"{cat}/{name}.wav", category=cat, name=name, source=parent.source,
                       license=parent.license, attribution=parent.attribution, sha256=sha256_file(p),
                       channels=y.shape[1] if y.ndim == 2 else 1, genres=list(parent.genres),
                       tags=list(tags), origin=parent.origin, derived_from=parent.path, method="derived",
                       bpm=bpm if beats else None, beats=beats, uncertain=bool(bad), note=bad, **feats)
        if bad and uncertain is not None:
            uncertain.append(dict(path=e.path, origin=parent.path, reason=bad))
        out.append(e)

    crashes = sorted((e for e in entries if e.category == "cymbal_crash" and e.duration_s >= 1.5
                      and "choke" not in e.tags), key=lambda e: (-e.duration_s, e.path))
    step = max(1, len(crashes) // max_reverse) if crashes else 1
    for e in crashes[::step][:max_reverse]:
        x, _ = sf.read(str(lib / e.path), dtype="float64", always_2d=True)
        put("reverse", f"rev__{e.name}", x[::-1], e, ("reversed_cymbal",))

    beat = 60.0 / bpm
    n = int(round(4 * beat * SAMPLE_RATE))
    hits = [(0, 2), (2, 4), (3, 8)]          # (start beat, hits per beat) -> 8ths, 16ths, 32nds
    times = [b0 + i / per for (b0, per), b1 in zip(hits, [h[0] for h in hits[1:]] + [4])
             for i in range(int((b1 - b0) * per))]
    by_cat: dict[str, list[SoundEntry]] = {}
    for e in entries:
        by_cat.setdefault(e.category, []).append(e)
    picks = []
    for cat, k in (("snare", 4), ("clap", 2), ("tom", 2), ("perc_conga", 2), ("perc_bongo", 2)):
        pool = sorted((e for e in by_cat.get(cat, []) if not e.uncertain and e.duration_s < 1.5),
                      key=lambda e: e.path)
        picks += pool[:: max(1, len(pool) // k)][:k]
    picks += sorted((e for e in by_cat.get("perc_other", []) if "djembe" in e.tags), key=lambda e: e.path)[:2]
    for e in picks:
        hit, _ = sf.read(str(lib / e.path), dtype="float64", always_2d=True)
        hit = _to_stereo(hit).astype(np.float64)
        y = np.zeros((n, 2))
        for j, tb in enumerate(times):
            s = int(round(tb * beat * SAMPLE_RATE))
            g = 0.35 + 0.65 * (tb / 4.0) ** 1.5
            seg = hit[: max(0, min(len(hit), n - s, int(beat * SAMPLE_RATE)))]
            y[s:s + len(seg)] += g * seg
        put("roll_fill", f"roll__{e.name}_{int(bpm)}bpm_4b", y, e, ("sequenced_roll", e.category), 4.0)

    # turntable-scratch emulation: vari-speed playback (forward/back) of vocal chops and hits
    srcs = sorted((e for e in by_cat.get("vocal_fx", []) if e.duration_s >= 0.25), key=lambda e: e.path)[:6]
    srcs += sorted((e for e in by_cat.get("snare", []) + by_cat.get("clap", []) if not e.uncertain),
                   key=lambda e: e.path)[:2]
    for i, e in enumerate(srcs):
        x, _ = sf.read(str(lib / e.path), dtype="float64", always_2d=True)
        style = SCRATCH_STYLES[i % len(SCRATCH_STYLES)]
        put("vinyl_scratch", f"scratch_{style}__{e.name}", scratch(x, SAMPLE_RATE, style, beat),
            e, ("scratch_emulation", style))
    return out


SCRATCH_STYLES = ("baby", "forward", "chirp", "tear")


def scratch(x: np.ndarray, rate: int, style: str = "baby", beat_s: float = 0.5) -> np.ndarray:
    """Scratch emulation over one beat x 2: the platter speed follows a
    back-and-forth curve; 'forward'/'chirp' cut the fader on the back stroke /
    the second half of each stroke; 'tear' splits each forward push in two."""
    x = _to_stereo(x).astype(np.float64)
    n = int(2 * beat_s * rate)
    t = np.arange(n) / rate
    f = 2.0 / beat_s                                     # strokes per second (8ths)
    speed = 1.8 * np.sin(2 * np.pi * f / 2 * t)
    if style == "tear":
        speed *= 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * f * t))
    pos = np.clip(0.05 * rate + np.cumsum(speed), 0, len(x) - 1)
    y = np.stack([np.interp(pos, np.arange(len(x)), x[:, c]) for c in range(2)], axis=1)
    gate = np.ones(n)
    if style in ("forward", "chirp"):
        gate = (speed > 0).astype(float)
    if style == "chirp":
        phase = (t * f) % 1.0
        gate *= (phase < 0.5).astype(float)
    k = max(1, int(0.002 * rate))
    gate = np.convolve(gate, np.ones(k) / k, mode="same")
    return y * gate[:, None]


def stats(lib: str | Path) -> dict:
    L = SoundLibrary(lib)
    return {"files": len(L), "counts": L.counts(),
            "sources": {s: sum(e.source == s for e in L) for s in sorted({e.source for e in L})},
            "uncertain": sum(e.uncertain for e in L)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.sounds", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("raw")
    f.add_argument("--source", action="append")
    f.add_argument("--keep-git", action="store_true")
    s = sub.add_parser("synth")
    s.add_argument("raw")
    s.add_argument("--seed", type=int, default=0)
    b = sub.add_parser("build")
    b.add_argument("raw")
    b.add_argument("lib")
    b.add_argument("--no-derive", action="store_true")
    st = sub.add_parser("stats")
    st.add_argument("lib")
    v = sub.add_parser("verify")
    v.add_argument("lib")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        fetch(a.raw, a.source, a.keep_git)
    elif a.cmd == "synth":
        print(len(synthesize(Path(a.raw) / "djai-synth", a.seed)), "files")
    elif a.cmd == "build":
        build(a.raw, a.lib, derive=not a.no_derive)
    elif a.cmd == "stats":
        print(json.dumps(stats(a.lib), indent=1))
    elif a.cmd == "verify":
        probs = SoundLibrary(a.lib).verify()
        print("\n".join(probs) or "ok")
        return 1 if probs else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
