from pathlib import Path
import ast,hashlib,json,uuid
base=Path('.runtime/discovery-retention-tmp-installation-successor');attempt=uuid.uuid4().hex
s='''from pathlib import Path
import json,os,subprocess,sys
ROOT=Path('/workspaces/djai-engine')
os.chdir(ROOT)
XML='/tmp/djai-guarded-temp/discovery-canonical10-%s.xml'
TEMP='/tmp/djai-guarded-temp/discovery-canonical10-%s'
assert not os.path.lexists(XML) and not os.path.lexists(TEMP)
env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONPATH=str(ROOT/'src'),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR='/tmp/djai-guarded-temp',DJAI_DISCOVERY_EPOCH_PATH='/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/attempt-63c74c9931c14472b6014290c90b6e79/CURRENT-EPOCH.json',DJAI_DISCOVERY_EPOCH_BYTES='48792',DJAI_DISCOVERY_EPOCH_SHA256='41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c')
command=[sys.executable,'-B',str(ROOT/'.runtime/run_guarded_check_tmp.py'),'--minimum-launch-mib','1536','--',sys.executable,'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--import-mode=importlib','--basetemp='+TEMP,'--junitxml='+XML,'/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/controls/test_discovery_proof_reuse.py']
print(json.dumps({'attempt':'%s','canonical_subject_bytes':85159,'canonical_subject_sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114','junit':XML,'basetemp':TEMP,'guard_caps_unchanged':True,'CI_execution':False}),flush=True)
raise SystemExit(subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL).returncode)
'''%(attempt,attempt,attempt)
ast.parse(s);p=base/'root_run_canonical10_once.py';assert not p.exists();p.write_text(s,encoding='utf-8',newline='');j={'attempt':attempt,'launcher_bytes':p.stat().st_size,'launcher_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'junit':'/tmp/djai-guarded-temp/discovery-canonical10-'+attempt+'.xml','canonical_source_bytes':85159,'canonical_source_sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114','status':'root_prepared_not_executed'};(base/'ROOT-CANONICAL10-COMMAND.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
