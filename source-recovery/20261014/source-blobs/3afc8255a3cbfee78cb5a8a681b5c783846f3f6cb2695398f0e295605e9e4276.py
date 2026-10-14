"""Root-only metadata sealer. Does not execute an ART assessment or read CSVs."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import time

ROOT = Path(__file__).resolve().parents[2]
CLOUD = '/workspaces/djai-engine/'
IDS = ['02', '03', '04', '05', '06', '15', '16', '23']
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
PREPARATION = '.runtime/artbeat-eight-prediction-selections/DISPATCH-PREPARATION.json'
PREPARATION_PIN = (27265, '0a2f1114191108594aec093f696c39896f1fd540de300d7913969bffd2052d1a')
SOURCE_FREEZE = 'development/artbeat-eight-assessment-candidate/SOURCE-SUCCESSOR-FREEZE.json'
SOURCE_PIN = (55701, '2d6ce3a851a72c4acdb4a5835450b605684e0222b63568d1815ce08ca638a3d4')
OUTPUT = '.runtime/cloud-reports/artbeat-eight-assessment-selection.json'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def physical(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns)


def ancestors(path):
    result = []
    for parent in reversed(path.absolute().parents):
        s = parent.lstat()
        if not stat.S_ISDIR(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
            raise ValueError('Direct original directories required')
        result.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def local(path):
    if not isinstance(path, str):
        raise ValueError('Reference path required')
    name = path.removeprefix(CLOUD)
    if (PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts
            or not re.fullmatch(r'[A-Za-z0-9_./-]+', name)
            or str(PurePosixPath(name)) != name):
        raise ValueError('Fixed workspace metadata path required')
    return ROOT / name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', required=True)
    parser.add_argument('--bytes', type=int, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--seal', action='store_true', required=True)
    args = parser.parse_args()
    tick = time.monotonic
    deadline = tick() + 300
    held = {}

    def read(path, expected=None, cap=1048576):
        if tick() > deadline:
            raise TimeoutError('Metadata sealing allowance expired')
        path = Path(path).absolute()
        parents = ancestors(path); before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or getattr(before, 'st_file_attributes', 0) & 1024
                or before.st_size > cap):
            raise ValueError('Bounded direct single-link metadata required')
        with path.open('rb') as stream:
            if physical(os.fstat(stream.fileno()))[:-1] != physical(before)[:-1]:
                raise ValueError('Original metadata FD differs')
            raw = stream.read(cap + 1)
            if physical(os.fstat(stream.fileno()))[:-1] != physical(before)[:-1]:
                raise ValueError('Metadata FD changed')
        identity = (physical(before), parents)
        if (len(raw) > cap or physical(path.lstat()) != physical(before)
                or ancestors(path) != parents):
            raise ValueError('Original metadata changed during read')
        if expected and (len(raw), digest(raw)) != (expected['bytes'], expected['sha256']):
            raise ValueError('Original byte identity differs')
        previous = held.get(str(path))
        if previous and previous != (raw, identity, cap):
            raise ValueError('Original retained authority cannot be rebased')
        held[str(path)] = (raw, identity, cap)
        return raw

    def get(row, cap=1048576):
        return json.loads(read(local(row['path']), row, cap))

    def proof():
        for name, (raw, identity, cap) in list(held.items()):
            if read(Path(name), cap=cap) != raw or held[name][1] != identity:
                raise ValueError('Retained original bytes or identity changed')

    read(Path(__file__).absolute(), cap=65536)
    inputs = json.loads(read(local(args.inputs), {'bytes': args.bytes, 'sha256': args.sha256}, 65536))
    if (inputs.get('schema') != 'artbeat-all-eight-assessment-inputs-v1'
            or inputs.get('status') != 'root_pinned_eight_actual_qualifications'
            or [v.get('id') for v in inputs.get('predictions', [])] != IDS):
        raise ValueError('All eight actual qualifications must be pinned by root')
    preparation = json.loads(read(ROOT / PREPARATION, {'bytes': PREPARATION_PIN[0], 'sha256': PREPARATION_PIN[1]}))
    freeze = json.loads(read(ROOT / SOURCE_FREEZE, {'bytes': SOURCE_PIN[0], 'sha256': SOURCE_PIN[1]}))
    rows = freeze['files'] + freeze['external_files']
    if len(rows) != 311:
        raise ValueError('Original source311 required')
    for row in rows:
        read(local(row['path']), row, max(1048576, row['bytes']))
    for row in preparation['pending_predecessor_references']:
        read(local(row['path']), row)
    runtime_ref = preparation['runtime_reference']; runtime = get(runtime_ref, 8 * 1048576)
    sources = {CLOUD + name: next(r['sha256'] for r in runtime['files'] if r['path'] == CLOUD + name)
               for name in runtime['source_members']}
    def membership():
        if (len(sources) != 114 or len(runtime['test_members']) != 125
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) != runtime['source_members']
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').glob('test_*.py')) != runtime['test_members']):
            raise ValueError('Current canonical source/test membership changed')
    membership()
    capacity = get(preparation['capacity_qualification_reference'])
    if capacity['original_cloud_outcome_descriptor'] != preparation['capacity_outcome']:
        raise ValueError('Original qualified capacity descriptor changed')
    outcomes = []
    for requested, job in zip(inputs['predictions'], preparation['jobs']):
        identity = requested['id']; row = requested.get('qualification_reference')
        if not isinstance(row, dict):
            raise ValueError('Missing actual independent qualification')
        q = get(row)
        if (q.get('schema') != 'artbeat-single-prediction-independent-qualification-v1'
                or q.get('status') != 'qualified_actual_prediction_no_reference_score'
                or q.get('case_id') != identity or identity != job['case_id']
                or q.get('source_freeze') != {'path': SOURCE_FREEZE, 'bytes': SOURCE_PIN[0], 'sha256': SOURCE_PIN[1]}):
            raise ValueError('Unqualified or wrong-epoch fixed prediction')
        originals = {}
        for record in q['records']:
            raw = read(local(record['path']), record)
            key = (record['bytes'], record['sha256'])
            originals.setdefault(key, raw)
        descriptor = q['original_cloud_outcome_descriptor']
        if set(descriptor) != {'result_reference', 'guard_reference', 'stdout_reference', 'stderr_reference'}:
            raise ValueError('Four original outcome references required')
        def original(role):
            reference = descriptor[role + '_reference']
            if not reference['path'].startswith(CLOUD):
                raise ValueError('Original absolute cloud reference required')
            return originals[(reference['bytes'], reference['sha256'])]
        guard = json.loads(original('guard')); result = json.loads(original('result'))
        stdout = original('stdout'); stderr = original('stderr'); footer = json.loads(stdout)
        execution = guard['execution']
        if (guard['status'] != 'complete' or guard['returncode'] != 0
                or guard['limits'] != LIMITS or guard['source_inventory_unchanged'] is not True
                or guard['source_hashes_at_launch'] != sources or guard['command'] != job['child_argv']
                or digest(stdout) != guard['stdout_sha256'] or digest(stderr) != guard['stderr_sha256']
                or footer['terminal_artbeat_phase_complete'] is not True
                or footer['result_reference'] != descriptor['result_reference']
                or footer['original_started_monotonic'] != execution['started_monotonic']
                or footer['original_deadline_monotonic'] != execution['deadline_monotonic']
                or execution['deadline_monotonic'] != execution['started_monotonic'] + 600
                or result['status'] != 'phase_complete' or result['phase'] != 'prediction'
                or result['case_id'] != identity or len(result['cases']) != 1
                or result['runtime_reference'] != runtime_ref
                or result['selection_reference'] != job['selection_reference']
                or result['protocol_reference'] != preparation['protocol_reference']):
            raise ValueError('Original completed guard/result/footer association differs')
        for name, maximum in [('elapsed_seconds', 600), ('peak_process_tree_rss_mib', 3072)]:
            value = guard[name]
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= maximum:
                raise ValueError('Original resource outcome invalid')
        for role in ('guard', 'stdout', 'stderr'):
            expected = guard['output_directory'] + '/' + ('result.json' if role == 'guard' else role + '.txt')
            if descriptor[role + '_reference']['path'] != expected:
                raise ValueError('Outcome stream root changed')
        for role in ('logits', 'prediction'):
            saved = result['cases'][0][role + '_reference']
            if (saved['bytes'], saved['sha256']) not in originals:
                raise ValueError('Original saved prediction/logits missing')
        outcomes.append(descriptor)
    if len({d['guard_reference']['path'] for d in outcomes}) != 8:
        raise ValueError('Eight distinct actual prediction guards required')
    membership(); proof()
    selection = {'schema': 'artbeat-fixed-phase-selection-v1', 'status': 'root_sealed_phase_selection',
                 'phase': 'assessment', 'case_id': None, 'capacity_outcome': preparation['capacity_outcome'],
                 'prediction_outcomes': outcomes}
    payload = (json.dumps(selection, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    output = ROOT / OUTPUT; parent_owner = ancestors(output)
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    owner = os.fstat(fd)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        original = output.lstat()
        if physical(original)[:4] != physical(owner)[:4] or ancestors(output) != parent_owner:
            raise ValueError('Original output ownership changed')
        if read(output) != payload or held[str(output)][1] != (physical(original), parent_owner):
            raise ValueError('Original output publication changed')
        membership(); proof()
        if tick() > deadline:
            raise TimeoutError('Metadata deadline expired before footer')
        print(json.dumps({'terminal_assessment_selection_sealed': True, 'cases': IDS,
                          'assessment_executed': False, 'reference_labels_read': False,
                          'selection_reference': {'path': CLOUD + OUTPUT, 'bytes': len(payload), 'sha256': digest(payload)}}, sort_keys=True))
    except BaseException:
        try:
            current = output.lstat()
            if (ancestors(output) == parent_owner and stat.S_ISREG(current.st_mode)
                    and current.st_nlink == 1 and (current.st_dev, current.st_ino) == (owner.st_dev, owner.st_ino)):
                output.unlink()
        except BaseException:
            pass
        raise


if __name__ == '__main__':
    main()
