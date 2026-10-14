"""Source-only fixed-reference successor; no collector/payload invocation."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=ROOT/'.runtime/jamalt-discovery-actual-review-preparation'
OUT=BASE/'fresh594'
NATURAL=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
FAMILY=NATURAL/'fresh-prerequisites-family'
SELF='/tmp/collect_jamalt_discovery_fresh594_metadata.py'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(path,b):return dict(path=path,bytes=len(b),sha256=sha(b))
def local(path):return ref(path.relative_to(ROOT).as_posix(),path.read_bytes())
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def functions(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}

old=(BASE/'collect_metadata.py').read_bytes()
assert (len(old),sha(old))==(25758,'3a20ab50cfe4c405452ce150bd0ac15c6fddcfc3d7293c1c287b524031475e23')
apath=NATURAL/'FRESH-PREREQUISITES-SOURCE-ASSOCIATION.json';abody=apath.read_bytes()
assert (len(abody),sha(abody))==(26536,'cca07802a000f4d1073baa97c947e58923f3caf4935b922c4610b10768ef8ca4')
a=json.loads(abody)
freeze=json.loads((FAMILY/'SOURCE-FREEZE.json').read_bytes())
assert freeze['row_count']==594 and len(freeze['owned_files'])==18 and len(freeze['external_files'])==576
records={r['destination']['path']:r['destination'] for r in a['transfer_allowlist']}
for name in ['SOURCE-FREEZE.json','COMMAND-MANIFEST.json','RUNTIME-QUALIFICATIONS.json']:
    b=(FAMILY/name).read_bytes();assert ref(a['family_root']+'/'+name,b)==records[a['family_root']+'/'+name]
oldplan=json.loads((BASE/'INTAKE-PLAN.json').read_bytes())
text=old.decode();changes=[]
def replace(before,after,count=1):
    global text
    assert text.count(before)==count,(before,text.count(before),count)
    text=text.replace(before,after);changes.append(dict(before=before,after=after,count=count))
replace('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd',a['family_root'])
replace('/tmp/collect_jamalt_discovery_metadata.py',SELF)
for variable,name in [('FREEZE','SOURCE-FREEZE.json'),('ADMISSION','COMMAND-MANIFEST.json'),('RUNTIME_INPUT','RUNTIME-QUALIFICATIONS.json')]:
    before=next(line for line in text.splitlines() if line.startswith(variable+' = '))
    r=records[a['family_root']+'/'+name]
    replace(before,variable+" = (FAMILY/"+repr(name)+','+str(r['bytes'])+','+repr(r['sha256'])+')')
replace('len(source_rows)!=590','len(source_rows)!=594')
replace("len(freeze['external_files'])!=572","len(freeze['external_files'])!=576")
replace('bd28f87b36584fa0ba1bf1b31dfc9965',a['attempt_id'])
replace('Collection-time full590 source rows','Collection-time full594 source rows')
replace("'collection_source_rows_checked':590","'collection_source_rows_checked':594")
candidate=text.encode()
reversed_text=text
for change in reversed(changes):
    assert reversed_text.count(change['after'])==change['count']
    reversed_text=reversed_text.replace(change['after'],change['before'])
assert reversed_text.encode()==old
oldfunctions=functions(old);newfunctions=functions(candidate)
assert set(oldfunctions)==set(newfunctions)
assert [name for name in oldfunctions if oldfunctions[name]!=newfunctions[name]]==['main']
helpers=[name for name in oldfunctions if name!='main'];assert len(helpers)==7
compile(candidate,SELF,'exec')
assert all(value in text for value in ['signal.alarm(300)','LEAF = 16*1024**2','TOTAL = 64*1024**2','len(payload)>=399'])
current=json.loads((FAMILY/'CURRENT-ADMISSION.json').read_bytes())
role_refs={name:c['qualification_reference'] for name,c in current['actual_qualification_contract'].items()}
assert len(role_refs)==4
for name,c in current['actual_qualification_contract'].items():
    p=ROOT/a['qualification_original_local_references'][name]['path'];qbody=p.read_bytes()
    assert (len(qbody),sha(qbody))==(c['qualification_reference']['bytes'],c['qualification_reference']['sha256'])
    q=json.loads(qbody);assert q['original_cloud_records']==c['original_cloud_records']
OUT.mkdir(exist_ok=False)
dest=OUT/'collect_metadata.py'
with dest.open('xb') as f:f.write(candidate)
remote=ref(SELF,candidate)
command=['/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--self-sha256',remote['sha256'],'--guard-directory','<exact terminal guard path supplied by root>','--guard-bytes','<original terminal result byte count>','--guard-sha256','<original terminal result SHA256>']
proposal=dict(schema='jamalt-discovery-fresh594-metadata-collector-source-successor-v1',status='source_only_actual_guard_not_supplied',
    predecessor_collector_reference=local(BASE/'collect_metadata.py'),predecessor_intake_plan_reference=local(BASE/'INTAKE-PLAN.json'),natural_source_association_reference=local(apath),
    collector_reference=local(dest),collector_transfer=dict(local=dest.relative_to(ROOT).as_posix(),destination=remote),
    exact_source_literal_changes=changes,whole_source_reverse_equals_predecessor=True,seven_safety_helper_ASTs_unchanged=helpers,
    main_control_flow_unchanged_except_exact_family_counts_and_attempt_literals=True,
    fresh_freeze_reference=records[a['family_root']+'/SOURCE-FREEZE.json'],fresh_command_reference=records[a['family_root']+'/COMMAND-MANIFEST.json'],fresh_runtime_input_reference=records[a['family_root']+'/RUNTIME-QUALIFICATIONS.json'],
    canonical_workspace_root='/workspaces/djai-engine',fixed_family_root=a['family_root'],family_source_rows=594,owned_rows=18,external_rows=576,actual_qualification_references=role_refs,
    qualification_scope='Three fresh actual software qualifications retain original native paths; queue-ten remains immutable historical evidence. Full-suite execution is explicitly the byte-exact TMP mirror.',
    guard_parent='/tmp/djai-jamalt-discovery-verification',actual_guard_reference=None,command_template=command,working_directory='/workspaces/djai-engine',
    metadata_output_path_template='/tmp/djai-jamalt-discovery-<actual guard UUID>-metadata.zip',
    bounds=oldplan['bounds'],scope='Collection-time metadata/owner proof only. Bounded worker JSON and original graph metadata; media, models, annotations, publisher-reference bodies and numerical work remain excluded. No producer fields or historical evidence are reconstructed.',
    source_preserved=True,cloud_access=False,collector_executed=False,project_imports=False,tests_executed=False,numerical_execution=False,natural_completion=False,merge_clearance=False)
p=OUT/'SOURCE-PROPOSAL.json'
with p.open('xb') as f:f.write(encoded(proposal))
print(json.dumps(local(p)));print(json.dumps(remote))
