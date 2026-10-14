"""Twenty driver authority controls; text fixtures only, no audio/model/network calls.

Place beside run_cloud_candidate.py and the preserved original run_cloud.py.
These controls exercise association logic, not actual WAV processing or Git status.
"""
import ast
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest


CANDIDATE_SHA256 = 'd0db3a200025aa020e7e4a0d0381d55f03e3a654480562534360b4af84965679'
BASELINE_SHA256 = '8eb37c23dca7875f9603c72eb7603d1cede1a153980baa956465b83f97295b1e'


@pytest.fixture(scope='module')
def driver():
    path = Path(__file__).with_name('run_cloud_candidate.py')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == CANDIDATE_SHA256
    ast.parse(path.read_text(encoding='utf8'))
    spec = importlib.util.spec_from_file_location('frozen_candidate_driver_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def frozen_source(driver, tmp_path):
    root = tmp_path / 'source'
    (root / 'src' / 'djai').mkdir(parents=True)
    audit = root / 'independent_audit.py'
    audit.write_text('pass\n')
    files = {}
    for index in range(121):
        path = root / 'src' / 'djai' / ('m%03d.py' % index)
        path.write_text('x=%d\n' % index)
        files[path.relative_to(root).as_posix()] = driver.sha(path)
    policies = {'headroom_policy': 'uniform_output_gain',
                'vocal_pickup_policy': 'preserve_half_beat_pickup'}
    freeze = {'status': 'frozen_unpublished_candidate', 'base_commit': driver.EXPECTED_HEAD,
              'candidate_commit': 'a' * 40, 'published': False, 'candidate_repository': str(root),
              'source_files_sha256': files, 'independent_audit_sha256': driver.sha(audit),
              'policies': policies, 'professional_qualified': False, 'ci_qualified': False}
    path = root / 'SOURCE-FREEZE.json'
    path.write_text(json.dumps(freeze))
    return root, audit, path, policies, files, freeze


@pytest.fixture
def associated_output(driver, tmp_path):
    # These names and contents are deliberately text, not WAV/audio fixtures.
    full, intro, canonical = [tmp_path / name for name in
                             ('full-output.fixture', 'intro-output.fixture', 'canonical.fixture')]
    for path in (full, intro, canonical):
        path.write_bytes(path.name.encode())
    args = SimpleNamespace(source_status='unpublished_candidate', headroom_policy='uniform_output_gain',
                           vocal_pickup_policy='preserve_half_beat_pickup')
    gain, peak = .75, -1.2
    verification = {'body_gain_linear': gain, 'body_uniform_gain_equivalence': True,
                    'body_float32_pcm_identity': False, 'source_body_pcm_sha256': '1' * 64,
                    'expected_gained_body_pcm_sha256': '2' * 64, 'saved_body_pcm_sha256': '2' * 64}
    result = {'headroom_policy': args.headroom_policy,
              'selection': {'cue_selection': {'pickup_policy': args.vocal_pickup_policy}},
              'verification': verification,
              'uniform_output_headroom': {
                  'applied_gain_linear': gain, 'applied_gain_db': 20 * math.log10(gain),
                  'saved_output_true_peak_dbfs': peak,
                  'status': 'passed_complete_saved_output_peak_and_continuity',
                  'method': 'one_constant_linked_stereo_gain_on_entire_intro_and_body',
                  'true_peak_ceiling_dbfs': -1.15, 'saved_output_sha256': driver.sha(full),
                  'limiting_applied': False, 'compression_applied': False,
                  'original_source_file_modified': False, 'professional_qualified': False},
              'output_loudness': {'status': 'measured', 'true_peak_dbfs': peak},
              'output_sha256': {full.name: driver.sha(full)},
              'construction': {'level_matching': {'body_gain': gain, 'body_modified': True,
                                                  'matched_reference_delta_lu': .1}}}
    evidence = {'file_sha256': {'full': driver.sha(full), 'intro': driver.sha(intro),
                               'canonical': driver.sha(canonical)},
                'body_gain_linear': gain, 'body_uniform_gain_equivalence': True,
                'source_body_pcm_sha256': '1' * 64, 'expected_gained_body_pcm_sha256': '2' * 64,
                'saved_body_pcm_sha256': '2' * 64, 'post_cue_float32_pcm_identity': False}
    audit = {'technical_contract_passed': True, 'evidence': evidence}
    return args, result, audit, full, intro, canonical, gain


def test_candidate_metadata_never_claims_publication(driver):
    assert 'published_source_commit' not in driver.source_metadata('unpublished_candidate', 'a' * 40)


def test_published_baseline_retains_legacy_commit_metadata(driver):
    assert driver.source_metadata('published', driver.EXPECTED_HEAD)['published_source_commit'] == driver.EXPECTED_HEAD


def test_actual_candidate_freeze_schema_admits_all_121_file_identities(driver, frozen_source):
    root, audit, path, policies, files, _ = frozen_source
    result = driver.validate_source_freeze(root, audit, path, 'a' * 40,
                                           'unpublished_candidate', policies, list(files))
    assert result['published'] is False


@pytest.mark.parametrize('damage', ['wrong_commit', 'missing_module', 'audit_hash',
                                   'wrong_policy', 'published_candidate'])
def test_source_freeze_damage_is_rejected(driver, frozen_source, damage):
    root, audit, path, policies, files, freeze = frozen_source
    damaged = copy.deepcopy(freeze)
    if damage == 'wrong_commit':
        damaged['candidate_commit'] = 'b' * 40
    elif damage == 'missing_module':
        damaged['source_files_sha256'].pop(next(iter(files)))
    elif damage == 'audit_hash':
        damaged['independent_audit_sha256'] = 'b' * 64
    elif damage == 'wrong_policy':
        damaged['policies']['headroom_policy'] = 'preserve_source_pcm'
    else:
        damaged['published'] = True
    path.write_text(json.dumps(damaged))
    with pytest.raises(ValueError):
        driver.validate_source_freeze(root, audit, path, 'a' * 40,
                                      'unpublished_candidate', policies, list(files))


def test_uniform_output_report_association_is_admitted(driver, associated_output):
    args, result, _, full, _, _, gain = associated_output
    assert driver.verify_output_policy(result, args, full) == gain


@pytest.mark.parametrize('damage', ['wrong_policy', 'bool_gain', 'different_gain_db',
                                   'wrong_output_hash', 'positive_peak', 'changed_body_gain',
                                   'wrong_pickup', 'missing_gain_hash'])
def test_uniform_output_report_damage_is_rejected(driver, associated_output, damage):
    args, result, _, full, _, _, _ = associated_output
    damaged = copy.deepcopy(result)
    if damage == 'wrong_policy':
        damaged['headroom_policy'] = 'preserve_source_pcm'
    elif damage == 'bool_gain':
        damaged['uniform_output_headroom']['applied_gain_linear'] = True
    elif damage == 'different_gain_db':
        damaged['uniform_output_headroom']['applied_gain_db'] = -4.
    elif damage == 'wrong_output_hash':
        damaged['uniform_output_headroom']['saved_output_sha256'] = 'b' * 64
    elif damage == 'positive_peak':
        damaged['uniform_output_headroom']['saved_output_true_peak_dbfs'] = 0.
    elif damage == 'changed_body_gain':
        damaged['verification']['body_gain_linear'] = .8
    elif damage == 'wrong_pickup':
        damaged['selection']['cue_selection']['pickup_policy'] = 'containing_bar'
    else:
        damaged['verification'].pop('expected_gained_body_pcm_sha256')
    with pytest.raises(ValueError):
        driver.verify_output_policy(damaged, args, full)


def test_independent_audit_matching_body_and_output_association_is_admitted(driver, associated_output):
    _, result, audit, full, intro, canonical, gain = associated_output
    driver.verify_audit_association(audit, result, full, intro, canonical, gain, uniform=True)


def test_independent_audit_conflicting_saved_body_hash_is_rejected(driver, associated_output):
    _, result, audit, full, intro, canonical, gain = associated_output
    audit['evidence']['saved_body_pcm_sha256'] = '3' * 64
    with pytest.raises(ValueError):
        driver.verify_audit_association(audit, result, full, intro, canonical, gain, uniform=True)


def test_original_driver_remains_byte_identical():
    path = Path(__file__).with_name('run_cloud.py')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == BASELINE_SHA256
