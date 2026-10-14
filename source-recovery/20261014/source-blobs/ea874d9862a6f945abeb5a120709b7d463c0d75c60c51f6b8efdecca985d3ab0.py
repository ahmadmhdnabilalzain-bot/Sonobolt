"""Seal fixed-eight selector only after the actual successor runtime qualification."""
import hashlib
import json
import os
from pathlib import Path

root=Path(__file__).resolve().parents[1]
cloud='/workspaces/djai-engine/'
def read(name,size,digest):
    raw=(root/name).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(size,digest)
    return raw
qname='.runtime/timing-extent-runtime429-independent-actual/QUALIFIED.json'
qraw=read(qname,18801,'06221781b169b63a5da8de5ad5b21aa4c04d4b23270b0880a7e368243c00daf2')
q=json.loads(qraw)
assert q['status']=='qualified_metadata_composition_original_captured_stream_scope'
runtime_ref=dict(path=cloud+'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json',
    bytes=7880943,sha256='842ab4edac16ede5a5f901a25c4e8a5d0861e2153f9785deb9ab3df3ab2ef62d')
rname='.runtime/timing-extent-runtime429-actual/runtime.json'
rraw=read(rname,runtime_ref['bytes'],runtime_ref['sha256'])
runtime=json.loads(rraw)
assert q['runtime']==runtime_ref and runtime['schema']=='artbeat-timing-diagnostic-runtime-admission-v1'
assert len(runtime['files'])==20709 and len(runtime['diagnostic_roles'])==13
sname='development/artbeat-timing-diagnostic-extent-candidate/implementation/SOURCE-EXTENT-FREEZE.json'
sraw=read(sname,79561,'d87ca6dc9e5467142e617250f85288d19668d6bb474029134099e2cd689202d7')
assert runtime['diagnostic_source_freeze_reference']==dict(path=cloud+sname,bytes=len(sraw),sha256=hashlib.sha256(sraw).hexdigest())
tname='development/artbeat-timing-diagnostic-extent-candidate/implementation/SELECTION-TEMPLATE.json'
raw=read(tname,11472,'b4028c3a3539c1e8e01ec5c85c72d0499aef80b867dccec0727fa9a26a5bf593')
old=b'"status": "inactive_pending_actual_controls_and_fresh_runtime"'
new=b'"status": "root_sealed_diagnostic_selection"'
assert raw.count(old)==1
payload=raw.replace(old,new)
before=json.loads(raw);after=json.loads(payload)
assert before.pop('status')=='inactive_pending_actual_controls_and_fresh_runtime'
assert after.pop('status')=='root_sealed_diagnostic_selection' and after==before
name='.runtime/cloud-reports/artbeat-timing-diagnostic-extent-selection.json'
out=root/name
assert all(p.is_dir() and not p.is_symlink() for p in out.parents)
with out.open('xb') as stream:
    opened=os.fstat(stream.fileno());stream.write(payload);stream.flush();os.fsync(stream.fileno())
held=out.lstat()
assert (held.st_dev,held.st_ino,held.st_mode)==(opened.st_dev,opened.st_ino,opened.st_mode)
assert held.st_nlink==1 and out.read_bytes()==payload
assert (root/qname).read_bytes()==qraw and (root/rname).read_bytes()==rraw
assert (root/sname).read_bytes()==sraw and (root/tname).read_bytes()==raw
selection_ref=dict(path=cloud+name,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest())
child=['.venv/bin/python','-B',cloud+'development/artbeat-timing-diagnostic-extent-candidate/implementation/run_diagnostic.py',
    '--runtime',runtime_ref['path'],'--runtime-bytes',str(runtime_ref['bytes']),'--runtime-sha256',runtime_ref['sha256'],
    '--selection',selection_ref['path'],'--selection-bytes',str(selection_ref['bytes']),'--selection-sha256',selection_ref['sha256']]
outer=['.venv/bin/python',cloud+'development/generated-intro-tempo-candidate/musical_qualification/guard_b03.py',
    '--minimum-launch-mib','1536','--',*child]
association=dict(schema='root-sealed-fixed-eight-extent-diagnostic-dispatch-v1',
    status='reviewable_sealed_selection_no_dispatch',runtime_reference=runtime_ref,selection_reference=selection_ref,
    runtime_qualification=dict(path=qname,bytes=len(qraw),sha256=hashlib.sha256(qraw).hexdigest()),
    source411=dict(path=sname,bytes=len(sraw),sha256=hashlib.sha256(sraw).hexdigest()),
    child_argv=child,outer_argv=outer,environment=dict(PYTHONPATH='src',PYTHONDONTWRITEBYTECODE='1'),
    no_forwards_or_new_postprocessors=True,scores_or_time_coordinates_changed=False,actual_dispatch_performed=False,
    provider_activated=False)
with (root/'.runtime/artbeat-timing-extent-diagnostic-dispatch-association.json').open('x',encoding='utf-8') as stream:
    stream.write(json.dumps(association,indent=2,sort_keys=True)+'\n')
print(json.dumps({'selection_reference':selection_ref,'only_status_changed':True,'dispatch_performed':False}))
