import hashlib,json,os,pathlib,subprocess
root=pathlib.Path(__file__).absolute().parent.parent
receipt_path=root/'.runtime/turbo-current-ci-stage-python311-successor/attempt-e063ced54c414d8696cd53d5f0786abb/STAGED.json'
body=receipt_path.read_bytes();assert len(body)==175325 and hashlib.sha256(body).hexdigest()=='969d5ee4192aff8f60bb69bbbacaa3eb748598963bd7c28ed3d181157c2a2324'
receipt=json.loads(body)
environment={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
environment['GIT_TERMINAL_PROMPT']='0'
git=pathlib.Path('C:/Program Files/Git/cmd/git.exe')
assert hashlib.sha256(git.read_bytes()).hexdigest()=='7b7971dd13f0c3a284e538601f2f9770b3a87dfaccb5fb52d68141c67ed22364'
def call(*args):return subprocess.run([str(git),*args],cwd=root,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
assert call('rev-parse','HEAD').stdout.decode().strip()==receipt['head']
assert call('branch','--show-current').stdout.decode().strip()=='codex/generated-intro-paired-verification'
assert hashlib.sha256((root/'.git/index').read_bytes()).hexdigest()==receipt['verified_new_index_sha256']
assert set(filter(None,call('diff','--cached','--name-only','-z').stdout.decode().split('\0')))==set(receipt['staged_changed_paths'])
for row in receipt['indexed_all624']:
 b=(root/row['path']).read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256']),row['path']
call('diff','--cached','--check')
assert hashlib.sha256((root/'.git/index').read_bytes()).hexdigest()==receipt['verified_new_index_sha256']
result=call('commit','-m','Improve pitch tracking and restore offline lyric assets')
head=call('rev-parse','HEAD').stdout.decode().strip()
assert call('rev-parse','HEAD^').stdout.decode().strip()==receipt['head']
assert call('diff','--cached','--name-only','-z').stdout==b''
value={'scope':'commit only independently reviewed exact stage64','previous_head':receipt['head'],'head':head,'changed_paths':receipt['staged_changed_paths'],'receipt_sha256':hashlib.sha256(body).hexdigest(),'stdout':result.stdout.decode(),'stderr':result.stderr.decode(),'push':False,'CI':False,'merge_clearance':False}
with (root/'.runtime/current-stage64-commit.json').open('x',encoding='utf-8') as f:f.write(json.dumps(value,indent=2)+'\n')
print(json.dumps({'head':head,'previous_head':receipt['head'],'committed_changed_paths':len(receipt['staged_changed_paths']),'stdout':value['stdout'],'push':False,'CI':False,'merge_clearance':False}))
