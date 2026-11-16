"""Stage 1 of our own music generator: a symbolic composer and a built-in renderer. CPU only, no neural weights (DJAI-302).

    from djai.lean.generative.compose import Conditioning, generate
    arrangement, audio = generate(Conditioning(style="house", key="A minor", bars=16, seed=1))
    audio.write("out/house1", arrangement)        # stems/*.wav, mix.wav, arrangement.json, arrangement.mid, meta.json

* ``Conditioning``  tempo, key/mode, chords or a lead sheet, style preset, bars, energy curve, optional target grid.
* ``compose``       Conditioning -> ``Arrangement``: a MIDI-like event list (drums, bass, chords, arp, lead, fx) on the
                    16th-note grid; ``.to_leadsheet()``, ``.to_midi()``, ``.to_dict()``.
* ``render``        Arrangement -> ``Rendered``: stems and mix, loudness-matched and limited, aligned to a target grid.
* ``generate``      both in one call.

See ``docs/generative/COMPOSE.md`` for the interface, the presets and what has and has not been checked.
"""
from __future__ import annotations

from pathlib import Path

from ... import SAMPLE_RATE
from .composer import MODES, Conditioning, compose, parse_key
from .events import Arrangement, Note
from .presets import PRESETS, preset_for
from .kit import Kit, KitError
from .render import DEFAULT_CEILING_DBFS, DEFAULT_LUFS, Rendered, render

STYLES = tuple(PRESETS)


def generate(cond: Conditioning, rate: int = SAMPLE_RATE, *, target_lufs: float = DEFAULT_LUFS,
             ceiling_dbfs: float = DEFAULT_CEILING_DBFS, out_dir: str | Path | None = None, kit: Kit | None = None
             ) -> tuple[Arrangement, Rendered]:
    """Compose and render. With ``out_dir`` the files are written there too."""
    arr = compose(cond)
    audio = render(arr, rate, target_grid=cond.target_grid, target_lufs=target_lufs, ceiling_dbfs=ceiling_dbfs, kit=kit)
    if out_dir is not None:
        audio.write(out_dir, arr)
    return arr, audio


__all__ = ["Arrangement", "Conditioning", "Kit", "KitError", "Note", "PRESETS", "Rendered", "STYLES", "MODES", "compose", "generate", "parse_key",
           "preset_for", "render"]
