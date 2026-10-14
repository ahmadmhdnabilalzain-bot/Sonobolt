"""Finite source-only loader-root repair after an independently qualified failure."""
import ast,hashlib,json,pathlib,uuid,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OLD=pathlib.Path(__file__).resolve().parent
OWN=OLD/'loader-root-successor';PACKET=OWN/'packet';OWN.mkdir(exist_ok=False);PACKET.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def funcs(s):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
oldfreeze=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes());oldplan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes())
oldroot=oldplan['candidate_metadata_root'];oldattempt=oldplan['attempt'];attempt=uuid.uuid4().hex
newroot='/tmp/djai-natural-variable-clock-loader-'+attempt
newself='/tmp/dispatch_natural_variable_clock_loader_once_'+attempt+'.py'
newarchive='/tmp/natural-variable-clock-loader-source-'+attempt+'.zip'
files={r['candidate_path']:(OLD/'packet'/r['candidate_path']).read_bytes() for r in oldfreeze['owned_files']}
for row in oldfreeze['owned_files']:assert (len(files[row['candidate_path']]),sha(files[row['candidate_path']]))==(row['bytes'],row['sha256'])
for row in oldfreeze['external_files']:
 b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
solver=next(r for r in oldfreeze['external_files'] if r['path']=='development/coherent-pulse-feasibility-candidate/affine_pulse.py')
assert (solver['bytes'],solver['sha256'])==(6311,'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e')
before=files['clock/coherent_grid.py'];s=before.decode()
old="    root = next((p for p in Path(__file__).resolve().parents\r\n                 if (p / 'src/djai/__init__.py').is_file()), None)\r\n    if root is None:"
new="    from ..authority import ROOT\r\n    root = ROOT\r\n    if not (root / 'src/djai/__init__.py').is_file():"
if old not in s:
 old=old.replace('\r\n','\n');new=new.replace('\r\n','\n')
assert s.count(old)==1;s=s.replace(old,new);assert s.replace(new,old).encode()==before
assert all(value==funcs(s)[key] for key,value in funcs(before).items() if key!='_load_solver')
files['clock/coherent_grid.py']=s.encode()
assert files['authority.py'].decode().count(oldroot)==1
files['authority.py']=files['authority.py'].replace(oldroot.encode(),newroot.encode())
manifest=json.loads(json.dumps(oldplan).replace(oldroot,newroot).replace(oldattempt,attempt))
manifest['status']='source_only_loader_root_repair_fresh_actual_required'
files['CONTROL-MANIFEST.json']=enc(manifest)
origin=json.loads(files['SOURCE-ORIGIN.json']);newprefix=PACKET.relative_to(ROOT).as_posix()+'/'
newrows={}
for key,row in origin['files'].items():
 if 'candidate_path' in row:
  name=row['candidate_path'];b=files[name]
  row={**row,'path':newprefix+name,'bytes':len(b),'sha256':sha(b)};key=row['path']
 newrows[key]=row
origin['files']=newrows
origin['scope']='Same complete current116/126 and original private algorithms/oracles; fixed source-root loader admission, fresh fixed TMP epoch only.'
files['SOURCE-ORIGIN.json']=enc(origin)
for path,b in files.items():
 if path.endswith('.py'):ast.parse(b)
 put(PACKET/path,b)
owned=[{'path':newprefix+name,'candidate_path':name,'bytes':len(b),'sha256':sha(b)} for name,b in sorted(files.items())]
assert len(owned)==24
freeze={**oldfreeze,'owned_files':owned,'scope':'Original474 source closure; fixed explicit canonical-root solver loader and fresh private TMP metadata epoch. No waveform/oracle/backend alteration.',
 'previous_source_freeze_reference':ref(OLD/'packet/SOURCE-FREEZE.json')}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE25.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name,b in sorted(files.items()):z.writestr(name,b)
 z.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())
with zipfile.ZipFile(OWN/'SOURCE25.zip') as z:
 assert len(z.namelist())==25 and len(set(z.namelist()))==25 and z.testzip() is None
 for name in z.namelist():assert z.read(name)==(PACKET/name).read_bytes()
assert files['test_public_route.py']==(OLD/'packet/test_public_route.py').read_bytes()
codechanges=[name for name in files if name.endswith('.py') and files[name]!=(OLD/'packet'/name).read_bytes()]
assert sorted(codechanges)==['authority.py','clock/coherent_grid.py']
oldoperator=(OLD/'dispatch_once.py').read_text();operator=oldoperator;deltas=[]
def change(old,new,count=1):
 global operator
 assert operator.count(old)==count,(old,operator.count(old),count)
 operator=operator.replace(old,new);deltas.append({'old':old,'new':new,'count':count})
change(oldroot,newroot)
change('/tmp/dispatch_natural_variable_clock_once_'+oldattempt+'.py',newself)
change('/tmp/natural-variable-clock-source-'+oldattempt+'.zip',newarchive)
for label,oldpath,newpath in [('FREEZE',OLD/'packet/SOURCE-FREEZE.json',PACKET/'SOURCE-FREEZE.json'),('MANIFEST',OLD/'packet/CONTROL-MANIFEST.json',PACKET/'CONTROL-MANIFEST.json'),('ARCHIVE',OLD/'SOURCE25.zip',OWN/'SOURCE25.zip')]:
 a=ref(oldpath);b=ref(newpath)
 change(label+'_BYTES='+str(a['bytes']),label+'_BYTES='+str(b['bytes']))
 change(label+"_SHA='"+a['sha256']+"'",label+"_SHA='"+b['sha256']+"'")
# The old scratch UUID appears only in the literal guarded basetemp check.
change('variable-clock-'+oldattempt,'variable-clock-'+attempt)
anchor="    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):\n"
addition="""    # One exact controller stderr leaf, captured on this original connection.
    # This stays inside the original500 case-leaf and32MiB total bounds.
    controllers=[p for p in case_paths if p.name=='controller-result.json']
    assert len(controllers)<=1
    extra_case_logs=0
    for controller_path in controllers:
        state=json.loads(metadata['case/'+controller_path.relative_to(basetemp).as_posix()])
        job=controller_path.parent
        assert job.name.startswith('ui-job-') and len(job.name)==39 and job.parent.name=='outputs'
        assert job.parent.parent.parent==basetemp
        log=Path(state['stderr_path']);assert log==job/'cli-error.log'
        if os.path.lexists(log):
            assert len(case_paths)+extra_case_logs+1<=500
            retain_metadata(log,'case/'+log.relative_to(basetemp).as_posix());extra_case_logs+=1
        else:omissions.append({'path':str(log),'reason':'original_controller_did_not_publish_stderr'})
"""
change(anchor,addition+anchor)
assert {k:v for k,v in funcs(operator).items() if k!='main'}=={k:v for k,v in funcs(oldoperator).items() if k!='main'}
reverse=operator
for row in reversed(deltas):assert reverse.count(row['new'])==row['count'];reverse=reverse.replace(row['new'],row['old'])
assert reverse==oldoperator
put(OWN/'dispatch_once.py',operator.encode())
put(OWN/'DELTA.json',enc({'loader_old':old,'loader_new':new,'loader_reverse_exact':True,'all_other_coherent_grid_function_ASTs_exact':True,'operator_predecessor':ref(OLD/'dispatch_once.py'),'operator_deltas':deltas,'ten_operator_helpers_AST_exact':True,'preserved_old_packet':ref(OLD/'SOURCE25.zip')}))
op=ref(OWN/'dispatch_once.py')
out={'schema':'natural-variable-clock-loader-root-successor-v1','status':'source_only_peer_required','candidate_metadata_root':newroot,'attempt':attempt,
 'actual_failed_qualification':ref(ROOT/'.runtime/natural-variable-clock-actual-independent/FAILED-QUALIFIED.json'),
 'additional_current_stderr_reference':ref(ROOT/'.runtime/natural-variable-clock-worker-stderr-current-stable-fields/SSH.stdout.txt'),
 'stderr_provenance':'Fresh separately observed stable owner; not retroactive original-stream continuity.',
 'preserved_original_source_proposal':ref(OLD/'SOURCE-PROPOSAL.json'),'preserved_original_packet':ref(OLD/'SOURCE25.zip'),
 'source_packet_reference':ref(OWN/'SOURCE25.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'source_origin_reference':ref(PACKET/'SOURCE-ORIGIN.json'),'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),'operator_reference':op,'delta_reference':ref(OWN/'DELTA.json'),
 'source_rows':474,'owned_rows':24,'external_rows':450,'zip_members':25,
 'code_changes':{'clock/coherent_grid.py':'Only _load_solver root discovery becomes from ..authority import ROOT with canonical __init__ existence check; all solver6311/fb309 byte/FD/stamp/ancestor proofs and _SOLVE algorithms unchanged.','authority.py':'Only fresh fixed HERE constant.'},
 'unchanged_positive_test':ref(PACKET/'test_public_route.py'),'all_native_waveform_oracles_and_caps_unchanged':True,
 'limits':oldplan['limits'],'CPU_threads':2,'expected_cases':oldplan['expected_cases'],'maximum_final30_second_renders':1,
 'metadata_scope':'Original500 bounded JSON/text case leaves plus at most one exact controller-declared cli-error.log, jointly<=500. Same16MiBleaf/32MiBtotal/512overall cap; no media/model collection.',
 'transport':{'operator_remote':newself,'archive_remote':newarchive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_VARIABLE_CLOCK_METADATA_BEGIN/END bytes sha256'},
 'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',newself,'--no-jobs-asserted','--archive',newarchive,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']],
 'no_fitting_no_threshold_change':True,'canonical_activation':False,'natural_or_backend_waveform_acceptance_claimed':False,'numeric_cloud_target_imports_by_author':False}
put(OWN/'SOURCE-PROPOSAL.json',enc(out))
for row in owned:
 b=(PACKET/row['candidate_path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
for row in origin['files'].values():
 p=PACKET/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path'];b=p.read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
print(json.dumps({'proposal':ref(OWN/'SOURCE-PROPOSAL.json'),'packet':ref(OWN/'SOURCE25.zip'),'operator':op,'freeze':ref(PACKET/'SOURCE-FREEZE.json'),'manifest':ref(PACKET/'CONTROL-MANIFEST.json')}))
