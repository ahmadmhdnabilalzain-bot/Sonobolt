"""Root-only source epoch finalization after qualified63 and exact integration.

Stdlib metadata only; no pytest/project/model imports, execution or source edits.
The predecessor's78 passes are never claimed for this fresh admitted epoch.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREDECESSOR = ROOT / 'development/ci-arabic-stems-current-fixtures-candidate'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_new(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise ValueError('Exclusive metadata publication differs.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--finalize', action='store_true')
    ap.add_argument('--permanent-test-bytes', type=int, required=True)
    ap.add_argument('--permanent-test-sha256', required=True)
    args = ap.parse_args()
    if not args.finalize or args.permanent_test_bytes <= 0 or not re.fullmatch('[0-9a-f]{64}', args.permanent_test_sha256):
        raise ValueError('Explicit root finalization and reviewed permanent-test pin required.')
    inputs = json.loads((HERE / 'FINALIZATION-INPUTS.json').read_bytes())
    origin = json.loads((HERE / 'frozen-executed-predecessor/SOURCE-ORIGIN.json').read_bytes())
    original_freeze = json.loads((PREDECESSOR / 'SOURCE-FREEZE.json').read_bytes())
    if pin(PREDECESSOR / 'SOURCE-FREEZE.json') != inputs['predecessor_freeze']:
        raise ValueError('Executed predecessor freeze changed.')
    for name in [*original_freeze['files'], 'SOURCE-FREEZE.json']:
        if (PREDECESSOR / name).read_bytes() != (HERE / 'frozen-executed-predecessor' / name).read_bytes():
            raise ValueError('Executed predecessor archive differs: ' + name)
    for name, row in inputs['unchanged_payload'].items():
        if pin(HERE / name) != row or (HERE / name).read_bytes() != (PREDECESSOR / name).read_bytes():
            raise ValueError('Fixed78 fixture payload changed: ' + name)
    core = inputs['core_target']
    if pin(ROOT / inputs['old_core_witness']) != origin['files'][core]:
        raise ValueError('Original production core witness differs from executed78 epoch.')
    names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if names != origin['production_members'] or len(names) != 114 or len(tests) != 125:
        raise ValueError('Expected integrated114 source /125 permanent-test membership not present.')
    original_external = dict(original_freeze['external_files'])
    expected = dict(original_external); expected[core] = inputs['expected_core']
    test = inputs['permanent_test_target']
    expected[test] = {'bytes': args.permanent_test_bytes, 'sha256': args.permanent_test_sha256}
    for name, row in expected.items():
        if pin(ROOT / name) != row:
            raise ValueError('Only the reviewed core integration is allowed: ' + name)
    current = dict(origin)
    current['schema'] = 'explicit-final-current-arabic-stems-software-fixture-v1'
    current['source_epoch'] = 'new_post_integration_not_covered_by_predecessor78'
    current['files'] = dict(origin['files'])
    current['files'][core] = inputs['expected_core']
    current['files'][test] = expected[test]
    current['integration_delta'] = {core: {'predecessor': origin['files'][core], 'current': inputs['expected_core']}}
    write_new(HERE / 'SOURCE-ORIGIN.json', current)
    write_new(HERE / 'FINALIZATION-RECEIPT.json', {
        'schema': 'metadata_only_integrated_arabic_fixture_admission-v1',
        'status': 'source_admitted_no_new_test_execution',
        'source_members': names, 'permanent_test_members': tests,
        'permanent_test': {'path': test, **expected[test]},
        'core': {'path': core, **inputs['expected_core']},
        'unchanged_fixture_buffers': inputs['unchanged_payload'],
        'predecessor78': pin(HERE / 'ACTUAL-PREDECESSOR78.json')})
    for name, row in expected.items():
        if pin(ROOT / name) != row:
            raise ValueError('Integrated source changed during finalization: ' + name)
    owned = {p.relative_to(HERE).as_posix(): pin(p) for p in sorted(HERE.rglob('*')) if p.is_file()}
    write_new(HERE / 'SOURCE-FREEZE.json', {
        'schema': 'final-current-arabic-stems-software-fixture-freeze-v1',
        'status': 'fresh_source_admission_pending_actual78',
        'files': owned, 'external_files': expected,
        'case_counts': {'comparison': 32, 'pair': 24, 'spleeter_bridge': 22, 'total': 78},
        'test_functions_unchanged': 40})
    print(json.dumps({'status': 'metadata_only_successor_frozen',
                      'freeze': pin(HERE / 'SOURCE-FREEZE.json'),
                      'new_actual78_required': True}))


if __name__ == '__main__':
    main()
