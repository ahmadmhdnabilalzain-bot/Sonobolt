"""Stdlib metadata qualification only; no project imports or test execution."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPORTS = ROOT / '.runtime/cloud-reports'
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
    keyed = {(r.attrib['classname'], r.attrib['name']): r for r in rows}
    assert len(keyed) == len(rows)
    suites = list(tree.iter('testsuite'))
    assert sum(int(s.attrib['tests']) for s in suites) == len(rows)
    assert all(int(s.attrib[k]) == 0 for s in suites for k in ('failures', 'errors', 'skipped'))
    assert all(all(r.find(k) is None for k in ('failure', 'error', 'skipped')) for r in rows)
    return keyed, sum(float(s.attrib['time']) for s in suites)


def main():
    capture_path = ROOT / '.runtime/SELECTOR-INTEGRATED-PINS.json'
    capture_raw = read(capture_path)
    assert pin(capture_raw) == {'bytes': 79193, 'sha256': '863fbd21e400d3b320d2ca7d5bfcbe3872351065bd88824ecefbf3fb4ed0fda4'}
    capture = json.loads(capture_raw)
    for name, row in capture['files'].items():
        assert pin(read(ROOT / name)) == row, name
    source = {n: r['sha256'] for n, r in capture['files'].items() if n.startswith('src/djai/')}
    assert len(source) == 114 and source['src/djai/mix_job.py'] == 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9'
    assert capture['files']['tests/test_selector_word_authority.py'] == {'bytes': 3902, 'sha256': '475711349dd43fa3deaf4bb54e91a02e5d1d18567ad39588f166d48cf48b98e4'}
    assert sorted(source) == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    assert sorted(n for n in capture['files'] if n.startswith('tests/') and n.endswith('.py')) == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))

    specifications = {
        'arabic': {'count': 78, 'guard': '5e072a5910ac478ba1d85f4343cfc098',
            'folder': 'ci-arabic-stems-final-current-fixtures-candidate',
            'freeze': {'bytes': 31340, 'sha256': '0c4ae3cd09918439e2c3bf72ae9adfb55eb0d29526a4bbe6681f4b95d31b2762'},
            'previous': 'ci-arabic-stems-current',
            'class_mapping': {'development.ci-arabic-stems-current-fixtures-candidate.' + name:
                              'development.ci-arabic-stems-final-current-fixtures-candidate.' + name
                              for name in ('test_comparison_driver', 'test_pair', 'test_bridge')},
            'selectors': ['development/ci-arabic-stems-final-current-fixtures-candidate/' + name + '.py'
                          for name in ('test_comparison_driver', 'test_pair', 'test_bridge')]},
        'focused': {'count': 63, 'guard': 'c3ca207cd5794ed2a02477fc967ea9c1',
            'folder': 'ci-selector-final-current-contract-candidate',
            'freeze': {'bytes': 48204, 'sha256': '5b633e21f83a048b5b35382f2892d0af7eca70579abc6286de7a93a36ead9e5f'},
            'previous': 'ci-current-selector-contract',
            'class_mapping': {
                'development.ci-current-selector-contract-successor.test_public_selection': 'development.ci-selector-final-current-contract-candidate.test_public_selection',
                'development.ci-repair-current-fixtures-candidate.test_selector_authority': 'tests.test_selector_word_authority'},
            'selectors': ['development/technique-integration-candidate/test_parent_publication.py',
                'development/ci-selector-final-current-contract-candidate/test_public_selection.py',
                'development/technique-integration-candidate/test_real_selection_render.py',
                'development/recurrence-parent-candidate/test_parent_recurrence.py',
                'tests/test_paired_word_overlap.py', 'tests/test_hdemucs_admission.py',
                'tests/test_selector_word_authority.py']}}
    gates = {}
    for scope, spec in specifications.items():
        folder = ROOT / 'development' / spec['folder']
        freeze_raw = read(folder / 'SOURCE-FREEZE.json')
        assert pin(freeze_raw) == spec['freeze']
        freeze = json.loads(freeze_raw)
        categories = ('files', 'external_files') if 'files' in freeze else ('owned', 'external')
        for category, base in ((categories[0], folder), (categories[1], ROOT)):
            for name, row in freeze[category].items():
                assert pin(read(base / name)) == row, name
        prefix = 'selector-integrated-' + scope
        buffers = {role: read(REPORTS / (prefix + '-' + role))
                   for role in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}
        guard = json.loads(buffers['result.json'])
        expected_command = ['.venv/bin/python', '-B', '-m', 'pytest', '-q', '--import-mode=importlib',
            '--junitxml=.runtime/cloud-reports/' + prefix + '-tests.xml', *spec['selectors']]
        assert guard['command'] == expected_command
        assert '-p' not in guard['command'] and not any('ci_core_plugin' in p for p in guard['command'])
        assert guard['output_directory'] == '/workspaces/djai-engine/.runtime/verification/guarded-' + spec['guard']
        assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
        assert guard['limits'] == {'process_tree_mib': 3072, 'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536}
        assert guard['source_hashes_at_launch'] == {'/workspaces/djai-engine/' + name: sha for name, sha in source.items()}
        assert all(guard[stream + '_sha256'] == pin(buffers[stream + '.txt'])['sha256'] for stream in ('stdout', 'stderr'))
        assert buffers['stderr.txt'] == b''
        keyed, seconds = cases(buffers['tests.xml'])
        assert len(keyed) == spec['count']
        previous_path = REPORTS / (spec['previous'] + '-tests.xml')
        previous, _ = cases(read(previous_path))
        expected_ids = {(spec['class_mapping'].get(classname, classname), name) for classname, name in previous}
        assert len(expected_ids) == len(previous) == spec['count'] and set(keyed) == expected_ids
        gates[scope] = {'guard_id': spec['guard'], 'command': expected_command,
            'passed': spec['count'], 'failed': 0, 'errors': 0, 'skipped': 0,
            'junit_seconds': seconds, 'outer_seconds': guard['elapsed_seconds'],
            'peak_process_tree_rss_mib': guard['peak_process_tree_rss_mib'],
            'minimum_sampled_available_memory_mib': guard['minimum_sampled_available_memory_mib'],
            'source114_matches': True, 'reported_source_inventory_unchanged': True,
            'staged_core_plugin_selected': False,
            'case_counts_by_class': dict(sorted(Counter(name[0] for name in keyed).items())),
            'case_identity_comparison': {'predecessor': previous_path.relative_to(ROOT).as_posix(),
                **pin(observed[previous_path]), 'only_declared_classpath_moves': spec['class_mapping'],
                'exact_names_and_parameters_retained': True},
            'source_freeze': {'path': (folder / 'SOURCE-FREEZE.json').relative_to(ROOT).as_posix(),
                **spec['freeze'], 'checked_rows': sum(len(freeze[k]) for k in categories)},
            'raw_records': {'.runtime/cloud-reports/' + prefix + '-' + role: pin(raw) for role, raw in buffers.items()}}

    result = {'schema': 'independent-integrated-arabic-focused-qualification-v1',
        'status': 'literal_integrated_78_and_63_qualified',
        'capture': {'path': capture_path.relative_to(ROOT).as_posix(), **pin(capture_raw),
                    'byte_rows_verified': 244, 'physical_scope': 'Original Windows capture; not a fresh cloud physical capture'},
        'gates': gates, 'production_source_count': 114, 'permanent_test_count': 125,
        'scope': 'Actual integrated canonical-core software gates. Arabic/Spleeter fixture startup policies remain explicit cheap-worker controls. Focused evidence uses unchanged synthetic-report/publication fixtures plus separately selected real DSP tests. No language/music/model quality, new public20, exact-commit GitHub CI or merge acceptance claim.'}
    for path, raw in observed.items():
        assert path.read_bytes() == raw, str(path)
    payload = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    output = HERE / 'QUALIFIED.json'
    with output.open('xb') as stream:
        stream.write(payload)
    assert output.read_bytes() == payload
    print(json.dumps({'status': result['status'], 'qualified': pin(payload),
                      'arabic_passed': 78, 'focused_passed': 63, 'imports_and_numerical_runs': 0}))


if __name__ == '__main__':
    main()
