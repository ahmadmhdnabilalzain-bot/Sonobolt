"""Root-executed bounded literal ZIP import; preserve exact existing metadata."""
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

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / '.runtime/cloud-reports/public20-selector-first'
GUARD_ID = '8d8390521a3a4453a9b7b80efcd5f287'
EVALUATION_ID = 'ab4410a539184293b5f014c7252e3acd'
MIB = 1024**2
MAX_TOTAL = 32 * MIB
REMOTE = '/workspaces/djai-engine'
GUARD = REMOTE + '/.runtime/verification/guarded-' + GUARD_ID
EVALUATION = REMOTE + '/benchmarks/autonomous-mix/evaluation-' + EVALUATION_ID
RESULT_SHA = 'c819ac3a7c855bf52cc6db7cfbdd1b37e9e49cf22deab72b38ea43ac9e13d015'
FILES = {
    'guard-result.json': (GUARD + '/result.json', MIB, True),
    'guard-stdout.txt': (GUARD + '/stdout.txt', MIB, True),
    'guard-stderr.txt': (GUARD + '/stderr.txt', MIB, True),
    'evaluation-results.json': (EVALUATION + '/results.json', MIB, True),
    'worker-results.json': (EVALUATION + '/worker-results.json', MIB, False),
    'worker.log': (EVALUATION + '/worker.log', 4 * MIB, True),
    'protocol.json': (EVALUATION + '/protocol.json', MIB, True),
    'public-stdout.json': (EVALUATION + '/cli-cases/20-source/public-stdout.json', MIB, False),
    'public-stderr.log': (EVALUATION + '/cli-cases/20-source/public-stderr.log', 4 * MIB, False),
}
UI = EVALUATION + '/cli-cases/20-source/ui-job-5984d0c8bf994dec962080d45c8cc32d'
MIX = UI + '/worker/mix-job-b7e142241f2b421eb569237b00e1773d'
AUTO = MIX + '/analysis/automatic-map-4db257847df044bfbd271108bf7e2950'
JOB = AUTO + '/job-38125ddcb3354cc5aee539db26453b82'
EXTRA_FILES = {
    'controller-result.json': (UI + '/controller-result.json', MIB, True),
    'ui-request.json': (UI + '/ui-request.json', MIB, True),
    'worker-launch.json': (UI + '/worker-launch.json', MIB, True),
    'controller-cli-result.json': (UI + '/cli-result.json', MIB, True),
    'controller-cli-error.log': (UI + '/cli-error.log', 4 * MIB, True),
    'core-result.json': (MIX + '/result.json', MIB, True),
    'core-request.json': (MIX + '/request.json', MIB, True),
    'automatic-result.json': (AUTO + '/result.json', MIB, True),
    'optional-job.json': (JOB + '/job.json', MIB, True),
    'optional-job-status.json': (JOB + '/job-status.json', MIB, True),
    'optional-worker.log': (JOB + '/worker.log', 4 * MIB, True),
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
    require(path.is_absolute() and path.resolve() == path, 'Local metadata path is aliased.')
    rows = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'Local metadata ancestor is aliased.')
        rows.append((str(parent), value.st_dev, value.st_ino))
    return tuple(rows)


def read_original(path, limit):
    ancestors = directories(path); value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
            and not getattr(value, 'st_file_attributes', 0) & 0x400 and 0 <= value.st_size <= limit,
            'Local metadata is not an original bounded regular file.')
    before = (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        # Descriptor ctime differs from pathname ctime on some Windows runtimes.
        # Retain full pathname ctime before/after; bind opened dev/inode/size/mtime.
        require((opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns) == (before[0], before[1], before[2], before[3]),
                'Opened local metadata differs.')
        raw = stream.read(limit + 1)
    after = path.lstat()
    require(len(raw) == before[2] and (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) == before
            and directories(path) == ancestors, 'Local metadata changed during read.')
    return raw, (before, ancestors)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--zip', type=Path, required=True); parser.add_argument('--zip-sha256', required=True)
    args = parser.parse_args(); require(sys.dont_write_bytecode, 'Use -B for metadata import.')
    require(re.fullmatch('[0-9a-f]{64}', args.zip_sha256), 'Root-observed literal ZIP SHA256 required.')
    source = args.zip.absolute(); require(source == source.resolve(), 'Transferred metadata ZIP is aliased.')
    raw, stamp = read_original(source, MAX_TOTAL + MIB)
    require(digest(raw) == args.zip_sha256, 'Transferred ZIP differs from root-observed export hash.')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist(); names = [row.filename for row in rows]
        require(len(rows) <= 21 and len(names) == len(set(names)) and 'MANIFEST.json' in names,
                'Literal metadata ZIP has duplicate/missing/extra entries.')
        require(sum(row.file_size for row in rows) <= MAX_TOTAL + 256 * 1024, 'Expanded metadata ZIP exceeds scope.')
        for row in rows:
            require('/' not in row.filename and '\\' not in row.filename and ':' not in row.filename
                    and not row.is_dir() and not row.flag_bits & 1
                    and stat.S_IFMT(row.external_attr >> 16) == stat.S_IFREG, 'Unsafe metadata ZIP entry.')
        manifest_raw = archive.read('MANIFEST.json'); require(len(manifest_raw) <= 256 * 1024, 'Manifest exceeds scope.')
        manifest = json.loads(manifest_raw)
        require(manifest.get('schema') == 'public20-selector-first-literal-metadata-v1'
                and manifest.get('status') == 'literal_metadata_export' and manifest.get('guard_id') == GUARD_ID
                and manifest.get('evaluation_id') == EVALUATION_ID and manifest.get('source_trial_status') == 'failed'
                and manifest.get('failed_guard_final_source_assertion') is False, 'Fixed failed-trial manifest differs.')
        selections = {**FILES, **EXTRA_FILES}; files = manifest['files']; absent = manifest['absent_optional']
        require(set(files).isdisjoint(absent) and set(files) | set(absent) == set(selections)
                and set(names) == set(files) | {'MANIFEST.json'}, 'Literal manifest allowlist differs.')
        buffers = {'MANIFEST.json': manifest_raw}; total = 0
        for name, (original_path, limit, required) in selections.items():
            value = files[name] if name in files else absent[name]
            require(value['original_path'] == original_path and value['limit_bytes'] == limit and value['required'] is required,
                    'Original metadata path/cap/required association differs.')
            if name in absent:
                require(not required, 'Required original metadata cannot be absent.'); continue
            require(0 <= value['bytes'] <= limit and re.fullmatch('[0-9a-f]{64}', value['sha256']), 'Metadata pin differs.')
            content = archive.read(name)
            require(len(content) == value['bytes'] and digest(content) == value['sha256'], 'Original literal metadata hash differs.')
            if name in EXPECTED_PINS:
                require((len(content), digest(content)) == EXPECTED_PINS[name], 'Fresh inspected metadata pin differs: ' + name)
            buffers[name] = content; total += len(content)
        require(total <= MAX_TOTAL and total == manifest['logical_bytes'], 'Literal logical byte count differs.')
        require(len(buffers['guard-result.json']) == 14976 and digest(buffers['guard-result.json']) == RESULT_SHA,
                'Failed guard original pin differs.')
    directories(DEST)
    if not DEST.exists():
        DEST.mkdir()
    directories(DEST / '_unopened_placeholder')
    existing_names = {path.name for path in DEST.iterdir()}
    require(existing_names <= set(buffers), 'Existing destination contains unexpected metadata.')
    prior = {}
    for name, content in buffers.items():
        path = DEST / name
        try:
            original, original_stamp = read_original(path, len(content))
        except FileNotFoundError:
            continue
        require(original == content, 'Existing literal metadata differs; no overwrite allowed.'); prior[name] = original_stamp
    flat = ROOT / '.runtime/cloud-reports/public20-selector-first-result.json'
    original, flat_stamp = read_original(flat, MIB)
    require(original == buffers['guard-result.json'], 'Already retrieved guard differs; preserve original.')
    created = []
    for name, content in buffers.items():
        if name in prior:
            continue
        path = DEST / name; directories(path)
        with path.open('xb') as stream:
            stream.write(content); stream.flush(); os.fsync(stream.fileno())
        created.append(name)
    for name, content in buffers.items():
        saved, current = read_original(DEST / name, len(content))
        require(saved == content and (name not in prior or current == prior[name]), 'Imported metadata byte/physical proof failed.')
    again, after = read_original(source, MAX_TOTAL + MIB); require(again == raw and after == stamp, 'Transferred ZIP changed.')
    again, after = read_original(flat, MIB); require(again == buffers['guard-result.json'] and after == flat_stamp, 'Original flat guard changed.')
    print(json.dumps({'status': 'literal_metadata_import_complete', 'files': len(buffers) - 1, 'logical_bytes': total,
                      'zip_sha256': digest(raw), 'manifest_sha256': digest(manifest_raw), 'created': sorted(created),
                      'preserved_identical': sorted(prior), 'absent_optional': sorted(absent), 'destination': str(DEST)}, sort_keys=True))


if __name__ == '__main__':
    main()
