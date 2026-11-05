"""Our own stem separator: drums, bass, other, vocals. Melody is bass + other.

What is ours and what isn't, exactly:

* Ours: all code in this package, written here from what published papers teach (docs/STEM-SEPARATION-STUDY.md),
  and every weight it ever loads, because training can only start from random numbers (``train.py`` has no way
  to load an outside checkpoint, and ``infer.py`` refuses weights without our provenance record).
* Not ours, used as tools: Python, PyTorch, NumPy, SciPy, soundfile, soxr. FFmpeg decodes customer files.
  A test fails if this package imports anything else.
* Not ours, the one outside input: the training audio, licence-checked per file by ``data.py``.

Status: the pipeline is proven on synthetic audio only. No trained weights exist yet, and no quality is claimed.
See docs/OWN-STEMS-PLAN.md.
"""
STEMS = ("drums", "bass", "other", "vocals")
SAMPLE_RATE = 44100


class OwnStemsError(RuntimeError):
    """Weights missing or refused, or a song that can't be separated."""
