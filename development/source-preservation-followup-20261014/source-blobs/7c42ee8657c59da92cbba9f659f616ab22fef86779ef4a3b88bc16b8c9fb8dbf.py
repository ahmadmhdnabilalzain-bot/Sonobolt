from pathlib import Path
import json,subprocess,hashlib,xml.etree.ElementTree as ET
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-FBF519-independent-review');repo='ahmadmhdnabilalzain-bot/djai-engine';rid=38517797518;sha='fbf5196b8a94f608cdf43379aabd6dd386dba2b8';ref=json.loads((r/'SOURCE-REFERENCE.json').read_text());assert len(ref['expected_sources'])==121 and len(ref['expected_tests'])==134
run=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{rid}']));jobs=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{rid}/jobs?per_page=100']));(r/'RUN-API.json').write_text(json.dumps(run,indent=2)+'\n');(r/'JOBS-API.json').write_text(json.dumps(jobs,indent=2)+'\n');assert run['head_sha']==sha and run['run_attempt']==1 and run['conclusion']=='success' and run['event']=='workflow_dispatch';assert len(jobs['jobs'])==11 and sum(x['conclusion']=='success' for x in jobs['jobs'])==9 and sum(x['conclusion']=='skipped' for x in jobs['jobs'])==2
expected_flags={'check_staged':False,'check_container':False,'check_candidates':True,'check_native':True,'check_public_path':True,'check_torch':True,'check_effects':True};expected={}
for name in ['base-verification-ubuntu-24.04','base-verification-windows-2022']:expected[name]={'base-tests.xml':(1950,9),'pyin-production-tests.xml':(28,0),'discovery-retention-tests.xml':(10,0)}
expected.update({'cpu-torch-verification':{'torch-tests.xml':(41,1)},'connected-candidate-verification':{'connected-candidate-tests.xml':(128,0)},'repair-candidate-verification':{'candidate-tests.xml':(1464,5),'direct-publication-tests.xml':(16,0),'adjacent-ci-software-tests.xml':(53,0),'pyin-current-ci-software-tests.xml':(10,0),'discovery-ci-software-tests.xml':(10,0)}})
for scope,n in [('library_sixteen',16),('library_twenty',1),('process_six',6),('process_twenty',1)]:expected['adjacent-set-'+scope]={'adjacent-'+scope+'-tests.xml':(n,0)}
rows=[];fresh_guards=[];bindings=[];legacy=[]
for name,xmls in expected.items():
 d=r/name;selected=list(d.rglob('selected-inputs.json'));assert len(selected)==1;v=json.loads(selected[0].read_text());assert v['inputs']==expected_flags and v['run_id']==rid and v['run_attempt']==1 and v['head_sha']==sha and v['repository']==repo
 for xml,(n,skips) in xmls.items():
  paths=list(d.rglob(xml));assert len(paths)==1;path=paths[0];cases=list(ET.parse(path).iter('testcase'));assert len(cases)==n and sum(x.find('skipped') is not None for x in cases)==skips and not any(x.find('failure') is not None or x.find('error') is not None for x in cases)
  allowed=ref['base_excluded_skips'] if xml=='base-tests.xml' else ref['candidate_excluded_skips'] if xml=='candidate-tests.xml' else ref['cpu_excluded_skips'] if xml=='torch-tests.xml' else {}
  for x in cases:
   skip=x.find('skipped')
   if skip is not None:
    key=x.get('name');assert key in allowed and any(reason in (skip.get('message','')+' '+(skip.text or '')) for reason in allowed[key]),(name,key)
  rows.append({'artifact':name,'xml':xml,'tests':n,'passed':n-skips,'declared_skips':skips,'errors':0,'failures':0,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 for p in (d/'.runtime/verification').glob('guarded-*/result.json'):
  g=json.loads(p.read_text());cmd=g['command'];fresh=any(str(x).startswith('--junitxml=verification/') and 'receipt-portability-original' not in str(x) for x in cmd) or 'scripts/verify_native_mix.py' in cmd
  if fresh:
   assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'];assert g['limits']=={'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
   norm={ 'src/djai/'+k.replace('\\','/').split('/src/djai/',1)[1]:v for k,v in g['source_hashes_at_launch'].items()};assert norm==ref['expected_sources'],(name,p.parent.name,len(norm))
   for stream in ['stdout','stderr']:assert hashlib.sha256((p.parent/(stream+'.txt')).read_bytes()).hexdigest()==g[stream+'_sha256']
   for x in cmd:
    if str(x).startswith('--junitxml=verification/'):
     xml=str(x).rsplit('/',1)[-1];assert xml in xmls;passed=xmls[xml][0]-xmls[xml][1];assert str(passed)+' passed' in (p.parent/'stdout.txt').read_text(errors='replace'),(name,xml)
   fresh_guards.append({'artifact':name,'guard':p.parent.name,'command_junit':[x for x in cmd if str(x).startswith('--junitxml=')],'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'all121_source_hashes_match':True,'actual_stream_hashes_match':True,'original_limits_match':True})
  else:legacy.append({'artifact':name,'guard':p.parent.name,'status':g['status'],'returncode':g['returncode'],'current_pass_claimed':False})
 if name.startswith('base-'):
  v=json.loads((d/'.runtime/discovery-current-ci/CURRENT-EPOCH.json').read_text());actual={x['path']:x['sha256'] for x in v['rows']};assert actual=={**ref['expected_sources'],**ref['expected_tests']};bindings.append({'artifact':name,'all121_and134_epoch_sha_rows_match':True})
 if name.startswith('adjacent-'):
  scope=name[len('adjacent-set-'):];p=d/('verification/adjacent-'+scope+'-admission.json');v=json.loads(p.read_text());assert v['head_sha']==sha and v['github']=={'head_sha':sha,'repository':repo,'run_attempt':1,'run_id':rid};proofs=v['original_local_proofs'];d1=[x for x in proofs if str(x.get('path','')).endswith('/tests/test_intro_selection.py')];assert len(d1)==1 and d1[0]['sha256']==ref['expected_tests']['tests/test_intro_selection.py'];bindings.append({'artifact':name,'d1_original_local_proof_match':True})
assert len(fresh_guards)==15,len(fresh_guards)
negative=r/'repair-candidate-verification/verification/receipt-portability-original.xml';cases=list(ET.parse(negative).iter('testcase'));assert len(cases)==4 and sum(x.find('failure') is not None for x in cases)==3 and not any(x.find('error') is not None or x.find('skipped') is not None for x in cases)
report={'schema':'independent-readonly-successful-ci-artifact-review-v1','head_sha':sha,'run_id':rid,'run_attempt':1,'selected_jobs_success':9,'unselected_jobs_skipped':2,'selected_flags':expected_flags,'artifact_zip_digests_all_verified':True,'junit_scopes':rows,'fresh_guards':fresh_guards,'source_test_bindings':bindings,'literal_or_expected_negative_guards':legacy,'expected_negative_fixture':{'tests':4,'failures':3,'never_claimed_pass':True,'consumer':'verify.yml Reproduce original receipt fixture failure expressly requires exit1/4cases/3failures; unchanged published lines96-113'},'base_and_cpu_tests_not_claimed_guarded':'Workflow invokes main Base and CPU pytest directly. Their JUnit/job/input evidence is verified, not represented as guarded scopes. Fresh pYIN/discovery/native subscopes are guarded.','qualification_status':'fbf source CI success; exact-head bootstrap qualification remains separate and is owned by root','musical_qualification':False}
raw=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();(r/'INDEPENDENT-REVIEW.json').write_bytes(raw);print(json.dumps({'report_sha256':hashlib.sha256(raw).hexdigest(),'fresh_guards':len(fresh_guards),'junit_scopes':len(rows),'source_test_binding_artifacts':len(bindings),'source_ci_success_only':True}))