import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'development/artbeat-timing-extent-runtime-composition-candidate'
template=json.loads((HERE/'SELECTION-TEMPLATE.json').read_bytes())
path=ROOT/'.runtime/cloud-reports/artbeat-timing-extent-runtime-composition-selection.json'
meaningful=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
before=meaningful(path.stat());raw=path.read_bytes();assert meaningful(path.stat())==before
assert len(raw)==1620 and hashlib.sha256(raw).hexdigest()=='c59ec4d98f3ec52170dd6c5b5c1ec0f81564e0ba496ca57be7ce36e23dec373a'
sealed=json.loads(raw);template['status']='root_selected_actual_eight_extent_controls';assert sealed==template
q=json.loads((ROOT/'.runtime/timing-extent411-controls-actual/QUALIFIED.json').read_bytes())
assert q['original_cloud_records']=={k+'_reference':v for k,v in sealed['records'].items()}
argv=['.venv/bin/python','-B','/workspaces/djai-engine/development/artbeat-timing-extent-runtime-composition-candidate/compose_runtime.py','--compose','--freeze-bytes','82686','--freeze-sha256','8db7fca559b5c256e55fc1a3d4813fc240bab0bf092fbc713d6a2b2a5cdbec5e','--selection-bytes','1620','--selection-sha256','c59ec4d98f3ec52170dd6c5b5c1ec0f81564e0ba496ca57be7ce36e23dec373a']
record=dict(schema='timing-extent429-resolved-dispatch-association-v1',status='CLEAR_status_only_seal_and_resolved_argv_composition_running_not_qualified',
    selection=dict(path=path.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
    status_only=True,original_actual_q_record_association=True,argv=argv,
    environment=dict(PYTHONPATH='/workspaces/djai-engine/src',PYTHONDONTWRITEBYTECODE='1'),
    separate_metadata_allowance_seconds=300,output_stream_paths=['.runtime/cloud-reports/timing-extent-runtime429-compose-stdout.txt','.runtime/cloud-reports/timing-extent-runtime429-compose-stderr.txt'],
    parent_observation='PTY37656 running; fresh shell noclobber redirects stated by parent. No local verification of running cloud process or Linux stamps.',
    scope='Stdlib local JSON/hash review only. Actual runtime/footer/streams/exit still pending; no composition or numerical execution by reviewer.')
out=Path(__file__).with_name('RESOLVED-DISPATCH.json')
with out.open('xb') as stream:stream.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(dict(path=out.relative_to(ROOT).as_posix(),bytes=out.stat().st_size,sha256=hashlib.sha256(out.read_bytes()).hexdigest()),sort_keys=True))
