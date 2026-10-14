"""Root-only metadata activation after literal source-unchanged complete63.

Publishes ADMISSION.json and a separately pinned integrate_admitted_once.py.
Never edits production, original tests, inactive helper or a prior receipt.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STAGE = ROOT / 'development/ci-repair-current-fixtures-candidate'
CONTRACT = ROOT / 'development/ci-current-selector-contract-successor'
STAGE_FREEZE = {'bytes': 42349, 'sha256': 'bb3fe32f1230db0f422820829e78f5809cbaa5930e96dd4b44415094b914afcf'}
CONTRACT_FREEZE = {'bytes': 45212, 'sha256': 'bd9a138ca3d6459af8f37e9e60004a950ce125cb50803fcbf4a4fce6a803f666'}
PERMANENT = {'bytes': 3902, 'sha256': '475711349dd43fa3deaf4bb54e91a02e5d1d18567ad39588f166d48cf48b98e4'}
SELECTED = [
    'development/technique-integration-candidate/test_parent_publication.py',
    'development/ci-current-selector-contract-successor/test_public_selection.py',
    'development/technique-integration-candidate/test_real_selection_render.py',
    'development/recurrence-parent-candidate/test_parent_recurrence.py',
    'tests/test_paired_word_overlap.py', 'tests/test_hdemucs_admission.py',
    'development/ci-repair-current-fixtures-candidate/test_selector_authority.py']


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(data):
    return (json.dumps(data, indent=2, allow_nan=False) + '\n').encode()


def write_new(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise ValueError('Exclusive metadata publication differs.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', action='store_true')
    for role in ('guard', 'xml', 'stdout', 'stderr'):
        ap.add_argument('--' + role + '-path', required=True)
        ap.add_argument('--' + role + '-sha256', required=True)
    args = ap.parse_args()
    if not args.build or pin(STAGE / 'SOURCE-FREEZE.json') != STAGE_FREEZE or pin(CONTRACT / 'SOURCE-FREEZE.json') != CONTRACT_FREEZE:
        raise ValueError('Explicit activation of exact reviewed staged/contract epochs required.')
    authorities = {}
    stage = json.loads((STAGE / 'SOURCE-FREEZE.json').read_bytes())
    for folder, data in ((STAGE, stage), (CONTRACT, json.loads((CONTRACT / 'SOURCE-FREEZE.json').read_bytes()))):
        for name, row in data['external'].items():
            if name in authorities and authorities[name] != row:
                raise ValueError('Conflicting immutable source authority: ' + name)
            authorities[name] = row
        for name, row in data['owned'].items():
            authorities[(folder / name).relative_to(ROOT).as_posix()] = row
        authorities[(folder / 'SOURCE-FREEZE.json').relative_to(ROOT).as_posix()] = pin(folder / 'SOURCE-FREEZE.json')
    roles = {}
    for role in ('guard', 'xml', 'stdout', 'stderr'):
        name = getattr(args, role + '_path')
        path = ROOT / name
        if path.resolve() != path or not path.is_relative_to(ROOT / '.runtime/cloud-reports'):
            raise ValueError('Actual gate buffer must be an explicit original cloud-reports copy.')
        row = pin(path)
        if row['sha256'] != getattr(args, role + '_sha256'):
            raise ValueError('Literal actual gate pin differs: ' + role)
        roles[role] = name
        authorities[name] = row
    for name, row in authorities.items():
        if pin(ROOT / name) != row:
            raise ValueError('Original staged/production authority changed: ' + name)
    guard = json.loads((ROOT / roles['guard']).read_bytes())
    suites = list(ET.fromstring((ROOT / roles['xml']).read_bytes()).iter('testsuite'))
    source = {name: row for name, row in stage['external'].items() if name.startswith('src/djai/')}
    tests = {name: row for name, row in stage['external'].items() if name.startswith('tests/') and name.endswith('.py')}
    prefix = '/workspaces/djai-engine/'
    launch = guard.get('source_hashes_at_launch', {})
    command = guard.get('command', [])
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True
            or guard.get('stdout_sha256') != authorities[roles['stdout']]['sha256']
            or guard.get('stderr_sha256') != authorities[roles['stderr']]['sha256']
            or guard.get('limits') != {'process_tree_mib': 3072, 'available_floor_mib': 256,
                                      'deadline_seconds': 600, 'minimum_launch_mib': 1536}
            or len(launch) != 114 or any(not name.startswith(prefix) for name in launch)
            or {name[len(prefix):]: value for name, value in launch.items()} != {name: row['sha256'] for name, row in source.items()}
            or len(tests) != 124 or sum(int(s.attrib['tests']) for s in suites) != 63
            or any(int(s.attrib[key]) for s in suites for key in ('failures', 'errors', 'skipped'))
            or command[1:8] != ['-B', '-m', 'pytest', '-q', '--import-mode=importlib', '-p', 'ci_core_plugin']
            or command[-len(SELECTED):] != SELECTED):
        raise ValueError('Exact original114 complete63 scope and authentic streams required.')
    permanent = HERE / 'test_selector_word_authority.py'
    if pin(permanent) != PERMANENT:
        raise ValueError('Reviewed permanent4 adaptation changed.')
    authorities[permanent.relative_to(ROOT).as_posix()] = PERMANENT
    before = ast.parse((STAGE / 'test_selector_authority.py').read_bytes())
    after = ast.parse(permanent.read_bytes())
    functions = lambda tree: {node.name: ast.dump(node, include_attributes=False) for node in tree.body
                              if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    if functions(before) != functions(after):
        raise ValueError('Original authority test function/assertion AST changed.')
    inactive = (HERE / 'integrate_once.py').read_bytes()
    marker = b'ADMISSION_SHA256 = None'
    if inactive.count(marker) != 1:
        raise ValueError('Exact inactive helper configuration not present.')
    admission = {'schema': 'actual63_exact_selector_integration_admission-v1',
        'status': 'actual63_passed_integration_pending', 'selected_cases': 63,
        'actual_gate': {'guard_path': roles['guard'], 'xml_path': roles['xml'],
                       'command': command, 'source_root': prefix.rstrip('/')},
        'authorities': authorities, 'original_source': source, 'original_tests': tests,
        'candidate_path': (STAGE / 'mix_job.py').relative_to(ROOT).as_posix(),
        'initial_test_path': (STAGE / 'test_selector_authority.py').relative_to(ROOT).as_posix(),
        'initial_test': pin(STAGE / 'test_selector_authority.py'), 'permanent_test': PERMANENT,
        'inactive_helper': pin(HERE / 'integrate_once.py'),
        'scope': 'Root-only exact two-file integration; no integrated runtime/full/effects/public/CI claim.'}
    raw = encoded(admission)
    digest = hashlib.sha256(raw).hexdigest()
    active = inactive.replace(marker, ('ADMISSION_SHA256 = ' + repr(digest)).encode())
    old_tree, new_tree = ast.parse(inactive), ast.parse(active)
    differences = [i for i, (a, b) in enumerate(zip(old_tree.body, new_tree.body))
                   if ast.dump(a, include_attributes=False) != ast.dump(b, include_attributes=False)]
    if len(old_tree.body) != len(new_tree.body) or len(differences) != 1:
        raise ValueError('Only admission scalar activation is allowed.')
    for name, row in authorities.items():
        if pin(ROOT / name) != row:
            raise ValueError('Admitted authority changed during builder execution: ' + name)
    write_new(HERE / 'ADMISSION.json', raw)
    write_new(HERE / 'integrate_admitted_once.py', active)
    write_new(HERE / 'ACTIVATION.json', encoded({'status': 'metadata_activation_only_root_integration_not_run',
        'admission': pin(HERE / 'ADMISSION.json'), 'active_helper': pin(HERE / 'integrate_admitted_once.py'),
        'original_inactive_helper_unchanged': pin(HERE / 'integrate_once.py')}))
    print(json.dumps({'admission': pin(HERE / 'ADMISSION.json'),
                      'active_helper': pin(HERE / 'integrate_admitted_once.py'),
                      'production_mutated': False}))


if __name__ == '__main__':
    main()
