import hashlib, json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
p = root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old = p.read_bytes(); v = json.loads(old)
assert v['current_numerical_job']['transport_pty'] == 79394
def row(path):
    b = (root/path).read_bytes()
    return {'path': path, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
guardpath = '.runtime/artbeat-eight-assessment-actual/guarded-d522567715304940bc85692ff21b7340/result.json'
g = json.loads((root/guardpath).read_bytes())
assert g['status'] == 'complete' and g['returncode'] == 0
registry = row('evidence/cloud/2026-10-07/RECEIPTS.json')
assert (registry['bytes'],registry['sha256']) == (849907,'0b17e470bd0cce25c9e4cc5b13e3c9931db6447fd3c45adb30087f652ae6c491')
with (root/'.runtime/checkpoint-before-art8-closed-publication1431.json').open('xb') as f: f.write(old)
v['current_numerical_job'] = {'status':'CLOSED0','task':'fixed all8 ART publisher timestamp assessment','actual_running_job':False,'transport_pty':79394,'guard':row(guardpath),'result':row('.runtime/artbeat-eight-assessment-actual/results.json'),'parent_observed_exit':0,'elapsed_seconds':g['elapsed_seconds'],'peak_mib':g['peak_process_tree_rss_mib'],'fresh_cloud311_post':0,'independent_review':'pending'}
v['adjacent_evidence_publication'] = {'status':'actual_closed0_independently_reviewed','transport_pty':84779,'registry':registry,'rows':1431,'unchanged_predecessor_rows':1395,'new_rows':36,'review':row('.runtime/adjacent-set-evidence-publication-postreview/REVIEW.json'),'manifest':row('evidence/cloud/2026-10-09/adjacent-set/MANIFEST.json'),'live_ci':False,'merge_clearance':False}
v['artbeat_eight_software_controls']['assessment'] = 'actual closed0; all8 outcomes retained; independent metadata qualification pending; case23 zero agreement retained'
p.write_bytes(json.dumps(v,sort_keys=True,indent=2).encode())
print('no numerical job running; ART actual closed0 under review; publication1431 independently reviewed; no merge clearance')
