"""Preserve completed one-use cleanup evidence only; never execute or remove files."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'.runtime/cleanup-postf058-preparation'
dest=ROOT/'evidence/cleanup/postf05890c'
assert not dest.exists()
def identity(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
freeze=(source/'READ-ONLY-FREEZE.json').read_bytes()
assert identity(freeze)=={'bytes':1073,'sha256':'a2b36d818d1c8792db03d2cd9e29679a7ab610e1aa1a9b39fa044d921c9628fc'}
expected={**json.loads(freeze)['files'],
    'root_validate.py':{'bytes':5369,'sha256':'16221796fc5e351e1fd27e9f255e0f835f25cc11fa0c18738ffa23dd35de3b8c'},
    'root_delete_exact.ps1':{'bytes':2649,'sha256':'5161fddd7a103ce71d4ec0a99d4ce79605a4434dfae405e97e8a42f148fed7ac'},
    'independent-postflight.json':{'bytes':10641,'sha256':'92bd0a63443e63f77e700f58b0c27826a8be5cf7c8439069fbfef6b9faff4236'}}
names=list(expected)+['READ-ONLY-FREEZE.json','ROOT-LAUNCH-SOURCE-FREEZE.json','ROOT-PREFLIGHT.json','ROOT-DELETED-FILES.json','ROOT-POSTFLIGHT.json']
assert len(names)==len(set(names))==12
assert {p.name for p in source.iterdir() if p.is_file()}==set(names)
post=json.loads((source/'ROOT-POSTFLIGHT.json').read_bytes())
assert post['status']=='31_exact_duplicates_deleted_214_authorities_unchanged'
ledger=json.loads((source/'ROOT-DELETED-FILES.json').read_text(encoding='utf-8-sig'))
assert ledger['status']=='exact_files_deleted_postflight_passed'
assert len(ledger['files'])==31 and sum(r['bytes'] for r in ledger['files'])==452303
assert all(not Path(r['path']).exists() for r in ledger['files'])
dest.mkdir()
records=[]
for name in names:
    raw=(source/name).read_bytes()
    observed=identity(raw)
    if name in expected: assert observed==expected[name],name
    with (dest/name).open('xb') as stream: stream.write(raw)
    assert (dest/name).read_bytes()==raw
    records.append({'file':name,**observed})
manifest={'status':'completed_cleanup_exact_historical_metadata_copies',
    'publication_commit_at_removal':post['published_commit'],'removed_files':31,
    'removed_logical_bytes':452303,'removed_directories':0,'cumulative_files':1183,
    'cumulative_logical_bytes':210058224,'independently_verified_retained_authorities':214,
    'production_rows':127,'records':records,
    'limits':'Logical duplicate bytes only; physical disk-free delta not measured. Original media/models/environments and active source excluded. Never replay this historical executor.'}
(dest/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
(dest/'ARCHIVE-NOTE.md').write_text('''# Completed eighth local cleanup

After verified f05890c publication, the fresh native PowerShell executor ran once and exited 0. It removed exactly 31 published temporary duplicates: 13 local-pulse candidates and 18 admission candidates, totaling 452,303 logical bytes. No directories were removed. Immediate original physical, size and SHA checks preceded each individual LiteralPath removal.

Independent Python 3.14.5 postflight verified the journal, exact absence, retained physical directories, all 31 working/index/committed counterparts, and all 214 retained authorities including every current production127 row. Original physical expectations were not normalized or rebased. The cumulative total is 1,183 removed files and 210,058,224 logical bytes. Physical free-space change was not measured.

These are exact historical records. Never replay this executor or allowlist. Original music, models, runtimes, environments, raw evidence and active source remain excluded. GitHub source publication does not preserve ignored assets or establish musical quality.
''',encoding='utf-8')
text='''
## Eighth local cleanup completed

Fresh native removal and independent postflight passed: 31 published temporary duplicates /452,303 logical bytes, zero directories. All 31 published working/index/f058 commit counterparts and 214 protected original authorities remained exact, including all127 production rows. The executor ran once; no old operation was replayed.

Cumulative eight batches:1,183 files /210,058,224 logical bytes. Original media, models, environments, current source and raw evidence remain protected. Physical disk-free change was not measured.

[Exact cleanup manifest](../evidence/cleanup/postf05890c/MANIFEST.json).
'''
for target in (ROOT/'docs/PROGRESS.md',ROOT/'docs/REPOSITORY-TRANSFER.md'):
    with target.open('a',encoding='utf-8',newline='') as stream: stream.write(text)
print(json.dumps({'exact_records':12,'removed_files':31,'logical_bytes':452303,'cumulative_files':1183,'cumulative_logical_bytes':210058224}))
