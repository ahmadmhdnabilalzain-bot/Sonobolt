"""Weighted overlap/add with bounded working memory and exact sample coverage."""
import numpy as np


def separate_chunks(reader, predict, *, frames: int, channels: int, window: int, hop: int, sources: int):
    if not 0 < hop <= window or frames <= 0:
        raise ValueError('Invalid chunk schedule.')
    accumulator = np.zeros((sources, channels, window), dtype=np.float32)
    total_weight = np.zeros(window, dtype=np.float32)
    weight = np.maximum(np.hanning(window), .001).astype(np.float32)
    for start in range(0, frames, hop):
        size = min(window, frames-start)
        audio = reader(start, size)
        if audio.shape != (channels, size) or not np.all(np.isfinite(audio)):
            raise ValueError('Invalid canonical audio chunk.')
        # Fixed padded windows give the network context at the recording end.
        padded = np.pad(audio, ((0, 0), (0, window-size)))
        result = np.asarray(predict(padded), dtype=np.float32)
        if result.shape != accumulator.shape or not np.all(np.isfinite(result)):
            raise ValueError('Separation returned invalid dimensions or nonfinite samples.')
        accumulator[:, :, :size] += result[:, :, :size]*weight[:size]
        total_weight[:size] += weight[:size]
        emit = min(hop, frames-start)
        yield start, accumulator[:, :, :emit] / total_weight[:emit]
        accumulator[:, :, :-hop] = accumulator[:, :, hop:]
        accumulator[:, :, -hop:] = 0
        total_weight[:-hop] = total_weight[hop:]
        total_weight[-hop:] = 0
