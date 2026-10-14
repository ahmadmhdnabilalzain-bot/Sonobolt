import hashlib,json
from pathlib import Path
root=Path.cwd()
p=root/'development/generated-intro-tempo-candidate/musical_qualification/temporal_comparison/two_case_admission/software_controls_candidate/SOURCE-FREEZE.json'
raw=p.read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==(25735,'5ed80b4378ece143d9960c9c52df961c54a71b11bc58532a053d1120c13a8b53')
s=json.loads(raw);assert len(s['files'])==3 and len(s['external_files'])==122 and s['expected_case_count']==9
for rows,base in ((s['files'],p.parent),(s['external_files'],root)):
 for row in rows:
  q=base/row['path'];assert not q.is_symlink() and q.resolve().is_relative_to(root)
  value=q.read_bytes();assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256']),str(q)
print(json.dumps({'dbn_controls_source_rows':125,'errors':0,'expected_cases':9}))
