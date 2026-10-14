"""Root-only metadata finalization after actual63 and exact two-file integration."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIOR = ROOT / 'development/ci-current-selector-contract-successor'
CORE = 'src/djai/mix_job.py'
TEST = 'tests/test_selector_word_authority.py'
EXPECTED = {'bytes': 20646, 'sha256': 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9'}
PRIOR_FREEZE = {'bytes': 45212, 'sha256': 'bd9a138ca3d6459af8f37e9e60004a950ce125cb50803fcbf4a4fce6a803f666'}


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, data):
    raw = (json.dumps(data, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    if pin(path) != {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}:
        raise ValueError('Exclusive metadata publication differs.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--finalize', action='store_true')
    ap.add_argument('--guard-path', required=True)
    ap.add_argument('--guard-sha256', required=True)
    ap.add_argument('--xml-path', required=True)
    ap.add_argument('--xml-sha256', required=True)
    ap.add_argument('--permanent-test-bytes', type=int, required=True)
    ap.add_argument('--permanent-test-sha256', required=True)
    args = ap.parse_args()
    if not args.finalize or pin(PRIOR / 'SOURCE-FREEZE.json') != PRIOR_FREEZE:
        raise ValueError('Explicit finalization of the exact reviewed predecessor is required.')
    old = json.loads((PRIOR / 'SOURCE-FREEZE.json').read_bytes())
    expected = dict(old['external'])
    expected[CORE] = EXPECTED
    expected[TEST] = {'bytes': args.permanent_test_bytes, 'sha256': args.permanent_test_sha256}
    expected[(PRIOR / 'SOURCE-FREEZE.json').relative_to(ROOT).as_posix()] = PRIOR_FREEZE
    for name, row in old['owned'].items():
        expected[(PRIOR / name).relative_to(ROOT).as_posix()] = row
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    old_source = {name: row for name, row in old['external'].items() if name.startswith('src/djai/')}
    old_tests = {name for name in old['external'] if name.startswith('tests/') and name.endswith('.py')}
    if source_members != sorted(old_source) or len(source_members) != 114 or tests != sorted([*old_tests, TEST]) or len(tests) != 125:
        raise ValueError('Exact current114 /125 membership not present.')
    for name, row in expected.items():
        if pin(ROOT / name) != row:
            raise ValueError('Only exact reviewed core and permanent-test changes are allowed: ' + name)
    if (HERE / 'test_public_selection.py').read_bytes() != (PRIOR / 'test_public_selection.py').read_bytes():
        raise ValueError('Current-contract test payload changed.')
    preparation = json.loads((HERE / 'PREPARATION-FREEZE.json').read_bytes())
    for name, row in preparation['files'].items():
        if name != 'SOURCE-ORIGIN.json' and pin(HERE / name) != row:
            raise ValueError('Reviewed final preparation changed: ' + name)
    for name, digest in ((args.guard_path, args.guard_sha256), (args.xml_path, args.xml_sha256)):
        path = ROOT / name
        if path.resolve() != path or not path.is_relative_to(ROOT / '.runtime/cloud-reports') or pin(path)['sha256'] != digest:
            raise ValueError('Literal actual gate authority differs.')
        expected[name] = pin(path)
    guard = json.loads((ROOT / args.guard_path).read_bytes())
    suites = list(ET.fromstring((ROOT / args.xml_path).read_bytes()).iter('testsuite'))
    prefix = '/workspaces/djai-engine/'
    launch = guard.get('source_hashes_at_launch', {})
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True
            or {key[len(prefix):]: value for key, value in launch.items() if key.startswith(prefix)}
               != {name: row['sha256'] for name, row in old_source.items()}
            or len(launch) != 114 or sum(int(s.attrib['tests']) for s in suites) != 63
            or any(int(s.attrib[key]) for s in suites for key in ('failures', 'errors', 'skipped'))
            or 'ci_core_plugin' not in guard.get('command', [])
            or 'development/ci-current-selector-contract-successor/test_public_selection.py' not in guard.get('command', [])):
        raise ValueError('Original-source-unchanged complete63 prerequisite not earned.')
    # GitHub runtime does not consume ignored raw receipts, original core or the
    # staged plugin. Those remain preparation history, separate from this origin.
    required = [
        'development/technique-integration-candidate/harness.py',
        'development/automatic-technique-selection-candidate/test_selection.py',
        (HERE / 'test_public_selection.py').relative_to(ROOT).as_posix(),
        (HERE / 'conftest.py').relative_to(ROOT).as_posix(),
    ]
    runtime = {name: pin(ROOT / name) for name in [*source_members, *tests, *required]}
    write(HERE / 'SOURCE-ORIGIN.json', {
        'schema': 'final-current-contract-tracked-runtime-v1',
        'production_members': source_members, 'permanent_test_members': tests,
        'required_fixture_leaves': required, 'files': runtime,
        'scope': 'Current114/125 and exact tracked fixture/test helpers only; no ignored gate receipts or staged source.'})
    write(HERE / 'CURRENT-ADMISSION.json', {
        'status': 'metadata_only_current_epoch_no_new_test_execution',
        'source_modules': 114, 'test_modules': 125, 'core': EXPECTED, 'permanent_test': expected[TEST],
        'original63_gate': {args.guard_path: expected[args.guard_path], args.xml_path: expected[args.xml_path]},
        'only_current_source_delta': CORE, 'unchanged_original_source_modules': 113,
        'test_payload_byte_exact': True,
        'conftest_delta': 'Read current tracked SOURCE-ORIGIN instead of historical preparation freeze.'})
    for name, row in expected.items():
        if pin(ROOT / name) != row:
            raise ValueError('Current epoch changed during metadata finalization: ' + name)
    owned = {p.relative_to(HERE).as_posix(): pin(p) for p in sorted(HERE.rglob('*')) if p.is_file()}
    write(HERE / 'SOURCE-FREEZE.json', {
        'schema': 'final-current-context-free-contract-freeze-v1',
        'status': 'current_source_admitted_pending_exact_commit_ci', 'owned': owned, 'external': expected,
        'public_selection_cases': 18, 'predecessor287_preserved': True,
        'scope': 'Exact reviewed test, explicit current runtime origin separate from preparation history; fresh CI required.'})
    print(json.dumps({'status': 'metadata_only_source_admitted', 'freeze': pin(HERE / 'SOURCE-FREEZE.json')}))


if __name__ == '__main__':
    main()
