from pathlib import Path
import ast,hashlib,json,uuid
base=Path('.runtime/discovery-retention-tmp-installation-successor');attempt=uuid.uuid4().hex
s='''from pathlib import Path
import json,os,subprocess,sys
ROOT=Path('/workspaces/djai-engine')
os.chdir(ROOT)
XML='/tmp/djai-guarded-temp/discovery-fullsuite-%s.xml'
TEMP='/tmp/djai-guarded-temp/discovery-fullsuite-%s'
assert not os.path.lexists(XML) and not os.path.lexists(TEMP)
env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONPATH=str(ROOT/'src'),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR='/tmp/djai-guarded-temp')
command=[sys.executable,'-B',str(ROOT/'.runtime/run_guarded_check_tmp.py'),'--minimum-launch-mib','1536','--',sys.executable,'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--import-mode=importlib','--basetemp='+TEMP,'--junitxml='+XML,'tests']
print(json.dumps({'attempt':'%s','scope':'unfiltered126_permanent_files','junit':XML,'basetemp':TEMP,'guard_caps_unchanged':True,'CI_execution':False}),flush=True)
raise SystemExit(subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL).returncode)
'''%(attempt,attempt,attempt)
ast.parse(s);p=base/'root_run_fullsuite_once.py';assert not p.exists();p.write_text(s,encoding='utf-8',newline='');j={'attempt':attempt,'launcher_bytes':p.stat().st_size,'launcher_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'junit':'/tmp/djai-guarded-temp/discovery-fullsuite-'+attempt+'.xml','canonical_source_bytes':85159,'canonical_source_sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114','status':'root_prepared_not_executed','selection':'tests unfiltered126 files; exactcases/outcomes requireactualXML'};(base/'ROOT-FULLSUITE-COMMAND.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
