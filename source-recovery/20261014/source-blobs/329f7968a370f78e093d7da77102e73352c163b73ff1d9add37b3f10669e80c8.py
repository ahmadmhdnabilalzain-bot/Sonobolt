"""Read-only render artifact sizes and latest guard diagnostics."""
import json
from pathlib import Path

base=Path('/tmp/djai-three-song-demo-20261013')
folder=base/'demo/run-v1'
rows=[{'name':p.relative_to(folder).as_posix(),'bytes':p.stat().st_size} for p in sorted(folder.glob('*.wav'))]
if (folder/'result.json').is_file():
    v=json.loads((folder/'result.json').read_bytes())
    rows.append({'status':v['status'],'frames':v['frames'],'duration_seconds':v['frames']/44100,
        'true_peak':v.get('true_peak_published'),'modified_tracks':len(v.get('modified_tracks',[]))})
guards=sorted((base/'.runtime/verification').glob('guarded-*/result.json'),key=lambda p:p.stat().st_mtime)
for p in guards[-1:]:
    v=json.loads(p.read_bytes())
    rows.append({'guard':str(p),'status':v['status'],'error':v.get('error'),'elapsed_seconds':v.get('elapsed_seconds'),
        'peak_rss_mib':v.get('peak_process_tree_rss_mib')})
    for name in ('stdout.txt','stderr.txt'):
        log=p.parent/name
        with log.open('rb') as f:
            f.seek(max(0,log.stat().st_size-4500))
            rows.append({'log':name,'tail':f.read().decode(errors='replace')})
print(json.dumps(rows,indent=2))
