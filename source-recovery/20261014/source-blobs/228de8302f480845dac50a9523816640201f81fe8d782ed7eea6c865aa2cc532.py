import json
import os
from pathlib import Path
import subprocess
import sys
root = Path(sys.argv[1] if len(sys.argv)>1 else '/tmp/djai-el-haraka-full-20261014')
os.chdir(root)
sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                  PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
from djai.cache import file_hash
freeze = json.loads((root/'CURRENT-FREEZE.json').read_text())
for name,identity in freeze.items(): assert file_hash(root/name) == identity,name
command = [sys.executable,'-B',str(root/'scripts/run_guarded_check.py'),'--',
           sys.executable,'-B','-m','pytest','-q','--tb=short','--junitxml=full-tests.xml']
result = subprocess.run(command,timeout=650)
for name,identity in freeze.items(): assert file_hash(root/name) == identity,name
print(json.dumps({'guarded_check_exit':result.returncode,'freeze_unchanged':True}),flush=True)
raise SystemExit(result.returncode)
