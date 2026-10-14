"""Read a named experimental stage and its enclosing guard, without inference."""
import json
from pathlib import Path
import sys

base=Path('/tmp/djai-three-song-demo-20261013')
track=sys.argv[1]
stage=sys.argv[2]
if track not in {'rebound','already-there','the-vagabond'} or stage not in {'preflight','separation','beat','structure','lyrics'}:
    raise ValueError('Unknown bounded stage')
folder=base/'analysis'/track/stage
for name in ('result.json','failed.json'):
    path=folder/name
    if path.is_file():
        value=json.loads(path.read_bytes())
        brief={k:value[k] for k in ('status','stage','error','elapsed_seconds','canonical_probe') if k in value}
        if 'report' in value:
            brief['report']={k:v for k,v in value['report'].items() if k not in {'stems','stem_energy_intervals','implementation_hashes','worker_request','source_ownership','implementation_ownership'}}
            if 'stems' in value['report']:brief['stems']=value['report']['stems']
        print(json.dumps({'file':str(path),'summary':brief},indent=2))
logs=list(folder.rglob('worker.log'))
for log in logs:
    with log.open('rb') as f:
        f.seek(max(0,log.stat().st_size-2500))
        print(json.dumps({'worker_log':str(log),'tail':f.read().decode(errors='replace')}))
guards=sorted((base/'.runtime/verification').glob('guarded-*/result.json'),key=lambda p:p.stat().st_mtime)
for path in guards[-1:]:
    val=json.loads(path.read_bytes())
    print(json.dumps({'guard_file':str(path),'guard_summary':{k:v for k,v in val.items() if k!='source_hashes_at_launch'}},indent=2))
    for name in ('stdout.txt','stderr.txt'):
        p=path.parent/name
        with p.open('rb') as f:
            f.seek(max(0,p.stat().st_size-2500))
            print(json.dumps({'log':str(p),'tail':f.read().decode(errors='replace')}))
