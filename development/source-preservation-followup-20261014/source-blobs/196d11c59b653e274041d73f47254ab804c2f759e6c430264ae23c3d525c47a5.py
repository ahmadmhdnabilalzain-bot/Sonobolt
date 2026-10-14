from pathlib import Path
import json,xml.etree.ElementTree as ET
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-0B486-independent-review')
for d in r.iterdir():
 if not d.is_dir():continue
 print('ARTIFACT',d.name)
 for p in (d/'verification').glob('*.xml'):
  cases=list(ET.parse(p).iter('testcase'));print(p.name,{'tests':len(cases),'errors':sum(x.find('error') is not None for x in cases),'failures':sum(x.find('failure') is not None for x in cases),'skips':sum(x.find('skipped') is not None for x in cases)})
 p=d/'verification/selected-inputs.json'
 if p.exists():print('flags',json.loads(p.read_text()))
 for p in (d/'.runtime/verification').glob('guarded-*/result.json'):
  v=json.loads(p.read_text());hashes=v.get('source_hashes_at_launch',{});print('guard',p.parent.name,v['status'],v.get('returncode'),v.get('source_inventory_unchanged'),[str(x) for x in v['command'] if 'xml' in str(x)],{k.rsplit('/',1)[-1]:x for k,x in hashes.items() if k.endswith('intro_selection.py')})