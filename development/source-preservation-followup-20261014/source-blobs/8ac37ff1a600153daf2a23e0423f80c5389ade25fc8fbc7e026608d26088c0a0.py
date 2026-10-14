from pathlib import Path
import json
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-0B486-independent-review')
for d in r.iterdir():
 if not d.is_dir():continue
 for p in (d/'.runtime/verification').glob('guarded-*/result.json'):
  v=json.loads(p.read_text());cmd=v['command']
  if any(str(x).startswith('--junitxml=verification/') and 'receipt-portability-original' not in x for x in cmd):print(d.name,p.parent.name,v['limits'])