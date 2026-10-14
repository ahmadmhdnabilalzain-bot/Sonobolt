from pathlib import Path
import ast,hashlib,json
base=Path('.runtime/full-repair-tmp-diagnostic-preparation');p=base/'root_launch_once.py';old=p.read_bytes();s=old.decode().replace("ROOT=Path('/workspaces/djai-engine')", "ROOT=Path('/workspaces/djai-engine')\nos.chdir(ROOT)",1)
assert s!=old.decode();ast.parse(s);p.write_text(s,encoding='utf-8',newline='');q=base/'ROOT-SOURCE-REVIEW.json';j=json.loads(q.read_bytes());j['launcher']={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};j['prior_preflight']='SSH initialcwd rejected before source reads/reservation/dispatch; exact manifest cwd now explicitly set.';q.write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
