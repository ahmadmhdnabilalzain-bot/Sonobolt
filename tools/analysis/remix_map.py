"""Where a released remix takes its sung lines from in the original, and what its drops do.

Method: both recordings (voice stems when given) become 28 mel bands, 400-5000 Hz, 50 frames a second. The 2-beat
pattern of the remix is taken out, and each window of `--bars` bars is correlated with every place of the original.
Tempo rate (0.80-1.30) and pitch shift (-5..+5 semitones) are the pair with the best peaks. Per bar, the remix mix is
measured whole, under 120 Hz and over 5 kHz; a drop is where full bass returns after a stretch without it.

Limits: a window counts as found above a chosen correlation score (`SURE_Z`); it is not a probability and nothing here
is listening. "no voice" is said only for silence (on a remix voice stem: far below the loud voice); without a stem, a
bar with no sung line reads "unsure". New or heavily chopped lines also read "unsure". The bar grid is what the caller
gives (`--bpm`, `--t0`; one tempo throughout). An input that cannot be read, or is silent, gives "not read".

    python tools/analysis/remix_map.py --original O --remix R --bpm B --t0 SECONDS --bars 1 --out map.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from djai.lean import audio_io  # noqa: E402

SR, HOP = 16000, 320                # the matching rate; 50 frames a second is fine enough to place a sung line
FPS = SR / HOP
NFFT = 1024                         # 64 ms: resolves the partials of a voice
BAND_LO, BAND_HI, BANDS = 400, 5000, 28   # the voice's range, above bass and kick
SHIFTS = (-2, -1, 0, 1, 2)          # semitones tried with every rate: where released remixes usually are
FAR_SHIFTS = (-5, -4, -3, 3, 4, 5)  # tried afterwards at the best rate only, to keep the search short
RATES = (0.80, 1.30, 0.01)          # slowest, fastest, step; then refined by 0.001
PROBES, PROBE_S, BEST_PROBES = 14, 6.0, 5   # windows that choose rate and shift; only the best count (voice is not everywhere)
HIGHPASS_S = 1.0                    # removes slow level and tone changes, keeps the melody's movement
BEAT_BLOCK = 4                      # 2-beat periods per block (2 bars): short, so a changing drum part follows
ENERGY_FLOOR_PCT = 40               # stops near-empty places of the original from winning by normalisation
SURE_Z = 5.5                        # peak this many deviations above all other places counts as found: a choice
JOIN_S = 0.3                        # a following window continues a run if its source is this close to the expected one
REPEAT_S = 0.2                      # source ranges this close count as the same piece
VOICE_GAP_DB = 30                   # a voice stem this far under its loud level holds only separation leftovers
SILENT_RMS = 1e-4                   # -80 dBFS: nothing to measure
FLAT_POWER = 1e-6                   # a window with nothing left after the pattern is removed cannot be matched
LEVEL_SR = 22050                    # keeps the band over 5 kHz
LOW_HZ, HIGH_HZ = 120, 5000         # bass (kick and sub) and treble (risers, hats)
LOUD_PCT = 90                       # "the loud parts": levels are told relative to this percentile of bars
DROP_BARS, DROP_FULL_BARS = 8, 7    # a drop keeps its bass for 7 of the next 8 bars
DROP_HOLD_DB, DROP_FIRST_DB = -3.5, -2.5    # "full bass" across the drop, and stricter on its first bar
OUT_DB = -5                         # "without bass": at least 5 dB down
LAST_BAR_DB = -2.5                  # the bar right before a drop may carry a fill, so it only has to be lower
LEAD_BARS = 4                       # bars before a drop that must average without bass
MIN_BEFORE, REF_BARS, SHOW_BEFORE = 6, 6, 8   # history needed, bars that set the drop's level, bars listed before it
PARTS = ("rows", "runs", "repeats", "levels", "drops")


class NotRead(Exception):
    """An input that cannot be measured."""


def read_audio(path: str | Path, rate: int) -> np.ndarray:
    """Mono float32 at ``rate``; NotRead for a file that does not decode or is silent."""
    try:
        x = audio_io.load(path, rate).mean(axis=1)
    except (subprocess.CalledProcessError, OSError, RuntimeError, ValueError) as exc:
        raise NotRead(f"{Path(path).name}: does not decode") from exc
    if len(x) < NFFT * 2 or not np.isfinite(x).all():
        raise NotRead(f"{Path(path).name}: too short or not finite")
    if np.sqrt(np.mean(np.square(x, dtype=np.float64))) < SILENT_RMS:
        raise NotRead(f"{Path(path).name}: silent")
    return x


def bands(x: np.ndarray, shift: float = 0.0) -> np.ndarray:
    """Log mel-like band energies (frames, BANDS), the band edges moved by ``shift`` semitones."""
    window, count = np.hanning(NFFT), (len(x) - NFFT) // HOP
    power = np.empty((count, NFFT // 2 + 1), np.float32)
    for i in range(0, count, 4000):
        j = np.arange(i, min(count, i + 4000))
        power[j] = np.abs(np.fft.rfft(x[j[:, None] * HOP + np.arange(NFFT)] * window, axis=1)) ** 2
    freq = np.fft.rfftfreq(NFFT, 1 / SR)
    edges = np.geomspace(BAND_LO, BAND_HI, BANDS + 1) * 2 ** (shift / 12)
    out = []
    for lo, hi in zip(edges, edges[1:]):
        inside = (freq >= lo) & (freq < hi)
        out.append(power[:, inside].sum(1) if inside.any() else power[:, np.argmin(abs(freq - lo))])
    out = np.stack(out, 1)
    return np.log(out + 1e-4 * out.mean(0) + 1e-9)


def highpass(m: np.ndarray) -> np.ndarray:
    k = int(HIGHPASS_S * FPS) | 1
    flat = np.ones(k) / k
    return m - np.stack([np.convolve(m[:, i], flat, "same")[:len(m)] for i in range(m.shape[1])], 1)


def without_beat(m: np.ndarray, bpm: float, t0: float) -> np.ndarray:
    """Subtract, per 2-bar block, the median of each position inside 2 beats: the drum loop, not the sung line."""
    period = 2 * 60 / bpm * FPS
    idx = np.arange(len(m)) - t0 * FPS
    phase, block = np.round(idx % period).astype(int), (idx // (BEAT_BLOCK * period)).astype(int)
    out = m.copy()
    for b in np.unique(block):
        for p in np.unique(phase):
            at = np.flatnonzero((block == b) & (phase == p))
            if len(at):
                out[at] -= np.median(m[at], 0)
    return out


class Finder:
    """Correlation of remix windows against the original at any rate and shift."""

    def __init__(self, original: np.ndarray):
        self.original, self.cache = original, {}
        self.n = 2 ** int(np.ceil(np.log2(len(original) / HOP / 0.72 + 4000)))

    def table(self, rate: float, shift: int):
        if shift not in self.cache:
            self.cache[shift] = bands(self.original, -shift)
        m = self.cache[shift]
        t = np.arange(int(len(m) / rate)) * rate
        i = np.clip(t.astype(int), 0, len(m) - 2)
        frac = (t - i)[:, None]
        o = highpass(m[i] * (1 - frac) + m[i + 1] * frac)
        return np.fft.rfft(o, self.n, axis=0), np.concatenate([[0], np.cumsum((o ** 2).sum(1))]), len(o)

    def transform(self, q: np.ndarray):
        return np.conj(np.fft.rfft(q, self.n, axis=0))

    def match(self, table, q: np.ndarray, ready=None):
        """(correlation, z, frame) of the best place, or None when the window cannot be compared."""
        spectrum, energy, n = table
        length = len(q)
        if not length or length >= n or np.mean(q ** 2) < FLAT_POWER:
            return None
        ready = self.transform(q) if ready is None else ready
        c = np.fft.irfft((spectrum * ready).sum(1), self.n)[:n - length]
        e = np.sqrt(np.maximum(energy[length:length + len(c)] - energy[:len(c)], 1e-6))
        c = c / (np.maximum(e, np.percentile(e, ENERGY_FLOOR_PCT)) * np.sqrt((q ** 2).sum()) + 1e-9)
        j = int(c.argmax())
        return float(c[j]), float((c[j] - c.mean()) / (c.std() + 1e-12)), j

    def rate_and_shift(self, remix_bands: np.ndarray):
        """The rate and shift whose best probe windows stand out most."""
        width = int(PROBE_S * FPS)
        starts = [int(len(remix_bands) * (k + 0.5) / PROBES) for k in range(PROBES)]
        probes = [remix_bands[a:a + width] for a in starts if a + width < len(remix_bands)]
        if not probes:
            raise NotRead("remix too short to find its tempo")
        probes = [(q, self.transform(q)) for q in probes]      # the same for every rate: do it once

        def score(rate, shift):
            table = self.table(rate, shift)
            z = sorted((hit[1] for q, ready in probes if (hit := self.match(table, q, ready))), reverse=True)
            return sum(z[:BEST_PROBES]), rate, shift

        lo, hi, step = RATES
        best = max(score(r, s) for s in SHIFTS for r in np.arange(lo, hi, step))
        best = max([best] + [score(r, best[2]) for r in np.arange(best[1] - step, best[1] + step + 1e-4, 0.001)])
        best = max([best] + [score(best[1], s) for s in FAR_SHIFTS])
        return float(round(best[1], 4)), int(best[2])


def grid(t0: float, length: float, total: float) -> list[float]:
    """Starts of the windows of ``length`` seconds anchored at ``t0`` that lie inside the recording."""
    out, k = [], int(np.ceil(-t0 / length - 1e-9))
    while t0 + (k + 1) * length <= total + 1e-6:
        out.append(t0 + k * length)
        k += 1
    return out


def db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-9))


def find_rows(original: np.ndarray, remix: np.ndarray, bpm: float, t0: float, bars: int = 1,
              original_t0: float = 0.0, voice_stem: bool = False):
    """(rate, shift, rows): per window of the remix, where in the original its sung line is found."""
    mb = highpass(without_beat(bands(remix), bpm, t0))
    finder = Finder(original)
    rate, shift = finder.rate_and_shift(mb)
    table = finder.table(rate, shift)
    length = bars * 240 / bpm
    starts = grid(t0, length, len(remix) / SR)
    if not starts:
        raise NotRead("remix holds no whole window")
    levels = [db(remix[max(0, int(t * SR)):int((t + length) * SR)]) for t in starts]
    floor = np.percentile(levels, LOUD_PCT) - VOICE_GAP_DB if voice_stem else 20 * np.log10(SILENT_RMS)
    source_bar = 240 / (bpm / rate)
    rows = []
    for t, level in zip(starts, levels):
        row = {"bar": int(round((t - t0) / (240 / bpm))), "t": round(t, 3), "status": "no voice",
               "source_s": None, "source_bar": None, "corr": None, "z": None}
        if level > floor:
            a = max(0, int(round(t * FPS)))
            hit = finder.match(table, mb[a:a + int(length * FPS)])
            row["status"] = "unsure"
            if hit:
                row.update(corr=round(hit[0], 3), z=round(hit[1], 2))
                if hit[1] >= SURE_Z:
                    source = hit[2] / FPS * rate
                    row.update(status="found", source_s=round(source, 2),
                               source_bar=round((source - original_t0) / source_bar, 2))
        rows.append(row)
    return rate, shift, rows


def runs_and_repeats(rows: list[dict], bars: int, window_s: float, rate: float):
    """Uncut runs (consecutive windows reading the original straight on) and pieces of the original used again."""
    step, runs = window_s * rate, []
    for i, row in enumerate(rows):
        if row["status"] != "found":
            continue
        last = runs[-1] if runs else None
        if last and last["end"] == i - 1 and abs(row["source_s"] - last["last_s"] - step) < JOIN_S:
            last.update(end=i, last_s=row["source_s"], bars=last["bars"] + bars)
        else:
            runs.append({"bar": row["bar"], "bars": bars, "first_s": row["source_s"], "last_s": row["source_s"], "end": i})
    repeats = []
    for i, q in enumerate(runs):
        for p in runs[:i]:
            lo, hi = max(p["first_s"], q["first_s"]), min(p["last_s"], q["last_s"])
            if hi - lo > -REPEAT_S:
                repeats.append({"source_from_s": round(min(lo, hi), 2), "source_to_s": round(max(lo, hi) + step, 2),
                                "bar": p["bar"], "bars": p["bars"], "again_bar": q["bar"], "again_bars": q["bars"]})
                break
    out = [{"bar": r["bar"], "bars": r["bars"], "source_from_s": r["first_s"], "source_to_s": round(r["last_s"] + step, 2)}
           for r in runs if r["bars"] >= 2]
    return out, repeats


def bar_levels(mix: np.ndarray, bpm: float, t0: float, rate: int = LEVEL_SR) -> list[dict]:
    """Per bar: level of the whole, the bass and the treble, in dB relative to the loud bars."""
    bar = 240 / bpm
    signals = [mix, sosfilt(butter(4, LOW_HZ, "low", fs=rate, output="sos"), mix),
               sosfilt(butter(4, HIGH_HZ, "high", fs=rate, output="sos"), mix)]
    starts = grid(t0, bar, len(mix) / rate)
    if not starts:
        return []
    values = np.array([[db(s[max(0, int(t * rate)):int((t + bar) * rate)]) for s in signals] for t in starts])
    values -= np.percentile(values, LOUD_PCT, axis=0)
    return [{"bar": int(round((t - t0) / bar)), "t": round(t, 3), "all_db": round(float(v[0]), 1),
             "low_db": round(float(v[1]), 1), "high_db": round(float(v[2]), 1)} for t, v in zip(starts, values)]


def find_drops(levels: list[dict], rows: list[dict]) -> list[dict]:
    """Bars where full bass returns after a stretch without it, and what that stretch does."""
    al, lo, hi = (np.array([bar[k] for bar in levels]) for k in ("all_db", "low_db", "high_db"))
    found = [r for r in rows if r["status"] == "found"]
    drops = []
    for i in range(MIN_BEFORE, len(levels) - DROP_BARS):
        if not ((lo[i:i + DROP_BARS] > DROP_HOLD_DB).sum() >= DROP_FULL_BARS and lo[i] > DROP_FIRST_DB
                and lo[i - LEAD_BARS:i].mean() < OUT_DB and lo[i - 1] < LAST_BAR_DB):
            continue
        ref_all, ref_lo, ref_hi = (np.median(x[i:i + REF_BARS]) for x in (al, lo, hi))
        j = i
        while (j > 0 and lo[j - 1] - ref_lo < OUT_DB) or (j > 1 and j == i and lo[j - 2] - ref_lo < OUT_DB):
            j -= 1
        stretch, edge = slice(j, i), max(1, min(2, i - j))
        before = slice(max(0, i - SHOW_BEFORE), i)
        bar = levels[i]["bar"]
        sung = next((r for r in found if r["bar"] >= bar), None)
        drops.append({
            "bar": bar, "t": levels[i]["t"], "bars_without_bass": i - j,
            "level_below_drop_db": round(float(ref_all - np.median(al[stretch])), 1) if i > j else None,
            "treble_rise_db": round(float(hi[i - edge:i].mean() - hi[j:j + edge].mean()), 1) if i - j > 1 else None,
            "before_all_db": [round(float(v - ref_all), 1) for v in al[before]],
            "before_low_db": [round(float(v - ref_lo), 1) for v in lo[before]],
            "before_high_db": [round(float(v - ref_hi), 1) for v in hi[before]],
            "first_sung_bar": sung["bar"] if sung else None})
    return drops


def analyse(original, remix, bpm: float, t0: float, bars: int = 1, original_voice=None, remix_voice=None,
            original_t0: float = 0.0) -> dict:
    """The whole report for a pair of files. An input that cannot be read gives "not read", never empty lists."""
    head = {"bpm": bpm, "t0": t0, "window_bars": bars}
    try:
        if not (bpm > 0 and bars >= 1):
            raise NotRead("bpm and bars must be positive")
        y = read_audio(original_voice or original, SR)
        x = read_audio(remix_voice or remix, SR)
        mix = read_audio(remix, LEVEL_SR)
        rate, shift, rows = find_rows(y, x, bpm, t0, bars, original_t0, voice_stem=bool(remix_voice))
        levels = bar_levels(mix, bpm, t0)
        if not levels:
            raise NotRead("remix holds no whole bar")
    except NotRead as exc:
        return {**head, "status": "not read", "why": str(exc), "rate": "not read", "shift": "not read",
                **{part: "not read" for part in PARTS}}
    found = any(r["status"] == "found" for r in rows)
    window_s = bars * 240 / bpm
    runs, repeats = runs_and_repeats(rows, bars, window_s, rate)
    used = np.zeros(int(len(y) / SR) + int(window_s * rate) + 2, bool)
    for run in runs:
        used[int(run["source_from_s"]):int(run["source_to_s"]) + 1] = True
    return {**head, "status": "ok", "rate": rate if found else "not found", "shift": shift if found else "not found",
            "original_s": round(len(y) / SR, 1), "used_in_runs_s": int(used[:int(len(y) / SR)].sum()),
            "rows": rows, "runs": runs, "repeats": repeats, "levels": levels, "drops": find_drops(levels, rows)}


def table(report: dict) -> str:
    """The short printed form."""
    if report["status"] != "ok":
        return f"not read: {report['why']}"
    rows = report["rows"]
    found = sum(r["status"] == "found" for r in rows)
    shift = report["shift"] if isinstance(report["shift"], str) else f"{report['shift']:+d}"
    out = [f"rate {report['rate']}  shift {shift} semitones  found {found} of {len(rows)} windows",
           "remix bar: original bar ('unsure' no place stands out, '-' no voice)"]
    cells = [f"{r['bar']:4d}:{r['source_bar']:6.1f}" if r["status"] == "found"
             else f"{r['bar']:4d}:{'unsure' if r['status'] == 'unsure' else '-':>6}" for r in rows]
    out += ["  ".join(cells[i:i + 8]) for i in range(0, len(cells), 8)]
    out += [f"run: bar {r['bar']}, {r['bars']} bars from {r['source_from_s']}-{r['source_to_s']} s" for r in report["runs"]]
    out += [f"again: {r['source_from_s']}-{r['source_to_s']} s at bar {r['bar']} and bar {r['again_bar']}"
            for r in report["repeats"]]
    out += [f"drop: bar {d['bar']} ({d['t']} s), {d['bars_without_bass']} bars without bass, "
            f"level {d['level_below_drop_db']} dB under, treble rise {d['treble_rise_db']} dB, "
            f"first sung bar {d['first_sung_bar']}" for d in report["drops"]] or ["no drop found"]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--original", required=True)
    p.add_argument("--remix", required=True)
    p.add_argument("--original-voice", help="the original's voice stem, used for matching")
    p.add_argument("--remix-voice", help="the remix's voice stem, used for matching and for 'no voice'")
    p.add_argument("--bpm", type=float, required=True, help="tempo of the remix")
    p.add_argument("--t0", type=float, required=True, help="seconds of a bar start in the remix; bar 0")
    p.add_argument("--bars", type=int, default=1, help="window length in bars (1 or 2)")
    p.add_argument("--original-t0", type=float, default=0.0, help="seconds of bar 0 in the original")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    report = analyse(a.original, a.remix, a.bpm, a.t0, a.bars, a.original_voice, a.remix_voice, a.original_t0)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(table(report))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
