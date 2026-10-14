"""Author a fixed-evaluation metadata collector from retained original; stdlib only."""
from pathlib import Path
import hashlib
import ast
import json
ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
original=ROOT/'.runtime/collect_public_a358_metadata.py'
body=original.read_bytes()
assert len(body)==19509 and hashlib.sha256(body).hexdigest()=='2ea53e3dfc1c9dcd4563e3f01da0d4666183438f16b6bcec759580b980474c44'
text=body.decode()
text=text.replace('a358','eb3')
text=text.replace('evaluation-eb3d39d0dab456f99035f2f280858b4','evaluation-eb3c8c426e7e4a9a804cb665e91b27e8')
text=text.replace("CASE=BASE/'cli-cases/2-source'\nCONTROLLER=CASE/'ui-job-3b72633905c44eecadc8f7d8d17a62d7'\n",'')
text=text.replace('public-eb3-original-metadata.zip','public-eb3-actual-metadata.zip')
text=text.replace('6a22100f053b57bd451bc4e2b3b8df5a31bbbb1678d8d637b7cd5e82bcdca152','9c77e1070fb0a8c8d1edb36e2004d3d596fa428925c00400a9f1a804b3642ad5')
hashes={'/workspaces/djai-engine/scripts/verify_autonomous_mix.py':hashlib.sha256((ROOT/'scripts/verify_autonomous_mix.py').read_bytes()).hexdigest()}
members=sorted((ROOT/'src/djai').rglob('*.py'))
assert len(members)==116
for path in members: hashes['/workspaces/djai-engine/'+path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
inventory=hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
text=text.replace('45888a949c63205feada6b7d8d02abddd9855eeefaaba75771c15ead710f3476',inventory)
start=text.index("LAUNCH=(CONTROLLER/")
end=text.index("POLICY=",start)
text=text[:start]+text[end:]
text=text.replace("result.get('status')!='failed'","result.get('status') not in ('failed','complete')")
start=text.index("    workers=object_at(BASE/'worker-results.json')")
end=text.index('    def tree_snapshot():',start)
text=text[:start]+'''    workers=object_at(BASE/'worker-results.json');add(BASE/'worker.log')
    if (workers.get('driver_policy')!=POLICY or not isinstance(workers.get('cases'),list)
            or len(workers['cases'])>3):
        raise ValueError('Fixed public worker record differs')
    case_rows=workers['cases']
    if [row.get('case') for row in case_rows] != [case['case'] for case in expected_cases[:len(case_rows)]]:
        raise ValueError('Actual public case prefix differs')
    if result['status']=='complete':
        if (len(case_rows)!=3 or result.get('cases')!=case_rows
                or result.get('frozen_inputs_unchanged') is not True
                or result.get('worker_results_sha256')!=digest(held[str(BASE/'worker-results.json')][0])):
            raise ValueError('Complete producer assertions differ')
    for row,case in zip(case_rows,expected_cases):
        case_root=BASE/'cli-cases'/case['case']
        expected_command=[sys.executable,'-m','djai','create-mix',*case['sources'],
                          '--duration',str(case['duration_seconds']),'--output',str(case_root)]
        if row.get('command')!=expected_command:
            raise ValueError('Actual public command differs')
        if (row.get('stdout_path')!=str(case_root/'public-stdout.json')
                or row.get('stderr_path')!=str(case_root/'public-stderr.log')):
            raise ValueError('Actual public streams differ')
        for key in ('stdout','stderr'):
            add(Path(row[key+'_path']),{'sha256':row[key+'_sha256']})
        if row.get('status')=='complete' or row.get('validation_status')=='complete':
            manifest_path=Path(row['manifest_path'])
            if not permitted(manifest_path) or not manifest_path.is_relative_to(case_root):
                raise ValueError('Completed public manifest outside case')
            manifest=object_at(manifest_path,{'sha256':row['manifest_sha256']})
            stdout=object_at(Path(row['stdout_path']),{'sha256':row['stdout_sha256']})
            if stdout!=manifest:raise ValueError('Actual saved public stdout/manifest differs')
        if result['status']=='complete' and (row.get('status')!='complete'
                or row.get('validation_status')!='complete' or row.get('returncode')!=0):
            raise ValueError('Complete producer has incomplete case')
''' +text[end:]
text=text.replace('499','1499').replace('>500','>1500').replace('>=500','>=2000').replace('plus manifest','plus manifest')
text=text.replace("'maximum_archive_members':500","'maximum_archive_members':1500")
text=text.replace("'scope':'Original failed verifier metadata preservation, not public-case qualification.'","'scope':'Fixed actual public producer metadata preservation, not independent public-case qualification.'")
start=text.index("        'producer_worker_case_status':")
end=text.index("        'result_reference':",start)
text=text[:start]+"        'producer_worker_cases':[{key:row.get(key) for key in ('case','status','validation_status','returncode')} for row in case_rows],\n"+text[end:]
text=text.replace('collect_public_eb3_metadata.py','collect_public_eb3_metadata.py')
target=ROOT/'.runtime/collect_public_eb3_metadata.py'
raw=text.encode(); ast.parse(raw)
with target.open('xb') as stream:stream.write(raw)
print(json.dumps({'path':target.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'inventory_sha':inventory}))
