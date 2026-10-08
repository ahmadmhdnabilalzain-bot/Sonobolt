"""One-use root validation against the original independently reviewed cleanup proof."""
import importlib.util
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
COMMIT = 'ceef54b25c59baca903d318d4f24726d3e4e852a'
FREEZE = {'bytes': 1032, 'sha256': '7c7735a85ccf447774eaed903852cfebfae738eed0a0d6e1ba9f6bf8c4bf0389'}
helper_raw = (HERE/'prepare_read_only_audit.py').read_bytes()
assert len(helper_raw) == 12813 and hashlib.sha256(helper_raw).hexdigest() == 'a584eb108c0e4cfa643e1a90666e72e9b4c130f3f6bc15bcdeb60c02f40cd9ee'
spec = importlib.util.spec_from_file_location('cleanup_audit_helpers', HERE/'prepare_read_only_audit.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

def main():
    mode = sys.argv[1]
    assert mode in ('pre', 'post', 'one') and sys.version_info[:2] == (3, 14)
    raw, _ = helper.read_bound(HERE/'READ-ONLY-FREEZE.json')
    assert helper.digest(raw) == FREEZE
    freeze = json.loads(raw)
    for name, expected in freeze['files'].items():
        raw, _ = helper.read_bound(HERE/name)
        assert helper.digest(raw) == expected, name
    audit = json.loads((HERE/'READ-ONLY-AUDIT.json').read_bytes())
    allow = json.loads((HERE/'DELETE-ALLOWLIST.json').read_bytes())
    assert len(audit['rows']) == allow['count'] == 32
    assert sum(r['source']['bytes'] for r in audit['rows']) == allow['logical_bytes'] == 425352
    expected_allow = [{'path': r['source']['path'], 'bytes': r['source']['bytes'],
        'sha256': r['source']['sha256'], 'physical': r['source']['physical'],
        'archive_path': r['archive']['path'], 'archive_relative': r['archive_relative'],
        'git': r['git']} for r in audit['rows']]
    assert allow['files'] == expected_allow
    if mode == 'one':
        path = sys.argv[2]
        rows = [r for r in audit['rows'] if r['source']['path'] == path]
        assert len(rows) == 1 and (HERE/'ROOT-PREFLIGHT.json').is_file()
        for proof in (rows[0]['source'], rows[0]['archive']):
            _, observed = helper.read_bound(Path(proof['path']))
            assert observed == proof, proof['path']
        print(json.dumps({'status': 'original_physical_and_bytes_match_immediately_before_delete', 'path': path}))
        return
    names = [r['archive_relative'] for r in audit['rows']]
    indexed = helper.parse_git_rows(helper.git('ls-files', '--stage', '--', *names), index=True)
    committed = helper.parse_git_rows(helper.git('ls-tree', '-r', '--full-tree', COMMIT, '--', *names), index=False)
    assert set(indexed) == set(committed) == set(names)
    blobs = {oid: helper.digest(helper.git('cat-file', 'blob', oid)) for oid in set(indexed.values()) | set(committed.values())}
    for row in audit['rows']:
        name = row['archive_relative']
        assert indexed[name] == row['git']['index_blob'] and committed[name] == row['git']['commit_blob']
        expected = {k: row['source'][k] for k in ('bytes', 'sha256')}
        assert blobs[indexed[name]] == blobs[committed[name]] == expected
    proofs = [r['archive'] for r in audit['rows']] + audit['retained_authorities'] + [audit['family_manifest'], audit['production_manifest']]
    assert len(audit['retained_authorities']) == 192
    targets = {r['source']['path'] for r in audit['rows']}
    assert not targets & {r['path'] for r in proofs}
    if mode == 'pre':
        proofs += [r['source'] for r in audit['rows']]
    for proof in proofs:
        _, observed = helper.read_bound(Path(proof['path']))
        assert observed == proof, proof['path']
    for relative, count in audit['counts'].items():
        observed = {str(p) for p in helper.files_under(ROOT/relative)}
        expected = {p for p in targets if Path(p).is_relative_to(ROOT/relative)} if mode == 'pre' else set()
        assert observed == expected and (len(observed) == count if mode == 'pre' else not observed)
    if mode == 'post':
        assert all(not Path(p).exists() and not Path(p).is_symlink() for p in targets)
        assert (HERE/'ROOT-PREFLIGHT.json').is_file()
    assert helper.git('rev-parse', 'HEAD').decode().strip() == COMMIT
    assert helper.git('rev-parse', 'origin/main').decode().strip() == COMMIT
    if mode == 'pre':
        assert helper.git('ls-remote', 'origin', 'refs/heads/main').decode().split()[0] == COMMIT
        result = subprocess.run(['gh', 'api', 'repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main', '--jq', '.sha'], cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert result.stdout.decode().strip() == COMMIT
    receipt = {'status': 'fresh_preflight_clear_no_deletion' if mode == 'pre' else 'exact_32_duplicates_deleted_retained_authorities_unchanged',
        'observed_utc': datetime.now(timezone.utc).isoformat(), 'python': sys.version,
        'published_commit': COMMIT, 'files': 32, 'logical_bytes': 425352,
        'retained_authorities': 192, 'production_rows': 121,
        'original_physical_and_byte_expectations': 'matched without normalization or rebasing',
        'directory_deletion': False, 'physical_free_space_claim': False}
    with (HERE/('ROOT-PREFLIGHT.json' if mode == 'pre' else 'ROOT-POSTFLIGHT.json')).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt))

if __name__ == '__main__':
    main()
