"""One-use preservation of consumed cleanup and completed release CI records."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
root=Path.cwd(); regpath=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=regpath.read_bytes(); registry=json.loads(before); prior=deepcopy(registry['files']); assert len(prior)==1198
def sha(value): return hashlib.sha256(value).hexdigest()
commit='04e30b04ed6ac9dd76db0c2f64ed79921ba8f725'
cleanup=root/'.runtime/cleanup-post04e30b0'
execution=json.loads((cleanup/'EXECUTION.json').read_bytes())
assert execution['status']=='complete' and execution['removed_files']==12 and execution['removed_logical_bytes']==456666 and execution['directory_count']==0
assert execution['errors']==[] and set(execution['publication_after'].values())=={commit}
proposal=(cleanup/'PROPOSAL.json').read_bytes()
assert (len(proposal),sha(proposal))==(60512,'f697f1aec04a068e3154fd417e1583c1e9224d4028f6421e6c6947c77d9c5ab0')
packet_names=('prepare.py','PROPOSAL.json','execute_once.py','EXECUTION.json','initial-sixteen-prepare.py.txt','initial-executor.py.txt')
assert {p.name for p in cleanup.iterdir() if p.is_file()}==set(packet_names)
assert sha((cleanup/'prepare.py').read_bytes())=='e97274f4d3a259c59889ddf38595b92acde6c092f2550a276f23bd2f37cedd05'
assert sha((cleanup/'execute_once.py').read_bytes())=='bd96c3e265eb7a7d5a286249b2b06d1f582edf879d3d60d8269c6455c10ee496'
ci_files={'integrated-word-release-ci.log':root/'.runtime/cloud-reports/integrated-word-release-ci.log',
          'integrated-word-release-ci.json':root/'.runtime/cloud-reports/integrated-word-release-ci.json'}
ci=json.loads(ci_files['integrated-word-release-ci.json'].read_bytes())
assert ci['databaseId']==37832177917 and ci['headSha']==commit and ci['status']=='completed' and ci['conclusion']=='success'
basejobs=[j for j in ci['jobs'] if j['name'].startswith('Base software (')]
assert {j['name'] for j in basejobs}=={'Base software (windows-2022)','Base software (ubuntu-24.04)'}
assert all(j['conclusion']=='success' and j['status']=='completed' for j in basejobs)
log=ci_files['integrated-word-release-ci.log'].read_text(encoding='utf-8')
assert '1540 passed, 12 skipped, 2 deselected in 228.07s' in log and '1540 passed, 12 skipped, 2 deselected in 161.82s' in log
packets=[('cleanup-ten',{name:cleanup/name for name in packet_names},
    {'schema':'published-word-release-cleanup-ten-v1','commit':commit,'removed_files':12,'removed_logical_bytes':456666,'directories_removed':0,
     'total_batches':10,'total_removed_files':1203,'total_removed_logical_bytes':210823732,'retained_active_raw_files':4,
     'scope':'Native original physical identity and published-byte proofs for twelve duplicate leaves. The initial sixteen preparation failed before creating a proposal or deleting anything; four live full-suite receipts were retained. No physical disk-free claim. Executor consumed and must never be replayed.'}),
    ('source-ci',ci_files,{'schema':'integrated-word-release-source-ci-v1','commit':commit,'run_id':37832177917,'url':ci['url'],
        'status':'completed','conclusion':'success','base_jobs':{'windows-2022':{'passed':1540,'skipped':12,'deselected':2,'stdout_seconds':228.07},'ubuntu-24.04':{'passed':1540,'skipped':12,'deselected':2,'stdout_seconds':161.82}},
        'scope':'Actual GitHub base software gates on Linux and Windows. Optional model branches, manual/native/public jobs and FFmpeg/EBU effect tests are skipped in this base run; separate installed-cloud real-effects and synthetic public replay retain their own evidence. No artistic acceptance.'})]
for label,files,manifest in packets:
    folder=root/'evidence/cloud/2026-10-08/post04e30b0'/label
    assert not folder.exists(); folder.mkdir(parents=True,exist_ok=False)
    manifest['files']={}
    for name,source in files.items():
        raw=source.read_bytes(); destination=folder/name
        with destination.open('xb') as stream: stream.write(raw)
        row={'original_local_path':str(source),'bytes':len(raw),'sha256':sha(raw)}
        manifest['files'][name]=row
        registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),**row})
    raw=(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode(); destination=folder/'MANIFEST.json'
    with destination.open('xb') as stream: stream.write(raw)
    registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),'original_local_path':str(Path(__file__).resolve()),'bytes':len(raw),'sha256':sha(raw),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1198]==prior and len(registry['files'])==1208
assert regpath.read_bytes()==before
regpath.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':10,'before':1198,'after':1208,'prior_rows_unchanged':True,'cleanup_total_files':1203,'cleanup_total_logical_bytes':210823732,'ci_run':37832177917,'ci_conclusion':'success'}))
