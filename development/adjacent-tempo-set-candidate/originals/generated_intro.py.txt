"""Actual private aligned PCM assembly; learned separation remains unqualified."""
from contextlib import ExitStack
from copy import deepcopy
import os
from pathlib import Path

from .intro_contract import (_buffer, _file_hash, _integer, _proof,
                             _read, _verify, _window, POLICY_ID)


def prepare_generated_intro(window, *, separation_reference, destination):
    import numpy as np
    import soundfile as sf
    original = _buffer([window, separation_reference])
    proofs = _window(window)
    code = Path(__file__).resolve()
    proofs.append(_proof({'path': str(code), 'bytes': code.stat().st_size, 'sha256': _file_hash(code)}))
    manifest, proof = _read(separation_reference); proofs.append(proof)
    source = window['source_reference']
    if (source['sample_rate_hz'] != 44100 or source['channels'] != 2
            or not isinstance(manifest, dict) or manifest.get('status') != 'complete'
            or manifest.get('source') != source['path']
            or manifest.get('source_sha256') != source['sha256']
            or manifest.get('canonical_frames') != source['frames']):
        raise ValueError('Original source and separation frame chain disagree.')
    # An actual installed model needs its genuine producer/runtime admission.
    # This first learned-boundary substitution is only an owned test composition.
    if manifest.get('producer') != {'kind': 'owned_aligned_test_stems', 'policy_id': POLICY_ID}:
        raise ValueError('Installed separation producer is not qualified by this test policy.')
    canonical_path = Path(manifest.get('canonical_path', ''))
    if not canonical_path.is_absolute():
        raise ValueError('Missing original canonical path.')
    canonical = _proof({'path': str(canonical_path), 'bytes': canonical_path.stat().st_size,
                        'sha256': manifest.get('canonical_sha256')})
    proofs.append(canonical)
    header = sf.info(canonical['path'])
    expected_header = (source['frames'], 44100, 2)
    if (header.frames, header.samplerate, header.channels) != expected_header or header.subtype != 'FLOAT':
        raise ValueError('Original canonical header differs from native frame chain.')
    if abs(manifest.get('duration_seconds', -1)-source['frames']/44100) > 1e-6:
        raise ValueError('Separation duration contradicts its original frame count.')
    rows = manifest.get('stems')
    if (not isinstance(rows, list) or len(rows) != 4 or any(not isinstance(row, dict) for row in rows)
            or {row.get('name') for row in rows} != {'drums', 'bass', 'other', 'vocals'}):
        raise ValueError('Exactly four original broad stems are required.')
    selected = []
    paths = set()
    for row in rows:
        if (row.get('frames') != source['frames'] or row.get('sample_rate_hz') != 44100
                or row.get('channels') != 2 or row.get('time_origin_seconds') != 0
                or isinstance(row.get('time_origin_seconds'), bool)
                or row.get('normalization_applied') is not False):
            raise ValueError('Original stem alignment, origin or normalization differs.')
        proof = _proof(row); proofs.append(proof)
        if proof['path'] in paths:
            raise ValueError('Stem names cannot share one physical source path.')
        paths.add(proof['path'])
        info = sf.info(proof['path'])
        if (info.frames, info.samplerate, info.channels) != expected_header or info.subtype != 'FLOAT':
            raise ValueError('Original stem header differs from declared alignment.')
        # Verify complete included AND excluded files, not only the copied span.
        with sf.SoundFile(proof['path']) as reader:
            for samples in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                if samples.shape[1] != 2 or not np.isfinite(samples).all() or np.max(np.abs(samples), initial=0) > 1e6:
                    raise ValueError('Original stem contains invalid finite PCM.')
        if row['name'] != 'vocals':
            selected.append(deepcopy(row))
    selected.sort(key=lambda row: ['drums', 'bass', 'other'].index(row['name']))
    _verify(proofs)
    first = _integer(window['source_start_frame'], 'window start', 0, source['frames'])
    last = _integer(window['source_end_frame'], 'window end', 1, source['frames'])
    if first >= last:
        raise ValueError('Selected copied intro is empty.')
    destination = Path(destination)
    if not destination.is_absolute() or destination.resolve() != destination or destination.exists():
        raise ValueError('Intro publication needs a new original owned path.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    for parent in destination.parents:
        if parent.is_symlink() or parent.resolve() != parent or not parent.is_dir():
            raise ValueError('Intro output ancestor is indirect.')
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    owned = os.fstat(descriptor)
    try:
        with os.fdopen(descriptor, 'wb') as handle, ExitStack() as stack:
            readers = [stack.enter_context(sf.SoundFile(row['path'])) for row in selected]
            for reader in readers:
                reader.seek(first)
            with sf.SoundFile(handle, mode='w', samplerate=44100, channels=2,
                              format='WAV', subtype='FLOAT') as writer:
                remaining = last-first
                while remaining:
                    count = min(16384, remaining)
                    summed = np.zeros((count, 2), dtype=np.float64)
                    for reader in readers:
                        samples = reader.read(count, dtype='float64', always_2d=True)
                        if samples.shape != summed.shape or not np.isfinite(samples).all():
                            raise ValueError('Original stem read changed during assembly.')
                        summed += samples
                    if not np.isfinite(summed).all() or np.max(np.abs(summed), initial=0) > 1e6:
                        raise ValueError('Summed instrumental PCM exceeds finite implementation bounds.')
                    writer.write(summed.astype(np.float32))
                    remaining -= count
        output_ref = {'path': str(destination), 'bytes': destination.stat().st_size,
                      'sha256': _file_hash(destination)}
        output_proof = _proof(output_ref)
        if tuple(output_proof['physical'][:2]) != (owned.st_dev, owned.st_ino):
            raise ValueError('Generated intro output ownership changed.')
        info = sf.info(destination)
        if (info.frames, info.samplerate, info.channels, info.subtype) != (last-first, 44100, 2, 'FLOAT'):
            raise ValueError('Generated intro publication contradicts its exact frame timeline.')
        result = {'schema': 'generated-instrumental-intro-v1', 'status': 'complete_test_control',
            **output_ref, 'frames': last-first, 'sample_rate_hz': 44100, 'channels': 2,
            'window': deepcopy(window), 'separation_reference': deepcopy(separation_reference),
            'retained_dependencies': deepcopy(proofs), 'included_stems': ['drums', 'bass', 'other'],
            'excluded_stems': ['vocals'], 'normalization_applied': False,
            'component_references': [{**row, 'source_start_frame': first, 'source_end_frame': last}
                                     for row in selected],
            'method': 'Original aligned drums+bass+other summed once in float64 and published FLOAT.',
            'vocal_quality_status': 'known_fixture_component_excluded',
            'limitations': ['Owned composition controls only; no learned isolation, leakage or phrase accuracy is established.']}
        if _buffer([window, separation_reference]) != original:
            raise ValueError('Original window or separation reference changed during assembly.')
        _buffer(result)
        _verify([*proofs, output_proof])
        return result
    except BaseException:
        # Remove only the file inode this call created; never a later replacement.
        if destination.exists():
            current = destination.lstat()
            if (current.st_dev, current.st_ino) == (owned.st_dev, owned.st_ino):
                destination.unlink()
        raise
