"""Where the bar line of a finished groove file is: half a bar, a whole half or one beat off (DJAI-523).

    PYTHONPATH=src python tools/qa/bar_proof.py BUILD_DIR [BUILD_DIR ...] [--stems DIR] [--split]

``BUILD_DIR`` holds the MP3 and ``<NN>_qa.json`` of ``groove_build.build_song``. ``--stems`` reads ``DIR/<NN>/*.flac``
(bass, drums, melody, vocals of the ORIGINAL song) and lines them up with the file by correlation; without it, harmony and
drums are split from the file itself. With stems, only the part that follows the original is judged: an intro built from
looped bars is left out and the line says from which second; run ``--split`` as well to cover it. ``--split`` does that even when stems are given. No beat tracker is used. One line
per file, numbers only, no titles: BAR OK, BAR OFF from second X by N beats, or NOT SETTLED.

Three questions, answered apart, on the file's own grid (beat 1 at ``beat1_s``, one beat every 60 / bpm):
1. Is half a bar inserted, and where? At every split point, each 2-bar window before it looks for its best repeat after
   it, at a lag of 4n beats and of 4n+2. ``margin`` is the median of (4n minus 4n+2) over the windows that repeat at all;
   it turns negative across 2 extra beats.
2. Is beat 1 the right half of the bar? Chord changes (the top quarter of beat-to-beat chroma change) by beat of the bar,
   for the whole file and per 8 bars; the low-band onsets of drums and bass on 1 against 3 are a second argument.
3. Is it off by one beat? The same chord changes leading on beat 2 or 4.

Limits: every threshold below is a heuristic read on a few real songs and synthetic ones, not a probability. A song without
drums, or whose harmony does not change, is NOT SETTLED, never OK; without stems "drumless" is judged on a split of the mix
and is weaker. Harmony that changes every half bar, pushed (early) chords, and two insertions a few bars apart that cancel
can each give NOT SETTLED or be missed. A half bar in the first or last 4 bars has no far side to compare with. Nobody
listens, and this is not rekordbox.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

SR, HOP, DRUM_HOP = 22050, 512, 256
WINDOW, EDGE = 8, 16                # beats in a compared window; a split leaves at least 4 bars on each side
MARGIN = 0.10                       # heuristic: clean songs measured 0.29 (drums) and 0.51 (chroma) at the smallest split
REPEAT, REPEATS = 0.5, 4            # heuristic: likeness that counts as a repeat, and how many a split needs
LEAD = 0.65                         # heuristic: the leading beat's share against the next one that names it
BLOCK, BLOCK_CHANGES = 32, 4        # 8 bars, and the chord changes a block needs before it says anything
MIN_CHANGE = 0.05                   # heuristic: 90th percentile of beat-to-beat chroma distance below this is one chord
SAME_S = 0.1                        # an offset this near the song's own is the song running on
MIN_DRUM_DB = -30.0                 # heuristic: drums this far under the whole file count as no drums


def _unit(x):
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def _rms(y):
    return float(np.sqrt(np.mean(np.square(y)) + 1e-20))


def features(harm, drums, bass, bpm: float, beat1_s: float, n: int, at=lambda t: t, sr: int = SR) -> dict:
    """Per beat of the file's grid: chroma, drum pattern (8 steps), low-band attack. ``at`` maps file time to audio time."""
    import librosa

    per = 60.0 / bpm
    edges = np.array([at(beat1_s + i * per / 8) for i in range(8 * n + 1)])
    chroma = librosa.feature.chroma_cqt(y=harm, sr=sr, hop_length=HOP)

    def attacks(y):
        mel = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=sr, hop_length=DRUM_HOP, n_mels=64), ref=np.max)
        return np.maximum(np.diff(mel, axis=1, prepend=mel[:, :1]), 0)

    def near(env, t, reach=4):
        c = int(t * sr / DRUM_HOP)
        part = env[:, max(c - reach, 0):max(c + reach + 1, 0)]
        return part.max(1) if part.shape[1] else np.zeros(len(env))

    on = attacks(drums)
    bands = np.stack([on[:8].mean(0), on[8:36].mean(0), on[36:].mean(0)])
    low = bands[:1] + attacks(bass)[:8].mean(0)[:bands.shape[1]]
    c, d, k = [], [], []
    for i in range(n):
        a, b = (max(int(edges[8 * j] * sr / HOP), 0) for j in (i, i + 1))
        c.append(chroma[:, a:max(b, a + 1)].mean(1) if a < chroma.shape[1] else np.zeros(12))
        d.append(np.concatenate([near(bands, edges[8 * i + s]) for s in range(8)]))
        k.append(float(near(low, edges[8 * i])[0]))
    return {"chroma": np.array(c), "drums": np.array(d), "low": np.array(k)}


def split_margins(x) -> dict[int, float]:
    """``{split beat: median of (best repeat at 4n minus at 4n+2)}`` over the windows before it that repeat after it."""
    x = _unit(x - x.mean(0))
    sim, n = x @ x.T, len(x)
    starts = range(n - WINDOW + 1)
    win = np.array([[np.mean(np.diagonal(sim[i:i + WINDOW, j:j + WINDOW])) for j in starts] for i in starts])
    out = {}
    for s in range(EDGE, n - EDGE + 1, 2):
        before = np.arange(0, s - WINDOW + 1, 4)
        best = [win[np.ix_(before, np.arange(s + (phase - s) % 4, n - WINDOW + 1, 4))].max(1) for phase in (0, 2)]
        real = np.maximum(*best) >= REPEAT      # a window with no repeat on the far side says nothing
        if real.sum() >= REPEATS:
            out[s] = float(np.median((best[0] - best[1])[real]))
    return out


def repeat_shares(x, gain: float = 0.03) -> tuple[float, float]:
    """Shares of 2-bar windows whose best repeat anywhere is clearly at 4n, and clearly at 4n+2."""
    x = _unit(x - x.mean(0))
    sim, n = x @ x.T, len(x)
    wins = [0, 0]
    starts = range(0, n - WINDOW + 1, 4)
    for i in starts:
        best = [-9.0, -9.0]
        for j in range(i % 2, n - WINDOW + 1, 2):
            if abs(j - i) >= WINDOW:
                phase = (j - i) % 4 // 2
                best[phase] = max(best[phase], float(np.mean(np.diagonal(sim[i:i + WINDOW, j:j + WINDOW]))))
        wins[0] += best[0] > best[1] + gain
        wins[1] += best[1] > best[0] + gain
    return wins[0] / max(len(starts), 1), wins[1] / max(len(starts), 1)


def changes(chroma) -> tuple[np.ndarray, float]:
    """Beats that are chord changes (top quarter of beat-to-beat chroma distance), and how strong changes get."""
    u = _unit(chroma)
    nov = np.r_[0.0, 1 - np.sum(u[1:] * u[:-1], 1)]
    strength = float(np.quantile(nov, 0.9))
    return (nov > max(float(np.quantile(nov, 0.75)), MIN_CHANGE)), strength


def judge(f: dict, bpm: float, beat1_s: float, drum_db: float) -> dict:
    """The verdict and every number behind it, from ``features`` and the drums' level against the whole file."""
    n, per = len(f["chroma"]), 60.0 / bpm
    at = lambda beat: round(beat1_s + beat * per, 1)
    hit, strength = changes(f["chroma"])
    count = [int(hit[k::4].sum()) for k in range(4)]
    low = [float(f["low"][k::4].mean()) for k in range(4)]
    m = {"beats": n, "changes": count, "drum_db": drum_db, "strength": strength,
         "low_on_1": low[0] / (low[0] + low[2] + 1e-9)}
    blocks = []
    for s in range(0, n, BLOCK):
        c1, c3 = int(hit[s:s + BLOCK:4].sum()), int(hit[s + 2:s + BLOCK:4].sum())
        if c1 + c3 >= BLOCK_CHANGES:
            blocks.append((s, c1, c3))
    m["blocks_on_3"] = [at(s) for s, c1, c3 in blocks if c3 > c1]

    def verdict(word, why, second=None, beats=None):
        return m | {"verdict": word, "why": why, "from_s": second, "by_beats": beats}

    if n < 2 * EDGE + WINDOW:
        return verdict("NOT SETTLED", "too short")
    margins = {}
    for name, x in (("chroma", f["chroma"]), ("drums", f["drums"])):
        pairs = split_margins(x)
        split = min(pairs, key=pairs.get, default=0)
        margins[name] = (pairs.get(split, 0.0), split)
        m[f"margin_{name}"], m[f"margin_{name}_s"] = margins[name][0], at(split)
        m[f"repeats_{name}"] = repeat_shares(x)
    if drum_db < MIN_DRUM_DB:
        return verdict("NOT SETTLED", "no drums")
    if strength < MIN_CHANGE or sum(count) < 2 * BLOCK_CHANGES:
        return verdict("NOT SETTLED", "harmony does not change")
    worst, split = min(margins.values())
    if worst < -MARGIN and max(v for v, _ in margins.values()) <= MARGIN:
        return verdict("BAR OFF", "half a bar inserted", at(split), 2)
    top, second = sorted(range(4), key=lambda k: -count[k])[:2]
    clear = count[top] >= LEAD * (count[top] + count[second])
    if clear and top in (1, 3):
        return verdict("BAR OFF", "chords change a beat off the bar line", at(0), 1 if top == 1 else -1)
    if clear and top == 2:
        if worst < -MARGIN or len(m["blocks_on_3"]) < len(blocks):
            return verdict("NOT SETTLED", "beat 3 leads, but not in the whole song")
        return verdict("BAR OFF", "beat 1 is the other half", at(0), 2)
    if worst < -MARGIN:
        return verdict("NOT SETTLED", "drums and harmony disagree on an extra half bar")
    if margins["chroma"][0] <= MARGIN:
        return verdict("NOT SETTLED", "repeats do not tell the halves apart")
    if not clear:
        return verdict("NOT SETTLED", "chord changes do not name beat 1")
    starts = [s for s, c1, c3 in blocks if c3 > c1]
    if any(b - a == BLOCK for a, b in zip(starts, starts[1:])):
        return verdict("NOT SETTLED", "16 bars in a row lead on beat 3")
    if m["low_on_1"] < 1 - LEAD:
        return verdict("NOT SETTLED", "kick and bass lead on beat 3")
    return verdict("BAR OK", "")


def line(name: str, bpm: float, m: dict, source: str) -> str:
    head = f"{name} {m['verdict']}"
    if m["verdict"] == "BAR OFF":
        head += f" from second {m['from_s']:g} by {m['by_beats']} beats"
    if m["why"]:
        head += f" ({m['why']})"
    text = f"{head} {bpm:g} BPM, {m['beats']} beats, {source}, chord changes on beat 1-4 {m['changes']}"
    for k in ("chroma", "drums"):
        if f"margin_{k}" in m:
            a, b = m[f"repeats_{k}"]
            text += (f", {k} repeats 4n {a:.0%} / 4n+2 {b:.0%}, smallest split margin {m[f'margin_{k}']:+.2f}"
                     f" at {m[f'margin_{k}_s']:g} s")
    return (text + f", low band 1 against 3 {m['low_on_1']:.0%}, drums {m['drum_db']:+.0f} dB"
            + (f", 8-bar blocks led by 3 at s {m['blocks_on_3']}" if m["blocks_on_3"] else ""))


def line_up(built, original, rate: float, sr: int = SR, win_s: float = 6.0, step_s: float = 4.0):
    """``(map from file time to original time, second the file follows the original from)``.

    The map is ``t * rate`` plus the offset correlation finds. An intro built from looped or moved bars has other offsets
    than the song; the second returned is where the song's own offset begins."""
    import librosa
    from scipy.signal import fftconvolve

    energy = np.cumsum(np.r_[0.0, np.square(original, dtype=float)])
    times, offs = [], []
    for t in np.arange(1.0, len(built) / sr - win_s, step_s):
        part = built[int(t * sr):int((t + win_s) * sr)]
        if abs(rate - 1) > 1e-6:
            part = librosa.resample(part, orig_sr=sr, target_sr=sr * rate)
        if len(part) >= len(original) or _rms(part) < 1e-4:
            continue
        corr = fftconvolve(original, part[::-1], mode="valid")
        norm = np.sqrt(np.maximum(energy[len(part):] - energy[:-len(part)], 1e-9)) * np.linalg.norm(part)
        score = corr / norm
        i = int(np.argmax(score))
        if score[i] > 0.6:
            times.append(t)
            offs.append(i / sr - t * rate)
    if not times:
        raise ValueError("stems do not line up with the file")
    times, offs = np.array(times), np.array(offs)
    main_off = float(np.median(offs))
    own = np.abs(offs - main_off) <= SAME_S
    times, offs = times[own], offs[own]
    start = float(times[0]) if times[0] > 1.0 else 0.0
    return (lambda t: t * rate + float(np.interp(t, times, offs))), start


def check(build: Path, stems: Path | None, split: bool) -> str:
    import librosa

    load = lambda f: librosa.load(f, sr=SR, mono=True)[0]
    rep = json.loads(next(build.glob("*_qa.json")).read_text(encoding="utf-8"))
    name = build.name
    if rep["status"] == "refused":
        return f"{name} REFUSED {rep['reason']}"
    bpm, first = rep["bpm"], rep["beat1_s"]
    built = load(next(build.glob("*.mp3")))
    n = int((len(built) / SR - first) * bpm / 60)
    at, source = (lambda t: t), "split from the file"
    if stems and not split:
        parts = {f.stem: load(f) for f in sorted((stems / name).glob("*.flac"))}
        size = max(len(y) for y in parts.values())
        whole = sum(np.pad(y, (0, size - len(y))) for y in parts.values())
        native = (rep.get("one_tempo") or {}).get("native_bpm") or bpm
        at, start = line_up(built, whole, bpm / native)
        skip = 4 * int(np.ceil(max(start - first, 0) * bpm / 240))      # whole bars, so the bar phase is kept
        first, n = first + skip * 60 / bpm, n - skip
        source = f"stems from {first:.0f} s" if skip else "stems"
        harm, drums, bass = parts["bass"] + parts["melody"], parts["drums"], parts["bass"]
        mix = _rms(whole)
    else:
        harm, drums = librosa.effects.hpss(built, margin=2.0)
        bass, mix = harm, _rms(built)
    f = features(harm, drums, bass, bpm, first, n, at)
    return line(name, bpm, judge(f, bpm, first, 20 * np.log10(_rms(drums) / mix)), source)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+", type=Path)
    ap.add_argument("--stems", type=Path)
    ap.add_argument("--split", action="store_true")
    args = ap.parse_args()
    for d in args.builds:
        try:
            print(check(d, args.stems, args.split), flush=True)
        except (OSError, StopIteration, KeyError, ValueError) as e:
            print(f"{d.name} NO RESULT {type(e).__name__}", flush=True)     # the message can hold a file name


if __name__ == "__main__":
    main()
