"""Exact local metadata-source availability; no remote or model/audio reads."""
import hashlib
import json
from pathlib import Path
import stat

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).parent
fpath=HERE/'status-successor/payload/SOURCE-FREEZE.json'
held={}
def read(p):
    def stamp():
        s=p.lstat();assert stat.S_ISREG(s.st_mode) and not p.is_symlink()
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    old=stamp();raw=p.read_bytes();assert stamp()==old
    if p in held:assert held[p]==(old,raw)
    else:held[p]=(old,raw)
    return raw
def ref(p):
    b=read(p);return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
freeze=json.loads(read(fpath));rows=[]
for row in freeze['external_files']:
    if row['path'].startswith(('src/djai/','tests/','scripts/')):continue
    assert ref(ROOT/row['path'])==row
    rows.append(dict(row,role='guard_source' if row['path'].endswith('.py') else 'literal_preexisting_metadata_source',
        exact_local_original_available=True,remote_presence='not_observed_by_this_agent',
        restore_scope='Exact missing-path byte copy only if root current inventory declares missing; never replace mismatches or restore historical inode identity.'))
assert len(rows)==12 and sum(x['role']=='literal_preexisting_metadata_source' for x in rows)==11
capture=ROOT/'.runtime/residual-six-stream-actual-fc04eeee74b64617882a50dd8788725a'
originals={n:ref(capture/n) for n in ('SSH.stdout.txt','SSH.stderr.txt')}
assert read(capture/'SSH.stdout.txt')==b''
assert b'benchmarks/veracity-vocals/protocol.json' in read(capture/'SSH.stderr.txt')
result={'schema':'residual-six-preflight-metadata-local-availability-v1','status':'all_declared_eleven_metadata_sources_available_exact_locally',
    'source_freeze_reference':ref(fpath),'external_rows_total':307,'canonical_source_test_script_rows':295,'guard_rows':1,'metadata_rows':11,
    'metadata_and_guard':rows,'original_predispatch_records':originals,
    'failure_scope':'Missing exact protocol source during operator preflight, before guard/candidate output/model/recipe execution. No calibration outcome exists.',
    'preservation':'Existing frozen312 source/protocol/recipes/gains and earlier packet unchanged. Restoring missing metadata sources would not mint a new historical runtime, source owner or model result.',
    'local_media_model_bodies_read':False,'remote_actions_or_target_execution':False}
for p in list(held):read(p)
raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
with (HERE/'METADATA-AVAILABILITY.json').open('xb') as out:out.write(raw)
print(json.dumps({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))
