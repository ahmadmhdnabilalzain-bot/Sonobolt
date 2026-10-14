"""Internal normalization grant; decoded coordinates require separate admission."""
from copy import deepcopy
import math
from pathlib import Path

from . import authority as a


def _context_identity(context):
    return (context.started, context.deadline, context.clock, context.guard,
        context.memory_mib, context.available_floor_mib, context._supervisor_guard)


def normalize_render_source(source_reference, output_root, context, *,
                            remaining_operations=1, baseline_reserve_seconds=0):
    from djai.audio import executable
    from djai.jobs import run_worker
    if (type(remaining_operations) is not int or not 1 <= remaining_operations <= 40
            or type(baseline_reserve_seconds) is not int or not 0 <= baseline_reserve_seconds <= 200):
        raise ValueError('Normalizer requires a bounded internal unfinished-operation reservation.')
    source_semantic = a.encoded(source_reference)
    original_source_reference = deepcopy(source_reference)
    inherited = _context_identity(context)
    def prove_context():
        if _context_identity(context) != inherited:
            raise ValueError('Original normalization execution context changed.')
        if a.encoded(source_reference) != source_semantic:
            raise ValueError('Original normalization source reference changed.')
    def guard():
        prove_context()
        inherited[3]()
        prove_context()
    original = a.prove(original_source_reference)
    decoders = {name: a.reference(Path(executable(name)).absolute()) for name in ('ffmpeg', 'ffprobe')}
    guard()
    now = inherited[2]()
    prove_context()
    allowance = (inherited[1] - now - 90 - baseline_reserve_seconds) / remaining_operations
    if not math.isfinite(allowance) or allowance < 1:
        raise TimeoutError('No original normalization grant remains before the render reservation.')
    # All other normalization/analysis obligations and baseline startup time
    # retain their share; this subset never extends the enclosing deadline.
    deadline = now + allowance
    result = run_worker(Path(original['path']), Path(output_root), module='djai.pcm_normalize_worker',
        result_name='normalized-pcm.json', parameters={'cpu_threads': 2,
            'deadline_monotonic': deadline, 'decoder_references': deepcopy(decoders)},
        timeout_seconds=min(600., allowance), memory_mib=inherited[4])
    result_semantic = a.encoded(result)
    guard()
    if a.encoded(result) != result_semantic:
        raise ValueError('Original normalization result changed after its supervisor callback.')
    a.verify([original, *decoders.values()])
    result_reference = a.reference(Path(result['result_path']))
    saved, _ = a.read(result_reference)
    if a.encoded(saved) != a.encoded(result) or result.get('supervision', {}).get('cleanup_complete') is not True:
        raise ValueError('Normalization result differs from its original supervised publication.')
    status_reference = a.reference(Path(result['result_path']).parent / 'job-status.json')
    status, _ = a.read(status_reference)
    if status.get('status') != 'complete' or status.get('cleanup_complete') is not True:
        raise ValueError('Normalization process cleanup is incomplete.')
    canonical = deepcopy(result['canonical'])
    pcm_reference = a.prove(canonical)
    if (result['source_sha256'] != original['sha256'] or canonical['sample_rate_hz'] != 44100
            or canonical['channels'] != 2 or result['configuration']['deadline_monotonic'] != deadline
            or result['configuration']['full_source'] is not True
            or result['coordinate_scope']['musical_phase_qualified'] is not False):
        raise ValueError('Normalization source/clock/uncertainty contract changed.')
    retained = [original, *decoders.values(), result_reference, status_reference, pcm_reference]
    guard()
    if a.encoded(result) != result_semantic or a.encoded(saved) != result_semantic:
        raise ValueError('Original normalization semantics changed after the final supervisor callback.')
    a.verify(retained)
    prove_context()
    return {'canonical_source_reference': deepcopy(canonical), 'normalization_result_reference': result_reference,
        'encoded_source_reference': deepcopy(original_source_reference),
        'coordinate_scope': deepcopy(result['coordinate_scope']), 'retained_dependencies': retained}
