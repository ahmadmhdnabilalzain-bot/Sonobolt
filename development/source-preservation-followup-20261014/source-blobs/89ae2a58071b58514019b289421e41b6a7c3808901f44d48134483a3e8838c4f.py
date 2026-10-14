"""Recover a summary field from saved artifacts; no inference or source mutation."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,importlib.util,sys
R=Path('/tmp/djai-manual-cue-dev-run-20261014');C=R/'le-mus-e-d-air-contemporain-kptn'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,j):
 with p.open('x') as f:json.dump(j,f,indent=2,allow_nan=False);f.write('\n')
D=Path('/tmp/djai-intro-combined-candidate-20261014/run_cloud_candidate.py')
assert sha(D)=='d0db3a200025aa020e7e4a0d0381d55f03e3a654480562534360b4af84965679'
s=importlib.util.spec_from_file_location('frozen_driver',D);d=importlib.util.module_from_spec(s);s.loader.exec_module(d)
f=read(R/'BLIND-INPUT-FREEZE.json');assert sha(R/'BLIND-INPUT-FREEZE.json')==read(R/'SUMMARY.json')['blind_freeze_sha256']
repo=R/'repository';assert {p.relative_to(repo).as_posix():sha(p) for p in sorted((repo/'src').rglob('*.py'))}==f['source_files_sha256']
old=read(C/'CASE-SUMMARY.json');assert old['error_type']=='KeyError' and old['error']=="'intro_frames'"
r=read(C/'RESULT.json')['result'];assert r['preparation_status']=='prepared_experimental'
full,intro=[Path(r['audio'][k]) for k in ('full','intro')]
canon=[]
for p in (C/'output').rglob('separation.json'):
 j=read(p)
 if j.get('source_sha256')==r['source_sha256']:canon.append(Path(j['canonical_path']))
assert len(canon)==1
args=SimpleNamespace(headroom_policy='uniform_output_gain',vocal_pickup_policy='preserve_half_beat_pickup',source_status='published')
gain=d.verify_output_policy(r,args,full)
d.verify_dependencies(r['dependencies_sha256'],C,(repo/'models').resolve(strict=True))
d.verify_audit_association(read(C/'independent-audit.json'),r,full,intro,canon[0],gain,uniform=True)
geo=d.eight_geometry(r,intro);assert geo==read(C/'eight-bar-geometry.json')
assert read(C/'fresh-handoff-meter.json')['status']=='passed_engineering_policy'
assert read(C/'fresh-full-levels.json')['true_peak_dbfs']<=-1.15
master=read(C/'delivery-master-result.json');assert master['status']=='passed_engineering_peak_copy' and master['source_sha256']==sha(full)
assert master['wav_levels']['true_peak_dbfs']<=-3.1 and master['mp3_levels']['true_peak_dbfs']<=-3.1
assert all(sha(C/'delivery-master'/name)==h for name,h in master['output_sha256'].items())
recovered={'case_id':old['case_id'],'status':'rendered_engineering_only','engine_exit_code':old['execution']['exit_code'],
 'original_harness_summary_failure_preserved':True,'original_case_summary_sha256':sha(C/'CASE-SUMMARY.json'),
 'recovery_method':'derive_intro_length_from_actual_saved_geometry_not_missing_top_level_field','no_inference_rerun':True,
 'intro_seconds':geo['intro_seconds'],'estimated_bar_count':8,'source_cue_seconds':r['cue_source_frame']/r['sample_rate_hz'],
 'body_gain_linear':gain,'independent_pcm_audit_passed':True,'fresh_saved_wav_meter_passed':True,'delivery_mastering_passed':True,
 'master_wav_true_peak_dbfs':master['wav_levels']['true_peak_dbfs'],'master_mp3_true_peak_dbfs':master['mp3_levels']['true_peak_dbfs'],
 'evidence_json_sha256':{p.name:sha(p) for p in C.glob('*.json')},'professional_qualified':False}
write(C/'RECOVERED-CASE-SUMMARY.json',recovered)
write(R/'RECOVERED-SUMMARY.json',{'completed':2,'statuses':['refused','rendered_engineering_only'],'preserved_original_harness_bookkeeping_failures':1,'engine_failures':0,'refusals':1,'rendered_engineering_only':1,'holdout_processed':False,'professional_qualified':False,'recovery_sha256':sha(C/'RECOVERED-CASE-SUMMARY.json')})
print(json.dumps(recovered))