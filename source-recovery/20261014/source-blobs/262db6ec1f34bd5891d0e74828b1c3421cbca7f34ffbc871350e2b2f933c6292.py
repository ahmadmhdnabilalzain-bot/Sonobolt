"""Copy only one fixed source-only initial word-planner packet to cloud."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
REMOTE = '/workspaces/djai-engine'
SPACE = 'djai-development-6v9g59vpxqjj25jg9'
REL = 'development/observed-word-planner-candidate'


def run(args):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(repr(args) + '\n' + result.stdout + result.stderr)
    return result.stdout


def main():
    expected_bytes, expected_sha = int(sys.argv[1]), sys.argv[2]
    freeze = ROOT / REL / 'INITIAL-RED-FREEZE.json'
    raw = freeze.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (expected_bytes, expected_sha)
    document = json.loads(raw)
    rows = document['files']
    paths = [freeze]
    for name, row in rows.items():
        path = freeze.parent / name
        assert path.resolve().is_relative_to(freeze.parent.resolve())
        contents = path.read_bytes()
        assert (len(contents), hashlib.sha256(contents).hexdigest()) == (row['bytes'], row['sha256']), name
        paths.append(path)
    aliases = [name for name in document['external_files']
               if name.startswith('.runtime/cloud-reports/accepted-word-fixed-green-')]
    assert len(aliases) == 4
    for name in aliases:
        path = ROOT / name
        row = document['external_files'][name]
        contents = path.read_bytes()
        assert (len(contents), hashlib.sha256(contents).hexdigest()) == (row['bytes'], row['sha256'])
        paths.append(path)
    paths.append(ROOT / '.runtime/check_optional_budget_freeze.py')
    parents = sorted({REMOTE + '/' + p.parent.relative_to(ROOT).as_posix() for p in paths})
    assert all(' ' not in p and "'" not in p for p in parents)
    run(['gh', 'codespace', 'ssh', '-c', SPACE, '--', 'mkdir -p ' + ' '.join(parents)])
    def copy(path):
        destination = 'remote:' + REMOTE + '/' + path.relative_to(ROOT).as_posix()
        run(['gh', 'codespace', 'cp', '-c', SPACE, '--', '-O', '-T', str(path), destination])
        return path.relative_to(ROOT).as_posix()
    with ThreadPoolExecutor(max_workers=4) as pool:
        copied = list(pool.map(copy, paths))
    assert freeze.read_bytes() == raw
    print(json.dumps({'copies_completed_exit_zero':len(copied), 'paths':copied,
                      'freeze_bytes':expected_bytes, 'freeze_sha256':expected_sha}))


if __name__ == '__main__':
    main()
