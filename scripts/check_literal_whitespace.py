"""Check the complete qualified-baseline range; preserve three exact raw fixtures."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

BASELINE = '2b3efd9f0a09a75e29c41854027072441bc82820'
FIXTURE_BYTES = 77804
FIXTURE_SHA = '030f1b7ad7b13bbfbb5f7b5b2e7c33c38d446933da6bd3bb0a6f79fc3ca01b33'
PATHS = (
    'development/adjacent-set-ci-qualification-candidate/fixtures/original-244-connected-tests.xml',
    'development/merge-qualification-candidate/fixtures/original-244-connected-tests.xml',
    'development/merge-qualification-controls-successor/fixtures/original-244-connected-tests.xml',
)
MAX_DIAGNOSTICS = 1024 * 1024


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    ancestors = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not stat.S_ISLNK(item.st_mode)
                and not getattr(item, 'st_file_attributes', 0) & 1024,
                'Original fixture ancestor is linked or invalid.')
        ancestors.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    item = path.lstat()
    require(stat.S_ISREG(item.st_mode) and item.st_nlink == 1
            and not getattr(item, 'st_file_attributes', 0) & 1024
            and item.st_size == FIXTURE_BYTES, 'Original fixture leaf is not exact regular data.')
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns, tuple(ancestors))


def read_fixture(path):
    original = identity(path)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        # Preserve full pathname proofs. Windows FD/path ctime is not equivalent.
        require((opened.st_dev, opened.st_ino, opened.st_mode, opened.st_nlink,
                 opened.st_size, opened.st_mtime_ns) == original[:6],
                'Fixture descriptor differs from the original pathname.')
        raw = stream.read(FIXTURE_BYTES + 1)
    require(identity(path) == original and len(raw) == FIXTURE_BYTES
            and hashlib.sha256(raw).hexdigest() == FIXTURE_SHA,
            'Original literal fixture bytes changed.')
    return raw, original


def evaluate(returncode, stdout, stderr, originals):
    """Only Git's exact trailing-whitespace pairs on immutable raw lines qualify."""
    require(isinstance(stdout, bytes) and isinstance(stderr, bytes)
            and len(stdout) <= MAX_DIAGNOSTICS and len(stderr) <= MAX_DIAGNOSTICS,
            'Git diagnostics exceeded the original bounded byte scope.')
    require(not stderr, 'Git stderr is an unqualified upstream error.')
    if returncode == 0:
        require(not stdout, 'Successful Git check emitted unexpected diagnostics.')
        return 0
    require(returncode == 2 and stdout and stdout.endswith(b'\n'),
            'Git check failed without the exact recognized warning outcome.')
    lines = stdout.split(b'\n')[:-1]
    require(len(lines) % 2 == 0 and len(lines) <= 2000,
            'Malformed or excessive Git whitespace diagnostics.')
    seen = set()
    for header, content in zip(lines[::2], lines[1::2]):
        match = re.fullmatch(rb'([A-Za-z0-9_./-]+):([1-9][0-9]*): trailing whitespace\.', header)
        require(match is not None, 'Unexpected whitespace warning kind or malformed diagnostic.')
        name, number = match[1].decode('ascii'), int(match[2])
        require(name in PATHS and name in originals, 'Whitespace warning outside the exact three fixtures.')
        key = (name, number)
        require(key not in seen, 'Duplicate whitespace diagnostic refused.')
        seen.add(key)
        source_lines = originals[name][0].split(b'\n')
        require(number <= len(source_lines) and content == b'+' + source_lines[number - 1]
                and content.endswith((b' ', b'\t')),
                'Warning does not quote its exact original trailing-whitespace line.')
    return len(seen)


def check(repo, expected_sha, run=subprocess.run, emit=None):
    """Production Git/physical checks; run is an explicit software-test boundary."""
    repo = Path(repo).resolve()
    require(re.fullmatch('[0-9a-f]{40}', expected_sha), 'Exact current commit SHA required.')
    originals = {name: read_fixture(repo / name) for name in PATHS}

    def call(args):
        result = run(['git', '--no-pager', '-c', 'color.ui=false', *args], cwd=repo,
                     capture_output=True, timeout=30, check=False, shell=False)
        require(len(result.stdout) <= MAX_DIAGNOSTICS and len(result.stderr) <= MAX_DIAGNOSTICS,
                'Bounded Git command output required.')
        return result

    def success(args):
        result = call(args)
        if (result.returncode != 0 or result.stderr) and emit is not None:
            emit(result.stdout, result.stderr)
        require(result.returncode == 0 and not result.stderr, 'Required read-only Git authority command failed.')
        return result.stdout

    try:
        require(success(['rev-parse', 'HEAD']).strip() == expected_sha.encode(), 'Current HEAD differs.')
        require(success(['cat-file', '-t', BASELINE]).strip() == b'commit', 'Qualified baseline commit unavailable.')
        success(['merge-base', '--is-ancestor', BASELINE, expected_sha])
        for name in PATHS:
            require(success(['show', expected_sha + ':' + name]) == originals[name][0],
                    'Committed fixture differs from its exact original working bytes.')
        result = call(['-c', 'core.whitespace=blank-at-eol,blank-at-eof,space-before-tab',
                       'diff', '--no-ext-diff', '--check', BASELINE, expected_sha])
        if emit is not None:
            emit(result.stdout, result.stderr)
        count = evaluate(result.returncode, result.stdout, result.stderr, originals)
        require(success(['rev-parse', 'HEAD']).strip() == expected_sha.encode(), 'HEAD changed during the check.')
        return count
    finally:
        # Every outcome, even empty ranges/upstream errors, retains all three originals.
        for name, held in originals.items():
            require(read_fixture(repo / name) == held, 'Original fixture changed during the complete check.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--expected-sha', required=True)
    args = parser.parse_args()

    def emit(stdout, stderr):
        sys.stdout.buffer.write(stdout); sys.stdout.buffer.flush()
        sys.stderr.buffer.write(stderr); sys.stderr.buffer.flush()

    count = check(Path.cwd(), args.expected_sha, emit=emit)
    print(f'Complete baseline-to-HEAD whitespace check: {count} byte-exact historical fixture warnings; no other warning accepted.')


if __name__ == '__main__':
    main()
