"""Word recognition starts its random draws from one fixed seed, set before the model exists (its worker reads it once)."""
import sys
import types

import numpy as np
import soundfile as sf

from djai.lean import lyrics


def test_the_seed_is_set_before_the_model_is_made(monkeypatch, tmp_path):
    path = tmp_path / "v.wav"
    sf.write(path, 0.1 * np.sin(np.arange(16000) / 10.0), 16000)
    calls = []

    class Model:
        def __init__(self, *a, **k):
            calls.append("model")

        def transcribe(self, *a, **k):
            return [], None

    monkeypatch.setitem(sys.modules, "ctranslate2",
                        types.SimpleNamespace(set_random_seed=lambda n: calls.append(("seed", n))))
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Model))
    assert lyrics.transcribe(str(path), language="en")["words"] == []
    assert calls == [("seed", lyrics.DRAW_SEED), "model"]
