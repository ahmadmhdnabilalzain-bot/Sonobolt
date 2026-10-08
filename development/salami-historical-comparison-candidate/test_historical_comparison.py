"""Connected diagnostic/witness tests; genuine installed scorer, tiny metadata.

These fixtures are synthetic identity boundaries, never SALAMI/audio gold.
No evaluator implementation is replaced. Tests do not decode or upload media.
"""
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

FOLDER = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location('_historical_' + name, FOLDER / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_bytes(json.dumps(value, allow_nan=False, sort_keys=True).encode())
    return sha(path.read_bytes())


def stamp(path):
    s = path.lstat()
    return {key: getattr(s, 'st_' + key) for key in
            ('dev', 'ino', 'mode', 'nlink', 'size', 'mtime_ns', 'ctime_ns')}


def original(path, role):
    raw = path.read_bytes()
    return {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': sha(raw),
            'role': role, 'stamp': stamp(path)}


def embedded(path, role, **extra):
    return dict(original(path, role), data_b64=base64.b64encode(path.read_bytes()).decode(), **extra)


@pytest.fixture
def case(tmp_path):
    samples = []; originals = []
    for number in (1, 2):
        source = tmp_path / f'source{number}.bin'
        source.write_bytes(f'Synthetic identity bytes {number}; no audio decoding'.encode())
        a1, a2 = tmp_path / f'label{number}-1.txt', tmp_path / f'label{number}-2.txt'
        a1.write_bytes(b'0\tverse\r\n2\tchorus\r\n4\tverse\r\n6\tchorus\r\n8\tend\r\n')
        a2.write_bytes(b'0\tverse\n2\tchorus\n4\tverse\n6\tchorus\n7\tpostchorus\n8\tend\n')
        manifest = tmp_path / f'manifest{number}.json'
        m = {'path': str(source), 'bytes': source.stat().st_size, 'sha256': sha(source.read_bytes()),
             'source_id': f'SYNTHETIC-{number}', 'edition_note': 'Unqualified synthetic edition',
             'training_overlap': 'unknown', 'annotations': [
                 {'path': str(a), 'sha256': sha(a.read_bytes()), 'annotator': i}
                 for i, a in enumerate((a1, a2), 1)]}
        save(manifest, m)
        predictions = []
        for fold in (0, 1):
            path = tmp_path / f'prediction{number}-{fold}.json'
            p = {'status': 'complete', 'capability_status': 'estimated',
                 'source_sha256': m['sha256'], 'duration_seconds': 8.0,
                 'segments': [{'start_seconds': 0., 'end_seconds': 2., 'candidate_label': 'verse', 'raw_label': 'verse'},
                              {'start_seconds': 2., 'end_seconds': 4., 'candidate_label': 'chorus', 'raw_label': 'chorus'},
                              {'start_seconds': 4., 'end_seconds': 6., 'candidate_label': 'verse', 'raw_label': 'verse'},
                              {'start_seconds': 6., 'end_seconds': 8., 'candidate_label': None, 'raw_label': 'chorus'}]}
            save(path, p)
            predictions.append(embedded(path, 'prediction', prediction_id=f'{number}-fold{fold}',
                legacy_producer={'timeout_seconds': 1799., 'current_cleanup_receipt_present': False,
                                 'status': 'complete', 'capability_status': 'estimated'}))
        sample = {'reference_id': f'SYNTHETIC-{number}', 'source': original(source, 'source'),
                  'manifest': embedded(manifest, 'manifest'),
                  'annotations': [embedded(a, 'annotation', annotator=i) for i, a in enumerate((a1, a2), 1)],
                  'predictions': predictions}
        samples.append(sample)
        originals += [sample['source'], sample['manifest'], *sample['annotations'], *predictions]
    # Witness contains immutable original identities, not decoded cloud source bytes.
    originals = [{k: v for k, v in r.items() if k not in ('data_b64', 'legacy_producer', 'prediction_id', 'annotator')}
                 for r in originals]
    packet = {'schema_version': 'djai.historical-structure-packet.v1', 'samples': samples,
              'scope': 'historical_metadata_comparison', 'source_bytes_included': False}
    packet_path, witness_path = tmp_path / 'packet.json', tmp_path / 'witness.json'
    save(packet_path, packet)
    scorer, local = load('cloud_scorer'), load('local_witness')
    witness = {'schema_version': 'djai.historical-local-witness.v1', 'status': 'preflight_verified',
               'packet_sha256': sha(packet_path.read_bytes()), 'originals': originals,
               'code': []}
    for name, role in [('local_witness.py', 'witness_code'), ('cloud_scorer.py', 'scorer_code')]:
        code_copy = tmp_path / name
        code_copy.write_bytes((FOLDER / name).read_bytes())
        witness['code'].append(original(code_copy, role))
    save(witness_path, witness)
    return dict(root=tmp_path, packet=packet, packet_path=packet_path, witness=witness,
                witness_path=witness_path, scorer=scorer, local=local, output=tmp_path / 'scores.json')


def run(case, **kwargs):
    return case['scorer'].score_packet(case['packet_path'], case['witness_path'], case['output'],
        expected_packet_sha256=sha(case['packet_path'].read_bytes()),
        expected_witness_sha256=sha(case['witness_path'].read_bytes()), **kwargs)


def update(case, item, data):
    raw = json.dumps(data, allow_nan=False).encode()
    Path(item['path']).write_bytes(raw)
    item.update(bytes=len(raw), sha256=sha(raw), data_b64=base64.b64encode(raw).decode())
    for row in case['witness']['originals']:
        if row['path'] == item['path']:
            row.update(original(Path(item['path']), row['role']))
    save(case['packet_path'], case['packet'])
    case['witness']['packet_sha256'] = sha(case['packet_path'].read_bytes())
    save(case['witness_path'], case['witness'])


def test_actual_parser_frame_and_occurrence_results_per_annotator(case):
    from djai.structure_evaluation import parse_function_reference, evaluate_functions, evaluate_chorus_occurrences
    result = run(case)
    assert result['status'] == 'historical_metadata_comparison'
    assert len(result['comparisons']) == 8
    for comparison in result['comparisons']:
        sample = next(s for s in case['packet']['samples'] if s['reference_id'] == comparison['reference_id'])
        pred = next(p for p in sample['predictions'] if p['prediction_id'] == comparison['prediction_id'])
        data = json.loads(base64.b64decode(pred['data_b64'])); rows = data['segments']
        if comparison['label_policy'] == 'raw':
            rows = [dict(r, candidate_label=r['raw_label'] if r['raw_label'] not in {'start', 'end'} else None) for r in rows]
        assert [r['annotator'] for r in comparison['results']] == [1, 2]
        for actual, annotation in zip(comparison['results'], sample['annotations']):
            refs = parse_function_reference(base64.b64decode(annotation['data_b64']).decode())
            assert actual['scores'] == evaluate_functions(refs, rows, 8.)
            assert actual['occurrence_evaluation'] == evaluate_chorus_occurrences(refs, rows, 8.)


def test_unknown_guarded_second_chorus_not_replaced_by_raw_label(case):
    result = run(case)
    guarded = next(r for r in result['comparisons'] if r['label_policy'] == 'guarded')
    raw = next(r for r in result['comparisons'] if r['label_policy'] == 'raw')
    assert guarded['results'][0]['occurrence_evaluation']['selected']['status'] == 'missing_prediction'
    assert raw['results'][0]['occurrence_evaluation']['selected']['end_error_seconds'] == 0.
    assert raw['results'][1]['occurrence_evaluation']['selected']['end_error_seconds'] == 1.


def test_cloud_scores_original_buffers_without_reading_or_including_media(case):
    for sample in case['packet']['samples']:
        assert 'data_b64' not in sample['source']
        Path(sample['source']['path']).unlink()
    result = run(case)
    assert result['source_read_in_cloud'] is False
    assert result['current_producer_verified'] is False
    assert result['local_postflight_verified'] is False
    assert result['promotion_decision'].lower().startswith('no promotion')
    assert all(r['legacy_producer']['timeout_seconds'] == 1799. for r in result['comparisons'])


def test_changed_packet_after_expected_hash_rejected(case):
    expected = sha(case['packet_path'].read_bytes())
    case['packet_path'].write_bytes(case['packet_path'].read_bytes() + b' ')
    with pytest.raises(ValueError):
        case['scorer'].score_packet(case['packet_path'], case['witness_path'], case['output'],
            expected_packet_sha256=expected, expected_witness_sha256=sha(case['witness_path'].read_bytes()))
    assert not case['output'].exists()


def test_original_annotation_buffer_digest_not_just_reissued_packet_hash(case):
    case['packet']['samples'][0]['annotations'][0]['data_b64'] = base64.b64encode(b'0\tverse\n8\tend\n').decode()
    save(case['packet_path'], case['packet'])
    case['witness']['packet_sha256'] = sha(case['packet_path'].read_bytes()); save(case['witness_path'], case['witness'])
    with pytest.raises(ValueError): run(case)


def test_coherently_reissued_prediction_with_wrong_source_rejected(case):
    item = case['packet']['samples'][0]['predictions'][0]
    data = json.loads(base64.b64decode(item['data_b64'])); data['source_sha256'] = '0' * 64
    update(case, item, data)
    with pytest.raises(ValueError): run(case)


def test_coherently_reissued_manifest_annotation_association_rejected(case):
    item = case['packet']['samples'][0]['manifest']
    data = json.loads(base64.b64decode(item['data_b64'])); data['annotations'][0]['sha256'] = '0' * 64
    update(case, item, data)
    with pytest.raises(ValueError): run(case)


def test_failed_historical_producer_cannot_be_scored_as_complete(case):
    item = case['packet']['samples'][0]['predictions'][0]
    data = json.loads(base64.b64decode(item['data_b64'])); data['status'] = 'failed'
    update(case, item, data)
    with pytest.raises(ValueError): run(case)


def test_publication_callback_cannot_change_packet_after_scoring(case):
    reached = []
    def publish(path, record):
        reached.append(True); save(path, record)
        case['packet_path'].write_bytes(case['packet_path'].read_bytes() + b' ')
    with pytest.raises(ValueError): run(case, publish=publish)
    assert reached and not case['output'].exists()


def test_publication_callback_cannot_change_saved_comparison(case):
    reached = []
    def publish(path, record):
        reached.append(True); save(path, dict(record, current_producer_verified=True))
    with pytest.raises(ValueError): run(case, publish=publish)
    assert reached and not case['output'].exists()


def test_prior_output_preserved(case):
    case['output'].write_bytes(b'prior result')
    with pytest.raises(ValueError): run(case)
    assert case['output'].read_bytes() == b'prior result'


def test_local_preflight_genuine_original_bytes_and_physical_stamps(case):
    result = case['local'].make_witness(case['packet_path'], case['witness']['originals'],
        case['root'] / 'fresh-witness.json', code_paths=[FOLDER / 'local_witness.py', FOLDER / 'cloud_scorer.py'])
    assert result['status'] == 'preflight_verified'
    assert result['packet_sha256'] == sha(case['packet_path'].read_bytes())
    assert len(result['originals']) == 12
    for row in result['originals']:
        assert row['sha256'] == sha(Path(row['path']).read_bytes())
        assert row['stamp'] == stamp(Path(row['path']))


def test_local_preflight_rejects_changed_source(case):
    Path(case['packet']['samples'][0]['source']['path']).write_bytes(b'changed original')
    with pytest.raises(ValueError):
        case['local'].make_witness(case['packet_path'], case['witness']['originals'], case['root'] / 'fresh-witness.json')


def post_case(case):
    # Genuine API results form a complete diagnostic receipt, independent of candidate scorer.
    from djai.structure_evaluation import parse_function_reference, evaluate_functions, evaluate_chorus_occurrences
    comparisons = []
    for sample in case['packet']['samples']:
        for pred in sample['predictions']:
            data = json.loads(base64.b64decode(pred['data_b64']))
            for policy in ('guarded', 'raw'):
                rows = data['segments']
                if policy == 'raw':
                    rows = [dict(r, candidate_label=r['raw_label'] if r['raw_label'] not in {'start', 'end'} else None) for r in rows]
                results = []
                for annotation in sample['annotations']:
                    refs = parse_function_reference(base64.b64decode(annotation['data_b64']).decode())
                    results.append({'annotator': annotation['annotator'], 'reference_sha256': annotation['sha256'],
                        'scores': evaluate_functions(refs, rows, data['duration_seconds']),
                        'occurrence_evaluation': evaluate_chorus_occurrences(refs, rows, data['duration_seconds'])})
                comparisons.append({'reference_id': sample['reference_id'], 'prediction_id': pred['prediction_id'],
                    'source_sha256': sample['source']['sha256'], 'prediction_sha256': pred['sha256'],
                    'label_policy': policy, 'results': results, 'legacy_producer': pred['legacy_producer']})
    record = {'status': 'historical_metadata_comparison', 'packet_sha256': sha(case['packet_path'].read_bytes()),
              'witness_sha256': sha(case['witness_path'].read_bytes()), 'source_read_in_cloud': False,
              'current_producer_verified': False, 'local_postflight_verified': False,
              'api_pins': case['scorer'].API_PINS, 'comparisons': comparisons, 'promotion_decision': 'No promotion',
              'scoring_invocation': {'working_directory': str(Path.cwd()),
                  'path_flavor': 'windows' if os.name == 'nt' else 'posix',
                  'scorer_path': str((FOLDER / 'cloud_scorer.py').absolute()),
                  'packet_path': str(case['packet_path'].absolute()),
                  'witness_path': str(case['witness_path'].absolute()), 'output_path': str(case['output'].absolute()),
                  'packet_sha256': sha(case['packet_path'].read_bytes()),
                  'witness_sha256': sha(case['witness_path'].read_bytes())}}
    save(case['output'], record)
    guard = case['root'] / 'guard.json'
    save(guard, {'status': 'complete', 'returncode': 0, 'source_inventory_unchanged': True,
        'source_hashes_at_launch': {str(Path('/workspaces/djai-engine') / k): v for k, v in case['scorer'].API_PINS.items()},
        'command': ['.venv/bin/python', '-B', str((FOLDER / 'cloud_scorer.py').absolute()),
                    str(case['packet_path'].absolute()), str(case['witness_path'].absolute()), str(case['output'].absolute()),
                    '--packet-sha256', sha(case['packet_path'].read_bytes()),
                    '--witness-sha256', sha(case['witness_path'].read_bytes())]})
    return guard, {k: sha(p.read_bytes()) for k, p in (
        ('expected_witness_sha256', case['witness_path']), ('expected_packet_sha256', case['packet_path']),
        ('expected_result_sha256', case['output']), ('expected_guard_sha256', guard))}


def post(case, guard, pins, **kwargs):
    return case['local'].postflight(case['witness_path'], case['packet_path'], case['output'], guard,
        case['root'] / 'postflight.json', **pins, **kwargs)


def test_postflight_rehashes_all_originals_and_retains_historical_scope(case):
    guard, pins = post_case(case)
    result = post(case, guard, pins)
    assert result['status'] == 'historical_metadata_comparison_witnessed'
    assert result['current_producer_verified'] is False and result['source_read_in_cloud'] is False
    assert result['result_sha256'] == pins['expected_result_sha256']
    assert result['original_count'] == 12


@pytest.mark.parametrize('role', ['source', 'annotation', 'prediction', 'manifest'])
def test_postflight_changed_original_invalidates_cloud_result(case, role):
    guard, pins = post_case(case)
    row = next(r for r in case['witness']['originals'] if r['role'] == role)
    Path(row['path']).write_bytes(b'late original mutation')
    with pytest.raises(ValueError): post(case, guard, pins)
    assert not (case['root'] / 'postflight.json').exists()


def test_postflight_failed_actual_outer_guard_rejected(case):
    guard, pins = post_case(case)
    data = json.loads(guard.read_bytes()); data.update(status='failed', returncode=1)
    pins['expected_guard_sha256'] = save(guard, data)
    with pytest.raises(ValueError): post(case, guard, pins)


def test_postflight_result_with_another_witness_rejected(case):
    guard, pins = post_case(case)
    data = json.loads(case['output'].read_bytes()); data['witness_sha256'] = '0' * 64
    pins['expected_result_sha256'] = save(case['output'], data)
    with pytest.raises(ValueError): post(case, guard, pins)


def test_postflight_callback_cannot_mutate_previously_checked_source(case):
    guard, pins = post_case(case); reached = []
    def publish(path, record):
        reached.append(True); save(path, record)
        Path(case['packet']['samples'][0]['source']['path']).write_bytes(b'late source')
    with pytest.raises(ValueError): post(case, guard, pins, publish=publish)
    assert reached and not (case['root'] / 'postflight.json').exists()


def test_postflight_changed_original_code_invalidates_receipt(case):
    guard, pins = post_case(case)
    Path(case['witness']['code'][0]['path']).write_bytes(b'changed witness code')
    with pytest.raises(ValueError): post(case, guard, pins)


def test_postflight_empty_comparison_receipt_rejected(case):
    guard, pins = post_case(case)
    data = json.loads(case['output'].read_bytes()); data['comparisons'] = []
    pins['expected_result_sha256'] = save(case['output'], data)
    with pytest.raises(ValueError): post(case, guard, pins)
