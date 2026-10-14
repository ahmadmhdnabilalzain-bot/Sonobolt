from pathlib import Path
import json,xml.etree.ElementTree as ET
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-0B486-independent-review')
for d in [r/'base-verification-ubuntu-24.04',r/'adjacent-set-library_sixteen',r/'repair-candidate-verification']:
 for p in (d/'.runtime/verification').glob('guarded-*/result.json'):
  v=json.loads(p.read_text());print(d.name,p.parent.name,v['command'])
 p=d/'verification/adjacent-library_sixteen-admission.json'
 if p.exists():
  v=json.loads(p.read_text());print('ADMISSION_KEYS',{k:list(x) if isinstance(x,dict) else len(x) if isinstance(x,list) else x for k,x in v.items()})
p=r/'cpu-torch-verification/torch-tests.xml';cases=list(ET.parse(p).iter('testcase'));print('CPU',len(cases),'skip',[x.get('name') for x in cases if x.find('skipped') is not None])