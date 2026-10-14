"""Required intro with exact original arrangement as the default body."""
import numpy as np


def append_original(prefix, original):
    for audio in (prefix, original):
        if audio.ndim != 2 or audio.shape[1] != 2 or not len(audio) or audio.dtype != np.float32 or not np.isfinite(audio).all():
            raise ValueError('Finite nonempty float32 stereo PCM required.')
    return np.concatenate((prefix, original), axis=0)
