"""Opt-in, supervised refinement of already saved native SW six-head stems.

The source clock is the caller's canonical WAV, not an inferred full-song clock.
This module has no model imports, benchmark dependencies or inference downloads.
"""
import hashlib
import json
import math
from pathlib import Path
import stat
import time

RESULT_NAME = 'drum-refinement.json'
REQUEST_SCHEMA = 'saved-sw-six-drum-refinement-request-v1'
SW_HEADS = ('bass', 'drums', 'other', 'vocals', 'guitar', 'piano')
GROUPS = ('vocals', 'melodic', 'bass', 'kick', 'nonkick_percussion')
DRUM_HEADS = ('kick', 'snare', 'toms', 'hh', 'cymbals')
MAX_JSON_BYTES = 32*1024**2


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _json_sha(value):
    body = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(body).hexdigest()


def _physical(path):
    s = Path(path).stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink, s.st_mode]


def _regular(path):
    path = Path(path).expanduser().absolute()
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError('An unaliased local regular file is required.')
    s = path.stat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError('A single-owner regular file is required.')
    return path


def _hold(path):
    path = _regular(path)
    stamp = _physical(path)
    digest = _sha(path)
    if _physical(path) != stamp:
        raise ValueError('File changed while freezing its local ownership.')
    return {'path': str(path), 'physical': stamp, 'sha256': digest}


def _reprove(proof):
    path = _regular(proof['path'])
    if (_physical(path) != proof['physical'] or _sha(path) != proof['sha256']
            or _physical(path) != proof['physical']):
        raise ValueError('A consumed or published file changed.')


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key.')
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError('Nonfinite JSON constant: '+value)


def _read_json(path):
    proof = _hold(path)
    if proof['physical'][2] > MAX_JSON_BYTES:
        raise ValueError('Refinement JSON exceeds 32 MiB.')
    body = Path(proof['path']).read_bytes()
    value = json.loads(body, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError('An object-valued refinement report is required.')
    _reprove(proof)
    return value, proof


def _limits(timeout_seconds, memory_mib):
    if (type(timeout_seconds) not in (int, float) or not math.isfinite(timeout_seconds)
            or not 1 <= timeout_seconds <= 600 or type(memory_mib) is not int
            or not 512 <= memory_mib <= 3072):
        raise ValueError('Refinement requires at most 600 seconds and 3072 MiB.')


def _budget(started, seconds):
    now = time.monotonic()
    if type(started) not in (int, float) or not math.isfinite(started) or started > now:
        raise ValueError('An original finite monotonic clock is required.')
    if now-started > seconds:
        raise TimeoutError('Saved-stem refinement exhausted its original allowance.')


def refine_stems(canonical_input, raw_seal, raw_directory, output_root, *,
                 model_root=None, timeout_seconds=600, memory_mib=3072):
    """Launch exactly one local drum-component worker; never install a model.

    The WAV must be the exact canonical input recorded by the supplied SW seal.
    Six heads are located only by role.wav inside raw_directory; prior absolute
    paths and producer-machine physical tuples are never used as local owners.
    """
    started = time.monotonic()
    _limits(timeout_seconds, memory_mib)
    from .drum_refinement_model import default_model_root, installed_drum_refinement_model
    from .jobs import run_worker
    canonical_input = _regular(canonical_input)
    raw_seal = _regular(raw_seal)
    raw_directory = Path(raw_directory).expanduser().absolute()
    if raw_directory.resolve(strict=True) != raw_directory or not raw_directory.is_dir():
        raise ValueError('An unaliased local six-head directory is required.')
    model_root = default_model_root() if model_root is None else Path(model_root).expanduser().absolute()
    if installed_drum_refinement_model(model_root) is None:
        raise ValueError('Refinement model missing; run install-drum-refinement-model explicitly.')
    seal_proof = _hold(raw_seal)
    _budget(started, timeout_seconds)
    return run_worker(canonical_input, Path(output_root), module='djai.drum_refinement_worker',
                      result_name=RESULT_NAME,
                      parameters={'schema': REQUEST_SCHEMA, 'raw_seal': str(raw_seal),
                                  'raw_seal_sha256': seal_proof['sha256'],
                                  'raw_directory': str(raw_directory), 'model_root': str(model_root),
                                  'started_monotonic': started, 'timeout_seconds': timeout_seconds,
                                  'memory_mib': memory_mib},
                      timeout_seconds=timeout_seconds, memory_mib=memory_mib)
