"""Read bounded original stderr metadata of the closed attempt; no media."""
import hashlib,json,re
from pathlib import Path
ROOT=Path('/workspaces/djai-engine')
folder=ROOT/'.runtime/temp/pytest-of-vscode/pytest-285/test_genuine_all_set_lifecycle0/worker/adjacent-set-bba3f421fca9477481b2f07bec9cbc9c'
rows=[]
for i in range(35):
    path=folder/f'asset-{i}.json';body=path.read_bytes()
    if len(body)>1024*1024:raise ValueError('asset metadata bound')
    asset=json.loads(body);reference=asset['stderr_reference'];p=Path(reference['path'])
    with p.open('rb') as f:b=f.read(1024*1024+1)
    if len(b)>1024*1024 or len(b)!=reference['bytes'] or hashlib.sha256(b).hexdigest()!=reference['sha256']:
        raise ValueError('original stderr differs')
    matches=re.findall(rb'elapsed time: ([0-9.]+) sec,',b)
    if len(matches)!=1:raise ValueError('one measured stderr elapsed required')
    rows.append({'index':i,'asset_reference':{'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()},
      'stderr_reference':reference,'reported_native_elapsed_seconds':float(matches[0]),
      'asset_mtime_ns':path.stat().st_mtime_ns,'retained_dependency_count':len(asset['retained_dependencies'])})
result={'schema':'closed-attempt-native-stderr-observation-v1','no_media_read':True,'rows':rows,
 'native_elapsed_sum_seconds':sum(r['reported_native_elapsed_seconds'] for r in rows),
 'asset0_to_asset34_mtime_span_seconds':(rows[-1]['asset_mtime_ns']-rows[0]['asset_mtime_ns'])/1e9,
 'limits':'Native stderr times exclude Python proof, packing, hashing, I/O and scheduling; mtimes are observations, not a profiler.'}
out=ROOT/'.runtime/cloud-reports/adjacent-set-single-twenty-native-time-observation.json'
with out.open('xb') as f:f.write(json.dumps(result,sort_keys=True,indent=2).encode())
print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
