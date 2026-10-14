"""Read-only stdlib verification of the root-run isolated foundation installation."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

ROOT = Path('C:/Users/Opera/Projects/DJAI')
TARGET = Path('C:/Users/Opera/Projects/DJAI-prepared-production-review')
SOURCE = ROOT / '.runtime/canonical128-isolated-installation-preparation'
ATTEMPT = SOURCE / 'attempt-0b8dcc86c83148ffb749ae54dba2d355'
OUT = ROOT / '.runtime/canonical128-isolated-installation-actual-review'
held = {}


def physical(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def parents(p):
    rows = []
    for q in p.parents:
        s = q.lstat()
        assert stat.S_ISDIR(s.st_mode) and not q.is_symlink() and not getattr(s, 'st_file_attributes', 0) & 1024
        rows.append([str(q), s.st_dev, s.st_ino, s.st_mode])
    return rows


def read(p, expected=None, retain=True):
    s = p.lstat(); identity = physical(s); ancestry = parents(p)
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not p.is_symlink()
    assert not getattr(s, 'st_file_attributes', 0) & 1024 and s.st_size <= 4 * 1024**2
    with p.open('rb') as stream:
        assert physical(os.fstat(stream.fileno())) == identity
        body = stream.read(4 * 1024**2 + 1)
        assert physical(os.fstat(stream.fileno())) == identity
    assert physical(p.lstat()) == identity and parents(p) == ancestry
    assert len(body) == identity[4]
    reference = {'path': str(p), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    if expected:
        assert all(reference[k] == expected[k] for k in ('bytes', 'sha256')), str(p)
        if 'physical' in expected:
            assert identity == expected['physical'] and ancestry == expected['parents'], str(p)
    proof = (identity, ancestry, body)
    if retain:
        if p in held:
            assert held[p] == proof
        held[p] = proof
    return body, reference


def load(p, expected=None):
    body, ref = read(p, expected)
    return json.loads(body), ref


def membership(root, rows, counts):
    for base, count in counts.items():
        actual = sorted(p.relative_to(root).as_posix() for p in (root/base).rglob('*.py'))
        expected = sorted(row['path'] for row in rows if row['path'].startswith(base+'/'))
        assert len(actual) == len(expected) == count and actual == expected


def git(*args):
    result = subprocess.run(['git', *args], cwd=TARGET, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            check=False, timeout=30)
    assert result.returncode == 0 and len(result.stdout) <= 1024**2, result.stderr.decode(errors='replace')
    return result.stdout


manifest, manifest_ref = load(SOURCE/'MANIFEST.json', {'bytes':126676,'sha256':'8d0a63a70d181dcd1809d6a362d05c840fd917e76086e34e128d6d4818e3c098'})
_, operator_ref = read(SOURCE/'install_once.py', {'bytes':9559,'sha256':'e79b43fa165177992e512235c270bbb5aeaa2194c8b20cb821d8c7c850579041'})
receipt, receipt_ref = load(ATTEMPT/'INSTALLED.json')
peer, peer_ref = load(ROOT/'.runtime/canonical128-isolated-installation-independent/SOURCE-REVIEW.json')
assert receipt['status'] == 'installed_review_only' and receipt['schema'] == 'canonical128-isolated-review-installed-v1'
assert receipt['source_epoch'] == {'production':128,'tests':127,'scripts':53}
assert receipt['head_unchanged'] == manifest['head']
assert Path(receipt['target_root']) == TARGET and Path(manifest['target_root']) == TARGET
assert all(receipt[key] is False for key in ('CI_pass','canonical_activation','natural_positive_acceptance'))
assert len(manifest['targets']) == len(receipt['targets']) == 21
assert [Path(row['path']).relative_to(TARGET).as_posix() for row in receipt['targets']] == [r['target'] for r in manifest['targets']]
references = {}
for key in ('plan_reference','source_review_reference','fullsuite_actual_reference','before_epoch_reference'):
    _, references[key] = read(ROOT/manifest[key]['path'], manifest[key])
for row in manifest['before_rows']:
    read(ROOT/row['path'], row)
membership(ROOT, manifest['before_rows'], {'src/djai':116,'tests':126,'scripts':53})
for row in manifest['after_rows']:
    read(TARGET/row['path'], row)
membership(TARGET, manifest['after_rows'], {'src/djai':128,'tests':127,'scripts':53})
prepared, _ = load(ATTEMPT/'PREPARED.json')
assert prepared['status'] == 'prepared_no_targets_replaced' and prepared['targets'] == manifest['targets']
backup = 0
for i, (target, installed) in enumerate(zip(manifest['targets'],receipt['targets'])):
    read(TARGET/target['target'], installed)
    read(ROOT/target['after']['path'], target['after'])
    journal, _ = load(ATTEMPT/f'installed-{i:02d}.json')
    assert journal == installed
    if target['before'] is not None:
        read(ATTEMPT/f'original-{backup:02d}.bin', target['before'])
        read(ROOT/target['rollback_reference']['path'], target['rollback_reference'])
        assert prepared['originals'][backup]['path'] == str(TARGET/target['target'])
        backup += 1
assert backup == 8 and len(prepared['originals']) == 8
expected_attempt = {'PREPARED.json','INSTALLED.json'} | {f'installed-{i:02d}.json' for i in range(21)} | {f'original-{i:02d}.bin' for i in range(8)}
assert {p.name for p in ATTEMPT.iterdir()} == expected_attempt
assert git('rev-parse','HEAD').decode().strip() == manifest['head']
assert git('branch','--show-current').decode().strip() == manifest['branch']
assert git('diff','--cached','--name-only','-z') == b''
assert git('diff','--check') == b''
status = [row for row in git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0') if row]
assert {line[3:] for line in status} == {r['target'] for r in manifest['targets']}
assert sum(line[:2] == ' M' for line in status) == 8
assert sum(line[:2] == '??' for line in status) == 13
for path, proof in list(held.items()):
    read(path)
membership(ROOT, manifest['before_rows'], {'src/djai':116,'tests':126,'scripts':53})
membership(TARGET, manifest['after_rows'], {'src/djai':128,'tests':127,'scripts':53})
result = {
    'schema':'canonical128-isolated-installation-actual-review-v1',
    'status':'verified_actual_isolated_review_installation',
    'reviewer_scope':'Installer author independently reread root-run original receipt/current files; separate nonauthor source peer is retained.',
    'manifest':manifest_ref, 'operator':operator_ref, 'original_installed_receipt':receipt_ref,
    'nonauthor_source_review':peer_ref, 'prior_actual_fullsuite':references['fullsuite_actual_reference'],
    'target_root':str(TARGET),'head':manifest['head'],'branch':manifest['branch'],
    'verified':{'exact_targets':21,'tracked_replacements':8,'new_files':13,'unchanged_authority_rows':295,
        'isolated_production':128,'isolated_permanent_tests':127,'isolated_scripts':53,'isolated_full_epoch':308,
        'original_owner_receipt_and_journal_joins':21,'rollback_originals':8,'exclusive_attempt_members':31,
        'index_empty':True,'git_diff_check_pass':True,'exact_dirty_target_set':True,'source_and_target_body_reproof_after_git':True},
    'scope':{'canonical_activation':False,'CI_run':False,'natural_positive_acceptance':False,
        'target_tests_or_imports_by_reviewer':False,'historical_qualifications_relabelled':False},
    'remaining':'Wait for the sealed natural/shared-kernel epoch before one coherent CI migration. Mandatory genuine public positive checks remain unchanged.'}
raw = (json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
out = OUT/'QUALIFIED.json'
with out.open('xb') as stream:
    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
assert out.read_bytes() == raw
print(json.dumps({'path':str(out),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'counts':result['verified']}))
