"""Offline, meter-agnostic downbeat projection experiment; no model/default change.

The peak extractor reproduces the installed Beat This! 1.1.0 minimal policy,
including its running-centroid adjacent-peak deduplication. The candidate only
limits how far a raw downbeat peak may be moved to an existing estimated beat.
"""
import hashlib
import json
import math

import numpy as np


MAX_FRAMES = 60001
FPS = 50
POLICY_ID = 'beat-this-minimal-snap-at-most-70ms-v1'


def _head(values, name):
    if not isinstance(values, (list, tuple, np.ndarray)):
        raise ValueError(f'{name} must be a finite numeric vector.')
    if isinstance(values, np.ndarray) and values.ndim != 1:
        raise ValueError(f'{name} must be a one-dimensional vector.')
    if len(values) > MAX_FRAMES:
        raise ValueError(f'{name} exceeds the 1200-second frame cap.')
    array = np.asarray(values)
    if array.ndim != 1 or array.dtype.kind not in 'iuf' or array.dtype.kind == 'b':
        raise ValueError(f'{name} must be a finite real numeric vector.')
    array = np.asarray(array, dtype=np.float64)
    if not np.isfinite(array).all() or np.any(np.abs(array) > 1e6):
        raise ValueError(f'{name} exceeds the supported finite logit range.')
    return array


def _peaks(head):
    if not len(head):
        return np.asarray([], dtype=np.float64)
    padded = np.pad(head, (3, 3), constant_values=-np.inf)
    maxima = np.maximum.reduce([padded[offset:offset + len(head)] for offset in range(7)])
    indices = np.flatnonzero((head == maxima) & (head > 0))
    # Match installed deduplicate_peaks literally: compare to the running mean,
    # not the previous index. Three adjacent equal peaks need not become one.
    result = []
    current, count = None, 0
    for raw in indices:
        value = int(raw)
        if current is not None and value - current <= 1:
            count += 1
            current += (value - current) / count
        else:
            if current is not None:
                result.append(current)
            current, count = value, 1
    if current is not None:
        result.append(current)
    return np.asarray(result, dtype=np.float64)


def postprocess_downbeats(beat_logits, downbeat_logits, *, max_snap_seconds=.07):
    """Replay minimal peaks and a bounded-distance candidate from saved logits.

    Frame zero is time zero; fps is fixed at 50. At most 60,001 finite frames
    (0..1200 seconds) are accepted per head. Empty heads are valid unavailable
    evidence. Threshold range 0..1 second is an engineering bound, not a learned
    confidence. The frozen evaluation uses only 0.07; other values are explicit
    exploratory configurations. Source binding belongs to the calling artifact.
    """
    if isinstance(max_snap_seconds, (bool, np.bool_)) or not isinstance(max_snap_seconds, (int, float)):
        raise ValueError('Maximum snap must be a finite real number.')
    if not math.isfinite(max_snap_seconds) or not 0 <= max_snap_seconds <= 1:
        raise ValueError('Maximum snap must be within 0..1 second.')
    beat = _head(beat_logits, 'Beat logits')
    downbeat = _head(downbeat_logits, 'Downbeat logits')
    if len(beat) != len(downbeat):
        raise ValueError('Beat and downbeat heads must share a frame timeline.')
    beat_frames, downbeat_frames = _peaks(beat), _peaks(downbeat)
    beat_times, downbeat_times = beat_frames / FPS, downbeat_frames / FPS
    observations, support, legacy_times = [], {}, []
    for raw_index, frame in enumerate(downbeat_frames):
        time_value = float(frame / FPS)
        row = {'raw_peak_index': raw_index, 'raw_frame_position': float(frame),
               'raw_seconds': time_value, 'target_beat_index': None,
               'target_seconds': None, 'snap_offset_seconds': None,
               'equidistant_tie': False, 'status': 'unmatched_no_estimated_beats'}
        if len(beat_times):
            right = int(np.searchsorted(beat_frames, frame))
            nearest = [index for index in (right - 1, right) if 0 <= index < len(beat_frames)]
            # Preserve upstream's floating-point seconds comparison exactly.
            # Mathematically equidistant frame positions can round differently.
            target = min(nearest, key=lambda index: (abs(float(beat_times[index]) - time_value), index))
            delta_frames = float(beat_frames[target] - frame)
            target_time = float(beat_times[target])
            tie = bool(len(nearest) == 2 and abs(beat_frames[nearest[0]] - frame) == abs(beat_frames[nearest[1]] - frame))
            eligible = abs(delta_frames) <= max_snap_seconds * FPS + 1e-12
            row.update(target_beat_index=target, target_seconds=target_time,
                       snap_offset_seconds=delta_frames / FPS, equidistant_tie=tie,
                       status='accepted' if eligible else 'unmatched_distance_exceeded')
            legacy_times.append(target_time)
            if eligible:
                support.setdefault(target, []).append(raw_index)
        else:
            # Upstream preserves raw downbeats if its beat head has no peaks.
            # They are retained only in the named baseline branch, not silently
            # represented as corroborated/beat-aligned candidate downbeats.
            legacy_times.append(time_value)
        observations.append(row)
    groups = [{'beat_index': index, 'seconds': float(beat_times[index]),
               'supporting_raw_peak_indices': support[index]}
              for index in sorted(support)]
    configuration = {'fps': FPS, 'max_frames': MAX_FRAMES, 'max_snap_seconds': float(max_snap_seconds),
        'peak_window_frames': 7, 'threshold': 'logit > 0',
        'adjacent_peak_rule': 'running centroid, width=1 frame, matching installed 1.1.0',
        'tie_rule': 'upstream float-seconds nearest; earliest on equal computed distance',
        'duplicate_rule': 'one emitted target, retain all accepted supporting peaks',
        'meter_constraint': None, 'physical_beat_unit': 'unknown', 'score_kind': 'uncalibrated_logits'}
    digest = hashlib.sha256()
    digest.update(json.dumps(configuration, sort_keys=True).encode())
    digest.update(beat.astype('<f8').tobytes())
    digest.update(downbeat.astype('<f8').tobytes())
    matched = sum(row['status'] == 'accepted' for row in observations)
    return {'method': POLICY_ID if max_snap_seconds == .07 else 'bounded-downbeat-snap-exploratory',
        'status': 'estimated' if groups else 'unavailable', 'configuration': configuration,
        'inputs_and_configuration_sha256': digest.hexdigest(),
        'frame_count': len(beat), 'frame_time_extent_seconds': (len(beat) - 1) / FPS if len(beat) else None,
        'beats_seconds': beat_times.tolist(), 'downbeats_seconds': [row['seconds'] for row in groups],
        'baseline_downbeats_seconds': np.unique(legacy_times).tolist(),
        'raw_beat_frames': beat_frames.tolist(), 'raw_downbeat_frames': downbeat_frames.tolist(),
        'observations': observations, 'accepted_targets': groups,
        'summary': {'raw_downbeat_peaks': len(observations), 'accepted_raw_peaks': matched,
            'emitted_downbeats': len(groups), 'merged_accepted_peaks': matched - len(groups),
            'unmatched_distance': sum(row['status'] == 'unmatched_distance_exceeded' for row in observations),
            'unmatched_no_beats': sum(row['status'] == 'unmatched_no_estimated_beats' for row in observations)},
        'limits': ['A missing candidate is unknown alignment, not proof of an absent musical downbeat.',
            'Wrong beat-head tempo/phase and nearby false downbeat peaks remain possible.',
            'No metrical cycle count, time signature, genre or probability is inferred.',
            'Distances constrain movement, not error relative to independently annotated music.']}
