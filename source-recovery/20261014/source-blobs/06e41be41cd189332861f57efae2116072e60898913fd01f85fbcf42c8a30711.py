"""Bounded full-source render PCM; decoder coordinates are not musical phase.

Only an internal jobs.run_worker grant may launch this worker. Its deadline is
the enclosing mix deadline, and the parent supervisor owns process cleanup.
"""
from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
import sys
import time

from .automatic_analysis import ProvenanceChanged, _queue_file_identity, _queue_publish

RATE = 44100
MAX_FRAMES = 1200 * RATE


def work(job):
    import numpy as np
    import soundfile as sf
    from .audio import executable, probe, _hidden
    source = Path(job['source'])
    destination = Path(job['destination'])
    deadline = job['deadline_monotonic']
    if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
            or not math.isfinite(deadline) or not time.monotonic() < deadline <= time.monotonic() + 600
            or type(job.get('cpu_threads')) is not int or job['cpu_threads'] != 2):
        raise ProvenanceChanged('Normalizer requires the original finite two-thread mix grant.')
    if not destination.is_absolute() or destination.resolve() != destination or not destination.is_dir():
        raise ProvenanceChanged('Normalizer destination must be an owned direct worker directory.')
    original = _queue_file_identity(source)
    if original[2] != job['source_sha256']:
        raise ProvenanceChanged('Normalizer source differs from the original encoded recording.')
    programs = {}
    for name in ('ffmpeg', 'ffprobe'):
        path = Path(executable(name)).absolute()
        proof = _queue_file_identity(path)
        declared = job['decoder_references'][name]
        if (str(path) != declared['path'] or proof[0][4] != declared['bytes']
                or proof[2] != declared['sha256']):
            raise ProvenanceChanged('Normalizer selected decoder differs from its caller-held original.')
        programs[path] = proof

    def prove():
        if _queue_file_identity(source) != original:
            raise ProvenanceChanged('Normalizer original encoded source owner or content changed.')
        for path, proof in programs.items():
            if _queue_file_identity(path) != proof:
                raise ProvenanceChanged('Normalizer original decoder owner or content changed.')
        if time.monotonic() >= deadline:
            raise TimeoutError('Original mix deadline expired during PCM normalization.')

    prove()
    # Probe is bounded by the enclosing worker; its container duration remains
    # descriptive. Decode is full-file, with no -t, padding or trimming repair.
    header = probe(source)
    prove()
    target = destination / 'render-source.wav'
    command = [job['decoder_references']['ffmpeg']['path'], '-nostdin', '-v', 'error', '-xerror', '-n',
        '-threads', '2', '-filter_threads', '2', '-protocol_whitelist', 'file,pipe',
        '-i', str(source), '-map', '0:a:0', '-vn', '-ac', '2', '-ar', str(RATE),
        '-threads', '2', '-c:a', 'pcm_f32le', str(target)]
    # The parent supervises this process and any remembered descendants. The
    # subprocess timeout is a subset of the inherited deadline, never a reset.
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError('Original grant expired before decoder launch.')
    with (destination / 'decoder-stderr.txt').open('xb') as diagnostic:
        completed = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=diagnostic, timeout=min(180., remaining), check=False, **_hidden())
    if completed.returncode != 0:
        raise ValueError('Full-source PCM decoder failed; original diagnostic retained.')
    output = _queue_file_identity(target)
    information = sf.info(target)
    if (information.samplerate != RATE or information.channels != 2 or information.subtype != 'FLOAT'
            or not 1 <= information.frames <= MAX_FRAMES):
        raise ValueError('Full decoded PCM is outside the original 1200-second stereo contract.')
    with sf.SoundFile(target) as reader:
        for block in reader.blocks(blocksize=16384, dtype='float64', always_2d=True):
            if not np.isfinite(block).all() or np.max(np.abs(block), initial=0) > 1e6:
                raise ValueError('Decoded PCM contains nonfinite or excessive amplitudes.')
            if time.monotonic() >= deadline:
                raise TimeoutError('Original deadline expired while checking full decoded PCM.')
    if _queue_file_identity(target) != output:
        raise ProvenanceChanged('Normalizer decoded PCM owner or content changed during validation.')
    prove()
    result = {'status': 'complete', 'source_sha256': job['source_sha256'],
        'source': str(source), 'source_header': header,
        'canonical': {'path': str(target), 'bytes': output[0][4], 'sha256': output[2],
            'frames': information.frames, 'sample_rate_hz': RATE, 'channels': 2},
        'decoder_references': deepcopy(job['decoder_references']), 'command': command,
        'decode_returncode': completed.returncode,
        'configuration': {'cpu_threads': 2, 'deadline_monotonic': deadline,
            'full_source': True, 'duration_truncation': False, 'padding_or_trim': False},
        'coordinate_scope': {'origin': 'first sample emitted by selected full-source FFmpeg decode',
            'render_frame_seconds': [1, RATE], 'native_frame_mapping': 'not_measured',
            'analysis_frontend_alignment': 'requires separate verification',
            'musical_phase_qualified': False},
        'limitations': ['Resampling/downmix is explicit; preservation of individual channel content is not asserted.',
            'Container duration is descriptive; actual output frame count is measured.',
            'This decoder result alone cannot grant beat/bar/word/phrase or instrumental-intro admission.']}
    result_path = destination / 'normalized-pcm.json'
    published = _queue_publish(result_path, result)
    prove()
    if _queue_file_identity(target) != output or _queue_file_identity(result_path) != published:
        raise ProvenanceChanged('Normalizer output changed before worker exit.')
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        from .cache import atomic_json
        atomic_json(Path(job['destination']) / 'worker-error.json', {'error': type(error).__name__ + ': ' + str(error)})
        raise
