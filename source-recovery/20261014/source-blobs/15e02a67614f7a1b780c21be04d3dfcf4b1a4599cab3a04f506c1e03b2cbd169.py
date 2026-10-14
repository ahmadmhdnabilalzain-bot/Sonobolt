from pathlib import Path
import ast,hashlib,json
base=Path('.runtime/full-repair-tmp-diagnostic-preparation');p=base/'root_launch_once.py';old=p.read_bytes();(base/'root_launch_once.failed-cwd-before-dispatch.py.txt').write_bytes(old)
s=old.decode().replace("ROOT=Path('/workspaces/djai-engine')\ndef fields", "ROOT=Path('/workspaces/djai-engine')\nos.chdir(ROOT)\ndef fields")
assert s!=old.decode();ast.parse(s);p.write_text(s,encoding='utf-8');q=base/'ROOT-SOURCE-REVIEW.json';oldq=q.read_bytes();(base/'ROOT-SOURCE-REVIEW-failed-cwd-before-dispatch.json').write_bytes(oldq);j=json.loads(oldq);j['launcher']={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};j['prior_preflight']='Remote SSH cwd was not ROOT; first attempt exited before source reads, reservation or numerical dispatch. Successor explicitly sets exact manifest cwd before verification.';q.write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
