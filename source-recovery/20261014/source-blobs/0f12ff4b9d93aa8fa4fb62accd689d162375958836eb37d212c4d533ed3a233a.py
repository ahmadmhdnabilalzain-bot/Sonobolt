from pathlib import Path
import ast,hashlib,json
base=Path('.runtime/full-repair-tmp-diagnostic-preparation');b=(base/'root_launch_once.py').read_text(encoding='utf-8');header=b[:b.index("for row in scope['source_rows']:")]
probe=header+'''mismatches=[]
for row in scope['source_rows']:
 p=ROOT/row['path']
 try:hold(p,row)
 except AssertionError:
  raw=p.read_bytes();actual={'path':row['path'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
  hold(p,actual);mismatches.append({'expected':row,'actual':actual})
 except FileNotFoundError:mismatches.append({'expected':row,'actual':None})
print(json.dumps({'checked_rows':len(scope['source_rows']),'mismatches':mismatches},sort_keys=True),flush=True)
'''
ast.parse(probe);p=base/'probe_mismatches_only.py';p.write_text(probe,encoding='utf-8',newline='');print(json.dumps({'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}))
