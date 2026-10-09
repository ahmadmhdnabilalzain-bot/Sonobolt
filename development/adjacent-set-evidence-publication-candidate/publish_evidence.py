"""Inactive root-only, one-use publication of exact adjacent-set metadata.

No cloud calls, models, media, tests, Git, staging, pushing, CI or merging.
Uses the already peer-reviewed stdlib original-file/publication primitives.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import re
from types import SimpleNamespace
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HELPER = ROOT/'development/adjacent-set-ci-admission-candidate/prepare_ci.py'
HELPER_PIN = (23466, '3f18fc14afd43fe5bf42173ec6cc0e94068cbcbae5002dca3856443d20bb51d9')
REGISTRY = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
REGISTRY_PIN = (847404, '7a866164edd8443e7c4b1e65a6d6125897b6fef51190a88cb3c6251108061d44')
TARGET = ROOT/'evidence/cloud/2026-10-09/adjacent-set'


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


def snapshot(root, rows):
    proofs = []
    for row in unique_rows(rows):
        path = relative(root, row['path'])
        _, proof = read_original(path, {**identity(row), 'path': str(path)})
        proofs.append(proof)
    return proofs


def load_primitives():
    # Literal provenance only: never import or execute the original project module.
    _, proof = read_original(HELPER, {'path': str(HELPER),
        'bytes': HELPER_PIN[0], 'sha256': HELPER_PIN[1]})
    values = {name: globals()[name] for name in (
        'require', 'encoded', 'decode', 'relative', 'parents', 'physical', 'read_original',
        'reprove', 'write_exclusive', 'snapshot')}
    values['LIMITS'] = LIMITS
    return SimpleNamespace(**values), proof


def qualification(primitives, spec, retained):
    qbody, qproof = primitives.read_original(primitives.relative(ROOT, spec['qualification']['path']), spec['qualification'])
    retained.append(qproof)
    q = primitives.decode(qbody)
    primitives.require(q['schema'] == spec['qualification_schema'] and q['status'] == spec['qualification_status'],
                       'Original independent qualification differs.')
    values = {}
    for role, row in spec['records'].items():
        body, proof = primitives.read_original(primitives.relative(ROOT, row['path']), row)
        retained.append(proof); values[role] = body
    guard = primitives.decode(values['guard'])
    primitives.require(guard['status'] == 'complete' and guard['returncode'] == 0
        and guard['source_inventory_unchanged'] is True and guard['limits'] == primitives.LIMITS
        and guard['output_directory'].endswith('/guarded-' + spec['guard_id'])
        and guard['source_hashes_at_launch'] == spec['original_source_hashes']
        and guard['command'] == spec['original_command'], 'Qualified actual guard/command/source differs.')
    for role in ('stdout', 'stderr'):
        primitives.require(hashlib.sha256(values[role]).hexdigest() == guard[role + '_sha256'],
                           'Original stream association differs.')
    cases = list(ET.fromstring(values['junit']).iter('testcase'))
    names = [case.attrib['classname'] + '::' + case.attrib['name'] for case in cases]
    primitives.require(len(names) == len(set(names)) == len(spec['case_ids'])
        and set(names) == set(spec['case_ids'])
        and not any(case.find(tag) is not None for case in cases for tag in ('failure', 'error', 'skipped')),
        'Original selected JUnit identities/outcomes differ.')
    primitives.require(q['guard_id'] == spec['guard_id'], 'Independent qualification belongs to another guard.')
    return {'scope': spec['scope'], 'guard_id': spec['guard_id'], 'passed': len(names),
            'failures': 0, 'errors': 0, 'skips': 0, 'case_ids': names,
            'limits': guard['limits'], 'elapsed_seconds': guard['elapsed_seconds'],
            'peak_process_tree_rss_mib': guard['peak_process_tree_rss_mib'],
            'original_command': guard['command'], 'source_freeze': spec['source_freeze'],
            'original_qualification': spec['qualification'], 'original_records': spec['records'],
            'evidence_records': spec['evidence_records'],
            'scope_limits': spec['scope_limits']}


def execute(proposal_sha):
    p, helper_proof = load_primitives()
    source = HERE/'PUBLICATION-PLAN.json'
    p.require(isinstance(proposal_sha, str) and len(proposal_sha) == 64, 'Original publication plan SHA required.')
    body, plan_proof = p.read_original(source, {'path': str(source), 'bytes': source.lstat().st_size,
                                               'sha256': proposal_sha})
    plan = p.decode(body)
    p.require(plan['schema'] == 'adjacent-set-root-only-evidence-publication-v1'
        and plan['registry_predecessor'] == {'path': 'evidence/cloud/2026-10-07/RECEIPTS.json',
            'bytes': REGISTRY_PIN[0], 'sha256': REGISTRY_PIN[1]}
        and len(plan['literal_metadata']) == 27 and len(plan['qualified_scopes']) == 4,
        'Fixed publication plan differs.')
    retained = [helper_proof, plan_proof]
    _, own_proof = p.read_original(Path(__file__).resolve(), plan['helper_reference'])
    retained.append(own_proof)
    registry_body, registry_proof = p.read_original(REGISTRY,
        {'path': str(REGISTRY), 'bytes': REGISTRY_PIN[0], 'sha256': REGISTRY_PIN[1]})
    retained.append(registry_proof)
    registry = p.decode(registry_body)
    p.require(len(registry['files']) == 1395, 'Original registry row count differs.')
    predecessors = list(registry['files'])
    # All expected source and receipt declarations are proved before writes.
    retained += p.snapshot(ROOT, plan['source_allowlist'])
    payloads = []
    for item in plan['literal_metadata'] + plan['supplemental_documents']:
        raw, proof = p.read_original(p.relative(ROOT, item['source']['path']), item['source'])
        retained.append(proof)
        payloads.append((item, raw))
    scopes = [qualification(p, row, retained) for row in plan['qualified_scopes']]
    p.require([row['scope'] for row in scopes] == ['library_sixteen', 'library_twenty', 'process_six', 'process_twenty'],
              'Four distinct qualified executions are required.')
    p.require(len({row['guard_id'] for row in scopes}) == 4, 'Separate execution scopes cannot reuse a guard.')
    p.reprove(retained)
    p.require(not os.path.lexists(TARGET), 'One-use evidence target already exists; do not replay.')
    # Reservation before copies makes failure non-replayable. Original sources
    # and predecessor registry survive; partial literals remain explicit history.
    target_parents = p.parents(TARGET)
    TARGET.mkdir(parents=True, exist_ok=False)
    target_item = TARGET.lstat()
    target_owner = (target_item.st_dev, target_item.st_ino, target_item.st_mode)
    p.require(stat.S_ISDIR(target_item.st_mode) and not TARGET.is_symlink()
        and not getattr(target_item, 'st_file_attributes', 0) & 0x400
        and p.parents(TARGET) == target_parents, 'Original target reservation differs.')
    def verify_target():
        now = TARGET.lstat()
        p.require(TARGET.resolve() == TARGET and stat.S_ISDIR(now.st_mode)
            and not TARGET.is_symlink() and not getattr(now, 'st_file_attributes', 0) & 0x400
            and (now.st_dev, now.st_ino, now.st_mode) == target_owner
            and p.parents(TARGET) == target_parents, 'Original target reservation changed.')
    verify_target()
    owners = []
    rows = []
    def publish(item, raw):
        verify_target()
        target = p.relative(ROOT, item['tracked_path'])
        p.require(target.is_relative_to(TARGET), 'Evidence destination escaped fixed family.')
        owner = p.write_exclusive(target, raw); owners.append(owner)
        verify_target()
        rows.append({'tracked_path': item['tracked_path'], 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest(),
            'original_local_path': str(p.relative(ROOT, item['source']['path'])),
            'copy_kind': item['copy_kind']})
    backup_item = {'tracked_path': plan['registry_backup'],
        'source': plan['registry_predecessor'], 'copy_kind': 'literal_predecessor_registry_backup'}
    publish(backup_item, registry_body)
    for item, raw in payloads:
        publish(item, raw)
    derived = {'schema': 'adjacent-set-four-distinct-actual-evidence-manifest-v1',
        'status': 'qualified_controlled_software_scopes_only', 'executions': scopes,
        'predecessor_registry': plan['registry_predecessor'], 'source_allowlist': plan['source_allowlist'],
        'copied_records': list(rows), 'claims': {'monolithic_combined_pass': False,
            'fresh_exact_commit_ci': False, 'automatic_musical_eligibility': False,
            'natural_stem_quality': False, 'production_activation': False},
        'history': 'Old pending/failure and scope-limit prose remain literal at their original epochs. Four later qualified executions are distinct; no historical record was rewritten.',
        'integration_prerequisite': 'Expanded required CI and Verified integration must be freshly green for the exact prospective commit.'}
    manifest_item = {'tracked_path': plan['derived_manifest'], 'source': plan['helper_reference'],
                     'copy_kind': 'explicitly_derived_four_scope_manifest'}
    publish(manifest_item, p.encoded(derived) + b'\n')
    p.reprove(retained + owners)
    p.require(registry['files'] == predecessors, 'Original registry prefix changed in memory.')
    registry['files'] += rows
    registry['adjacent_set_four_distinct_actual_scopes'] = {'manifest': plan['derived_manifest'],
        'scopes': [{'scope': row['scope'], 'passed': row['passed'], 'guard_id': row['guard_id']} for row in scopes],
        'fresh_ci_qualification': 'pending_exact_commit_expanded_required_verification',
        'automatic_or_natural_activation': False}
    new_body = (json.dumps(registry, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    # Fixed original leaf, descriptor, full original bytes and ancestors required
    # before the ONLY registry mutation. No replace/rebase of the original owner.
    p.reprove(retained + owners)
    verify_target()
    with REGISTRY.open('r+b') as stream:
        item = os.fstat(stream.fileno())
        p.require((item.st_dev, item.st_ino, item.st_mode, item.st_nlink, item.st_size, item.st_mtime_ns)
                  == registry_proof['physical'][:6], 'Original registry descriptor differs.')
        original = stream.read(REGISTRY_PIN[0] + 1)
        p.require(original == registry_body and p.physical(REGISTRY) == registry_proof['physical'],
                  'Original registry changed before append publication.')
        verify_target()
        stream.seek(0); stream.write(new_body); stream.truncate(); stream.flush(); os.fsync(stream.fileno())
    new, new_proof = p.read_original(REGISTRY, {'path': str(REGISTRY), 'bytes': len(new_body),
                                              'sha256': hashlib.sha256(new_body).hexdigest()})
    p.require(new_proof['physical'][:4] == registry_proof['physical'][:4]
        and new_proof['physical'][-1] == registry_proof['physical'][-1], 'Registry owner changed during publication.')
    parsed = p.decode(new)
    p.require(parsed['files'][:1395] == predecessors and parsed['files'][1395:] == rows,
              'Registry predecessor prefix or appended rows differ.')
    # The old registry's exact buffer is rechecked through its retained literal
    # backup, rather than demanding its now-legitimately-changed path match oldSHA.
    unchanged = [row for row in retained if row['path'] != str(REGISTRY)]
    p.reprove(unchanged + owners + [new_proof])
    verify_target()
    print(p.encoded({'evidence_publication_complete': True, 'literal_metadata': 27,
        'supplemental_documents': len(plan['supplemental_documents']), 'new_registry_rows': len(rows),
        'predecessor_rows': 1395, 'current_rows': len(parsed['files']),
        'registry': {key: new_proof[key] for key in ('path', 'bytes', 'sha256')},
        'no_ci_or_activation_claim': True}).decode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--publish', action='store_true', required=True)
    parser.add_argument('--proposal-sha256', required=True)
    args = parser.parse_args()
    execute(args.proposal_sha256)


if __name__ == '__main__':
    main()
