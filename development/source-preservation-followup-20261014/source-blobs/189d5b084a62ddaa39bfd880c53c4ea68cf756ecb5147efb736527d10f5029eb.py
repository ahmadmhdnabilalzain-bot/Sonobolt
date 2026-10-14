"""Two fixed development recordings; human timing labels are never read here."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,importlib.util,subprocess,os,shutil,traceback,time,sys
ROOT=Path('/tmp/djai-manual-cue-dev-run-20261014')
REPO=ROOT/'repository'
COMMIT='40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
CAT=Path('/tmp/djai-genre-expansion-20261014/manual-cue-three/BLIND-RIGHTS-CLOSED-SOURCE-CATALOGUE.json')
DRIVER=Path('/tmp/djai-intro-combined-candidate-20261014/run_cloud_candidate.py')
AUDIT=Path('/tmp/djai-intro-combined-candidate-20261014/independent_audit.py')
PYTHON='/workspaces/djai-engine/.venv/bin/python'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def put(p,obj):driver.atomic(p,obj)
def source_inventory():
 return {p.relative_to(REPO).as_posix():sha(p) for p in sorted((REPO/'src').rglob('*.py'))}
def clean():
 assert subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip()==COMMIT
 assert not subprocess.check_output(['git','-C',str(REPO),'diff','--name-only'],text=True).strip()
 assert source_inventory()==baseline
assert sha(DRIVER)=='d0db3a200025aa020e7e4a0d0381d55f03e3a654480562534360b4af84965679'
assert sha(AUDIT)=='686be7ddfc570891d42346e8282e93fc62ff8eada0c6e4b592d18bd8c63fde69'
assert sha(CAT)=='fc3de59586dc26f71e6a340c4a2e7b9a309c1c30ae5ab30f0dc3c0745848115e'
driver=load('frozen_manual_driver',DRIVER);observer=load('frozen_manual_audit',AUDIT)
catalog=json.loads(CAT.read_text());assert catalog['ground_truth_included'] is False
rows=[r for r in catalog['tracks'] if r['split_proposal']=='development']
assert [r['case_id'] for r in rows]==['rxbyn-bad-side','le-mus-e-d-air-contemporain-kptn']
ROOT.mkdir(exist_ok=False)
subprocess.run(['git','clone','--no-hardlinks','/tmp/djai-ci-current134-successor-20261014',str(REPO)],check=True)
subprocess.run(['git','-C',str(REPO),'checkout','--detach',COMMIT],check=True)
(REPO/'models').symlink_to('/workspaces/djai-engine/models',target_is_directory=True)
baseline=source_inventory();clean()
freeze={'github_commit':COMMIT,'source_files_sha256':baseline,'blind_catalogue_sha256':sha(CAT),
 'driver_sha256':sha(DRIVER),'independent_audit_sha256':sha(AUDIT),'runner_sha256':sha(__file__),
 'policies':{'cue':'first_vocal','headroom':'uniform_output_gain','pickup':'preserve_half_beat_pickup'},
 'workers':1,'ground_truth_read':False,'language_override':None,'holdout_run':False,'professional_qualified':False,'tracks':rows}
for row in rows:
 p=Path(row['source_path']);assert sha(p)==row['source_sha256'] and p.stat().st_size==row['source_bytes']
 for prefix in ('native_probe','initial_packet_delay_evidence'):
  assert sha(row[prefix+'_path'])==row[prefix+'_sha256']
put(ROOT/'BLIND-INPUT-FREEZE.json',freeze);freeze_hash=sha(ROOT/'BLIND-INPUT-FREEZE.json')
environment=dict(os.environ,PYTHONPATH=str(REPO/'src'),PYTHONDONTWRITEBYTECODE='1',DJAI_CORPUS_REPOSITORY=str(REPO),
 HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
os.environ['PYTHONPATH']=str(REPO/'src');sys.path.insert(0,str(REPO/'src'))
from djai.quality import loudness, master_peak_copy
from djai.intro_preparation import audit_intro_handoff
import psutil
summaries=[]
for row in rows:
 case=ROOT/row['case_id'];case.mkdir(exist_ok=False);source=case/'source.mp3'
 summary={'case_id':row['case_id'],'professional_qualified':False,'stage':'preflight','started_at':driver.now()}
 try:
  assert psutil.virtual_memory().available>=4*1024**3,'Insufficient RAM headroom for sequential worker'
  assert shutil.disk_usage(ROOT).free>=6*1024**3,'Insufficient owned render disk headroom'
  shutil.copyfile(row['source_path'],source);assert sha(source)==row['source_sha256']
  clean();assert sha(ROOT/'BLIND-INPUT-FREEZE.json')==freeze_hash
  summary['stage']='engine'
  command=[PYTHON,'-B','-m','djai','prepare-intro',str(source),'--cue-policy','first_vocal',
   '--headroom-policy','uniform_output_gain','--vocal-pickup-policy','preserve_half_beat_pickup','--output',str(case/'output')]
  result,execution=driver.run_cli(command,case,environment)
  put(case/'RESULT.json',{'result':result,'execution':execution,'source_sha256':row['source_sha256'],'blind_freeze_sha256':freeze_hash})
  summary['execution']=execution
  if result is None:
   summary['status']='failed_engine'
  elif result.get('preparation_status')=='unsupported':
   summary.update(status='refused',reason=result.get('reason') or result.get('selection',{}).get('reason'))
  else:
   assert result.get('preparation_status')=='prepared_experimental' and result.get('professional_qualified') is False
   assert result['source_sha256']==row['source_sha256']
   put(case/'used-model-dependencies.json',driver.verify_dependencies(result['dependencies_sha256'],case,(REPO/'models').resolve(strict=True)))
   full,intro,preview=[driver.within(result['audio'][r],case) for r in ('full','intro','preview')]
   assert all(sha(p)==result['output_sha256'][p.name] for p in (full,intro,preview))
   canonicals=[]
   for p in (case/'output').rglob('separation.json'):
    report=json.loads(p.read_text())
    if report.get('source_sha256')==row['source_sha256']:canonicals.append(driver.within(report['canonical_path'],case))
   assert len(canonicals)==1
   summary['stage']='independent_audit'
   args=SimpleNamespace(headroom_policy='uniform_output_gain',vocal_pickup_policy='preserve_half_beat_pickup',source_status='published')
   gain=driver.verify_output_policy(result,args,full)
   construction=result['construction']
   audit=observer.audit_intro(full,intro,canonicals[0],result['cue_source_frame'],construction['phrase_frames'],construction['final_bar_start_frame'],body_gain_linear=gain)
   put(case/'independent-audit.json',audit)
   driver.verify_audit_association(audit,result,full,intro,canonicals[0],gain,uniform=True)
   put(case/'eight-bar-geometry.json',driver.eight_geometry(result,intro))
   summary['stage']='fresh_meter'
   handoff=audit_intro_handoff(full,result['cue_output_frame']);put(case/'fresh-handoff-meter.json',handoff)
   assert handoff['status']=='passed_engineering_policy'
   assert handoff['meter']['summary']['true_peak_dbfs']<=-1.15
   native=driver.probe(full,minimum=.4,maximum=1200);levels=loudness(full,native['duration_seconds'])
   put(case/'fresh-full-levels.json',levels);assert levels['status']=='measured' and levels['true_peak_dbfs']<=-1.15
   summary['stage']='delivery_mastering'
   master=master_peak_copy(full,case/'delivery-master',ceiling_dbfs=-3.,export_mp3=True)
   put(case/'delivery-master-result.json',master)
   assert master['status']=='passed_engineering_peak_copy' and master['source_sha256']==sha(full)
   assert master['wav_levels']['true_peak_dbfs']<=-3.1 and master['mp3_levels']['true_peak_dbfs']<=-3.1
   assert all(sha(case/'delivery-master'/name)==identity for name,identity in master['output_sha256'].items())
   summary.update(status='rendered_engineering_only',intro_seconds=result['intro_frames']/result['sample_rate_hz'],
    source_cue_seconds=result['cue_source_frame']/result['sample_rate_hz'],body_gain_linear=gain,independent_pcm_audit_passed=True,
    fresh_saved_wav_meter_passed=True,delivery_mastering_passed=True,master_wav_true_peak=master['wav_levels']['true_peak_dbfs'],master_mp3_true_peak=master['mp3_levels']['true_peak_dbfs'])
 except Exception as error:
  summary.update(status='failed',error_type=type(error).__name__,error=str(error))
  (case/'exception.log').write_text(traceback.format_exc())
 finally:
  summary['source_unchanged']=sha(row['source_path'])==row['source_sha256'] and (not source.exists() or sha(source)==row['source_sha256'])
  try:clean();assert sha(ROOT/'BLIND-INPUT-FREEZE.json')==freeze_hash;summary['source_code_unchanged']=True
  except Exception as error:summary.update(status='failed_integrity',integrity_error=str(error))
  summary['finished_at']=driver.now();put(case/'CASE-SUMMARY.json',summary);summaries.append(summary)
  put(ROOT/'SUMMARY.json',{'cases':summaries,'completed':len(summaries),'expected':2,'withheld_run':False,'ground_truth_read':False,'professional_qualified':False,'blind_freeze_sha256':freeze_hash})
  print(json.dumps(summary),flush=True)
print(json.dumps({'completed':len(summaries),'statuses':[s['status'] for s in summaries],'professional_qualified':False}),flush=True)