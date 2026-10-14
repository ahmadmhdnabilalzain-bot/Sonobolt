import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).absolute().parent.parent
removed=sorted(k for k in os.environ if k.startswith('GIT_'))
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
argv=[sys.executable,'-I','-B',str(root/'.runtime/turbo-current-ci-stage-hardlink-successor/install_workflows_and_stage_once.py'),'--root',str(root),'--self-bytes','16981','--self-sha256','5f5ac17ff7fc27e2814c6ee4cba59f5e56503ffd3a16d7b511a5503063e7a076','--install-and-stage']
with (root/'.runtime/turbo-stage-hardlink-clean-launch.json').open('x') as f:
 json.dump({'scope':'one reviewed root-only workflow/staging operator','removed_environment_keys_only':removed,'argv':argv},f,indent=2)
raise SystemExit(subprocess.run(argv,cwd=root,env=environment).returncode)
