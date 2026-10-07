"""Prepare customer files and duration without selecting musical passages."""
import hashlib
import json
import math
from pathlib import Path

from .cache import file_hash


def prepare_mix_request(paths, *, duration_seconds, instructions=None):
    """Preserve all uploaded tracks and instruction text before expensive work.

    The current render contract supports 2–20 recordings and a target up to
    1,200 seconds. Preparation does not imply a feasible or approved mix plan.
    """
    if (isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float))
            or not math.isfinite(duration_seconds) or not 0 < duration_seconds <= 1200):
        raise ValueError('Mix duration must be finite and positive, up to 1200 seconds.')
    target_frames = round(duration_seconds * 44100)
    if target_frames < 2:
        raise ValueError('The requested mix must span at least two output samples.')
    if not isinstance(paths, (list, tuple)) or not 2 <= len(paths) <= 20:
        raise ValueError('Supply 2–20 local recordings.')
    if any(not isinstance(path, (str, Path)) for path in paths):
        raise ValueError('Each recording must have a local file path.')
    if instructions is not None and (not isinstance(instructions, str) or len(instructions) > 8192):
        raise ValueError('Optional instructions must be text, at most 8192 characters.')
    from . import audio
    tracks = []
    for index, value in enumerate(paths):
        path = Path(value).resolve()
        before = path.stat()
        if not path.is_file() or before.st_size > 2 * 1024**3:
            raise ValueError('Each recording must be a file of at most 2 GiB.')
        digest = file_hash(path)
        header = audio.probe(path)
        after = path.stat()
        if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                or file_hash(path) != digest):
            raise ValueError('Uploaded source changed during request preparation.')
        tracks.append({'track_id': f'track-{index + 1:03d}', 'upload_index': index,
                       'source_path': str(path), 'source_sha256': digest,
                       'source_bytes': after.st_size, 'source_header': header})
    # Recheck earlier files too: a later header read must not leave a stale input.
    if any(file_hash(Path(track['source_path'])) != track['source_sha256'] for track in tracks):
        raise ValueError('Uploaded source changed before request preparation finished.')
    text = instructions if instructions is not None else ''
    request = {
        'request_schema_version': '1.0', 'status': 'prepared_requires_planning',
        'sample_rate_hz': 44100, 'target_frames': target_frames,
        'requested_duration_seconds': float(duration_seconds),
        'render_duration_seconds': target_frames / 44100,
        'all_uploaded_tracks_required': True, 'tracks': tracks,
        'instructions': {'text': text, 'status': 'pending_interpretation' if text.strip() else 'none_requested'},
        'limits': {'maximum_tracks': 20, 'maximum_target_seconds': 1200,
                   'maximum_source_seconds': 1200, 'maximum_instruction_characters': 8192},
    }
    payload = json.dumps(request, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    request['request_sha256'] = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    return request
