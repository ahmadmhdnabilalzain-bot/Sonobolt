"""Independently qualify preserved original metadata; stdlib, no target imports."""
import ast
import base64
import hashlib
import io
import json
import stat
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
CAPTURE = ROOT/'.runtime/pulse-natural-seventeen-cwd-stream-actual-1649de3b076a40448c32f102c3b0cb84'
OUT = ROOT/'.runtime/pulse-natural-seventeen-actual-independent'
OPROOT = ROOT/'.runtime/pulse-natural-connected-guard-preparation/current-boot-successor'
PACKET = ROOT/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor/packet'

def sha(body):
    return hashlib.sha256(body).hexdigest()

def checked(path, size, digest):
    body = path.read_bytes()
    assert (len(body), sha(body)) == (size, digest), str(path)
    return body

def j(body):
    return json.loads(body)

raw = checked(CAPTURE/'SSH.stdout.txt',338986,'65e16b6c915d91e7f578b24120a251049e6144ae55bf69c9316a0a790a1a2f19')
packed = checked(CAPTURE/'ORIGINAL-METADATA.zip',254068,'73e774872d44c0a415d764ec034ce411755cc168a30d8871cb772e0512719f6f')
lines = raw.decode('utf-8').splitlines()
start = 'PULSE_NATURAL_SEVENTEEN_METADATA_BEGIN 254068 '+sha(packed)
end = 'PULSE_NATURAL_SEVENTEEN_METADATA_END 254068 '+sha(packed)
assert lines.count(start)==lines.count(end)==1
assert base64.b64decode(''.join(lines[lines.index(start)+1:lines.index(end)]),validate=True)==packed
assert (CAPTURE/'SSH.EXIT.txt').read_text().strip()=='1'
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    infos = z.infolist()
    assert len(infos)==34 and len(set(z.namelist()))==34 and z.testzip() is None
    assert all(i.file_size<=4*1024**2 and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) for i in infos)
    assert sum(i.file_size for i in infos)<=32*1024**2
    bodies = {i.filename:z.read(i) for i in infos}
collection = j(bodies['COLLECTION.json'])
records = collection['original_records']
assert len(records)==33 and {r['archive_member'] for r in records}==set(bodies)-{'COLLECTION.json'}
assert len({r['original_reference']['path'] for r in records})==33
for row in records:
    body = bodies[row['archive_member']]
    ref = row['original_reference']
    assert (len(body),sha(body))==(ref['bytes'],ref['sha256'])
    assert row['original_physical'][4]==ref['bytes']
    assert (CAPTURE/'metadata'/row['archive_member']).read_bytes()==body
manifest = j(bodies['COMMAND-MANIFEST.json'])
dispatch = j(bodies['operator/DISPATCH.json'])
terminal = j(bodies['operator/TERMINAL.json'])
guard = j(bodies['guard/result.json'])
runtime = j(bodies['operator/RUNTIME.json'])
assert dispatch['command']==manifest['guard_argv'] and guard['command']==manifest['child_argv']
assert guard['limits']==dispatch['limits']==manifest['limits']
assert guard['status']=='failed' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==1
assert terminal['status']=='closed_guard_returned' and terminal['source_postflight']==collection['source_postflight']
assert terminal['source_postflight']=={'candidate_rows':143,'candidate_source_count':137,'canonical_external_rows':295,'canonical_script_count':53,'canonical_source_count':116,'canonical_test_count':126,'errors':[]}
assert runtime['boot_id']==dispatch['boot_id']==manifest['boot_id_required']=='c5befbc5-e5d2-4eb7-9c17-5b8dcab3da4d'
assert runtime['model_calls']==0 and manifest['maximum_optional_model_calls']==0
assert collection['guard_status_as_recorded']=='failed' and collection['guard_returncode_as_recorded']==1
assert manifest['canonical_activation'] is False and manifest['natural_calibration_or_acceptance'] is False

operator = checked(OPROOT/'dispatch_once.py',29290,'508ab979a403966a4e1a9632c7f32268edf6f5fac802db91934f60fb5140bbec')
tree = ast.parse(operator)
expected = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='EXPECTED_CASES' for t in n.targets))
assert expected==manifest['expected_cases'] and len(expected)==17
suite = ET.fromstring(bodies['tests.xml'])
cases = list(suite.iter('testcase'))
ids = [{'classname':c.attrib['classname'],'name':c.attrib['name']} for c in cases]
assert ids==expected and len({tuple(x.values()) for x in ids})==17
counts = dict(PASS=0,FAIL=0,ERROR=0,SKIP=0)
outcomes = []
for case,identity in zip(cases,ids):
    kinds=[tag for tag in ('failure','error','skipped') if case.find(tag) is not None]
    assert len(kinds)<=1
    status = {'failure':'FAIL','error':'ERROR','skipped':'SKIP'}.get(kinds[0] if kinds else '', 'PASS')
    counts[status]+=1
    outcomes.append({**identity,'outcome':status,'failure_text':case.find('failure').text if status=='FAIL' else None})
assert counts=={'PASS':14,'FAIL':3,'ERROR':0,'SKIP':0}
assert all(x['outcome']=='PASS' for x in outcomes[:12])
assert [x['outcome'] for x in outcomes[12:]]==['FAIL','FAIL','FAIL','PASS','PASS']
stdout = bodies['guard/stdout.txt'].decode('utf-8')
assert '3 failed, 14 passed' in stdout
failed_jobs = []
for index,overlap in enumerate((5,6,7)):
    core=j(bodies[f'jobs/{index}/result.json'])
    assert core['status']=='failed' and core['completed_analyses']==3 and core['failed_at_stage']=='planning'
    assert core['error']=={'type':'ValueError','message':'Original intro dependency changed.'}
    assert core['execution']['planning'] is None
    assert len(core['map_paths'])==len(core['automatic_analysis'])==3
    assert f'natural-software-{overlap}0' in core['output_directory']
    assert not any(k.startswith(f'jobs/{index}/prepared/') for k in bodies)
    for m,ref in enumerate(core['execution']['canonical_maps']):
        assert sha(bodies[f'jobs/{index}/map-{m}.json'])==ref['sha256']
    failed_jobs.append({'overlap_bars':overlap,'completed_analyses':3,'failed_at_stage':'planning','error':core['error'],'planning_published':False,'prepared_metadata_published':False})
refusal=j(bodies['jobs/3/prepared/unsupported.json'])
assert refusal['status']=='unsupported' and refusal['render_authorized'] is False and refusal['render_count']==0 and refusal['new_worker_calls']==0
assert refusal['refuse_playable_output'] is True

sourcezip=checked(OPROOT/'SOURCE145.zip',451847,'51d3c851eb151e173347f41c2e21719a90c91bf878667faab7b9f57c7729a7b7')
with zipfile.ZipFile(io.BytesIO(sourcezip)) as z:
    assert len(z.namelist())==145 and z.testzip() is None
    assert z.read('COMMAND-MANIFEST.json')==bodies['COMMAND-MANIFEST.json']
    freeze_body=z.read('SOURCE-FREEZE.json')
    assert (len(freeze_body),sha(freeze_body))==(99017,'4a43b536004bff1f6c152cc1de4f30da7b3c233bf4d99661351e683c7c9085f0')
    freeze=j(freeze_body)
    assert len(freeze['owned_files'])==143 and len(freeze['canonical_external_files'])==295
    for row in freeze['owned_files']:
        relative=row['path'].split('/packet/',1)[1]
        body=z.read(relative)
        assert (len(body),sha(body))==(row['bytes'],row['sha256'])
        assert (PACKET/relative).read_bytes()==body
    for row in freeze['canonical_external_files']:
        checked(ROOT/row['path'],row['bytes'],row['sha256'])
    source_body=z.read('src/djai/prepared_set/intro_contract.py')
    source_ast=ast.parse(source_body)
    verify=next(n for n in source_ast.body if isinstance(n,ast.FunctionDef) and n.name=='_verify')
    compares=[n for n in ast.walk(verify) if isinstance(n,ast.Compare)]
    assert sum(isinstance(n.left,ast.Call) and isinstance(n.left.func,ast.Name) and n.left.func.id=='_stamp' for n in compares)==2
example=(1,2,3,4,5,1,(('/original/parent',6,7),))
roundtrip=j(json.dumps(example))
assert example!=roundtrip and json.dumps(example)==json.dumps(roundtrip)

report={
 'schema':'pulse-natural-seventeen-actual-failed-independent-v1',
 'status':'qualified_original_failed_run',
 'original_archive':{'bytes':len(packed),'sha256':sha(packed),'members':34,'original_records':33},
 'raw_capture':{'bytes':len(raw),'sha256':sha(raw),'unique_complete_frame':True,'ssh_returncode':1},
 'outcomes':counts,'exact_cases_in_original_order':outcomes,
 'guard':{'status':guard['status'],'returncode':guard['returncode'],'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],'limits':guard['limits']},
 'source_join':{'operator_bytes':len(operator),'operator_sha256':sha(operator),'source_archive_bytes':len(sourcezip),'source_archive_sha256':sha(sourcezip),'candidate_rows':143,'candidate_python':137,'canonical_rows':295,'all_local_held_bodies_rechecked':True,'original_operator_terminal_postflight_errors':[]},
 'failed_positive_jobs':failed_jobs,
 'genuine_default_refusal':{'status':'unsupported','render_authorized':False,'render_count':0,'new_worker_calls':0},
 'representation_defect':{'observed_in_held_source':'_stamp returns nested tuples; _verify directly compares both pre/post stamps to physical; natural_execution reads JSON retained_dependencies then verifies them. JSON roundtrip uses lists, so unchanged serialized ownership is rejected.','stdlib_roundtrip_inequality_reproduced':True,'precise_actual_failed_row_not_recorded':True,'no_inner_exception_stack_retained':True,'repair_or_success_not_claimed':True},
 'qualification_boundaries':['Historical original operator full pre/post proof enforcement was inspected; no fresh cloud ownership claim.','Canonical 116-source guard inventory is separate from candidate137 archive closure and operator final proof checks.','Failure does not establish rendering, transition quality or usable output.','Software fake catalogue and pulse consistency checks do not establish real-music natural bar/stem/word calibration or production acceptance.','No target imports, numerical execution, cloud access, canonical edits, publication, merge or cleanup performed.'],
 'merge_clearance':False,'engine_ready':False
}
body=(json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode()
path=OUT/'QUALIFIED-FAILED.json'
with path.open('xb') as f:f.write(body)
assert path.read_bytes()==body
print(json.dumps({'path':str(path),'bytes':len(body),'sha256':sha(body),'outcomes':counts}))
