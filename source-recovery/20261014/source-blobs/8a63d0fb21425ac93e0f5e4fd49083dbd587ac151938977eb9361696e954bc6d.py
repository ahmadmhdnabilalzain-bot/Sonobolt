"""Root-executed stdlib-only literal metadata export; never reads media/maps/models."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

ROOT = Path('/workspaces/djai-engine')
GUARD_ID = '8d8390521a3a4453a9b7b80efcd5f287'
EVALUATION_ID = 'ab4410a539184293b5f014c7252e3acd'
GUARD = ROOT / '.runtime/verification' / ('guarded-' + GUARD_ID)
EVALUATION = ROOT / 'benchmarks/autonomous-mix' / ('evaluation-' + EVALUATION_ID)
CASE = EVALUATION / 'cli-cases/20-source'
RESULT_SHA = 'c819ac3a7c855bf52cc6db7cfbdd1b37e9e49cf22deab72b38ea43ac9e13d015'
MIB = 1024**2
MAX_TOTAL = 32 * MIB
ZIP_PATH = ROOT / '.runtime/cloud-reports/public20-selector-first-export.zip'
# Explicit literal metadata only. Missing optional files are recorded as absent,
# never synthesized. Root may add reviewed exact case paths after inventory.
FILES = {
    'guard-result.json': (GUARD / 'result.json', MIB, True),
    'guard-stdout.txt': (GUARD / 'stdout.txt', MIB, True),
    'guard-stderr.txt': (GUARD / 'stderr.txt', MIB, True),
    'evaluation-results.json': (EVALUATION / 'results.json', MIB, True),
    'worker-results.json': (EVALUATION / 'worker-results.json', MIB, False),
    'worker.log': (EVALUATION / 'worker.log', 4 * MIB, True),
    'protocol.json': (EVALUATION / 'protocol.json', MIB, True),
    'public-stdout.json': (CASE / 'public-stdout.json', MIB, False),
    'public-stderr.log': (CASE / 'public-stderr.log', 4 * MIB, False),
}
UI = CASE / 'ui-job-5984d0c8bf994dec962080d45c8cc32d'
MIX = UI / 'worker/mix-job-b7e142241f2b421eb569237b00e1773d'
AUTO = MIX / 'analysis/automatic-map-4db257847df044bfbd271108bf7e2950'
JOB = AUTO / 'job-38125ddcb3354cc5aee539db26453b82'
EXTRA_FILES = {
    'controller-result.json': (UI / 'controller-result.json', MIB, True),
    'ui-request.json': (UI / 'ui-request.json', MIB, True),
    'worker-launch.json': (UI / 'worker-launch.json', MIB, True),
    'controller-cli-result.json': (UI / 'cli-result.json', MIB, True),
    'controller-cli-error.log': (UI / 'cli-error.log', 4 * MIB, True),
    'core-result.json': (MIX / 'result.json', MIB, True),
    'core-request.json': (MIX / 'request.json', MIB, True),
    'automatic-result.json': (AUTO / 'result.json', MIB, True),
    'optional-job.json': (JOB / 'job.json', MIB, True),
    'optional-job-status.json': (JOB / 'job-status.json', MIB, True),
    'optional-worker.log': (JOB / 'worker.log', 4 * MIB, True),
}
# Fresh original metadata pins supplied by the root's read-only cloud inspection.
EXPECTED_PINS = {
    'guard-result.json': (14976, 'c819ac3a7c855bf52cc6db7cfbdd1b37e9e49cf22deab72b38ea43ac9e13d015'),
    'protocol.json': (36860, '57e982cec200c4a47e79783c202e65c59a21518f4c329362fad139211df954df'),
    'controller-result.json': (56225, '8f82e1dc5d63ebd7abb51b828571f441abdacee4672e096276747ba1b3cee756'),
    'ui-request.json': (2594, 'cc6058fac6509e8a88ee72ebcdca779898a8253f106004de4fa1e4d89f6e2d2a'),
    'worker-launch.json': (58979, 'a485686ce017967086251ae57659553f1dc63537baacd9317e1374dad06e2237'),
    'controller-cli-result.json': (66648, '63749923c75f4531826c611a47f6c56555f739149c0eb000f1f01fae78b75c8d'),
    'controller-cli-error.log': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
    'core-result.json': (66647, '96ace33c5a0a3c4fbce2d8a901a5c53a938ff8e4f712dbdd462d69af00f7c238'),
    'core-request.json': (13212, '442f11b22486123e8c22ee3ab69323c0020b0c3afb204a5df07d7697ed938ae3'),
    'automatic-result.json': (12622, 'fad2ffeef3fcb3d5070420a6856df3d69b4bb5dfeeab392296673f5920cb7c69'),
    'optional-job.json': (581, '59f1da3cd34d0430604fb210253dfe79eb60726ae8da899d9cd6370e25b03a45'),
    'optional-job-status.json': (15506, 'd8c6a936b7af052bb5beecc665e813886fccaa6ba51fea492275e93e3e2d1542'),
    'optional-worker.log': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def directories(path):
    require(path.is_absolute() and path.resolve() == path, 'Metadata path is aliased.')
    rows = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'Metadata ancestor is aliased.')
        rows.append((str(parent), value.st_dev, value.st_ino))
    return tuple(rows)


def physical(path, limit):
    ancestors = directories(path)
    value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
            and not getattr(value, 'st_file_attributes', 0) & 0x400
            and 0 <= value.st_size <= limit, 'Metadata must be a bounded original regular file: ' + path.name)
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns), ancestors


def read_original(path, limit):
    before = physical(path, limit)
    with path.open('rb') as stream:
        value = os.fstat(stream.fileno())
        require((value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns) == before[0],
                'Opened metadata identity differs.')
        raw = stream.read(limit + 1)
    require(len(raw) == before[0][2] and physical(path, limit) == before, 'Metadata changed during original read.')
    return raw, before


def inventory():
    """Names/stat only, fixed owned-case depth; no arbitrary recursive scan."""
    rows = []
    pending = [(GUARD, 0), (EVALUATION, 0), (CASE, 0)]
    visited = set()
    while pending:
        folder, depth = pending.pop(0)
        if str(folder) in visited:
            continue
        visited.add(str(folder)); directories(folder / '_unopened_metadata_placeholder')
        children = list(folder.iterdir())
        require(len(children) <= 128 and len(visited) <= 16, 'Fixed metadata inventory exceeds scope.')
        for path in sorted(children):
            candidate_directory = (re.fullmatch(r'ui-job-[0-9a-f]{32}', path.name)
                                   or path.name == 'worker' or re.fullmatch(r'mix-job-[0-9a-f]{32}', path.name))
            if path.suffix not in {'.json', '.log', '.txt'} and not candidate_directory:
                continue
            value = path.lstat()
            require(not stat.S_ISLNK(value.st_mode) and not getattr(value, 'st_file_attributes', 0) & 0x400,
                    'Fixed metadata inventory found an aliased entry.')
            if stat.S_ISREG(value.st_mode) and path.suffix in {'.json', '.log', '.txt'}:
                rows.append({'path': str(path), 'bytes': value.st_size, 'regular': True, 'links': value.st_nlink})
            elif stat.S_ISDIR(value.st_mode) and folder.is_relative_to(CASE) and depth < 3:
                if candidate_directory:
                    pending.append((path, depth + 1))
    require(len(rows) <= 128, 'Fixed metadata inventory exceeds entry count.')
    print(json.dumps({'status': 'metadata_names_stat_only', 'files': rows,
                      'scope': 'No contents read; no media/model/map selection or broad scan.'}, sort_keys=True))


def export():
    require(Path(__file__).resolve() == ROOT / '.runtime/export_public20_selector_failure.py', 'Fixed exporter origin differs.')
    selections = {**FILES, **EXTRA_FILES}
    require(len(selections) <= 20 and len(selections) == len(FILES) + len(EXTRA_FILES), 'Metadata allowlist differs.')
    retained = {}; absent = {}; total = 0
    for name, (path, limit, required) in selections.items():
        require(re.fullmatch(r'[a-z0-9][a-z0-9-]*\.(json|txt|log)', name), 'Metadata local filename differs.')
        require(path.is_relative_to(GUARD) or path.is_relative_to(EVALUATION), 'Metadata escaped fixed trial roots.')
        try:
            raw, stamp = read_original(path, limit)
        except FileNotFoundError:
            require(not required, 'Required literal metadata is missing: ' + name)
            absent[name] = {'original_path': str(path), 'required': False, 'limit_bytes': limit}
            continue
        if name in EXPECTED_PINS:
            require((len(raw), digest(raw)) == EXPECTED_PINS[name], 'Fresh inspected metadata pin differs: ' + name)
        total += len(raw); require(total <= MAX_TOTAL, 'Literal metadata total exceeds bounded budget.')
        retained[name] = (raw, stamp)
    guard_raw = retained['guard-result.json'][0]
    require(len(guard_raw) == 14976 and digest(guard_raw) == RESULT_SHA, 'Original failed guard bytes differ.')
    guard = json.loads(guard_raw)
    require(guard.get('status') == 'failed' and guard.get('returncode') == 1
            and guard.get('output_directory') == str(GUARD), 'Fixed failed guard association differs.')
    manifest = {'schema': 'public20-selector-first-literal-metadata-v1', 'status': 'literal_metadata_export',
                'guard_id': GUARD_ID, 'evaluation_id': EVALUATION_ID, 'source_trial_status': 'failed',
                'failed_guard_final_source_assertion': False, 'files': {}, 'absent_optional': absent,
                'logical_bytes': total, 'scope': 'Literal original metadata only; no map/audio/model/gold bytes or successful-pilot claim.'}
    for name, (raw, stamp) in retained.items():
        path, limit, required = selections[name]
        manifest['files'][name] = {'original_path': str(path), 'bytes': len(raw), 'sha256': digest(raw),
                                   'required': required, 'limit_bytes': limit,
                                   'original_physical': {'leaf': list(stamp[0]), 'ancestors': [list(row) for row in stamp[1]]}}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    require(len(manifest_raw) <= 256 * 1024, 'Metadata manifest exceeds scope.')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, raw in [('MANIFEST.json', manifest_raw), *[(name, row[0]) for name, row in sorted(retained.items())]]:
            member = zipfile.ZipInfo(name, date_time=(2026, 10, 9, 0, 0, 0)); member.external_attr = 0o100600 << 16
            archive.writestr(member, raw)
    payload = buffer.getvalue(); require(len(payload) <= MAX_TOTAL + MIB, 'Metadata ZIP exceeds scope.')
    for name, (raw, stamp) in retained.items():
        path, limit, _ = selections[name]
        again, after = read_original(path, limit)
        require(again == raw and after == stamp, 'Original metadata changed after ZIP composition.')
    for name in absent:
        path = selections[name][0]; directories(path)
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError('Previously absent optional metadata appeared.')
    directories(ZIP_PATH)
    with ZIP_PATH.open('xb') as stream:
        stream.write(payload); stream.flush(); os.fsync(stream.fileno())
    saved, _ = read_original(ZIP_PATH, MAX_TOTAL + MIB)
    require(saved == payload, 'Published metadata ZIP differs from original payload.')
    print(json.dumps({'status': 'metadata_export_complete', 'zip': {'path': str(ZIP_PATH), 'bytes': len(payload), 'sha256': digest(payload)},
                      'manifest': {'bytes': len(manifest_raw), 'sha256': digest(manifest_raw)}, 'file_count': len(retained),
                      'absent_optional': sorted(absent), 'logical_bytes': total}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--inventory', action='store_true'); parser.add_argument('--export', action='store_true')
    args = parser.parse_args(); require(sys.dont_write_bytecode, 'Use -B for metadata helper.')
    require(args.inventory != args.export, 'Select exactly one root-owned metadata mode.')
    inventory() if args.inventory else export()


if __name__ == '__main__':
    main()
