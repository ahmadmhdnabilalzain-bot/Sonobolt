import hashlib, json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
p = root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old = p.read_bytes(); v = json.loads(old)
assert v['current_numerical_job']['status'] == 'CLOSED0'
assert all(v['artbeat_prediction_results'][k]['status'] == 'qualified' for k in ['02','03','04','05','06','15','16','23'])
def row(path):
    b = (root/path).read_bytes()
    return {'path': path, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
q = row('.runtime/adjacent-ci-software53-actual/QUALIFIED.json')
assert (q['bytes'], q['sha256']) == (14459, '75ca098f360197a5f75a275b6c489afe4ddabfec64911d5e348a9d362a59a125')
with (root/'.runtime/checkpoint-before-art8-assessment-running-79394.json').open('xb') as f: f.write(old)
v['adjacent_ci_software53'].update(status='actual_independently_qualified', qualification=q)
v['current_numerical_job'] = {'status':'RUNNING','task':'fixed all8 ART publisher timestamp assessment','actual_running_job':True,'transport_pty':79394,'reference_labels':'may now be read only by sealed cloud assessment','selection':row('.runtime/cloud-reports/artbeat-eight-assessment-selection.json'),'limits':{'seconds':600,'peak_mib':3072,'minimum_available_mib':256,'minimum_launch_mib':1536}}
v['artbeat_eight_software_controls']['assessment'] = 'actual guarded all8 assessment dispatched; no results or eligibility claim yet'
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('assessment RUNNING79394; software53 independently qualified; no merge clearance')
