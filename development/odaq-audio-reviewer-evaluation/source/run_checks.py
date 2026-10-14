"""Fresh original-supervisor statistics tests or heldout evaluation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
ENGINE=Path('/tmp/djai-ci-current134-successor-20261014')
PYTHON='/workspaces/djai-engine/.venv/bin/python'
parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('statistics','evaluate'));args=parser.parse_args()
out=ROOT/'checks'/(args.mode+'-'+uuid.uuid4().hex);out.mkdir(parents=True)
if args.mode=='statistics':
    child=[PYTHON,'-B','-m','pytest','-q','--import-mode=importlib','--rootdir='+str(ENGINE),
        '--junitxml='+str(out/'tests.xml'),'/tmp/test_djai_odaq_statistics.py']
else:
    child=[PYTHON,'-B','/tmp/djai-odaq-evaluate-quality.py']
command=[PYTHON,'-B',str(ENGINE/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',*child]
env=dict(os.environ,PYTHONPATH=str(ENGINE/'src'),PYTHONDONTWRITEBYTECODE='1',
    OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
result=subprocess.run(command,cwd=ENGINE,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=650,check=False)
(out/'stdout.txt').write_bytes(result.stdout);(out/'stderr.txt').write_bytes(result.stderr)
record={'mode':args.mode,'exit_code':result.returncode,'command':command,
    'supervisor_stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'professional_qualified':False}
receipt_path=Path(result.stdout.decode().strip())
assert receipt_path.is_relative_to(ENGINE/'.runtime/verification') and receipt_path.name=='result.json'
raw=receipt_path.read_bytes();guard=json.loads(raw)
record.update(guard_receipt=str(receipt_path),guard_receipt_sha256=hashlib.sha256(raw).hexdigest(),
    guard_status=guard['status'],elapsed_seconds=guard['elapsed_seconds'],peak_rss_mib=guard['peak_process_tree_rss_mib'])
(out/'CHECK.json').write_text(json.dumps(record,indent=2)+'\n')
print((receipt_path.parent/'stdout.txt').read_text(errors='replace')[-16000:])
print((receipt_path.parent/'stderr.txt').read_text(errors='replace')[-3000:])
print(json.dumps(record,indent=2))
raise SystemExit(result.returncode)
