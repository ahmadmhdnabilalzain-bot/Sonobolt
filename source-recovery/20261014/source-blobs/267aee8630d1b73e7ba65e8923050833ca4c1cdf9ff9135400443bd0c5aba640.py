"""Bounded metadata inventory of the already closed twenty-track attempt."""
import json
from pathlib import Path
ROOT = Path('/workspaces/djai-engine')
FOLDER = ROOT/'.runtime/temp/pytest-of-vscode/pytest-285/test_genuine_all_set_lifecycle0/worker/adjacent-set-bba3f421fca9477481b2f07bec9cbc9c'
def read(path):
    if path.stat().st_size > 8*1024*1024:
        raise ValueError('metadata bound')
    return json.loads(path.read_bytes())
state = read(FOLDER/'state-21.json')
rows=[]
for index in range(39):
    item={'index':index}
    for kind in ('asset','prepared'):
        path=FOLDER/(f'{kind}-{index}.json' if kind=='asset' else f'{kind}-{index}.wav')
        if path.exists():
            s=path.stat();item[kind]={'bytes':s.st_size,'mtime_ns':s.st_mtime_ns}
            if kind=='asset':
                value=read(path)
                item['asset_keys']=sorted(value)
                item['dependencies']=len(value.get('retained_dependencies',[]))
                for key in ('backend','execution','backend_execution','backend_receipt','backend_receipt_reference','backend_reference','frames'):
                    if key in value:item[key]=value[key]
    rows.append(item)
result={'schema':'closed-twenty-attempt-metadata-v1','no_media_read':True,'folder':str(FOLDER),
 'stage':state.get('stage'),'status':state.get('status'),'completed_analyses':state.get('completed_analyses'),
 'state_mtime_ns':(FOLDER/'state-21.json').stat().st_mtime_ns,
 'render_present':(FOLDER/'render.json').exists(),'mix_present':(FOLDER/'mix.wav').exists(),
 'final_result_present':(FOLDER/'result.json').exists(),'rows':rows}
out=ROOT/'.runtime/cloud-reports/adjacent-set-single-twenty-timing-observation.json'
with out.open('xb') as f:f.write(json.dumps(result,sort_keys=True,indent=2).encode())
print(json.dumps({'output':str(out),'stage':result['stage'],'completed_analyses':result['completed_analyses'],
 'complete_asset_records':sum('asset' in r for r in rows),'nonempty_prepared':sum(r.get('prepared',{}).get('bytes',0)>0 for r in rows),
 'render_present':result['render_present'],'mix_present':result['mix_present']}))
