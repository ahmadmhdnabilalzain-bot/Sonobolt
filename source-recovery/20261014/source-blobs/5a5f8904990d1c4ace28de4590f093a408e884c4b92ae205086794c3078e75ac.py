from pathlib import Path
import hashlib,json
root=Path.cwd();p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';d=json.loads(p.read_bytes())
q=root/'.runtime/nonzero-entry-actual-qualification/QUALIFIED.json'; b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(6225,'52b63bb7effe05f776f7a5cd72eea053e4845c0c4deb70e3222d9ec31d95bf5d')
d['nonzero_entry_candidate']['status']='actual 13 passed; original50ms finite control independently qualified; no natural/public acceptance'
d['nonzero_entry_candidate']['source_postflight']={'checked':162,'errors':[],'actual_exit':0}
d['nonzero_entry_candidate']['metadata_recovery']={'initial_sessions':[66504,95625],'initial_exit':1,'reason':'SSH RPC DeadlineExceeded','copy_retry_exit':0,'postflight_retry_exit':0,'numerical_rerun':False}
d['nonzero_entry_candidate']['qualification']={'path':q.relative_to(root).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
q=root/'development/beat-this-final0-comparison-candidate/ACQUISITION-QUALIFIED.json';b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(2050,'6b3be73b8a8d589f38fbb51eea8102a831a82942771e4ce30deb453faacfdcdc')
d['final0_acquisition']['status']='actualcompleted0 acquisitiononly; independent literal metadata qualification confirmed'
d['final0_acquisition']['qualification']={'path':q.relative_to(root).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
d['strict20_candidate']={'source_bytes':31619,'source_sha256':'adfc4cb10f8c42497fa796ba0d6c017b624edb5040dee90916723e375eed55fd','source_preflight_rows':169,'source_preflight_errors':[],'root_and_audio_review':'CLEAR','production_activation':False,'scope':'single finite PCM control; thresholds20ms/2Hz declared before outcomes','cloud_document_drift':'old clean19454/b300686060dd43ea13ef734b51abdf8dbd894f193b987d735ce26bbc54a17e37 preserved locally; exact21018/3a881 local acceptance revision mirrored; no implementation change','status':'actual root guard dispatched; outcome unknown','session':83453}
d['current_numerical_job']={'status':'strict20 finite one-PCM-case rootguard running','session':83453,'another_numeric_job_allowed':False}
d['next']='Close sole strict20 guard83453 and preserve actual results; qualified final0 source/controls/runtime preparation continues independently. No merges.'
p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
print('checkpoint updated with completed original13 and active strict20; no inferred test outcome')
