"""Independent stdlib-only qualification of two closed integrated test gates."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPORTS = ROOT / '.runtime/cloud-reports'
CAPTURE = ROOT / '.runtime/SELECTOR-INTEGRATED-PINS.json'
CAPTURE_PIN = {'bytes': 79193, 'sha256': '863fbd21e400d3b320d2ca7d5bfcbe3872351065bd88824ecefbf3fb4ed0fda4'}
CORE_PIN = {'bytes': 20646, 'sha256': 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9'}
TEST_PIN = {'bytes': 3902, 'sha256': '475711349dd43fa3deaf4bb54e91a02e5d1d18567ad39588f166d48cf48b98e4'}
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
observed = {}


def read(path):
    raw = path.read_bytes()
    observed[path] = raw
    return raw


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def cases(raw):
    tree = ET.fromstring(raw)
    rows = list(tree.iter('testcase'))
    keyed = {(row.attrib.get('classname', ''), row.attrib['name']): row for row in rows}
    assert len(keyed) == len(rows), 'Duplicate case identity'
    suite = list(tree.iter('testsuite'))
    assert sum(int(s.attrib['tests']) for s in suite) == len(rows)
    for kind, key in [('failure', 'failures'), ('error', 'errors'), ('skipped', 'skipped')]:
        assert sum(int(s.attrib[key]) for s in suite) == sum(row.find(kind) is not None for row in rows)
    return keyed, suite


def skips(keyed):
    return [{'class': name[0], 'name': name[1], 'reason': row.find('skipped').attrib['message']}
            for name, row in sorted(keyed.items()) if row.find('skipped') is not None]


def successful(row):
    return not any(row.find(kind) is not None for kind in ('failure', 'error', 'skipped'))


def main():
    capture_raw = read(CAPTURE)
    assert pin(capture_raw) == CAPTURE_PIN
    capture = json.loads(capture_raw)
    source = {name: row for name, row in capture['files'].items() if name.startswith('src/djai/') and name.endswith('.py')}
    tests = {name: row for name, row in capture['files'].items() if name.startswith('tests/') and name.endswith('.py')}
    assert len(capture['files']) == 244 and len(source) == 114 and len(tests) == 125
    assert source['src/djai/mix_job.py'] == CORE_PIN
    assert tests['tests/test_selector_word_authority.py'] == TEST_PIN
    assert sorted(source) == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    assert sorted(tests) == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    for name, expected in capture['files'].items():
        assert pin(read(ROOT / name)) == expected, name

    qualified = {}
    all_cases = {}
    for scope, total, skipped, guard_id in (
            ('full', 1620, 5, 'cf895d3fb8a1414aa575086cae0bceb7'),
            ('effects', 27, 0, '3020c7b2a3db48ee922e8bd3620c61c8')):
        prefix = 'selector-integrated-' + scope
        buffers = {role: read(REPORTS / (prefix + '-' + role))
                   for role in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}
        guard = json.loads(buffers['result.json'])
        expected_command = ['.venv/bin/python', '-B', '-m', 'pytest', '-q']
        if scope == 'effects':
            expected_command.append('tests/test_technique_automation.py')
        expected_command.append('--junitxml=.runtime/cloud-reports/' + prefix + '-tests.xml')
        assert guard['command'] == expected_command
        assert guard['output_directory'] == '/workspaces/djai-engine/.runtime/verification/guarded-' + guard_id
        assert guard['status'] == 'complete' and guard['returncode'] == 0
        assert guard['source_inventory_unchanged'] is True and guard['limits'] == LIMITS
        launch = guard['source_hashes_at_launch']
        assert launch == {'/workspaces/djai-engine/' + name: row['sha256'] for name, row in source.items()}
        for stream in ('stdout', 'stderr'):
            assert pin(buffers[stream + '.txt'])['sha256'] == guard[stream + '_sha256']
        assert buffers['stderr.txt'] == b''
        keyed, suites = cases(buffers['tests.xml'])
        assert len(keyed) == total and len(skips(keyed)) == skipped
        assert all(row.find('failure') is None and row.find('error') is None for row in keyed.values())
        for classname, _ in keyed:
            components = classname.split('.')
            assert len(components) >= 2 and components[0] == 'tests'
            assert '/'.join(components[:2]) + '.py' in tests
        counts = Counter('/'.join(name[0].split('.')[:2]) + '.py' for name in keyed)
        ids = sorted([list(name) for name in keyed])
        qualified[scope] = {
            'guard_id': guard_id, 'command': expected_command,
            'cases': total, 'passed': total - skipped, 'failed': 0, 'errors': 0, 'skipped': skipped,
            'skip_details': skips(keyed), 'junit_seconds': sum(float(s.attrib['time']) for s in suites),
            'outer_seconds': guard['elapsed_seconds'],
            'peak_process_tree_rss_mib': guard['peak_process_tree_rss_mib'],
            'minimum_sampled_available_memory_mib': guard['minimum_sampled_available_memory_mib'],
            'source114_equal_to_current_capture': True, 'reported_source_inventory_unchanged': True,
            'stream_hashes_match': True, 'case_count_by_source': dict(sorted(counts.items())),
            'case_membership_sha256': hashlib.sha256(json.dumps(ids, separators=(',', ':')).encode()).hexdigest(),
            'raw_records': {'.runtime/cloud-reports/' + prefix + '-' + role: pin(raw) for role, raw in buffers.items()}}
        all_cases[scope] = keyed

    previous_path = REPORTS / 'hdemucs-admission-integrated-full-tests.xml'
    previous, _ = cases(read(previous_path))
    current = all_cases['full']
    assert len(previous) == 1616 and not (set(previous) - set(current))
    added = sorted(set(current) - set(previous))
    assert len(added) == 4 and all(name[0] == 'tests.test_selector_word_authority' for name in added)
    assert all(successful(current[name]) for name in added)
    assert skips(current) == skips(previous), 'Five historical skip identities/reasons differ'
    effect_cases = all_cases['effects']
    full_effects = {name for name in current if name[0] == 'tests.test_technique_automation'}
    assert set(effect_cases) == full_effects
    real_effects = [name for name in effect_cases if name[1].startswith('test_real_ffmpeg_')]
    assert len(real_effects) == 3 and all(successful(effect_cases[name]) for name in real_effects)
    assert all(current[name].find('skipped') is not None for name in real_effects)

    result = {
        'schema': 'independent-selector-integrated-full-effects-qualification-v1',
        'status': 'literal_integrated_full_and_effects_qualified',
        'capture': {'path': CAPTURE.relative_to(ROOT).as_posix(), **CAPTURE_PIN,
                    'platform': 'Original local Windows capture; no new cloud physical-observation claim',
                    'current_byte_rows_verified': 244, 'production_members': 114, 'permanent_test_members': 125},
        'integrated_core': CORE_PIN, 'permanent_test': TEST_PIN, 'gates': qualified,
        'predecessor_case_comparison': {'path': previous_path.relative_to(ROOT).as_posix(),
            **pin(observed[previous_path]), 'old_cases_retained': 1616, 'removed': 0,
            'added_four_passed': [list(name) for name in added], 'same_five_skip_identities_and_reasons': True},
        'effects_case_comparison': {'all_27_exactly_match_full_suite_effect_module': True,
            'three_full_suite_skips_actually_passed_separate_effect_gate': [list(name) for name in real_effects]},
        'review_history': ['Initial inspection could not find the cloud-only selector-integrated-windows-pins alias locally; no qualification was written. This review uses the original local SELECTOR-INTEGRATED-PINS buffer with exact declared863f identity. No test rerun.'],
        'scope': 'Closed guarded software/DSP tests only. Two full-suite skips remain asset-dependent. Does not establish public20, GitHub CI, unseen music quality, vocal absence, generated-intro qualification or merge acceptance.'}
    for path, raw in observed.items():
        assert path.read_bytes() == raw, str(path)
    out = HERE / 'QUALIFIED.json'
    payload = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with out.open('xb') as stream:
        stream.write(payload)
    assert out.read_bytes() == payload
    print(json.dumps({'status': result['status'], 'qualified': pin(payload),
                      'full': [1615, 5], 'effects': [27, 0], 'project_imports': 0, 'numerical_executions': 0}))


if __name__ == '__main__':
    main()
