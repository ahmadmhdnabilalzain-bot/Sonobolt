"""Bounded source-only successor. Read retained metadata; never invoke payloads."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
OLD=PREP/'sealed-family'
OUT=PREP/'fresh-prerequisites-family'
OLD_FAMILY='/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd'
FAMILY='/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae'
ATTEMPT='ed519618f8f648c79dba39b06dfc69d3'
WORK='/workspaces/djai-engine'
REC=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery'
QPATHS={
 'canonical_discovery_ten':(REC/'fresh-controls/actual-discovery10/QUALIFIED.json',10406,'175596414f1acb2bb18cfdbac29724aab952ff6f0c3a5709ac5b9ab836687b2f'),
 'canonical_pyin_twenty_eight':(REC/'fresh-controls/actual-pyin28/QUALIFIED.json',13924,'a889a466eeaf5a04be970be8de5646e5130403b4be4e8ed257ae1dbde73649d8'),
 'canonical_full_suite':(REC/'fresh-fullmirror/actual-review/QUALIFIED.json',54093,'c55a07dc5817f1ef1d815f689a1a03b784ebb640a4b29f1d6baaafcf8bbfbf5c'),
}
def encode(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p,b):return dict(path=p,bytes=len(b),sha256=sha(b))
def pin(b,r):assert (len(b),sha(b))==(r['bytes'],r['sha256']),r
def local(p):return ref(p.relative_to(ROOT).as_posix(),p.read_bytes())
def funcs(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
def relocate(v):
    if isinstance(v,str):return v.replace(OLD_FAMILY,FAMILY)
    if isinstance(v,list):return [relocate(x) for x in v]
    if isinstance(v,dict):return {relocate(k):relocate(x) for k,x in v.items()}
    return v
def assignment(body,name,value):
    body,n=re.subn(r'^'+name+r'\s*=.*$',name+' = '+repr(value),body,flags=re.MULTILINE)
    assert n==1,name
    return body
def predicate(keys,value):return dict(keys=keys,value=value)

oldassoc=json.loads((PREP/'SEALED-SOURCE-ASSOCIATION.json').read_bytes())
assert local(PREP/'SEALED-SOURCE-ASSOCIATION.json')['sha256']=='c8fea65f340b1489c7ede69cd9a47d644506bb85fb6a595c5a73496f3ff9286f'
for t in oldassoc['transfer_allowlist']:pin((ROOT/t['local']).read_bytes(),t['destination'])
oldfreeze=json.loads((OLD/'SOURCE-FREEZE.json').read_bytes())
oldadmission=json.loads((OLD/'CURRENT-ADMISSION.json').read_bytes())
codes=relocate(json.loads((OLD/'CODE-PINS.json').read_bytes()))
members=codes['production_source_members'];tests=codes['permanent_test_members']
assert len(members)==116 and len(tests)==126
canonical={p:codes['files'][p] for p in members}|{p:codes['permanent_test_files'][p] for p in tests}
for name,expected in canonical.items():pin((ROOT/name).read_bytes(),expected)
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==members
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests

Q={};QBODY={}
for role,(p,size,digest) in QPATHS.items():
    b=p.read_bytes();assert (len(b),sha(b))==(size,digest);Q[role]=json.loads(b);QBODY[role]=b
epochref=Q['canonical_discovery_ten']['local_transport_records']['CURRENT-EPOCH.json']
epochbody=(ROOT/epochref['path']).read_bytes();pin(epochbody,epochref)
epoch=json.loads(epochbody)
assert len(epoch['rows'])==242 and {r['path']:{k:r[k] for k in ['bytes','sha256']} for r in epoch['rows']}==canonical
assert epoch['production_source_members']==members and epoch['permanent_test_members']==tests

# All data is assembled in memory before any final family leaves are created.
bodies={}
def put(name,body):
    b=body if isinstance(body,bytes) else encode(body)
    assert name not in bodies
    bodies[name]=b
    return ref(FAMILY+'/'+name,b)
for name in ['driver_candidate.py','supervisor_candidate.py','publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json','SOURCE-PINS.json','HISTORICAL-QUEUED-BASELINE.json']:
    put(name,(OLD/name).read_bytes())
codesref=put('CODE-PINS.json',codes)
launcher=(OLD/'launcher_candidate.py').read_text(encoding='utf-8').replace(OLD_FAMILY,FAMILY)
launcher=assignment(launcher,'CODE_PINS_PIN',(codesref['bytes'],codesref['sha256']))
assert funcs(launcher)==funcs((OLD/'launcher_candidate.py').read_bytes())
launcherref=put('launcher_candidate.py',launcher.encode())
currentepochref=put('CURRENT-EPOCH.json',epochbody)
contracts={};tmprefs={};origins={};original_local_pairs=[]
history=oldadmission['actual_qualification_contract']['canonical_queue_ten_history']
contracts['canonical_queue_ten_history']=history
origins['canonical_queue_ten_history']=oldassoc['qualification_original_local_references']['canonical_queue_ten_history']

def bind_original(remote,localref):
    body=(ROOT/localref['path']).read_bytes();pin(body,localref);pin(body,remote)
    original_local_pairs.append(dict(original=remote,retained_local=localref))
    return body

for role,q in Q.items():
    old=oldadmission['actual_qualification_contract'][role]
    assert q['schema']==old['schema'] and q['status']==old['status']
    qref=put('qualifications/'+role+'.json',QBODY[role]);tmprefs[qref['path']]=qref
    origins[role]=local(QPATHS[role][0])
    requirements=[]
    for required in old['required_equalities']:
        value=q
        for key in required['keys']:value=value[key]
        if required['keys']!=['source_audit','execution_root']:assert value==required['value'],(role,required['keys'])
        requirements.append(predicate(required['keys'],value))
    raw=q['original_cloud_records']
    keys={old['guard_key']:'result.json',old['stdout_key']:'stdout.txt',old['stderr_key']:'stderr.txt',old['xml_key']:'tests.xml'}
    rawbody={key:bind_original(remote,q['local_transport_records'][keys[key]]) for key,remote in raw.items()}
    g=json.loads(rawbody[old['guard_key']])
    assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'] is True
    assert g['limits']==oldassoc['limits'] and g['command']==q['command']
    assert g['stdout_sha256']==sha(rawbody[old['stdout_key']]) and g['stderr_sha256']==sha(rawbody[old['stderr_key']])
    source_root=q['source_audit']['execution_root'] if role=='canonical_full_suite' else WORK
    assert g['source_hashes_at_launch']=={source_root+'/'+n:canonical[n]['sha256'] for n in members}
    scratch=[x.split('=',1)[1] for x in g['command'] if x.startswith('--basetemp=')]
    assert len(scratch)==1 and '--junitxml='+raw[old['xml_key']]['path'] in g['command']
    assert not any(x=='-k' or x.startswith('--deselect') for x in g['command'])
    supplements=[]
    for key,remote in q['original_additional_cloud_records'].items():
        json.loads(bind_original(remote,q['local_transport_records'][key]));supplements.append(remote)
    commandref=q.get('command_manifest_reference',q.get('command_declaration_reference'))
    localcommand=q['local_intake_reference'] if role=='canonical_full_suite' else local(REC/'fresh-controls/packet/COMMAND-MANIFEST.json')
    json.loads(bind_original(commandref,localcommand));supplements.append(commandref)
    mirrorrows=[]
    if role=='canonical_full_suite':
        assert q['source_audit']['execution_path_scope']=='byte_exact_mirror'
        assert q['source_audit']['production_rows']==[dict(path=p,**canonical[p]) for p in members]
        assert q['source_audit']['permanent_test_rows']==[dict(path=p,**canonical[p]) for p in tests]
        mirrorrows=[dict(path=source_root+'/'+p,**canonical[p]) for p in members+tests]
    else:
        assert q['fresh_execution_requires_historical_installer_receipt'] is False and q['new_installation_performed'] is False
        requirements.extend([predicate(['fresh_execution_requires_historical_installer_receipt'],False),predicate(['new_installation_performed'],False),predicate(['source_epoch_reference'],q['source_epoch_reference'])])
    c=dict(old)
    c.update(qualification_reference=qref,required_equalities=requirements,original_cloud_records=raw,command=g['command'],scratch=scratch[0],guard_source_root=source_root,supplementary_json_references=supplements)
    if mirrorrows:c['mirror_source_rows']=mirrorrows
    contracts[role]=c
    for r in [*raw.values(),*supplements,*mirrorrows]:
        assert r['path'].startswith('/tmp/')
        if r['path'] in tmprefs:assert tmprefs[r['path']]==r
        tmprefs[r['path']]=r

runtime=relocate(json.loads((OLD/'RUNTIME-QUALIFICATIONS.json').read_bytes()))
runtime['qualifications']={r:c['qualification_reference'] for r,c in contracts.items()}
runtimeref=put('RUNTIME-QUALIFICATIONS.json',runtime)
tmprefs[runtimeref['path']]=runtimeref;tmprefs[currentepochref['path']]=currentepochref
admission=relocate(oldadmission)
admission.update(current_after_epoch_reference=currentepochref,runtime_qualification_input_reference=runtimeref,actual_qualification_contract=contracts,exact_tmp_references=tmprefs)
admission['files']={name:{'bytes':len(bodies[name]),'sha256':sha(bodies[name])} for name in oldadmission['files']}
admission['qualification_scope']='Immutable queued318/source77008 history remains separate. Three new actual software executions bind current canonical116/126 and automatic85159. Full-suite execution remains explicitly the byte-exact TMP mirror. Original old TMP loss and unreserved natural preflight failure remain historical. No natural, CI, music or merge acceptance is earned by this source proposal.'
admissionref=put('CURRENT-ADMISSION.json',admission)
assert admissionref['bytes']<512*1024
child=(OLD/'child_candidate.py').read_text(encoding='utf-8').replace(OLD_FAMILY,FAMILY)
child=assignment(child,'LAUNCHER_PIN',(launcherref['bytes'],launcherref['sha256']))
child=assignment(child,'CURRENT_ADMISSION_PIN',(admissionref['bytes'],admissionref['sha256']))
assert funcs(child)==funcs((OLD/'child_candidate.py').read_bytes())
put('child_candidate.py',child.encode())
command=relocate(json.loads((OLD/'COMMAND-MANIFEST.json').read_bytes()))
command['attempt_id']=ATTEMPT
command['environment_assignments'].update(DJAI_QUEUE_PAIR_QUALIFICATIONS_BYTES=str(runtimeref['bytes']),DJAI_QUEUE_PAIR_QUALIFICATIONS_SHA256=runtimeref['sha256'])
put('COMMAND-MANIFEST.json',command)

# The old external relative rows are current ROOT authorities; replace only old
# absolute prerequisite endpoints with fresh original native metadata and mirror.
external={r['path']:r for r in oldfreeze['external_files'] if not r['path'].startswith('/')}
for name,r in external.items():pin((ROOT/name).read_bytes(),r)
for c in contracts.values():
    for r in [c['qualification_reference'],*c['original_cloud_records'].values(),*c['supplementary_json_references'],*c.get('mirror_source_rows',[])]:
        if r['path'].startswith(FAMILY+'/'):continue
        if r['path'] in external:assert external[r['path']]==r
        external[r['path']]=r
freeze=relocate(oldfreeze)
freeze.update(owned_files=[ref(FAMILY+'/'+n,b) for n,b in bodies.items()],external_files=list(external.values()),row_count=len(bodies)+len(external),current_epoch_reference=currentepochref,runtime_qualification_input_reference=runtimeref)
freezeref=put('SOURCE-FREEZE.json',freeze)
operator=(OLD/'dispatch_once.py').read_text(encoding='utf-8').replace(OLD_FAMILY,FAMILY)
for name,value in [('FREEZE_BYTES',freezeref['bytes']),('FREEZE_SHA',freezeref['sha256']),('ATTEMPT',ATTEMPT)]:operator=assignment(operator,name,value)
assert funcs(operator)==funcs((OLD/'dispatch_once.py').read_bytes())
operatorref=put('dispatch_once.py',operator.encode())

assert len(bodies)==20
for name,b in bodies.items():
    if name.endswith('.py'):
        ast.parse(b,filename=name);compile(b,name,'exec')
        assert funcs(b)==funcs((OLD/name).read_bytes()),name
for name in members+tests:pin((ROOT/name).read_bytes(),canonical[name])
for name,r in external.items():
    if not name.startswith('/'):pin((ROOT/name).read_bytes(),r)
# Old absent endpoints must not become active prerequisite rows again.
old_abs={r['path'] for r in oldfreeze['external_files'] if r['path'].startswith('/tmp/')}
assert not old_abs.intersection(external)
assert not any(OLD_FAMILY in r['path'] for r in freeze['owned_files']+freeze['external_files'])
OUT.mkdir(exist_ok=False)
for name,b in bodies.items():
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
archive=PREP/'NATURAL-FRESH-PREREQUISITES-PACKET.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for name in sorted(bodies):z.writestr(name,bodies[name])
with zipfile.ZipFile(archive) as z:
    assert sorted(z.namelist())==sorted(bodies)
    for n in z.namelist():assert z.read(n)==bodies[n]
association=relocate(oldassoc)
association.update(attempt_id=ATTEMPT,freeze_reference=freezeref,operator_reference=operatorref,admission_reference=admissionref,runtime_qualification_input_reference=runtimeref,local_packet_directory=OUT.relative_to(ROOT).as_posix(),archive_reference=local(archive),
    transfer_allowlist=[dict(local=(OUT/n).relative_to(ROOT).as_posix(),destination=ref(FAMILY+'/'+n,bodies[n])) for n in sorted(bodies)],qualification_original_local_references=origins,
    one_use_operator_argv=[WORK+'/.venv/bin/python','-I','-B',operatorref['path'],'--operator-bytes',str(operatorref['bytes']),'--operator-sha256',operatorref['sha256']],source_freeze_rows=freeze['row_count'],source_owned_rows=len(freeze['owned_files']),source_external_rows=len(external),transfer_files=len(bodies),transfer_bytes=sum(map(len,bodies.values())),
    local_external_rows_reproved=sum(not n.startswith('/') for n in external),local_external_rows_cloud_qualified_pending_local_install=[],launcher_changed_function_ASTs=[],child_changed_function_ASTs_vs_prior_TMP_output_draft=[],
    predecessor_association_reference=local(PREP/'SEALED-SOURCE-ASSOCIATION.json'),predecessor_unreserved_actual_failure_reference=local(ROOT/'.runtime/JAMALT-DISCOVERY-OPERATOR-stderr.txt'),prerequisite_loss_inventory_reference=local(ROOT/'.runtime/JAMALT-DISCOVERY-PREREQUISITE-INVENTORY.json'),
    all_payload_function_ASTs_equal_predecessor=True,unchanged_whole_payloads=[n for n in bodies if (OLD/n).read_bytes()==bodies[n]],original_records_local_reproof=original_local_pairs,
    fresh_original_prerequisites=True,old_missing_tmp_endpoints_recreated=False,historical_installation_fields_are_not_current_prerequisites=True)
destination=PREP/'FRESH-PREREQUISITES-SOURCE-ASSOCIATION.json'
with destination.open('xb') as f:f.write(encode(association))
print(json.dumps(local(destination)))
print(json.dumps(dict(operator=operatorref,freeze=freezeref,admission=admissionref,archive=local(archive),files=len(bodies),rows=freeze['row_count'])))
