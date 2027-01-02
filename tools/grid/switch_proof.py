"""The proof of ``switch_place.read_loose`` on made files, its rule and these choices written before any number was seen.

    PYTHONPATH=src python tools/grid/switch_proof.py

Made files, 120 BPM, 8 bars of intro and 8 of song. Intro: a shaker on the eighths. Song: a kick on every beat, a clap
on 2 and 4 with it, a hat between the beats. Every event comes early or late by its own Gaussian draw, SD = the spread;
the song's also by the step. Spreads 4, 8, 12, 16 ms, steps 0, 5, 10, 20 ms, 200 draws each, seeds fixed.

It holds only if (a) the true step lies within the stated half-width in at least 93 % of the cases read, over all of them
and over each spread, and (b) no 20 ms step is ever read as ok. Else the reading is dropped.
"""
import numpy as np
from scipy.signal import butter, sosfilt

from djai.lean import switch_place

RATE, BPM, BARS = 22050, 120.0, 8
BEAT = 60.0 / BPM
SPREADS, STEPS, DRAWS = (4.0, 8.0, 12.0, 16.0), (0.0, 5.0, 10.0, 20.0), 200


def sounds():
    t = np.arange(int(0.12 * RATE)) / RATE
    noise = np.random.default_rng(1).standard_normal(len(t))
    kick = 0.8 * np.sin(2 * np.pi * (55 * t + 3 * (1 - np.exp(-30 * t)))) * np.minimum(t / 0.001, 1) * np.exp(-t / 0.07)
    clap = 0.5 * sosfilt(butter(4, [800, 2500], "bandpass", fs=RATE, output="sos"), noise) * np.minimum(t / 0.001, 1) * np.exp(-t / 0.03)
    shaker = 0.4 * sosfilt(butter(4, 6000, "highpass", fs=RATE, output="sos"), noise) * np.minimum(t / 0.002, 1) * np.exp(-t / 0.015)
    return kick, clap, shaker


def made(spread_ms: float, step_ms: float, rng, kit) -> np.ndarray:
    kick, clap, shaker = kit
    x = 0.0005 * rng.standard_normal(int(2 * BARS * 4 * BEAT * RATE) + RATE)

    def put(sound, at):
        a = max(int(round(at * RATE)), 0)
        x[a:a + len(sound)] += sound[:len(x) - a]

    def jitter():
        return rng.normal(0.0, spread_ms) / 1000
    for eighth in range(BARS * 8):
        put(shaker, eighth * BEAT / 2 + jitter())
    for beat in range(BARS * 4, BARS * 8):
        late = step_ms / 1000 + jitter()
        put(kick, beat * BEAT + late)
        if beat % 2:
            put(clap, beat * BEAT + late)
        put(shaker, (beat + 0.5) * BEAT + step_ms / 1000 + jitter())
    return x


def main() -> None:
    kit = sounds()
    every_read = every_in = ok_at_20 = 0
    print("spread step | read of 200 | true step within half-width | ok unsure fault | median half-width")
    by_spread = {}
    for i, spread in enumerate(SPREADS):
        for j, step in enumerate(STEPS):
            found = [switch_place.read_loose(made(spread, step, np.random.default_rng([i, j, k]), kit), RATE, BPM, BARS) for k in range(DRAWS)]
            read = [f for f in found if f.state is not None]
            inside = sum(abs(f.value - step) <= f.half_width for f in read)
            states = [sum(f.state == s for f in read) for s in ("ok", "unsure", "fault")]
            every_read, every_in = every_read + len(read), every_in + inside
            had = by_spread.setdefault(spread, [0, 0])
            had[0], had[1] = had[0] + len(read), had[1] + inside
            if step == 20.0:
                ok_at_20 += states[0]
            half = f"{np.median([f.half_width for f in read]):.2f}" if read else "-"
            print(f"{spread:6.0f} {step:4.0f} | {len(read):3d} | {100 * inside / len(read) if read else float('nan'):5.1f} % "
                  f"| {states[0]:3d} {states[1]:3d} {states[2]:3d} | {half}", flush=True)
    shares = {s: (100 * b / a if a else None) for s, (a, b) in by_spread.items()}
    overall = 100 * every_in / every_read if every_read else 0.0
    holds = overall >= 93 and all(v is None or v >= 93 for v in shares.values()) and ok_at_20 == 0
    print(f"overall {overall:.1f} % of {every_read} read | by spread " + " ".join(f"{s:.0f}:{'-' if v is None else f'{v:.1f}'}" for s, v in shares.items())
          + f" | 20 ms steps read as ok: {ok_at_20} | {'HOLDS' if holds else 'DOES NOT HOLD'}")


if __name__ == "__main__":
    main()
