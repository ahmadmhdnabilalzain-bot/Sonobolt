from pathlib import Path
import json,os,subprocess,sys
ROOT=Path('/workspaces/djai-engine')
os.chdir(ROOT)
XML='/tmp/djai-guarded-temp/discovery-canonical10-3521e6fc33444753b5d3427024ee51f0.xml'
TEMP='/tmp/djai-guarded-temp/discovery-canonical10-3521e6fc33444753b5d3427024ee51f0'
assert not os.path.lexists(XML) and not os.path.lexists(TEMP)
env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONPATH=str(ROOT/'src'),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR='/tmp/djai-guarded-temp',DJAI_DISCOVERY_EPOCH_PATH='/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/attempt-63c74c9931c14472b6014290c90b6e79/CURRENT-EPOCH.json',DJAI_DISCOVERY_EPOCH_BYTES='48792',DJAI_DISCOVERY_EPOCH_SHA256='41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c')
command=[sys.executable,'-B',str(ROOT/'.runtime/run_guarded_check_tmp.py'),'--minimum-launch-mib','1536','--',sys.executable,'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--import-mode=importlib','--basetemp='+TEMP,'--junitxml='+XML,'/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/controls/test_discovery_proof_reuse.py']
print(json.dumps({'attempt':'3521e6fc33444753b5d3427024ee51f0','canonical_subject_bytes':85159,'canonical_subject_sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114','junit':XML,'basetemp':TEMP,'guard_caps_unchanged':True,'CI_execution':False}),flush=True)
raise SystemExit(subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL).returncode)
