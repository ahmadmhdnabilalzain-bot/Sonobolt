import hashlib, json
from pathlib import Path, PurePosixPath
root=Path(__file__).resolve().parent.parent
p=root/'development/artbeat-timing-diagnostic-candidate/SOURCE-PROPOSAL.json'
raw=p.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(9955,'0b0b6ddb5e0c22700e5b79338e36ce395a4656c9a11712db410479a938a34d77')
d=json.loads(raw); rows=d['owned']+d['external']
assert len(rows)==50 and len({r['path'] for r in rows})==50
retained={}
def physical(leaf):
    s=leaf.stat()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
for r in rows:
    s=PurePosixPath(r['path']); assert not s.is_absolute() and '..' not in s.parts
    leaf=root/r['path']; before=physical(leaf); body=leaf.read_bytes()
    assert physical(leaf)==before
    assert (len(body),hashlib.sha256(body).hexdigest())==(r['bytes'],r['sha256'])
    retained[r['path']]=(before,body)
protocol=json.loads(retained['development/artbeat-timing-diagnostic-candidate/DIAGNOSTIC-PROTOCOL.json'][1])
assert protocol['fixed_case_ids']==['02','03','04','05','06','15','16','23']
assert len(protocol['finite_implementation_controls'])==8
assert protocol['execution']['guard_seconds']==600 and protocol['execution']['rss_limit_mib']==3072
assert protocol['execution']['new_model_forward_passes']==protocol['execution']['new_decoders']==0
assert protocol['status']=='inactive_source_only_outcome_informed_diagnostic_not_validation'
for spelling,(before,body) in retained.items():
    leaf=root/spelling
    assert physical(leaf)==before and leaf.read_bytes()==body and physical(leaf)==before
out=root/'.runtime/artbeat-timing-diagnostic-root-method-review'; out.mkdir(exist_ok=False)
receipt={'status':'clear_bounded_method_only_not_dispatch_ready','source_proposal':{'path':p.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'checked':50,'scope':'literal metadata/source hashing, human-readable method review; no project import, media, labels, models or numerical execution','prior_check':'generic freeze inspector refused different owned/external schema with KeyError; this explicit schema check completed; original source untouched','findings':['Fixed all8, zero new forwards/decoders and original coordinates preserved.','Complete per-channel reference-free features must be frozen for all8 before reference access.','Original scored experiment reproduced without offsets, corrected score, fitted warp or exclusions.','Outcome-informed reused data cannot establish held-out validation or timestamp origin; unresolved alternatives retained.','Eight declared implementation controls remain requirements, not passes.'],'remaining':['Implement new source epoch and finite controls.','Guarded actual controls and independent review.','Fresh runtime admission and exact one root-selected cloud command.'],'musical_provider_activation':False,'dispatch_ready':False}
with (out/'REVIEW.json').open('xb') as f:f.write((json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode())
print('50 literal references checked pre/post; bounded diagnostic method clear, implementation and runtime still absent')
