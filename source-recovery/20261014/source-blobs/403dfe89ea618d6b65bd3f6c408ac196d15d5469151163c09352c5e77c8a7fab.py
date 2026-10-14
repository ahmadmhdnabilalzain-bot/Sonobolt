"""Retain first unexecuted union and bind only its declared source namespaces."""
import ast,hashlib,json,pathlib,shutil,zipfile
OWN=pathlib.Path(__file__).resolve().parent;ROOT=OWN.parents[1];PACKET=OWN/'packet'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
prior=OWN/'frozen-unexecuted-v1';prior.mkdir(exist_ok=False)
for leaf in ('SOURCE-PROPOSAL.json','SOURCE138.zip','dispatch_once.py','OPERATOR-PROPOSAL.json','OPERATOR-DELTA.json','build_source.py','build_dispatch.py'):shutil.copyfile(OWN/leaf,prior/leaf)
shutil.copytree(PACKET,prior/'packet')
path=PACKET/'tests/test_prepared_public_route.py';before=path.read_bytes();s=before.decode()
old="sorted(p.relative_to(CANDIDATE).as_posix() for p in CANDIDATE.rglob('*.py'))"
new="sorted(p.relative_to(CANDIDATE).as_posix() for folder in (CANDIDATE/'src/djai',CANDIDATE/'tests') for p in folder.rglob('*.py'))"
assert s.count(old)==2;s=s.replace(old,new);assert s.replace(new,old).encode()==before
def funcs(v):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(v).body if isinstance(n,ast.FunctionDef)}
assert all(v==funcs(s)[k] for k,v in funcs(before).items() if k!='epoch')
path.write_bytes(s.encode())
freeze=json.loads((PACKET/'SOURCE-FREEZE.json').read_bytes())
for key in ('candidate_files','owned_files'):
 for row in freeze[key]:
  if row.get('candidate_path',row['path'])=='tests/test_prepared_public_route.py':row.update(bytes=len(s.encode()),sha256=sha(s.encode()))
(PACKET/'SOURCE-FREEZE.json').write_bytes(enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE138.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for row in freeze['candidate_files']:z.writestr(row['path'],(PACKET/row['path']).read_bytes())
 z.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())
with zipfile.ZipFile(OWN/'SOURCE138.zip') as z:
 assert len(z.namelist())==138 and len(set(z.namelist()))==138 and z.testzip() is None
 for name in z.namelist():assert z.read(name)==(PACKET/name).read_bytes()
proposal=json.loads((OWN/'SOURCE-PROPOSAL.json').read_bytes())
proposal['changes']['tests/test_prepared_public_route.py']['scope']='Only subjects fixture imports the same private djai tree and epoch own-membership names exactly src/djai + tests. All137 declared bodies are still held; genuine archived runtime implementation copies remain governed by controller authority. Every musical oracle and selected test byte is unchanged.'
proposal['preserved_initial_unexecuted_source']=ref(prior/'SOURCE-PROPOSAL.json')
proposal['source_packet_reference']=ref(OWN/'SOURCE138.zip');proposal['source_freeze_reference']=ref(PACKET/'SOURCE-FREEZE.json')
(OWN/'SOURCE-PROPOSAL.json').write_bytes(enc(proposal))
operator=(OWN/'dispatch_once.py').read_bytes().decode();oldoperator=operator
for label,oldpath,newpath in [('FREEZE',prior/'packet/SOURCE-FREEZE.json',PACKET/'SOURCE-FREEZE.json'),('ARCHIVE',prior/'SOURCE138.zip',OWN/'SOURCE138.zip')]:
 oldref=ref(oldpath);newref=ref(newpath)
 for suffix,oldvalue,newvalue in [('_BYTES=',str(oldref['bytes']),str(newref['bytes'])),("_SHA=",repr(oldref['sha256']),repr(newref['sha256']))]:
  oldconst=label+suffix+oldvalue;assert operator.count(oldconst)==1;operator=operator.replace(oldconst,label+suffix+newvalue)
assert funcs(operator)==funcs(oldoperator)
(OWN/'dispatch_once.py').write_bytes(operator.encode())
delta=json.loads((OWN/'OPERATOR-DELTA.json').read_bytes())
for label,oldpath,newpath in [('FREEZE',prior/'packet/SOURCE-FREEZE.json',PACKET/'SOURCE-FREEZE.json'),('ARCHIVE',prior/'SOURCE138.zip',OWN/'SOURCE138.zip')]:
 oldref=ref(oldpath);newref=ref(newpath)
 for suffix,oldvalue,newvalue in [('_BYTES=',str(oldref['bytes']),str(newref['bytes'])),("_SHA=",repr(oldref['sha256']),repr(newref['sha256']))]:
  rows=[r for r in delta['changes'] if r['new']==label+suffix+oldvalue];assert len(rows)==1;rows[0]['new']=label+suffix+newvalue
reverse=operator
for row in reversed(delta['changes']):assert reverse.count(row['new'])==row['count'];reverse=reverse.replace(row['new'],row['old'])
assert reverse==(ROOT/delta['predecessor']['path']).read_text()
(OWN/'OPERATOR-DELTA.json').write_bytes(enc(delta))
op=json.loads((OWN/'OPERATOR-PROPOSAL.json').read_bytes())
for key,p in [('operator_reference',OWN/'dispatch_once.py'),('source_proposal_reference',OWN/'SOURCE-PROPOSAL.json'),('source_packet_reference',OWN/'SOURCE138.zip'),('source_freeze_reference',PACKET/'SOURCE-FREEZE.json'),('operator_delta_reference',OWN/'OPERATOR-DELTA.json')]:op[key]=ref(p)
argv=op['root_only_invocation'];argv[argv.index('--operator-bytes')+1]=str(op['operator_reference']['bytes']);argv[argv.index('--operator-sha256')+1]=op['operator_reference']['sha256']
op['preserved_initial_unexecuted_operator']=ref(prior/'OPERATOR-PROPOSAL.json')
(OWN/'OPERATOR-PROPOSAL.json').write_bytes(enc(op))
for row in freeze['candidate_files']:
 b=(PACKET/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
for row in freeze['canonical_external_files']:
 b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
print(json.dumps({k:ref(OWN/k) for k in ('SOURCE-PROPOSAL.json','SOURCE138.zip','dispatch_once.py','OPERATOR-PROPOSAL.json','OPERATOR-DELTA.json')}))
print(json.dumps({'freeze':ref(PACKET/'SOURCE-FREEZE.json'),'support':ref(path)}))
