"""Prepare only source/metadata; never import candidate code or execute controls."""
import ast
import hashlib
import json
from pathlib import Path
import uuid
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OWN = Path(__file__).resolve().parent
OLD = OWN.parent / 'model-association-successor'
PACKET = OWN / 'packet'
PACKET.mkdir(exist_ok=False)

def sha(body): return hashlib.sha256(body).hexdigest()
def enc(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
def ref(path):
    body=path.read_bytes()
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':sha(body)}
def put(path, body):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream: stream.write(body)
def helpers(body):
    return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(body).body
            if isinstance(node,ast.FunctionDef) and node.name!='main'}

oldfreeze=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes())
oldplan=json.loads((OLD/'packet/CONTROL-MANIFEST.json').read_bytes())
files={row['candidate_path']:(OLD/'packet'/row['candidate_path']).read_bytes() for row in oldfreeze['owned_files']}
for row in oldfreeze['owned_files']:
    body=files[row['candidate_path']]
    assert (len(body),sha(body))==(row['bytes'],row['sha256'])
for row in oldfreeze['external_files']:
    body=(ROOT/row['path']).read_bytes()
    assert (len(body),sha(body))==(row['bytes'],row['sha256'])

attempt=uuid.uuid4().hex
oldroot=oldplan['candidate_metadata_root'];oldattempt=oldplan['attempt']
newroot='/tmp/djai-variable-transport-schema-'+attempt
newself='/tmp/dispatch_variable_transport_schema_once_'+attempt+'.py'
newarchive='/tmp/variable-transport-schema-source-'+attempt+'.zip'
helper='''def prove_automatic_dependency(row):
    """Bridge only the canonical native pitch record to private retention.

    The caller first verifies the complete canonical closure, including the
    installed two-file pitch membership. Its original seven fields and separate
    root-to-leaf ancestry remain untouched; only a new private proof is formed.
    """
    if type(row) is not dict:
        raise ValueError('Automatic transport dependency must be an exact object.')
    if row.get('role') != 'pitch_implementation':
        return prove(row)
    if (set(row) != {'path', 'bytes', 'sha256', 'role', 'physical', 'parents'}
            or type(row['path']) is not str or type(row['bytes']) is not int
            or not 0 < row['bytes'] <= 1024*1024
            or type(row['sha256']) is not str or len(row['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in row['sha256'])
            or type(row['physical']) is not list or len(row['physical']) != 7
            or any(type(value) is not int for value in row['physical'])
            or row['physical'][4] != row['bytes']
            or type(row['parents']) is not list):
        raise ValueError('Malformed original native pitch transport authority.')
    path = Path(row['path'])
    if not path.is_absolute() or str(path) != row['path']:
        raise ValueError('Native pitch transport path is not canonical absolute syntax.')
    for parent in row['parents']:
        if (type(parent) is not list or len(parent) != 4 or type(parent[0]) is not str
                or any(type(value) is not int for value in parent[1:])):
            raise ValueError('Malformed original native pitch ancestry.')
    if [parent[0] for parent in row['parents']] != [str(p) for p in reversed(path.parents)]:
        raise ValueError('Original native pitch ancestry order or membership differs.')
    private = {'path': row['path'], 'bytes': row['bytes'], 'sha256': row['sha256'],
               'physical': tuple(row['physical']) +
                           (tuple(tuple(parent) for parent in reversed(row['parents'])),)}
    return prove(private)


'''
authority=files['authority.py'].decode()
assert authority.count('def verify(rows):')==1
authority=authority.replace('def verify(rows):',helper+'def verify(rows):')
assert authority.count(oldroot)==1
authority=authority.replace(oldroot,newroot)
assert authority.count('len(owned) != 23 or len(set(owned)) != 23')==1
authority=authority.replace('len(owned) != 23 or len(set(owned)) != 23','len(owned) != 24 or len(set(owned)) != 24')
files['authority.py']=authority.encode()
controller=files['controller.py'].decode()
assert controller.count('self._retain(a.prove(dependency))')==1
files['controller.py']=controller.replace('self._retain(a.prove(dependency))','self._retain(a.prove_automatic_dependency(dependency))').encode()
files['test_automatic_transport.py']=(OWN/'test_automatic_transport.py').read_bytes()
testnames=[node.name for node in ast.parse(files['test_automatic_transport.py']).body
           if isinstance(node,ast.FunctionDef) and node.name.startswith('test_')]
assert len(testnames)==7
plan=json.loads(json.dumps(oldplan).replace(oldroot,newroot).replace(oldattempt,attempt))
plan['schema']='variable-native-transport-seven-command-v1'
plan['status']='source_only_seven_controls_no_models_no_render'
plan['expected_case_count']=7
plan['expected_cases']=[{'classname':'test_automatic_transport','name':name} for name in testnames]
plan['oracle_scope']='Native installed pitch closure and original physical authority adapter only; no audio or controller completion credit.'
plan['maximum_model_calls']=plan['maximum_renders']=0
child=plan['child_command']
index=next(i for i,arg in enumerate(child) if '/test_public_route.py::' in arg)
child[index:index+1]=[newroot+'/test_automatic_transport.py::'+name for name in testnames]
plan['command']=plan['command'][:6]+child
files['CONTROL-MANIFEST.json']=enc(plan)
origin=json.loads(files['SOURCE-ORIGIN.json'])
prefix=PACKET.relative_to(ROOT).as_posix()+'/'
origin['private_python_members']=sorted(set(origin['private_python_members']+['test_automatic_transport.py']))
origin['private_owned_members']=sorted(set(origin['private_owned_members']+['test_automatic_transport.py']))
mapped={}
for key,row in origin['files'].items():
    if 'candidate_path' in row:
        name=row['candidate_path'];body=files[name]
        row={**row,'path':prefix+name,'bytes':len(body),'sha256':sha(body)};key=row['path']
    mapped[key]=row
body=files['test_automatic_transport.py']
mapped[prefix+'test_automatic_transport.py']={'path':prefix+'test_automatic_transport.py','candidate_path':'test_automatic_transport.py','bytes':len(body),'sha256':sha(body)}
origin['files']=mapped
origin['scope']='Native seven-field root-first pitch authority converted only for unchanged private eight-field leaf-first prover; canonical complete closure verification retained.'
files['SOURCE-ORIGIN.json']=enc(origin)
for name,body in files.items():
    if name.endswith('.py'): ast.parse(body)
    put(PACKET/name,body)
owned=[{'path':prefix+name,'candidate_path':name,'bytes':len(body),'sha256':sha(body)} for name,body in sorted(files.items())]
assert len(owned)==25
freeze={**oldfreeze,'owned_files':owned,'row_count':475,'scope':origin['scope'],
        'previous_source_freeze_reference':ref(OLD/'packet/SOURCE-FREEZE.json')}
put(PACKET/'SOURCE-FREEZE.json',enc(freeze))
with zipfile.ZipFile(OWN/'SOURCE26.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for name,body in sorted(files.items()): archive.writestr(name,body)
    archive.writestr('SOURCE-FREEZE.json',(PACKET/'SOURCE-FREEZE.json').read_bytes())

oldop=(OLD/'dispatch_once.py').read_text();op=oldop;deltas=[]
def change(before,after,count=None):
    global op
    found=op.count(before);assert found and (count is None or found==count),(before,found)
    op=op.replace(before,after);deltas.append({'old':before,'new':after,'count':found})
change(oldroot,newroot,4)
change('/tmp/dispatch_natural_variable_clock_association_once_'+oldattempt+'.py',newself,1)
change('/tmp/natural-variable-clock-association-source-'+oldattempt+'.zip',newarchive,1)
change('variable-clock-'+oldattempt,'variable-clock-'+attempt,2)
for label,oldrel,newrel in [('FREEZE','packet/SOURCE-FREEZE.json','packet/SOURCE-FREEZE.json'),('MANIFEST','packet/CONTROL-MANIFEST.json','packet/CONTROL-MANIFEST.json'),('ARCHIVE','SOURCE25.zip','SOURCE26.zip')]:
    before=ref(OLD/oldrel);after=ref(OWN/newrel)
    change(label+'_BYTES='+str(before['bytes']),label+'_BYTES='+str(after['bytes']),1)
    change(label+"_SHA='"+before['sha256']+"'",label+"_SHA='"+after['sha256']+"'",1)
change("freeze['row_count']==474 and len(freeze['owned_files'])==24", "freeze['row_count']==475 and len(freeze['owned_files'])==25",1)
change('len(rows)==25 and len({row[\'path\'] for row in rows})==25','len(rows)==26 and len({row[\'path\'] for row in rows})==26',1)
names=sorted(files)+['SOURCE-FREEZE.json']
tree=ast.parse(op)
assignment=next(n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected_zip_names' for t in n.targets))
change(ast.get_source_segment(op,assignment),'expected_zip_names='+repr(names),1)
change('len(expected_zip_names)==25','len(expected_zip_names)==26',1)
change('len(z.infolist())==25','len(z.infolist())==26',1)
change("plan['schema']=='current-variable-clock-original-case-command-v1' and plan['expected_case_count']==1", "plan['schema']=='variable-native-transport-seven-command-v1' and plan['expected_case_count']==7",1)
change("assert plan['expected_cases']=="+repr(oldplan['expected_cases']),"assert plan['expected_cases']=="+repr(plan['expected_cases']),1)
oldchild=json.loads(json.dumps(oldplan['child_command']).replace(oldroot,newroot).replace(oldattempt,attempt))
change('assert child=='+repr(oldchild),'assert child=='+repr(child),1)
change("'rows':474","'rows':475",2)
assert helpers(op)==helpers(oldop)
reverse=op
for delta in reversed(deltas):
    assert reverse.count(delta['new'])==delta['count'],delta
    reverse=reverse.replace(delta['new'],delta['old'])
assert reverse==oldop
ast.parse(op);put(OWN/'dispatch_once.py',op.encode())
with zipfile.ZipFile(OWN/'SOURCE26.zip') as archive:
    assert archive.namelist()==names and len(names)==len(set(names))==26 and archive.testzip() is None
    for name in names: assert archive.read(name)==(PACKET/name).read_bytes()
for row in freeze['owned_files']+freeze['external_files']:
    path=PACKET/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path']
    body=path.read_bytes();assert (len(body),sha(body))==(row['bytes'],row['sha256'])
assert files['test_public_route.py']==(OLD/'packet/test_public_route.py').read_bytes()
for name,body in files.items():
    if name.endswith('.py') and name not in ('authority.py','controller.py','test_automatic_transport.py'):
        assert body==(OLD/'packet'/name).read_bytes(),name
put(OWN/'SOURCE-DELTA.json',enc({'predecessor':ref(OLD/'SOURCE25.zip'),'operator_deltas':deltas,
    'ten_operator_helpers_exact':True,'only_behavior_change':'authority adds narrow pitch schema conversion; controller invokes it after unchanged full canonical closure verification and path scope gate.',
    'setup_changes':'Fresh fixed TMP root; private owned23 to24 includes seven-case test; source total474 to475; same original waveform test retained but not selected.',
    'adapter_addition':helper,'controller_hunk':{'old':'self._retain(a.prove(dependency))','new':'self._retain(a.prove_automatic_dependency(dependency))'},
    'no_original_native_record_mutation':True}))
opref=ref(OWN/'dispatch_once.py')
proposal={'schema':'native-pitch-private-transport-schema-successor-v1','status':'source_only_requires_peer_and_root_seven_case_execution',
    'attempt':attempt,'candidate_metadata_root':newroot,'source_rows':475,'owned':25,'external':450,'zip_members':26,
    'source_packet_reference':ref(OWN/'SOURCE26.zip'),'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),
    'command_manifest_reference':ref(PACKET/'CONTROL-MANIFEST.json'),'operator_reference':opref,'delta_reference':ref(OWN/'SOURCE-DELTA.json'),
    'preserved_failed_actual':'.runtime/natural-variable-clock-association-stream-actual-06d4c78d717e4ff29f00aebe2418ba79/',
    'failure_basis':'Real original positive assertion274 failed: worker completed, controller a.prove received native7 plus separate root-first parents; original private physical record requires8 with embedded leaf-first parents.',
    'selected_cases':plan['expected_cases'],'limits':plan['limits'],'CPU_threads':2,'maximum_model_calls':0,'maximum_renders':0,
    'unchanged_original_waveform_test':ref(PACKET/'test_public_route.py'),'historical_model_qualification_unchanged':oldplan['model_admission'],
    'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',newself,'--no-jobs-asserted','--archive',newarchive,'--operator-bytes',str(opref['bytes']),'--operator-sha256',opref['sha256']],
    'transport':{'operator_remote':newself,'archive_remote':newarchive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_VARIABLE_CLOCK_METADATA_BEGIN/END bytes sha256'},
    'scope':'Only native pitch authority transport regressions. Existing waveform case and failed actual stay unchanged. No model, render, controller completion, natural or production acceptance credit.',
    'static_preflight':'All475 exact body pins, original ten helper ASTs/full operator reversal,26 literal ZIP names/CRC/bodies; stdlib only; no target imports or test execution.'}
put(OWN/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({name:ref(OWN/name) for name in ('SOURCE-PROPOSAL.json','SOURCE26.zip','dispatch_once.py')}))
