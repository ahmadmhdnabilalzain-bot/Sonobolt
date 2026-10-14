import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
source='development/ci-literal-fixture-whitespace-candidate/SOURCE-FREEZE.json'
body=(root/source).read_bytes();assert (len(body),hashlib.sha256(body).hexdigest())==(2876,'e3901fac25a37a72a508c024e9c246ecb260e9d261829fa22688c565cf687661')
d=json.loads(body);rows=d['files']+d['external_files'];assert len(rows)==13
alias='development/ci-literal-fixture-whitespace-candidate/verify-at-32cf.yml.txt'
old=[r for r in rows if r['path']=='.github/workflows/verify.yml'];assert len(old)==1
archive=[r for r in rows if r['path']==alias];assert len(archive)==1
assert (old[0]['bytes'],old[0]['sha256'])==(archive[0]['bytes'],archive[0]['sha256'])
for r in rows:
    b=(root/r['path']).read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256'])
kept=[r for r in rows if r['path']!='.github/workflows/verify.yml']
kept.append({'path':source,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})
assert len(kept)==len({r['path'] for r in kept})==13
folder=root/'.runtime/ci-literal-whitespace-control-transfer';folder.mkdir(exist_ok=False)
result={'schema':'literal-control-source-transfer-freeze-v1','files':kept,'external_files':[], 'parent_source_freeze':{'path':source,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()},'control_only_alias':{'original_declaration':old[0],'literal_archive':archive[0],'scope':'The controls do not execute workflows. The byte-identical original32cf workflow archive supplies declared template provenance; no claim about the unchanged older cloud canonical workflow. No cloud checkout reset or canonical overwrite.'},'expected_cases':10,'music_or_live_ci_claim':False}
p=folder/'SOURCE-FREEZE.json'
with p.open('xb') as f:f.write((json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
b=p.read_bytes();print(json.dumps({'path':p.relative_to(root).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'rows':13,'scope':'controls_only_original_workflow_archive_alias_explicit'}))
