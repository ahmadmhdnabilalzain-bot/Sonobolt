import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).absolute().parent.parent
removed=sorted(k for k in os.environ if k.startswith('GIT_'))
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
argv=[sys.executable,'-I','-B',str(root/'.runtime/turbo-current-ci-stage-git-interface-successor/install_workflows_and_stage_once.py'),'--root',str(root),'--self-bytes','17610','--self-sha256','41bb1eadaf56151498dc12a248121f43e5361f8ead5371755a7d85c9d602049d','--install-and-stage']
with (root/'.runtime/turbo-stage-git-interface-clean-launch.json').open('x') as f:
 json.dump({'scope':'one reviewed root-only workflow/staging operator','removed_environment_keys_only':removed,'argv':argv},f,indent=2)
raise SystemExit(subprocess.run(argv,cwd=root,env=environment).returncode)
