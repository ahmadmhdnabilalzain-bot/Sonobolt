"""Stretchers on real voice and melody stems, in numbers that need no ear (DJAI-579). One process, resumable.

    PYTHONPATH=src python -m tools.stretch.measure SONG_FOLDER ... --out OUT [--seconds 10] [--tools a,b]

A song folder holds ``song.json`` (``scale``) and ``vocals.npy``, ``other.npy`` (stereo, 44.1 kHz). Each tool gets the same
loudest ``--seconds`` of a part at 0.94, 0.97, 1.03 and 1.06 times the tempo and at -2, -1, +1, +2 semitones. Results are
appended to ``OUT/results.jsonl`` (what is there is not done again); ``OUT/table.txt`` has one table per tool. A folder is
named by its number only.

Tools: ``r2-crisp`` (what the booth uses for voice and melody), ``r3``, ``signalsmith`` and ``signalsmith-long`` (need
``python-stretch``, MIT: ``pip install --target DIR python-stretch==0.3.1`` and DIR on PYTHONPATH), ``vocoder`` (plain,
librosa). A tool that is not there is left out and said.

The numbers, each against the input, so none says what is pleasant:
- ``harm_db``: rms error of the level at the input's 30 strongest spectral peaks (at their moved places in a key move).
- ``noise_db``: change of the share of energy away from spectral peaks, frame by frame (more is rougher or phasier).
- ``smear_ms``: change of the 10-90 % rise of the consonants' attacks (above 2 kHz), median.
- ``side_db``: change of side against middle. ``corr``: change of the correlation of left and right.
- ``length_ms``: length against input/tempo. ``start_ms``: how late the loudness curve runs against the input's.
- ``cpu_s``: processor seconds, a separate program's included.
"""
from __future__ import annotations

import argparse
import json
import logging
import resource
from pathlib import Path

import numpy as np

from djai.lean import stretch

RATE = 44100
TEMPOS, KEYS = (0.94, 0.97, 1.03, 1.06), (-2, -1, 1, 2)
PARTS = ("vocals", "other")
N = 4096
log = logging.getLogger("stretch.measure")


def _signalsmith(block: float | None):
    import python_stretch

    def run(x, tempo, pitch):
        s = python_stretch.Signalsmith.Stretch()
        if block:
            s.configure(2, int(block * RATE), int(block * RATE / 4))
        else:
            s.preset(2, RATE)
        s.setTimeFactor(tempo)
        s.setTransposeFactor(pitch)
        gain = 0.9 / max(float(np.abs(x).max()), 1e-9)
        return s.process(np.ascontiguousarray((x * gain).T, np.float32)).T / gain

    return run


def _vocoder():
    import librosa

    def run(x, tempo, pitch):
        y = np.stack([librosa.effects.time_stretch(x[:, c], rate=tempo / pitch, n_fft=N) for c in (0, 1)], 1)
        if pitch != 1:
            y = np.stack([librosa.resample(y[:, c], orig_sr=RATE * pitch, target_sr=RATE, res_type="soxr_hq") for c in (0, 1)], 1)
        return y.astype(np.float32)

    return run


def tools(wanted: list[str] | None = None) -> dict:
    makers = {
        "r2-crisp": lambda: lambda x, t, p: stretch.rubberband(x, t, RATE, p, options="transients=crisp"),
        "r3": lambda: (lambda x, t, p: stretch.rubberband_r3(x, t, RATE, p)) if stretch.has_r3_cli() else None,
        "signalsmith": lambda: _signalsmith(None),
        "signalsmith-long": lambda: _signalsmith(0.24),
        "vocoder": _vocoder,
    }
    out = {}
    for name in wanted or makers:
        try:
            run = makers[name]()
        except ImportError:
            run = None
        if run is None:
            log.warning("tool %s is not here: left out", name)
        else:
            out[name] = run
    return out


def excerpt(folder: Path, part: str, seconds: float) -> np.ndarray | None:
    """The loudest ``seconds`` of a part as float32 stereo; None when it is silent."""
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    audio = np.load(folder / f"{part}.npy", mmap_mode="r")
    n, hop = int(seconds * RATE), RATE
    power = np.array([float(np.mean(np.square(np.asarray(audio[a:a + hop], np.float64)))) for a in range(0, len(audio) - hop, hop)])
    if len(power) < seconds:
        return None
    total = np.convolve(power, np.ones(int(seconds)), "valid")
    a = int(np.argmax(total)) * hop
    x = np.asarray(audio[a:a + n], np.float32) * float(record.get("scale", 1.0))
    return x if np.abs(x).max() > 1e-3 else None


def _frames(m: np.ndarray) -> np.ndarray:
    view = np.lib.stride_tricks.sliding_window_view(m, N)[:: N // 4]
    return np.abs(np.fft.rfft(view * np.hanning(N), axis=1))


def _peaks(s: np.ndarray, count: int = 30) -> list[int]:
    lo, hi = int(100 * N / RATE), int(5000 * N / RATE)
    found = [k for k in range(max(lo, 3), hi) if s[k] == s[k - 3:k + 4].max()]
    return sorted(found, key=lambda k: -s[k])[:count]


def _off_peaks(S: np.ndarray) -> float:
    """Share of the energy farther than two bins from a spectral peak, loud frames weighing most."""
    from scipy.ndimage import maximum_filter1d

    peak = np.zeros(S.shape, bool)
    peak[:, 1:-1] = (S[:, 1:-1] > S[:, :-2]) & (S[:, 1:-1] >= S[:, 2:]) & (S[:, 1:-1] > 0.05 * S.max(axis=1, keepdims=True))
    near = maximum_filter1d(peak, 5, axis=1)
    energy = S ** 2
    return float(1 - energy[near].sum() / (energy.sum() + 1e-20))


def _envelope(m: np.ndarray, hop: int) -> np.ndarray:
    total = np.concatenate(([0.0], np.cumsum(m.astype(np.float64) ** 2)))
    at = np.arange(0, len(m) - hop, hop)
    return np.sqrt((total[at + hop] - total[at]) / hop)


def _attacks(m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(envelope above 2 kHz every millisecond, places of its attacks)``."""
    from scipy.signal import butter, sosfiltfilt

    e = _envelope(sosfiltfilt(butter(4, 2000, "high", fs=RATE, output="sos"), m), RATE // 1000)
    db = 20 * np.log10(e + 1e-7)
    out, last = [], -1000
    for i in range(30, len(db) - 60):
        if db[i] - db[i - 15] >= 12 and db[i] > np.percentile(db, 95) - 20:
            if i - last > 80:
                out.append(i)
            last = i
    return e, np.array(out, int)


def _rise(e: np.ndarray, i: float) -> float | None:
    w = e[max(int(i) - 30, 0):int(i) + 60]
    if len(w) < 30 or w.max() <= 0:
        return None
    return float(np.argmax(w > 0.9 * w.max()) - np.argmax(w > 0.1 * w.max()))


def _side(x: np.ndarray) -> tuple[float, float]:
    mid, side = x.mean(axis=1), (x[:, 0] - x[:, 1]) / 2
    ratio = 10 * np.log10((np.mean(side ** 2) + 1e-12) / (np.mean(mid ** 2) + 1e-12))
    left, right = x[:, 0], x[:, 1]
    return float(ratio), float(np.dot(left, right) / (np.linalg.norm(left) * np.linalg.norm(right) + 1e-12))


def measure(x: np.ndarray, y: np.ndarray, tempo: float, pitch: float) -> dict:
    a, b = x.mean(axis=1), y.mean(axis=1)
    A, B = _frames(a), _frames(b)
    one, two = A.mean(axis=0), B.mean(axis=0)
    levels = []
    for k in _peaks(one):
        place = int(round(k * pitch))
        if place + 3 < len(two):
            levels.append(20 * np.log10((two[place - 2:place + 3].max() + 1e-9) / (one[k] + 1e-9)))
    levels = np.array(levels) - np.median(levels) if levels else np.zeros(1)

    e_in, marks = _attacks(a)
    e_out, _ = _attacks(b)
    smear = [r2 - r1 for i in marks if (r1 := _rise(e_in, i)) is not None and (r2 := _rise(e_out, i / tempo)) is not None]

    slow_in, slow_out = _envelope(a, RATE // 500), _envelope(b, RATE // 500)          # every 2 ms
    warped = np.interp(np.arange(len(slow_out)) * tempo, np.arange(len(slow_in)), slow_in)
    u, v = warped - warped.mean(), slow_out - slow_out.mean()
    lags = range(-50, 51)
    scores = [float(np.dot(u[50:-50], v[50 + lag:len(v) - 50 + lag])) if len(v) > 110 else 0.0 for lag in lags]
    (s_in, c_in), (s_out, c_out) = _side(x), _side(y)
    return {"harm_db": float(np.sqrt(np.mean(levels ** 2))), "noise_db": 10 * np.log10((_off_peaks(B) + 1e-9) / (_off_peaks(A) + 1e-9)),
            "smear_ms": float(np.median(smear)) if smear else None, "side_db": s_out - s_in, "corr": c_out - c_in,
            "length_ms": 1000 * (len(y) - len(x) / tempo) / RATE, "start_ms": 2.0 * list(lags)[int(np.argmax(scores))]}


def _cpu() -> float:
    own, child = (resource.getrusage(w) for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    return own.ru_utime + own.ru_stime + child.ru_utime + child.ru_stime


KEYS_OF_TABLE = ("harm_db", "noise_db", "smear_ms", "side_db", "corr", "length_ms", "start_ms", "cpu_s")


def table(rows: list[dict]) -> str:
    """One table per tool: each part and setting, the median over songs; the worst start and harmonic error beside it."""
    out = []
    for tool in sorted({r["tool"] for r in rows}):
        mine = [r for r in rows if r["tool"] == tool]
        out += [f"TOOL {tool} ({len({r['song'] for r in mine})} songs)",
                "part    setting | " + " | ".join(KEYS_OF_TABLE) + " | worst harm_db | worst |start_ms|"]
        for part in PARTS:
            for setting in [*(f"tempo {t}" for t in TEMPOS), *(f"key {k:+d}" for k in KEYS)]:
                here = [r for r in mine if r["part"] == part and r["setting"] == setting]
                if not here:
                    continue
                cells = []
                for name in KEYS_OF_TABLE:
                    values = [r[name] for r in here if r[name] is not None]
                    cells.append(f"{np.median(values):.2f}" if values else "-")
                out.append(f"{part:7} {setting:10} | " + " | ".join(cells)
                           + f" | {max(r['harm_db'] for r in here):.2f} | {max(abs(r['start_ms']) for r in here):.0f}")
        out.append("")
    return "\n".join(out)


def run(folders: list, out: str | Path, *, seconds: float = 10.0, wanted: list[str] | None = None, parts=PARTS) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    results = out / "results.jsonl"
    rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines() if line] if results.is_file() else []
    done = {(r["song"], r["part"], r["setting"], r["tool"]) for r in rows}
    have = tools(wanted)
    moves = [(f"tempo {t}", t, 1.0) for t in TEMPOS] + [(f"key {k:+d}", 1.0, 2 ** (k / 12)) for k in KEYS]
    for folder in map(Path, folders):
        for part in parts:
            todo = [(s, t, p, name) for s, t, p in moves for name in have if (folder.name, part, s, name) not in done]
            if not todo:
                continue
            x = excerpt(folder, part, seconds)
            if x is None:
                log.warning("song %s: %s is silent, left out", folder.name, part)
                continue
            for setting, tempo, pitch, name in todo:
                before = _cpu()
                try:
                    y = np.asarray(have[name](x, tempo, pitch), np.float32)
                except Exception as exc:  # noqa: BLE001 - one tool failing must not stop the run
                    log.warning("song %s %s %s %s failed: %s", folder.name, part, setting, name, exc)
                    continue
                row = {"song": folder.name, "part": part, "setting": setting, "tool": name, "cpu_s": _cpu() - before,
                       **measure(x, y, tempo, pitch)}
                rows.append(row)
                with results.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, default=float) + "\n")
    (out / "table.txt").write_text(table(rows), encoding="utf-8")
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="tools.stretch.measure")
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--tools", help="comma separated; all that are here when left out")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = run(a.folders, a.out, seconds=a.seconds, wanted=a.tools.split(",") if a.tools else None)
    log.info("%d results in %s", len(rows), a.out)


if __name__ == "__main__":
    main()
