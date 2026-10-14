"""Root-only one-use metadata association after the reviewed commit exists.

No workflow installation, Git mutation, network, tests or project imports.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / 'development/adjacent-set-ci-qualification-candidate/activation_preparation'
SUCCESSOR = ROOT / '.runtime/adjacent-set-ci-activation-shape-successor/SOURCE-FREEZE.json'
MAX_FILE = 2 * 1024**2
STARTED = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def deadline():
    require(time.monotonic() - STARTED < 300, 'Metadata association exceeded its declared300-second allowance.')


def location(name):
    require(isinstance(name, str) and not PurePosixPath(name).is_absolute()
            and '..' not in PurePosixPath(name).parts and '\\' not in name
            and PurePosixPath(name).as_posix() == name, 'Unsafe metadata authority path.')
    return ROOT / name


def parents(path):
    rows = []
    for parent in path.parents:
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 1024,
                'Linked or replaced metadata ancestor.')
        rows.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return tuple(rows)


def stamp(path):
    ancestry = parents(path)
    value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
            and not getattr(value, 'st_file_attributes', 0) & 1024
            and value.st_size <= MAX_FILE, 'Expected one bounded original metadata/source leaf.')
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns, ancestry)


def read(path, ref=None):
    deadline()
    original = stamp(path)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        # Windows fstat/lstat ctime can differ. Preserve both full pathname
        # stamps; omit ctime only in the FD-versus-path association.
        require((opened.st_dev, opened.st_ino, opened.st_mode, opened.st_nlink,
                 opened.st_size, opened.st_mtime_ns) == original[:6],
                'Read FD differs from the original pathname leaf.')
        raw = stream.read(MAX_FILE + 1)
    require(len(raw) <= MAX_FILE and stamp(path) == original, 'Original metadata/source changed during read.')
    identity = {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest()}
    if ref is not None:
        require(identity == ref, 'Pinned original metadata/source bytes differ.')
    return raw, original, identity


def reprove(retained):
    for path, (raw, original, _) in retained.items():
        now = read(path)
        require(now[0] == raw and now[1] == original, 'Original source or metadata proof was rebased.')


def git(*arguments):
    deadline()
    remaining = 300 - (time.monotonic() - STARTED)
    value = subprocess.run(['git', *arguments], cwd=ROOT, capture_output=True,
                           timeout=min(30, remaining), check=False, shell=False)
    require(value.returncode == 0 and len(value.stdout) <= MAX_FILE, 'Read-only Git authority lookup failed.')
    return value.stdout


def publish(path, raw):
    deadline()
    ancestry = parents(path)
    descriptor = None
    owner = None
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        value = os.fstat(descriptor)
        owner = (value.st_dev, value.st_ino, value.st_mode, value.st_nlink)
        require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
                and parents(path) == ancestry, 'Exclusive publication FD or original ancestors changed.')
        with os.fdopen(descriptor, 'wb') as stream:
            descriptor = None
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        held = read(path)
        require(held[0] == raw and held[1][:4] == owner and held[1][-1] == ancestry,
                'Original owned publication changed during readback.')
        return held
    except BaseException:
        try:
            now = stamp(path)
            if owner is not None and now[:4] == owner and now[-1] == ancestry:
                path.unlink()
        except (OSError, ValueError):
            pass
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def membership(freeze):
    require(sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'src/djai').glob('*.py')) == freeze['source_members']
            and sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'tests').rglob('*.py')) == freeze['permanent_test_members'],
            'Current full114/125 membership differs.')


def main():
    global STARTED
    STARTED = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--associate', action='store_true', required=True)
    parser.add_argument('--expected-sha', required=True)
    parser.add_argument('--preparation-sha256', required=True)
    parser.add_argument('--successor-sha256', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.expected_sha)
            and re.fullmatch('[0-9a-f]{64}', args.preparation_sha256)
            and re.fullmatch('[0-9a-f]{64}', args.successor_sha256), 'Fixed full identity required.')
    retained = {}

    def hold(ref):
        path = location(ref['path'])
        actual = read(path, ref)
        if path in retained:
            require(retained[path] == actual, 'Contradictory or changed original identity.')
        else:
            retained[path] = actual
        return actual[0]

    successor = read(SUCCESSOR)
    require(successor[2]['sha256'] == args.successor_sha256,
            'Reviewed metadata-shape successor identity differs.')
    retained[SUCCESSOR] = successor
    successor_manifest = json.loads(successor[0])
    require(successor_manifest['schema'] == 'adjacent-ci-activation-metadata-shape-successor-v1',
            'Wrong metadata-shape successor schema.')
    for ref in successor_manifest['files'] + successor_manifest['external_files']:
        hold(ref)

    preparation_path = HERE / 'SOURCE-PREPARATION-FREEZE.json'
    preparation = read(preparation_path)
    require(preparation[2]['sha256'] == args.preparation_sha256, 'Reviewed preparation identity differs.')
    retained[preparation_path] = preparation
    declared = json.loads(preparation[0])
    require(declared['schema'] == 'adjacent-ci-activation-source-preparation-v1', 'Wrong preparation schema.')
    for ref in declared['files'] + declared['external_files']:
        hold(ref)
    require(Path(__file__).resolve() in retained, 'Original association script is not admitted.')
    contract = json.loads(retained[HERE / 'CONTRACT.json'][0])
    require(contract['schema'] == 'adjacent-ci-two-workflow-activation-contract-v1'
            and contract['deadline_seconds'] == 300, 'Fixed activation contract differs.')
    freeze = json.loads(hold(contract['original_qualification_freeze']))
    require(len(freeze['files']) == 30 and len(freeze['external_files']) == 490,
            'Original reviewed520 declaration differs.')
    for ref in freeze['files'] + freeze['external_files']:
        hold(ref)
    qualification = json.loads(hold(contract['actual_software53_qualification']))
    policy = json.loads(retained[HERE.parent / 'POLICY.json'][0])
    expected_cases = policy['adjacent_software_controls']['case_ids']
    require(qualification['status'] == 'qualified_actual_software53_controls_only'
            and qualification['outcomes']['passed'] == 53
            and all(qualification['outcomes'][key] == 0 for key in ('failed', 'errors', 'skipped'))
            and len(expected_cases) == len(set(expected_cases)) == 53
            and set(qualification['outcomes']['case_ids']) == set(expected_cases)
            and qualification['qualification_source_freeze'] == contract['original_qualification_freeze'],
            'Original actual53 qualification does not bind this reviewed source selection.')
    for ref in qualification['records'].values():
        hold(ref)
    postreview = json.loads(hold(contract['actual_publication_postreview']))
    require(postreview['status'] == 'qualified_exact_bounded_metadata_publication'
            and postreview['registry'] == contract['publication_current_registry']
            and postreview['predecessor_literal_backup'] == contract['publication_predecessor_registry']
            and postreview['derived_manifest'] == contract['publication_derived_manifest']
            and postreview['registry_checks']['old1395_rows_values_and_order_exact'] is True
            and postreview['registry_checks']['current_rows'] == 1431,
            'Original qualified publication does not bind the declared registry buffers.')
    for key in ('publication_current_registry', 'publication_predecessor_registry', 'publication_derived_manifest'):
        hold(contract[key])
    records = qualification['records']
    guard = json.loads(retained[location(records['guard']['path'])][0])
    require(guard['status'] == 'complete' and guard['returncode'] == 0
            and guard['source_inventory_unchanged'] is True
            and guard['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072,
                                    'available_floor_mib': 256, 'minimum_launch_mib': 1536}
            and guard['command'][1:] == policy['adjacent_software_controls']['child_command_suffix'],
            'Original actual53 guard does not bind the declared command/caps.')
    expected_sources = {ref['path']: ref['sha256'] for ref in freeze['external_files']
                        if ref['path'].startswith('src/djai/') and ref['path'].endswith('.py')}
    observed_sources = {}
    for path, value in guard['source_hashes_at_launch'].items():
        normalized = path.replace('\\', '/')
        require('/src/djai/' in normalized, 'Original guard source path differs.')
        relative = 'src/djai/' + normalized.rsplit('/src/djai/', 1)[1]
        require(relative not in observed_sources, 'Original guard source membership is ambiguous.')
        observed_sources[relative] = value
    require(len(expected_sources) == 114 and observed_sources == expected_sources,
            'Original software guard does not bind current full114 source identities.')
    for name, maximum in [('elapsed_seconds', 600), ('peak_process_tree_rss_mib', 3072)]:
        value = guard[name]
        require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= maximum,
                'Original software guard exceeded its resource envelope.')
    available = guard['minimum_sampled_available_memory_mib']
    require(type(available) in (int, float) and math.isfinite(available) and available >= 256,
            'Original software guard crossed its memory floor.')
    for role in ('stdout', 'stderr'):
        require(hashlib.sha256(retained[location(records[role]['path'])][0]).hexdigest() == guard[role + '_sha256'],
                'Original software guard stream association differs.')
    xml = retained[location(records['junit']['path'])][0]
    require(b'<!DOCTYPE' not in xml and b'<!ENTITY' not in xml, 'JUnit entity declarations refused.')
    cases = list(ET.fromstring(xml).iter('testcase'))
    identities = [case.attrib['classname'] + '::' + case.attrib['name'] for case in cases]
    require(len(identities) == len(set(identities)) == 53 and set(identities) == set(expected_cases)
            and not any(case.find(tag) is not None for case in cases for tag in ('failure', 'error', 'skipped')),
            'Original actual53 JUnit differs from the required exact cases.')
    require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha,
            'Fresh commit differs from explicit expected SHA.')
    branch = git('branch', '--show-current').decode().strip()
    require(branch.startswith('codex/'), 'This parent association is restricted to the reviewed codex branch.')
    # The historical520 did not pin canonical workflow paths. Require all its
    # actual runtime publication rows to be committed at the fresh SHA.
    manifest = json.loads(hold(contract['publication_manifest']))
    committed_names = {ref['path'] for key in ('code_files', 'test_files', 'published_metadata', 'packet_files')
                       for ref in manifest[key]}
    committed_names |= {ref['path'] for ref in freeze['files']}
    committed_names |= {contract['original_qualification_freeze']['path'], contract['publication_manifest']['path']}
    committed_names |= {contract[key]['path'] for key in ('publication_current_registry', 'publication_predecessor_registry', 'publication_derived_manifest')}
    documents = []
    for name in contract['root_owned_document_paths']:
        require(name in ('PLAN.md', 'docs/ACTIVE-CHECKPOINT.md', 'docs/PROGRESS.md', 'docs/PRODUCT-ACCEPTANCE.md'), 'Unexpected root-owned document path.')
        path = location(name)
        retained[path] = read(path)
        committed_names.add(name)
        documents.append(retained[path][2])
    installations = []
    for item in contract['workflow_installations']:
        template_raw = hold(item['template'])
        hold(item['literal_predecessor_archive'])
        canonical = location(item['canonical_path'])
        current = read(canonical)
        require(current[0] == template_raw, 'Canonical workflow differs from reviewed template.')
        retained[canonical] = current
        committed_names.add(item['canonical_path'])
        installations.append({'canonical': current[2], 'template': item['template'],
                              'predecessor_archive': item['literal_predecessor_archive']})
    stage_plan = json.loads(retained[HERE / 'STAGE-PLAN.json'][0])
    stage_rows = stage_plan['rows']
    require(len(stage_rows) == len({ref['path'] for ref in stage_rows}) == 548,
            'Reviewed finite stage-source membership differs.')
    workflow_rows = {item['canonical_path']: item for item in contract['workflow_installations']}
    for ref in stage_rows:
        core_ref = {key: ref[key] for key in ('path', 'bytes', 'sha256')}
        if ref['path'] in workflow_rows:
            item = workflow_rows[ref['path']]
            require(set(ref) == {'path', 'bytes', 'sha256', 'source_template'}
                    and ref['source_template'] == item['template']['path']
                    and ref['bytes'] == item['template']['bytes']
                    and ref['sha256'] == item['template']['sha256'],
                    'Canonical stage metadata does not bind its reviewed workflow template.')
        else:
            require(set(ref) == {'path', 'bytes', 'sha256'},
                    'Unexpected noncanonical stage metadata fields.')
        hold(core_ref)
        committed_names.add(ref['path'])
    for name in sorted(committed_names):
        path = location(name)
        require(path in retained and git('show', args.expected_sha + ':' + name) == retained[path][0],
                'Required working runtime/qualification authority differs from fresh commit: ' + name)
    membership(freeze)
    reprove(retained)
    destination = location(contract['association_output'])
    reserved = location(contract['reservation'])
    require(not os.path.lexists(destination) and not os.path.lexists(reserved), 'Original one-use association leaves must be absent.')
    reservation = publish(reserved, encoded({'schema': 'adjacent-ci-workflow-association-reservation-v1',
                                           'expected_sha': args.expected_sha, 'output': contract['association_output'],
                                           'scope': 'One use; no workflow/Git/CI mutation or inference.'}))
    retained[reserved] = reservation
    body = {'schema': 'adjacent-ci-installed-committed-workflow-association-v1',
            'status': 'reviewed_templates_committed_actual_ci_pending', 'head_sha': args.expected_sha,
            'branch': branch, 'workflow_installations': installations,
            'qualification_source_freeze': contract['original_qualification_freeze'],
            'actual_software53_qualification': contract['actual_software53_qualification'],
            'actual_publication_postreview': contract['actual_publication_postreview'],
            'publication_current_registry': contract['publication_current_registry'],
            'publication_predecessor_registry': contract['publication_predecessor_registry'],
            'publication_derived_manifest': contract['publication_derived_manifest'],
            'committed_root_owned_document_snapshots': documents,
            'committed_authority_count': len(committed_names), 'source_count': 114, 'permanent_test_count': 125,
            'preparation': preparation[2], 'metadata_shape_successor': successor[2],
            'elapsed_seconds_before_publication': time.monotonic() - STARTED,
            'claims_excluded': contract['claims_excluded'],
            'no_workflow_source_git_api_ci_or_registry_mutation': True}
    owned = publish(destination, encoded(body))
    retained[destination] = owned
    try:
        require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha
                and git('branch', '--show-current').decode().strip() == branch, 'Commit/branch changed after association.')
        membership(freeze)
        reprove(retained)
        print(json.dumps({'status': body['status'], 'expected_sha': args.expected_sha,
                          'association': owned[2], 'ci_qualified': False}, sort_keys=True))
    except BaseException:
        try:
            now = stamp(destination)
            if now[:4] == owned[1][:4] and now[-1] == owned[1][-1]:
                destination.unlink()
        except (OSError, ValueError):
            pass
        raise


if __name__ == '__main__':
    main()
