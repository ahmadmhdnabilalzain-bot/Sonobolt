"""One preparation timeline: opening pickup under bar8, source cue on bar9."""
import numpy as np


def join_on_cue(base, cue, original, source_entry, final_bar_start):
    for audio in (base, cue, original):
        if audio.ndim != 2 or audio.shape[1] != 2 or not len(audio) or not np.isfinite(audio).all():
            raise ValueError('Finite stereo PCM required.')
    if base.shape != cue.shape or not 0 <= final_bar_start < len(base) or not 0 < source_entry < len(original):
        raise ValueError('Supported cue inside the original and final-bar interval required.')
    end = len(base)
    overlap = min(source_entry, end - final_bar_start)
    source_start = source_entry - overlap
    output_start = end - overlap
    out = np.zeros((end + len(original) - source_entry, 2), dtype='float32')
    outgoing = base.astype('float64').copy()
    progress = np.linspace(0, 1, end - final_bar_start)
    outgoing[final_bar_start:] *= (.5 + .5 * np.cos(np.pi * progress))[:, None]
    out[:end] = (outgoing + cue).astype('float32')
    pre = original[source_start:source_entry].astype('float64').copy()
    # Fade only the tiny source pickup head. No fade, EQ or warp at/after cue.
    edge = min(128, max(1, overlap // 20))
    pre[:edge] *= (.5 - .5 * np.cos(np.linspace(0, np.pi, edge)))[:, None]
    out[output_start:end] += pre.astype('float32')
    out[end:] = original[source_entry:]
    return out, {'cue_source_frame': source_entry, 'cue_output_frame': end,
                 'source_preroll_start_frame': source_start, 'original_start_output_frame': output_start,
                 'preroll_frames': overlap, 'final_bar_start_frame': final_bar_start,
                 'body_sample_identity': True, 'post_cue_gain': 1.0}
