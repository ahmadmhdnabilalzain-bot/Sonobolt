"""Correct the inactive operator's exact outside-ROOT set; preserve first proposal."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
PACKET=PREP/'sealed-family'
SAVED=PREP/'source-assembly-corrections'
SAVED.mkdir(exist_ok=False)

def row(path,body):return {'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def write(path,body):
    with path.open('wb') as stream:stream.write(body)
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

operator=PACKET/'dispatch_once.py'
association_path=PREP/'SEALED-SOURCE-ASSOCIATION.json'
archive=PREP/'NATURAL-FIXED-TMP-PACKET.zip'
for path in (operator,association_path,archive):
    with (SAVED/path.name).open('xb') as stream:stream.write(path.read_bytes())
association=json.loads(association_path.read_bytes())
body=operator.read_bytes()
assert row(association['operator_reference']['path'],body)==association['operator_reference']
old=b"exact_external_paths={r['path'] for r in rows if Path(r['path']).is_absolute()}"
new=b"exact_external_paths={r['path'] for r in rows if Path(r['path']).is_absolute() and not Path(r['path']).is_relative_to(ROOT)}"
assert body.count(old)==1
body=body.replace(old,new)
ast.parse(body);compile(body,'dispatch_once.py','exec')
write(operator,body)
reference=row(association['operator_reference']['path'],body)
association['operator_reference']=reference
association['one_use_operator_argv'][-3]=str(reference['bytes'])
association['one_use_operator_argv'][-1]=reference['sha256']
for transfer in association['transfer_allowlist']:
    if transfer['destination']['path']==reference['path']:transfer['destination']=reference
association['transfer_bytes']=sum(r['destination']['bytes'] for r in association['transfer_allowlist'])
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for transfer in association['transfer_allowlist']:
        source=ROOT/transfer['local'];name=source.relative_to(PACKET).as_posix()
        body=source.read_bytes();assert row(transfer['destination']['path'],body)==transfer['destination']
        z.writestr(name,body)
association['archive_reference']=row(archive.relative_to(ROOT).as_posix(),archive.read_bytes())
association['source_assembly_correction']='Outside-ROOT exact set excludes existing original absolute workspace references; all records remain exact frozen pins. First sealed proposal preserved in source-assembly-corrections and never invoked.'
write(association_path,encode(association))
print(json.dumps(row(association_path.relative_to(ROOT).as_posix(),association_path.read_bytes())))
print(json.dumps({'operator':reference,'archive':association['archive_reference']}))
