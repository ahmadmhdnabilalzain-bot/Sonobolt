from pathlib import Path
import ast,base64,hashlib,json
root=Path.cwd();base=root/'.runtime/discovery-retention-tmp-installation-successor'
sources=sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'));tests=sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'));assert len(sources)==116 and len(tests)==126
rows=[]
for name in sorted(sources+tests):
 raw=(root/name).read_bytes();rows.append({'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
assert next(r for r in rows if r['path']=='src/djai/automatic_analysis.py')['sha256']=='ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'
epoch={'schema':'discovery-retention-before-canonical-epoch-v1','status':'root_pinned_current_before_install','row_count':242,'production_source_members':sources,'permanent_test_members':tests,'rows':rows}
b=(json.dumps(epoch,sort_keys=True,indent=2)+'\n').encode();p=base/'ROOT-FRESH-BEFORE-EPOCH.json';assert not p.exists();p.write_bytes(b)
s=(base/'packet/install_once.py').read_text(encoding='utf-8');helpers=s[s.index('def require('):s.index('def main():')]
body='''from pathlib import Path,PurePosixPath
import base64,hashlib,json,os,re,stat,sys
MAX_LEAF=16*1024**2
'''+helpers+'''ROOT=Path('/workspaces/djai-engine')
OUT=Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/inputs/BEFORE-EPOCH.json')
RAW=base64.b64decode(%r)
VALUE=decode(RAW)
require(sys.version_info[:2]==(3,11),'Python3.11 required.')
require(ROOT.resolve(strict=True)==ROOT,'Exact workspace root required.')
require(not os.path.lexists(OUT),'Fresh input already exists.')
held={}
for row in VALUE['rows']:
 path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
def membership():
 require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==VALUE['production_source_members'],'Production membership changed.')
 require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==VALUE['permanent_test_members'],'Permanent membership changed.')
membership();reprove(held,{})
written=owned_write(OUT,RAW,ancestry(OUT));membership();reprove(held,{})
require(hold(OUT)==written,'Fresh before epoch lost original owner.')
print(json.dumps({'status':'captured_cloud_current242_before_epoch','path':str(OUT),'bytes':len(RAW),'sha256':hashlib.sha256(RAW).hexdigest(),'tests_executed':False}),flush=True)
membership();reprove(held,{});require(hold(OUT)==written,'Fresh epoch changed after footer.')
''' % base64.b64encode(b).decode()
ast.parse(body);c=base/'root_capture_fresh_before_epoch.py';c.write_text(body,encoding='utf-8',newline='');print(json.dumps({'epoch_bytes':len(b),'epoch_sha256':hashlib.sha256(b).hexdigest(),'capturer_bytes':c.stat().st_size,'capturer_sha256':hashlib.sha256(c.read_bytes()).hexdigest()}))
