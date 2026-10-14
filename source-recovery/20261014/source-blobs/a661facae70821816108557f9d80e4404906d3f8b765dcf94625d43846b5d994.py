"""Fourth native-tool closure, same365 source bodies/cases/grants."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent
OLD=BASE/'full1718-successor';HERE=BASE/'full1718-four-tool-successor'
ATTEMPT='046b8b9cb15c4b5097e3a80f3dfcb229';MIRROR='/tmp/djai-full142-regression-'+ATTEMPT
SELF='/tmp/dispatch_full142_regression_'+ATTEMPT+'.py';ARCHIVE='/tmp/full142-regression-source-'+ATTEMPT+'.zip'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
prior=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes());assert ref(OLD/'SOURCE-PROPOSAL.json')['sha256']=='f555e1f81f12532819f1cc5c2d39b7b33832f42dc84b8ec354dbf2e26d57432a'
archive0=ROOT/prior['source_archive']['path'];assert ref(archive0)==prior['source_archive']
with zipfile.ZipFile(archive0) as z:
    assert z.testzip() is None and len(z.namelist())==366
    payload={n:z.read(n) for n in z.namelist()}
plan=json.loads(payload.pop('INTAKE-MANIFEST.json'));assert len(payload)==365
oldmirror=plan['mirror_root'];plan['mirror_root']=MIRROR
plan['tools']['rubberband']={'selected':'/usr/bin/rubberband','resolved':'/usr/bin/rubberband','bytes':335368,'sha256':'b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'}
for key in ('child_command','guard_command'):plan[key]=[s.replace(oldmirror,MIRROR) for s in plan[key]]
plan['environment']={k:v.replace(oldmirror,MIRROR) for k,v in plan['environment'].items()}
for n,b in payload.items():write(HERE/'packet'/n,b)
binding={n:ref(HERE/'packet'/n) for n in sorted(payload)};plan['source_binding_rows']=binding
plan['native_tool_closure']='Original ffmpeg, ffprobe, node and RubberBand selected aliases/resolved bytes/original owner retained before first guarded child and after terminal/collection. Same published365 source bodies and1718 cases; no new tool install or execution grant.'
payload['INTAKE-MANIFEST.json']=enc(plan);write(HERE/'packet/INTAKE-MANIFEST.json',payload['INTAKE-MANIFEST.json'])
names=sorted(payload);archive=HERE/'SOURCE366.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in names:
        info=zipfile.ZipInfo(n,(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,payload[n])
with zipfile.ZipFile(archive) as z:assert z.namelist()==names and z.testzip() is None and all(z.read(n)==payload[n] for n in names)
operator=(OLD/'dispatch_once.py').read_text();original=operator
def replace(a,b,count=1):
    global operator
    assert operator.count(a)==count,(a,operator.count(a));operator=operator.replace(a,b)
replace('MIRROR=Path('+repr(oldmirror)+')','MIRROR=Path('+repr(MIRROR)+')')
replace('OPERATOR=Path('+repr(prior['transport']['operator_remote'])+')','OPERATOR=Path('+repr(SELF)+')')
replace('ARCHIVE=Path('+repr(prior['transport']['archive_remote'])+')','ARCHIVE=Path('+repr(ARCHIVE)+')')
for prefix,p,key in [('ARCHIVE',archive,'source_archive'),('MANIFEST',HERE/'packet/INTAKE-MANIFEST.json','source_manifest')]:
    r=ref(p);old=prior[key];replace(prefix+'_BYTES='+str(old['bytes']),prefix+'_BYTES='+str(r['bytes']));replace(prefix+'_SHA='+repr(old['sha256']),prefix+'_SHA='+repr(r['sha256']))
replace("('ffmpeg','ffprobe','node')","('ffmpeg','ffprobe','node','rubberband')",2)
helpers=lambda text:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(operator)==helpers(original) and len(helpers(operator))==10
compile(operator,'dispatch_once.py','exec');write(HERE/'dispatch_once.py',operator.encode())
scope={**prior,'schema':'full142-1718-four-native-tool-closure-source-successor-v1','source_archive':ref(archive),'source_manifest':ref(HERE/'packet/INTAKE-MANIFEST.json'),'operator':ref(HERE/'dispatch_once.py'),
 'predecessor':ref(BASE/'full1718-successor/SOURCE-PROPOSAL.json'),'native_tool_delta':plan['tools']['rubberband'],
 'source_bodies365_byte_exact_to_predecessor':True,'same_case_set_and_original_grants':True,
 'tools_and_PATH':{'tools':plan['tools'],'inherited_PATH':plan['tool_probe_inherited_PATH'],'fresh_root_probe_required':True},
 'transport':{'operator_remote':SELF,'archive_remote':ARCHIVE,'candidate_root':MIRROR}}
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(HERE/'SOURCE-PROPOSAL.json',enc(scope));print(json.dumps({n:ref(p) for n,p in {'proposal':HERE/'SOURCE-PROPOSAL.json','operator':HERE/'dispatch_once.py','archive':archive,'manifest':HERE/'packet/INTAKE-MANIFEST.json'}.items()},indent=2))
