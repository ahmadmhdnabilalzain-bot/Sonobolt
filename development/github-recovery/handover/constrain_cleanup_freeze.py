"""Contract cleanup scope to the unchanged remover's explicit path/type rules."""
import hashlib,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE.parent.parent
rows=json.loads((ROOT/'.runtime/ignored-source-preservation-audit/PUBLISHED-DUPLICATE-CLEANUP-CANDIDATES.json').read_bytes())['files']
source=(ROOT/'.runtime/handover-cleanup-source/Remove-VerifiedDJAI.ps1').read_text()
line=next(x for x in source.splitlines() if x.startswith('$allowedExtensions = '))
extensions=set(re.findall("'([^']+)'",line))
leaves={'license','copying','notice','copyright','dockerfile','makefile'}
blocked=[]
for row in rows:
    name=row['path'];path=Path(name)
    if (not name.startswith('.runtime/') or re.search(r'(^|/)(\.git|\.venv|models|node_modules|secrets|credentials)(/|$)',name)
        or path.suffix.lower() not in extensions and path.name.lower() not in leaves):
        blocked.append(name)
freeze=json.loads((BASE/'FROZEN-DEPENDENCIES.json').read_bytes())
freeze['keep_paths']=sorted(set(freeze['keep_paths']+blocked))
freeze['additional_remover_policy_retained_paths']=len(blocked)
freeze['additional_retention_reason']='Exact paths/type not permitted by the independently reviewed unchanged remover; scope contraction only.'
out=BASE/'FROZEN-DEPENDENCIES-v2.json'
with out.open('x',encoding='utf8') as f:json.dump(freeze,f,indent=2);f.write('\n')
raw=out.read_bytes()
print(json.dumps({'output':str(out),'retained_policy_paths':len(blocked),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'deletion_performed':False}))
