"""Installed full-source rhythm observations; never musical-quality acceptance."""
from copy import deepcopy
import json
import math
from pathlib import Path
import sys

from .automatic_analysis import (BRANCHES, LocalAdapters, ProvenanceChanged,
                                 _queue_file_identity, _queue_publish)


def validate_observation(artifact, source):
    """Keep observation identity and uncertainty separate from the baseline."""
    from .contracts import timestamps
    try:
        rhythm = artifact['rhythm']
        duration = source['duration_seconds']
        checkpoint = artifact['model']['sha256']
        if (artifact['status'] != 'complete' or artifact['source_sha256'] != source['sha256']
                or artifact['source_duration_seconds'] != duration or artifact['duration_seconds'] != duration
                or type(checkpoint) is not str or len(checkpoint) != 64
                or any(c not in '0123456789abcdef' for c in checkpoint)
                or rhythm['checkpoint_sha256'] != checkpoint
                or rhythm['score_kind'] != 'uncalibrated_model'
                or rhythm['status'] not in ('estimated', 'unavailable')
                or artifact['dual_logits_available'] is not False
                or artifact['configuration']['cpu_threads'] != 2
                or artifact['configuration']['max_source_seconds'] != 1200):
            raise ValueError('Invalid learned-rhythm observation identity or uncertainty.')
        timestamps(rhythm['beats_seconds'], duration, 'learned beats')
        timestamps(rhythm['downbeats_seconds'], duration, 'learned downbeats')
        bpm = rhythm['bpm']
        if rhythm['status'] == 'estimated':
            if isinstance(bpm, bool) or not isinstance(bpm, (int, float)) or not math.isfinite(bpm) or bpm <= 0:
                raise ValueError('Invalid learned BPM.')
        elif bpm is not None:
            raise ValueError('Unavailable rhythm cannot assert BPM.')
        json.dumps(artifact, allow_nan=False)
    except (KeyError, TypeError, ValueError) as error:
        raise ProvenanceChanged('Learned-rhythm artifact binding failed: '+str(error)) from error


def work(job):
    # run_worker owns the original grant, process-tree limits, cancellation and
    # terminal publication. Decode/model work never gets a fresh allowance.
    from .engine import analyze
    source, destination = Path(job['source']), Path(job['destination'])
    if job.get('cpu_threads') != 2 or isinstance(job.get('cpu_threads'), bool):
        raise ProvenanceChanged('Learned-rhythm worker requires the original two-thread limit.')
    selected = deepcopy(job['selection'])
    branch = next(item for item in BRANCHES if item.name == 'rhythm_model')
    if LocalAdapters().discover(branch) != selected:
        raise ProvenanceChanged('Learned-rhythm selected installation changed before worker execution.')
    source_original = _queue_file_identity(source)
    if source_original[2] != job['source_sha256']:
        raise ProvenanceChanged('Learned-rhythm original source changed.')
    assets = {}
    for row in selected['local_assets']:
        path = Path(row['path']); proof = _queue_file_identity(path)
        if path in assets or proof[0][4] != row['bytes'] or proof[2] != row['sha256']:
            raise ProvenanceChanged('Learned-rhythm model/runtime closure changed.')
        assets[path] = proof
    if not assets:
        raise ProvenanceChanged('Learned-rhythm model/runtime closure is empty.')

    def prove():
        if _queue_file_identity(source) != source_original:
            raise ProvenanceChanged('Learned-rhythm original source owner or content changed.')
        for path, proof in assets.items():
            if _queue_file_identity(path) != proof:
                raise ProvenanceChanged('Learned-rhythm original model/runtime owner or content changed.')

    prove()
    report = analyze(source, rhythm_method='beat-this', rhythm_threads=2, use_cache=False,
                     sound_tags=False, pitch=False, voice_activity=False)
    prove()
    if report['source']['sha256'] != job['source_sha256']:
        raise ProvenanceChanged('Learned-rhythm full-source analysis changed identity.')
    result = {'status': 'complete', 'capability_status': report['analysis']['rhythm']['status'],
        'source': str(source), 'source_sha256': job['source_sha256'],
        'source_duration_seconds': report['source']['duration_seconds'],
        'duration_seconds': report['source']['duration_seconds'],
        'model': deepcopy(selected['model']), 'rhythm': deepcopy(report['analysis']['rhythm']),
        'configuration': {'cpu_threads': 2, 'max_source_seconds': 1200,
            'analysis_sample_rate_hz': report['processing']['analysis_sample_rate_hz'],
            'frontend': 'existing_full_source_engine_ffmpeg_mono_22050',
            'model_policy': 'installed Beat This! small0 CPU, original minimal postprocessor, no DBN',
            'runtime_version': selected['model']['code_version']},
        'runtime_and_model_assets': deepcopy(selected['local_assets']),
        'implementation_fingerprint': report['processing']['implementation_fingerprint'],
        'dual_logits_available': False, 'musical_quality_verified': False,
        'warnings': deepcopy(report['warnings']),
        'limitations': ['Estimated beat/downbeat observations do not establish meter, correct bars or mixing suitability.',
            'Baseline rhythm, pulse cycles and beat-relative timing remain unchanged in the automatic report.',
            'This existing engine path publishes no original dual logits; a dual-logit pulse veto is unavailable.',
            'Full-source execution is bounded by the original shared allowance; no duration truncation or model download.']}
    validate_observation(result, report['source'])
    if LocalAdapters().discover(branch) != selected:
        raise ProvenanceChanged('Learned-rhythm selected installation changed after worker execution.')
    prove()
    # Original-owned publication plus final original-input proof, without a
    # further registry/resource callback that could mutate those inputs.
    result_path = destination/'rhythm-model.json'
    published = _queue_publish(result_path, result)
    try:
        prove()
        if _queue_file_identity(result_path) != published:
            raise ProvenanceChanged('Learned-rhythm output changed before worker exit.')
    except BaseException as primary:
        try:
            if _queue_file_identity(result_path) == published:
                result_path.unlink()
        except BaseException as secondary:
            primary.add_note('Original rhythm output cleanup failed: '+str(secondary))
        raise
    return result


if __name__ == '__main__':
    request = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(request)
    except Exception as error:
        from .cache import atomic_json
        atomic_json(Path(request['destination'])/'worker-error.json', {'error': type(error).__name__+': '+str(error)})
        raise
