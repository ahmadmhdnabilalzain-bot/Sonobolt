import json,os,pathlib,subprocess
root=pathlib.Path(__file__).absolute().parent.parent
record=json.loads((root/'.runtime/current-stage64-commit.json').read_bytes())
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
environment['GIT_TERMINAL_PROMPT']='0'
def call(*args):return subprocess.run(['C:/Program Files/Git/cmd/git.exe',*args],cwd=root,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
assert call('remote','get-url','origin').stdout.decode().strip()=='https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'
assert call('rev-parse','HEAD').stdout.decode().strip()==record['head']
branch='refs/heads/codex/generated-intro-paired-verification'
assert call('ls-remote','origin',branch).stdout.decode().split()[0]==record['previous_head']
result=call('push','origin','HEAD:'+branch)
assert call('ls-remote','origin',branch).stdout.decode().split()[0]==record['head']
value={'head':record['head'],'remote_branch':branch,'remote_verified':True,'stdout':result.stdout.decode(),'stderr':result.stderr.decode(),'force':False,'merge':False,'CI':False}
with (root/'.runtime/current-stage64-push.json').open('x',encoding='utf-8') as f:f.write(json.dumps(value,indent=2)+'\n')
print(json.dumps(value))
