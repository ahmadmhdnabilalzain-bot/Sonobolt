from pathlib import Path
import json,subprocess,hashlib,collections
root=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014');out=root/'source-preservation-followup';out.mkdir();rows=[]
for sha,label in [('b6c904474c9933a36b6800117818c17943f39d36','b6c'),('820e8837ea604e22d75b2214b9176d6096db1bf1','820e'),('054a594d00ce9775a895827e473b405ea0717a79','PR3')]:
 raw=subprocess.check_output(['gh','api',f'repos/ahmadmhdnabilalzain-bot/djai-engine/git/trees/{sha}?recursive=1']);v=json.loads(raw);assert v['sha']==sha and v['truncated'] is False;(out/(label+'-PUBLISHED-TREE.json')).write_bytes(raw);rows.append({'label':label,'commit':sha,'rows':len(v['tree']),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
print(json.dumps(rows))