"""One fixed full-recording resource/timeline probe; no accuracy or gate changes."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import time
import uuid

from djai.audio import ROOT, executable
from djai.cache import atomic_json, file_hash, fingerprint
from djai.veracity_model import installed_veracity_model, MODEL_ROOT
from evaluate_veracity_vocals import evidence, verify_evidence, number, read, remember

OUT = ROOT / 'benchmarks/veracity-streaming-probe'
PROTOCOL = OUT / 'protocol.json'
PREPARED = ROOT / 'benchmarks/jam-alt-pilot/prepared.json'
PREPARED_HASH = '20c226ed421bf420de40725b6f82868f10bf7def4aca0e08ea11ca10ea1b521d'
PARENT_PROTOCOL = ROOT / 'benchmarks/veracity-vocals/protocol.json'
PARENT_PROTOCOL_HASH = '0a27d14d429c670d92401559193c6c14d8657e9fd426192629455f0a1d4a2b9e'
PARENT_RESULTS = ROOT / 'benchmarks/veracity-vocals/evaluation-004ace9ea7d741d88376a959f9679f96/results.json'
PARENT_RESULTS_HASH = '3d6577ca1c7568e48843f645360d7c730da1db64322b226bddda68eab7258d98'
SOURCE_HASH = '00d6db93c57a9553b72698858dea55ee69cc3e4d23142095ad7ec8fe2aa8f2d3'
CONFIGURATION = {
    'output_chunk_frames': 16, 'sample_rate_hz': 22050, 'hop_samples': 315,
    'context_frames': 115, 'spectrogram_border_frames': 57,
    'smoothing': '56-frame upper median; replicate 28 left/27 right; rank 29',
    'diagnostic_threshold': .51, 'comparison': 'strictly_greater', 'silence_shortcut': False,
}


def identity():
    model = installed_veracity_model()
    if model is None:
        raise ValueError('Verified existing Veracity assets required.')
    scripts = (Path(__file__).resolve(), Path(__file__).resolve().with_name('evaluate_veracity_vocals.py'))
    return {
        'model': model, 'model_manifest_sha256': file_hash(MODEL_ROOT / 'acquisition-manifest.json'),
        'code': {str(p.resolve()): file_hash(p) for p in (*scripts, *sorted((ROOT / 'src/djai').glob('*.py')))},
        'python': {'version': sys.version, 'path': str(Path(sys.executable).resolve()),
                   'sha256': file_hash(Path(sys.executable))},
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions() if d.metadata['Name']},
        'decoders': {n: {'path': executable(n), 'sha256': file_hash(Path(executable(n)))} for n in ('ffmpeg', 'ffprobe')},
        'expected_worker_fingerprint': fingerprint({'voice_activity': CONFIGURATION, 'model': model}),
    }


def source_inputs():
    import soundfile as sf
    hashes = {}
    remember(hashes, PREPARED, PREPARED_HASH)
    remember(hashes, PARENT_PROTOCOL, PARENT_PROTOCOL_HASH)
    remember(hashes, PARENT_RESULTS, PARENT_RESULTS_HASH)
    prepared, parent, result = read(PREPARED), read(PARENT_PROTOCOL), read(PARENT_RESULTS)
    if prepared.get('status') != 'prepared_verified_no_model_inference' or result.get('status') != 'complete' or result.get('final_freeze_verified') is not True or result.get('protocol_sha256') != PARENT_PROTOCOL_HASH:
        raise ValueError('Parent preparation/comparison incomplete.')
    for path, digest in parent['parent_hashes'].items():
        remember(hashes, path, digest)
    for path, digest in parent['identity']['code'].items():
        snapshot = PARENT_PROTOCOL.parent / 'frozen-code' / Path(path).resolve().relative_to(ROOT.resolve())
        remember(hashes, snapshot, digest)
    remember(hashes, PARENT_PROTOCOL.parent / 'frozen-code/manifest.json')
    for row in result['cases']:
        remember(hashes, row['result_path'], row['result_sha256'])
        remember(hashes, row['canonical_path'], row['canonical_sha256'])
        for entry in row['job_evidence']:
            remember(hashes, entry['path'], entry['sha256'])
    song = next(s for s in prepared['items'] if s['language'] == 'en')
    if song['id'] != 'Rxbyn_-_Bad_Side':
        raise ValueError('Unexpected first English prepared recording.')
    item = song['canonical']
    path = Path(item['canonical_path']).resolve()
    remember(hashes, path, SOURCE_HASH)
    if item['canonical_sha256'] != SOURCE_HASH:
        raise ValueError('Prepared source identity mismatch.')
    remember(hashes, song['original']['local_path'], song['original']['sha256'])
    header = sf.info(path)
    if (header.frames != 3464884 or header.samplerate != 16000 or header.channels != 1
            or header.subtype != 'FLOAT' or header.duration != song['audio_duration_seconds']):
        raise ValueError('Unexpected full canonical source header.')
    return {'id': song['id'], 'path': str(path), 'sha256': SOURCE_HASH,
            'duration_seconds': header.duration, 'frames': header.frames,
            'sample_rate_hz': header.samplerate, 'channels': header.channels, 'subtype': header.subtype,
            'artist': song['artist'], 'title': song['title'], 'source_page': song['source_page'],
            'license': song['license'], 'original': song['original']}, hashes


def freeze():
    if PROTOCOL.exists():
        raise FileExistsError('Preserve the existing resource protocol.')
    source, hashes = source_inputs()
    protocol = {'status': 'frozen_before_full_recording_inference', 'source': source,
                'identity': identity(), 'parent_hashes': hashes, 'configuration': CONFIGURATION,
                'resources': {'timeout_seconds': 600, 'memory_mib': 3072, 'available_memory_floor_mib': 256},
                'scope': 'One existing216.55525-second full16k canonical. Resource and complete-timeline validation only; no accuracy, interval truth, new selection, default gate or threshold change.'}
    OUT.mkdir(parents=True, exist_ok=True)
    snapshot = OUT / 'frozen-code'
    snapshot.mkdir(exist_ok=False)
    for original, digest in protocol['identity']['code'].items():
        path = Path(original)
        target = snapshot / path.resolve().relative_to(ROOT.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(path.read_bytes())
        if file_hash(target) != digest:
            raise ValueError('Source changed during archive.')
    parents = OUT / 'frozen-parents'
    parents.mkdir(exist_ok=False)
    for path in (PREPARED, PARENT_PROTOCOL, PARENT_RESULTS):
        target = parents / path.resolve().relative_to((ROOT / 'benchmarks').resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(path.read_bytes())
        if file_hash(target) != hashes[str(path.resolve())]:
            raise ValueError('Parent changed during archive.')
    if identity() != protocol['identity'] or any(file_hash(Path(p)) != h for p, h in hashes.items()):
        raise ValueError('Freeze inputs changed.')
    with PROTOCOL.open('x', encoding='utf-8') as stream:
        json.dump(protocol, stream, ensure_ascii=False, indent=2, allow_nan=False)
    atomic_json(snapshot / 'manifest.json', {'protocol_sha256': file_hash(PROTOCOL), 'files': protocol['identity']['code']})
    print(PROTOCOL, file_hash(PROTOCOL), flush=True)


def check(protocol):
    if read(PROTOCOL) != protocol or identity() != protocol['identity']:
        raise ValueError('Frozen code/model/runtime/protocol changed.')
    for path, digest in protocol['parent_hashes'].items():
        if file_hash(Path(path)) != digest:
            raise ValueError('Frozen source/reference/parent artifact changed: ' + path)
    for path, digest in protocol['identity']['code'].items():
        snapshot = OUT / 'frozen-code' / Path(path).resolve().relative_to(ROOT.resolve())
        if file_hash(snapshot) != digest:
            raise ValueError('Archived code changed.')
    for path in (PREPARED, PARENT_PROTOCOL, PARENT_RESULTS):
        snapshot = OUT / 'frozen-parents' / path.resolve().relative_to((ROOT / 'benchmarks').resolve())
        if file_hash(snapshot) != protocol['parent_hashes'][str(path.resolve())]:
            raise ValueError('Archived parent changed.')


def validate_timeline(value, protocol):
    source = protocol['source']
    if value.get('status') != 'complete' or value.get('evidence_kind') != 'dedicated_voice_activity' or value.get('source_sha256') != source['sha256']:
        raise ValueError('Complete voice timeline source/kind/status mismatch.')
    if value.get('model') != protocol['identity']['model'] or value.get('configuration') != CONFIGURATION or value.get('implementation_fingerprint') != protocol['identity']['expected_worker_fingerprint']:
        raise ValueError('Voice model/policy/implementation mismatch.')
    if not number(value.get('source_duration_seconds')) or abs(value['source_duration_seconds'] - source['duration_seconds']) > .001:
        raise ValueError('Full source duration mismatch.')
    canonical = value['canonical']
    frames = canonical['frames']
    if (isinstance(frames, bool) or not isinstance(frames, int) or not 513 <= frames <= 26460000
            or canonical['sample_rate_hz'] != 22050 or canonical['channels'] != 1
            or not number(canonical['duration_seconds']) or canonical['duration_seconds'] != frames / 22050
            or abs(frames / 22050 - source['duration_seconds']) > .02):
        raise ValueError('Full canonical timeline mismatch.')
    count = 1 + frames // 315
    if isinstance(value['frame_count'], bool) or not isinstance(value['frame_count'], int) or value['frame_count'] != count:
        raise ValueError('Incomplete frame count.')
    logits, raw, smooth, centers = [value[k] for k in ('raw_logits', 'raw_scores', 'author_smoothed_scores', 'frame_centers_seconds')]
    if any(not isinstance(a, list) or len(a) != count or any(not number(x) for x in a) for a in (logits, raw, smooth, centers)) or any(not 0 <= x <= 1 for a in (raw, smooth) for x in a):
        raise ValueError('Nonfinite or incomplete full timeline.')
    for i, logit in enumerate(logits):
        sigmoid = 1 / (1 + math.exp(-logit)) if logit >= 0 else math.exp(logit) / (1 + math.exp(logit))
        if centers[i] != i / 70 or not math.isclose(raw[i], sigmoid, rel_tol=2e-6, abs_tol=2e-7):
            raise ValueError('Incorrect source clock or sigmoid.')
        if smooth[i] != sorted(raw[min(count - 1, max(0, i + j))] for j in range(-28, 28))[28]:
            raise ValueError('Incorrect global author smoothing.')
    passing = sum(x > .51 for x in smooth)
    if (not number(value['raw_max']) or not number(value['smoothed_max'])
            or value['raw_max'] != max(raw) or value['smoothed_max'] != max(smooth)
            or isinstance(value['author_threshold_pass_frames'], bool)
            or not isinstance(value['author_threshold_pass_frames'], int)
            or value['author_threshold_pass_frames'] != passing):
        raise ValueError('Summary disagrees with full score arrays.')
    return {'frame_count': count, 'canonical_frames': frames,
            'source_duration_seconds': source['duration_seconds'],
            'first_frame_center_seconds': centers[0], 'last_frame_center_seconds': centers[-1],
            'terminal_centers_at_or_after_source_end': sum(x >= source['duration_seconds'] for x in centers),
            'raw_max': max(raw), 'smoothed_max': max(smooth),
            'passing_frame_count': passing, 'passing_frame_fraction': passing / count,
            'timeline_arithmetic_verified': True, 'frame_accuracy': None, 'voice_duration_accuracy': None,
            'interpretation': 'Uncalibrated diagnostic scores; unweighted passing-frame fraction is not vocal duration or accuracy.'}


def run(protocol, runner=None):
    if runner is None:
        from djai.jobs import run_worker
        runner = run_worker
    check(protocol)
    folder = OUT / ('evaluation-' + uuid.uuid4().hex)
    folder.mkdir()
    result = {'id': protocol['source']['id'], 'status': 'running', 'attempted': True,
              'source': protocol['source'], 'protocol_sha256': file_hash(PROTOCOL),
              'final_freeze_verified': False, 'score_status': 'unavailable'}
    atomic_json(folder / 'results.json', result)
    started = time.monotonic()
    try:
        try:
            value = runner(Path(protocol['source']['path']), folder, module='djai.veracity_activity_worker',
                           result_name='voice-activity.json', parameters={}, timeout_seconds=600, memory_mib=3072)
            path = Path(value['result_path']).resolve()
            if path.parent.parent != folder.resolve() or path.name != 'voice-activity.json':
                raise ValueError('Worker result outside expected job folder.')
            result.update(worker_status='complete', result_path=str(path), result_sha256=file_hash(path), resources=value.get('resources'))
            value = read(path)
            canonical = Path(value['canonical']['path']).resolve()
            if canonical != path.parent / 'canonical.wav' or file_hash(canonical) != value['canonical']['sha256']:
                raise ValueError('Canonical identity/path mismatch.')
            result.update(canonical_path=str(canonical), canonical_sha256=value['canonical']['sha256'])
            result['timeline'] = validate_timeline(value, protocol)
            result.update(status='complete', score_status='complete')
        except BaseException as error:
            result.update(status='failed' if isinstance(error, Exception) else 'cancelled',
                          error={'type': type(error).__name__, 'message': str(error)})
            if not isinstance(error, Exception):
                raise
        finally:
            result['call_elapsed_seconds'] = time.monotonic() - started
            result['job_evidence'] = evidence(folder)
            result['recorded_job_resources'] = [e['record']['resources'] for e in result['job_evidence']
                                               if isinstance(e.get('record'), dict) and 'resources' in e['record']]
            atomic_json(folder / 'results.json', result)
        check(protocol)
        result['evidence_integrity'] = verify_evidence([result])
        if result['evidence_integrity']['status'] != 'verified':
            result['score_status'] = 'integrity_unavailable'
            if result['evidence_integrity']['status'] == 'mismatch':
                raise ValueError('Saved full-recording evidence changed.')
            result['status'] = 'complete_with_integrity_gaps' if result['status'] == 'complete' else result['status']
        else:
            result['final_freeze_verified'] = True
    except BaseException as error:
        result['status'] = 'verification_failed' if isinstance(error, Exception) else 'cancelled'
        result['verification_error'] = {'type': type(error).__name__, 'message': str(error)}
        result['final_freeze_verified'] = False
        result['score_status'] = 'integrity_unavailable'
        atomic_json(folder / 'results.json', result)
        raise
    atomic_json(folder / 'results.json', result)
    print(folder / 'results.json', flush=True)
    return folder / 'results.json'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--freeze', action='store_true')
    group.add_argument('--check', action='store_true')
    group.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        freeze()
    else:
        protocol = read(PROTOCOL)
        run(protocol) if args.run else check(protocol)
