"""Freeze a new exact published-metadata allowlist; performs no deletion."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
COMMIT = 'a9e0acee9d25063980b5e9ba89d195d6e3c88641'
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
spec=importlib.util.spec_from_file_location('_read_only_previous_cleanup',ROOT/'.runtime/validate_post494_cleanup.py')
previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
assert git('rev-parse','HEAD').decode().strip()==COMMIT
assert git('rev-parse','origin/main').decode().strip()==COMMIT
assert git('ls-remote','origin','refs/heads/main').split()==[COMMIT.encode(),b'refs/heads/main']
receipt_raw=git('show',COMMIT+':evidence/cloud/2026-10-07/RECEIPTS.json')
records=json.loads(receipt_raw)['files']
old_retained=json.loads((ROOT/'.runtime/post494-retained-snapshot.json').read_bytes())['files']
protected={str(Path(row['path'])) for row in old_retained}
def frozen(path):
    info=previous.physical(path);raw=path.read_bytes()
    previous.verify_file(path,len(raw),sha(raw))
    after=previous.physical(path)
    if previous.stamp(info)!=previous.stamp(after):raise ValueError('Changed during inventory')
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw),'st_dev':info.st_dev,
            'st_ino':info.st_ino,'st_nlink':info.st_nlink,
            'st_mtime_ns':info.st_mtime_ns,'st_ctime_ns':info.st_ctime_ns}
retained=[frozen(Path(row['path'])) for row in old_retained]
candidates=[];seen=set();missing=0
for row in records:
    path=Path(row['original_local_path'])
    if not path.is_relative_to(ROOT/'.runtime/cloud-reports') or str(path) in protected:
        continue
    try:path.lstat()
    except FileNotFoundError:missing+=1;continue
    if str(path) in seen:continue
    seen.add(str(path));item=frozen(path)
    if (item['bytes'],item['sha256'])!=(row['bytes'],row['sha256']):
        raise ValueError('Published original differs: '+str(path))
    counterpart=ROOT/row['tracked_path']
    previous.verify_file(counterpart,row['bytes'],row['sha256'])
    blob=git('show',COMMIT+':'+row['tracked_path'])
    if (len(blob),sha(blob))!=(row['bytes'],row['sha256']):raise ValueError('Commit differs')
    item.update(preserved_counterpart=row['tracked_path'],
                git_blob_sha1=git('rev-parse',COMMIT+':'+row['tracked_path']).decode().strip(),
                reason='Exact local metadata duplicate with verified published counterpart',
                required_before_delete='Fresh physical/hash/committed counterpart and native process observation; individual LiteralPath deletion only')
    candidates.append(item)
if not candidates:raise ValueError('No fresh candidate duplicates')
packet={'schema':'djai.read-only-metadata-cleanup-allowlist.v1',
        'status':'inventory_only_no_deletion_executed','published_commit':COMMIT,
        'source_receipts_records':len(records),'source_receipts_sha256':sha(receipt_raw),
        'fixed_root':str(ROOT),'fixed_metadata_root':str(ROOT/'.runtime/cloud-reports'),
        'candidate_files':candidates,'retained_files':retained,
        'directories_allowed_for_deletion':[],
        'protected_scope':'All unlisted files, active source, media, models, environments, inputs and bundles retained',
        'missing_published_originals_skipped':missing,
        'limitations':'Logical file sizes only; no disk-free measurement or exhaustive open-handle observation'}
allow=ROOT/'.runtime/read-only-cleanup-a9e0ace.json'
ret=ROOT/'.runtime/posta9-retained-snapshot.json'
raw=(json.dumps(packet,indent=2)+'\n').encode();allow.write_bytes(raw)
ret_raw=(json.dumps({'scope':'23 retained local original authorities freshly frozen',
        'manifest_sha256':sha(raw),'files':retained},indent=2)+'\n').encode();ret.write_bytes(ret_raw)
source=(ROOT/'.runtime/validate_post494_cleanup.py').read_text(encoding='utf-8')
source=source.replace('post-494','post-a9e0ace').replace('4945154140512760e341c212daf728fb83930409',COMMIT)
source=source.replace('read-only-cleanup-4945154.json',allow.name).replace('post494-retained-snapshot.json',ret.name)
source=source.replace('269140',str(len(raw))).replace('61673e24820d4a5e7d6576822354405b29fd8e12926c2c1bfa6875b480710f8e',sha(raw))
source=source.replace('10312',str(len(ret_raw))).replace('0d7ad62af142d330a8d52615d84fcf790914954129383dc3db6503e20c5d15e0',sha(ret_raw))
source=re.sub(r'\b297\b',str(len(candidates)),source)
(ROOT/'.runtime/validate_posta9_cleanup.py').write_text(source,encoding='utf-8',newline='\n')
print(json.dumps({'candidate_files':len(candidates),'logical_bytes':sum(r['bytes'] for r in candidates),
                 'allowlist_bytes':len(raw),'allowlist_sha256':sha(raw),'retained_files':len(retained)},sort_keys=True))
