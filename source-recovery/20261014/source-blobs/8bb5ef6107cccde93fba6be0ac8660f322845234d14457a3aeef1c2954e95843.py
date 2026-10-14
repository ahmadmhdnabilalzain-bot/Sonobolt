"""Compose a fresh root-owned cloud admission from literal runtime observations."""
import hashlib,json,sys
from pathlib import Path,PurePosixPath
root=Path.cwd(); cloud=PurePosixPath('/workspaces/djai-engine')
producer=root/'development/intro-eligibility-integration-candidate/intro_rhythm_producer.py'
raw=producer.read_bytes(); assert (len(raw),hashlib.sha256(raw).hexdigest())==(int(sys.argv[1]),sys.argv[2])
runtime_path=root/'.runtime/cloud-reports/intro-runtime-distribution-observation.json'
runtime_raw=runtime_path.read_bytes(); assert (len(runtime_raw),hashlib.sha256(runtime_raw).hexdigest())==(12563501,'fa6798bdf0de9e02de15cb15429487799391f242c265576fe758dea1afe33f39')
runtime=json.loads(runtime_raw)
imports_path=root/'.runtime/cloud-reports/intro-runtime-import-observation.json';imports_raw=imports_path.read_bytes();imports=json.loads(imports_raw)
assert imports['status']=='actual_imports_complete_no_inference'
files={}
def put(row):
    value={k:row[k] for k in ('path','bytes','sha256')}
    if value['path'] in files: assert files[value['path']]==value
    files[value['path']]=value
for row in runtime['files']+imports['mapped_files']: put(row)
for path,raw in [(runtime_path,runtime_raw),(imports_path,imports_raw),(producer,raw)]:
    put({'path':str(cloud/path.relative_to(root).as_posix()),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
source_members=sorted(path.relative_to(root).as_posix() for path in (root/'src/djai').rglob('*.py'))
assert len(source_members)==114
for name in source_members:
    raw=(root/name).read_bytes();put({'path':str(cloud/name),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
result={'schema':'intro-rhythm-runtime-admission-v1','files':[files[k] for k in sorted(files)],'source_members':source_members,'import_roots':{k:v for k,v in imports['origins'].items() if k in ('djai','beat_this','torch','torchaudio','soxr')},'distribution_observation_reference':files[str(cloud/runtime_path.relative_to(root).as_posix())],'import_observation_reference':files[str(cloud/imports_path.relative_to(root).as_posix())],'fingerprint_metadata':runtime['fingerprint_metadata'],'unresolved_optional_linkage':runtime['unresolved_ldd_rows'],'scope':'Fresh original full installed RECORD closure and actual import-mapped native identities for guarded observation producer. Optional linkage gaps retained; no claim of qualified bars, phrase function, prediction accuracy or additional inference-time native loading.'}
raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();assert len(raw)<=16*1024**2
destination=root/'.runtime/cloud-reports/intro-rhythm-clock-green-runtime-admission.json'
with destination.open('xb') as stream:stream.write(raw)
print(json.dumps({'path':str(cloud/destination.relative_to(root).as_posix()),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'members':len(files)}))
