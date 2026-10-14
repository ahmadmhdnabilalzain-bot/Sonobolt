import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).absolute().parent.parent
removed=sorted(k for k in os.environ if k.startswith('GIT_'))
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
argv=[sys.executable,'-I','-B',str(root/'.runtime/turbo-current-ci-stage-operator-preparation/install_workflows_and_stage_once.py'),'--root',str(root),'--self-bytes','16829','--self-sha256','a9d9311c97f23dc7c64370531200c49296d2a36a32e7a4b66de0ba6b72bca643','--install-and-stage']
with (root/'.runtime/turbo-stage-clean-launch.json').open('x') as f:
 json.dump({'scope':'one reviewed root-only workflow/staging operator','removed_environment_keys_only':removed,'argv':argv},f,indent=2)
raise SystemExit(subprocess.run(argv,cwd=root,env=environment).returncode)
