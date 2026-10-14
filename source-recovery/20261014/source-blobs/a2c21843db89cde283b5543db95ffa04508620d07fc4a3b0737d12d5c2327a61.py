"""Narrow source-only failed-attempt accounting; no candidate execution."""
from pathlib import Path
import ast, hashlib, json, re, shutil, zipfile
R=Path.cwd(); H=R/'.runtime/gtzan-final0-feature-comparison'; P=H/'payload'
S=H/'frozen-unexecuted-v1'; S.mkdir(exist_ok=False); (S/'payload').mkdir()
for p in P.iterdir():shutil.copyfile(p,S/'payload'/p.name)
for name in ('build_source.py','SOURCE-PROPOSAL.json','SOURCE10.zip','dispatch_once.py','feature_assessor.py','feature_controls.py','feature_model.py'):
    shutil.copyfile(H/name,S/name)
def ref(p,path=None):
    b=p.read_bytes();return {'path':path or p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
p=P/'run_assessment.py'; original=p.read_bytes(); s=original.decode()
changes=[("'model_calls':0,'model_loads':0,'audio_calls':0", "'model_calls':0,'model_completed_calls':0,'model_loads':0,'model_load_attempts':0,'audio_calls':0"),
    ('        frontend,load_record=load_existing_model(', '        outcome[\'model_load_attempts\']=1\n        frontend,load_record=load_existing_model('),
    ('            guard(); beat,down=frontend(torch.as_tensor(values.astype(np.float32)))\n            outcome[\'model_calls\']+=1',
     '            guard(); outcome[\'model_calls\']+=1\n            beat,down=frontend(torch.as_tensor(values.astype(np.float32)))\n            outcome[\'model_completed_calls\']+=1'),
    ("if outcome['model_calls']!=10 or outcome['model_loads']!=1:", "if outcome['model_calls']!=10 or outcome['model_completed_calls']!=10 or outcome['model_loads']!=1 or outcome['model_load_attempts']!=1:")]
for a,b in changes:
    assert s.count(a)==1,a;s=s.replace(a,b)
reverse=s
for a,b in reversed(changes):assert reverse.count(b)==1;reverse=reverse.replace(b,a)
assert reverse.encode()==original
ast.parse(s);p.write_bytes(s.encode())
freeze=json.loads((P/'SOURCE-FREEZE.json').read_bytes())
freeze['owned_files']=[ref(P/r['path'],r['path']) for r in freeze['owned_files']]
(P/'SOURCE-FREEZE.json').write_bytes(enc(freeze))
names=[r['path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']
zp=H/'SOURCE10.zip'
with zipfile.ZipFile(zp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n in names:z.writestr(n,(P/n).read_bytes())
with zipfile.ZipFile(zp) as z:assert z.namelist()==names and z.testzip() is None and all(z.read(n)==(P/n).read_bytes() for n in names)
op=H/'dispatch_once.py'; text=op.read_text()
for key,path in [('FREEZE',P/'SOURCE-FREEZE.json'),('ARCHIVE',zp)]:
    row=ref(path); text=re.sub(key+r'_BYTES=\d+',key+'_BYTES='+str(row['bytes']),text);text=re.sub(key+"_SHA='[a-f0-9]+'",key+"_SHA='"+row['sha256']+"'",text)
old="assert value['model_calls']==10 and value['model_loads']==1 and value['download_calls']==0"
new="assert value['model_calls']==value['model_completed_calls']==10 and value['model_loads']==value['model_load_attempts']==1 and value['download_calls']==0"
assert text.count(old)==1;text=text.replace(old,new);ast.parse(text);op.write_bytes(text.encode())
proposal=json.loads((H/'SOURCE-PROPOSAL.json').read_bytes())
for key,path in [('source_freeze',P/'SOURCE-FREEZE.json'),('source_archive',zp),('operator',op),('runner_reference',p)]:proposal[key]=ref(path)
proposal['invocation'][-3]=str(ref(op)['bytes']);proposal['invocation'][-1]=ref(op)['sha256']
proposal['preserved_unexecuted_predecessor_reference']=ref(S/'SOURCE-PROPOSAL.json')
proposal['narrow_accounting_successor']='Counts actual model call/load attempts before invocation and completed calls separately, preserving a failed attempt instead of reporting zero calls; no inference/scoring/input/resource change.'
(H/'SOURCE-PROPOSAL.json').write_bytes(enc(proposal))
print(json.dumps({path.name:ref(path) for path in (op,zp,P/'SOURCE-FREEZE.json',H/'SOURCE-PROPOSAL.json')},indent=2))
