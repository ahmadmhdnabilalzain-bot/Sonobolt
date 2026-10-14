from pathlib import Path
import json,os,subprocess,sys
ROOT=Path('/workspaces/djai-engine')
os.chdir(ROOT)
XML='/tmp/djai-guarded-temp/discovery-fullsuite-ff8307d6aa804a7ab15ced1c43cc8394.xml'
TEMP='/tmp/djai-guarded-temp/discovery-fullsuite-ff8307d6aa804a7ab15ced1c43cc8394'
assert not os.path.lexists(XML) and not os.path.lexists(TEMP)
env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONPATH=str(ROOT/'src'),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR='/tmp/djai-guarded-temp')
command=[sys.executable,'-B',str(ROOT/'.runtime/run_guarded_check_tmp.py'),'--minimum-launch-mib','1536','--',sys.executable,'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--basetemp='+TEMP,'--junitxml='+XML,'tests']
print(json.dumps({'attempt':'ff8307d6aa804a7ab15ced1c43cc8394','scope':'unfiltered126_permanent_files','junit':XML,'basetemp':TEMP,'guard_caps_unchanged':True,'CI_execution':False}),flush=True)
raise SystemExit(subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL).returncode)
