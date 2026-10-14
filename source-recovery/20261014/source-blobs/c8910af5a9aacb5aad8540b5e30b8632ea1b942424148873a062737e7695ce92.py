import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).absolute().parent.parent
assert Path(sys.executable)==Path('C:/jcad-ci/toolcache/Python/3.11.9/x64/python.exe')
removed=sorted(k for k in os.environ if k.startswith('GIT_'))
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
argv=[sys.executable,'-I','-B',str(root/'.runtime/turbo-current-ci-stage-python311-successor/install_workflows_and_stage_once.py'),'--root',str(root),'--self-bytes','17602','--self-sha256','eafd51cc7df7a0033ad22a60c3203998b856e6bbf86ff1b868e7829eda24811e','--install-and-stage']
with (root/'.runtime/turbo-stage-python311-clean-launch.json').open('x') as f:
 json.dump({'scope':'one reviewed root-only workflow/staging operator','removed_environment_keys_only':removed,'argv':argv},f,indent=2)
raise SystemExit(subprocess.run(argv,cwd=root,env=environment).returncode)
