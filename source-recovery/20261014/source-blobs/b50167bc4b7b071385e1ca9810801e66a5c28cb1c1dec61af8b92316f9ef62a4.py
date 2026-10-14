"""Archive completed cleanup metadata only; no removal or executor replay."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = ROOT/'.runtime/cleanup-postceef54-compact-preparation'
destination = ROOT/'evidence/cleanup/postceef54b'
assert not destination.exists()
freeze_raw = (source/'READ-ONLY-FREEZE.json').read_bytes()
assert (len(freeze_raw), hashlib.sha256(freeze_raw).hexdigest()) == (1032, '7c7735a85ccf447774eaed903852cfebfae738eed0a0d6e1ba9f6bf8c4bf0389')
declared = json.loads(freeze_raw)['files']
expected = {**declared,
 'root_validate.py': {'bytes': 5476, 'sha256': '14ac18d3c980f4e7f7307b285eda4ece9038abff699501ea2b2aefcb93bcb43e'},
 'root_delete_exact.ps1': {'bytes': 2575, 'sha256': '57b4d4dd453f3631175c7b1b3e3955f49f9092fda6af51c27563fdc62e08b1df'},
 'independent-postflight.json': {'bytes': 10264, 'sha256': '21375d43e9a654571195b9d61bc86949825463412eed4ec89a3beb8853ccfa82'}}
names = list(expected)+['READ-ONLY-FREEZE.json','ROOT-PREFLIGHT.json','ROOT-DELETED-FILES.json','ROOT-POSTFLIGHT.json']
assert len(names) == len(set(names)) == 11
post = json.loads((source/'ROOT-POSTFLIGHT.json').read_bytes())
assert post['status'] == 'exact_32_duplicates_deleted_retained_authorities_unchanged'
ledger = json.loads((source/'ROOT-DELETED-FILES.json').read_text(encoding='utf-8-sig'))
assert ledger['status'] == 'exact_files_deleted_postflight_passed'
assert len(ledger['files']) == 32 and sum(r['bytes'] for r in ledger['files']) == 425352
assert all(not Path(r['path']).exists() for r in ledger['files'])
destination.mkdir()
records = []
for name in names:
    path = source/name
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    identity = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if name in expected:
        assert identity == expected[name], name
    with (destination/name).open('xb') as stream:
        stream.write(raw)
    assert (destination/name).read_bytes() == raw
    records.append({'file': name, **identity})
manifest = {'status': 'completed_cleanup_exact_historical_metadata_copies',
    'publication_commit_at_removal': post['published_commit'], 'removed_files': 32,
    'removed_logical_bytes': 425352, 'removed_directories': 0,
    'cumulative_files': 1152, 'cumulative_logical_bytes': 209605921,
    'independently_verified_retained_authorities': 192, 'production_rows': 121,
    'records': records, 'limits': 'Logical bytes only. No physical free-space, exhaustive open-handle, model/environment leaf audit or product acceptance claim.'}
(destination/'MANIFEST.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
(destination/'ARCHIVE-NOTE.md').write_text('''# Completed seventh local cleanup

After exact ceef54b publication, the native PowerShell executor completed once with exit 0. It removed only 32 individually listed staging duplicates (425,352 logical bytes), with original file and ancestor identities checked immediately before each removal. Both staging directories remain. A per-file journal and distinct failure recovery state were present.

Independent Python 3.14.5 postflight checked the exact 32-file journal, absence of each original, working/index/committed archive bytes, and 192 retained original physical and byte authorities including the 121 production rows. The total across seven cleanups is 1,152 files / 209,605,921 logical bytes. Physical disk-free change was not measured.

These are exact historical metadata copies. Do not replay either executor or its old allowlist: targets are already absent. The original physical expectations describe the completed Windows epoch and must not be rebound. Original music, models, environments, active source, current pilots, raw evidence and unpublished work were excluded. GitHub source publication does not preserve ignored assets or establish musical quality.
''', encoding='utf-8')
text = '''
## Seventh local cleanup completed and independently verified

Native PowerShell completed once with exit0, removing32 exact published staging duplicates/425352logicalB and no directories. Fixed Python3.14.5 independently verified original file/ancestor identities, working/index/ceef54b archives, exact absence and journal, and192retained authorities including121production rows. No old executor was replayed.

Cumulative1152files/209605921logicalB. This is logical accounting, not measured physical disk-free change, exhaustive open-handle coverage or model/environment leaf qualification. Active/unpublished source, music, models, environments and raw evidence remain protected.

[Exact completed cleanup manifest](../evidence/cleanup/postceef54b/MANIFEST.json).
'''
with (ROOT/'docs/PROGRESS.md').open('a', encoding='utf-8', newline='') as stream:
    stream.write(text)
active = ROOT/'docs/ACTIVE-CHECKPOINT.md'
raw = active.read_bytes()
old = b'Independent postflight\r\nis pending.' if b'\r\n' in raw else b'Independent postflight\nis pending.'
assert raw.count(old) == 1
replacement = b'Independent postflight completed and matched all original expectations.'
active.write_bytes(raw.replace(old,replacement))
print(json.dumps({'exact_records': len(records), **{k: manifest[k] for k in ('removed_files','removed_logical_bytes','cumulative_files','cumulative_logical_bytes')}}))
