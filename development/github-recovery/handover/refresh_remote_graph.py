"""Read-only GitHub/ref and local object reachability proof; no application imports."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REPO = 'ahmadmhdnabilalzain-bot/djai-engine'
RELAY = 'C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/github-sync.git'

def api(path, paged=False):
    command = ['gh', 'api', 'repos/' + REPO + path]
    if paged:
        command += ['--paginate', '--slurp']
    value = json.loads(subprocess.check_output(command, timeout=120))
    return [row for page in value for row in page] if paged else value

def refs():
    rows = api('/git/matching-refs/heads/', True) + api('/git/matching-refs/tags/', True)
    result = {}
    for row in rows:
        name, sha = row['ref'], row['object']['sha']
        assert name.startswith(('refs/heads/', 'refs/tags/'))
        assert re.fullmatch('[0-9a-f]{40}', sha) and name not in result
        result[name] = sha
    assert result
    return result

def git(*args, data=None):
    return subprocess.check_output(['git', '--no-replace-objects', '--git-dir=' + RELAY,
        *args], input=data, timeout=240)

assert api('')['private'] is True
before = refs()
for name, sha in before.items():
    local = name.replace('refs/heads/', 'refs/remotes/origin/', 1) if name.startswith('refs/heads/') else name
    assert git('rev-parse', '--verify', local).decode().strip() == sha
objects = git('rev-list', '--objects', '--stdin', data=('\n'.join(sorted(set(before.values()))) + '\n').encode())
keys = sorted({line.split(b' ', 1)[0].decode() for line in objects.splitlines()})
assert keys and all(re.fullmatch('[0-9a-f]{40}', key) for key in keys)
typed = git('cat-file', '--batch-check=%(objectname) %(objecttype)', data=('\n'.join(keys) + '\n').encode())
types = dict(line.decode().split(' ', 1) for line in typed.splitlines())
assert set(types) == set(keys) and set(types.values()) <= {'blob', 'tree', 'commit', 'tag'}
assert refs() == before
result = {'schema': 'djai-fresh-GitHub-reachability-v1', 'live_refresh_performed': True,
    'verified_utc': datetime.now(timezone.utc).isoformat(), 'repository': REPO,
    'repository_private': True, 'pinned_remote_refs': before,
    'reachable_blob_sha1': sorted(key for key, kind in types.items() if kind == 'blob'),
    'reachable_commit_sha1': sorted(key for key, kind in types.items() if kind == 'commit'),
    'all_reachable_object_count': len(keys), 'remote_ref_readback_unchanged': True,
    'local_fetched_refs_exactly_joined_to_API': True, 'application_execution': False}
path = Path(sys.argv[1])
with path.open('xb') as stream:
    stream.write((json.dumps(result, indent=2, sort_keys=True) + '\n').encode())
raw = path.read_bytes()
print(json.dumps({'graph': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
    'remote_refs': len(before), 'reachable_blobs': len(result['reachable_blob_sha1']),
    'reachable_commits': len(result['reachable_commit_sha1']), 'application_execution': False}))
