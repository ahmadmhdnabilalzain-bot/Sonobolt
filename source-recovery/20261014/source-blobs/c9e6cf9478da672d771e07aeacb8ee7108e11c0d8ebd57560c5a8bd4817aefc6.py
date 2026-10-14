"""Inactive metadata projection only. No target imports, installation or dispatch."""
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = '.runtime/discovery-retention-canonical-integration-preparation/PLAN.json'
EPOCH = '.runtime/discovery-retention-tmp-installation-successor/ROOT-FRESH-BEFORE-EPOCH.json'
AUTO = 'src/djai/automatic_analysis.py'
PARENT = 'development/technique-integration-candidate/test_parent_publication.py'
CI = 'development/pyin-production-ci-candidate/'
P28 = 'development/pyin-production-integration-candidate/'
OLD = (77008, 'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb')
NEW = (85159, '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
held = {}


def physical(path):
    v = path.lstat()
    assert stat.S_ISREG(v.st_mode) and v.st_nlink == 1 and not path.is_symlink()
    ancestors = []
    for parent in path.parents:
        q = parent.lstat()
        assert stat.S_ISDIR(q.st_mode) and not parent.is_symlink()
        ancestors.append((str(parent), q.st_dev, q.st_ino, q.st_mode))
    return (v.st_dev, v.st_ino, v.st_mode, v.st_nlink, v.st_size,
            v.st_mtime_ns, v.st_ctime_ns, tuple(ancestors))


def read(name):
    if name in held:
        return held[name][1]
    p = ROOT/name
    first = physical(p)
    assert first[4] <= 16*1024**2
    with p.open('rb') as f:
        v = os.fstat(f.fileno())
        assert (v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns) == first[:6]
        raw = f.read(first[4]+1)
        v = os.fstat(f.fileno())
        assert (v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns) == first[:6]
    assert physical(p) == first and len(raw) == first[4]
    held[name] = first, raw
    return raw


def ref(name, raw=None):
    if raw is None:
        raw = read(name)
    return dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n').encode()


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes() == raw


baseline = json.loads(read(BASE))
epoch_raw = read(EPOCH)
assert (len(epoch_raw),hashlib.sha256(epoch_raw).hexdigest()) == (48122,'beb9c251ce43f278fa14e5614b943bddd3288f2c469d9a33fc03d562fcf3bea6')
epoch = json.loads(epoch_raw)
members = lambda folder: sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
assert members('src/djai') == epoch['production_source_members'] and len(members('src/djai')) == 116
assert members('tests') == epoch['permanent_test_members'] and len(members('tests')) == 126
assert epoch['row_count'] == len(epoch['rows']) == 242
for row in epoch['rows']:
    assert ref(row['path']) == row
assert (len(read(AUTO)),hashlib.sha256(read(AUTO)).hexdigest()) == OLD
replacement = read('development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.py')
assert (len(replacement),hashlib.sha256(replacement).hexdigest()) == NEW
parent = ref(PARENT)
assert (parent['bytes'],parent['sha256']) == (5181,'02a148fd517043e1aead76230fb4a8adf54315022f5af98574f615f6821e0797')

direct = [r['path'] for r in baseline['current_association_refresh']['direct_current_hash_consumers']]
conditional = [r['path'] for r in baseline['current_association_refresh']['conditional_indirect_fanout']]
extra = [PARENT, 'development/ci-selector-stems25-current-candidate/conftest.py',
         P28+'tests/conftest.py',P28+'tests/test_pyin_implementation_closure.py',
         CI+'test_current_gate_controls.py',
         '.runtime/queue-current-pyin-canonical28-preparation/dispatch_once.py',
         '.runtime/queue-current-pyin-canonical28-preparation/CONTROL-MANIFEST.json',
         'development/automatic-discovery-proof-reuse-canonical-controls/test_discovery_proof_reuse.py',
         'development/automatic-discovery-proof-reuse-canonical-controls/SOURCE-FREEZE.json',
         'development/automatic-discovery-proof-reuse-canonical-controls/CONTROL-MANIFEST.json']
for n in sorted(set(direct+conditional+extra)):
    raw = read(n)
    save(OUT/'originals'/(n+'.txt'),raw)

projected = {AUTO: ref(AUTO,replacement), PARENT: parent}
rows = []


def migrate(value):
    """Only the caller-selected CURRENT field; never whole-document historical hashes."""
    if isinstance(value,dict):
        if set(('path','bytes','sha256')) <= set(value) and value['path'] in projected:
            return {**value,**projected[value['path']]}
        result = {}
        for key, item in value.items():
            if key in projected and isinstance(item,dict) and set(item) == {'bytes','sha256'}:
                result[key] = {k: projected[key][k] for k in ('bytes','sha256')}
            else:
                result[key] = migrate(item)
        return result
    if isinstance(value,list):
        return [migrate(x) for x in value]
    return value


def differences(a,b,trail=()):
    if isinstance(a,dict) and isinstance(b,dict) and set(a)==set(b):
        return sum((differences(a[k],b[k],trail+(k,)) for k in a),[])
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        return sum((differences(x,y,trail+(i,)) for i,(x,y) in enumerate(zip(a,b))),[])
    return [] if a==b else [dict(location=list(trail),before=a,after=b)]


def project(name, fields):
    old=json.loads(read(name)); new=deepcopy(old)
    for field in fields:
        target=new
        for key in field[:-1]: target=target[key]
        target[field[-1]]=migrate(target[field[-1]])
    delta=differences(old,new)
    assert delta
    raw=encode(new)
    save(OUT/'projected'/name,raw)
    projected[name]=ref(name,raw)
    rows.append(dict(target=name,before=ref(name),projected=projected[name],
                     preserved_before_path=str((OUT/'originals'/(name+'.txt')).relative_to(ROOT)).replace('\\','/'),
                     proposed_path=str((OUT/'projected'/name).relative_to(ROOT)).replace('\\','/'),
                     changed_values=delta,scope='Inactive row-only projection; final gate-code closure still pending'))
    return old,new


prefix='development/ci-connected-stems25-current-candidate/'
for n in ['publisher-reference-CURRENT-SOURCE-PINS.json','transition-diagnostic-CURRENT-SOURCE-PINS.json']:
    project(prefix+n,[('files',)])
old_setup,new_setup=project(P28+'CURRENT-SOURCE-ASSOCIATION.json',[('production_epochs','integrated','files')])
assert old_setup['four_queue_body_refs']==new_setup['four_queue_body_refs']
assert old_setup['production_epochs']['baseline']==new_setup['production_epochs']['baseline']
assert old_setup['permanent_test_epochs']==new_setup['permanent_test_epochs']
for n in direct[:6]: project(n,[('files',)])
project(CI+'CURRENT-SOURCE-ASSOCIATION.json',[('production_files',),('setup_current_source_association_reference',)])
project(CI+'CONTROL-SOURCE-ORIGIN.json',[('files',)])
old_pub,new_pub=project(CI+'PUBLICATION-MANIFEST.json',[(k,)for k in ['code_files','current_closure','packet_files','published_metadata']])
for k in ['historical_original_closure','historical_manifest_reference','literal_metadata','replay_targets','native_backend','scopes','actual_twenty_extension','test_files']:
    assert old_pub[k]==new_pub[k]
project(CI+'POLICY.json',[(k,)for k in ['adjacent_publication_manifest','current_ci_software_controls','current_fixture_source_admissions','pyin_production']])
assert len(rows)==13 and set(direct)<=set(projected)

future=deepcopy(epoch)
future['rows']=[projected[AUTO] if r['path']==AUTO else r for r in epoch['rows']]
future['schema']='discovery-retention-projected-canonical-epoch-v1'
future['status']='inactive_projection_not_installed_or_executed'
future['before_epoch_reference']=ref(EPOCH)
future['changed_rows']=[projected[AUTO]]
save(OUT/'PROJECTED-CANONICAL-EPOCH.json',encode(future))

data={
 'schema':'discovery-current-consumer-row-projection-v1',
 'status':'inactive_partial_source_proposal_not_installable_as_final_CI',
 'before_epoch_reference':ref(EPOCH),
 'canonical_before':ref(AUTO),'canonical_after':projected[AUTO],
 'allowed_metadata_targets':rows,
 'preserved_input_references':[ref(n)for n in sorted(set(direct+conditional+extra))],
 'existing_approved_parent_fixture':parent,
 'preexisting_stale_joins':[
  'CONTROL-SOURCE-ORIGIN files parent fixture5026/25138 -> approved5181/02a148',
  'PUBLICATION-MANIFEST code_files/current_closure same approved parent fixture',
  'POLICY current selector origin7e3239 -> current87f7b89 then discovery-projected selector origin',
  'Candidate verify.yml ADJACENT_MANIFEST_SHA21254 differs active workflow502b; preserve both before bodies; final source must use actual final successor manifest'],
 'unchanged_conditional_metadata':[ref(n)for n in conditional[:2]],
 'historical_proof_policy':'Historical source hashes, original Qs, private freezes, 341 closure, 22 literals, 35 replay recipes, scopes, native backend and four_queue_body_refs remain exact. This file names a new prospective epoch and retains every replaced CURRENT body separately.',
 'final_code_dependencies_pending':[
  CI+'qualify.py',CI+'test_current_gate_controls.py',CI+'prepare_current_ci.py',
  CI+'discover_and_qualify.py',CI+'verify.yml','.github/workflows/verify.yml'],
 'unmodified_qualification_workflow':ref('.github/workflows/qualify-integration.yml'),
 'scope':'Exact row-only projected pins are usable for the source-only proposal. They are not final publish/install pins once the separate discovery10 gate changes qualifier/helper/test/workflow source. Recompute dependent CONTROL origin, publication, POLICY and bootstrap after those reviewed bodies are held.',
 'counts':{'production':116,'permanent_tests':126,'metadata_projection':13,
           'row_only_current_closure':523,'row_only_code_files':326,
           'final_gate_closure':'Must be enumerated after the finite new gate bodies exist; no fabricated count.'},
 'concurrent_change_rule':'Every preserved before row and canonical242 member list must match again before any root installation. Refuse and prepare an additive reviewed successor if a concurrently approved source change occurs; never recapture a new target as the original.'
}
save(OUT/'PROJECTION.json',encode(data))
assert members('src/djai')==epoch['production_source_members'] and members('tests')==epoch['permanent_test_members']
for name,(stamp,raw) in held.items():
    assert physical(ROOT/name)==stamp
    with (ROOT/name).open('rb')as f: assert f.read()==raw
    assert physical(ROOT/name)==stamp
print(json.dumps({'projection':ref(str((OUT/'PROJECTION.json').relative_to(ROOT)).replace('\\','/')),
                  'metadata_targets':len(rows),'original_inputs_held':len(held),'actual_execution':False}))
