"""Inactive root-only, one-use publication of exact adjacent-set metadata.

No cloud calls, models, media, tests, Git, staging, pushing, CI or merging.
Uses the already peer-reviewed stdlib original-file/publication primitives.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HELPER = ROOT/'development/adjacent-set-ci-admission-candidate/prepare_ci.py'
HELPER_PIN = (23466, '3f18fc14afd43fe5bf42173ec6cc0e94068cbcbae5002dca3856443d20bb51d9')
REGISTRY = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
REGISTRY_PIN = (847404, '7a866164edd8443e7c4b1e65a6d6125897b6fef51190a88cb3c6251108061d44')
TARGET = ROOT/'evidence/cloud/2026-10-09/adjacent-set'


def load_primitives():
    # Original source buffer, FD and ancestor chain captured BEFORE importing.
    parents = []
    for parent in HELPER.parents:
        item = parent.lstat()
        if not stat.S_ISDIR(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Direct original helper ancestors required.')
        parents.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    item = HELPER.lstat()
    if (not stat.S_ISREG(item.st_mode) or item.st_nlink != 1
            or getattr(item, 'st_file_attributes', 0) & 0x400 or item.st_size != HELPER_PIN[0]):
        raise ValueError('Original admitted helper leaf differs.')
    stamp = (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
             item.st_size, item.st_mtime_ns, item.st_ctime_ns, tuple(parents))
    with HELPER.open('rb') as stream:
        descriptor = os.fstat(stream.fileno())
        if (descriptor.st_dev, descriptor.st_ino, descriptor.st_mode, descriptor.st_nlink,
                descriptor.st_size, descriptor.st_mtime_ns) != stamp[:6]:
            raise ValueError('Original helper descriptor differs.')
        body = stream.read(HELPER_PIN[0] + 1)
    if len(body) != HELPER_PIN[0] or hashlib.sha256(body).hexdigest() != HELPER_PIN[1]:
        raise ValueError('Original admitted helper bytes differ.')
    # Execute exactly that captured buffer, never a second source-path read.
    spec = importlib.util.spec_from_loader('adjacent_publication_admitted_stdlib', loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(HELPER)
    exec(compile(body, str(HELPER), 'exec'), module.__dict__)
    if module.physical(HELPER) != stamp:
        raise ValueError('Original helper changed while loading.')
    proof = {'path': str(HELPER), 'bytes': HELPER_PIN[0], 'sha256': HELPER_PIN[1], 'physical': stamp}
    module.reprove([proof])
    return module, proof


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
    TARGET.mkdir(parents=True, exist_ok=False)
    owners = []
    rows = []
    def publish(item, raw):
        target = p.relative(ROOT, item['tracked_path'])
        p.require(target.is_relative_to(TARGET), 'Evidence destination escaped fixed family.')
        owner = p.write_exclusive(target, raw); owners.append(owner)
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
    with REGISTRY.open('r+b') as stream:
        item = os.fstat(stream.fileno())
        p.require((item.st_dev, item.st_ino, item.st_mode, item.st_nlink, item.st_size, item.st_mtime_ns)
                  == registry_proof['physical'][:6], 'Original registry descriptor differs.')
        original = stream.read(REGISTRY_PIN[0] + 1)
        p.require(original == registry_body and p.physical(REGISTRY) == registry_proof['physical'],
                  'Original registry changed before append publication.')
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
