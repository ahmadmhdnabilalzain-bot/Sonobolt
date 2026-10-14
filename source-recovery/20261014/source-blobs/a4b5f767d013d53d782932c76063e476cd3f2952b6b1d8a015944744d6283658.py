"""Read-only current metadata probe after the one original natural-five guard."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

HERE = Path('/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a')
STARTED = time.monotonic()
held = []


def tick():
    if time.monotonic() > STARTED + 60:
        raise TimeoutError('Metadata probe exceeded sixty seconds.')


def fields(v):
    return (v.st_dev, v.st_ino, v.st_mode, v.st_nlink, v.st_size, v.st_mtime_ns, v.st_ctime_ns)


def parents(path):
    result = []
    for parent in path.parents:
        value = parent.lstat()
        assert stat.S_ISDIR(value.st_mode) and not parent.is_symlink()
        result.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return result


def leaf(path):
    tick()
    original = fields(path.lstat())
    ancestry = parents(path)
    assert stat.S_ISREG(original[2]) and original[3] == 1 and original[4] <= 128 * 1024
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == original
        raw = stream.read(128 * 1024 + 1)
        assert fields(os.fstat(stream.fileno())) == original
    assert len(raw) == original[4] and fields(path.lstat()) == original and parents(path) == ancestry
    held.append((path, original, ancestry, raw))
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'current_physical': original, 'parents': ancestry, 'text': raw.decode('utf-8')}


def directory(path):
    tick()
    value = path.lstat()
    result = {'path': str(path), 'physical': fields(value), 'is_symlink': stat.S_ISLNK(value.st_mode),
              'is_directory': stat.S_ISDIR(value.st_mode)}
    if result['is_symlink']:
        result['symlink_target'] = os.readlink(path)
    else:
        result['parents'] = parents(path)
    return result


def main():
    assert HERE.parent == Path('/tmp') and HERE.is_dir() and not HERE.is_symlink()
    parent = leaf(HERE/'execution/guard-parent-stdout.txt')
    lines = parent['text'].splitlines()
    assert len(lines) == 1
    guard = Path(lines[0])
    assert guard.name == 'result.json' and guard.parent.parent == Path('/tmp/djai-guarded-verification')
    assert guard.parent.name.startswith('guarded-') and len(guard.parent.name) == 40
    records = [parent, leaf(HERE/'execution/guard-parent-stderr.txt'), leaf(guard),
               leaf(guard.parent/'stdout.txt'), leaf(guard.parent/'stderr.txt'), leaf(HERE/'tests.xml')]
    base = HERE/'pytest-temp'
    dirs = []
    direct = []
    for child in sorted(base.iterdir()):
        assert len(dirs) < 20
        entry = directory(child)
        dirs.append(entry)
        if entry['is_symlink'] or not entry['is_directory']:
            continue
        output = child/'output'
        if not os.path.lexists(output):
            continue
        output_entry = directory(output)
        entry['output'] = output_entry
        assert output_entry['is_directory'] and not output_entry['is_symlink']
        for job in sorted(output.iterdir()):
            assert job.name.startswith('mix-job-') and len(job.name) == 40 and len(direct) < 4
            job_entry = directory(job)
            assert job_entry['is_directory'] and not job_entry['is_symlink']
            manifest = job/'result.json'
            direct.append({'job': job_entry, 'manifest': leaf(manifest)})
    globbed = sorted(base.glob('*/output/mix-job-*/result.json'))
    assert len(globbed) <= 8
    lexical = []
    for path in globbed:
        lexical.append({'path': str(path), 'leaf_lstat': fields(path.lstat()),
                        'test_directory_lstat': fields(path.parents[2].lstat()),
                        'test_directory_is_symlink': path.parents[2].is_symlink()})
    result = {'schema': 'natural-five-current-collection-probe-v1',
              'scope': 'Current read-only metadata; no historical owner continuity inferred.',
              'candidate_root': str(HERE), 'records': records, 'direct_test_directories': dirs,
              'original_glob_results': lexical, 'direct_nonlink_manifests': direct,
              'direct_nonlink_manifest_count': len(direct), 'test_outcome_qualified': False}
    for path, original, ancestry, raw in held:
        assert fields(path.lstat()) == original and parents(path) == ancestry and path.read_bytes() == raw
        assert fields(path.lstat()) == original and parents(path) == ancestry
    tick()
    encoded = json.dumps(result, sort_keys=True, allow_nan=False)
    assert len(encoded.encode()) <= 256 * 1024
    print(encoded, flush=True)
    tick()
    for path, original, ancestry, raw in held:
        assert fields(path.lstat()) == original and parents(path) == ancestry and path.read_bytes() == raw
        assert fields(path.lstat()) == original and parents(path) == ancestry


if __name__ == '__main__':
    main()
