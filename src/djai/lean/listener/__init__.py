"""The DJ listener: a second reviewer that scores how each join sounds, and an opt-in repair pass for weak joins.

``listen``: per-join features and an uncalibrated score with reasons in DJ words (``listen.py``).
``repair``: re-render a weak join with the engine's other shapes and splice the best back (``repair.py``,
``splice.py``); off by default. Research and the recommended model path: ``docs/listener/RESEARCH.md``.
Everything runs locally; nothing here sends audio anywhere.
"""
