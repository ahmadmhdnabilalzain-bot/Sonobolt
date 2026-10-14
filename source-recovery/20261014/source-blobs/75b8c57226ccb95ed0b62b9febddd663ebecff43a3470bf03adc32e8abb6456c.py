"""Metadata-only finalizer after root's actual reviewed core integration.

Requires a fresh source/test capture and the completed staged63 guard. It
edits only this new fixture family. No project import, test or Git action.
"""
import argparse
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORE = {'bytes': 20646,
        'sha256': 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9'}


def read(path, maximum=8 * 1024**2):
    s = path.lstat()
    if path.is_symlink() or not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > maximum:
        raise ValueError('Bounded original regular metadata/source required: ' + str(path))
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if len(raw) > maximum or tuple(getattr(after, f) for f in fields) != tuple(getattr(s, f) for f in fields):
        raise ValueError('Original leaf changed during metadata read.')
    return raw


def pin(path):
    raw = read(path)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def plain(row):
    return {'bytes': row['bytes'], 'sha256': row['sha256']}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def save_new(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
    if read(path) != raw:
        raise ValueError('New metadata readback differs.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--current-pins', type=Path, required=True)
    ap.add_argument('--staged-guard', type=Path, required=True)
    ap.add_argument('--staged-xml', type=Path, required=True)
    args = ap.parse_args()
    if (HERE / 'FINAL-SOURCE-FREEZE.json').exists():
        raise ValueError('Final source epoch already exists; no replay.')
    pin_path, guard_path, xml_path = (p.resolve() for p in
        (args.current_pins, args.staged_guard, args.staged_xml))
    for p in (pin_path, guard_path, xml_path):
        p.relative_to(ROOT)
    pin_raw, guard_raw, xml_raw = read(pin_path), read(guard_path), read(xml_path)
    capture, guard = json.loads(pin_raw), json.loads(guard_raw)
    if not (guard['status'] == 'complete' and guard['returncode'] == 0
            and guard['source_inventory_unchanged'] is True):
        raise ValueError('Completed unchanged staged-core guard required.')
    cases = list(ET.fromstring(xml_raw).iter('testcase'))
    if len(cases) != 63 or any(c.find(kind) is not None for c in cases
                              for kind in ('failure', 'error', 'skipped')):
        raise ValueError('Literal staged63 actualPASS/no-skips XML required.')
    if 'ci_core_plugin' not in guard['command']:
        raise ValueError('Original completed command does not select the staged core plugin.')
    rows = capture['files']
    current = {}
    for name, row in rows.items():
        name = name.replace('\\', '/')
        for prefix in ('src/djai/', 'tests/'):
            if '/' + prefix in name:
                name = prefix + name.split('/' + prefix, 1)[1]
                break
        if name.startswith(('src/djai/', 'tests/')) and name.endswith('.py'):
            if name in current:
                raise ValueError('Duplicate normalized source/test capture member.')
            current[name] = plain(row)
    source_names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    test_names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if sorted(n for n in current if n.startswith('src/djai/')) != source_names:
        raise ValueError('Fresh production membership differs from actual source tree.')
    if sorted(n for n in current if n.startswith('tests/')) != test_names:
        raise ValueError('Fresh permanent-test membership differs; no fixed124 assumption.')
    original = json.loads(read(HERE / 'SOURCE-ORIGIN.json'))
    if source_names != original['production_members'] or len(source_names) != 114:
        raise ValueError('Reviewed production membership expanded unexpectedly.')
    launched = {}
    for name, digest in guard['source_hashes_at_launch'].items():
        name = name.replace('\\', '/')
        if '/src/djai/' not in name:
            raise ValueError('Original guard launch source path invalid.')
        launched['src/djai/' + name.split('/src/djai/', 1)[1]] = digest
    if launched != {n: original['files'][n]['sha256'] for n in source_names}:
        raise ValueError('Staged63 guard does not bind the original production114 epoch.')
    for name, row in current.items():
        if pin(ROOT / name) != row:
            raise ValueError('Fresh captured source/test differs: ' + name)
    if current['src/djai/mix_job.py'] != CORE:
        raise ValueError('Expected actually integrated reviewed core is absent.')
    for name in source_names:
        if name != 'src/djai/mix_job.py' and current[name] != original['files'][name]:
            raise ValueError('Another production source changed: ' + name)
    for name, row in original['files'].items():
        if name != 'src/djai/mix_job.py' and pin(ROOT / name) != row:
            raise ValueError('Original selected fixture authority changed: ' + name)
    # No mutation occurs until all current/source/guard admission predicates pass.
    archive = HERE / 'frozen-unexecuted-selection-successor'; archive.mkdir()
    for name in ('SOURCE-ORIGIN.json', 'current_admission_plugin.py'):
        save_new(archive / name, read(HERE / name))
    save_new(HERE / 'CURRENT-PRODUCTION-PINS.json', pin_raw)
    save_new(HERE / 'ACTUAL-STAGED-CORE-GUARD.json', guard_raw)
    save_new(HERE / 'ACTUAL-STAGED-CORE-JUNIT.xml', xml_raw)
    admitted = deepcopy(original)
    admitted['preparation_commit'] = admitted.pop('commit')
    admitted['status'] = 'fresh_integrated_source_admitted_software128_not_executed'
    admitted['files'].update(current)
    admitted['permanent_test_members'] = test_names
    admitted['current_source_capture'] = plain(pin(pin_path))
    admitted['staged_guard_reference'] = plain(pin(guard_path))
    admitted['staged_xml_reference'] = plain(pin(xml_path))
    admitted['integrated_core'] = CORE
    if '.github/workflows/verify.yml' in admitted['files']:
        raise ValueError('Historical workflow accidentally entered runtime authorities.')
    # Both21-member manifests retain identical keys and the same five changes.
    for family in ('transition-diagnostic', 'publisher-reference'):
        current_map = json.loads(read(HERE / (family + '-SOURCE-PINS.json')))
        old_map = json.loads(read(HERE / 'originals' / (family + '-SOURCE-PINS.json')))
        if set(current_map['files']) != set(old_map['files']):
            raise ValueError('Declared legacy fixture manifest keyset changed.')
        for name, row in current_map['files'].items():
            if pin(ROOT / name) != row:
                raise ValueError('Current private manifest differs from integrated source.')
    (HERE / 'SOURCE-ORIGIN.json').write_bytes(canonical(admitted))
    for name, row in current.items():
        if pin(ROOT / name) != row:
            raise ValueError('Fresh production/test epoch changed during preparation.')
    if read(pin_path) != pin_raw or read(guard_path) != guard_raw or read(xml_path) != xml_raw:
        raise ValueError('Original fresh source capture/guard changed.')
    owned = {p.relative_to(HERE).as_posix(): pin(p) for p in sorted(HERE.rglob('*')) if p.is_file()}
    external = {**admitted['files'], pin_path.relative_to(ROOT).as_posix(): pin(pin_path),
                guard_path.relative_to(ROOT).as_posix(): pin(guard_path),
                xml_path.relative_to(ROOT).as_posix(): pin(xml_path)}
    freeze = {'schema': 'explicit-integrated-current-connected-fixture-freeze-v1',
              'status': 'actual128_pending_independent_review_and_execution',
              'files': owned, 'external_files': external,
              'production_count': len(source_names), 'permanent_test_count': len(test_names),
              'selected_original_cases': len(admitted['selected_nodeids'])}
    raw = canonical(freeze)
    save_new(HERE / 'FINAL-SOURCE-FREEZE.json', raw)
    print(json.dumps({'status': freeze['status'], 'owned': len(owned), 'external': len(external),
                      'freeze_bytes': len(raw), 'freeze_sha256': hashlib.sha256(raw).hexdigest()}))


if __name__ == '__main__':
    main()
