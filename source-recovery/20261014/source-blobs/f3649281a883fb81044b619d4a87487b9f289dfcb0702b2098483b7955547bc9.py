"""Inactive, stdlib-only source publication and literal CI replay admission.

Never runs pytest, a model, a renderer, pip, apt, Docker, Git mutations or merges.
Historical receipt bodies remain literal; physical proofs below are NEW local
proofs for this replay, not reconstructed proofs of the historical executions.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAX_FILE = 16 * 1024 * 1024
LIMITS = {'deadline_seconds': 600, 'process_tree_mib': 3072,
          'available_floor_mib': 256, 'minimum_launch_mib': 1536}


def require(value, message):
    if not value:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def decode(raw):
    def invalid(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    return json.loads(raw, parse_constant=invalid)


def identity(row):
    require(isinstance(row, dict) and set(('path', 'bytes', 'sha256')) <= set(row),
            'Missing original identity fields.')
    require(isinstance(row['path'], str) and type(row['bytes']) is int
            and 0 <= row['bytes'] <= MAX_FILE
            and isinstance(row['sha256'], str)
            and re.fullmatch('[0-9a-f]{64}', row['sha256']), 'Invalid original identity.')
    return {key: row[key] for key in ('path', 'bytes', 'sha256')}


def unique_rows(rows):
    """Reject contradictory original declarations before opening any leaf."""
    found = {}
    for row in rows:
        key = identity(row)['path']
        if key in found:
            require(encoded(found[key]) == encoded(row), 'Contradictory original declarations: ' + key)
        else:
            found[key] = row
    return [found[key] for key in sorted(found)]


def relative(root, spelling):
    value = PurePosixPath(spelling)
    require(isinstance(spelling, str) and spelling == value.as_posix()
            and not value.is_absolute() and value.parts and '..' not in value.parts
            and '\\' not in spelling and ':' not in spelling, 'Unsafe relative authority path.')
    path = root.joinpath(*value.parts)
    require(path.is_absolute() and path.resolve() == path, 'Aliased authority path.')
    return path


def parents(path):
    rows = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not parent.is_symlink()
                and not getattr(item, 'st_file_attributes', 0) & 0x400,
                'Linked authority ancestor.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)


def physical(path):
    require(path.is_absolute() and path.resolve() == path, 'Aliased authority leaf.')
    item = path.lstat()
    require(stat.S_ISREG(item.st_mode) and item.st_nlink == 1
            and not path.is_symlink() and not getattr(item, 'st_file_attributes', 0) & 0x400,
            'Authority is not a single-link regular leaf.')
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns, parents(path))


def read_original(path, expected):
    expected = identity(expected)
    before = physical(path)
    require(before[4] == expected['bytes'] <= MAX_FILE, 'Original authority size differs.')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        require((first.st_dev, first.st_ino, first.st_mode, first.st_nlink,
                 first.st_size, first.st_mtime_ns) == before[:6], 'Original descriptor differs.')
        raw = stream.read(expected['bytes'] + 1)
        final = os.fstat(stream.fileno())
        require((final.st_dev, final.st_ino, final.st_mode, final.st_nlink,
                 final.st_size, final.st_mtime_ns) == before[:6], 'Original descriptor changed.')
    require(len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256']
            and physical(path) == before, 'Original bytes or physical authority changed.')
    return raw, {'path': str(path), 'bytes': expected['bytes'],
                 'sha256': expected['sha256'], 'physical': before}


def reprove(proofs):
    for row in unique_rows(proofs):
        _, now = read_original(Path(row['path']), row)
        require(encoded(now['physical']) == encoded(row['physical']), 'Original local epoch changed.')


def capture(path):
    """Capture the first bounded original body, before parsing newly emitted data."""
    before = physical(path)
    require(before[4] <= MAX_FILE, 'New metadata exceeds bounded original size.')
    with path.open('rb') as stream:
        item = os.fstat(stream.fileno())
        require((item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                 item.st_size, item.st_mtime_ns) == before[:6], 'Capture descriptor differs.')
        raw = stream.read(before[4] + 1)
    require(len(raw) == before[4] and physical(path) == before, 'Capture original changed.')
    return raw, {'path': str(path), 'bytes': len(raw),
                 'sha256': hashlib.sha256(raw).hexdigest(), 'physical': before}


def write_exclusive(path, raw):
    """Reserve and associate the original descriptor before write/readback."""
    require(len(raw) <= MAX_FILE, 'Publication exceeds its bounded size.')
    path.parent.mkdir(parents=True, exist_ok=True)
    ancestors = parents(path)
    owner = None
    try:
        with path.open('xb') as stream:
            item = os.fstat(stream.fileno())
            owner = (item.st_dev, item.st_ino, item.st_mode, item.st_nlink)
            require(owner[3] == 1 and stat.S_ISREG(owner[2]), 'Publication descriptor differs.')
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        row = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        _, proof = read_original(path, row)
        require(proof['physical'][:4] == owner and proof['physical'][-1] == ancestors,
                'Publication association changed.')
        return proof
    except BaseException:
        if owner is not None:
            try:
                now = physical(path)
                if now[:4] == owner and now[-1] == ancestors:
                    path.unlink()
            except (OSError, ValueError):
                pass
        raise


def replay(root, recipe):
    """Literal identity replay; no overwrite or historical physical-field edits."""
    rows = unique_rows(recipe)
    originals = []
    material = []
    for row in rows:
        source = relative(root, row['publication_path'])
        raw, proof = read_original(source, {**identity(row), 'path': str(source)})
        originals.append(proof)
        destination = relative(root, row['path'])
        require(row['path'].startswith('.runtime/'), 'Replay target is outside fixed metadata namespace.')
        material.append((destination, raw, row))
    reprove(originals)
    emitted = []
    for destination, raw, row in material:
        if os.path.lexists(destination):
            # An exact existing occurrence is captured as a fresh original local
            # proof; a changed old occurrence is refused, never overwritten.
            _, proof = read_original(destination, {**identity(row), 'path': str(destination)})
        else:
            proof = write_exclusive(destination, raw)
        emitted.append(proof)
    reprove(originals + emitted)
    return originals, emitted


def snapshot(root, rows):
    proofs = []
    for row in unique_rows(rows):
        path = relative(root, row['path'])
        _, proof = read_original(path, {**identity(row), 'path': str(path)})
        proofs.append(proof)
    return proofs


def git(root, *arguments):
    value = subprocess.run(['git', '-C', str(root), *arguments], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    require(len(value.stdout) <= MAX_FILE, 'Git read exceeds bounded output.')
    return value.stdout


def committed(root, rows, expected_sha):
    require(re.fullmatch('[0-9a-f]{40}', expected_sha) is not None, 'Exact commit SHA required.')
    require(git(root, 'rev-parse', 'HEAD').decode().strip() == expected_sha, 'Checkout SHA differs.')
    for row in unique_rows(rows):
        raw = git(root, 'show', expected_sha + ':' + row['path'])
        require(len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'],
                'Published blob differs: ' + row['path'])


def native_backend(expected):
    release = Path('/etc/os-release').read_text(encoding='utf-8')
    require('ID=debian\n' in release and 'VERSION_ID="12"' in release,
            'This fixed backend admission requires Debian12.')
    require(os.uname().machine == 'x86_64', 'This fixed backend requires amd64.')
    raw, proof = read_original(Path(expected['path']), expected)
    del raw
    records = []
    for flag, field, code in [('--version', 'version', 0), ('--help', 'help', 2)]:
        completed = subprocess.run([expected['path'], flag], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=10, check=False)
        require(completed.returncode == code and not completed.stdout
                and len(completed.stderr) == expected[field]['bytes']
                and hashlib.sha256(completed.stderr).hexdigest() == expected[field]['sha256'],
                'Native version/help observation differs.')
        records.append({'argv': [expected['path'], flag], 'returncode': code,
                        'stdout_sha256': hashlib.sha256(completed.stdout).hexdigest(),
                        'stderr_sha256': hashlib.sha256(completed.stderr).hexdigest()})
    reprove([proof])
    return proof, {'platform': 'Debian12-amd64', 'os_release': release, 'observations': records}


CURRENT_CLOSURE_COUNT = None  # Root fixes literal final count after source rows are held.
CURRENT_CODE_FILES_COUNT = None  # Pending exact current manifest; never dynamic acceptance.
HISTORICAL_MANIFEST = {
    "path": "development/adjacent-set-ci-admission-candidate/PUBLICATION-MANIFEST.json",
    "bytes": 199999, "sha256": "204175ba381ddcb8799fc83f76765823d84d9e038dcb0e6ffaf759e14490c907"}
SCOPED_COUNTS = {"library_sixteen": 16, "library_twenty": 1, "process_six": 6, "process_twenty": 1}


def packet(root, manifest_sha):
    path = root/'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
    require(re.fullmatch('[0-9a-f]{64}', manifest_sha) is not None, 'Manifest SHA required.')
    # Size is bounded BEFORE reading; caller fixes digest independently.
    row = {'path': str(path), 'bytes': path.lstat().st_size, 'sha256': manifest_sha}
    raw, proof = read_original(path, row)
    value = decode(raw)
    require(type(CURRENT_CLOSURE_COUNT) is int and type(CURRENT_CODE_FILES_COUNT) is int
            and CURRENT_CLOSURE_COUNT > 0 and CURRENT_CODE_FILES_COUNT > 0,
            'Final current-source declaration is not held.')
    require(value['schema'] == 'pyin-current-source-adjacent-ci-publication-v1'
            and value['status'] == 'reviewed_current_source_only_not_executed'
            and value['current_closure_count'] == len(value['current_closure']) == CURRENT_CLOSURE_COUNT
            and len(value['code_files']) == CURRENT_CODE_FILES_COUNT
            and len(value['literal_metadata']) == 22
            and value['historical_manifest_reference'] == HISTORICAL_MANIFEST,
            'Explicit current source publication differs.')
    old_path = relative(root, HISTORICAL_MANIFEST['path'])
    old_raw, historical_proof = read_original(old_path, {**HISTORICAL_MANIFEST, 'path': str(old_path)})
    old = decode(old_raw)
    require(old['schema'] == 'adjacent-set-portable-ci-publication-v1'
            and old['original_closure_count'] == 341
            and value['historical_original_closure'] == old['original_closure']
            and value['historical_original_closure_count'] == 341
            and value['literal_metadata'] == old['literal_metadata']
            and value['replay_targets'] == old['replay_targets']
            and value['native_backend'] == old['native_backend'],
            'Historical literal metadata/native predicates changed.')
    require(len(value['production_members']) == len(set(value['production_members'])) == 116
            and len(value['permanent_test_members']) == len(set(value['permanent_test_members'])) == 126,
            'Current116/126 exact membership declaration differs.')
    require(sorted(row['path'] for row in value['code_files'] if row['path'].startswith('src/djai/')
                   and row['path'].endswith('.py')) == value['production_members']
            and sorted(row['path'] for row in value['test_files']) == value['permanent_test_members'],
            'Current declared code/test rows omit membership.')
    current = {row['path']: identity(row) for row in unique_rows(value['current_closure'])}
    for row in value['code_files'] + value['test_files'] + value['published_metadata'] + value['packet_files']:
        require(current.get(row['path']) == identity(row), 'Required current authority omitted from full closure.')
    require(set(value['scopes']) == set(SCOPED_COUNTS), 'Exact four current scopes differ.')
    for scope, count in SCOPED_COUNTS.items():
        selected = value['scopes'][scope]
        require(len(selected['case_ids']) == len(set(selected['case_ids'])) == count
                and len(selected['node_ids']) == len(set(selected['node_ids'])) == count,
                'Exact scoped cases/nodes differ.')
    reprove([proof, historical_proof])
    return value, proof, historical_proof


def membership(root, value):
    require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py'))
            == value['production_members'], 'Full production membership differs.')
    require(sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))
            == value['permanent_test_members'], 'Full permanent test membership differs.')


def prepare(root, manifest_sha, scope, expected_sha, output):
    require(str(root) == '/workspaces/djai-engine', 'Original absolute replay requires exact container root.')
    value, manifest_proof, historical_proof = packet(root, manifest_sha)
    scope_rows = value['scopes'][scope]
    manifest_row = {key: manifest_proof[key] for key in ('path', 'bytes', 'sha256')}
    manifest_row['path'] = Path(manifest_row['path']).relative_to(root).as_posix()
    committed(root, value['code_files'] + value['test_files'] + value['published_metadata'] + value['packet_files'] + [manifest_row], expected_sha)
    proofs = [manifest_proof, historical_proof] + snapshot(root, value['code_files'] + value['test_files'] + value['published_metadata'] + value['packet_files'])
    membership(root, value)
    native, observation = native_backend(value['native_backend'])
    require(shutil.disk_usage('/tmp').free >= 8 * 1024**3,
            'Existing scratch volume lacks the original eight-GiB preflight allowance.')
    sources, restored = replay(root, value['replay_targets'])
    proofs += [native] + sources + restored
    # Current authority is newly admitted; historical341 records are provenance only.
    proofs += snapshot(root, value['current_closure'])
    run_id = uuid.uuid4().hex
    argv = [str(root/'.venv/bin/python'), '-B', str(root/'scripts/run_guarded_check.py'),
            '--minimum-launch-mib', '1536', '--', str(root/'.venv/bin/python'), '-B',
            '-m', 'pytest', '-q', '--basetemp=/tmp/djai-adjacent-ci-' + scope + '-' + run_id]
    argv += scope_rows['node_ids']
    argv += ['--junitxml=verification/adjacent-' + scope + '-tests.xml']
    github = {'run_id': int(os.environ['GITHUB_RUN_ID']), 'run_attempt': int(os.environ['GITHUB_RUN_ATTEMPT']),
              'head_sha': os.environ['GITHUB_SHA'], 'repository': os.environ['GITHUB_REPOSITORY']}
    require(github['run_id'] > 0 and github['run_attempt'] > 0 and github['head_sha'] == expected_sha
            and github['repository'] == 'ahmadmhdnabilalzain-bot/djai-engine', 'Actual CI occurrence differs.')
    record = {'schema': 'adjacent-set-fresh-ci-admission-v1', 'status': 'source_admitted_not_executed',
              'github': github, 'manifest': manifest_row,
              'source_epoch': 'current116_source126_tests', 'historical_manifest': HISTORICAL_MANIFEST,
              'head_sha': expected_sha, 'scope': scope, 'expected_cases': scope_rows['case_ids'],
              'limits': LIMITS, 'command': argv, 'scratch_minimum_bytes': 8 * 1024**3,
              'environment': {'PYTHONPATH': 'src',
              'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2',
              'MKL_NUM_THREADS': '2'}, 'native': observation, 'original_local_proofs': unique_rows(proofs),
              'historical_physical_records': 'Literal provenance only; never treated as current filesystem stamps.',
              'qualification': 'No test pass or automatic musical/provider activation is inferred.'}
    membership(root, value)
    reprove(proofs)
    destination = relative(root, output)
    require(output.startswith('verification/'), 'Admission output must be a new verification leaf.')
    owner = write_exclusive(destination, encoded(record) + b'\n')
    try:
        require(git(root, 'rev-parse', 'HEAD').decode().strip() == expected_sha, 'Commit changed after admission.')
        membership(root, value)
        reprove(proofs + [owner])
    except BaseException:
        try:
            now = physical(destination)
            if now[:4] == owner['physical'][:4] and now[-1] == owner['physical'][-1]:
                destination.unlink()
        except (OSError, ValueError):
            pass
        raise
    return {'admission': {key: owner[key] for key in ('path', 'bytes', 'sha256')},
            'status': 'source_admitted_not_executed', 'command': argv}


def finish(root, manifest_sha, admission, admission_sha, guard, xml, output):
    """Associate actual terminal files; no invented completed or source verdict."""
    value, manifest_proof, historical_proof = packet(root, manifest_sha)
    location = relative(root, admission)
    raw, admission_proof = read_original(location, {'path': str(location),
        'bytes': location.lstat().st_size, 'sha256': admission_sha})
    admitted = decode(raw)
    require(admitted['schema'] == 'adjacent-set-fresh-ci-admission-v1'
            and admitted['status'] == 'source_admitted_not_executed'
            and admitted['limits'] == LIMITS
            and admitted['scope'] in value['scopes']
            and admitted.get('source_epoch') == 'current116_source126_tests'
            and admitted.get('historical_manifest') == HISTORICAL_MANIFEST, 'Wrong prepared admission.')
    require(admitted['github'] == {'run_id': int(os.environ['GITHUB_RUN_ID']),
        'run_attempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'head_sha': os.environ['GITHUB_SHA'],
        'repository': os.environ['GITHUB_REPOSITORY']}, 'CI occurrence changed after execution.')
    require(admitted['manifest']['sha256'] == manifest_sha, 'Prepared manifest differs.')
    proofs = admitted['original_local_proofs'] + [manifest_proof, historical_proof, admission_proof]
    membership(root, value)
    reprove(proofs)
    path = relative(root, guard)
    require(guard.startswith('.runtime/verification/guarded-') and path.name == 'result.json',
            'Expected one explicitly selected actual guard result.')
    raw, guard_proof = capture(path)
    actual = decode(raw)
    command = admitted['command']; child = command[command.index('--') + 1:]
    expected_sources = {str(root/row['path']): row['sha256'] for row in value['code_files']
                        if row['path'].startswith('src/djai/') and row['path'].endswith('.py')}
    require(actual['status'] == 'complete' and actual['returncode'] == 0
            and actual['source_inventory_unchanged'] is True and actual['limits'] == LIMITS
            and actual['command'] == child and actual['source_hashes_at_launch'] == expected_sources
            and actual['output_directory'] == str(path.parent), 'Actual guard did not complete the admitted source/command.')
    for key, maximum in [('elapsed_seconds', 600), ('peak_process_tree_rss_mib', 3072)]:
        measured = actual[key]
        require(type(measured) in (int, float) and math.isfinite(measured)
                and 0 <= measured <= maximum, 'Actual original resource observations exceed the envelope.')
    available = actual['minimum_sampled_available_memory_mib']
    require(type(available) in (int, float) and math.isfinite(available) and available >= 256,
            'Actual sampled available memory crossed the original floor.')
    proofs.append(guard_proof)
    records = {'guard': {key: guard_proof[key] for key in ('path', 'bytes', 'sha256')}}
    for role in ('stdout', 'stderr'):
        stream = path.parent/(role + '.txt')
        _, proof = read_original(stream, {'path': str(stream), 'bytes': stream.lstat().st_size,
                                         'sha256': actual[role + '_sha256']})
        proofs.append(proof)
        records[role] = {key: proof[key] for key in ('path', 'bytes', 'sha256')}
    xml_path = relative(root, xml)
    require('--junitxml=' + xml in child, 'JUnit path differs from admitted command.')
    body, xml_proof = capture(xml_path)
    require(b'<!DOCTYPE' not in body and b'<!ENTITY' not in body, 'JUnit cannot declare entities.')
    cases = list(ET.fromstring(body).iter('testcase'))
    ids = [case.attrib['classname'] + '::' + case.attrib['name'] for case in cases]
    expected = value['scopes'][admitted['scope']]['case_ids']
    require(len(ids) == len(set(ids)) == len(expected) and set(ids) == set(expected)
            and not any(case.find(tag) is not None for case in cases for tag in ('failure', 'error', 'skipped')),
            'Exact required adjacent cases did not all pass.')
    proofs.append(xml_proof)
    records['junit'] = {key: xml_proof[key] for key in ('path', 'bytes', 'sha256')}
    record = {'schema': 'adjacent-set-fresh-ci-terminal-association-v1', 'status': 'actual_selected_controls_passed',
              'github': admitted['github'], 'scope': admitted['scope'], 'case_ids': ids,
              'source_epoch': 'current116_source126_tests', 'historical_manifest': HISTORICAL_MANIFEST,
              'passed': len(ids), 'failures': 0, 'errors': 0, 'skips': 0, 'limits': LIMITS,
              'admission': {key: admission_proof[key] for key in ('path', 'bytes', 'sha256')},
              'manifest': admitted['manifest'], 'records': records,
              'command': actual['command'], 'source_hashes_at_launch': expected_sources,
              'elapsed_seconds': actual['elapsed_seconds'],
              'peak_process_tree_rss_mib': actual['peak_process_tree_rss_mib'],
              'minimum_sampled_available_memory_mib': available,
              'original_local_proofs': unique_rows(proofs),
              'scope_exclusions': ['Automatic musical eligibility, natural stem quality and default customer activation.']}
    require(git(root, 'rev-parse', 'HEAD').decode().strip() == admitted['github']['head_sha'], 'Commit changed.')
    membership(root, value)
    reprove(proofs)
    destination = relative(root, output)
    require(output.startswith('verification/'), 'Terminal association must use a new verification leaf.')
    owner = write_exclusive(destination, encoded(record) + b'\n')
    try:
        require(git(root, 'rev-parse', 'HEAD').decode().strip() == admitted['github']['head_sha'], 'Commit changed after association.')
        membership(root, value)
        reprove(proofs + [owner])
    except BaseException:
        try:
            now = physical(destination)
            if now[:4] == owner['physical'][:4] and now[-1] == owner['physical'][-1]:
                destination.unlink()
        except (OSError, ValueError):
            pass
        raise
    return {key: owner[key] for key in ('path', 'bytes', 'sha256')}


def export(root, manifest_sha, destination):
    """Future source-only export; caller owns committing/registry publication."""
    value, proof, historical_proof = packet(root, manifest_sha)
    target = relative(root, destination)
    require(target.is_relative_to(HERE) and target != HERE, 'Export must stay inside this owned candidate.')
    require(not os.path.lexists(target), 'Export destination must be new.')
    manifest_row = {key: proof[key] for key in ('path', 'bytes', 'sha256')}
    manifest_row['path'] = Path(manifest_row['path']).relative_to(root).as_posix()
    rows = unique_rows(value['code_files'] + value['test_files'] + value['published_metadata']
                       + value['packet_files'] + [manifest_row])
    originals = [proof, historical_proof] + snapshot(root, rows)
    target.mkdir(parents=True, exist_ok=False)
    written = []
    for row in rows:
        source = relative(root, row['path'])
        raw, retained = read_original(source, {**row, 'path': str(source)})
        originals.append(retained)
        written.append(write_exclusive(relative(target, row['path']), raw))
    reprove(originals + written)
    return {'status': 'literal_source_export_only', 'files': len(written),
            'destination': str(target), 'no_git_or_registry_mutation': True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest-sha256', required=True)
    commands = parser.add_subparsers(dest='action', required=True)
    admission = commands.add_parser('prepare')
    admission.add_argument('--scope', choices=('library_sixteen', 'library_twenty', 'process_six', 'process_twenty'), required=True)
    admission.add_argument('--expected-sha', required=True)
    admission.add_argument('--output', required=True)
    publication = commands.add_parser('export')
    publication.add_argument('--destination', required=True)
    association = commands.add_parser('finish')
    association.add_argument('--admission', required=True)
    association.add_argument('--admission-sha256', required=True)
    association.add_argument('--guard', required=True)
    association.add_argument('--xml', required=True)
    association.add_argument('--output', required=True)
    args = parser.parse_args()
    if args.action == 'prepare':
        result = prepare(ROOT, args.manifest_sha256, args.scope, args.expected_sha, args.output)
    elif args.action == 'export':
        result = export(ROOT, args.manifest_sha256, args.destination)
    else:
        result = finish(ROOT, args.manifest_sha256, args.admission, args.admission_sha256,
                        args.guard, args.xml, args.output)
    print(encoded(result).decode())


if __name__ == '__main__':
    main()
