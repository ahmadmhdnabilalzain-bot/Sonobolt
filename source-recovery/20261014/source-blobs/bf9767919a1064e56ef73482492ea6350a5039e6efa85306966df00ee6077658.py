"""One source/metadata-only boot successor; preserves the original packet."""
import ast,hashlib,json,pathlib,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
OLD=pathlib.Path(__file__).resolve().parent
OUT=OLD/'current-boot-successor';OUT.mkdir(exist_ok=False)
BOOT='c5befbc5-e5d2-4eb7-9c17-5b8dcab3da4d'
REMOTE='/tmp/pulse-natural-seventeen-source-c5befbc5-1649de3b076a40448c32f102c3b0cb84.zip'
SELF='/tmp/dispatch_pulse_natural_seventeen_c5befbc5_1649de3b076a40448c32f102c3b0cb84.py'
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
 p.open('xb').write(b);assert p.read_bytes()==b
manifest=json.loads((OLD/'COMMAND-MANIFEST.json').read_bytes());assert manifest['boot_id_required']=='8613840e-17e3-453e-bc87-31c051cc2165'
manifest['boot_id_required']=BOOT;save(OUT/'COMMAND-MANIFEST.json',enc(manifest))
with zipfile.ZipFile(OLD/'SOURCE145.zip') as old,zipfile.ZipFile(OUT/'SOURCE145.zip','x',zipfile.ZIP_DEFLATED,compresslevel=6) as new:
 for name in old.namelist():new.writestr(name,(OUT/'COMMAND-MANIFEST.json').read_bytes() if name=='COMMAND-MANIFEST.json' else old.read(name))
with zipfile.ZipFile(OLD/'SOURCE145.zip') as old,zipfile.ZipFile(OUT/'SOURCE145.zip') as new:
 assert old.namelist()==new.namelist() and new.testzip() is None and len(new.namelist())==145
 assert all(new.read(n)==old.read(n) for n in new.namelist() if n!='COMMAND-MANIFEST.json')
m=ref(OUT/'COMMAND-MANIFEST.json');z=ref(OUT/'SOURCE145.zip')
raw=(OLD/'dispatch_once.py').read_bytes();source=raw.decode();tree=ast.parse(source);replacements=[]
values={'SELF':'Path('+repr(SELF)+')','ARCHIVE':'Path('+repr(REMOTE)+')','EXPECTED_BOOT':repr(BOOT),
        'MANIFEST_BYTES':repr(m['bytes']),'MANIFEST_SHA':repr(m['sha256']),'ARCHIVE_BYTES':repr(z['bytes']),'ARCHIVE_SHA':repr(z['sha256'])}
lines=source.splitlines(keepends=True)
for node in tree.body:
 if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in values:
  key=node.targets[0].id;assert node.lineno==node.end_lineno
  before=lines[node.lineno-1];after=key+'='+values[key]+'\n';lines[node.lineno-1]=after;replacements.append({'before':before,'after':after})
assert len(replacements)==7
updated=''.join(lines).encode();save(OUT/'dispatch_once.py',updated)
restored=updated
for row in reversed(replacements):
 assert restored.count(row['after'].encode())==1;restored=restored.replace(row['after'].encode(),row['before'].encode(),1)
assert restored==raw
functions=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
assert functions(raw)==functions(updated);compile(ast.parse(updated),str(OUT/'dispatch_once.py'),'exec')
o=ref(OUT/'dispatch_once.py');proposal=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())
proposal.update(operator_reference=o,manifest_reference=m,archive_reference=z,
                predecessor_proposal_reference=ref(OLD/'SOURCE-PROPOSAL.json'),
                current_boot_id=BOOT,boot_rebind_only=True,all_function_ASTs_exact=True,
                source_payload_144_unchanged=True,changes=replacements,
                actual_predecessor_attempt='Root operator copy succeeded, archive copy failed before payload transfer, candidate absent in fresh current-boot probe; no guard or reservation ran.')
proposal['transport']={'operator_remote':SELF,'archive_remote':REMOTE,'candidate_root':manifest['candidate_root'],'files':[o,z]}
invocation=['/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',REMOTE,'--operator-bytes',str(o['bytes']),'--operator-sha256',o['sha256']]
proposal['root_invocation_from_ROOT']=invocation
wrapper='import os,runpy,sys;os.chdir('+repr('/workspaces/djai-engine')+');sys.argv='+repr(invocation[3:])+';runpy.run_path(sys.argv[0],run_name="__main__")'
proposal['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B','-c',wrapper]
save(OUT/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({'operator':o,'manifest':m,'archive':z,'proposal':ref(OUT/'SOURCE-PROPOSAL.json')},indent=2))
