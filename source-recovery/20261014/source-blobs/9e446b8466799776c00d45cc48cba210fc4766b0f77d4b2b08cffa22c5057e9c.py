import hashlib, json, os, subprocess
from pathlib import Path, PurePosixPath
root=Path(__file__).resolve().parent.parent
out=root/'.runtime/adjacent-workflow-root-installation.json'
assert not out.exists()
def ref(path):
    p=root/path; b=p.read_bytes()
    return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):
    assert ref(row['path'])=={k:row[k] for k in ('path','bytes','sha256')}
    return (root/row['path']).read_bytes()
assert subprocess.run(['git','diff','--cached','--name-only'],cwd=root,capture_output=True,check=True).stdout==b''
base='development/adjacent-set-ci-qualification-candidate/activation_preparation/'
prep=ref(base+'SOURCE-PREPARATION-FREEZE.json')
assert (prep['bytes'],prep['sha256'])==(6630,'37a6d0dc4aa2706c9c0286aa433323684279bb5583b0e334e155bb85520d08ed')
d=json.loads(check(prep))
for r in d['files']+d['external_files']:check(r)
c=json.loads((root/base/'CONTRACT.json').read_bytes())
held=[]
for item in c['workflow_installations']:
    raw=check(item['template']); old=check(item['predecessor'])
    assert old==check(item['literal_predecessor_archive'])
    held.append((item,raw,old,(root/item['canonical_path']).stat()))
for item,raw,old,before in held:
    path=root/item['canonical_path']
    with path.open('r+b') as stream:
        s=os.fstat(stream.fileno())
        assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
        assert stream.read()==old
        stream.seek(0);stream.write(raw);stream.truncate();stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==raw
    now=path.stat(); assert (now.st_dev,now.st_ino)==(before.st_dev,before.st_ino)
stage=json.loads((root/base/'STAGE-PLAN.json').read_bytes())
rows={r['path']:{k:r[k] for k in ('path','bytes','sha256')} for r in stage['rows']}
assert len(rows)==548
for r in rows.values():check(r)
for path in stage['root_owned_final_document_paths']:rows[path]=ref(path)
publisher='development/adjacent-set-evidence-publication-candidate/'
freeze=publisher+'SOURCE-NAMESPACE-SUCCESSOR-FREEZE.json'
fd=json.loads((root/freeze).read_bytes())
for r in fd['files']:
    assert r['path'].startswith(publisher)
    check(r);rows[r['path']]={k:r[k] for k in ('path','bytes','sha256')}
rows[freeze]=ref(freeze)
registry=ref('evidence/cloud/2026-10-07/RECEIPTS.json')
assert (registry['bytes'],registry['sha256'])==(849907,'0b17e470bd0cce25c9e4cc5b13e3c9931db6447fd3c45adb30087f652ae6c491')
rj=json.loads(check(registry)); assert len(rj['files'])==1431
assert len(rj['files'][1395:])==36
for item in rj['files'][1395:]:
    path=item['tracked_path']; assert path.startswith('evidence/cloud/2026-10-09/adjacent-set/')
    r={'path':path,'bytes':item['bytes'],'sha256':item['sha256']};check(r);rows[path]=r
rows[registry['path']]=registry
for path in rows:
    s=PurePosixPath(path); assert not s.is_absolute() and '..' not in s.parts and '\\' not in path
    assert not path.startswith(('.runtime/','.venv/','models/'))
    assert s.suffix not in ('.wav','.mp3','.flac','.pt','.pth','.onnx','.safetensors','.zip')
for r in rows.values():check(r)
plan={'schema':'root-exact-adjacent-stage-plan-v1','status':'workflows_installed_staging_not_yet_invoked','rows':[rows[k] for k in sorted(rows)],'reviewed_activation_preparation':prep,'workflow_installations':[{'canonical':ref(i['canonical_path']),'template':i['template'],'predecessor':i['predecessor']} for i,_,_,_ in held],'merge_clearance':False}
with out.open('xb') as f:f.write((json.dumps(plan,indent=2,sort_keys=True)+'\n').encode())
with (root/'.runtime/adjacent-stage-root-paths.nul').open('xb') as f:f.write(b'\0'.join(k.encode() for k in sorted(rows))+b'\0')
print(json.dumps({'installed_workflows':2,'exact_stage_paths':len(rows),'source_stage_rows':548,'new_registered_evidence':36,'git_staged':False,'merge_clearance':False}))
