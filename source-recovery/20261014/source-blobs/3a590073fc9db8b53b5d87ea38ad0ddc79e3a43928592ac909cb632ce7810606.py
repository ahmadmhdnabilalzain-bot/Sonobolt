"""Internal normalization grant; decoded coordinates require separate admission."""
from copy import deepcopy
import math
from pathlib import Path

from . import authority as a


def normalize_render_source(source_reference, output_root, context):
    from djai.audio import executable
    from djai.jobs import run_worker
    original = a.prove(source_reference)
    decoders = {name: a.reference(Path(executable(name)).absolute()) for name in ('ffmpeg', 'ffprobe')}
    context.guard()
    allowance = context.deadline - context.clock() - 90
    if not math.isfinite(allowance) or allowance < 1:
        raise TimeoutError('No original normalization grant remains before the render reservation.')
    # The worker deadline ends at the same reserved boundary. Launch preflight
    # and decoder/validation all spend this one caller-owned allowance.
    deadline = context.deadline - 90
    result = run_worker(Path(original['path']), Path(output_root), module='djai.pcm_normalize_worker',
        result_name='normalized-pcm.json', parameters={'cpu_threads': 2,
            'deadline_monotonic': deadline, 'decoder_references': deepcopy(decoders)},
        timeout_seconds=min(600., allowance), memory_mib=context.memory_mib)
    context.guard()
    a.verify([original, *decoders.values()])
    result_reference = a.reference(Path(result['result_path']))
    saved, _ = a.read(result_reference)
    if a.encoded(saved) != a.encoded(result) or result.get('supervision', {}).get('cleanup_complete') is not True:
        raise ValueError('Normalization result differs from its original supervised publication.')
    status_reference = a.reference(Path(result['result_path']).parent / 'job-status.json')
    status, _ = a.read(status_reference)
    if status.get('status') != 'complete' or status.get('cleanup_complete') is not True:
        raise ValueError('Normalization process cleanup is incomplete.')
    canonical = result['canonical']
    pcm_reference = a.prove(canonical)
    if (result['source_sha256'] != original['sha256'] or canonical['sample_rate_hz'] != 44100
            or canonical['channels'] != 2 or result['configuration']['deadline_monotonic'] != deadline
            or result['configuration']['full_source'] is not True
            or result['coordinate_scope']['musical_phase_qualified'] is not False):
        raise ValueError('Normalization source/clock/uncertainty contract changed.')
    retained = [original, *decoders.values(), result_reference, status_reference, pcm_reference]
    context.guard()
    a.verify(retained)
    return {'canonical_source_reference': deepcopy(canonical), 'normalization_result_reference': result_reference,
        'encoded_source_reference': deepcopy(source_reference),
        'coordinate_scope': deepcopy(result['coordinate_scope']), 'retained_dependencies': retained}
