from pathlib import Path
import json,hashlib,ast,zipfile,io,os,stat
r=Path.cwd();base=r/'.runtime/jamalt-discovery-prerequisite-recovery/fresh-controls';pkt=base/'packet';out=r/'.runtime/jamalt-discovery-prerequisite-recovery/fresh-controls-independent';out.mkdir(exist_ok=False)
held={};h=lambda b:hashlib.sha256(b).hexdigest()
def hold(p):
 s=p.lstat();before=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink()
 parents=[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 with p.open('rb') as f:
  z=os.fstat(f.fileno());fd=(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns);assert fd[:6]==before[:6]
  raw=f.read();z=os.fstat(f.fileno());assert fd==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 z=p.lstat();assert before==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 assert parents==[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 held[str(p)]=(raw,before,parents);return raw
def eq(p,row):
 b=hold(p);assert len(b)==row['bytes'] and h(b)==row['sha256'],str(p);return b
def reference(p,b):return {'path':p.relative_to(r).as_posix(),'bytes':len(b),'sha256':h(b)}
# Author is preserving the initial proposal; only stable manifest/payload/root inputs inspected here.
manraw=hold(pkt/'COMMAND-MANIFEST.json');assert (len(manraw),h(manraw))==(105840,'a2abed4bc6a50c0cc24b8ce09834501cdbb7d6be75894681ab863bbed939fc27');m=json.loads(manraw)
assert len(m['root_rows'])==268 and len({x['path'] for x in m['root_rows']})==268
for row in m['root_rows']:eq(r/row['path'],row)
for row in m['payload_rows']:eq(pkt/row['path'],row)
assert len(m['payload_rows'])==7
for prefix,n in [('src/djai',116),('tests',126)]:assert sorted(p.relative_to(r).as_posix() for p in (r/prefix).rglob('*.py'))==m['membership'][prefix] and len(m['membership'][prefix])==n
current={x['path']:x for x in m['root_rows']};assert len(m['canonical_epoch_rows'])==242
assert {x['path'] for x in m['canonical_epoch_rows']}==set(m['membership']['src/djai']+m['membership']['tests'])
assert all(current[x['path']]==x for x in m['canonical_epoch_rows'])
assoc='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
a=json.loads(eq(r/assoc,current[assoc]));assert current[assoc]['sha256']=='ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'
for name,row in a['files'].items():assert current[name]==row
old=eq(r/m['original_test_reference']['path'],m['original_test_reference']);new=hold(pkt/'discovery/controls/test_discovery_proof_reuse.py')
tree=ast.parse(old);tmpnext=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='TMP_ROOT' for x in n.targets))
oldpath=ast.literal_eval(tmpnext.value.args[0]);oldid=oldpath.rsplit('-',1)[1];newid=m['selections']['discovery10']['attempt']
assert new.replace(newid.encode(),oldid.encode())==old
newtree=ast.parse(new);functions=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,ast.FunctionDef)}
assert {k:v for k,v in functions(tree).items() if k.startswith('test_')}=={k:v for k,v in functions(newtree).items() if k.startswith('test_')}
caseids=[]
for file in ['test_exact_viterbi.py','test_pitch_connection.py','test_pyin_implementation_closure.py']:
 p=r/'development/pyin-production-integration-candidate/tests'/file;t=ast.parse(hold(p))
 caseids += [{'classname':'tests.'+p.stem,'name':n.name} for n in t.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert caseids==m['selections']['pyin28']['expected_cases'] and len(caseids)==28
assert [n.name for n in newtree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]==[x['name'] for x in m['selections']['discovery10']['expected_cases']]
f=json.loads(hold(pkt/'discovery/controls/SOURCE-FREEZE.json'))
for row in f['owned_files']+f['external_files']:
 if row['path'].startswith(('controls/','inputs/')):eq(pkt/'discovery'/row['path'],row)
 else:assert current[row['path']]==row
for k,x in m['selections'].items():
 assert x['guard_argv'][6:]==x['child_argv']
 assert x['environment']['PYTHONPATH']=='/workspaces/djai-engine/src'
 assert all(x['environment'][key]=='2' for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'])
 assert x['canonical_mode_required'] is True and x['no_filters_or_skip_concessions'] is True
for p,(raw,s,par) in list(held.items()):assert hold(Path(p))==raw and held[p][1:]==(s,par)
d={'schema':'jamalt-discovery-fresh-controls-independent-preliminary-v1','status':'ROOT_PAYLOAD_CASE_ASSOCIATIONS_CLEAR_OPERATOR_CLEANUP_SUCCESSOR_PENDING','manifest_reference':reference(pkt/'COMMAND-MANIFEST.json',manraw),'verified_root_rows':268,'verified_payload_rows':7,'current_canonical_rows':242,'production_count':116,'permanent_count':126,'discovery_full_buffer_reverse_UUID_exact':True,'discovery_case_AST_count':10,'strict_case_names_exact':28,'strict_association_sha256':current[assoc]['sha256'],'finding':'Final terminal cleanup assertion can mask primary failure if terminal is replaced or missing; author preserving initial operator before narrow original-owner conditional/secondary-note fix. No other concrete command/fixture/admission mismatch found.','no_target_imports_tests_or_cloud':True,'actual_outcome':None}
b=(json.dumps(d,sort_keys=True,indent=2)+'\n').encode();p=out/'PRELIMINARY.json'
with p.open('xb') as f:f.write(b)
print(len(b),h(b),len(held))
