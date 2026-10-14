import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).absolute().parent.parent
removed=sorted(k for k in os.environ if k.startswith('GIT_'))
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
argv=[sys.executable,'-I','-B',str(root/'.runtime/turbo-current-ci-stage-git-fd-successor/install_workflows_and_stage_once.py'),'--root',str(root),'--self-bytes','17594','--self-sha256','23cf490deb4bf7f82da8520d29dd8df120abdf0993033459c0ef634fd26e2c00','--install-and-stage']
with (root/'.runtime/turbo-stage-git-fd-clean-launch.json').open('x') as f:
 json.dump({'scope':'one reviewed root-only workflow/staging operator','removed_environment_keys_only':removed,'argv':argv},f,indent=2)
raise SystemExit(subprocess.run(argv,cwd=root,env=environment).returncode)
