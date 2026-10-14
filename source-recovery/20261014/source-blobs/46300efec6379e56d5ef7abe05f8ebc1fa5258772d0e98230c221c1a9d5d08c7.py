"""Stdlib diagnostic command/setup metadata review, no target execution."""
import ast
import hashlib
import json
import stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PREFIX='/workspaces/djai-engine/'
HERE=ROOT/'development/artbeat-timing-diagnostic-extent-candidate/implementation'
buffers={};stamps={}
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink() and p.resolve()==p
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    if p not in buffers:
        before=stamp(p);raw=p.read_bytes();assert len(raw)==before[4] and stamp(p)==before
        buffers[p]=raw;stamps[p]=before
    return buffers[p]
def ref(p):
    raw=read(p);return dict(path=p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def cloud(rel):return {**ref(ROOT/rel),'path':PREFIX+rel}
def decode(p):return json.loads(read(p))
association_path=ROOT/'.runtime/artbeat-timing-extent-diagnostic-dispatch-association.json'
a=decode(association_path)
qpath=ROOT/'.runtime/timing-extent-runtime429-independent-actual/QUALIFIED.json';q=decode(qpath)
assert a['runtime_qualification']==ref(qpath)
assert q['status']=='qualified_metadata_composition_original_captured_stream_scope'
runtimepath=ROOT/'.runtime/timing-extent-runtime429-actual/runtime.json';runtime=decode(runtimepath)
runtime_ref={**ref(runtimepath),'path':PREFIX+'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json'}
assert runtime_ref==a['runtime_reference']==q['runtime']
freeze=decode(HERE/'SOURCE-EXTENT-FREEZE.json');assert a['source411']==ref(HERE/'SOURCE-EXTENT-FREEZE.json')
for row in freeze['owned']+freeze['external']:assert ref(ROOT/row['path'])==row
template_raw=read(HERE/'SELECTION-TEMPLATE.json');template=json.loads(template_raw)
selection_path=ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-selection.json'
selection_raw=read(selection_path);selection=json.loads(selection_raw)
assert len(selection_raw)==11454 and hashlib.sha256(selection_raw).hexdigest()=='68d4cb41c3a1531ff5a1620c4b3b3d46c2a27c786f4b80c94e8c627de0a08082'
assert selection_raw==template_raw.replace(b'"status": "inactive_pending_actual_controls_and_fresh_runtime"',b'"status": "root_sealed_diagnostic_selection"')
template['status']='root_sealed_diagnostic_selection';assert template==selection
assert selection['phase']=='diagnostic' and selection['case_id'] is None
selection_ref=cloud('.runtime/cloud-reports/artbeat-timing-diagnostic-extent-selection.json')
assert selection_ref==a['selection_reference']
child=['.venv/bin/python','-B',PREFIX+'development/artbeat-timing-diagnostic-extent-candidate/implementation/run_diagnostic.py','--runtime',runtime_ref['path'],'--runtime-bytes',str(runtime_ref['bytes']),'--runtime-sha256',runtime_ref['sha256'],'--selection',selection_ref['path'],'--selection-bytes',str(selection_ref['bytes']),'--selection-sha256',selection_ref['sha256']]
guardrel='development/generated-intro-tempo-candidate/musical_qualification/guard_b03.py'
outer=['.venv/bin/python',PREFIX+guardrel,'--minimum-launch-mib','1536','--',*child]
assert a['child_argv']==child and a['outer_argv']==outer
assert a['environment']==dict(PYTHONPATH='src',PYTHONDONTWRITEBYTECODE='1')
assert '-I' not in outer and outer[1]==PREFIX+guardrel
assert a['actual_dispatch_performed'] is False and a['provider_activated'] is False
assert a['no_forwards_or_new_postprocessors'] is True and a['scores_or_time_coordinates_changed'] is False
admitted={r['path']:r for r in runtime['files']}
assert admitted[PREFIX+guardrel]==cloud(guardrel)
assert runtime['diagnostic_roles']==q['diagnostic_roles']
assert len(runtime['diagnostic_roles'])==13
for row in runtime['diagnostic_roles'].values():
    rel=row['path'].removeprefix(PREFIX);assert row==cloud(rel)==admitted[row['path']]
old=ROOT/'development/artbeat-timing-diagnostic-candidate/implementation'
for name in ('run_diagnostic.py','measure_diagnostic.py','assessment_core.py','bar_audit.py','authority.py'):
    assert read(HERE/name)==read(old/name)
run=read(HERE/'run_diagnostic.py').decode()
assert "runtime.get('schema') != 'artbeat-timing-diagnostic-runtime-admission-v1'" in run
assert "['.venv/bin/python', str(guard), '--minimum-launch-mib', '1536', '--', *expected_command]" in run
guard=read(ROOT/guardrel).decode()
assert "started_monotonic" in guard and "deadline_monotonic" in guard
for name in ('run_diagnostic.py','measure_diagnostic.py'):
    compile(ast.parse(read(HERE/name)),str(HERE/name),'exec')
compile(ast.parse(read(ROOT/'.runtime/seal_artbeat_extent_diagnostic_selection_once.py')),'selection_seal','exec')
for p,raw in buffers.items():assert stamp(p)==stamps[p] and p.read_bytes()==raw
record=dict(schema='timing-extent-fixed-eight-diagnostic-command-review-v1',status='CLEAR_static_dispatch_setup_actual_diagnostic_pending',
    association=ref(association_path),source411=ref(HERE/'SOURCE-EXTENT-FREEZE.json'),runtime=runtime_ref,
    runtime_qualification=ref(qpath),selection=selection_ref,status_only_selection_delta=True,
    child_argv=child,outer_argv=outer,environment=a['environment'],
    limits=dict(deadline_seconds=600,process_tree_mib=3072,available_floor_mib=256,minimum_launch_mib=1536),
    original_start_guard=cloud(guardrel),source_checked_rows=411,active_roles=runtime['diagnostic_roles'],
    unchanged_relocated_subjects=True,
    saved_outcomes='Exact same capacity/eight prediction/assessment references and original saved arrays, unchanged via status-only selection; no new forward/decoder/model/score/coordinate correction',
    original_budget='Original guard-owned start/deadline before child; absolute guard and child paths, outer no-B and inner-B agree typed parent argv; no-I with PYTHONPATH src for admitted imports',
    local_stamps_and_buffers_pre_post=True,
    pending='Root copy selection, fresh cloud source/input preflight, sole actual diagnostic; no merge/provider promotion',
    review_scope='Local stdlib JSON/hash/AST review only; no target imports, tests, audio/model/CSV/logit bodies, cloud or numerical execution.')
out=Path(__file__).with_name('REVIEW.json')
with out.open('xb') as stream:stream.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
