from pathlib import Path
import json,hashlib
r=Path.cwd()
p=r/'.runtime/cloud-reports/b03-fixed-dbn-runtime-admission1.json'
b=p.read_bytes(); d=json.loads(b)
print(json.dumps({'runtime_identity':{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'keys':list(d),'roles':{k:v for k,v in d.items() if k not in ('files','distribution_closure','fingerprint_metadata','source_members','test_members')},'distributions':{k:v['version'] for k,v in d['distribution_closure'].items()},'fingerprint_keys':list(d['fingerprint_metadata'])},indent=2))
print(json.dumps({'historical_docs':[v for v in d['files'] if '/docs/' in v['path']]},indent=2))
p=r/'development/beat-this-final0-comparison-candidate/SOURCE-PROPOSAL.json'; d=json.loads(p.read_bytes())
print(json.dumps({'proposal_keys':list(d),'not_rows':{k:v for k,v in d.items() if k not in ('owned_files','external_files','production_source_members')}},indent=2))
