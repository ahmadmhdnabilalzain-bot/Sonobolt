"""Final pin/receipt association review, stdlib only."""
import ast
import hashlib
import json
import stat
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'development/artbeat-timing-extent-runtime-composition-candidate'
ledger={};buffers={}
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink() and p.resolve()==p
    parents=[]
    for a in p.parents:
        v=a.lstat();assert stat.S_ISDIR(v.st_mode) and not a.is_symlink() and a.resolve()==a
        parents.append((str(a),v.st_dev,v.st_ino,v.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))
def read(p):
    if p not in buffers:
        before=stamp(p);raw=p.read_bytes();assert stamp(p)==before and len(raw)==before[0][4]
        buffers[p]=raw;ledger[p]=before
    return buffers[p]
def ref(p):
    raw=read(p);return dict(path=p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def verify(r):assert ref(ROOT/r['path'])=={k:r[k] for k in ('path','bytes','sha256')}
freeze_path=HERE/'SOURCE-FREEZE.json';freeze=json.loads(read(freeze_path))
assert ref(freeze_path)['bytes']==82686 and ref(freeze_path)['sha256']=='8db7fca559b5c256e55fc1a3d4813fc240bab0bf092fbc713d6a2b2a5cdbec5e'
rows=freeze['files']+freeze['external_files'];assert len(rows)==len({r['path'] for r in rows})==429
for row in rows:verify(row)
assert len(freeze['files'])==15 and len(freeze['external_files'])==414
old=read(HERE/'frozen-inactive419/compose_runtime.py.txt');new=read(HERE/'compose_runtime.py')
assert len(new)==23541 and hashlib.sha256(new).hexdigest()=='92a31533eae2ee56d3bd192883550bca541f2ab7c2912891daf00901c5dbe036'
funcs=lambda raw:{n.name:ast.dump(n) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
assert funcs(old)==funcs(new)
compile(ast.parse(new),str(HERE/'compose_runtime.py'),'exec')
original_prep=json.loads(read(HERE/'PREPARATION-FREEZE.json'))
for r in original_prep['files']:
    rel=Path(r['path']).relative_to(HERE.relative_to(ROOT))
    archive=HERE/'frozen-inactive419'/Path(str(rel)+'.txt')
    assert len(read(archive))==r['bytes'] and hashlib.sha256(read(archive)).hexdigest()==r['sha256']
assert read(HERE/'PREPARATION-FREEZE.json')==read(HERE/'frozen-inactive419/PREPARATION-FREEZE.json.txt')
qpath=ROOT/'.runtime/timing-extent411-controls-actual/QUALIFIED.json';q=json.loads(read(qpath));verify(freeze['actual_qualification_reference'])
assert q['schema']=='artbeat-timing-diagnostic-eight-controls-actual-qualification-v1'
assert q['status']=='qualified_actual_eight_software_controls'
selection=json.loads(read(HERE/'SELECTION-TEMPLATE.json'))
assert selection['status']=='pending_root_selected_new_extent_controls'
assert selection['qualification_reference']=={**ref(qpath),'path':'/workspaces/djai-engine/'+ref(qpath)['path']}
assert q['original_cloud_records']=={k+'_reference':v for k,v in selection['records'].items()}
assert selection['diagnostic_source_freeze']=={**q['source_freeze'],'path':'/workspaces/djai-engine/'+q['source_freeze']['path']}
source=new.decode()
assert "QUALIFICATION = ROOT/'.runtime/timing-extent411-controls-actual/QUALIFIED.json'" in source
assert "QUALIFICATION_PIN = (7897,'adb8b701cdb0abda916e6c8922c9d06563729d8b897c73c2f94bb9250dd47e06')" in source
assert "QUALIFICATION_SCHEMA = '"+q['schema']+"'" in source
raw={}
for key,row in q['raw_records'].items():
    verify(row);raw[key]=read(ROOT/row['path'])
    assert {k:row[k] for k in ('bytes','sha256')}=={k:selection['records'][key][k] for k in ('bytes','sha256')}
guard=json.loads(raw['guard']);manifest=json.loads(read(ROOT/q['control_manifest']['path']))
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['command']==q['exact_child_argv']==manifest['argv'][manifest['argv'].index('--')+1:]
assert guard['limits']==q['limits']==manifest['limits']
for stream in ('stdout','stderr'):assert guard[stream+'_sha256']==hashlib.sha256(raw[stream]).hexdigest()
cases=list(ET.fromstring(raw['junit']).iter('testcase'));ids=[dict(classname=c.get('classname'),name=c.get('name')) for c in cases]
assert len(cases)==8 and all(not list(c) for c in cases)
assert ids==q['exact_cases']==manifest['junit_identities']
assert q['outcomes']==dict(passed=8,failed=0,errors=0,skipped=0)
source_rows={str('/workspaces/djai-engine/'+p.relative_to(ROOT).as_posix()):hashlib.sha256(read(p)).hexdigest() for p in (ROOT/'src/djai').rglob('*.py')}
assert len(source_rows)==114 and guard['source_hashes_at_launch']==source_rows
sealed=dict(selection);sealed['status']='root_selected_actual_eight_extent_controls'
outsel=ROOT/'.runtime/cloud-reports/artbeat-timing-extent-runtime-composition-selection.json'
sealed_reference=None
if outsel.exists():
    assert json.loads(read(outsel))==sealed;sealed_reference=ref(outsel)
argv=['.venv/bin/python','-B','/workspaces/djai-engine/development/artbeat-timing-extent-runtime-composition-candidate/compose_runtime.py','--compose','--freeze-bytes','82686','--freeze-sha256',ref(freeze_path)['sha256'],'--selection-bytes',str(sealed_reference['bytes']) if sealed_reference else '<root-sealed-bytes>','--selection-sha256',sealed_reference['sha256'] if sealed_reference else '<root-sealed-sha256>']
for p,rawbuffer in buffers.items():assert stamp(p)==ledger[p] and p.read_bytes()==rawbuffer
record=dict(schema='timing-extent-composer429-final-source-association-review-v1',status='CLEAR_source_and_actual_control_association_composition_unexecuted',
    source_freeze=ref(freeze_path),composer=ref(HERE/'compose_runtime.py'),checked_rows=429,owned=15,external=414,
    preserved_inactive419_owned_buffers=7,all_composer_function_asts_unchanged=True,
    qualification=ref(qpath),guard_id=q['guard_id'],outcomes=q['outcomes'],actual_raw4_verified=True,
    original_cloud_records=selection['records'],source114_actual_guard_and_current_hashes_exact=True,
    exact_cases=ids,limits=q['limits'],selection_template=ref(HERE/'SELECTION-TEMPLATE.json'),
    selection_seal='Only status pending_root_selected_new_extent_controls -> root_selected_actual_eight_extent_controls; exclusive original cloud path and exact literal pins required',
    existing_sealed_selection_reference=sealed_reference,composition_argv=argv,
    environment=dict(PYTHONPATH='/workspaces/djai-engine/src',PYTHONDONTWRITEBYTECODE='1'),
    previous_source_review=ref(ROOT/'.runtime/timing-extent-composer419-independent-source-review/REVIEW.json'),
    preservation='Original20609/history eight fields/086e/13roles source checks unchanged from reviewed419',
    physical_scope='Local meaningful source/metadata stamps pre-post checked; no rebaseline or local verification of historical Linux stamps',
    no_execution=['target imports','helper execution','tests','composition','cloud','numerics','Git mutation'],
    pending='Root fresh cloud429/full historical runtime proof then one metadata composition; new runtime qualification and separate diagnostic still required')
out=Path(__file__).with_name('REVIEW.json')
with out.open('xb') as stream:stream.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
