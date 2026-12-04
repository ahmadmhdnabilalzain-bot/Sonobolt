"""Genre measurement, tag prior, calibration and embedding head (Build N, 3 Dec 2026).

Implemented and unit-tested on synthetic data; not measured on real songs. Nothing here trains on
or stores real audio, embeddings or weights (DJAI-037): a trained head is a file the owner's run writes
to the private release and ``head.load_head`` reads from a path given in config.
"""
RULE_ONLY_FAMILIES = ("arabic", "amapiano", "reggaeton", "afrobeats")
"""Families with no open labelled audio at useful size (docs/research/deep/genre-classifiers.md, section 5):
the head is never trained on them, they stay rule-based and their certainty word is capped at "Probably"."""
