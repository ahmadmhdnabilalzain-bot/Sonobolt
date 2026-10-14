"""Independent metadata and AST review only; no target imports or installer execution."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
from datetime import datetime, timezone

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE='.runtime/full-repair-six-cloud-sync-stage-release-successor'
PACKET=BASE+'/packet'
PREVIOUS='.runtime/full-repair-six-cloud-sync-preparation'
held={}

def require(test,message):
    if not test:raise ValueError(message)

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def snapshot(rel):
    path=ROOT/rel
    require(path.resolve(strict=True)==path and not path.is_symlink(),'Indirect reviewed path')
    parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
    require(all(stat.S_ISDIR(p.lstat().st_mode) and not p.is_symlink() and p.resolve(strict=True)==p for p in path.parents),'Indirect ancestor')
    first=fields(path.lstat())
    require(stat.S_ISREG(first[2]) and first[3]==1,'Original regular single-link source required')
    with path.open('rb') as stream:
        require(fields(os.fstat(stream.fileno()))==first,'Initial FD mismatch')
        data=stream.read()
        require(fields(os.fstat(stream.fileno()))==first,'FD changed during review')
    after=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
    require(first==fields(path.lstat()) and parents==after,'Path/ancestors changed during review')
    value=(data,first,parents)
    if rel in held:require(held[rel]==value,'Initially observed authority changed: '+rel)
    else:held[rel]=value
    return data

def identity(rel):
    data=snapshot(rel)
    return {'path':rel,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def check(row,base=''):
    actual=identity((base+'/' if base else '')+row['path'])
    require((actual['bytes'],actual['sha256'])==(row['bytes'],row['sha256']),'Pinned bytes mismatch: '+row['path'])
    return actual

def decode(rel):return json.loads(snapshot(rel))

def functions(data):
    return {x.name:ast.dump(x,include_attributes=False) for x in ast.parse(data).body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))}

association_rel=BASE+'/SOURCE-ASSOCIATION.json'
association=decode(association_rel)
check({'path':association_rel,'bytes':4654,'sha256':'deedeb0a7eec9592355e73e03218877d0dd8d296d5d58d57d5a64c64cc052f5a'})
check({'path':PACKET+'/install_once.py','bytes':15907,'sha256':'29a8b99e275d34739de608f2e07cb6488008b7350f4078fbdf7a452e25070947'})
require(association['status']=='held_source_only_uninvoked','Wrong association state')
for item in association['transfer_allowlist']:check(item,PACKET)
expected_packet=sorted(x['path'] for x in association['transfer_allowlist'])
require(expected_packet==sorted(p.relative_to(ROOT/PACKET).as_posix() for p in (ROOT/PACKET).rglob('*') if p.is_file()),'Transfer packet membership differs')
freeze=decode(PACKET+'/SOURCE-FREEZE.json')
require(freeze['metadata_root']==association['metadata_root'],'Metadata root mismatch')
require(freeze['files']==[r for r in association['transfer_allowlist'] if r['path']!='SOURCE-FREEZE.json'],'Freeze rows differ from exact transfer')
for key in ('delta','preserved_predecessor_association','preserved_unexecuted_predecessor'):check(association[key])
require(snapshot(BASE+'/ORIGINAL-INSTALLER.py.txt')==snapshot(PREVIOUS+'/packet/install_once.py'),'Predecessor installer not literal')
require(snapshot(BASE+'/ORIGINAL-SOURCE-ASSOCIATION.json')==snapshot(PREVIOUS+'/SOURCE-ASSOCIATION.json'),'Predecessor association not literal')
old_functions=functions(snapshot(BASE+'/ORIGINAL-INSTALLER.py.txt'))
new_functions=functions(snapshot(PACKET+'/install_once.py'))
basis_rel='.runtime/discovery-retention-tmp-installation-successor/packet/install_once.py'
basis_functions=functions(snapshot(basis_rel))
helpers={k:v for k,v in old_functions.items() if k!='main'}
require(len(helpers)==12 and helpers=={k:new_functions[k] for k in helpers}=={k:basis_functions[k] for k in helpers},'Inherited helper AST mismatch')
require([k for k in old_functions if old_functions[k]!=new_functions[k]]==['main'],'Unexpected changed function')
manifest=decode(PACKET+'/inputs/INSTALLATION-MANIFEST.json')
prior_manifest=decode(PREVIOUS+'/packet/inputs/INSTALLATION-MANIFEST.json')
require({k:v for k,v in manifest.items() if k not in ('attempt','metadata_root')}=={k:v for k,v in prior_manifest.items() if k not in ('attempt','metadata_root')},'Manifest semantics changed beyond new attempt/root')
check(manifest['source_scope_reference'])
source_scope=decode(manifest['source_scope_reference']['path'])
expected=decode(PACKET+'/inputs/EXPECTED-SOURCE.json')
require(snapshot(PACKET+'/inputs/EXPECTED-SOURCE.json')==snapshot(PREVIOUS+'/packet/inputs/EXPECTED-SOURCE.json'),'494 expected bytes changed')
require(expected['source_scope_reference']==manifest['source_scope_reference'],'Source scope references differ')
require(expected['source_rows']==source_scope['source_rows'],'Expected rows do not join prior full source scope')
require(expected['counts']=={'rows':494,'production':116,'permanent':126,'candidate_python':248},'Unexpected source counts')
rows=expected['source_rows'];mapping={r['path']:r for r in rows}
require(len(rows)==len(mapping)==494,'Expected exactly494 unique rows')
for row in rows:check(row)
for key,folder,count in (('production_members','src/djai',116),('permanent_python_members','tests',126)):
    members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
    require(members==expected[key]==source_scope[key] and len(members)==count,'Canonical membership mismatch')
scopes=expected['candidate_source_scopes']
candidates=sorted({p.relative_to(ROOT).as_posix() for directory in scopes for p in (ROOT/directory).rglob('*.py')})
require(len(scopes)==39 and len(candidates)==248 and candidates==expected['candidate_python_members']==source_scope['candidate_python_members'],'Candidate membership mismatch')
mismatch_rel='.runtime/full-repair-tmp-diagnostic-preparation/CLOUD-494-PREFLIGHT-MISMATCHES.json'
mismatches=decode(mismatch_rel)
require(mismatches['checked_rows']==494 and len(mismatches['mismatches'])==6,'Cloud mismatch report scope differs')
cloud_rows={r['expected']['path']:r for r in mismatches['mismatches']}
require(set(cloud_rows)=={e['target'] for e in manifest['entries']},'Cloud mismatches do not match sole six targets')
for i,entry in enumerate(manifest['entries']):
    observed=cloud_rows[entry['target']]
    require(observed['actual']==entry['before'] and observed['expected']==entry['after']==mapping[entry['target']],'Cloud original/after association mismatch')
    require(entry['kind']==('existing' if i<3 else 'absent'),'Wrong target class')
    require(snapshot(PACKET+'/'+entry['payload']['path'])==snapshot(PREVIOUS+'/packet/'+entry['payload']['path'])==snapshot(entry['target']),'Payload/current-source/predecessor bytes differ')
    require(entry['target'] not in set(expected['production_members']+expected['permanent_python_members']),'Canonical source/test target unexpectedly included')
allocated=lambda n:math.ceil(n/4096)*4096
stage_allocation=sum(allocated(e['after']['bytes']) for e in manifest['entries'])
old_allocation=sum(allocated(e['before']['bytes']) for e in manifest['entries'][:3])
released=sum(allocated(e['after']['bytes']) for e in manifest['entries'][3:])
require(stage_allocation==94208 and released==36864 and stage_allocation-old_allocation==49152,'Declared allocation arithmetic mismatch')
for rel in list(held):snapshot(rel)
report={
    'schema':'independent-six-sync-original-stage-release-source-review-v1',
    'status':'CLEAR_SOURCE_ONLY_NOT_INVOKED','findings':[],
    'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
    'source_association':identity(association_rel),'installer':identity(PACKET+'/install_once.py'),
    'manifest':identity(PACKET+'/inputs/INSTALLATION-MANIFEST.json'),
    'source_freeze':identity(PACKET+'/SOURCE-FREEZE.json'),
    'expected_full_source':identity(PACKET+'/inputs/EXPECTED-SOURCE.json'),
    'root_observed_cloud_mismatches':identity(mismatch_rel),
    'inherited_helper_basis':identity(basis_rel),
    'checks':{'exact_transfer_files':10,'inherited_original_helper_ASTs_exact':12,'only_changed_function':'main',
              'all_six_payloads_equal_prior_packet_and_current_local_targets':True,
              'all494_current_local_rows_exact':True,'production_members':116,'permanent_python_members':126,
              'selected_candidate_python_members':248,'selected_candidate_scopes':39,
              'all_six_before_after_rows_join_root_cloud_mismatch_metadata':True,
              'original_installer_and_association_preserved_literal':True,
              'manifest_only_attempt_and_metadata_root_changed':True},
    'source_reasoning':[
        'Three existing predecessor backups are retained before any of six same-parent stages; complete original and membership proofs repeat throughout.',
        'Existing files publish from their held original stage; absent files publish through exclusive owned_write with original absence/ancestor proof.',
        'All six published owners and all494 expected bytes plus116/126/248 memberships are proved before release eligibility.',
        'Only the three remaining original stages for originally absent target leaves are eligible; each immediately rechecks held target and stage before inherited ownership-checked removal.',
        'Each release requires stage absence and unchanged original ancestors; subsequent full proofs repeat all retained originals/backups/published owners and released-path absence.',
        'Success receipt is created after all three releases and records original stage identities plus confirmed absence. Receipt proof and source/membership/absence proofs repeat after footer.',
        'Failure before or during release emits no success receipt. Later failure retracts only the original owned receipt; backups, published successors, remaining stages and foreign leaves remain.',
        'Checks are serialized ownership/byte/ancestor observations, not kernel compare-and-swap or an atomic six-file transaction.'
    ],
    'disk':{'stage_allocation_at_4KiB':stage_allocation,'released_allocation_at_4KiB':released,
            'net_target_allocation_after_release_at_4KiB':stage_allocation-old_allocation,
            'actual_remote_capacity_checked':False,'limits':'Excludes filesystem/journal/quota/concurrent allocation effects.'},
    'scope_holds':{'cloud':False,'installer_invocation':False,'target_imports':False,'tests':False,
                   'canonical_or_payload_mutation':False,'Git_publication':False,'CI_acceptance':False,'merge_clearance':False},
    'remaining_root_gates':['Recheck actual cloud originals/absence and available capacity immediately before invocation.',
                            'Pack/transfer exact reviewed source then independently associate actual installer receipt and full source proof.',
                            'No diagnostic or CI success follows from this source review.']
}
destination=ROOT/'.runtime/full-repair-six-sync-independent/SOURCE-REVIEW.json'
with destination.open('x',encoding='utf-8',newline='\n') as stream:
    stream.write(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n')
print(json.dumps(identity(destination.relative_to(ROOT).as_posix())))
