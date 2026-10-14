"""One-use local stdlib source sealing; no target imports/execution."""
from pathlib import Path
import hashlib,json
r=Path.cwd();old=r/'development/constrained-coherent-grid-local-tempo-candidate';new=r/'development/constrained-coherent-retained-upload-candidate'
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(r).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
f=old/'SOURCE-FREEZE.json';assert ref(f)['sha256']=='670044de092363a8b238112e01a99a8d0ec80acea2debe8848a0c4960bb1ee82';v=json.loads(f.read_bytes());ext=v['owned']+v['external']+[ref(f)];assert len(ext)==381
for x in ext:assert ref(r/x['path'])==x
members=sorted(p for p in new.rglob('*') if p.is_file());assert len(members)==19 and not (new/'SOURCE-ORIGIN.json').exists() and not (new/'SOURCE-FREEZE.json').exists()
for p in members:
 if p.suffix=='.py':compile(p.read_bytes(),str(p),'exec')
owned=[ref(p) for p in members];origin=json.loads((old/'SOURCE-ORIGIN.json').read_bytes());origin.update(schema='constrained-retained-upload-source-origin-v1',status='source_ready_actual_rehearsal_unexecuted',scope='Inactive exact retained full-upload rehearsal, explicit size/bytes adapter correction; old380failedcampaign retained. Original positive assertion body/oracle unchanged, source fixture copied byteexact instead of regenerated. No natural quality or merge clearance.',previous_source_origin=ref(old/'SOURCE-ORIGIN.json'),previous_source_freeze_reference=ref(f));origin['files']={x['path']:x for x in sorted(ext+owned,key=lambda z:z['path'])}
def save(p,x):
 p.open('xb').write((json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode());return ref(p)
owned.append(save(new/'SOURCE-ORIGIN.json',origin));freeze={'schema':'constrained-retained-upload-source-freeze-v1','status':'source_ready_unexecuted','scope':origin['scope'],'previous_source_freeze_reference':ref(f),'owned':sorted(owned,key=lambda z:z['path']),'external':sorted(ext,key=lambda z:z['path']),'rows':len(owned)+len(ext)};assert freeze['rows']==401;print(json.dumps({'freeze':save(new/'SOURCE-FREEZE.json',freeze),'origin':ref(new/'SOURCE-ORIGIN.json'),'owned':len(owned),'external':len(ext)}))
