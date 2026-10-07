"""Frozen 22-source development diagnostic; matched PANN comparison on14 only."""
from __future__ import annotations

import argparse
from copy import deepcopy
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import time
import uuid

from djai.audio import ROOT, executable
from djai.cache import atomic_json, file_hash, fingerprint

OUT = ROOT / 'benchmarks/veracity-vocals'
PROTOCOL = OUT / 'protocol.json'
PANN_PROTOCOL = ROOT / 'benchmarks/accompanied-vocal-gates/protocol.json'
PANN_PROTOCOL_HASH = '1e4925b9f0cd4d98ceb3b47c931ac92490b50522f5c28b6cfc882ef275d49a7f'
PANN_RESULTS = ROOT / 'benchmarks/accompanied-vocal-gates/evaluation-e03ed4e656034c41b1f0025507bf9a5d/results.json'
PANN_RESULTS_HASH = '30f855b0ce827d906644b445928608022af5c5d4d228878d0eb587679559822b'
RESOURCE_PROTOCOL = ROOT / 'benchmarks/veracity-resource-probe/protocol.json'
RESOURCE_RESULTS = ROOT / 'benchmarks/veracity-resource-probe/evaluation-580f47f6a1d641d6b1f9648eea5dcfe4/results.json'
VOCALSET = ROOT / 'benchmarks/vocalset-pilot/manifest.json'
FLEURS = ROOT / 'benchmarks/fleurs-pilot/manifest.json'
ARCHIVED_PARENTS = (PANN_PROTOCOL, PANN_RESULTS, RESOURCE_PROTOCOL, RESOURCE_RESULTS, VOCALSET, FLEURS)
CONDITIONS = ('cnn6-2s', 'cnn6-10s', 'cnn14-2s', 'cnn14-10s')
CONFIGURATION = {
    'output_chunk_frames': 16, 'sample_rate_hz': 22050, 'hop_samples': 315,
    'spectrogram_border_frames': 57, 'threshold': .51, 'comparison': 'strictly_greater',
    'smoothing': '56-frame upper median; replicate 28 left/27 right; rank 29',
}


def read(path):
    path = Path(path)
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError('Excessive JSON artifact: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def remember(hashes, path, expected=None):
    path = Path(path).resolve()
    digest = file_hash(path)
    if expected is not None and digest != expected:
        raise ValueError('Artifact identity changed: ' + str(path))
    if str(path) in hashes and hashes[str(path)] != digest:
        raise ValueError('Conflicting artifact identities.')
    hashes[str(path)] = digest
    return digest


def identity():
    from djai.tag_model import installed_tag_model, MODEL_ROOT as CNN6_ROOT
    from djai.tag_model_cnn14 import installed_tag_model_cnn14, MODEL_ROOT as CNN14_ROOT
    from djai.veracity_model import installed_veracity_model, MODEL_ROOT as VERACITY_ROOT
    models = {'veracity': installed_veracity_model(), 'cnn6': installed_tag_model(),
              'cnn14': installed_tag_model_cnn14()}
    if any(model is None for model in models.values()):
        raise ValueError('All comparison models must already be acquired.')
    return {
        'models': models,
        'model_manifest_hashes': {str(p): file_hash(p) for p in
                                 (CNN6_ROOT / 'manifest.json', CNN14_ROOT / 'manifest.json',
                                  VERACITY_ROOT / 'acquisition-manifest.json')},
        'code': {str(p.resolve()): file_hash(p) for p in
                 (Path(__file__), *sorted((ROOT / 'src/djai').glob('*.py')))},
        'python': {'version': sys.version, 'path': str(Path(sys.executable).resolve()),
                   'sha256': file_hash(Path(sys.executable))},
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()
                     if d.metadata['Name']},
        'decoders': {name: {'path': executable(name), 'sha256': file_hash(Path(executable(name)))}
                     for name in ('ffmpeg', 'ffprobe')},
        'expected_worker_fingerprint': fingerprint({'experiment': 'veracity-resource-v1',
                                                    'model': models['veracity']}),
    }


def parent_inputs():
    """Validate saved PANN observations independently; never rerun its models."""
    hashes = {}
    remember(hashes, PANN_PROTOCOL, PANN_PROTOCOL_HASH)
    remember(hashes, PANN_RESULTS, PANN_RESULTS_HASH)
    parent, results = read(PANN_PROTOCOL), read(PANN_RESULTS)
    if results.get('final_freeze_verified') is not True or results.get('protocol_sha256') != PANN_PROTOCOL_HASH:
        raise ValueError('PANN parent freeze is not verified.')
    cases = parent['cases']
    if len(cases) != 14 or len({c['id'] for c in cases}) != 14:
        raise ValueError('Expected exactly 14 distinct parent cases.')
    if sum(c['class'] == 'vocal_positive' for c in cases) != 8 or sum(c['class'] == 'negative_control' for c in cases) != 6:
        raise ValueError('Expected eight positives and six controls.')
    if {(r['id'], r['condition']) for r in results['cases']} != {(c['id'], k) for c in cases for k in CONDITIONS} or len(results['cases']) != 56:
        raise ValueError('Expected complete 56-row parent inventory.')
    for path, digest in parent['hashes'].items():
        remember(hashes, path, digest)
    for original, digest in parent['identities']['code'].items():
        snapshot = PANN_PROTOCOL.parent / 'frozen-code' / Path(original).resolve().relative_to(ROOT.resolve())
        remember(hashes, snapshot, digest)
    remember(hashes, PANN_PROTOCOL.parent / 'frozen-code/manifest.json')
    resource = read(RESOURCE_RESULTS)
    if resource.get('status') != 'complete' or resource.get('final_freeze_verified') is not True:
        raise ValueError('Preceding resource probe is incomplete.')
    remember(hashes, RESOURCE_PROTOCOL, resource['protocol_sha256'])
    remember(hashes, RESOURCE_RESULTS)
    for original, digest in read(RESOURCE_PROTOCOL)['identity']['code'].items():
        snapshot = RESOURCE_PROTOCOL.parent / 'frozen-code' / Path(original).resolve().relative_to(ROOT.resolve())
        remember(hashes, snapshot, digest)
    remember(hashes, RESOURCE_PROTOCOL.parent / 'frozen-code/manifest.json')
    remember(hashes, resource['result_path'], resource['result_sha256'])
    for entry in resource['evidence']:
        remember(hashes, entry['path'], entry['sha256'])
    baseline = {}
    for case in cases:
        if not number(case['duration_seconds']) or not .025 <= case['duration_seconds'] <= 30:
            raise ValueError('Invalid parent source duration.')
        remember(hashes, case['source'], case['sha256'])
        observations = {}
        for condition in CONDITIONS:
            row = next(r for r in results['cases'] if r['id'] == case['id'] and r['condition'] == condition)
            for entry in row.get('job_evidence', []):
                remember(hashes, entry['path'], entry['sha256'])
            observation = {'status': row['status'], 'resources': row.get('resources'),
                           'result_path': row.get('result_path'), 'result_sha256': row.get('result_sha256')}
            if row['status'] == 'complete':
                remember(hashes, row['result_path'], row['result_sha256'])
                value = read(row['result_path'])
                model_name, context = condition.split('-')
                window = int(context[:-1])
                analysis = value['analysis']
                if value['source_sha256'] != case['sha256'] or value['status'] != 'complete' or analysis['model'] != parent['identities']['models'][model_name] or analysis['window_seconds'] != window:
                    raise ValueError('PANN source/model/context mismatch.')
                if not number(value['duration_seconds']) or abs(value['duration_seconds'] - case['duration_seconds']) > .001:
                    raise ValueError('PANN duration mismatch.')
                intervals = analysis['intervals']
                if not isinstance(intervals, list) or not 1 <= len(intervals) <= 15:
                    raise ValueError('PANN interval count.')
                previous, scores = 0., []
                for interval in intervals:
                    a, b, score = (interval[k] for k in ('start_seconds', 'end_seconds', 'vocal_score'))
                    if not all(number(n) for n in (a, b, score)) or abs(a - previous) > .001 or not a < b <= case['duration_seconds'] + .001 or b - a > window + .001 or not 0 <= score <= 1:
                        raise ValueError('PANN intervals invalid.')
                    scores.append(score)
                    previous = b
                if abs(previous - case['duration_seconds']) > .001:
                    raise ValueError('PANN coverage incomplete.')
                maximum = max(scores)
                decision = maximum >= .2
                if maximum != row['metrics']['max_vocal_score'] or decision != row['metrics']['thresholds']['0.2']['any_window_pass']:
                    raise ValueError('Saved PANN metrics disagree with worker evidence.')
                observation.update(max_vocal_score=maximum, any_pass=decision, threshold=.2,
                                   comparison='greater_or_equal', interval_count=len(scores))
            observations[condition] = observation
        baseline[case['id']] = observations
    return deepcopy(cases), baseline, hashes, parent['identities']['models']


def additional_inputs(cases, hashes):
    """Use every source in the two existing manifests, in recorded order."""
    import soundfile as sf
    for case in cases:
        case['stratum'] = ('mixed_song' if case['class'] == 'vocal_positive' else
                           'silence_control' if case['id'].startswith('silence-') else 'guitar_control')
        case['pann_comparison_eligible'] = True
    remember(hashes, VOCALSET)
    remember(hashes, FLEURS)
    vocalset, fleurs = read(VOCALSET), read(FLEURS)
    if vocalset.get('status') != 'complete' or len(vocalset['items']) != 6 or len({x['singer'] for x in vocalset['items']}) != 6 or len(fleurs['items']) != 2:
        raise ValueError('Expected six existing distinct VocalSet singers and two FLEURS files.')
    for name, expected in [('selection.json', vocalset['selection_sha256']),
                           ('publisher-audio-record.json', vocalset['publisher_record_sha256']),
                           ('LICENSE.txt', None), ('acquisition-decision.json', None)]:
        remember(hashes, VOCALSET.parent / name, expected)
    for item in [*vocalset['acquisition']['retained_ranges'], vocalset['acquisition']['tail']]:
        remember(hashes, item['path'], item['sha256'])
    acquisition_script = ROOT / 'scripts/fetch_vocalset_pilot.py'
    acquisition_script_hash = remember(hashes, acquisition_script)
    remember(hashes, FLEURS.parent / 'arabic-metadata.json')
    for item in vocalset['items']:
        path = Path(item['audio_path']).resolve()
        remember(hashes, path, item['audio_sha256'])
        info = sf.info(path)
        if path.stat().st_size != item['bytes'] or info.frames != item['frames'] or info.samplerate != item['sample_rate'] or info.channels != item['channels'] or info.duration != item['duration_seconds']:
            raise ValueError('VocalSet manifest/header mismatch.')
        cases.append({'id': 'vocalset-' + item['id'], 'class': 'vocal_positive',
                      'stratum': 'solo_vocal', 'group': item['singer'],
                      'pann_comparison_eligible': False, 'source': str(path),
                      'sha256': item['audio_sha256'], 'duration_seconds': info.duration,
                      'source_header': {'frames': info.frames, 'sample_rate_hz': info.samplerate, 'channels': info.channels},
                      'reference_basis': vocalset['limits']['reference_task'], 'publisher_item': deepcopy(item),
                      'acquisition_script_provenance': {
                          'path': str(acquisition_script), 'manifest_declared_sha256': vocalset['script_sha256'],
                          'current_sha256': acquisition_script_hash,
                          'historical_code_verified': acquisition_script_hash == vocalset['script_sha256']},
                      'license': vocalset['license'], 'attribution': vocalset['attribution'],
                      'training_overlap': 'Unknown for this Veracity checkpoint; no held-out claim.'})
    for item in fleurs['items']:
        path = (FLEURS.parent / item['audio']).resolve()
        if path.parent != FLEURS.parent.resolve() or item['language'] != 'ar':
            raise ValueError('Unexpected Arabic source identity.')
        remember(hashes, path, item['sha256'])
        info = sf.info(path)
        cases.append({'id': item['id'], 'class': 'human_speech_positive',
                      'stratum': 'arabic_speech', 'group': item['recording_family'],
                      'pann_comparison_eligible': False, 'source': str(path), 'sha256': item['sha256'],
                      'duration_seconds': info.duration,
                      'source_header': {'frames': info.frames, 'sample_rate_hz': info.samplerate, 'channels': info.channels},
                      'reference_basis': 'Dataset speech recording/transcript establishes human speech, not singing or exact voice intervals.',
                      'publisher_item': deepcopy(item), 'attribution': fleurs['attribution'],
                      'training_overlap': 'Unknown for this Veracity checkpoint; no held-out claim.'})
    if len(cases) != 22 or len({c['id'] for c in cases}) != 22 or any(not number(c['duration_seconds']) or not .025 <= c['duration_seconds'] <= 30 for c in cases):
        raise ValueError('Expected22 distinct bounded existing sources.')
    return cases


def freeze():
    if PROTOCOL.exists():
        raise FileExistsError('Preserve the existing frozen protocol.')
    cases, baseline, hashes, parent_models = parent_inputs()
    cases = additional_inputs(cases, hashes)
    current = identity()
    if any(current['models'][name] != model for name, model in parent_models.items()):
        raise ValueError('PANN comparison model identities changed.')
    protocol = {
        'status': 'frozen_before_comparison_predictions', 'cases': cases, 'baseline': baseline,
        'parent_hashes': hashes, 'identity': current,
        'configuration': CONFIGURATION,
        'resources': {'timeout_seconds': 600, 'memory_mib': 3072,
                      'available_memory_floor_mib': 256, 'serial': True},
        'policy': 'Veracity any author-smoothed frame strictly >0.51; PANN any interval vocal_score >=0.2. Different operating policies, not calibrated same-scale probabilities.',
        'fraction_definition': 'Unweighted count of emitted smoothed frame scores >0.51 divided by all emitted frame scores, including any terminal center and synthetic-context frames; not voice duration or frame accuracy.',
        'limitations': [
            'Development sources: eight reference-assisted lines from four songs, six reused guitar/silence controls, six existing VocalSet singers and two existing Arabic speech recordings.',
            'PANN comparison includes the exact14 parent sources only; added solo-vocal and Arabic speech strata remain separate.',
            'The known 1.51s resource-probe source is rerun and is not an independent unseen case.',
            'PANN silence<-70dBFS bypasses inference and zeroes its scores; Veracity has no such outer gate.',
            'PANN two/ten-second windows use audio zero padding; Veracity uses115 spectrum-frame context and57 spectrum-frame borders.',
            'Prepared16kHz song crops retain their bandwidth limit after FFmpeg22050Hz resampling.',
            'Arabic speech expectations concern human voice detection, not singing-specific or all-language accuracy. No pooled cross-stratum accuracy.',
            'VocalSet manifest historical acquisition-script hash differs from current script; both identities retained. Source, publisher, selection and retained ZIP range hashes are verified; historical acquisition-code replay is not established.',
            'No frame truth, calibration, language accuracy, lyric transcription or default promotion; training overlap unknown.',
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    snapshot = OUT / 'frozen-code'
    snapshot.mkdir(exist_ok=False)
    for original, digest in current['code'].items():
        source = Path(original)
        target = snapshot / source.resolve().relative_to(ROOT.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(source.read_bytes())
        if file_hash(target) != digest:
            raise ValueError('Source changed during snapshot.')
    archive = OUT / 'frozen-parents'
    archive.mkdir(exist_ok=False)
    for source in ARCHIVED_PARENTS:
        target = archive / source.resolve().relative_to((ROOT / 'benchmarks').resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(source.read_bytes())
        if file_hash(target) != hashes[str(source.resolve())]:
            raise ValueError('Parent changed during archive.')
    if identity() != current:
        raise ValueError('Runtime changed during freeze.')
    for original, digest in hashes.items():
        if file_hash(Path(original)) != digest:
            raise ValueError('Parent/source changed during freeze.')
    with PROTOCOL.open('x', encoding='utf-8') as stream:
        json.dump(protocol, stream, ensure_ascii=False, indent=2, allow_nan=False)
    atomic_json(snapshot / 'manifest.json', {'protocol_sha256': file_hash(PROTOCOL), 'files': current['code']})
    print(PROTOCOL, file_hash(PROTOCOL), flush=True)


def check(protocol):
    if read(PROTOCOL) != protocol or identity() != protocol['identity']:
        raise ValueError('Frozen protocol/source inventory/model/runtime changed.')
    for original, digest in protocol['identity']['code'].items():
        snapshot = OUT / 'frozen-code' / Path(original).resolve().relative_to(ROOT.resolve())
        if file_hash(snapshot) != digest:
            raise ValueError('Frozen source snapshot changed.')
    for original, digest in protocol['parent_hashes'].items():
        if file_hash(Path(original)) != digest:
            raise ValueError('Frozen parent/source evidence changed: ' + original)
    for source in ARCHIVED_PARENTS:
        archived = OUT / 'frozen-parents' / source.resolve().relative_to((ROOT / 'benchmarks').resolve())
        if file_hash(archived) != protocol['parent_hashes'][str(source.resolve())]:
            raise ValueError('Archived parent changed.')


def metrics(value, case, protocol):
    """Validate complete sampled evidence; output descriptive clip decisions only."""
    if value.get('status') != 'complete' or value.get('source_sha256') != case['sha256']:
        raise ValueError('Veracity result source/status mismatch.')
    if value.get('model') != protocol['identity']['models']['veracity'] or value.get('configuration') != protocol['configuration'] or value.get('implementation_fingerprint') != protocol['identity']['expected_worker_fingerprint']:
        raise ValueError('Veracity model/configuration/implementation mismatch.')
    if not number(value.get('source_duration_seconds')) or abs(value['source_duration_seconds'] - case['duration_seconds']) > .001:
        raise ValueError('Veracity source duration mismatch.')
    canonical = value['canonical']
    frames = canonical['frames']
    if isinstance(frames, bool) or not isinstance(frames, int) or not 513 <= frames <= 661500 or canonical['sample_rate_hz'] != 22050 or canonical['channels'] != 1:
        raise ValueError('Invalid Veracity canonical format.')
    if not number(canonical['duration_seconds']) or canonical['duration_seconds'] != frames / 22050 or abs(frames / 22050 - case['duration_seconds']) > .02:
        raise ValueError('Veracity canonical duration mismatch.')
    count = frames // 315 + 1
    arrays = [value[k] for k in ('raw_logits', 'raw_scores', 'author_smoothed_scores', 'frame_centers_seconds', 'zero_spectrum_context_frames')]
    if any(not isinstance(a, list) or len(a) != count for a in arrays):
        raise ValueError('Incomplete Veracity frame arrays.')
    logits, raw, smoothed, centers, context = arrays
    if any(not number(x) for a in arrays for x in a) or any(not 0 <= x <= 1 for a in (raw, smoothed) for x in a):
        raise ValueError('Invalid Veracity sampled values.')
    for i, logit in enumerate(logits):
        sigmoid = 1 / (1 + math.exp(-logit)) if logit >= 0 else math.exp(logit) / (1 + math.exp(logit))
        if not math.isclose(raw[i], sigmoid, rel_tol=2e-6, abs_tol=2e-7):
            raise ValueError('Logits and scores disagree.')
        if centers[i] != i / 70 or isinstance(context[i], bool) or not isinstance(context[i], int) or context[i] != 115 - (min(count, i + 58) - max(0, i - 57)):
            raise ValueError('Veracity center/context accounting mismatch.')
        expected = sorted(raw[min(count - 1, max(0, i + j))] for j in range(-28, 28))[28]
        if smoothed[i] != expected:
            raise ValueError('Author smoothing mismatch.')
    passing = sum(x > .51 for x in smoothed)
    if not all(number(value[k]) for k in ('raw_max', 'smoothed_max')) or value['raw_max'] != max(raw) or value['smoothed_max'] != max(smoothed) or isinstance(value['author_threshold_pass_frames'], bool) or not isinstance(value['author_threshold_pass_frames'], int) or value['author_threshold_pass_frames'] != passing:
        raise ValueError('Veracity summary disagrees with frames.')
    if value['state_tensor_count'] != 54 or value['state_scalar_count'] != 1853833:
        raise ValueError('Unexpected loaded state inventory.')
    return {'raw_max': max(raw), 'smoothed_max': max(smoothed), 'any_pass': passing > 0,
            'threshold': .51, 'comparison': 'strictly_greater', 'frame_count': count,
            'passing_frame_count': passing, 'passing_frame_fraction': passing / count,
            'frames_with_padded_context': sum(x > 0 for x in context),
            'frames_without_padded_context': sum(x == 0 for x in context),
            'terminal_centers_at_or_after_source_end': sum(x >= case['duration_seconds'] for x in centers),
            'canonical_sha256': canonical['sha256'], 'canonical_frames': frames,
            'timing_accuracy': None, 'frame_accuracy': None,
            'score_kind': 'uncalibrated_model'}


def evidence(folder):
    rows = []
    try:
        paths = sorted(Path(folder).glob('job-*/*'))
    except Exception as error:
        return [{'path': str(folder), 'enumeration_error': type(error).__name__ + ': ' + str(error)}]
    for path in paths:
        row = {'path': str(path)}
        try:
            if not path.is_file():
                continue
            row.update(bytes=path.stat().st_size, sha256=file_hash(path))
            if path.name in ('job-status.json', 'worker-error.json', 'job.json'):
                try:
                    row['record'] = read(path)
                except Exception as error:
                    row['read_error'] = type(error).__name__ + ': ' + str(error)
        except Exception as error:
            row['hash_error'] = type(error).__name__ + ': ' + str(error)
        rows.append(row)
    return rows


def verify_evidence(rows):
    issues, verified = [], 0
    for row in rows:
        entries = row.get('job_evidence', [])
        if row.get('attempted') and not entries:
            issues.append({'id': row['id'], 'status': 'unavailable', 'reason': 'No job artifacts captured.'})
        # Named output identities are checked even if directory enumeration failed.
        targets = list(entries)
        for prefix in ('result', 'canonical'):
            if row.get(prefix + '_path') and row.get(prefix + '_sha256'):
                targets.append({'path': row[prefix + '_path'], 'sha256': row[prefix + '_sha256']})
        for entry in targets:
            if any(k in entry for k in ('enumeration_error', 'hash_error', 'read_error')):
                issues.append({'id': row['id'], 'path': entry['path'], 'status': 'unavailable',
                               'reason': 'Evidence capture incomplete.', 'details': entry})
            if 'sha256' not in entry:
                continue
            try:
                actual = file_hash(Path(entry['path']))
                if actual != entry['sha256']:
                    issues.append({'id': row['id'], 'path': entry['path'], 'status': 'mismatch'})
                else:
                    verified += 1
            except Exception as error:
                issues.append({'id': row['id'], 'path': entry['path'], 'status': 'unavailable',
                               'reason': type(error).__name__ + ': ' + str(error)})
    status = 'mismatch' if any(i['status'] == 'mismatch' for i in issues) else 'unavailable' if issues else 'verified'
    return {'status': status, 'verified_hash_comparisons': verified, 'issues': issues}


def summarize(rows, protocol):
    result = {'strata': {}, 'matched_parent': {}}
    for stratum in ('mixed_song', 'solo_vocal', 'arabic_speech', 'guitar_control', 'silence_control'):
        ids = [c['id'] for c in protocol['cases'] if c['stratum'] == stratum]
        scored = [r for r in rows if r['id'] in ids and r['status'] == 'complete' and r['score_status'] == 'complete']
        scored_ids = [r['id'] for r in scored]
        result['strata'][stratum] = {
            'expected_ids': ids, 'expected_count': len(ids), 'scored_ids': scored_ids,
            'scored_count': len(scored), 'unscored_ids': [i for i in ids if i not in scored_ids],
            'passing_ids': [r['id'] for r in scored if r['metrics']['any_pass']],
            'passing_count': sum(r['metrics']['any_pass'] for r in scored),
            'nonpassing_ids': [r['id'] for r in scored if not r['metrics']['any_pass']],
        }
    for cls in ('vocal_positive', 'negative_control'):
        ids = [c['id'] for c in protocol['cases'] if c['class'] == cls and c['pann_comparison_eligible']]
        successful = {r['id']: r for r in rows if r['id'] in ids and r['status'] == 'complete' and r['score_status'] == 'complete'}
        all_common = [i for i in ids if i in successful and all(protocol['baseline'][i][k]['status'] == 'complete' for k in CONDITIONS)]
        comparisons = {}
        for condition in CONDITIONS:
            parent_ids = [i for i in ids if protocol['baseline'][i][condition]['status'] == 'complete']
            matched = [i for i in parent_ids if i in successful]
            comparisons[condition] = {
                'parent_scored_ids': parent_ids, 'parent_missing_ids': [i for i in ids if i not in parent_ids],
                'matched_ids': matched, 'matched_count': len(matched),
                'veracity_passes_on_matched': sum(successful[i]['metrics']['any_pass'] for i in matched),
                'pann_passes_on_matched': sum(protocol['baseline'][i][condition]['any_pass'] for i in matched),
                'veracity_only_pass_ids': [i for i in matched if successful[i]['metrics']['any_pass'] and not protocol['baseline'][i][condition]['any_pass']],
                'pann_only_pass_ids': [i for i in matched if protocol['baseline'][i][condition]['any_pass'] and not successful[i]['metrics']['any_pass']],
            }
        result['matched_parent'][cls] = {
            'expected_ids': ids, 'expected_count': len(ids), 'veracity_scored_ids': list(successful),
            'veracity_unscored_ids': [i for i in ids if i not in successful],
            'veracity_passes': sum(r['metrics']['any_pass'] for r in successful.values()),
            'veracity_scored_count': len(successful), 'all_five_policy_common_ids': all_common,
            'all_five_common_passes': {'veracity': sum(successful[i]['metrics']['any_pass'] for i in all_common),
                                     **{k: sum(protocol['baseline'][i][k]['any_pass'] for i in all_common) for k in CONDITIONS}},
            'pairwise': comparisons,
        }
    result['interpretation'] = 'Strata remain separate. Mixed/solo positive passes describe voice-positive clip coverage; Arabic speech passes concern human voice, not singing accuracy. Negative passes are false passes on these controls. Missing/failed/unverifiable jobs are excluded and listed, never negatives. No calibrated probabilities, pooled language accuracy, frame accuracy or population estimate.'
    return result


def run(protocol, runner=None):
    if runner is None:
        from djai.jobs import run_worker
        runner = run_worker
    check(protocol)
    destination = OUT / ('evaluation-' + uuid.uuid4().hex)
    destination.mkdir()
    output = {'status': 'running', 'protocol_sha256': file_hash(PROTOCOL),
              'final_freeze_verified': False, 'cases': [
                  {'id': c['id'], 'class': c['class'], 'stratum': c['stratum'], 'group': c.get('group'),
                   'reference_vocable_case': c.get('reference_vocable_case', False),
                   'source_sha256': c['sha256'], 'duration_seconds': c['duration_seconds'],
                   'status': 'not_attempted', 'attempted': False, 'score_status': 'unavailable',
                   'baseline': protocol['baseline'].get(c['id']),
                   'pann_comparison_eligible': c['pann_comparison_eligible']} for c in protocol['cases']]}
    atomic_json(destination / 'results.json', output)
    try:
        for case, row in zip(protocol['cases'], output['cases']):
            check(protocol)
            folder = destination / case['id']
            folder.mkdir()
            row.update(status='running', attempted=True, folder=str(folder))
            atomic_json(destination / 'results.json', output)
            print('Starting', case['id'], 'Veracity fixed author policy', flush=True)
            started = time.monotonic()
            try:
                value = runner(Path(case['source']), folder, module='djai.veracity_probe_worker',
                               result_name='veracity-probe.json', parameters={},
                               timeout_seconds=600, memory_mib=3072)
                row.update(worker_status='complete', result_path=value['result_path'],
                           result_sha256=file_hash(Path(value['result_path'])), resources=value.get('resources'))
                value = read(row['result_path'])
                canonical = Path(value['canonical']['path']).resolve()
                if canonical != (Path(value['result_path']).resolve().parent / 'canonical.wav') or file_hash(canonical) != value['canonical']['sha256']:
                    raise ValueError('Canonical identity/path mismatch.')
                row.update(canonical_path=str(canonical), canonical_sha256=value['canonical']['sha256'])
                row['metrics'] = metrics(value, case, protocol)
                row.update(status='complete', score_status='complete')
            except BaseException as error:
                row.update(status='failed' if isinstance(error, Exception) else 'cancelled',
                           error={'type': type(error).__name__, 'message': str(error)})
                if not isinstance(error, Exception):
                    raise
            finally:
                row['call_elapsed_seconds'] = time.monotonic() - started
                row['job_evidence'] = evidence(folder)
                row['recorded_job_resources'] = [e['record']['resources'] for e in row['job_evidence']
                                                if isinstance(e.get('record'), dict) and 'resources' in e['record']]
                output['summary'] = summarize(output['cases'], protocol)
                atomic_json(destination / 'results.json', output)
        check(protocol)
        output['evidence_integrity'] = verify_evidence(output['cases'])
        affected = {item['id'] for item in output['evidence_integrity']['issues']}
        for row in output['cases']:
            if row['id'] in affected and row['score_status'] == 'complete':
                row['score_status'] = 'integrity_unavailable'
        output['summary'] = summarize(output['cases'], protocol)
        if output['evidence_integrity']['status'] == 'mismatch':
            raise ValueError('Saved output evidence changed.')
        output['final_freeze_verified'] = output['evidence_integrity']['status'] == 'verified'
        output['status'] = ('complete_with_integrity_gaps' if not output['final_freeze_verified'] else
                            'complete' if all(r['status'] == 'complete' for r in output['cases']) else 'complete_with_failures')
    except BaseException as error:
        output.update(status='aborted', fatal_error={'type': type(error).__name__, 'message': str(error)})
        atomic_json(destination / 'results.json', output)
        raise
    atomic_json(destination / 'results.json', output)
    print(destination / 'results.json', flush=True)
    return destination / 'results.json'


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
        frozen = read(PROTOCOL)
        run(frozen) if args.run else check(frozen)
