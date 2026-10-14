"""Deferred stdlib review; invoke only with root-supplied actual output pins."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
PREFIX='/workspaces/djai-engine/'
ledger={};buffers={}
def physical(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink() and p.resolve()==p
    parents=[]
    for a in p.parents:
        v=a.lstat();assert stat.S_ISDIR(v.st_mode) and not a.is_symlink() and a.resolve()==a
        parents.append((str(a),v.st_dev,v.st_ino,v.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))
def read(p):
    if p not in buffers:
        before=physical(p);assert before[0][4]<=16*1024**2
        raw=p.read_bytes();assert physical(p)==before and len(raw)==before[0][4]
        ledger[p]=before;buffers[p]=raw
    return buffers[p]
def decode(p):return json.loads(read(p),parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def ref(p,spelling=None):
    raw=read(p);return dict(path=spelling or p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def cloud(rel):return ref(ROOT/rel,PREFIX+rel)
def rows(values):
    result={}
    for row in values:
        assert set(row)=={'path','bytes','sha256'}
        assert PurePosixPath(row['path']).is_absolute() and '..' not in PurePosixPath(row['path']).parts and '\\' not in row['path']
        assert type(row['bytes']) is int and row['bytes']>=0 and re.fullmatch('[a-f0-9]{64}',row['sha256'])
        assert row['path'] not in result;result[row['path']]=row
    return result

parser=argparse.ArgumentParser()
parser.add_argument('--runtime',required=True)
parser.add_argument('--runtime-bytes',type=int,required=True)
parser.add_argument('--runtime-sha256',required=True)
parser.add_argument('--stdout',required=True)
parser.add_argument('--stderr',required=True)
parser.add_argument('--parent-exit',type=int,required=True)
parser.add_argument('--parent-transport-note',required=True)
parser.add_argument('--preflight',required=True)
parser.add_argument('--postflight',required=True)
args=parser.parse_args()
assert args.parent_exit==0
runtime_path=ROOT/args.runtime
runtime_ref=ref(runtime_path,PREFIX+'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json')
assert runtime_ref['bytes']==args.runtime_bytes and runtime_ref['sha256']==args.runtime_sha256
runtime=decode(runtime_path)
stdout_path=ROOT/args.stdout;stderr_path=ROOT/args.stderr
stdout=read(stdout_path);stderr=read(stderr_path)
assert len(stdout.splitlines())==1 and stderr==b''
footer=json.loads(stdout)
assert footer['metadata_only_artbeat_timing_extent_runtime_composition_complete'] is True
assert footer['runtime_reference']==runtime_ref
assert footer['files']==len(runtime['files'])
assert (footer['distribution_count'],footer['fingerprint_states'],footer['original_rows_preserved'],footer['actual_control_cases'],footer['diagnostic_role_count'])==(45,18,20609,8,13)
assert type(footer['elapsed_seconds']) in (int,float) and math.isfinite(footer['elapsed_seconds']) and 0<=footer['elapsed_seconds']<300
assert all(footer[k] is False for k in ('target_imports','numeric_evaluation','model_loaded'))
old_path=ROOT/'.runtime/artbeat-timing-runtime349-actual/runtime.json'
old_ref=ref(old_path,PREFIX+'.runtime/cloud-reports/artbeat-timing-diagnostic-runtime-admission.json')
assert old_ref['bytes']==7850636 and old_ref['sha256']=='557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831'
old=decode(old_path);oldrows=rows(old['files']);freshrows=rows(runtime['files'])
assert len(oldrows)==20609 and list(freshrows)==sorted(freshrows)
assert all(freshrows.get(k)==v for k,v in oldrows.items())
changed_roles=('diagnostic_roles','diagnostic_protocol_reference','actual_diagnostic_controls','diagnostic_composition_inputs_reference','diagnostic_composition_source_reference','diagnostic_composition_source_freeze_reference','diagnostic_source_freeze_reference','diagnostic_composition_scope')
assert set(runtime['previous_timing_epoch'])==set(changed_roles)
assert all(runtime['previous_timing_epoch'][key]==old[key] for key in changed_roles)
assert runtime['predecessor_timing_runtime_reference']==runtime['previous_diagnostic_runtime_reference']==old_ref
for key,value in old.items():
    if key not in ('schema','status','files',*changed_roles):assert runtime[key]==value
assert set(runtime)-set(old)=={'previous_timing_epoch','predecessor_timing_runtime_reference','previous_diagnostic_runtime_reference'}
assert runtime['schema']=='artbeat-timing-diagnostic-runtime-admission-v1'
assert runtime['status']=='metadata_composed_after_actual_eight_timing_controls_not_corpus_diagnosis'
assert all(runtime[k] is False for k in ('target_imports','numeric_evaluation','model_loaded','madmom_models_included'))
assert len(runtime['original_forty_versions'])==40 and len(runtime['distribution_closure'])==45 and len(runtime['fingerprint_metadata'])==18
assert runtime['previous_artbeat_runtime_reference']==dict(path=PREFIX+'.runtime/cloud-reports/artbeat-eight-runtime-admission1.json',bytes=7807134,sha256='086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
composer='development/artbeat-timing-extent-runtime-composition-candidate/'
family='development/artbeat-timing-diagnostic-extent-candidate/implementation/'
freeze=decode(ROOT/(composer+'SOURCE-FREEZE.json'))
assert runtime['diagnostic_composition_source_freeze_reference']==cloud(composer+'SOURCE-FREEZE.json')
assert runtime['diagnostic_composition_source_reference']==cloud(composer+'compose_runtime.py')
for row in freeze['files']+freeze['external_files']:
    assert ref(ROOT/row['path'])==row
    assert freshrows[PREFIX+row['path']]=={**row,'path':PREFIX+row['path']}
assert len(freeze['files'])+len(freeze['external_files'])==429
assert freshrows[PREFIX+composer+'SOURCE-FREEZE.json']==cloud(composer+'SOURCE-FREEZE.json')
audit=decode(ROOT/(family+'SOURCE-EXTENT-FREEZE.json'))
assert runtime['diagnostic_source_freeze_reference']==cloud(family+'SOURCE-EXTENT-FREEZE.json')
for row in audit['owned']+audit['external']:
    assert ref(ROOT/row['path'])==row
    assert freshrows[PREFIX+row['path']]=={**row,'path':PREFIX+row['path']}
role_files=dict(bootstrap='run_diagnostic.py',component='measure_diagnostic.py',core='diagnostic_core.py',assessment_core='assessment_core.py',bar_audit='bar_audit.py',authority='authority.py',helper='original-measure_b03.py.txt',original_phase='original-phase.py.txt',original_bootstrap='original-run_artbeat.py.txt',protocol_copy='PROTOCOL.json',admission_requirements='ADMISSION-REQUIREMENTS.json')
expected_roles={key:cloud(family+name) for key,name in role_files.items()}
expected_roles['method']=cloud('development/artbeat-timing-diagnostic-extent-candidate/DIAGNOSTIC-PROTOCOL.json')
expected_roles['method_proposal']=cloud('development/artbeat-timing-diagnostic-extent-candidate/SOURCE-PROPOSAL.json')
assert runtime['diagnostic_roles']==expected_roles
assert runtime['diagnostic_protocol_reference']==expected_roles['method']
selectionrel='.runtime/cloud-reports/artbeat-timing-extent-runtime-composition-selection.json'
selection=decode(ROOT/selectionrel)
assert runtime['diagnostic_composition_inputs_reference']==cloud(selectionrel)
assert selection['status']=='root_selected_actual_eight_extent_controls'
qrel='.runtime/timing-extent411-controls-actual/QUALIFIED.json';q=decode(ROOT/qrel)
actual=runtime['actual_diagnostic_controls']
assert actual['status']=='eight_actual_timing_software_controls_reproved' and actual['musical_or_provider_qualification'] is False
assert actual['qualification_reference']==cloud(qrel)==selection['qualification_reference']
assert actual['records']==selection['records']=={key[:-10]:value for key,value in q['original_cloud_records'].items()}
manifest=decode(ROOT/(family+'CONTROL-MANIFEST.json'))
assert actual['case_ids']==manifest['case_ids'] and q['exact_cases']==manifest['junit_identities']
assert q['outcomes']==dict(passed=8,failed=0,errors=0,skipped=0)
for row in [actual['qualification_reference'],*actual['records'].values()]:assert freshrows[row['path']]==row
sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert len(sources)==114 and len(tests)==125
assert runtime['source_members']==sources and runtime['test_members']==tests
for rel in sources+tests:assert freshrows[PREFIX+rel]==cloud(rel)
parent_note=read(ROOT/args.parent_transport_note).decode()
assert parent_note.strip()
cloud_checks={}
for label,relative in [('preflight',args.preflight),('postflight',args.postflight)]:
    raw=read(ROOT/relative);parsed=json.loads(raw)
    assert parsed['checked']==429 and parsed['errors']==[]
    cloud_checks[label]=dict(literal=ref(ROOT/relative),observation=parsed,parent_execution_attribution=True)
for p,raw in buffers.items():assert physical(p)==ledger[p] and p.read_bytes()==raw
record=dict(schema='timing-extent-runtime429-independent-actual-qualification-v1',status='qualified_metadata_composition_original_captured_stream_scope',
    runtime=runtime_ref,old_runtime=old_ref,original_rows_preserved=20609,composed_rows=len(freshrows),added_rows=len(freshrows)-20609,
    stdout=ref(stdout_path),stderr=ref(stderr_path),original_footer=footer,parent_exit=args.parent_exit,parent_transport_note=ref(ROOT/args.parent_transport_note),
    transport_scope='Actual original captured stdout/stderr and root-observed exit0, separate metadata300 grant; no reconstructed separate streams or Windows proof of Linux physical stamps',
    cloud_source_checks=cloud_checks,source_members=114,test_members=125,source_freeze=cloud(composer+'SOURCE-FREEZE.json'),
    diagnostic_source_freeze=cloud(family+'SOURCE-EXTENT-FREEZE.json'),diagnostic_roles=expected_roles,
    previous_timing_epoch=runtime['previous_timing_epoch'],actual_diagnostic_controls=actual,
    previous_artbeat_runtime_reference=runtime['previous_artbeat_runtime_reference'],original_forty_versions_preserved=True,
    distributions=45,fingerprint_states=18,all_other_old_config_and_physical_declarations_exact=True,
    historical_linux_physical_scope='Literal old runtime metadata preserved; full cloud file/physical proof attributed to original successful composer, not local restat',
    local_original_meaningful_stamps_buffers_pre_post=True,
    pending='Fixed-eight diagnostic execution/scored result still unearned; no music correction or automatic provider qualification',
    review_actions='Stdlib local JSON/hash/XML-free association and source/readback checks only; no project imports, tests, media/model/logit/CSV bodies, cloud, Git mutation or numerical execution',
    review_preparation_note='First review invocation expected inspector count430 including freeze, but literal inspector reports429 source rows. It stopped before receipt publication. Corrected review validates literal429 and separately binds primary source-freeze full identity in runtime; no target/source/evidence mutation.')
out=HERE/'QUALIFIED.json'
with out.open('xb') as stream:stream.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
