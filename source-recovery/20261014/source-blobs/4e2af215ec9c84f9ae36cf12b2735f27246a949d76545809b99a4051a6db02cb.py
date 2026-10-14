"""Smooth complementary ownership around existing native drum attacks."""
import numpy as np


def suppression_window(frames, start, end, fade_frames):
    if not (0 <= start < end <= frames) or not isinstance(fade_frames, int) or fade_frames <= 0:
        raise ValueError('A bounded interval and positive fade length are required.')
    if end - start < 2 * fade_frames:
        raise ValueError('Suppression interval must contain both complete fades.')
    gain = np.ones(frames)
    gain[start:end] = 0
    p = .5 + .5 * np.cos(np.linspace(0, np.pi, fade_frames))
    gain[start:start + fade_frames] = p
    gain[end - fade_frames:end] = p[::-1]
    return gain
