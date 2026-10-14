import hashlib,json,zipfile
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');D=Path(__file__).resolve().parent.parent
A=D/'natural-production-kernels-first-connected-successor';B=D/'natural-production-kernels-first-connected-retained-refusal-successor'
p=Path('packet/src/djai/prepared_set/natural_producer.py')
old=(A/p).read_bytes();new=(B/p).read_bytes()
assert new.replace(b"return {**incomplete(),'status':'unsupported'",b"return {**observed,'status':'unsupported'",1)==old
paths=[q.relative_to(A/'packet') for q in (A/'packet').rglob('*') if q.is_file() and q.name!='SOURCE-FREEZE.json']
assert all((A/'packet'/q).read_bytes()==(B/'packet'/q).read_bytes() for q in paths if q!=p.relative_to('packet'))
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
value={'schema':'one-hunk-original-owner-refusal-retention-v1','old_source':ref(A/p),'new_source':ref(B/p),
 'whole_buffer_reversal_exact':True,'all_other_packet_bodies_exact':True,
 'scope':'Final allocator unsupported return carries incomplete() original owned component/residual refs into existing outer proof list; no selection, kernel, score, control or limit change.',
 'original_packet_preserved':ref(A/'SOURCE-PACKET.zip'),'successor_packet':ref(B/'SOURCE-PACKET.zip')}
dest=B/'REFUSAL-RETENTION-DELTA.json';dest.write_bytes(json.dumps(value,sort_keys=True,indent=2).encode()+b'\n')
print(json.dumps(ref(dest)))
