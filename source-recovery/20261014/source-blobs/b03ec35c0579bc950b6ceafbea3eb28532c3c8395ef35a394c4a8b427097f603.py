"""Inactive composer source/metadata review; no target execution."""
import ast
import hashlib
import json
import stat
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'development/artbeat-timing-extent-runtime-composition-candidate'
OLD=ROOT/'development/artbeat-timing-runtime-composition-candidate'
FAMILY=ROOT/'development/artbeat-timing-diagnostic-extent-candidate/implementation'
ledger={}
buffers={}
def stamp(p):
    s=p.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink() and p.resolve()==p
    parents=[]
    for a in p.parents:
        v=a.lstat()
        assert stat.S_ISDIR(v.st_mode) and not a.is_symlink() and a.resolve()==a
        parents.append((str(a),v.st_dev,v.st_ino,v.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))
def read(p):
    if p not in buffers:
        before=stamp(p); raw=p.read_bytes()
        assert stamp(p)==before and len(raw)==before[0][4]
        ledger[p]=before;buffers[p]=raw
    return buffers[p]
def ref(p):
    raw=read(p)
    return dict(path=p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
freeze=json.loads(read(HERE/'PREPARATION-FREEZE.json'))
rows=freeze['files']+freeze['external_files']
assert len(rows)==len({r['path'] for r in rows})==419
for row in rows:
    assert ref(ROOT/row['path'])=={k:row[k] for k in ('path','bytes','sha256')}
assert ref(HERE/'compose_runtime.py')==dict(path=(HERE/'compose_runtime.py').relative_to(ROOT).as_posix(),bytes=23362,sha256='aae56aaccdc920faf8e3d722eda84763f94e1cb0bae172ca64022ba1ea06a25b')
assert read(HERE/'originals/compose_timing_runtime349.py.txt')==read(OLD/'compose_runtime.py')
assert read(HERE/'originals/original-measure_b03.py.txt')==read(OLD/'originals/original-measure_b03.py.txt')
new=ast.parse(read(HERE/'compose_runtime.py'));old=ast.parse(read(OLD/'compose_runtime.py'))
functions=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
nf,of=functions(new),functions(old)
assert nf.keys()==of.keys()
changed=[n for n in nf if ast.dump(nf[n])!=ast.dump(of[n])]
assert changed==['verify_controls','main']
for p in (HERE/'compose_runtime.py',):
    compile(ast.parse(read(p)),str(p),'exec')
values={}
for n in new.body:
    if isinstance(n,ast.Assign):
        for target in n.targets:
            if isinstance(target,ast.Name) and target.id in ('QUALIFICATION','QUALIFICATION_PIN','QUALIFICATION_SCHEMA'):
                values[target.id]=ast.literal_eval(n.value)
assert values==dict(QUALIFICATION=None,QUALIFICATION_PIN=None,QUALIFICATION_SCHEMA=None)
main=nf['main']; guard_index=next(i for i,n in enumerate(main.body) if isinstance(n,ast.If) and 'QUALIFICATION is None' in ast.unparse(n.test))
assert guard_index<next(i for i,n in enumerate(main.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='START' for t in n.targets))
assert not (HERE/'SOURCE-FREEZE.json').exists()
template=json.loads(read(HERE/'SELECTION-TEMPLATE.json'))
assert template['records'] is None and template['qualification_reference'] is None
runtime_path=ROOT/'.runtime/artbeat-timing-runtime349-actual/runtime.json'
runtime=json.loads(read(runtime_path))
assert ref(runtime_path)['sha256']=='557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831'
assert len(runtime['files'])==len({r['path'] for r in runtime['files']})==20609
assert len(runtime['distribution_closure'])==45 and len(runtime['fingerprint_metadata'])==18
assert runtime['previous_artbeat_runtime_reference']==dict(path='/workspaces/djai-engine/.runtime/cloud-reports/artbeat-eight-runtime-admission1.json',bytes=7807134,sha256='086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
assert len(runtime['source_members'])==114 and len(runtime['test_members'])==125
assert runtime['source_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
assert runtime['test_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
changed_roles=next(ast.literal_eval(n.value) for n in ast.walk(main) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='changed_roles' for t in n.targets))
assert len(changed_roles)==8 and len(set(changed_roles))==8
assert all(k in runtime for k in changed_roles)
roles_node=next(n.value for n in ast.walk(main) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='roles' for t in n.targets))
role_names=[ast.literal_eval(k) for k in roles_node.keys]
assert set(role_names)==set(runtime['diagnostic_roles']) and len(role_names)==13
for expression in roles_node.values:
    if isinstance(expression,ast.BinOp) and isinstance(expression.right,ast.Constant):
        prefix=FAMILY.parent if ast.unparse(expression.left)=='FAMILY.parent' else FAMILY
        path=prefix/expression.right.value
        assert path.is_file()
source=read(HERE/'compose_runtime.py').decode()
assert 'if any(by_path.get(row[\'path\'])!=row for row in old[\'files\'])' in source
assert "previous_timing_epoch={key:deepcopy(old[key]) for key in changed_roles}" in source
assert "fresh['previous_artbeat_runtime_reference']!=ART_REF" in source
requirements=json.loads(read(FAMILY/'RUNTIME-REQUIREMENTS.json'))
assert requirements['previous_diagnostic_runtime_reference']==dict(path='/workspaces/djai-engine/.runtime/cloud-reports/artbeat-timing-diagnostic-runtime-admission.json',bytes=7850636,sha256='557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831')
control=json.loads(read(FAMILY/'CONTROL-MANIFEST.json'))
assert len(control['junit_identities'])==8
assert "guard.get('source_hashes_at_launch') != admitted_sources" in source
assert "guard.get('stdout_sha256') != refs['stdout']['sha256']" in source
assert "guard.get('stderr_sha256') != refs['stderr']['sha256']" in source
assert "q.get('original_cloud_records')!=translated" in source
assert "q.get('exact_child_argv')!=command" in source
assert "q.get('exact_cases')!=actual_ids" in source
assert "q.get('outcomes')!=dict(passed=8,failed=0,errors=0,skipped=0)" in source
for p,raw in buffers.items():
    assert stamp(p)==ledger[p] and p.read_bytes()==raw
record=dict(schema='timing-extent-composer419-independent-source-review-v1',
    status='CLEAR_inactive_source_design_final_qualification_pins_and_final_freeze_pending',
    preparation_freeze=ref(HERE/'PREPARATION-FREEZE.json'),composer=ref(HERE/'compose_runtime.py'),
    checked_rows=419,old_helper_and_composer_archives_exact=True,
    changed_functions=changed,unchanged_six_helper_function_asts=True,
    previous_runtime=ref(runtime_path),original_runtime_rows=20609,
    distributions=45,fingerprint_states=18,original_art_anchor=runtime['previous_artbeat_runtime_reference'],
    rebound_fields=list(changed_roles),previous_timing_epoch_preserves_all_eight=True,
    active_role_names=role_names,all_original_other_runtime_fields_and_rows_preserved_by_checks=True,
    control_association='Exact new411 reference, guard child argv/source114/streams/caps/resources, XML ordered8 identities/zeroother, independent schema/status/raw4/freeze/cases/argv/limits/outcomes; final actual qualification schema/pins still pending',
    inactive_constants=values,source_freeze_absent=True,selection_template_inactive=True,
    publication='Original FD owner and cloud-report ancestors; exclusive/readback/full original proof after membership observers; own-only retraction preserving primary error',
    runtime_physical_scope='Fresh cloud physical ledger is captured once and retained; historical Linux runtime declarations are preserved literally, not locally restatted',
    timing='Separate metadata300 allowance only; no numerical600 reset',
    no_execution=['target imports','helper execution','tests','model/media/CSV/logit bodies','cloud','Git mutations'],
    final_required='Bind independently qualified new actual8 and original cloud raw4 to final constants/selection/freeze; narrow final-pin/schema review before root invocation',
    original_local_meaningful_stamps_and_buffers_pre_post=True)
out=Path(__file__).with_name('REVIEW.json')
with out.open('xb') as stream:stream.write((json.dumps(record,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
