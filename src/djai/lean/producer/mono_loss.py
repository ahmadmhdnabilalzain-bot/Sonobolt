"""How much each "notes" sound loses in mono, written into ``sound_mono.json`` for the card field ``Sound.mono_db``.

``python -m djai.lean.producer.mono_loss write`` after a sound is added or changed. The figure: the worst third octave
(125 Hz to 10 kHz, those holding over 1 % of the sound's power) of a twelve-note hook at MIDI 62 and at 70, velocity
0.85, usual settings: dB by which left plus right halved lies under the two sides' average power. It is the sound alone:
the strip, the sends and the buses of a track change what a remix loses, and that is read on the remix.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from . import sound_registry

HOOK = ((0, .34, 0), (.36, .5, 2), (.9, .5, 4), (1.45, .34, 2), (1.8, .5, 2), (2.35, .3, 0), (2.7, .15, -2), (2.9, .3, -5),
        (3.3, .55, 0), (3.9, .5, 0), (4.45, .25, 0), (4.75, .4, 0))     # (start s, length s, semitones from the middle)
MIDDLES = (62, 70)
RATE = 44100


def loss(audio: np.ndarray, rate: int = RATE) -> float:
    """dB lost in mono in the worst third octave of ``audio``; 0 or more."""
    audio = np.asarray(audio, np.float64)
    if audio.ndim == 1:
        return 0.0
    left, right = np.fft.rfft(audio[:, 0]), np.fft.rfft(audio[:, 1])
    whole, middle = (np.abs(left) ** 2 + np.abs(right) ** 2) / 2, np.abs((left + right) / 2) ** 2
    hz, most = np.fft.rfftfreq(len(audio), 1 / rate), 0.0
    for centre in 125.0 * 2 ** (np.arange(20) / 3):
        at = (hz >= centre * 2 ** (-1 / 6)) & (hz < centre * 2 ** (1 / 6))
        if whole[at].sum() > 0.01 * whole.sum():
            most = max(most, -10 * np.log10(middle[at].sum() / whole[at].sum() + 1e-12))
    return float(most)


def measure(sound) -> float:
    found = []
    for middle in MIDDLES:
        events = [sound_registry.Event(start, length, float(np.clip(middle + up, sound.low, sound.high)), 0.85, i)
                  for i, (start, length, up) in enumerate(HOOK)]
        found.append(loss(sound.make(events, RATE, sound.values())))
    return max(found)


def write(names: list[str] | None = None) -> dict[str, float]:
    """Measure the ready "notes" sounds (or ``names``) and write the table; a sound that cannot play here keeps its row."""
    every = sound_registry.sounds()
    table = dict(sound_registry.mono_table())
    for name in names or sorted(n for n, s in every.items() if s.kind == "notes" and s.ready()):
        try:
            found = measure(every[name])
        except Exception as wrong:          # a recording that is not fetched, most often: said, and the old row stays
            print(f"{name}: not measured ({type(wrong).__name__})", file=sys.stderr)
            continue
        table[name] = round(found, 1)
    sound_registry.MONO_TABLE.write_text("{\n" + ",\n".join(f' {json.dumps(n)}: {v}' for n, v in sorted(table.items())) + "\n}\n",
                                         encoding="utf-8")
    return table


if __name__ == "__main__":
    if sys.argv[1:2] != ["write"]:
        sys.exit(__doc__)
    write(sys.argv[2:] or None)
