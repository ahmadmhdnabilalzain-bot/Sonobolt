"""The ears of a producer: the engine listens to its own render and critiques it.

``critique(out_dir)`` runs its critics on what ``mix.render`` wrote
(``mix.wav``/``mix.mp3``, ``mix_report.json``, ``deck_envelopes.npz``,
``vocal_tracks.npy``, optional ``deck_tracks.npy`` and the CLI's ``decks/``)
and writes ``critique.json`` + ``critique.md``:

1. ``beats``      -- flams between the decks in overlaps, tempo-ramp steps, beat slips
2. ``phrase``     -- cuts on the one, first word vs bar, chopped words, clicks
3. ``clashes``    -- two basslines, two vocals, key clash, low-mid mud
4. ``loudness``   -- seam/join level steps, song vs set, true peak, limiter, dead air, energy flow
5. ``fxcheck``    -- fills/risers audible but not dominant (incl. phone speaker), no tail spill
6. ``introcheck`` -- vocal bleed in generated intros, loop seam, level into the song
7. ``bridgecheck`` -- generated bridges: planned vs measured BPM per bar, kit vs riff, level across the drop
8. ``transition_judge`` -- each join rated by itself, with reasons; the mix's score is held to its worst join
9. ``learned``    -- optional Audiobox Aesthetics second opinion (``--learned``; CC-BY-4.0)

Each finding: time, severity 0..1, confidence 0..1 (how reliable the
measurement is; score, verdict and revise plan use severity x confidence),
evidence numbers, a producer note and a machine-actionable ``fix``; ``revise.plan(report)`` turns them into engine
parameter changes for the coordinator's render -> critique -> revise loop.

CLI: ``python -m djai.lean.ears OUT_DIR [--work DIR] [--learned]``.
All thresholds are heuristics with their basis stated in each module; none is
validated by listening tests yet.
"""
from .common import Finding, MixContext, Timeline
from .report import critique, markdown, score_of
from .revise import REVISE_MAP, plan

__all__ = ["critique", "markdown", "score_of", "plan", "REVISE_MAP", "Finding", "MixContext", "Timeline"]
