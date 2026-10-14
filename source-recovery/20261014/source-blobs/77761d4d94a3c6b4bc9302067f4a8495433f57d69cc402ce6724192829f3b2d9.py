from pathlib import Path
import ast,hashlib,json
p=Path('.runtime/full-repair-tmp-diagnostic-preparation/root_launch_once.py');b=p.read_bytes();p.with_suffix('.initial-unexecuted.py.txt').write_bytes(b)
s=b.decode();s=s.replace("ROOT=Path('/workspaces/djai-engine')", "ROOT=Path('/workspaces/djai-engine')\ndef fields(v): return (v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)")
s=s.replace('assert end==fd','assert fields(end)==fields(fd)').replace('assert path.lstat()==first and parents==','assert fields(path.lstat())==fields(first) and parents==')
ast.parse(s);p.write_text(s,encoding='utf-8');q=Path('.runtime/full-repair-tmp-diagnostic-preparation/ROOT-SOURCE-REVIEW.json');old=q.read_bytes();q.with_name('ROOT-SOURCE-REVIEW-initial-unexecuted.json').write_bytes(old);j=json.loads(old);j['launcher']={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};j['metadata_stamp_note']='Full device/inode/mode/nlink/size/mtime_ns/ctime_ns comparisons; access time is excluded.';q.write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
